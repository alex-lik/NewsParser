"""Feature 3: Locale-purity gate — per-channel language enforcement.

Each topic can have a `locale` ('uk', 'ru', 'en'). When an article is
routed to a channel, the locale gate ensures the post language matches
the channel's locale. If it doesn't:
  - If GROQ_API_KEY is set: translate the post to the target locale.
  - Otherwise: skip the article for this channel (don't mix languages).

This directly addresses the requirement that content be strictly locale-pure.
"""

from __future__ import annotations

import json
import os

from loguru import logger

from src.db import get_conn


def get_channel_locale(topic_id: int) -> str | None:
    """Return the locale for a topic, or None if no locale restriction."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT locale FROM topics WHERE id = %s",
            (topic_id,),
        ).fetchone()
    return row["locale"] if row else None


def detect_language(text: str) -> str:
    """Heuristic language detection based on character sets.

    Priority: cyrillic-uk > cyrillic-ru > latin-en
    Uses distinctive Ukrainian characters (і, ї, є, ґ) to distinguish from Russian.
    """
    if not text:
        return "unknown"

    sample = text[:2000].lower()

    # Ukrainian-specific characters
    uk_chars = sum(1 for c in sample if c in "іїєґ")
    # Cyrillic (shared ru/uk)
    cyrillic = sum(1 for c in sample if "\u0430" <= c <= "\u0456")
    # Latin
    latin = sum(1 for c in sample if c.isascii() and c.isalpha())

    if uk_chars >= 2:
        return "uk"
    if cyrillic > latin and cyrillic > 10:
        # Distinguish ru vs uk by Ukrainian-specific chars
        if uk_chars > 0:
            return "uk"
        return "ru"
    if latin > cyrillic:
        return "en"
    return "unknown"


def translate_post(post_text: str, target_lang: str, source_lang: str = "") -> str | None:
    """Translate a post to target_lang via Groq.

    Returns translated text, or None on failure.
    """
    groq_key = os.getenv("GROQ_API_KEY", "")
    if not groq_key:
        logger.warning("GROQ_API_KEY not set — cannot translate")
        return None

    try:
        from groq import Groq
    except ImportError:
        logger.error("groq package not installed")
        return None

    client = Groq(api_key=groq_key)

    lang_names = {"uk": "Ukrainian", "ru": "Russian", "en": "English"}
    target_name = lang_names.get(target_lang, target_lang)

    system_prompt = (
        f"You are a professional news translator. Translate the following Telegram post "
        f"to {target_name}. Preserve all formatting (bold, italic, links). "
        f"Keep the journalistic tone and all factual details. "
        f"Do not add commentary. Respond ONLY with the translated text."
    )

    try:
        resp = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": post_text},
            ],
            temperature=0.2,
            max_tokens=1100,
        )
        return resp.choices[0].message.content.strip()
    except Exception as exc:
        logger.error(f"Translation failed ({source_lang}→{target_lang}): {exc}")
        return None


def locale_gate(post_text: str, article_lang: str, topic_id: int) -> tuple[str | None, str]:
    """Check if a post matches the channel's locale.

    Args:
        post_text: The generated post text.
        article_lang: The article's original language ('uk', 'ru', 'en').
        topic_id: The topic to get locale from.

    Returns:
        (post_text or None, reason)
        - post_text: The (possibly translated) text to publish, or None to skip.
        - reason: 'ok', 'translated', 'skipped_locale_mismatch'
    """
    channel_locale = get_channel_locale(topic_id)

    # No locale restriction on this topic
    if not channel_locale:
        return post_text, "ok"

    # Already matches
    if article_lang == channel_locale:
        return post_text, "ok"

    # Double-check with heuristic detection on the post itself
    detected = detect_language(post_text)
    if detected == channel_locale:
        return post_text, "ok"

    # Mismatch: try translation
    logger.info(
        f"Locale gate: article lang={article_lang} detected={detected}, "
        f"channel locale={channel_locale} — translating"
    )
    translated = translate_post(post_text, channel_locale, source_lang=article_lang)
    if translated:
        return translated, "translated"

    # Can't translate: skip (don't publish mismatched language)
    logger.warning(
        f"Locale gate: skipping article — lang {article_lang} != channel locale {channel_locale}, "
        f"translation unavailable"
    )
    return None, "skipped_locale_mismatch"


def get_article_lang(article: dict) -> str:
    """Get the effective language of an article."""
    return article.get("language") or detect_language(
        article.get("content_clean") or article.get("title") or ""
    )
