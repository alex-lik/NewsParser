"""Article deduplication: simple URL + title similarity + pgvector cosine distance."""

import re

from loguru import logger
from rapidfuzz import fuzz

from src.db import get_articles_for_review, get_unprocessed_with_embedding, mark_as_duplicate
from src.llm_judge import judge_candidates
from src.event_clusterer import run_periodic_clustering


def _normalize_title(title: str) -> str:
    """Lowercase, strip punctuation/emoji, collapse whitespace."""
    if not title:
        return ""
    t = title.lower()
    t = re.sub(r"[–—\-'\"«»„“”\U0001F300-\U0010FFFF]", " ", t)
    t = re.sub(r"[^a-zа-яёіїєґ0-9\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def mark_duplicates_simple(threshold: float = 0.82) -> int:
    """Compare all unprocessed article pairs and mark duplicates by title similarity.

    Returns the number of articles marked as duplicates.
    """
    articles = get_articles_for_review()
    if len(articles) < 2:
        logger.info("No articles to compare for dedup.")
        return 0

    normalized = []
    for art in articles:
        normalized.append({
            "id": art["id"],
            "title": art["title"] or "",
            "norm": _normalize_title(art["title"] or ""),
            "published_at": art["published_at"],
        })

    marked = 0
    seen = set()

    for i in range(len(normalized)):
        for j in range(i + 1, len(normalized)):
            a, b = normalized[i], normalized[j]

            if a["id"] in seen or b["id"] in seen:
                continue
            if not a["norm"] or not b["norm"]:
                continue

            ratio = fuzz.ratio(a["norm"], b["norm"])
            if ratio > threshold * 100:
                dup_id = b["id"] if (b["published_at"] or "") >= (a["published_at"] or "") else a["id"]
                mark_as_duplicate(dup_id)
                seen.add(dup_id)
                marked += 1
                logger.info(
                    "Marked article {} as duplicate of {} (similarity {:.1f}%)",
                    dup_id,
                    a["id"] if dup_id != a["id"] else b["id"],
                    ratio,
                )

    logger.info("Simple dedup: marked {} duplicates out of {} articles", marked, len(articles))
    return marked


def dedup_embedding(threshold: float = 0.12) -> int:
    """Mark duplicates using pgvector cosine distance.

    Articles with cosine distance <= threshold are considered duplicates.
    Returns the number of articles marked.
    """
    articles = get_unprocessed_with_embedding()
    if len(articles) < 2:
        logger.info("No embedded articles to compare for vector dedup.")
        return 0

    marked = 0
    seen = set()

    for i, art_a in enumerate(articles):
        if art_a["id"] in seen:
            continue

        from src.db import get_conn
        with get_conn() as conn:
            neighbors = conn.execute(
                """SELECT id, title, published_at,
                          embedding <=> %s::vector AS distance
                   FROM articles
                   WHERE id != %s
                     AND embedding IS NOT NULL
                     AND is_duplicate = FALSE
                     AND embedding <=> %s::vector <= %s
                   ORDER BY distance
                   LIMIT 5""",
                (art_a["embedding"], art_a["id"], art_a["embedding"], threshold),
            ).fetchall()

        for nb in neighbors:
            if nb["id"] in seen or nb["id"] == art_a["id"]:
                continue
            dup_id = nb["id"] if (nb["published_at"] or "") >= (art_a["published_at"] or "") else art_a["id"]
            mark_as_duplicate(dup_id)
            seen.add(dup_id)
            marked += 1
            logger.info(
                "Vector dedup: marked article {} as duplicate of {} (distance {:.4f})",
                dup_id,
                art_a["id"] if dup_id != art_a["id"] else nb["id"],
                nb["distance"],
            )

    logger.info("Vector dedup: marked {} duplicates out of {} articles", marked, len(articles))
    return marked


def dedup_llm(threshold_confidence: float = 0.7) -> int:
    """Second-pass dedup using LLM judge on embedding-proximate pairs.

    Collects candidate pairs from dedup_embedding's neighbourhood scan,
    sends them to the Groq LLM judge, and marks duplicates where
    same_event=True AND confidence >= threshold_confidence.

    Returns the number of articles marked.
    """
    articles = get_unprocessed_with_embedding()
    if len(articles) < 2:
        logger.info("No embedded articles for LLM dedup.")
        return 0

    candidate_pairs: list[tuple[dict, dict]] = []
    seen_pairs: set[tuple[int, int]] = set()

    from src.db import get_conn
    with get_conn() as conn:
        for art_a in articles:
            if art_a.get("embedding") is None:
                continue
            neighbors = conn.execute(
                """SELECT id, title, content_clean, published_at,
                          embedding <=> %s::vector AS distance
                   FROM articles
                   WHERE id != %s
                     AND embedding IS NOT NULL
                     AND is_duplicate = FALSE
                     AND embedding <=> %s::vector <= 0.18
                   ORDER BY distance
                   LIMIT 20""",
                (art_a["embedding"], art_a["id"], art_a["embedding"]),
            ).fetchall()
            for nb in neighbors:
                pair_key = (min(art_a["id"], nb["id"]), max(art_a["id"], nb["id"]))
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)
                a_full = dict(art_a)
                b_full = dict(nb)
                a_full["source_name"] = _resolve_source_name(conn, art_a["id"])
                b_full["source_name"] = _resolve_source_name(conn, nb["id"])
                candidate_pairs.append((a_full, b_full))

    if not candidate_pairs:
        logger.info("LLM dedup: no candidate pairs found.")
        return 0

    logger.info("LLM dedup: evaluating {} candidate pairs", len(candidate_pairs))
    results = judge_candidates(candidate_pairs)

    marked = 0
    for verdict in results:
        if verdict.get("same_event") and verdict.get("confidence", 0) >= threshold_confidence:
            a_id = verdict.get("article_a_id")
            b_id = verdict.get("article_b_id")
            if a_id is None or b_id is None:
                continue
            # Mark the newer article as duplicate
            from src.db import get_conn as _gc
            with _gc() as conn:
                row = conn.execute(
                    "SELECT published_at FROM articles WHERE id = %s", (a_id,)
                ).fetchone()
                row_b = conn.execute(
                    "SELECT published_at FROM articles WHERE id = %s", (b_id,)
                ).fetchone()
            ts_a = (row or {}).get("published_at") or ""
            ts_b = (row_b or {}).get("published_at") or ""
            dup_id = b_id if ts_b >= ts_a else a_id
            mark_as_duplicate(dup_id)
            marked += 1
            logger.info(
                "LLM dedup: marked article {} as duplicate of {} (confidence {:.2f})",
                dup_id,
                a_id if dup_id != a_id else b_id,
                verdict["confidence"],
            )

    logger.info("LLM dedup: marked {} duplicates from {} pairs", marked, len(candidate_pairs))
    return marked


