"""Groq LLM-powered Telegram post generator for NewsParser."""

import json
import os

from groq import Groq
from loguru import logger

from src import db
from src import style_manager
from src.approval import queue_for_approval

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
    """Return the first style assigned to one of the article's topics, or None."""
    article_id = article.get("id")
    if not article_id:
        return None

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
        return None

    for row in rows:
        style = style_manager.get_style_by_topic(row["name"])
        if style:
            logger.debug(
                "Using style '{}' for article {} (topic: {})",
                style.get("display_name"), article_id, row["name"],
            )
            return style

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
    system_prompt = style["prompt_template"] if style else SYSTEM_PROMPT
    temperature = style["temperature"] if style else 0.4
    max_tokens = style["max_tokens"] if style else 1024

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
    except json.JSONDecodeError:
        logger.warning("LLM returned non-JSON for article {}, using raw text", article.get("id"))
        return raw
    except Exception as exc:
        logger.error("Post generation error for article {}: {}", article.get("id"), exc)
        return None


def generate_posts_batch(batch_size: int = 20) -> dict:
    """Fetch pending articles, generate posts, and store them in the DB.

    Returns stats dict with found/generated/failed counts.
    """
    articles = db.get_articles_for_generation(limit=batch_size)
    stats = {"found": len(articles), "generated": 0, "failed": 0}

    for art in articles:
        post_text = generate_post(art)
        if post_text:
            db.save_generated_post(art["id"], post_text)
            queue_for_approval(art["id"])
            stats["generated"] += 1
            logger.info(
                "Generated post for article {}: {}",
                art["id"],
                art.get("title", "")[:60],
            )
        else:
            stats["failed"] += 1

    logger.info(
        "Batch generation done: {generated}/{found} generated, {failed} failed",
        generated=stats["generated"],
        found=stats["found"],
        failed=stats["failed"],
    )
    return stats
