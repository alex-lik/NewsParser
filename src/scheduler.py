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
    """Fetch new articles (RSS + Telegram), then run dedup, clustering, breaking news."""
    try:
        logger.info("Scheduler: starting fetch job")
        fetch_and_save()
    except Exception as e:
        logger.error("Scheduler: fetch_and_save failed: {e}", e=e)

    # Telegram channel sources (Feature 9)
    try:
        from src.tg_fetcher import fetch_tg_sources
        tg_stats = fetch_tg_sources()
        if tg_stats["saved"] > 0:
            logger.info("Scheduler: TG sources fetched: {}", tg_stats)
    except Exception as e:
        logger.error("Scheduler: tg_fetcher failed: {e}", e=e)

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
    """Publish approved articles to Telegram, with multi-channel curation."""
    # Multi-channel curation (Feature 12) — pre-compute routing for pending articles
    try:
        from src.channel_curation import route_article, store_routing_decision
        from src.db import get_conn
        with get_conn() as conn:
            pending = conn.execute(
                """SELECT a.id, a.title, a.content_clean, a.topic_id, a.is_breaking
                   FROM articles a
                   WHERE a.approval_status IN ('auto', 'approved')
                     AND a.posted = FALSE
                     AND NOT EXISTS (
                       SELECT 1 FROM article_channel_routing r WHERE r.article_id = a.id
                     )
                   LIMIT 10"""
            ).fetchall()
        for art in pending:
            routings = route_article(dict(art))
            store_routing_decision(art["id"], routings)
    except Exception as e:
        logger.error("Scheduler: channel curation failed: {e}", e=e)

    try:
        logger.info("Scheduler: starting publish job")
        publish_approved()
    except Exception as e:
        logger.error("Scheduler: publish_approved failed: {e}", e=e)


def _generate_job() -> None:
    """Generate posts and A/B headlines for new non-duplicate articles."""
    try:
        logger.info("Scheduler: starting post generation job")
        generate_posts_batch()
    except Exception as e:
        logger.error("Scheduler: generate_posts_batch failed: {e}", e=e)

    # A/B headline generation (Feature 10) — runs after posts are generated
    try:
        from src.ab_headlines import process_ab_headlines
        from src.db import get_conn
        with get_conn() as conn:
            articles = conn.execute(
                """SELECT a.id, a.title, a.content_clean, a.selected_headline
                   FROM articles a
                   WHERE a.generated_post_text IS NOT NULL
                     AND a.is_duplicate = FALSE
                     AND a.selected_headline IS NULL
                     AND NOT EXISTS (
                       SELECT 1 FROM ab_headlines ab WHERE ab.article_id = a.id
                     )
                   LIMIT 10"""
            ).fetchall()
        for art in articles:
            process_ab_headlines(dict(art))
    except Exception as e:
        logger.error("Scheduler: A/B headlines failed: {e}", e=e)

    # Claim verification (Feature 11) — runs for low-credibility sources
    try:
        from src.claim_verification import verify_article
        from src.db import get_conn
        with get_conn() as conn:
            articles = conn.execute(
                """SELECT a.id, a.title, a.content_clean, a.source_tier, a.is_breaking,
                          a.embedding, a.verification_score
                   FROM articles a
                   WHERE a.generated_post_text IS NOT NULL
                     AND a.is_duplicate = FALSE
                     AND a.verification_score IS NULL
                     AND (a.source_tier <= 3 OR a.is_breaking = TRUE)
                   LIMIT 5"""
            ).fetchall()
        for art in articles:
            verify_article(dict(art))
    except Exception as e:
        logger.error("Scheduler: claim verification failed: {e}", e=e)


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
    logger.info("Scheduler started (5 jobs: fetch+TG, publish+curation, generate+AB+claims, approval, engagement)")


def shutdown() -> None:
    """Gracefully shut down the scheduler."""
    scheduler.shutdown(wait=False)
    logger.info("Scheduler shut down")
