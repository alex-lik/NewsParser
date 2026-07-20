"""Telegram alerts for NewsParser monitoring."""

import os

import httpx
from dotenv import load_dotenv
from loguru import logger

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