def _resolve_source_name(conn, article_id) -> str:
    """Helper to fetch source_name for an article inside dedup_llm."""
    try:
        row = conn.execute(
            """SELECT s.name FROM articles a
               JOIN sources s ON a.source_id = s.id
               WHERE a.id = %s""",
            (article_id,),
        ).fetchone()
        return (row or {}).get("name", "")
    except Exception:
        return ""


def mark_duplicates(progress_cb=None) -> None:
    """Run all deduplication passes and cluster non-duplicate articles.

    Args:
        progress_cb: Optional callable(progress: float, message: str).
            progress in [0.0, 1.0]; message is a human-readable status.
    """
    stages = [
        ("Быстрый хеш-дедуп", mark_duplicates_simple),
        ("Embedding-дедуп", dedup_embedding),
        ("LLM-дедуп", dedup_llm),
    ]

    def _report(progress: float, message: str) -> None:
        if progress_cb is not None:
            try:
                progress_cb(progress, message)
            except Exception as exc:
                logger.debug("progress_cb raised: {}", exc)

    total_stages = max(len(stages) + 1, 1)  # +1 for clustering

    for i, (name, fn) in enumerate(stages):
        _report((i + 0.0) / total_stages, f"{name}…")
        try:
            fn()
        except Exception as exc:
            logger.error("Dedup stage {} failed: {}", name, exc)
        _report((i + 0.85) / total_stages, f"{name} — готово")

    # Cluster non-duplicate articles that don't have a cluster yet
    try:
        _report((len(stages) + 0.0) / total_stages, "Кластеризация…")
        stats = run_periodic_clustering(hours=48)
        if stats.get("clustered"):
            logger.info("Clustered {} articles after dedup", stats["clustered"])
        _report(1.0, "Кластеризация — готово")
    except Exception as exc:
        logger.error("Periodic clustering after dedup failed: {}", exc)
        _report(1.0, "Кластеризация — ошибка")
