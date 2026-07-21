"""Telegram publisher for approved articles."""

import os

import httpx
from dotenv import load_dotenv
from loguru import logger

from src import db
from src.alerts import send_alert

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


def get_article_topics(article_id: int) -> list[dict]:
    """Return topics assigned to an article (via article_topics JOIN topics)."""
    with db.get_conn() as conn:
        rows = conn.execute(
            """SELECT t.id, t.name, t.display_name, t.channel_id, t.priority
               FROM article_topics at
               JOIN topics t ON at.topic_id = t.id
               WHERE at.article_id = %s
               ORDER BY t.priority""",
            (article_id,),
        ).fetchall()
    return list(rows)


def get_topic_channel_id(topic_id: int) -> str | None:
    """Return the channel_id for a given topic, or None if not set."""
    with db.get_conn() as conn:
        row = conn.execute(
            "SELECT channel_id FROM topics WHERE id = %s",
            (topic_id,),
        ).fetchone()
    return row["channel_id"] if row else None


def _send_text(text: str, channel_id: str) -> bool:
    """Send a text message to a specific Telegram channel. Returns True on success."""
    if not TG_BOT_TOKEN or not channel_id:
        logger.warning("TELEGRAM_BOT_TOKEN or channel_id not set, skipping")
        return False

    try:
        resp = httpx.post(
            f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": channel_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            },
            timeout=30,
        )
        data = resp.json()
        if data.get("ok"):
            return True
        logger.error("TG API error for {ch}: {e}", ch=channel_id, e=data)
        return False
    except Exception as e:
        logger.error("TG publish to {ch} failed: {e}", ch=channel_id, e=e)
        return False


def _send_photo(photo_url: str, caption: str, channel_id: str) -> bool:
    """Send a photo message to a specific Telegram channel. Returns True on success."""
    if not TG_BOT_TOKEN or not channel_id:
        logger.warning("TELEGRAM_BOT_TOKEN or channel_id not set, skipping")
        return False

    try:
        resp = httpx.post(
            f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendPhoto",
            json={
                "chat_id": channel_id,
                "photo": photo_url,
                "caption": caption,
                "parse_mode": "HTML",
            },
            timeout=30,
        )
        data = resp.json()
        if data.get("ok"):
            return True
        logger.error("TG sendPhoto error for {ch}: {e}", ch=channel_id, e=data)
        return False
    except Exception as e:
        logger.error("TG sendPhoto to {ch} failed: {e}", ch=channel_id, e=e)
        return False


def post_to_telegram(text: str, channel_id: str | None = None) -> bool:
    """Send a text message to the Telegram channel. Returns True on success."""
    target = channel_id or TG_CHANNEL_ID
    if not TG_BOT_TOKEN or not target:
        logger.warning("TELEGRAM_BOT_TOKEN or TELEGRAM_CHANNEL_ID not set, skipping")
        return False
    return _send_text(text, target)


def post_photo_to_telegram(photo_url: str, caption: str, channel_id: str | None = None) -> bool:
    """Send a photo message to the Telegram channel. Returns True on success."""
    target = channel_id or TG_CHANNEL_ID
    if not TG_BOT_TOKEN or not target:
        logger.warning("TELEGRAM_BOT_TOKEN or TELEGRAM_CHANNEL_ID not set, skipping")
        return False
    return _send_photo(photo_url, caption, target)


def _resolve_channel_ids(article_id: int) -> list[str | None]:
    """Determine which channel(s) an article should be posted to.

    Returns a list of channel_ids from the article's topics.
    Filters out topics with null channel_id.
    If no topics or all channel_ids are null, returns [None] (default channel).
    """
    topics = get_article_topics(article_id)
    channels: list[str | None] = []
    for t in topics:
        ch = t.get("channel_id")
        if ch:
            channels.append(ch)
    if not channels:
        channels.append(None)
    return channels


def publish_article(article: dict) -> bool:
    """Send article to Telegram channel(s) based on topic routing, then mark posted.

    For each topic with a non-null channel_id, sends to that channel.
    If no topics or all channel_ids are null, falls back to TG_CHANNEL_ID.
    Returns True if at least one send succeeded.
    """
    post_text = article.get("generated_post_text") or format_post(article)
    image_url = article.get("image_url")
    article_id = article["id"]

    # Only publish canonical articles from event clusters
    cluster_id = article.get("event_cluster_id")
    if cluster_id and not article.get("is_canonical"):
        logger.info(
            "Skipping article {} — non-canonical in cluster {}",
            article_id, cluster_id,
        )
        return False

    channels = _resolve_channel_ids(article_id)

    successes: list[str] = []
    failures: list[str] = []
    for ch in channels:
        target = ch or TG_CHANNEL_ID
        if image_url:
            ok = _send_photo(photo_url=image_url, caption=post_text, channel_id=target)
        else:
            ok = _send_text(text=post_text, channel_id=target)
        if ok:
            successes.append(target)
        else:
            failures.append(target)

    if failures:
        logger.error(
            "Partial publish for article {id}: succeeded={ok} failed={fail}",
            id=article_id, ok=successes, fail=failures,
        )
    if successes:
        db.approve_article(article_id)
        logger.info("Published article {id}: {title}", id=article_id, title=article.get("title", "")[:60])
        return True
    logger.warning("Failed to publish article {id}", id=article_id)
    send_alert(f"Failed to publish article {article_id}", level="warning")
    return False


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
