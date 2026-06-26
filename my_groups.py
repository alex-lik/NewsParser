#!/usr/bin/env python3
"""
tg_news/my_groups.py — выводит список каналов и групп в которых состоит аккаунт,
количество подписчиков и базовую информацию.
"""
import asyncio
import sys
from pathlib import Path

# Добавляем tg_invite_parser в путь для импорта config
sys.path.insert(0, "/home/dev/tg_invite_parser")

from telethon import TelegramClient
from telethon.tl.types import Chat, Channel, User
from config import config


def make_client(session_path: str) -> TelegramClient:
    """Create TelegramClient compatible with Telethon 1.42.0."""
    return TelegramClient(
        session_path,
        config.api_id,
        config.api_hash,
        app_version="4.15.2",
        device_model="PC",
        system_version="Windows 10",
        lang_code="ru",
        system_lang_code="ru-RU",
    )


async def list_groups_for_session(session_name: str):
    """List all groups/channels for a given session."""
    session_path = str(config.session_dir / session_name)
    client = make_client(session_path)

    try:
        await client.connect()
    except Exception as e:
        print(f"  ❌ Ошибка подключения: {e}")
        return

    if not await client.is_user_authorized():
        print(f"  ❌ Сессия '{session_name}' не авторизована")
        await client.disconnect()
        return

    me = await client.get_me()
    print(f"\n{'='*60}")
    print(f"📱 Сессия: {session_name}")
    print(f"👤 Пользователь: {me.first_name or ''} {me.last_name or ''} (@{me.username or '-'} | ID: {me.id})")
    print(f"{'='*60}")

    dialogs = await client.get_dialogs()

    private_chats = []
    groups = []
    channels = []
    bots = []

    for d in dialogs:
        ent = d.entity
        if isinstance(ent, User):
            (bots if ent.bot else private_chats).append(ent)
        elif isinstance(ent, Channel):
            (channels if ent.broadcast else groups).append(ent)
        elif isinstance(ent, Chat):
            groups.append(ent)

    # ── Вывод ──

    total = 0

    if channels:
        print(f"\n📡 КАНАЛЫ ({len(channels)}):")
        print(f"{'ID':<14} {'Подписчики':>12} {'@username':<22} {'Название'}")
        print("-" * 85)
        for ent in sorted(channels, key=lambda e: e.title or ""):
            uname = f"@{ent.username}" if ent.username else ""
            parts = getattr(ent, "participants_count", None) or "N/A"
            print(f"{ent.id:<14} {str(parts):>12} {uname:<22} {ent.title}")
            total += 1
    else:
        print(f"\n📡 Каналы: не найдены")

    if groups:
        print(f"\n👥 ГРУППЫ / МЕГАГРУППЫ ({len(groups)}):")
        print(f"{'ID':<14} {'Участники':>12} {'@username':<22} {'Название'}")
        print("-" * 85)
        for ent in sorted(groups, key=lambda e: e.title or ""):
            uname = f"@{ent.username}" if ent.username else ""
            parts = getattr(ent, "participants_count", None) or "N/A"
            print(f"{ent.id:<14} {str(parts):>12} {uname:<22} {ent.title}")
            total += 1
    else:
        print(f"\n👥 Группы/Мегагруппы: не найдены")

    if private_chats:
        print(f"\n💬 ЛИЧНЫЕ ЧАТЫ: {len(private_chats)}")

    if bots:
        print(f"🤖 БОТЫ: {len(bots)}")

    print(f"\n{'='*60}")
    print(f"Итого: {total} каналов и групп")
    print(f"{'='*60}")

    await client.disconnect()


async def main():
    sessions = sorted(
        f.stem for f in config.session_dir.glob("*.session")
        if not f.stem.endswith("-journal")
    )

    if not sessions:
        print("❌ Не найдено ни одного .session файла в", config.session_dir)
        return

    print(f"[*] Найдено {len(sessions)} сессий: {', '.join(sessions)}")

    for session_name in sessions:
        try:
            await list_groups_for_session(session_name)
        except Exception as e:
            print(f"❌ Ошибка для сессии {session_name}: {e}")


if __name__ == "__main__":
    asyncio.run(main())
