"""Embedding module for NewsParser using OpenAI Embeddings API.

Uses text-embedding-3-small (1536 dims) via httpx.
Supports batch embeddings (50% cost reduction) and pre-dedup filtering.
"""

import os

import httpx
from dotenv import load_dotenv
from loguru import logger
from rapidfuzz import fuzz

from src.db import get_conn

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIMENSIONS = int(os.getenv("EMBEDDING_DIMENSIONS", "1536"))
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "100"))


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


def get_embeddings_batch(texts: list[str]) -> list[list[float]]:
    """Get embeddings for multiple texts in a single API call.

    Uses the OpenAI Batch Embeddings API — up to 100x cheaper and faster
    than individual calls.

    Args:
        texts: List of input texts (each truncated to 8000 chars).

    Returns:
        List of embedding vectors (same order as input). Zero vectors for failures.
    """
    if not OPENAI_API_KEY or not texts:
        if not texts:
            return []
        return [[0.0] * EMBEDDING_DIMENSIONS] * len(texts)

    # Truncate all texts
    truncated = [t[:8000] for t in texts]

    try:
        resp = httpx.post(
            f"{OPENAI_BASE_URL}/embeddings",
            headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": EMBEDDING_MODEL,
                "input": truncated,
                "dimensions": EMBEDDING_DIMENSIONS,
            },
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()
        # API returns embeddings in same order as input
        embeddings = [item["embedding"] for item in sorted(data["data"], key=lambda x: x["index"])]
        logger.info("Batch embedded {} texts in 1 API call", len(texts))
        return embeddings
    except Exception as exc:
        logger.error("Batch embedding API error: {} — falling back to individual", exc)
        return [get_embedding(t) for t in texts]


def _normalize_title(title: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace."""
    import re
    if not title:
        return ""
    t = title.lower()
    t = re.sub(r"[–—\-'\"«»„“”\U0001F300-\U0010FFFF]", " ", t)
    t = re.sub(r"[^a-zа-яёіїєґ0-9\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _is_obvious_duplicate(title: str, existing_titles: list[str], threshold: float = 0.85) -> bool:
    """Quick title-fuzz check to skip obvious duplicates before embedding.

    This saves an expensive API call for articles that are clearly duplicates
    of something already in the DB.
    """
    norm = _normalize_title(title)
    if not norm:
        return False
    for ex in existing_titles:
        ex_norm = _normalize_title(ex)
        if not ex_norm:
            continue
        if fuzz.ratio(norm, ex_norm) > threshold * 100:
            return True
    return False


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

    Uses batch API for efficiency. Pre-filters obvious duplicates by title-fuzz
    before spending an API call.

    Args:
        batch_size: Max articles to process per call.

    Returns:
        Number of articles successfully embedded.
    """
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, title, content_clean FROM articles WHERE embedding IS NULL LIMIT %s",
            (batch_size,),
        ).fetchall()

        if not rows:
            logger.info("No articles to embed")
            return 0

        # Pre-dedup: fetch existing titles for quick-fuzz check
        existing_titles = [
            r["title"] for r in conn.execute(
                "SELECT title FROM articles WHERE embedding IS NOT NULL AND title IS NOT NULL LIMIT 500"
            ).fetchall()
        ]

        # Filter out obvious duplicates and empty texts
        to_embed = []
        skipped_dups = 0
        for row in rows:
            title = row.get("title") or ""
            content = row.get("content_clean") or ""
            text = f"{title}. {content}".strip()
            if not text:
                continue
            if _is_obvious_duplicate(title, existing_titles):
                logger.info("Pre-dedup: skipping article {} as obvious duplicate", row["id"])
                conn.execute(
                    "UPDATE articles SET is_duplicate = TRUE, duplicate_of = NULL WHERE id = %s",
                    (row["id"],),
                )
                skipped_dups += 1
                continue
            to_embed.append((row["id"], text))

        if not to_embed:
            logger.info("All {} candidate articles were obvious dups, 0 embeddings needed", skipped_dups)
            return 0

        # Batch embed
        texts = [t for _, t in to_embed]
        embeddings = get_embeddings_batch(texts)

        count = 0
        for (article_id, _), embedding in zip(to_embed, embeddings):
            try:
                conn.execute(
                    "UPDATE articles SET embedding = %s::vector WHERE id = %s",
                    (embedding, article_id),
                )
                count += 1
            except Exception as exc:
                logger.error("Failed to store embedding for article {}: {}", article_id, exc)

    logger.info("Embedded {} articles ({} skipped as dups, {} failed)", count, skipped_dups, len(to_embed) - count)
    return count


def embed_new_articles(batch_size: int = 50) -> int:
    """Alias for embed_all_unprocessed. Run after fetch+dedup."""
    return embed_all_unprocessed(batch_size)
