import argparse

from config import read_config
from parser.rss import get_feed_data, parse_feed
from parser.tg import get_channel_posts


def collect_rss(urls):
    results = []
    for url in urls:
        print(f"[rss] {url}")
        results.extend(parse_feed(get_feed_data(url)))
    return results


def collect_tg(channels):
    results = []
    for channel in channels:
        print(f"[tg] {channel}")
        try:
            results.extend(get_channel_posts(channel))
        except RuntimeError as e:
            print(f"  ⚠️ Пропущено ({channel}): {e}")
    return results


def main():
    parser = argparse.ArgumentParser(description="NewsParser")
    parser.add_argument(
        "--source",
        choices=["rss", "tg", "all"],
        default="all",
        help="Источник для парсинга (по умолчанию: all)",
    )
    args = parser.parse_args()

    config = read_config()
    all_data = []

    if args.source in ("rss", "all"):
        all_data.extend(collect_rss(config.get("rss") or []))

    if args.source in ("tg", "all"):
        all_data.extend(collect_tg(config.get("tg_channels") or []))

    print(f"Собрано новостей: {len(all_data)}")
    print(all_data)


if __name__ == "__main__":
    main()
