"""Admin Telegram bot for NewsParser — monitoring and mode control."""

import asyncio
import os
import sys

from loguru import logger
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    ConversationHandler,
    filters,
)

from src.db import get_conn, set_approval_status, save_generated_post
from src.approval import get_pending_approval
from src import style_manager

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
# News are published to TELEGRAM_CHANNEL_ID; admin notifications go to ADMIN_CHAT_ID.
NEWS_CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID", "")
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "")

# --- current mode state ---------------------------------------------------
_current_mode: str = "semi"  # "semi" | "auto"

COMMANDS_HELP = (
    "/start    — this help message\n"
    "/mode     — show / toggle approval mode\n"
    "/stats    — system statistics\n"
    "/review   — review pending articles\n"
    "/styles   — list all styles with versions\n"
    "/setstyle — assign a style to a topic\n"
    "/viewstyle — show full style details"
)

WAITING_EDIT_TEXT = 1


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


async def cmd_review(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show pending approval articles with inline action buttons."""
    try:
        pending = get_pending_approval(limit=5)
    except Exception as exc:
        logger.error("Failed to fetch pending articles: {}", exc)
        await update.message.reply_text("Error fetching pending articles. Check logs.")
        return

    if not pending:
        await update.message.reply_text("No articles pending approval.")
        return

    for article in pending:
        article_id = article["id"]
        title = article.get("title") or "Без заголовка"
        source = article.get("source_name") or "Неизвестный источник"
        deadline = article.get("approval_deadline")
        deadline_str = deadline.strftime("%Y-%m-%d %H:%M UTC") if deadline else "нет"

        post_text = article.get("generated_post_text") or ""
        preview = post_text[:200] + ("..." if len(post_text) > 200 else "")
        if not preview:
            preview = "(текст не сгенерирован)"

        card = (
            f"📰 {title}\n"
            f"Источник: {source}\n"
            f"Дедлайн: {deadline_str}\n\n"
            f"{preview}"
        )

        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✅ Одобрить", callback_data=f"approve_{article_id}"),
                InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_{article_id}"),
            ],
            [
                InlineKeyboardButton("✏️ Редактировать", callback_data=f"edit_{article_id}"),
            ],
        ])

        await update.message.reply_text(card, reply_markup=keyboard)


async def cb_approve(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle approve button callback."""
    query = update.callback_query
    article_id = int(query.data.split("_")[1])
    try:
        set_approval_status(article_id, "approved")
        logger.info("Article {} approved via bot", article_id)
        await query.answer("Статья одобрена ✅")
        await query.edit_message_text(
            query.message.text + "\n\n✅ Одобрено"
        )
    except Exception as exc:
        logger.error("Failed to approve article {}: {}", article_id, exc)
        await query.answer("Ошибка при одобрении")


async def cb_reject(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle reject button callback."""
    query = update.callback_query
    article_id = int(query.data.split("_")[1])
    try:
        set_approval_status(article_id, "rejected")
        logger.info("Article {} rejected via bot", article_id)
        await query.answer("Статья отклонена ❌")
        await query.edit_message_text(
            query.message.text + "\n\n❌ Отклонено"
        )
    except Exception as exc:
        logger.error("Failed to reject article {}: {}", article_id, exc)
        await query.answer("Ошибка при отклонении")


async def cb_edit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle edit button callback — prompt for new text."""
    query = update.callback_query
    article_id = int(query.data.split("_")[1])
    context.user_data["editing_article_id"] = article_id
    await query.answer()
    await query.edit_message_text(
        query.message.text + "\n\n✏️ Отправьте новый текст статьи:"
    )


async def receive_edit_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Receive edited text and save it."""
    article_id = context.user_data.get("editing_article_id")
    if article_id is None:
        await update.message.reply_text("Нет статьи для редактирования. Используйте /review")
        return ConversationHandler.END

    new_text = update.message.text
    try:
        save_generated_post(article_id, new_text)
        logger.info("Article {} text updated via bot", article_id)
        await update.message.reply_text(f"Статья #{article_id} обновлена ✅")
    except Exception as exc:
        logger.error("Failed to update article {}: {}", article_id, exc)
        await update.message.reply_text("Ошибка при сохранении. Проверьте логи.")

    context.user_data.pop("editing_article_id", None)
    return ConversationHandler.END


async def cancel_edit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancel editing."""
    context.user_data.pop("editing_article_id", None)
    await update.message.reply_text("Редактирование отменено.")
    return ConversationHandler.END


async def cmd_styles(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """List all styles with versions."""
    try:
        styles = style_manager.get_all_styles()
    except Exception as exc:
        logger.error("Failed to fetch styles: {}", exc)
        await update.message.reply_text("Error fetching styles. Check logs.")
        return

    if not styles:
        await update.message.reply_text("No styles found.")
        return

    lines = []
    for s in styles:
        version = s.get("version", "-")
        lines.append(f"• {s['name']} (v{version})")
    await update.message.reply_text("\n".join(lines))


async def cmd_setstyle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Assign a style to a topic: /setstyle <topic_name> <style_name>"""
    args = context.args or []
    if len(args) < 2:
        await update.message.reply_text("Usage: /setstyle <topic_name> <style_name>")
        return

    topic_name = args[0]
    style_name = args[1]

    # Find style by name
    try:
        all_styles = style_manager.get_all_styles()
    except Exception as exc:
        logger.error("Failed to fetch styles: {}", exc)
        await update.message.reply_text("Error fetching styles. Check logs.")
        return

    style = None
    for s in all_styles:
        if s["name"] == style_name:
            style = s
            break

    if style is None:
        await update.message.reply_text(f"Style not found: {style_name}")
        return

    # Find topic by name
    try:
        with get_conn() as conn:
            row = conn.execute(
                "SELECT id, name FROM topics WHERE name = %s", (topic_name,)
            ).fetchone()
    except Exception as exc:
        logger.error("Failed to query topics: {}", exc)
        await update.message.reply_text("Error querying topics. Check logs.")
        return

    if row is None:
        await update.message.reply_text(f"Topic not found: {topic_name}")
        return

    # Assign style to topic
    try:
        style_manager.assign_style_to_topic(topic_name, style["id"])
    except Exception as exc:
        logger.error("Failed to assign style to topic: {}", exc)
        await update.message.reply_text("Error assigning style. Check logs.")
        return

    await update.message.reply_text(
        f"Style '{style_name}' assigned to topic '{topic_name}'"
    )


async def cmd_viewstyle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show full style details: /viewstyle <style_name>"""
    args = context.args or []
    if not args:
        await update.message.reply_text("Usage: /viewstyle <style_name>")
        return

    style_name = args[0]

    try:
        all_styles = style_manager.get_all_styles()
    except Exception as exc:
        logger.error("Failed to fetch styles: {}", exc)
        await update.message.reply_text("Error fetching styles. Check logs.")
        return

    style = None
    for s in all_styles:
        if s["name"] == style_name:
            style = s
            break

    if style is None:
        await update.message.reply_text(f"Style not found: {style_name}")
        return

    fields = [
        ("name", style.get("name", "")),
        ("display_name", style.get("display_name", "")),
        ("prompt_template", style.get("prompt_template", "")),
        ("temperature", style.get("temperature", "")),
        ("max_tokens", style.get("max_tokens", "")),
        ("editorial_rules", style.get("editorial_rules", "")),
        ("description", style.get("description", "")),
        ("version", style.get("version", "")),
    ]

    lines = []
    for field, value in fields:
        lines.append(f"{field}: {value}")
    await update.message.reply_text("\n".join(lines))


async def notify_admin(article_id: int, title: str, post_preview: str) -> None:
    """Send admin notification about a new approval queue item.

    Sent to ADMIN_CHAT_ID, NOT the news channel — only published news
    posts go to TELEGRAM_CHANNEL_ID.
    """
    if not ADMIN_CHAT_ID:
        logger.warning("ADMIN_CHAT_ID not set — admin notification for article {} skipped", article_id)
        return
    try:
        text = (
            f"\U0001f4f0 Новая статья на модерацию\n\n"
            f"ID: {article_id}\n"
            f"Заголовок: {title}\n\n"
            f"Превью:\n{post_preview[:500]}"
        )
        bot = Application.builder().token(BOT_TOKEN).build().bot
        await bot.send_message(chat_id=ADMIN_CHAT_ID, text=text)
        logger.info("Admin notification sent for article {}", article_id)
    except Exception as exc:
        logger.error("Failed to notify admin for article {}: {}", article_id, exc)


def notify_admin_sync(article_id: int, title: str, post_preview: str) -> None:
    """Synchronous wrapper for notify_admin."""
    try:
        app = Application.builder().token(BOT_TOKEN).build()
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(app.initialize())
            loop.run_until_complete(
                notify_admin(article_id, title, post_preview)
            )
        finally:
            loop.run_until_complete(app.shutdown())
            loop.close()
    except Exception as exc:
        logger.error("Failed to notify admin (sync) for article {}: {}", article_id, exc)


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def _build_app() -> Application:
    """Build and configure the Application instance."""
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("mode", cmd_mode))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("review", cmd_review))
    app.add_handler(CommandHandler("styles", cmd_styles))
    app.add_handler(CommandHandler("setstyle", cmd_setstyle))
    app.add_handler(CommandHandler("viewstyle", cmd_viewstyle))

    app.add_handler(CallbackQueryHandler(cb_approve, pattern=r"^approve_\d+$"))
    app.add_handler(CallbackQueryHandler(cb_reject, pattern=r"^reject_\d+$"))
    app.add_handler(CallbackQueryHandler(cb_edit, pattern=r"^edit_\d+$"))

    edit_conv = ConversationHandler(
        entry_points=[],
        states={
            WAITING_EDIT_TEXT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_edit_text),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel_edit)],
    )
    app.add_handler(edit_conv)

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
