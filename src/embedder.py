"""Embedding module for NewsParser using sentence-transformers."""

from loguru import logger
from sentence_transformers import SentenceTransformer

from src.db import get_conn

_model = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer("Qwen/Qwen3-Embedding-4B", device="cpu")
    return _model


def get_embedding(text: str) -> list[float]:
    model = _get_model()
    embedding = model.encode(text[:8000], normalize_embeddings=True)
    return embedding.tolist()


def embed_article(article_id: int) -> bool:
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
            conn.execute(
                "UPDATE articles SET embedding = %s::vector WHERE id = %s",
                (embedding, article_id),
            )
            count += 1
            logger.info("Embedded article {} ({}/{})", article_id, count, len(rows))
    logger.info("Embedded {} articles", count)
    return count


def embed_new_articles(batch_size: int = 50) -> int:
    """Batch-update up to *batch_size* articles whose embedding is NULL."""
    return embed_all_unprocessed(batch_size)
