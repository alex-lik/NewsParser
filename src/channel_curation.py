"""Feature 12: Multi-channel curation — route stories to the right channel.

Beyond simple topic→channel mapping, this module decides which channel
a story should go to based on:
1. Topic assignment (primary routing).
2. Content classification (politics, tech, sports, etc.).
3. Channel-specific rules (e.g., politics-only channel).
4. Breaking news → main channel + alert channel.

Articles can be routed to multiple channels (cross-posting) or excluded
from specific channels.
"""

import json

from loguru import logger

from src.db import get_conn
from src.llm_provider import chat_completion

CLASSIFY_PROMPT = (
    "You are a news categorizer. Given a news article, classify it into categories. "
    "Available categories: politics, military, economy, technology, sports, culture, "
    "world, local, opinion, breaking. "
    "Respond ONLY with valid JSON: "
    "{\"categories\": [\"politics\", ...], \"primary\": \"politics\", \"confidence\": 0.0-1.0}"
)

# Default routing rules: category → list of topic names
# These can be overridden by topic_channel_rules in the DB
DEFAULT_ROUTING = {
    "politics": ["politics"],
    "military": ["military", "politics"],
    "economy": ["economy", "business"],
    "technology": ["technology", "tech"],
    "sports": ["sports"],
    "culture": ["culture"],
    "world": ["world", "main"],
    "local": ["local", "main"],
    "breaking": ["main", "alerts"],
    "opinion": ["opinion"],
}


def classify_article(article: dict) -> dict | None:
    """Classify an article into categories using LLM.

    Returns dict with categories list, primary category, and confidence.
    """
    content = (article.get("content_clean") or "")[:3000]
    title = article.get("title", "")

    if not content and not title:
        return None

    raw = chat_completion(
        messages=[
            {"role": "system", "content": CLASSIFY_PROMPT},
            {"role": "user", "content": f"Title: {title}\n\nContent:\n{content}"},
        ],
        temperature=0.0,
        max_tokens=256,
        response_format={"type": "json_object"},
    )

    if raw is None:
        return None

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("Classification returned non-JSON: {}", raw[:200])
        return None


def get_topic_channels() -> dict:
    """Load topic→channel mapping from DB.

    Returns dict: {topic_id: {topic_name, channel_id, channel_name, locale}}
    """
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT t.id AS topic_id, t.name AS topic_name,
                      t.channel_id, t.locale,
                      c.name AS channel_name
               FROM topics t
               LEFT JOIN channels c ON t.channel_id = c.id
               WHERE t.is_active = TRUE"""
        ).fetchall()

    return {
        r["topic_id"]: {
            "topic_name": r["topic_name"],
            "channel_id": r["channel_id"],
            "channel_name": r["channel_name"],
            "locale": r["locale"],
        }
        for r in rows
    }


def route_article(article: dict) -> list[dict]:
    """Determine which channels an article should be published to.

    Uses a combination of:
    1. Pre-assigned topic_id (if set on the article).
    2. LLM content classification.
    3. Breaking news override.

    Returns list of routing decisions:
        [{topic_id, channel_id, channel_name, locale, reason}]
    """
    routings = []
    seen_channels = set()

    # Load topic→channel mapping
    topic_channels = get_topic_channels()

    # 1. If article already has a topic_id, use that channel
    article_topic_id = article.get("topic_id")
    if article_topic_id and article_topic_id in topic_channels:
        tc = topic_channels[article_topic_id]
        if tc["channel_id"]:
            routings.append({
                "topic_id": article_topic_id,
                "channel_id": tc["channel_id"],
                "channel_name": tc["channel_name"],
                "locale": tc["locale"],
                "reason": "pre-assigned topic",
            })
            seen_channels.add(tc["channel_id"])

    # 2. LLM classification for additional routing
    classification = classify_article(article)
    if classification:
        primary = classification.get("primary", "").lower()
        categories = [c.lower() for c in classification.get("categories", [])]

        # Map categories to topic names
        target_topics = set()
        for cat in [primary] + categories:
            for topic_name in DEFAULT_ROUTING.get(cat, []):
                target_topics.add(topic_name)

        # Find matching topics in DB
        with get_conn() as conn:
            for topic_name in target_topics:
                rows = conn.execute(
                    "SELECT id, name, channel_id, locale FROM topics WHERE name = %s AND is_active = TRUE",
                    (topic_name,),
                ).fetchall()
                for row in rows:
                    if row["channel_id"] and row["channel_id"] not in seen_channels:
                        routings.append({
                            "topic_id": row["id"],
                            "channel_id": row["channel_id"],
                            "channel_name": None,  # Could join, but we have channel_id
                            "locale": row["locale"],
                            "reason": f"classified as {primary}",
                        })
                        seen_channels.add(row["channel_id"])

    # 3. Breaking news → always add main channel + alerts
    if article.get("is_breaking"):
        with get_conn() as conn:
            main = conn.execute(
                """SELECT t.id, t.channel_id, t.locale FROM topics t
                   WHERE t.name IN ('main', 'alerts') AND t.is_active = TRUE AND t.channel_id IS NOT NULL"""
            ).fetchall()
            for row in main:
                if row["channel_id"] not in seen_channels:
                    routings.append({
                        "topic_id": row["id"],
                        "channel_id": row["channel_id"],
                        "channel_name": None,
                        "locale": row["locale"],
                        "reason": "breaking news override",
                    })
                    seen_channels.add(row["channel_id"])

    if not routings:
        # Fallback: default/main channel
        with get_conn() as conn:
            row = conn.execute(
                """SELECT t.id, t.channel_id, t.locale FROM topics t
                   WHERE t.name = 'main' AND t.is_active = TRUE AND t.channel_id IS NOT NULL LIMIT 1"""
            ).fetchone()
        if row:
            routings.append({
                "topic_id": row["id"],
                "channel_id": row["channel_id"],
                "channel_name": None,
                "locale": row["locale"],
                "reason": "default fallback",
            })

    logger.info(
        "Article {id} routed to {n} channels: {channels}",
        id=article.get("id"),
        n=len(routings),
        channels=[r["channel_id"] for r in routings],
    )

    return routings


def store_routing_decision(article_id: int, routings: list[dict]) -> None:
    """Store routing decisions in the article_channel_routing table."""
    try:
        with get_conn() as conn:
            conn.execute("DELETE FROM article_channel_routing WHERE article_id = %s", (article_id,))
            for r in routings:
                conn.execute(
                    """INSERT INTO article_channel_routing
                       (article_id, topic_id, channel_id, reason, created_at)
                       VALUES (%s, %s, %s, %s, NOW())""",
                    (article_id, r.get("topic_id"), r.get("channel_id"), r.get("reason", "")),
                )
    except Exception as exc:
        logger.error("Failed to store routing for article {}: {}", article_id, exc)
