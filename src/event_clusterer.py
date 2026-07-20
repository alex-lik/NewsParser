"""Event clustering for NewsParser using pgvector cosine distance.

Groups related articles into event clusters based on embedding similarity.
"""

from datetime import datetime, timedelta, timezone

from loguru import logger

from src.db import get_conn


def ensure_event_clusters_table() -> None:
    """Create the event_clusters table if it does not already exist."""
    with get_conn() as conn:
        conn.execute(
            """\
CREATE TABLE IF NOT EXISTS event_clusters (
    id          SERIAL PRIMARY KEY,
    title       TEXT,
    topic       TEXT,
    cluster_size INTEGER DEFAULT 1,
    first_article_id INTEGER,
    created_at  TIMESTAMP DEFAULT NOW(),
    updated_at  TIMESTAMP DEFAULT NOW()
)"""
        )
        logger.debug("Ensured event_clusters table exists.")


def _get_article(article_id: int) -> dict | None:
    """Fetch a single article row by id."""
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM articles WHERE id = %s",
            (article_id,),
        ).fetchone()


def find_or_create_cluster(article_id: int) -> int:
    """Find an existing cluster for *article_id* or create a new one.

    Uses cosine distance (pgvector ``<=>``) against articles published within
    the last 14 days.  When a match with distance ≤ 0.22 is found, the article
    joins that article's cluster.  Otherwise a brand-new cluster is created.

    Returns the ``event_cluster_id``.
    """
    article = _get_article(article_id)
    if article is None:
        raise ValueError(f"Article {article_id} not found")

    embedding = article.get("embedding")
    if embedding is None:
        raise ValueError(f"Article {article_id} has no embedding — run embedder first")

    published_at = article.get("published_at")
    window_start = published_at - timedelta(days=14) if published_at else (
        datetime.now(timezone.utc) - timedelta(days=14)
    )

    # Find the closest article that already belongs to a cluster
    with get_conn() as conn:
        row = conn.execute(
            """\
SELECT a.id AS similar_article_id,
       a.event_cluster_id,
       1 - (a.embedding <=> %s::vector) AS cosine_similarity
  FROM articles a
 WHERE a.id != %s
   AND a.embedding IS NOT NULL
   AND a.event_cluster_id IS NOT NULL
   AND a.published_at >= %s
   AND 1 - (a.embedding <=> %s::vector) >= %s
 ORDER BY cosine_similarity DESC
 LIMIT 1
""",
            (embedding, article_id, window_start, embedding, 1 - 0.22),
        ).fetchone()

    if row is not None and row["event_cluster_id"] is not None:
        cluster_id = row["event_cluster_id"]
        logger.info(
            "Article {} joins existing cluster {} (cosine_similarity={:.4f})",
            article_id,
            cluster_id,
            row["cosine_similarity"],
        )
    else:
        # Create a fresh cluster
        title = article.get("title") or f"Cluster for article {article_id}"
        topic = None
        # Try to get topic from article_topics if the table exists
        try:
            with get_conn() as conn2:
                topic_row = conn2.execute(
                    """\
SELECT t.name
  FROM article_topics at
  JOIN topics t ON t.id = at.topic_id
 WHERE at.article_id = %s
 LIMIT 1
""",
                    (article_id,),
                ).fetchone()
                if topic_row:
                    topic = topic_row["name"]
        except Exception:
            pass  # article_topics table may not exist or may not be populated

        with get_conn() as conn:
            cur = conn.execute(
                """\
INSERT INTO event_clusters (title, topic, cluster_size, first_article_id)
VALUES (%s, %s, 1, %s)
RETURNING id
""",
                (title, topic, article_id),
            )
            cluster_id = cur.fetchone()["id"]
            logger.info("Created new cluster {} for article {}", cluster_id, article_id)

    # Update the article's cluster reference
    with get_conn() as conn:
        conn.execute(
            "UPDATE articles SET event_cluster_id = %s WHERE id = %s",
            (cluster_id, article_id),
        )

    # Recompute is_canonical for the cluster
    _update_canonical_article(cluster_id)

    return cluster_id


def _update_canonical_article(cluster_id: int) -> None:
    """Set *is_canonical* on the earliest-published article in the cluster."""
    with get_conn() as conn:
        # Clear existing canonical flag for this cluster
        conn.execute(
            "UPDATE articles SET is_canonical = FALSE WHERE event_cluster_id = %s",
            (cluster_id,),
        )

        # The earliest published article (NULL published_at sorts last)
        best = conn.execute(
            """\
SELECT id FROM articles
 WHERE event_cluster_id = %s
 ORDER BY published_at ASC NULLS LAST
 LIMIT 1
""",
            (cluster_id,),
        ).fetchone()

        if best:
            conn.execute(
                "UPDATE articles SET is_canonical = TRUE WHERE id = %s",
                (best["id"],),
            )
            logger.debug("Article {} is now canonical for cluster {}", best["id"], cluster_id)

    # Update cluster metadata (size, title)
    _refresh_cluster_metadata(cluster_id)


def _refresh_cluster_metadata(cluster_id: int) -> None:
    """Refresh cluster_size and title from current member articles."""
    with get_conn() as conn:
        stats = conn.execute(
            """\
SELECT COUNT(*) AS cnt,
       (SELECT title FROM articles
         WHERE event_cluster_id = %s
         ORDER BY published_at ASC NULLS LAST LIMIT 1
       ) AS first_title
  FROM articles
 WHERE event_cluster_id = %s
""",
            (cluster_id, cluster_id),
        ).fetchone()

        if stats:
            conn.execute(
                """\
UPDATE event_clusters
   SET cluster_size = %s,
       title = COALESCE(%s, title),
       updated_at = NOW()
 WHERE id = %s
""",
                (stats["cnt"], stats["first_title"], cluster_id),
            )


def run_periodic_clustering(hours: int = 6) -> dict:
    """Find all articles without an ``event_cluster_id`` and cluster them.

    Parameters
    ----------
    hours : int
        Only consider articles published within this many hours (default 6).
        Pass a large value (e.g. 24*365) to cluster the entire backlog.

    Returns
    -------
    dict
        Stats summary::

            {
                "clustered": <int>,
                "skipped_no_embedding": <int>,
                "errors": <int>,
                "total_processed": <int>,
            }
    """
    ensure_event_clusters_table()

    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)

    with get_conn() as conn:
        rows = conn.execute(
            """\
SELECT id, embedding IS NOT NULL AS has_embedding
  FROM articles
 WHERE event_cluster_id IS NULL
   AND published_at >= %s
 ORDER BY published_at ASC
""",
            (cutoff,),
        ).fetchall()

    stats = {"clustered": 0, "skipped_no_embedding": 0, "errors": 0, "total_processed": len(rows)}

    for row in rows:
        article_id = row["id"]
        if not row["has_embedding"]:
            stats["skipped_no_embedding"] += 1
            continue
        try:
            find_or_create_cluster(article_id)
            stats["clustered"] += 1
        except Exception as exc:
            logger.error("Failed to cluster article {}: {}", article_id, exc)
            stats["errors"] += 1

    logger.info(
        "Periodic clustering finished: {}", stats,
    )
    return stats
