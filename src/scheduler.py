"""APScheduler-based automatic news fetching and publishing scheduler."""

from apscheduler.schedulers.background import BackgroundScheduler
from loguru import logger

from src.approval import process_auto_approve
from src.deduper import mark_duplicates
from src.fetcher import fetch_and_save
from src.poster import publish_approved
from src.post_generator import generate_posts_batch

scheduler = BackgroundScheduler()


def _fetch_job() -> None:
    """Fetch new articles, then run deduplication, clustering, and breaking-news detection."""
    try:
        logger.info("Scheduler: starting fetch job")
        fetch_and_save()
    except Exception as e:
        logger.error("Scheduler: fetch_and_save failed: {e}", e=e)
        return

    try:
        logger.info("Scheduler: starting dedup after fetch")
        mark_duplicates()
    except Exception as e:
        logger.error("Scheduler: mark_duplicates failed: {e}", e=e)

    try:
        logger.info("Scheduler: generating cluster digests (one-post-per-event)")
        from src.cluster_digest import process_cluster_digests
        digest_stats = process_cluster_digests()
        if digest_stats["digested"] > 0:
            logger.info("Scheduler: cluster digests: {}", digest_stats)
    except Exception as e:
        logger.error("Scheduler: cluster_digest failed: {e}", e=e)

    try:
        logger.info("Scheduler: detecting breaking news")
        from src.breaking_news import detect_breaking_news
        breaking_stats = detect_breaking_news()
        if breaking_stats["flagged"] > 0:
            logger.warning("Scheduler: breaking news detected: {}", breaking_stats)
    except Exception as e:
        logger.error("Scheduler: breaking_news detection failed: {e}", e=e)


def _publish_job() -> None:
    """Publish approved articles to Telegram."""
    try:
        logger.info("Scheduler: starting publish job")
        publish_approved()
    except Exception as e:
        logger.error("Scheduler: publish_approved failed: {e}", e=e)


def _generate_job() -> None:
    """Generate posts for new non-duplicate articles."""
    try:
        logger.info("Scheduler: starting post generation job")
        generate_posts_batch()
    except Exception as e:
        logger.error("Scheduler: generate_posts_batch failed: {e}", e=e)


def _approval_job() -> None:
    """Auto-approve articles whose deadline has passed."""
    try:
        count = process_auto_approve()
        if count > 0:
            logger.info("Scheduler: auto-approved {} articles", count)
    except Exception as e:
        logger.error("Scheduler: process_auto_approve failed: {e}", e=e)


def _engagement_job() -> None:
    """Collect engagement metrics and adjust source trust scores."""
    try:
        logger.info("Scheduler: collecting engagement metrics")
        from src.engagement import collect_metrics, adjust_source_trust
        metrics_stats = collect_metrics()
        if metrics_stats["collected"] > 0:
            logger.info("Scheduler: engagement metrics: {}", metrics_stats)

        trust_stats = adjust_source_trust()
        if trust_stats["sources_adjusted"] > 0:
            logger.info("Scheduler: trust adjustments: {}", trust_stats)
    except Exception as e:
        logger.error("Scheduler: engagement job failed: {e}", e=e)


def start() -> None:
    """Add all scheduled jobs and start the background scheduler."""
    scheduler.add_job(
        _fetch_job,
        "interval",
        minutes=20,
        id="fetch_and_dedup",
    )
    scheduler.add_job(
        _publish_job,
        "interval",
        minutes=5,
        id="publish_approved",
    )
    scheduler.add_job(
        _generate_job,
        "interval",
        minutes=3,
        id="generate_posts",
    )
    scheduler.add_job(
        _approval_job,
        "interval",
        minutes=2,
        id="auto_approval",
    )
    # Engagement feedback loop — run every 30 minutes
    scheduler.add_job(
        _engagement_job,
        "interval",
        minutes=30,
        id="engagement_metrics",
    )
    scheduler.start()
    logger.info("Scheduler started (5 jobs: fetch, publish, generate, approval, engagement)")


def shutdown() -> None:
    """Gracefully shut down the scheduler."""
    scheduler.shutdown(wait=False)
    logger.info("Scheduler shut down")
