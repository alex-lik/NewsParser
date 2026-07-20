"""Embedding module for NewsParser using OpenAI Embeddings API.

Uses text-embedding-3-small (1536 dims) via httpx.
"""

import os

import httpx
from dotenv import load_dotenv
from loguru import logger

from src.db import get_conn

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIMENSIONS = int(os.getenv("EMBEDDING_DIMENSIONS", "1536"))
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")


def get_embedding(text: str) -> list[float]:
    """Get embedding vector via OpenAI Embeddings API.

    Args:
        text: Input text (will be truncated to 8000 chars for the API).

    Returns:
        List of floats (embedding vector). Zero vector on error.
    """
    if not OPENAI_API_KEY:
        logger.warning("OPENAI_API_KEY is not set — returning zero vector")
        return [0.0] * EMBEDDING_DIMENSIONS

    try:
        resp = httpx.post(
            f"{OPENAI_BASE_URL}/embeddings",
            headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": EMBEDDING_MODEL,
                "input": text[:8000],
                "dimensions": EMBEDDING_DIMENSIONS,
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["data"][0]["embedding"]
    except Exception as exc:
        logger.error("OpenAI embedding API error: {exc}", exc=exc)
        return [0.0] * EMBEDDING_DIMENSIONS


def embed_article(article_id: int) -> bool:
    """Generate and store embedding for a single article.

    Args:
        article_id: ID of the article to embed.

    Returns:
        True if embedding was stored successfully.
    """
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, title, content_clean FROM articles WHERE id = %s",
            (article_id,),
        ).fetchone()
        if not row:
            logger.warning("Article {} not found", article_id)
            return False
        title = row.get("title") or ""
        content = row.get("content_clean") or ""
        text = f"{title}. {content}".strip()
        if not text:
            logger.warning("Article {} has no text to embed", article_id)
            return False
        embedding = get_embedding(text)
        conn.execute(
            "UPDATE articles SET embedding = %s::vector WHERE id = %s",
            (embedding, article_id),
        )
        logger.info("Embedded article {}", article_id)
        return True


def embed_all_unprocessed(batch_size: int = 50) -> int:
    """Embed all articles that don't have an embedding yet.

    Args:
        batch_size: Max articles to process per call.

    Returns:
        Number of articles successfully embedded.
    """
    count = 0
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, title, content_clean FROM articles WHERE embedding IS NULL LIMIT %s",
            (batch_size,),
        ).fetchall()
        for row in rows:
            article_id = row["id"]
            title = row.get("title") or ""
            content = row.get("content_clean") or ""
            text = f"{title}. {content}".strip()
            if not text:
                continue
            embedding = get_embedding(text)
            try:
                conn.execute(
                    "UPDATE articles SET embedding = %s::vector WHERE id = %s",
                    (embedding, article_id),
                )
                count += 1
                logger.info("Embedded article {} ({}/{})", article_id, count, len(rows))
            except Exception as exc:
                logger.error("Failed to embed article {}: {}", article_id, exc)
    logger.info("Embedded {} articles total", count)
    return count


def embed_new_articles(batch_size: int = 50) -> int:
    """Alias for embed_all_unprocessed. Run after fetch+dedup."""
    return embed_all_unprocessed(batch_size)
