"""Article deduplication: simple URL + title similarity + pgvector cosine distance."""

import re

from loguru import logger
from rapidfuzz import fuzz

from src.db import get_articles_for_review, get_unprocessed_with_embedding, mark_as_duplicate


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


def dedup_embedding(threshold: float = 0.18) -> int:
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
                   LIMIT 20""",
                (art_a["embedding"], art_a["id"], art_a["embedding"], threshold),
            ).fetchall()

        for nb in neighbors:
            if nb["id"] in seen or nb["id"] in art_a["id"]:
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


def mark_duplicates() -> None:
    """Run all deduplication passes."""
    mark_duplicates_simple()
    dedup_embedding()
