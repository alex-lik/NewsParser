"""PostgreSQL + pgvector database module for NewsParser."""

import os
from pathlib import Path

import psycopg
import psycopg.rows
import yaml
from dotenv import load_dotenv

load_dotenv()

DB_URL = (
    f"postgresql://{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}"
    f"@postgres:5432/{os.environ['POSTGRES_DB']}"
    f"?sslmode=disable"
)


def get_conn() -> psycopg.Connection:
    return psycopg.connect(DB_URL, row_factory=psycopg.rows.dict_row)


def init_sources(path: str = "config/sources.yaml") -> None:
    data = yaml.safe_load(Path(path).read_text())
    with get_conn() as conn:
        for src in data.get("sources", []):
            conn.execute(
                """INSERT INTO sources (name, rss_url, topic, lang, active, credibility_tier)
                   VALUES (%s, %s, %s, %s, TRUE, %s)
                   ON CONFLICT (rss_url) DO NOTHING""",
                (src["name"], src["rss_url"], src.get("topic", "general"),
                 src.get("lang", "ru"), src.get("tier", 3)),
            )


def insert_article(
    source_id: int,
    url: str,
    title: str | None,
    content_clean: str | None,
    published_at: str | None,
    language: str = "ru",
    image_url: str | None = None,
) -> int | None:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO articles (source_id, url, title, content_clean, published_at, language, image_url, source_tier)
               VALUES (%s, %s, %s, %s, %s, %s, %s, (SELECT credibility_tier FROM sources WHERE id = %s))
               ON CONFLICT (url) DO NOTHING
               RETURNING id""",
            (source_id, url, title, content_clean, published_at, language, image_url, source_id),
        )
        row = cur.fetchone()
        return row["id"] if row else None


def get_articles_for_review(limit: int = 50) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT a.*, s.name AS source_name
               FROM articles a
               JOIN sources s ON a.source_id = s.id
               WHERE a.is_duplicate = FALSE AND a.posted = FALSE
               ORDER BY a.published_at DESC
               LIMIT %s""",
            (limit,),
        ).fetchall()
        return list(rows)


def mark_as_duplicate(article_id: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE articles SET is_duplicate = TRUE WHERE id = %s",
            (article_id,),
        )


def approve_article(article_id: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE articles SET posted = TRUE WHERE id = %s",
            (article_id,),
        )


def set_auto_moderation(article_id: int, status: str, reason: str = "") -> None:
    """Mark an article's auto_moderation_status ('auto_approved' / 'auto_rejected').

    The reason is stored in validation_issues for traceability.
    """
    with get_conn() as conn:
        conn.execute(
            "UPDATE articles SET validation_issues = %s WHERE id = %s",
            (f"[auto_mod] {status}: {reason}" if reason else f"[auto_mod] {status}",
             article_id),
        )


def get_sources(active_only: bool = True) -> list[dict]:
    with get_conn() as conn:
        if active_only:
            rows = conn.execute(
                "SELECT * FROM sources WHERE active = TRUE ORDER BY name"
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM sources ORDER BY name").fetchall()
        return list(rows)


def update_source_schedule(source_id: int, schedule_cron: str | None,
                           schedule_enabled: bool = True) -> bool:
    """Update schedule_cron + schedule_enabled for a source.

    Args:
        source_id: source PK
        schedule_cron: 5-field cron string, or None to clear (use global default)
        schedule_enabled: True to enable, False to pause

    Returns:
        True if a row was updated, False if not found.
    """
    with get_conn() as conn:
        cur = conn.execute(
            """UPDATE sources
               SET schedule_cron = %s,
                   schedule_enabled = %s
               WHERE id = %s""",
            (schedule_cron, schedule_enabled, source_id),
        )
        return (cur.rowcount or 0) > 0


def get_due_sources(default_cron: str | None = None) -> list[dict]:
    """Return active sources whose schedule matches the current minute.

    The caller is responsible for invoking this once per minute (e.g. from
    systemd timer or cron). default_cron is used when schedule_cron is NULL.
    The current implementation does not parse cron — it just returns ALL
    active sources. The actual cron filtering is done in
    scripts/scheduled_fetch.py which uses croniter.

    This function exists so the dashboard / scripts can call a single
    DB helper to enumerate sources for scheduling, regardless of
    whether per-source schedules are configured.
    """
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT id, name, rss_url, schedule_cron, schedule_enabled
               FROM sources
               WHERE active = TRUE AND schedule_enabled = TRUE
               ORDER BY name"""
        ).fetchall()
        return list(rows)


def get_articles_for_generation(limit: int = 50) -> list[dict]:
    """Return non-duplicate unposted articles that need a Telegram post generated."""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT a.*, s.name AS source_name
               FROM articles a
               JOIN sources s ON a.source_id = s.id
               WHERE a.is_duplicate = FALSE
                 AND a.posted = FALSE
                 AND a.generated_post_text IS NULL
                 AND a.content_clean IS NOT NULL
               ORDER BY a.published_at DESC
               LIMIT %s""",
            (limit,),
        ).fetchall()
        return list(rows)


def save_generated_post(article_id: int, post_text: str) -> None:
    """Store the LLM-generated post text for an article."""
    with get_conn() as conn:
        conn.execute(
            "UPDATE articles SET generated_post_text = %s WHERE id = %s",
            (post_text, article_id),
        )


def set_approval_status(article_id: int, status: str, deadline=None) -> None:
    """Update approval_status and optionally approval_deadline for an article."""
    with get_conn() as conn:
        if deadline is not None:
            conn.execute(
                """UPDATE articles
                   SET approval_status = %s, approval_deadline = %s
                   WHERE id = %s""",
                (status, deadline, article_id),
            )
        else:
            conn.execute(
                "UPDATE articles SET approval_status = %s WHERE id = %s",
                (status, article_id),
            )


def get_articles_to_publish(limit: int = 50) -> list[dict]:
    """Return articles with generated posts ready to be published."""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT a.*, s.name AS source_name
               FROM articles a
               JOIN sources s ON a.source_id = s.id
               WHERE a.is_duplicate = FALSE
                 AND a.posted = FALSE
                 AND a.generated_post_text IS NOT NULL
               ORDER BY a.published_at DESC
               LIMIT %s""",
            (limit,),
        ).fetchall()
        return list(rows)


def get_unprocessed_with_embedding() -> list[dict]:
    """Return articles that have embeddings but haven't been dedup-checked yet."""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT id, title, content_clean, embedding, published_at
               FROM articles
               WHERE embedding IS NOT NULL
                 AND is_duplicate = FALSE
               ORDER BY published_at DESC"""
        ).fetchall()
        return list(rows)


def update_last_fetched(source_id: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE sources SET last_fetched = NOW() WHERE id = %s",
            (source_id,),
        )
