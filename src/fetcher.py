"""RSS news fetcher with trafilatura full-text extraction.

Two entry points:
- fetch_and_save(): iterate ALL active sources. Used by the dashboard.
- fetch_one_source(source, progress_cb=None): process exactly one source.
  Used by scripts/scheduled_fetch.py to drive per-source cron schedules.
"""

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


def fetch_one_source(source: dict, progress_cb=None) -> int:
    """Fetch + extract + save a single source.

    Args:
        source: a row from db.get_sources() (must have id, name, rss_url, lang).
        progress_cb: optional callable(progress: float, message: str).
            Progress is 0..1 for THIS source's slot only.

    Returns:
        Number of newly inserted articles.
    """
    def _report(p: float, msg: str) -> None:
        if progress_cb is not None:
            try:
                progress_cb(p, msg)
            except Exception as exc:
                logger.debug("progress_cb raised: {}", exc)

    source_id = source["id"]
    source_name = source["name"]
    rss_url = source["rss_url"]
    lang = source.get("lang", "ru")

    logger.info("Fetching {name} ({url})", name=source_name, url=rss_url)

    try:
        feed = feedparser.parse(rss_url)
    except Exception as e:
        logger.error("Failed to parse feed {name}: {e}", name=source_name, e=e)
        send_alert(
            f"RSS parse failed for {source_name}: {e}",
            level="warning",
        )
        _report(1.0, f"ошибка: {e}")
        return 0

    # Check for feedparser-level errors (bozo bit).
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
        _report(1.0, "нет записей")
        return 0

    for entry_idx, entry in enumerate(entries):
        url = entry.get("link")
        if not url:
            continue

        title = entry.get("title")
        published_at = entry.get("published") or entry.get("updated")

        # Per-article progress: 25..95% of slot goes to articles
        art_p = 0.25 + 0.7 * (entry_idx / max(total, 1))
        _report(art_p, f"статья {entry_idx + 1}/{total}")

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
    _report(1.0, f"готово: +{new_count} новых")
    return new_count


def fetch_and_save(progress_cb=None) -> None:
    """Main fetcher: iterate ALL active sources.

    Use this from the dashboard when you want a global pull.
    For per-source scheduled fetches, use scripts/scheduled_fetch.py
    which calls fetch_one_source() directly.

    Args:
        progress_cb: Optional callable(progress: float, message: str).
            progress is a float in [0.0, 1.0] for the WHOLE run.
    """
    sources = db.get_sources(active_only=True)
    logger.info("Starting fetch for {n} active sources", n=len(sources))

    total_sources = max(len(sources), 1)

    def _report(progress: float, message: str) -> None:
        if progress_cb is not None:
            try:
                progress_cb(progress, message)
            except Exception as exc:
                logger.debug("progress_cb raised: {}", exc)

    _report(0.0, f"Начинаю парсинг {len(sources)} источников…")

    for src_idx, source in enumerate(sources):
        source_name = source["name"]
        base = src_idx / total_sources
        slot = 1.0 / total_sources

        def _src_progress(p: float, msg: str) -> None:
            _report(base + p * slot * 0.95, f"[{src_idx + 1}/{len(sources)}] {source_name}: {msg}")

        _src_progress(0.0, "загрузка RSS")
        fetch_one_source(source, progress_cb=_src_progress)

    _report(1.0, "Парсинг завершён")
