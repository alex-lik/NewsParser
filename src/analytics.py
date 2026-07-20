"""Analytics module for NewsParser — summary statistics and reports."""

from datetime import datetime, timedelta, timezone

from loguru import logger

from src.db import get_conn


def get_basic_stats(days: int = 7) -> dict:
    """Return total, published, duplicate, and pending article counts for the last N days.

    Args:
        days: Number of days to look back (based on published_at).

    Returns:
        dict with keys: total_articles, published, duplicates, pending.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*)                                                          AS total_articles,
                COUNT(*) FILTER (WHERE posted = TRUE)                             AS published,
                COUNT(*) FILTER (WHERE is_duplicate = TRUE)                       AS duplicates,
                COUNT(*) FILTER (WHERE posted = FALSE AND is_duplicate = FALSE)   AS pending
            FROM articles
            WHERE published_at >= %s
            """,
            (cutoff,),
        ).fetchone()
    result = dict(row)
    logger.info(
        "Basic stats (last {}d): total={}, published={}, dupes={}, pending={}",
        days,
        result["total_articles"],
        result["published"],
        result["duplicates"],
        result["pending"],
    )
    return result


def get_posts_by_topic(days: int = 7) -> list[dict]:
    """Return topic-wise article distribution for the last N days.

    Args:
        days: Number of days to look back (based on published_at).

    Returns:
        List of dicts: [{"topic_name": str, "count": int}], ordered by count descending.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT t.name              AS topic_name,
                   COUNT(*)::int       AS count
            FROM articles a
            JOIN article_topics at ON a.id = at.article_id
            JOIN topics t          ON t.id = at.topic_id
            WHERE a.published_at >= %s
            GROUP BY t.name
            ORDER BY count DESC
            """,
            (cutoff,),
        ).fetchall()
    result = [dict(r) for r in rows]
    logger.info("Topic distribution (last {}d): {} topics", days, len(result))
    return result


def get_top_sources(days: int = 7, limit: int = 10) -> list[dict]:
    """Return top sources by article count for the last N days.

    Args:
        days: Number of days to look back (based on published_at).
        limit: Maximum number of sources to return.

    Returns:
        List of dicts: [{"source_name": str, "article_count": int, "avg_credibility_tier": float}],
        ordered by article_count descending.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT s.name                           AS source_name,
                   COUNT(*)::int                    AS article_count,
                   AVG(s.credibility_tier)::float   AS avg_credibility_tier
            FROM articles a
            JOIN sources s ON a.source_id = s.id
            WHERE a.published_at >= %s
            GROUP BY s.name
            ORDER BY article_count DESC
            LIMIT %s
            """,
            (cutoff, limit),
        ).fetchall()
    result = [dict(r) for r in rows]
    logger.info("Top sources (last {}d): {} sources", days, len(result))
    return result


def get_daily_activity(days: int = 7) -> list[dict]:
    """Return daily article counts for the last N days.

    Args:
        days: Number of days to look back (based on published_at).

    Returns:
        List of dicts: [{"date": str, "count": int}], one per day,
        ordered chronologically.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT published_at::date  AS date,
                   COUNT(*)::int       AS count
            FROM articles
            WHERE published_at >= %s
            GROUP BY published_at::date
            ORDER BY date
            """,
            (cutoff,),
        ).fetchall()
    result = [dict(r) for r in rows]
    logger.info("Daily activity (last {}d): {} days with data", days, len(result))
    return result
