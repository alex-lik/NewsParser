#!/usr/bin/env python3
"""NewsParser Docker entry point.

Usage:
    python src/main.py [--publish]
    python -m src.main [--publish]
"""

import argparse
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from loguru import logger

from src import db
from src.fetcher import fetch_and_save
from src.deduper import mark_duplicates
from src.poster import publish_approved


def main() -> int:
    parser = argparse.ArgumentParser(description="NewsParser — fetch, dedup, publish")
    parser.add_argument(
        "--publish", action="store_true", help="Also publish approved articles to Telegram"
    )
    args = parser.parse_args()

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
    return 0


if __name__ == "__main__":
    sys.exit(main())
