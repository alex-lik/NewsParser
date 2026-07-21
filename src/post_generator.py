"""Groq LLM-powered Telegram post generator for NewsParser."""

import json
import os

from groq import Groq
from loguru import logger

from src import db
from src import style_manager
from src.approval import queue_for_approval, should_force_moderation
from src.post_validator import validate_generated_post
from src.alerts import send_alert
MODEL = "llama-3.3-70b-versatile"

SYSTEM_PROMPT = (
    "You are a Telegram news channel copywriter. Given a news article, generate an "
    "engaging Telegram post. The post should:\n"
    "1. Have a catchy headline with relevant emojis\n"
    "2. Include 3-5 key bullet points summarizing the article\n"
    "3. End with a brief takeaway or call to action\n"
    "4. Use clean Markdown formatting (bold, italic)\n"
    "5. Be 150-300 words, concise and informative\n"
    "6. Match the article's original language\n\n"
    "Respond ONLY with valid JSON: {\"post_text\": string}"
)

_client = None


def _get_client() -> Groq | None:
    global _client
    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key:
        logger.warning("GROQ_API_KEY is not set — post generation disabled")
        return None
    if _client is None:
        _client = Groq(api_key=api_key)
    return _client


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
    """Generate a Telegram post for a single article via Groq LLM.

    Returns the post text or None on failure.
    """
    client = _get_client()
    if client is None:
        return None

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

    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_msg},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        raw = resp.choices[0].message.content.strip()
        result = json.loads(raw)
        return result.get("post_text")
    except json.JSONDecodeError as jde:
        logger.warning(
            "LLM returned non-JSON for article {}: {}",
            article.get("id"), jde,
        )
        try:
            return raw  # type: ignore[possibly-undefined]
        except NameError:
            return None
    except Exception as exc:
        logger.error("Post generation error for article {}: {}", article.get("id"), exc)
        send_alert(f"Post generation error for article {article.get('id')}: {exc}", level="warning")
        return None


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
