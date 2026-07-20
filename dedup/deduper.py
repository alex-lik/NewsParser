"""Deduplication: URL + normalized title similarity."""

import difflib
import re
from storage.db import get_conn


def _normalize_title(title: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace."""
    if not title:
        return ""
    t = title.lower()
    t = re.sub(r"[–—\-'\"«»„“”\U0001F300-\U0010FFFF]", " ", t)  # emoji → space
    t = re.sub(r"[^a-zа-яёіїєґ0-9\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _title_similarity(title1: str, title2: str) -> float:
    """Normalized title similarity ratio (0–1)."""
    return difflib.SequenceMatcher(
        None, _normalize_title(title1), _normalize_title(title2)
    ).ratio()


def is_duplicate_by_url(article_url: str) -> int | None:
    """Check if URL already exists in DB. Returns article id if exists."""
    conn = get_conn()
    row = conn.execute(
        "SELECT id FROM articles WHERE url = ? AND status != 'duplicate'",
        (article_url,),
    ).fetchone()
    conn.close()
    return row["id"] if row else None


def find_duplicate_candidates(
    title: str, url: str, days: int = 14, threshold: float = 0.82
) -> list:
    """Find recent articles with similar title (not the same URL)."""
    conn = get_conn()
    rows = conn.execute(
        """SELECT id, title, url, published_at
           FROM articles
           WHERE published_at > datetime('now', '-' || ? || ' days')
             AND url != ?
             AND status NOT IN ('duplicate', 'published')
           ORDER BY published_at DESC
           LIMIT 20""",
        (days, url),
    ).fetchall()
    conn.close()

    candidates = []
    for row in rows:
        sim = _title_similarity(title, row["title"])
        if sim >= threshold:
            candidates.append({
                "id": row["id"],
                "title": row["title"],
                "url": row["url"],
                "similarity": round(sim, 3),
            })
    return candidates


def run_dedup(batch_size: int = 50) -> dict:
    """Process unprocessed articles: URL dedup → title similarity check.

    Returns stats dict.
    """
    from storage.db import get_unprocessed_articles, mark_duplicate

    stats = {"total": 0, "url_dup": 0, "title_dup": 0, "new": 0}
    articles = get_unprocessed_articles(limit=batch_size)
    stats["total"] = len(articles)

    for art in articles:
        # 1. URL dedup (in case URL was inserted by another source)
        existing = is_duplicate_by_url(art["url"])
        if existing and existing != art["id"]:
            mark_duplicate(art["id"], existing)
            stats["url_dup"] += 1
            continue

        # 2. Title similarity
        if not art["title"]:
            stats["new"] += 1
            continue

        candidates = find_duplicate_candidates(art["title"], art["url"])
        if candidates:
            # Mark as duplicate of the closest match
            best = candidates[0]
            mark_duplicate(art["id"], best["id"])
            stats["title_dup"] += 1
            continue

        stats["new"] += 1

    return stats
