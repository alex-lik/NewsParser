"""LLM-powered Telegram post generator for NewsParser.

Uses the unified llm_provider with automatic fallback chain (Groq → OpenAI → Ollama).
"""

import json
import os

from loguru import logger

from src import db
from src import style_manager
from src.approval import queue_for_approval, should_force_moderation
from src.post_validator import validate_generated_post
from src.alerts import send_alert
from src.classifier_v2 import classify_with_fallback, extract_facts
from src.llm_provider import chat_completion

MODEL = "llama-3.3-70b-versatile"  # legacy reference; provider chain handles model selection

SYSTEM_PROMPT = (
    "You are a Telegram news channel editor. Given a news article, write a short Telegram post based ONLY on facts in the article.\n"
    "\n"
    "OUTPUT FORMAT (plain text, NO markup, NO emojis, NO bullets):\n"
    "Line 1: a short, clear headline (1 line, no leading/trailing whitespace, no punctuation at the end, max 80 chars).\n"
    "Blank line.\n"
    "Body: 1-3 short sentences (10-25 words each), packed with facts. No bullet lists. No emojis. No hashtags.\n"
    "\n"
    "EXAMPLE OUTPUT (correct):\n"
    "Нацбанк выпустил новую монету в память об украинцах, погибших и замученных в плену\n"
    "\n"
    "Монету номиналом 10 грн ввели в обращение сегодня, в годовщину трагедии в Еленовке. Тираж — 2 млн экземпляров.\n"
    "\n"
    "HARD RULES:\n"
    "1. Output is PLAIN TEXT. No HTML (<b>, <i>, <a>, etc.). No Markdown (**bold**, *italic*, #, -, *). No emojis of any kind.\n"
    "2. NO bullet lists (no •, no -, no *, no 1.). Just flowing prose.\n"
    "3. NO CTAs: no 'Следите за новостями', no 'Подписывайтесь', no 'Читайте также', no 'Будьте в курсе', no source citations in the body.\n"
    "4. NO generic intros like 'Основные детали:' or 'Как сообщает ...' — go straight into facts on line 1 (headline) and sentence 1 (body).\n"
    "5. EVERY fact MUST appear in the source article. If something is unclear, write a shorter post — do NOT invent.\n"
    "6. Match the article's original language (uk / ru). Preserve proper nouns and numbers exactly as written.\n"
    "7. Length: 25-60 words total. Headline on line 1 (5-15 words), blank line, then body of 1-2 sentences (15-30 words). Concise is fine — match the example in tone and density.\n"
    "8. Do not add quotes, brackets, or trailing source attributions like '(UNIAN)' at the end of the body.\n"
    "\n"
    "RESPONSE FORMAT (json):\n"
    "Return a single JSON object with one field 'post_text' whose value is the post described above. "
    "No other keys, no comments, no markdown fences. Example: {\"post_text\": \"Заголовок\\n\\nТекст.\"}\n"
    "\n"
    "Respond ONLY with that JSON object. No preamble, no explanation, no labels."
)

_client = None  # deprecated — kept for backward compat


def _get_client():
    """Deprecated. Use chat_completion() from llm_provider instead."""
    return None


def _truncate(text: str, max_len: int = 4000) -> str:
    if not text:
        return ""
    return text[:max_len] + ("..." if len(text) > max_len else "")


def _get_style_for_article(article: dict) -> dict | None:
    """Return the first style assigned to one of the article's topics.

    Fallback chain:
    1. Topic-specific style (joined via topics.style_id)
    2. Default style from moderation_settings.default_style_id
    3. None (caller uses SYSTEM_PROMPT default)
    """
    article_id = article.get("id")
    if not article_id:
        return _get_default_style()

    try:
        with db.get_conn() as conn:
            rows = conn.execute(
                """SELECT t.name
                   FROM article_topics at
                   JOIN topics t ON at.topic_id = t.id
                   WHERE at.article_id = %s
                   ORDER BY t.priority""",
                (article_id,),
            ).fetchall()
    except Exception as exc:
        logger.warning("Failed to fetch topics for article {}: {}", article_id, exc)
        return _get_default_style()

    for row in rows:
        style = style_manager.get_style_by_topic(row["name"])
        if style:
            logger.debug(
                "Using style '{}' for article {} (topic: {})",
                style.get("display_name"), article_id, row["name"],
            )
            return style

    return _get_default_style()


def _get_default_style() -> dict | None:
    """Read moderation_settings.default_style_id and fetch that style."""
    try:
        with db.get_conn() as conn:
            row = conn.execute(
                "SELECT default_style_id FROM moderation_settings WHERE id = 1"
            ).fetchone()
        if row and row["default_style_id"]:
            style = style_manager.get_style_by_id(row["default_style_id"])
            if style:
                return style
    except Exception as exc:
        logger.debug("No default style configured: {}", exc)
    return None


