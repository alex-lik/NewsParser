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
    args = parser.parse_args()

    # --pipeline is an alias for --oneshot --publish
    if args.pipeline:
        args.oneshot = True
        args.publish = True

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
