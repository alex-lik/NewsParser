"""Feature 8: Editorial calendar — rate limiting, silence windows, diversity.

Gates the publisher queue with:
1. Rate-limit: max N posts per hour / per day.
2. Silence windows: no publishing during configured hours (e.g., 01:00-06:00).
3. Source diversity: no more than 2 consecutive posts from the same source.
4. Thematic balance: no more than 3 consecutive posts from the same topic.

Called by publisher_queue.process_queue() before publishing each article.
"""

import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from loguru import logger

from src.db import get_conn

load_dotenv()

# ── Config (env-overridable) ───────────────────────────────────────

MAX_POSTS_PER_HOUR = int(os.getenv("MAX_POSTS_PER_HOUR", "3"))
MAX_POSTS_PER_DAY = int(os.getenv("MAX_POSTS_PER_DAY", "30"))
SILENCE_START = int(os.getenv("SILENCE_START", "1"))  # 01:00 UTC
SILENCE_END = int(os.getenv("SILENCE_END", "6"))      # 06:00 UTC
MAX_CONSECUTIVE_SAME_SOURCE = int(os.getenv("MAX_CONSECUTIVE_SAME_SOURCE", "2"))
MAX_CONSECUTIVE_SAME_TOPIC = int(os.getenv("MAX_CONSECUTIVE_SAME_TOPIC", "3"))


def is_in_silence_window(now: datetime | None = None) -> bool:
    """Check if the current time falls within the configured silence window."""
    if now is None:
        now = datetime.now(timezone.utc)
    hour = now.hour
    if SILENCE_START < SILENCE_END:
        return SILENCE_START <= hour < SILENCE_END
    # Wrap-around midnight (e.g., 23:00-05:00)
    return hour >= SILENCE_START or hour < SILENCE_END


def get_recent_posts_count(window_minutes: int) -> int:
    """Count posts published in the last N minutes."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=window_minutes)
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM articles WHERE posted = TRUE AND published_at_tg >= %s",
            (cutoff,),
        ).fetchone()
    return row["cnt"] if row else 0


def get_recent_posts_count_today() -> int:
    """Count posts published since midnight UTC."""
    now = datetime.now(timezone.utc)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM articles WHERE posted = TRUE AND published_at_tg >= %s",
            (midnight,),
        ).fetchone()
    return row["cnt"] if row else 0


def get_last_n_posts(n: int) -> list[dict]:
    """Get the last N published posts (most recent first)."""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT a.id, a.source_id, s.name AS source_name, a.topic_id
               FROM articles a
               JOIN sources s ON a.source_id = s.id
               WHERE a.posted = TRUE
               ORDER BY a.published_at_tg DESC
               LIMIT %s""",
            (n,),
        ).fetchall()
    return [dict(r) for r in rows]


def can_publish_now(article: dict) -> tuple[bool, str]:
    """Check if an article can be published right now based on editorial rules.

    Returns (can_publish, reason). If can_publish is False, reason explains why.
    """
    # 1. Silence window
    if is_in_silence_window():
        return False, f"silence window ({SILENCE_START:02d}:00-{SILENCE_END:02d}:00 UTC)"

    # 2. Rate limit: posts per hour
    recent_hour = get_recent_posts_count(60)
    if recent_hour >= MAX_POSTS_PER_HOUR:
        return False, f"rate limit: {recent_hour} posts in last hour (max {MAX_POSTS_PER_HOUR})"

    # 3. Rate limit: posts per day
    today_count = get_recent_posts_count_today()
    if today_count >= MAX_POSTS_PER_DAY:
        return False, f"daily limit reached: {today_count} posts today (max {MAX_POSTS_PER_DAY})"

    # 4. Source diversity
    recent = get_last_n_posts(MAX_CONSECUTIVE_SAME_SOURCE)
    if recent and len(recent) >= MAX_CONSECUTIVE_SAME_SOURCE:
        same_source = all(
            r["source_id"] == article.get("source_id")
            for r in recent[:MAX_CONSECUTIVE_SAME_SOURCE]
        )
        if same_source:
            src_name = recent[0].get("source_name", "unknown")
            return False, f"source diversity: {MAX_CONSECUTIVE_SAME_SOURCE} consecutive from {src_name}"

    # 5. Thematic balance
    recent_topics = [r for r in recent[:MAX_CONSECUTIVE_SAME_TOPIC] if r.get("topic_id")]
    if (
        len(recent_topics) >= MAX_CONSECUTIVE_SAME_TOPIC
        and article.get("topic_id")
        and all(r["topic_id"] == article["topic_id"] for r in recent_topics[:MAX_CONSECUTIVE_SAME_TOPIC])
    ):
        return False, f"thematic balance: {MAX_CONSECUTIVE_SAME_TOPIC} consecutive on same topic"

    return True, "ok"


def get_next_available_slot() -> datetime | None:
    """Calculate the earliest time publishing can resume.

    Returns None if currently allowed. Returns a datetime if in silence window
    or if we need to wait for rate-limit reset.
    """
    now = datetime.now(timezone.utc)

    # Check silence window
    if is_in_silence_window(now):
        # Next slot is at SILENCE_END today
        next_slot = now.replace(hour=SILENCE_END, minute=0, second=0, microsecond=0)
        if next_slot <= now:
            next_slot += timedelta(days=1)
        return next_slot

    # Check hourly rate limit
    recent_hour = get_recent_posts_count(60)
    if recent_hour >= MAX_POSTS_PER_HOUR:
        # Need to wait until the oldest post in the window expires
        with get_conn() as conn:
            row = conn.execute(
                """SELECT published_at_tg FROM articles
                   WHERE posted = TRUE
                   ORDER BY published_at_tg DESC
                   OFFSET %s LIMIT 1""",
                (MAX_POSTS_PER_HOUR - 1,),
            ).fetchone()
        if row and row["published_at_tg"]:
            return row["published_at_tg"] + timedelta(minutes=60)

    return None


def get_calendar_status() -> dict:
    """Get current editorial calendar status for monitoring/dashboard."""
    return {
        "in_silence_window": is_in_silence_window(),
        "posts_last_hour": get_recent_posts_count(60),
        "posts_today": get_recent_posts_count_today(),
        "max_per_hour": MAX_POSTS_PER_HOUR,
        "max_per_day": MAX_POSTS_PER_DAY,
        "silence_window": f"{SILENCE_START:02d}:00-{SILENCE_END:02d}:00 UTC",
        "max_consecutive_source": MAX_CONSECUTIVE_SAME_SOURCE,
        "max_consecutive_topic": MAX_CONSECUTIVE_SAME_TOPIC,
    }
