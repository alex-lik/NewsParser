"""Парсинг постов из Telegram-каналов через Telethon.

ВНИМАНИЕ: реализация требует установленного telethon и валидного .session
файла в /home/dev/tg_invite_parser/accounts/ (см. my_groups.py).
Telethon импортируется лениво — RSS-режим работает без него.
"""
import asyncio
import sys

sys.path.insert(0, "/home/dev/tg_invite_parser")


def _client(session_name: str):
    from telethon import TelegramClient
    from config import config

    return TelegramClient(
        str(config.session_dir / session_name),
        config.api_id,
        config.api_hash,
        app_version="4.15.2",
        device_model="PC",
        system_version="Windows 10",
        lang_code="ru",
        system_lang_code="ru-RU",
    )


async def _fetch(channel: str) -> list:
    from config import config

    sessions = sorted(
        f.stem for f in config.session_dir.glob("*.session")
        if not f.stem.endswith("-journal")
    )
    if not sessions:
        raise RuntimeError(f"Не найдено ни одного .session в {config.session_dir}")

    client = _client(sessions[0])
    try:
        await client.connect()
        if not await client.is_user_authorized():
            raise RuntimeError(f"Сессия '{sessions[0]}' не авторизована")
        entity = await client.get_entity(channel)
        messages = await client.get_messages(entity, limit=10)
        posts = []
        username = getattr(entity, "username", None)
        for msg in messages:
            if not msg.message:
                continue
            posts.append({
                "source": "tg",
                "channel": username or str(entity.id),
                "title": None,
                "text": msg.message,
                "date": msg.date.isoformat() if msg.date else None,
                "link": f"https://t.me/{username}/{msg.id}" if username else None,
            })
        return posts
    finally:
        await client.disconnect()


def get_channel_posts(channel: str) -> list:
    try:
        return asyncio.run(_fetch(channel))
    except ImportError as exc:
        raise RuntimeError(
            "Telethon не установлен. Добавьте telethon в requirements.txt "
            "и выполните pip install -r requirements.txt"
        ) from exc
