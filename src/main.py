#!/usr/bin/env python3
"""NewsParser Docker entry point.

Usage:
    python src/main.py [--publish] [--oneshot]
    python -m src.main [--publish] [--oneshot]
"""

import argparse
import os
import signal
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from loguru import logger

from src import db
from src.fetcher import fetch_and_save
from src.deduper import mark_duplicates
from src.poster import publish_approved
from src.scheduler import start as start_scheduler, shutdown as stop_scheduler


def main() -> int:
    parser = argparse.ArgumentParser(description="NewsParser — fetch, dedup, publish")
    parser.add_argument(
        "--publish", action="store_true", help="Also publish approved articles to Telegram"
    )
    parser.add_argument(
        "--pipeline", action="store_true", help="Run fetch → dedup → publish in sequence (no scheduler)"
    )
    parser.add_argument(
        "--oneshot", action="store_true", help="Run pipeline once and exit (no scheduler)"
    )
    parser.add_argument(
        "--digest", action="store_true", help="Run cluster digest (one-post-per-event) and exit"
    )
    parser.add_argument(
        "--breaking", action="store_true", help="Run breaking news detection and exit"
    )
    parser.add_argument(
        "--engagement", action="store_true", help="Collect engagement metrics + adjust trust and exit"
    )
    parser.add_argument(
        "--tg-fetch", action="store_true", help="Fetch from Telegram channel sources only and exit"
    )
    parser.add_argument(
        "--ab-test", action="store_true", help="Run A/B headline generation for pending articles and exit"
    )
    parser.add_argument(
        "--verify-claims", action="store_true", help="Run claim verification for pending articles and exit"
    )
    parser.add_argument(
        "--calendar", action="store_true", help="Show editorial calendar status and exit"
    )
    parser.add_argument(
        "--llm-status", action="store_true", help="Show LLM provider chain health status and exit"
    )
    args = parser.parse_args()

    # --pipeline is an alias for --oneshot --publish
    if args.pipeline:
        args.oneshot = True
        args.publish = True

    # --digest: run cluster digests only
    if args.digest:
        from src.cluster_digest import process_cluster_digests
        logger.info("=== Running cluster digest (one-post-per-event) ===")
        stats = process_cluster_digests()
        print(f"\n--- Cluster Digest ---")
        print(f"Clusters found:   {stats['found']}")
        print(f"Digests created:  {stats['digested']}")
        print(f"Skipped:          {stats['skipped']}")
        print(f"Failed:           {stats['failed']}")
        return 0

    # --breaking: run breaking news detection only
    if args.breaking:
        from src.breaking_news import detect_breaking_news
        logger.info("=== Running breaking news detection ===")
        stats = detect_breaking_news()
        print(f"\n--- Breaking News ---")
        print(f"Clusters checked:   {stats['checked']}")
        print(f"Newly flagged:      {stats['flagged']}")
        print(f"Already flagged:    {stats['already_flagged']}")
        return 0

    # --engagement: collect metrics + adjust trust
    if args.engagement:
        from src.engagement import collect_metrics, adjust_source_trust
        logger.info("=== Running engagement feedback loop ===")
        m_stats = collect_metrics()
        t_stats = adjust_source_trust()
        print(f"\n--- Engagement ---")
        print(f"Articles found:    {m_stats['found']}")
        print(f"Metrics collected: {m_stats['collected']}")
        print(f"Sources adjusted:  {t_stats['sources_adjusted']}")
        print(f"  Boosted:         {t_stats['boosted']}")
        print(f"  Penalized:       {t_stats['penalized']}")
        return 0

    # --tg-fetch: fetch from Telegram channels
    if args.tg_fetch:
        from src.tg_fetcher import fetch_tg_sources
        logger.info("=== Running Telegram channel fetch ===")
        stats = fetch_tg_sources()
        print(f"\n--- Telegram Fetch ---")
        print(f"Posts found:   {stats['found']}")
        print(f"Saved:         {stats['saved']}")
        print(f"Skipped:       {stats['skipped']}")
        print(f"Failed:        {stats['failed']}")
        return 0

    # --ab-test: A/B headline generation
    if args.ab_test:
        from src.ab_headlines import process_ab_headlines
        from src.db import get_conn
        logger.info("=== Running A/B headline generation ===")
        with get_conn() as conn:
            articles = conn.execute(
                """SELECT a.id, a.title, a.content_clean
                   FROM articles a
                   WHERE a.generated_post_text IS NOT NULL
                     AND a.is_duplicate = FALSE
                     AND NOT EXISTS (SELECT 1 FROM ab_headlines ab WHERE ab.article_id = a.id)
                   LIMIT 20"""
            ).fetchall()
        count = 0
        for art in articles:
            result = process_ab_headlines(dict(art))
            if result:
                count += 1
                print(f"  Article {art['id']}: selected \"{result[:60]}...\"")
        print(f"\n--- A/B Headlines ---")
        print(f"Processed: {count}/{len(articles)}")
        return 0

    # --verify-claims: claim verification
    if args.verify_claims:
        from src.claim_verification import verify_article
        from src.db import get_conn
        logger.info("=== Running claim verification ===")
        with get_conn() as conn:
            articles = conn.execute(
                """SELECT a.id, a.title, a.content_clean, a.source_tier, a.is_breaking, a.verification_score
                   FROM articles a
                   WHERE a.generated_post_text IS NOT NULL
                     AND a.is_duplicate = FALSE
                     AND a.verification_score IS NULL
                     AND (a.source_tier <= 3 OR a.is_breaking = TRUE)
                   LIMIT 10"""
            ).fetchall()
        count = 0
        for art in articles:
            result = verify_article(dict(art))
            if result:
                count += 1
                print(f"  Article {art['id']}: score={result.get('score')}, claims={len(result.get('claims', []))}")
        print(f"\n--- Claim Verification ---")
        print(f"Processed: {count}/{len(articles)}")
        return 0

    # --calendar: show editorial calendar status
    if args.calendar:
        from src.editorial_calendar import get_calendar_status, get_next_available_slot
        status = get_calendar_status()
        next_slot = get_next_available_slot()
        print("\n--- Editorial Calendar ---")
        for k, v in status.items():
            print(f"  {k}: {v}")
        if next_slot:
            print(f"  next_available_slot: {next_slot.isoformat()}")
        else:
            print(f"  next_available_slot: now")
        return 0

    # --llm-status: show LLM provider chain status
    if args.llm_status:
        from src.llm_provider import get_provider_status
        status = get_provider_status()
        print("\n--- LLM Provider Chain ---")
        if not status:
            print("  No providers configured")
        for name, health in status.items():
            print(f"  {name}: state={health['state']}, failures={health['failures']}, successes={health['successes']}")
        return 0

    def _shutdown(signum, frame):
        logger.info("Received signal {signum}, shutting down...", signum=signum)
        stop_scheduler()
        sys.exit(0)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    if not args.oneshot:
        start_scheduler()

    logger.info("=== NewsParser pipeline started ===")

    sources_before = len(db.get_sources(active_only=True))

    try:
        logger.info("Step 1/2: Fetching articles...")
        fetch_and_save()
    except Exception as e:
        logger.error("Fetcher failed: {e}", e=e)
        return 1

    articles_after = len(db.get_articles_for_review(limit=99999))

    try:
        logger.info("Step 2/2: Running deduplication...")
        mark_duplicates()
    except Exception as e:
        logger.error("Dedup failed: {e}", e=e)
        return 1

    dup_count = articles_after - len(db.get_articles_for_review(limit=99999))

    print(f"\n--- Summary ---")
    print(f"Sources fetched:  {sources_before}")
    print(f"Articles found:   {articles_after}")
    print(f"Duplicates found: {dup_count}")

    if args.publish:
        try:
            logger.info("Publishing approved articles...")
            stats = publish_approved()
            print(f"Published: {stats['published']}, Failed: {stats['failed']}")
        except Exception as e:
            logger.error("Publisher failed: {e}", e=e)
            return 1

    logger.info("=== Pipeline finished ===")

    if args.oneshot:
        return 0

    logger.info("Scheduler is running. Keeping container alive (Ctrl+C to stop)...")
    try:
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    finally:
        stop_scheduler()
    return 0


if __name__ == "__main__":
    sys.exit(main())
