"""Publish approved articles to Telegram channel via Bot API."""

import os

import httpx
from loguru import logger

from storage.db import get_articles_by_status, mark_published

TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN", "")
TG_CHANNEL_ID = os.getenv("TG_CHANNEL_ID", "")


def _send_post(text: str, link: str | None = None) -> bool:
    """Send a text message to the Telegram channel."""
    if not TG_BOT_TOKEN or not TG_CHANNEL_ID:
        logger.warning("TG_BOT_TOKEN or TG_CHANNEL_ID not set. Skipping publish.")
        return False

    message = text
    if link:
        # Add source link at the end
        message += f"\n\n🔗 {link}"

    try:
        resp = httpx.post(
            f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": TG_CHANNEL_ID,
                "text": message,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            },
            timeout=30,
        )
        data = resp.json()
        if data.get("ok"):
            logger.info("Published to TG: {title}", title=text[:60])
            return True
        else:
            logger.error("TG API error: {e}", e=data)
            return False
    except Exception as e:
        logger.error("TG publish failed: {e}", e=e)
        return False


def format_post(article: dict) -> str:
    """Format article as a Telegram post.

    Returns formatted string with emoji header, summary, and source.
    """
    lines = []

    # Header with emoji based on source
    if article.get("source_name"):
        lines.append(f"📰 <b>{article['title']}</b>" if article.get("title") else "")

    # Summary / first paragraph of clean text
    text = article.get("content_clean") or article.get("summary") or ""
    if text:
        # Take first 400 chars, try to end on a sentence
        text = text.strip()
        if len(text) > 400:
            text = text[:397].rsplit(".", 1)[0] + "…"
        lines.append(text)

    # Footer
    source = article.get("source_name", "источник")
    link = article.get("url", "")
    lines.append(f"\n— {source}")

    return "\n\n".join(ln for ln in lines if ln)


def publish_approved(batch_size: int = 10) -> dict:
    """Publish approved articles to Telegram.

    Returns stats dict.
    """
    approved = get_articles_by_status("approved", limit=batch_size)
    stats = {"found": len(approved), "published": 0, "skipped": 0}

    for art in approved:
        post = format_post(art)
        ok = _send_post(post, art.get("url"))
        if ok:
            mark_published(art["id"])
            stats["published"] += 1
        else:
            stats["skipped"] += 1

    logger.info(
        "Publishing done: {published} sent, {skipped} failed",
        published=stats["published"],
        skipped=stats["skipped"],
    )
    return stats


def preview_post(article: dict) -> str:
    """Generate a preview of how the post will look."""
    return format_post(article)
