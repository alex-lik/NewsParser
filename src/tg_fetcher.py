"""Feature 9: Telegram channel source fetcher.

Fetches posts from Telegram channels via Telethon and feeds them into the
same DB pipeline as RSS sources. Each TG channel is registered as a source
with `source_type='tg'` and `rss_url` containing the @channel_username.

Requires Telethon session at /home/dev/tg_invite_parser/accounts/.
Falls back to RSS-only mode if Telethon is not available.
"""

import asyncio
import re
from datetime import datetime

from loguru import logger

from src import db
from src.alerts import send_alert


def _extract_channel_username(url: str) -> str | None:
    """Extract @channel_username or channel name from a TG URL or username."""
    if not url:
        return None
    url = url.strip()
    if url.startswith("@"):
        return url[1:]
    # https://t.me/channel_name
    m = re.match(r"https?://t\.me/([^/\s]+)", url)
    if m:
        return m.group(1)
    # Bare channel name
    if re.match(r"^[a-zA-Z][a-zA-Z0-9_]{4,}$", url):
        return url
    return None


def _fetch_tg_channel(channel: str, limit: int = 20) -> list[dict]:
    """Fetch recent posts from a Telegram channel via Telethon.

    Returns list of dicts: {title, text, date, image_url, channel}
    """
    try:
        from parser.tg import _client, _fetch
    except ImportError:
        logger.warning("parser.tg module not available — skipping TG sources")
        return []

    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        posts = loop.run_until_complete(_fetch(f"@{channel}"))
        loop.close()
        return posts
    except Exception as exc:
        logger.error("TG fetch failed for @{}: {}", channel, exc)
        return []


def _derive_title_from_text(text: str) -> str:
    """Extract a title from a Telegram post (first line or first 80 chars)."""
    if not text:
        return ""
    lines = text.strip().split("\n")
    first = lines[0].strip()
    if len(first) > 80:
        return first[:77] + "..."
    if first and not first.startswith(("#", "@", "http")):
        return first
    # Fallback: first 80 chars of full text
    return text.strip()[:80] + ("..." if len(text) > 80 else "")


def fetch_tg_sources() -> dict:
    """Fetch all active Telegram-channel sources and save new articles.

    Sources are identified by `source_type='tg'` in the sources table.
    The `rss_url` field holds the @channel_username or t.me link.

    Returns:
        dict with found, saved, skipped, failed counts.
    """
    stats = {"found": 0, "saved": 0, "skipped": 0, "failed": 0}

    with db.get_conn() as conn:
        tg_sources = conn.execute(
            "SELECT id, name, rss_url, lang FROM sources WHERE source_type = 'tg' AND is_active = TRUE"
        ).fetchall()

    if not tg_sources:
        logger.info("No active TG sources configured")
        return stats

    logger.info("Fetching {} TG channel sources", len(tg_sources))

    for source in tg_sources:
        source_id = source["id"]
        source_name = source["name"]
        channel_url = source["rss_url"] or source_name
        lang = source.get("lang", "ru")

        channel = _extract_channel_username(channel_url)
        if not channel:
            logger.warning("Cannot parse TG channel from '{}' for source {}", channel_url, source_name)
            stats["failed"] += 1
            continue

        logger.info("Fetching TG channel @{}", channel)
        posts = _fetch_tg_channel(channel, limit=20)

        if not posts:
            logger.warning("No posts fetched from @{}", channel)
            stats["failed"] += 1
            continue

        for post in posts:
            stats["found"] += 1
            text = post.get("text", "")
            if not text or len(text) < 50:
                stats["skipped"] += 1
                continue

            title = _derive_title_from_text(text)
            date_str = post.get("date")
            image_url = post.get("image_url")

            # TG posts don't have URLs — use a synthetic URL for dedup
            synthetic_url = f"https://t.me/{channel}/{post.get('msg_id', hash(text))}"

            article_id = db.insert_article(
                source_id=source_id,
                url=synthetic_url,
                title=title,
                content_clean=text,
                published_at=date_str,
                language=lang,
                image_url=image_url,
            )

            if article_id is not None:
                stats["saved"] += 1
            else:
                stats["skipped"] += 1

        db.update_last_fetched(source_id)
        logger.info(
            "TG source @{}: {} saved / {} total posts",
            channel, stats["saved"], len(posts),
        )

    logger.info(
        "TG fetch done: {} found, {} saved, {} skipped, {} failed",
        **stats,
    )
    return stats
