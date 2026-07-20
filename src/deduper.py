"""Article deduplication: simple URL + title similarity."""

import re

from loguru import logger
from rapidfuzz import fuzz

from src.db import get_articles_for_review, mark_as_duplicate


def _normalize_title(title: str) -> str:
    """Lowercase, strip punctuation/emoji, collapse whitespace."""
    if not title:
        return ""
    t = title.lower()
    t = re.sub(r"[–—\-'\"«»„“”\U0001F300-\U0010FFFF]", " ", t)
    t = re.sub(r"[^a-zа-яёіїєґ0-9\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def mark_duplicates_simple(threshold: float = 0.82) -> int:
    """Compare all unprocessed article pairs and mark duplicates by title similarity.

    Returns the number of articles marked as duplicates.
    """
    articles = get_articles_for_review()
    if len(articles) < 2:
        logger.info("No articles to compare for dedup.")
        return 0

    normalized = []
    for art in articles:
        normalized.append({
            "id": art["id"],
            "title": art["title"] or "",
            "norm": _normalize_title(art["title"] or ""),
            "published_at": art["published_at"],
        })

    marked = 0
    seen = set()

    for i in range(len(normalized)):
        for j in range(i + 1, len(normalized)):
            a, b = normalized[i], normalized[j]

            if a["id"] in seen or b["id"] in seen:
                continue
            if not a["norm"] or not b["norm"]:
                continue

            ratio = fuzz.ratio(a["norm"], b["norm"])
            if ratio > threshold * 100:
                dup_id = b["id"] if (b["published_at"] or "") >= (a["published_at"] or "") else a["id"]
                mark_as_duplicate(dup_id)
                seen.add(dup_id)
                marked += 1
                logger.info(
                    "Marked article {} as duplicate of {} (similarity {:.1f}%)",
                    dup_id,
                    a["id"] if dup_id != a["id"] else b["id"],
                    ratio,
                )

    logger.info("Simple dedup: marked {} duplicates out of {} articles", marked, len(articles))
    return marked


def mark_duplicates_advanced() -> None:
    """Phase 2 placeholder: LLM-based / embedding deduplication."""
    logger.info("Phase 2 placeholder")


def mark_duplicates() -> None:
    """Run all deduplication passes."""
    mark_duplicates_simple()
    mark_duplicates_advanced()