def generate_post(article: dict) -> str | None:
    """Generate a Telegram post for a single article via LLM.

    Uses the unified provider chain with automatic fallback.
    Returns the post text or None on failure.
    """
    user_msg = (
        f"Title: {article.get('title', '')}\n"
        f"Source: {article.get('source_name', '')}\n"
        f"Published: {article.get('published_at', '')}\n\n"
        f"Content:\n{_truncate(article.get('content_clean', ''))}"
    )

    style = _get_style_for_article(article)
    system_prompt = style.get("prompt_template", SYSTEM_PROMPT) if style else SYSTEM_PROMPT
    temperature = style.get("temperature", 0.4) if style else 0.4
    max_tokens = style.get("max_tokens", 1024) if style else 1024

    # Add tier-specific grounding instructions
    source_tier = article.get("source_tier", 3)
    if source_tier == 1:
        system_prompt += "\n\nIMPORTANT: This source has LOW credibility. Be very cautious. Only use facts clearly stated in the article. Add a disclaimer that this information needs verification."
    elif source_tier == 2:
        system_prompt += "\n\nIMPORTANT: Rely strictly on facts stated in the article. Do not add interpretations."
    elif source_tier == 3:
        system_prompt += "\n\nIMPORTANT: Base your post strictly on the article's facts. Do not add external information."
    elif source_tier >= 4:
        system_prompt += "\n\nIMPORTANT: This is a high-credibility source. You may add brief context, but keep the post factual and concise."
    if source_tier >= 4:
        temperature = min(temperature, 0.3)
        max_tokens = min(max_tokens, 800)

    raw = chat_completion(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_msg},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
        response_format={"type": "json_object"},
    )

    if raw is None:
        logger.error(
            "Post generation failed for article {} — all LLM providers unavailable, "
            "using rules-based fallback template",
            article.get("id"),
        )
        send_alert(
            f"Post generation failed for article {article.get('id')}: all LLM providers unavailable, "
            f"using rules-based fallback template",
            level="warning",
        )
        return _template_fallback_post(article)

    try:
        result = json.loads(raw)
        return result.get("post_text")
    except json.JSONDecodeError as jde:
        logger.warning("LLM returned non-JSON for article {}: {}", article.get("id"), jde)
        return raw  # best-effort: use raw text as the post


# ── Fallback template generator (used when all LLM providers are down) ────────

# Emoji by detected topic name — only the topic names we actually use
_TOPIC_EMOJI = {
    "ukraine_world": "🇺🇦",
    "world_news": "🌍",
    "technology": "💻",
    "finance": "💰",
    "sport": "⚽",
}

# Default emoji when topic is unknown
_DEFAULT_EMOJI = "📰"


def _template_fallback_post(article: dict) -> str:
    """Build a minimal HTML post from the article's title + content + extracted facts.

    Used when all LLM providers fail. Uses classification_v2.RuleBasedClassifier
    for topic/urgency and extract_facts for numbers/names. Output is valid
    Telegram-HTML (parse_mode=HTML).
    """
    title = (article.get("title") or "").strip() or "Новина"
    content = (article.get("content_clean") or "").strip()

    # Pick emoji
    cls = classify_with_fallback(article)
    emoji = _TOPIC_EMOJI.get(cls.topic_name or "", _DEFAULT_EMOJI)

    # Extract first 2 sentences from content
    first_sentences: list[str] = []
    if content:
        # split on . ! ? but keep them — quick and good enough
        import re as _re
        parts = _re.split(r"(?<=[.!?])\s+", content[:1500])
        for p in parts:
            p = p.strip()
            if p and len(p) >= 30:
                first_sentences.append(p)
            if len(first_sentences) >= 2:
                break
    body = " ".join(first_sentences) if first_sentences else content[:300]

    # Bullets from extracted facts
    facts = extract_facts(article)
    bullet_lines: list[str] = []
    for n in facts["numbers"][:3]:
        bullet_lines.append(f"• {n}")
    for name in facts["names"][:2]:
        bullet_lines.append(f"• {name}")

    parts: list[str] = []
    parts.append(f"<b>{emoji} {title}</b>")
    if body:
        parts.append(body)
    if bullet_lines:
        parts.append("\n".join(bullet_lines))
    parts.append("(Пост сгенерирован без LLM — fallback шаблон)")

    return "\n\n".join(parts)



def generate_posts_batch(batch_size: int = 20, force_validation: bool = False) -> dict:
    """Fetch pending articles, generate posts, and store them in the DB.

    When source_tier >= 3 or force_validation is True, validates generated posts
    for hallucinations. When source_tier >= 4 or a hallucination is detected with
    high confidence, forces moderation instead of auto-approval.

    Returns stats dict with found/generated/failed counts.
    """
    articles = db.get_articles_for_generation(limit=batch_size)
    stats = {"found": len(articles), "generated": 0, "failed": 0}

    for art in articles:
        post_text = generate_post(art)
        if not post_text:
            stats["failed"] += 1
            continue

        db.save_generated_post(art["id"], post_text)

        source_tier = art.get("source_tier", 3)

        # Determine if validation is required
        should_validate = force_validation or (source_tier >= 3)
        force_moderation = should_force_moderation(art)

        if should_validate:
            validation_result = validate_generated_post(
                art.get("content_clean", ""),
                post_text,
            )

            has_hallucination = validation_result.get("has_hallucination")
            confidence = validation_result.get("confidence", 0.0)
            issues = validation_result.get("issues", [])

            # Store validation issues in the article record
            if issues:
                with db.get_conn() as conn:
                    conn.execute(
                        "UPDATE articles SET validation_issues = %s WHERE id = %s",
                        (json.dumps(issues, ensure_ascii=False), art["id"]),
                    )

            # Hallucination with high confidence → force moderation
            if has_hallucination is True and confidence > 0.65:
                force_moderation = True

        if force_moderation:
            db.set_approval_status(art["id"], "pending")
            logger.info(
                "Article {} queued for moderation (forced) — source_tier={}, hallucination={}",
                art["id"],
                source_tier,
                force_moderation,
            )
        else:
            queue_for_approval(art["id"])

        stats["generated"] += 1
        logger.info(
            "Generated post for article {}: {}",
            art["id"],
            art.get("title", "")[:60],
        )

    logger.info(
        "Batch generation done: {generated}/{found} generated, {failed} failed",
        generated=stats["generated"],
        found=stats["found"],
        failed=stats["failed"],
    )
    return stats
