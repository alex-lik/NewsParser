"""Publisher queue — priority-based scheduling and processing of articles."""

import random
import time
from datetime import datetime, timedelta

from loguru import logger

from src.db import get_conn
from src import poster


def get_next_publish_time(priority: int = 5) -> datetime:
    """Calculate when an article with the given priority should be published.

    Higher priority = sooner.  Uses the formula: interval_minutes = 180 / priority,
    then applies ±20% jitter.

    Args:
        priority: Priority value (1 = highest, 10 = lowest).

    Returns:
        UTC datetime of the next scheduled publish time.
    """
    interval_minutes = 180 / priority
    jitter = random.uniform(0.8, 1.2)
    effective_minutes = interval_minutes * jitter
    return datetime.utcnow() + timedelta(minutes=effective_minutes)


def process_queue(batch_size: int = 5, min_interval_minutes: int = 15) -> dict:
    """Process the publishing queue and publish articles that are ready.

    Fetches articles that are approved/auto-approved, not yet posted, not
    duplicates, with generated text, and whose scheduled_publish_at has
    passed (or is NULL).  Sorts by priority (highest first) then by
    scheduled time (oldest first).

    Args:
        batch_size: Maximum number of articles to publish in this run.
        min_interval_minutes: Overall rate-limiting window in minutes.

    Returns:
        dict with keys:
            - published: number of articles successfully published
            - failed:    number of articles that failed to publish
            - skipped:   number of articles skipped (future scheduled time)
            - total:     total articles considered
    """
    stats = {"published": 0, "failed": 0, "skipped": 0, "total": 0}

    with get_conn() as conn:
        rows = conn.execute(
            """SELECT a.*, s.name AS source_name
               FROM articles a
               JOIN sources s ON a.source_id = s.id
               WHERE a.approval_status IN ('auto', 'approved')
                 AND a.posted = FALSE
                 AND a.is_duplicate = FALSE
                 AND a.generated_post_text IS NOT NULL
               ORDER BY a.publish_priority ASC, a.scheduled_publish_at ASC
               LIMIT %s""",
            (batch_size,),
        ).fetchall()

    articles = list(rows)
    stats["total"] = len(articles)

    if not articles:
        logger.info("Publisher queue: no articles ready to publish")
        return stats

    now = datetime.utcnow()
    min_interval_seconds = min_interval_minutes * 60
    rate_limit_delay = min_interval_seconds / batch_size

    for i, article in enumerate(articles):
        scheduled = article.get("scheduled_publish_at")

        # Skip articles whose scheduled time hasn't arrived yet
        if scheduled is not None and scheduled > now:
            stats["skipped"] += 1
            logger.info(
                "Skipping article {id} — scheduled at {sched} (future)",
                id=article["id"],
                sched=scheduled,
            )
            continue

        # Rate-limit: delay between articles
        if i > 0 and rate_limit_delay > 0:
            time.sleep(rate_limit_delay)

        try:
            ok = poster.publish_article(article)
        except Exception as e:
            logger.error(
                "Publisher queue: exception publishing article {id}: {e}",
                id=article["id"],
                e=e,
            )
            ok = False

        if ok:
            # Mark with published_at_tg timestamp
            with get_conn() as conn:
                conn.execute(
                    "UPDATE articles SET published_at_tg = NOW() WHERE id = %s",
                    (article["id"],),
                )
            stats["published"] += 1
            logger.info(
                "Publisher queue: published article {id}",
                id=article["id"],
            )
        else:
            stats["failed"] += 1
            logger.warning(
                "Publisher queue: failed to publish article {id}",
                id=article["id"],
            )

    logger.info(
        "Publisher queue done: {published} published, {failed} failed, "
        "{skipped} skipped out of {total}",
        **stats,
    )
    return stats


def schedule_article(article_id: int, priority: int = 5) -> bool:
    """Set the scheduled publish time and priority for an article.

    Args:
        article_id: ID of the article to schedule.
        priority:   Priority for the article (1 = highest, 10 = lowest).

    Returns:
        True if the article was updated, False if no matching article found.
    """
    publish_at = get_next_publish_time(priority)
    with get_conn() as conn:
        cur = conn.execute(
            """UPDATE articles
               SET scheduled_publish_at = %s, publish_priority = %s
               WHERE id = %s""",
            (publish_at, priority, article_id),
        )
        updated = cur.rowcount > 0

    if updated:
        logger.info(
            "Scheduled article {id} — priority {prio}, publish at {at}",
            id=article_id,
            prio=priority,
            at=publish_at,
        )
    else:
        logger.warning(
            "schedule_article: article {id} not found", id=article_id
        )
    return updated
