"""Feature 2: Breaking news detection via velocity analysis.

Detects when multiple sources report on the same event within a short window.
When 3+ sources report within 15 minutes, the cluster is flagged as breaking,
the article priority is bumped, and the publication queue is bypassed.

Usage:
    from src.breaking_news import detect_breaking_news
    detect_breaking_news()  # call after each fetch+dedup cycle
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from loguru import logger

from src.db import get_conn
from src.alerts import send_alert


# ── Config (could be moved to moderation_settings later) ──────────
MIN_SOURCES_FOR_BREAKING = 3       # 3+ distinct sources → breaking
VELOCITY_WINDOW_MINUTES = 15       # within 15 minutes
BREAKING_PRIORITY_BOOST = 1        # publish_priority = 1 (highest)
BREAKING_TG_PREFIX = "\U0001f534"  # 🔴


def detect_breaking_clusters(window_minutes: int = VELOCITY_WINDOW_MINUTES) -> list[dict]:
    """Find clusters where 3+ distinct sources reported within the time window.

    Returns a list of cluster dicts with:
        cluster_id, source_count, first_published, last_published
    """
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=window_minutes)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                a.event_cluster_id AS cluster_id,
                COUNT(DISTINCT a.source_id) AS source_count,
                MIN(a.published_at) AS first_published,
                MAX(a.published_at) AS last_published
            FROM articles a
            WHERE a.event_cluster_id IS NOT NULL
              AND a.is_duplicate = FALSE
              AND a.published_at >= %s
            GROUP BY a.event_cluster_id
            HAVING COUNT(DISTINCT a.source_id) >= %s
            """,
            (cutoff, MIN_SOURCES_FOR_BREAKING),
        ).fetchall()
    return list(rows)


def flag_cluster_as_breaking(cluster_id: int, source_count: int) -> None:
    """Mark all articles in a cluster as breaking and boost priority."""
    with get_conn() as conn:
        # Mark cluster
        conn.execute(
            """UPDATE event_clusters
               SET is_breaking = TRUE,
                   source_count = %s,
                   updated_at = NOW()
               WHERE id = %s""",
            (source_count, cluster_id),
        )
        # Boost all non-duplicate articles in cluster
        conn.execute(
            """UPDATE articles
               SET is_breaking = TRUE,
                   publish_priority = %s,
                   scheduled_publish_at = NOW()
               WHERE event_cluster_id = %s
                 AND is_duplicate = FALSE""",
            (BREAKING_PRIORITY_BOOST, cluster_id),
        )
    logger.warning(
        f"⚠️ BREAKING NEWS: cluster {cluster_id} flagged "
        f"({source_count} sources in {VELOCITY_WINDOW_MINUTES}min)"
    )


def detect_breaking_news() -> dict:
    """Main entry: scan recent articles for breaking-news patterns.

    Returns: {checked, flagged, already_flagged}
    """
    clusters = detect_breaking_clusters()
    stats = {"checked": len(clusters), "flagged": 0, "already_flagged": 0}

    for c in clusters:
        cid = c["cluster_id"]
        # Check if already flagged
        with get_conn() as conn:
            row = conn.execute(
                "SELECT is_breaking FROM event_clusters WHERE id = %s",
                (cid,),
            ).fetchone()

        if row and row.get("is_breaking"):
            stats["already_flagged"] += 1
            continue

        flag_cluster_as_breaking(cid, c["source_count"])

        # Alert admin
        with get_conn() as conn:
            art = conn.execute(
                """SELECT title, url FROM articles
                   WHERE event_cluster_id = %s AND is_duplicate = FALSE
                   ORDER BY published_at ASC LIMIT 1""",
                (cid,),
            ).fetchone()

        title = art["title"] if art else "(unknown)"
        send_alert(
            f"🔴 BREAKING NEWS detected\n"
            f"Cluster #{cid}: {c['source_count']} sources in {VELOCITY_WINDOW_MINUTES} min\n"
            f"Title: {title}",
            level="critical",
        )
        stats["flagged"] += 1

    if stats["flagged"] > 0:
        logger.info(f"Breaking news detection: {stats}")
    return stats


def format_breaking_prefix(text: str) -> str:
    """Prepend the breaking news emoji to a post."""
    if text.startswith(BREAKING_TG_PREFIX):
        return text
    return f"{BREAKING_TG_PREFIX} {text}"
