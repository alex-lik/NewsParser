"""Hybrid approval system for NewsParser articles.

Provides both manual and automatic approval workflows:
- queue_for_approval: sets article to pending with deadline
- approve_article: manually approve
- reject_article: manually reject
- process_auto_approve: auto-approve expired deadlines
- get_pending_approval: list pending articles
"""

from datetime import datetime, timedelta, timezone

from loguru import logger

from src import db
from src.publisher_queue import calculate_priority, schedule_article


def should_force_moderation(article: dict) -> bool:
    """Check if an article should be force-moderated based on source tier.

    Returns True when source_tier >= 4, meaning the article needs
    manual review before publishing regardless of auto-approval rules.
    """
    return article.get("source_tier", 3) >= 4


def approve_and_schedule(article_id: int, priority: int | None = None) -> bool:
    """Approve an article and schedule it in the publisher queue.

    Calculates priority if not provided, then sets scheduled_publish_at
    and approval_status to 'scheduled'.

    Returns True on success, False on failure.
    """
    try:
        if priority is None:
            with db.get_conn() as conn:
                row = conn.execute(
                    "SELECT * FROM articles WHERE id = %s", (article_id,)
                ).fetchone()
            if not row:
                logger.error("Article {} not found for schedule", article_id)
                return False
            priority = calculate_priority(row)
        ok = schedule_article(article_id, priority)
        if ok:
            db.set_approval_status(article_id, "scheduled")
            logger.info(
                "Article {} approved and scheduled with priority {}",
                article_id, priority,
            )
        return ok
    except Exception as exc:
        logger.error("Failed to approve_and_schedule article {}: {}", article_id, exc)
        return False


def queue_for_approval(article_id: int) -> bool:
    """Set article status to pending with a 45-minute deadline.

    Returns True on success, False on failure.
    """
    deadline = datetime.now(timezone.utc) + timedelta(minutes=45)
    try:
        db.set_approval_status(article_id, "pending", deadline)
        logger.info(
            "Article {} queued for approval, deadline {}",
            article_id,
            deadline.isoformat(),
        )
        try:
            from src.admin_bot import notify_admin_sync

            with db.get_conn() as conn:
                row = conn.execute(
                    "SELECT title, generated_post_text FROM articles WHERE id = %s",
                    (article_id,),
                ).fetchone()
            if row:
                title = row.get("title") or "Без заголовка"
                post_preview = (row.get("generated_post_text") or "")[:500]
                notify_admin_sync(article_id, title, post_preview)
        except Exception as exc:
            logger.error("Failed to notify admin for article {}: {}", article_id, exc)
        return True
    except Exception as exc:
        logger.error("Failed to queue article {} for approval: {}", article_id, exc)
        return False


def approve_article(article_id: int) -> bool:
    """Set article status to approved, ready for publishing.

    Returns True on success, False on failure.
    """
    try:
        db.set_approval_status(article_id, "approved")
        logger.info("Article {} approved", article_id)
        return True
    except Exception as exc:
        logger.error("Failed to approve article {}: {}", article_id, exc)
        return False


def reject_article(article_id: int) -> bool:
    """Set article status to rejected.

    Returns True on success, False on failure.
    """
    try:
        db.set_approval_status(article_id, "rejected")
        logger.info("Article {} rejected", article_id)
        return True
    except Exception as exc:
        logger.error("Failed to reject article {}: {}", article_id, exc)
        return False


def process_auto_approve() -> int:
    """Auto-approve articles whose approval deadline has passed.

    Finds articles with status 'pending' and deadline < NOW(),
    sets them to 'approved'.

    Returns count of auto-approved articles.
    """
    try:
        with db.get_conn() as conn:
            rows = conn.execute(
                """UPDATE articles
                   SET approval_status = 'approved'
                   WHERE approval_status = 'pending'
                     AND approval_deadline < NOW()
                   RETURNING id"""
            ).fetchall()
            count = len(rows)
            if count > 0:
                ids = [r["id"] for r in rows]
                logger.info("Auto-approved {} articles: {}", count, ids)
            return count
    except Exception as exc:
        logger.error("Failed to auto-approve articles: {}", exc)
        return 0


def get_pending_approval(limit: int = 20) -> list[dict]:
    """Return articles with status 'pending', ordered by deadline ASC.

    Returns list of article dicts.
    """
    try:
        with db.get_conn() as conn:
            rows = conn.execute(
                """SELECT a.*, s.name AS source_name
                   FROM articles a
                   JOIN sources s ON a.source_id = s.id
                   WHERE a.approval_status = 'pending'
                   ORDER BY a.approval_deadline ASC
                   LIMIT %s""",
                (limit,),
            ).fetchall()
            return list(rows)
    except Exception as exc:
        logger.error("Failed to fetch pending approval articles: {}", exc)
        return []
