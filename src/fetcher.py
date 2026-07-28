"""RSS news fetcher with trafilatura full-text extraction."""

import feedparser
from loguru import logger
from trafilatura import extract, fetch_url

from src import db
from src.media import extract_images_from_rss, get_main_image
from src.alerts import send_alert


def _feed_summary(entry: dict) -> str | None:
    """Get text content from feed entry as fallback."""
    if entry.get("content"):
        for c in entry["content"]:
            if c.get("value"):
                return c["value"]
    if entry.get("summary_detail") and entry["summary_detail"].get("value"):
        return entry["summary_detail"]["value"]
    if entry.get("summary"):
        return entry["summary"]
    return None


def fetch_and_save(progress_cb=None) -> None:
    """Main fetcher: iterate active sources, fetch RSS, extract full text, save to DB.

    Args:
        progress_cb: Optional callable(progress: float, message: str) for
            reporting live progress. Used by the Streamlit dashboard.
            progress is a float in [0.0, 1.0]; message is a human-readable status.
    """
    sources = db.get_sources(active_only=True)
    logger.info("Starting fetch for {n} active sources", n=len(sources))

    total_sources = max(len(sources), 1)

    def _report(progress: float, message: str) -> None:
        if progress_cb is not None:
            try:
                progress_cb(progress, message)
            except Exception as exc:  # never let a UI callback break the fetch
                logger.debug("progress_cb raised: {}", exc)

    _report(0.0, f"Начинаю парсинг {len(sources)} источников…")

    for src_idx, source in enumerate(sources):
        source_id = source["id"]
        source_name = source["name"]
        rss_url = source["rss_url"]
        lang = source.get("lang", "ru")

        logger.info("Fetching {name} ({url})", name=source_name, url=rss_url)

        # Reserve a slot per source: each source spans (src_idx)/total to (src_idx+1)/total
        base = src_idx / total_sources
        slot = 1.0 / total_sources

        def _src_progress(p: float, msg: str) -> None:
            # p is 0..1 within this source
            _report(base + p * slot * 0.95, f"[{src_idx + 1}/{len(sources)}] {source_name}: {msg}")

        _src_progress(0.0, "загрузка RSS")

        try:
            feed = feedparser.parse(rss_url)
        except Exception as e:
            logger.error("Failed to parse feed {name}: {e}", name=source_name, e=e)
            send_alert(
                f"RSS parse failed for {source_name}: {e}",
                level="warning",
            )
            _src_progress(1.0, f"ошибка: {e}")
            continue

        # Check for feedparser-level errors (bozo bit)
        # Note: bozo=True is common (encoding/entity issues) but feed still parses.
        # Only log, don't alert to TG unless entries are actually empty.
        if feed.bozo and feed.bozo_exception:
            logger.warning(
                "Feed {name} has bozo error (may be non-fatal): {e}",
                name=source_name, e=feed.bozo_exception,
            )

        entries = feed.get("entries", [])[:30]
        new_count = 0
        total = len(entries)

        if total == 0:
            _src_progress(1.0, "нет записей")
            continue

        for entry_idx, entry in enumerate(entries):
            url = entry.get("link")
            if not url:
                continue

            title = entry.get("title")
            published_at = entry.get("published") or entry.get("updated")

            # Per-article progress: 70% of source slot goes to articles, 25% to RSS load
            art_p = 0.25 + 0.7 * (entry_idx / max(total, 1))
            _src_progress(art_p, f"статья {entry_idx + 1}/{total}")

            content_clean = None
            try:
                downloaded = fetch_url(url)
                if downloaded:
                    content_clean = extract(
                        downloaded,
                        include_comments=False,
                        include_tables=False,
                        output_format="txt",
                    )
            except Exception as e:
                logger.warning("trafilatura failed for {url}: {e}", url=url, e=e)

            if not content_clean:
                content_clean = _feed_summary(entry)

            image_url = None
            rss_images = extract_images_from_rss(entry)
            if rss_images:
                image_url = rss_images[0]
            else:
                try:
                    image_url = get_main_image(url)
                except Exception as e:
                    logger.warning("Image extraction failed for {url}: {e}", url=url, e=e)

            article_id = db.insert_article(
                source_id=source_id,
                url=url,
                title=title,
                content_clean=content_clean,
                published_at=published_at,
                language=lang,
                image_url=image_url,
            )

            if article_id is not None:
                new_count += 1

        db.update_last_fetched(source_id)
        logger.info(
            "Source {name}: {new} new / {total} total entries",
            name=source_name,
            new=new_count,
            total=total,
        )
        _src_progress(1.0, f"готово: +{new_count} новых")

    _report(1.0, "Парсинг завершён")
