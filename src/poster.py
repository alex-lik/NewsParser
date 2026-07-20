"""Telegram publisher for approved articles."""

import os

import httpx
from dotenv import load_dotenv
from loguru import logger

from src import db

load_dotenv()

TG_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TG_CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID", "")


def format_post(article: dict) -> str:
    """Format article as an HTML Telegram post."""
    title = article.get("title", "Без заголовка")
    text = article.get("content_clean") or article.get("summary") or ""
    source = article.get("source_name", "источник")
    link = article.get("url", "")

    if text:
        text = text.strip()
        if len(text) > 400:
            cut = text[:400]
            last_period = cut.rfind(".")
            if last_period > 300:
                text = cut[: last_period + 1]
            else:
                text = cut.rstrip() + "…"

    lines = [
        f"<b>{title}</b>",
        "",
        text,
        "",
        f"— {source}",
        f"🔗 {link}",
    ]
    return "\n\n".join(line for line in lines if line is not None)


def post_to_telegram(text: str) -> bool:
    """Send a text message to the Telegram channel. Returns True on success."""
    if not TG_BOT_TOKEN or not TG_CHANNEL_ID:
        logger.warning("TELEGRAM_BOT_TOKEN or TELEGRAM_CHANNEL_ID not set, skipping")
        return False

    try:
        resp = httpx.post(
            f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": TG_CHANNEL_ID,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            },
            timeout=30,
        )
        data = resp.json()
        if data.get("ok"):
            return True
        logger.error("TG API error: {e}", e=data)
        return False
    except Exception as e:
        logger.error("TG publish failed: {e}", e=e)
        return False


def post_photo_to_telegram(photo_url: str, caption: str) -> bool:
    """Send a photo message to the Telegram channel. Returns True on success."""
    if not TG_BOT_TOKEN or not TG_CHANNEL_ID:
        logger.warning("TELEGRAM_BOT_TOKEN or TELEGRAM_CHANNEL_ID not set, skipping")
        return False

    try:
        resp = httpx.post(
            f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendPhoto",
            json={
                "chat_id": TG_CHANNEL_ID,
                "photo": photo_url,
                "caption": caption,
                "parse_mode": "HTML",
            },
            timeout=30,
        )
        data = resp.json()
        if data.get("ok"):
            return True
        logger.error("TG sendPhoto error: {e}", e=data)
        return False
    except Exception as e:
        logger.error("TG sendPhoto failed: {e}", e=e)
        return False


def publish_article(article: dict) -> bool:
    """Send article to Telegram and mark as posted. Returns success bool."""
    post_text = article.get("generated_post_text") or format_post(article)
    image_url = article.get("image_url")

    if image_url:
        ok = post_photo_to_telegram(photo_url=image_url, caption=post_text)
    else:
        ok = post_to_telegram(post_text)

    if ok:
        db.approve_article(article["id"])
        logger.info("Published article {id}: {title}", id=article["id"], title=article.get("title", "")[:60])
    else:
        logger.warning("Failed to publish article {id}", id=article["id"])
    return ok


def publish_approved(batch_size: int = 10) -> dict:
    """Get articles with generated posts and publish each one.

    Returns stats dict with published/failed counts.
    """
    articles = db.get_articles_to_publish(limit=batch_size)
    stats = {"published": 0, "failed": 0}

    for art in articles:
        ok = publish_article(art)
        if ok:
            stats["published"] += 1
        else:
            stats["failed"] += 1

    logger.info(
        "Publish run done: {published} published, {failed} failed",
        published=stats["published"],
        failed=stats["failed"],
    )
    return stats
