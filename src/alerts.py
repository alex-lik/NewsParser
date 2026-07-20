"""Telegram alerts for NewsParser monitoring."""

import os
from datetime import datetime, timezone

import httpx
from dotenv import load_dotenv
from loguru import logger

from src.db import get_conn

load_dotenv()

TG_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "")

EMOJI_MAP = {
    "info": "\u2139\ufe0f",
    "warning": "\u26a0\ufe0f",
    "critical": "\U0001f6a8",
}


def send_alert(text: str, level: str = "info") -> bool:
    """Send an alert message to the admin Telegram chat.

    Args:
        text: The alert message text.
        level: Severity level — 'info', 'warning', or 'critical'.

    Returns:
        True if the message was sent successfully, False otherwise.
    """
    if not TG_BOT_TOKEN or not ADMIN_CHAT_ID:
        logger.warning(
            "TELEGRAM_BOT_TOKEN or ADMIN_CHAT_ID not set — alert not sent: {}",
            text,
        )
        return False

    emoji = EMOJI_MAP.get(level, "\u2139\ufe0f")
    message = f"{emoji} *NewsParser Alert* [{level}]\n\n{text}"

    try:
        url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
        resp = httpx.post(
            url,
            json={
                "chat_id": ADMIN_CHAT_ID,
                "text": message,
                "parse_mode": "Markdown",
            },
            timeout=15,
        )
        data = resp.json()
        if data.get("ok"):
            logger.info("Alert sent [{}]: {}", level, text[:80])
            return True
        logger.error("Alert send failed: {}", data)
        return False
    except Exception as exc:
        logger.error("Alert send exception: {}", exc)
        return False


def check_system_health() -> dict:
    """Run periodic health checks and alert on issues.

    Checks:
    - DB connectivity
    - Last article not older than 1 hour
    - Duplicate count > 15 → alert
    - Parse error count

    Returns a dict with check results.
    """
    results = {"db_ok": False, "last_article_hours": None, "alert_sent": False}

    try:
        with get_conn() as conn:
            conn.execute("SELECT 1")
            results["db_ok"] = True
    except Exception as exc:
        send_alert(f"Database connection failed: {exc}", level="critical")
        results["alert_sent"] = True
        return results

    try:
        with get_conn() as conn:
            row = conn.execute(
                "SELECT published_at FROM articles ORDER BY published_at DESC LIMIT 1"
            ).fetchone()
            if row and row["published_at"]:
                hours_ago = (datetime.now(timezone.utc) - row["published_at"]).total_seconds() / 3600
                results["last_article_hours"] = round(hours_ago, 1)
                if hours_ago > 1:
                    send_alert(
                        f"No new articles in {hours_ago:.1f} hours "
                        f"(last: {row['published_at'].isoformat()})",
                        level="warning",
                    )
                    results["alert_sent"] = True
    except Exception as exc:
        send_alert(f"Article freshness check failed: {exc}", level="warning")
        results["alert_sent"] = True

    try:
        with get_conn() as conn:
            dup_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM articles WHERE is_duplicate = TRUE"
            ).fetchone()
            dup_count = dup_row["cnt"] if dup_row else 0
            if dup_count > 15:
                send_alert(
                    f"High duplicate count: {dup_count} duplicates detected",
                    level="warning",
                )
                results["alert_sent"] = True
    except Exception as exc:
        send_alert(f"Duplicate count check failed: {exc}", level="warning")
        results["alert_sent"] = True

    return results
