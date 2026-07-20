"""SQLite storage: sources, articles, dedup tracking."""

import sqlite3
import time
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "news.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def init_db():
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS sources (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            rss_url     TEXT UNIQUE,
            topic       TEXT DEFAULT 'general',
            active      INTEGER DEFAULT 1,
            last_fetched TIMESTAMP,
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS articles (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id   INTEGER REFERENCES sources(id),
            url         TEXT UNIQUE NOT NULL,
            title       TEXT,
            content_raw TEXT,
            content_clean TEXT,
            summary     TEXT,
            published_at TIMESTAMP,
            language    TEXT DEFAULT 'ru',
            status      TEXT DEFAULT 'new',
            is_duplicate INTEGER DEFAULT 0,
            duplicate_of INTEGER,
            fetched_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            processed_at TIMESTAMP,
            published_at_tg TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_articles_status
            ON articles(status);
        CREATE INDEX IF NOT EXISTS idx_articles_url
            ON articles(url);
        CREATE INDEX IF NOT EXISTS idx_articles_published
            ON articles(published_at);
        CREATE INDEX IF NOT EXISTS idx_articles_source
            ON articles(source_id);
    """)
    conn.commit()
    conn.close()


def upsert_source(name: str, rss_url: str, topic: str = "general") -> int:
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO sources (name, rss_url, topic) VALUES (?, ?, ?) "
        "ON CONFLICT(rss_url) DO UPDATE SET name=excluded.name, topic=excluded.topic",
        (name, rss_url, topic),
    )
    conn.commit()
    row_id = cur.lastrowid or conn.execute(
        "SELECT id FROM sources WHERE rss_url=?", (rss_url,)
    ).fetchone()["id"]
    conn.close()
    return row_id


def insert_article(source_id: int, url: str, title: str | None,
                   content_raw: str | None, content_clean: str | None,
                   summary: str | None, published_at: str | None,
                   language: str = "ru") -> int | None:
    conn = get_conn()
    try:
        cur = conn.execute(
            """INSERT OR IGNORE INTO articles
               (source_id, url, title, content_raw, content_clean,
                summary, published_at, language)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (source_id, url, title, content_raw, content_clean,
             summary, published_at, language),
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def get_unprocessed_articles(limit: int = 50) -> list:
    conn = get_conn()
    rows = conn.execute(
        "SELECT a.*, s.name AS source_name "
        "FROM articles a "
        "JOIN sources s ON a.source_id = s.id "
        "WHERE a.status = 'new' "
        "ORDER BY a.published_at DESC "
        "LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_articles_by_status(status: str, limit: int = 50) -> list:
    conn = get_conn()
    rows = conn.execute(
        "SELECT a.*, s.name AS source_name "
        "FROM articles a "
        "JOIN sources s ON a.source_id = s.id "
        "WHERE a.status = ? "
        "ORDER BY a.published_at DESC "
        "LIMIT ?", (status, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_duplicate(article_id: int, duplicate_of: int):
    conn = get_conn()
    conn.execute(
        "UPDATE articles SET status='duplicate', is_duplicate=1, "
        "duplicate_of=?, processed_at=CURRENT_TIMESTAMP WHERE id=?",
        (duplicate_of, article_id),
    )
    conn.commit()
    conn.close()


def approve_article(article_id: int):
    conn = get_conn()
    conn.execute(
        "UPDATE articles SET status='approved', processed_at=CURRENT_TIMESTAMP WHERE id=?",
        (article_id,),
    )
    conn.commit()
    conn.close()


def mark_published(article_id: int):
    conn = get_conn()
    conn.execute(
        "UPDATE articles SET status='published', published_at_tg=CURRENT_TIMESTAMP WHERE id=?",
        (article_id,),
    )
    conn.commit()
    conn.close()


def count_articles(status: str | None = None) -> int:
    conn = get_conn()
    if status:
        count = conn.execute(
            "SELECT COUNT(*) FROM articles WHERE status=?", (status,)
        ).fetchone()[0]
    else:
        count = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
    conn.close()
    return count


def get_all_sources(active_only: bool = True) -> list:
    conn = get_conn()
    if active_only:
        rows = conn.execute(
            "SELECT * FROM sources WHERE active=1 ORDER BY name"
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM sources ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_last_fetched(source_id: int):
    conn = get_conn()
    conn.execute(
        "UPDATE sources SET last_fetched=CURRENT_TIMESTAMP WHERE id=?",
        (source_id,),
    )
    conn.commit()
    conn.close()
