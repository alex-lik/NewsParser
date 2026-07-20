#!/usr/bin/env python3
"""NewsParser — main entry point.

Usage:
    python main.py --fetch         # Fetch all RSS sources, extract, store in DB
    python main.py --dedup         # Run deduplication on new articles
    python main.py --publish       # Publish approved articles to TG
    python main.py --pipeline      # fetch → dedup → publish
    python main.py --serve         # Launch Streamlit dashboard
    python main.py --source rss    # Legacy: fetch RSS and print to stdout
    python main.py --source tg     # Legacy: fetch TG channels
"""

import argparse
import subprocess
import sys
from pathlib import Path

from loguru import logger

from config import read_config
from storage.db import init_db, insert_article, upsert_source, update_last_fetched
from parser.rss import get_feed_data, parse_feed


def cmd_fetch():
    """Fetch all RSS sources, extract full text, store in SQLite."""
    config = read_config()
    init_db()

    sources = config.get("rss", [])
    if not sources:
        logger.warning("Нет RSS-источников в config.yml")
        return

    for source in sources:
        name = source.get("name", source.get("url", "?"))

        # Support both old format (string URL) and new format (dict)
        if isinstance(source, str):
            rss_url = source
            name = source
            topic = "general"
            lang = "ru"
        else:
            rss_url = source["url"]
            name = source.get("name", rss_url)
            topic = source.get("topic", "general")
            lang = source.get("lang", "ru")

        logger.info("Fetching: {name} ({url})", name=name, url=rss_url)

        feed_data = get_feed_data(rss_url)
        articles = parse_feed(feed_data, fetch_full=True)

        if not articles:
            logger.warning("No articles from {name}", name=name)
            continue

        # Upsert source in DB
        source_id = upsert_source(name, rss_url, topic)

        new_count = 0
        for art in articles:
            aid = insert_article(
                source_id=source_id,
                url=art["url"],
                title=art["title"],
                content_raw=art["content_raw"],
                content_clean=art["content_clean"],
                summary=art["summary"],
                published_at=art["published_at"],
                language=lang,
            )
            if aid:
                new_count += 1

        update_last_fetched(source_id)
        logger.info(
            "Done: {name} — {new} new / {total} total",
            name=name,
            new=new_count,
            total=len(articles),
        )


def cmd_dedup():
    """Run deduplication on new articles."""
    from dedup.deduper import run_dedup

    stats = run_dedup(batch_size=200)
    logger.info(
        "Dedup complete: total={total}, url_dup={url_dup}, "
        "title_dup={title_dup}, new={new}",
        **stats,
    )
    print(f"Дедупликация: всего {stats['total']}, "
          f"дублей URL {stats['url_dup']}, "
          f"дублей по заголовку {stats['title_dup']}, "
          f"новых {stats['new']}")


def cmd_publish():
    """Publish approved articles to Telegram."""
    from publisher.tg_bot import publish_approved

    stats = publish_approved(batch_size=10)
    print(f"Публикация: найдено {stats['found']}, "
          f"опубликовано {stats['published']}, "
          f"пропущено {stats['skipped']}")


def cmd_pipeline():
    """Full pipeline: fetch → dedup → publish."""
    cmd_fetch()
    cmd_dedup()
    cmd_publish()


def cmd_serve():
    """Launch Streamlit dashboard."""
    dashboard_path = Path(__file__).parent / "ui" / "dashboard.py"
    subprocess.run(
        [sys.executable, "-m", "streamlit", "run", str(dashboard_path),
         "--server.port", "8501", "--server.address", "0.0.0.0"],
    )


def cmd_source_rss():
    """Legacy mode: print RSS to stdout (used before DB era)."""
    config = read_config()
    sources = config.get("rss", [])
    for source in sources:
        if isinstance(source, str):
            rss_url = source
        else:
            rss_url = source["url"]
        print(f"[rss] {rss_url}")
        articles = parse_feed(get_feed_data(rss_url), fetch_full=False)
        print(articles)


def cmd_source_tg():
    """Legacy mode: fetch TG channels."""
    config = read_config()
    from parser.tg import get_channel_posts

    channels = config.get("tg_channels") or []
    for channel in channels:
        print(f"[tg] {channel}")
        try:
            posts = get_channel_posts(channel)
            print(posts)
        except RuntimeError as e:
            print(f"  ⚠️ {e}")


def main():
    parser = argparse.ArgumentParser(description="NewsParser — news aggregator")
    parser.add_argument(
        "--fetch", action="store_true", help="Собрать новости из RSS"
    )
    parser.add_argument(
        "--dedup", action="store_true", help="Дедупликация новых статей"
    )
    parser.add_argument(
        "--publish", action="store_true", help="Опубликовать утверждённое в TG"
    )
    parser.add_argument(
        "--pipeline", action="store_true", help="Полный цикл: fetch → dedup → publish"
    )
    parser.add_argument(
        "--serve", action="store_true", help="Запустить Streamlit-дашборд"
    )
    parser.add_argument(
        "--source",
        choices=["rss", "tg"],
        help="(Legacy) Парсить источник и вывести в консоль",
    )
    args = parser.parse_args()

    # Dispatch
    if args.pipeline:
        cmd_pipeline()
    elif args.fetch:
        cmd_fetch()
    elif args.dedup:
        cmd_dedup()
    elif args.publish:
        cmd_publish()
    elif args.serve:
        cmd_serve()
    elif args.source == "rss":
        cmd_source_rss()
    elif args.source == "tg":
        cmd_source_tg()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
