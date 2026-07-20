"""Article topic classifier based on keyword matching."""

import json
from pathlib import Path

import yaml

from src.db import get_conn

_TOPICS_CACHE: dict[str, dict] | None = None
_IDS_CACHE: dict[str, int] | None = None


def _load_topics_yaml(path: str = "config/topics.yaml") -> list[dict]:
    data = yaml.safe_load(Path(path).read_text())
    return data.get("topics", [])


def _ensure_topics_in_db() -> dict[str, int]:
    global _IDS_CACHE
    if _IDS_CACHE is not None:
        return _IDS_CACHE

    topics = _load_topics_yaml()
    _IDS_CACHE = {}
    with get_conn() as conn:
        for t in topics:
            conn.execute(
                """INSERT INTO topics (name, display_name, channel_id, keywords, priority, active)
                   VALUES (%s, %s, %s, %s, %s, TRUE)
                   ON CONFLICT (name) DO UPDATE
                     SET display_name = EXCLUDED.display_name,
                         channel_id = EXCLUDED.channel_id,
                         keywords = EXCLUDED.keywords,
                         priority = EXCLUDED.priority
                   RETURNING id""",
                (
                    t["name"],
                    t["display_name"],
                    t.get("channel_id"),
                    json.dumps(t.get("keywords", []), ensure_ascii=False),
                    t.get("priority", 5),
                ),
            )
            row = conn.fetchone()
            _IDS_CACHE[t["name"]] = row["id"]
    return _IDS_CACHE


def get_topic_id(name: str) -> int:
    cache = _ensure_topics_in_db()
    return cache[name]


def _get_all_topics() -> list[dict]:
    global _TOPICS_CACHE
    if _TOPICS_CACHE is not None:
        return _TOPICS_CACHE

    ids = _ensure_topics_in_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, name, keywords FROM topics WHERE active = TRUE"
        ).fetchall()

    _TOPICS_CACHE = {}
    for r in rows:
        kw_raw = r["keywords"]
        if isinstance(kw_raw, str):
            try:
                keywords = json.loads(kw_raw)
            except (json.JSONDecodeError, TypeError):
                keywords = [k.strip() for k in kw_raw.split(",") if k.strip()]
        elif isinstance(kw_raw, list):
            keywords = kw_raw
        else:
            keywords = []
        _TOPICS_CACHE[r["name"]] = {
            "id": r["id"],
            "keywords": [k.lower() for k in keywords],
        }
    return list(_TOPICS_CACHE.values())


def classify_article(article: dict) -> list[int]:
    """Check article title + content against topic keywords.

    Returns list of matching topic_ids.
    """
    title = (article.get("title") or "").lower()
    content = (article.get("content_clean") or "").lower()
    text = title + " " + content

    topics = _get_all_topics()
    matched: list[int] = []
    for t in topics:
        for kw in t["keywords"]:
            if kw in text:
                matched.append(t["id"])
                break
    return matched


def classify_all_unclassified(batch_size: int = 50) -> int:
    """Get articles without topic assignments, classify and insert into article_topics.

    Returns count of articles classified.
    """
    _ensure_topics_in_db()

    with get_conn() as conn:
        rows = conn.execute(
            """SELECT a.id, a.title, a.content_clean
               FROM articles a
               WHERE a.is_duplicate = FALSE
                 AND NOT EXISTS (
                   SELECT 1 FROM article_topics at WHERE at.article_id = a.id
                 )
               ORDER BY a.published_at DESC
               LIMIT %s""",
            (batch_size,),
        ).fetchall()

    count = 0
    with get_conn() as conn:
        for row in rows:
            topic_ids = classify_article(row)
            for tid in topic_ids:
                conn.execute(
                    """INSERT INTO article_topics (article_id, topic_id)
                       VALUES (%s, %s)
                       ON CONFLICT (article_id, topic_id) DO NOTHING""",
                    (row["id"], tid),
                )
            count += 1

    return count
