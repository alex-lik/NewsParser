"""Admin Telegram bot for NewsParser — monitoring and mode control."""

import os
import sys

from loguru import logger
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

from src.db import get_conn

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# --- current mode state ---------------------------------------------------
_current_mode: str = "semi"  # "semi" | "auto"

COMMANDS_HELP = (
    "/start  — this help message\n"
    "/mode   — show / toggle approval mode\n"
    "/stats  — system statistics"
)


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send welcome message."""
    await update.message.reply_text(
        "NewsParser Admin Bot\n\n"
        "Available commands:\n" + COMMANDS_HELP
    )


async def cmd_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show current mode and toggle on /mode call."""
    global _current_mode

    # If any argument is passed (e.g. /mode auto), set directly
    arg = (context.args or [None])[0]
    if arg in ("semi", "auto"):
        _current_mode = arg
    else:
        # Toggle
        _current_mode = "auto" if _current_mode == "semi" else "semi"

    await update.message.reply_text(f"Current mode: {_current_mode}")


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show system statistics from the database."""
    try:
        with get_conn() as conn:
            total = conn.execute("SELECT COUNT(*) AS cnt FROM articles").fetchone()["cnt"]

            today = conn.execute(
                "SELECT COUNT(*) AS cnt FROM articles WHERE published_at::date = CURRENT_DATE"
            ).fetchone()["cnt"]

            pending = conn.execute(
                "SELECT COUNT(*) AS cnt FROM articles WHERE approval_status = 'pending'"
            ).fetchone()["cnt"]

            published = conn.execute(
                "SELECT COUNT(*) AS cnt FROM articles WHERE posted = TRUE"
            ).fetchone()["cnt"]

            active_sources = conn.execute(
                "SELECT COUNT(*) AS cnt FROM sources WHERE active = TRUE"
            ).fetchone()["cnt"]
    except Exception as exc:
        logger.error("Failed to query stats: {}", exc)
        await update.message.reply_text("Error fetching stats. Check logs.")
        return

    text = (
        f"Articles total: {total}\n"
        f"Today:           {today}\n"
        f"Pending approval:{pending}\n"
        f"Published:       {published}\n"
        f"Active sources:  {active_sources}\n"
        f"Mode:            {_current_mode}"
    )
    await update.message.reply_text(text)


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def _build_app() -> Application:
    """Build and configure the Application instance."""
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("mode", cmd_mode))
    app.add_handler(CommandHandler("stats", cmd_stats))
    return app


def run_bot_async() -> Application:
    """Start the bot in non-blocking mode (for scheduler integration).

    Returns the Application instance so the caller can keep a reference.
    """
    if not BOT_TOKEN:
        logger.warning("TELEGRAM_BOT_TOKEN not set — admin bot disabled")
        return None

    app = _build_app()
    app.run_polling(drop_pending_updates=True)
    logger.info("Admin bot started (polling, non-blocking)")
    return app


def run_bot() -> None:
    """Start the bot in blocking mode (standalone script usage)."""
    if not BOT_TOKEN:
        logger.warning("TELEGRAM_BOT_TOKEN not set — admin bot disabled")
        return

    app = _build_app()
    logger.info("Admin bot starting (polling, blocking)")
    app.run_polling(drop_pending_updates=True)


# ---------------------------------------------------------------------------
# CLI entry-point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    run_bot()
