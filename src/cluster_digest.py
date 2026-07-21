"""Feature 1: One-post-per-event — cluster digest generator.

Instead of publishing one post per article, this module selects the best
canonical article from a cluster (or synthesizes a digest) and publishes
a single post for the entire event.

Strategy:
1. Pick the highest-credibility article with the most complete content.
2. Optionally synthesize a digest via Groq when multiple sources contribute
   distinct facts.
3. Store digest text on the cluster; mark cluster as digest_generated.
4. The canonical article carries the digest post; all others stay dormant.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from loguru import logger

from src.db import get_conn


def get_clusters_for_digest(limit: int = 20) -> list[dict]:
    """Return clusters that have 2+ articles but no digest yet."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT ec.*, COUNT(a.id) AS article_count
            FROM event_clusters ec
            JOIN articles a ON a.event_cluster_id = ec.id
            WHERE a.is_duplicate = FALSE
              AND a.posted = FALSE
            GROUP BY ec.id
            HAVING COUNT(a.id) >= 2
               AND (ec.digest_generated IS FALSE OR ec.digest_generated IS NULL)
            ORDER BY ec.created_at DESC
            LIMIT %s
            """,
            (limit,),
        ).fetchall()
    return list(rows)


def get_cluster_articles(cluster_id: int) -> list[dict]:
    """Return all non-duplicate articles in a cluster, ordered by source tier (best first)."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT a.id, a.title, a.content_clean, a.url, a.language,
                   a.image_url, a.source_tier, a.published_at,
                   a.generated_post_text, s.name AS source_name,
                   s.credibility_tier, s.trust_score
            FROM articles a
            JOIN sources s ON a.source_id = s.id
            WHERE a.event_cluster_id = %s
              AND a.is_duplicate = FALSE
            ORDER BY s.credibility_tier DESC, a.content_clean DESC
            """,
            (cluster_id,),
        ).fetchall()
    return list(rows)


def select_canonical_article(articles: list[dict]) -> dict:
    """Pick the best article from a cluster.

    Ranking criteria:
    - Highest source credibility_tier
    - Has content_clean (not just title)
    - Has image_url (for media-rich posts)
    - Earliest published_at (first to report)
    """
    def _score(art: dict) -> tuple:
        tier = art.get("credibility_tier", 3) or 3
        has_content = 1 if art.get("content_clean") else 0
        has_image = 1 if art.get("image_url") else 0
        pub = art.get("published_at") or datetime.max.replace(tzinfo=timezone.utc)
        return (tier, has_content, has_image, -pub.timestamp() if hasattr(pub, "timestamp") else 0)

    return max(articles, key=_score)


def generate_cluster_digest(articles: list[dict]) -> str | None:
    """Synthesize a multi-source digest post via Groq.

    Called when 3+ sources contribute distinct information worth merging.
    For 2-source clusters, the canonical article's post is reused.
    """
    groq_key = os.getenv("GROQ_API_KEY", "")
    if not groq_key:
        logger.warning("GROQ_API_KEY not set — skipping digest synthesis")
        return None

    try:
        from groq import Groq
    except ImportError:
        logger.error("groq package not installed")
        return None

    client = Groq(api_key=groq_key)

    sources_summary = "\n\n".join(
        f"[{a.get('source_name', '?')}] (tier={a.get('credibility_tier', 3)}, lang={a.get('language', '?')}):\n"
        f"Title: {a.get('title', '')}\n"
        f"Content: {(a.get('content_clean') or '')[:800]}"
        for a in articles[:5]
    )

    system_prompt = (
        "You are a senior news editor for a top-tier Telegram news channel. "
        "Multiple sources reported the same event. Synthesize ONE unified post "
        "that merges all key facts. Rules:\n"
        "1. Lead with the most important fact\n"
        "2. Include details only mentioned by some sources\n"
        "3. Cite sources collectively at the end\n"
        "4. Match the language of the majority of articles\n"
        "5. 150-300 words, Markdown formatting\n\n"
        "Respond ONLY with valid JSON: {\"post_text\": string}"
    )

    try:
        resp = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": sources_summary},
            ],
            temperature=0.3,
            max_tokens=1024,
        )
        raw = resp.choices[0].message.content.strip()
        result = json.loads(raw)
        return result.get("post_text")
    except json.JSONDecodeError:
        logger.warning("Digest LLM returned non-JSON, using raw text")
        return raw  # type: ignore[possibly-undefined]
    except Exception as exc:
        logger.error(f"Digest generation failed: {exc}")
        return None


def save_cluster_digest(cluster_id: int, digest_text: str, canonical_article_id: int) -> None:
    """Store the digest on the cluster and mark it generated."""
    with get_conn() as conn:
        conn.execute(
            """UPDATE event_clusters
               SET digest_post_text = %s,
                   digest_generated = TRUE,
                   digest_article_id = %s,
                   updated_at = NOW()
               WHERE id = %s""",
            (digest_text, canonical_article_id, cluster_id),
        )
        # Mark all non-canonical articles as dormant (they won't be published)
        conn.execute(
            """UPDATE articles
               SET is_duplicate = TRUE,
                   duplicate_of = %s
               WHERE event_cluster_id = %s
                 AND id != %s""",
            (canonical_article_id, cluster_id, canonical_article_id),
        )
    logger.info(
        f"Cluster {cluster_id}: digest saved, canonical article = {canonical_article_id}, "
        f"others marked dormant"
    )


def apply_cluster_digest_to_canonical(cluster_id: int, digest_text: str) -> bool:
    """Write the digest text onto the canonical article's generated_post_text."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT digest_article_id FROM event_clusters WHERE id = %s",
            (cluster_id,),
        ).fetchone()
    if not row or not row["digest_article_id"]:
        logger.warning(f"Cluster {cluster_id}: no canonical article set")
        return False

    with get_conn() as conn:
        conn.execute(
            "UPDATE articles SET generated_post_text = %s WHERE id = %s",
            (digest_text, row["digest_article_id"]),
        )
    return True


def process_cluster_digests(limit: int = 20) -> dict:
    """Main entry: find clusters, generate digests, mark duplicates.

    Returns stats: {found, digested, skipped, failed}
    """
    clusters = get_clusters_for_digest(limit)
    stats = {"found": len(clusters), "digested": 0, "skipped": 0, "failed": 0}

    for cluster in clusters:
        cid = cluster["id"]
        articles = get_cluster_articles(cid)
        if len(articles) < 2:
            stats["skipped"] += 1
            continue

        canonical = select_canonical_article(articles)

        if len(articles) >= 3:
            # Multi-source: synthesize a digest
            digest = generate_cluster_digest(articles)
            if digest:
                save_cluster_digest(cid, digest, canonical["id"])
                apply_cluster_digest_to_canonical(cid, digest)
                stats["digested"] += 1
                logger.info(f"Cluster {cid}: synthesized digest from {len(articles)} sources")
            else:
                # Fallback: use canonical article's existing post
                save_cluster_digest(cid, canonical.get("generated_post_text", ""), canonical["id"])
                stats["failed"] += 1
        else:
            # 2-source cluster: use canonical's post, mark the other as duplicate
            save_cluster_digest(cid, canonical.get("generated_post_text") or "", canonical["id"])
            apply_cluster_digest_to_canonical(cid, canonical.get("generated_post_text") or "")
            stats["digested"] += 1
            logger.info(f"Cluster {cid}: 2-source, using canonical article {canonical['id']}")

    logger.info(f"Cluster digest: {stats}")
    return stats
