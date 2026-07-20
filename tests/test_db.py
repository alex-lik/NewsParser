"""Tests for src/db.py — database operations."""
from unittest.mock import patch, MagicMock

import pytest

from src.db import insert_article, get_articles_for_review, get_conn, get_sources


class TestInsertArticle:
    @patch("src.db.get_conn")
    def test_insert_success(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = {"id": 42}
        mock_conn.execute.return_value = mock_cur
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        aid = insert_article(
            source_id=1,
            url="https://example.com/news",
            title="Test",
            content_clean="Content",
            published_at="2026-07-20T12:00:00",
        )
        assert aid == 42

    @patch("src.db.get_conn")
    def test_insert_conflict_returns_none(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = None
        mock_conn.execute.return_value = mock_cur
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        aid = insert_article(
            source_id=1,
            url="https://example.com/dup",
            title="Duplicate",
            content_clean="Content",
            published_at="2026-07-20T12:00:00",
        )
        assert aid is None


class TestGetArticlesForReview:
    @patch("src.db.get_conn")
    def test_returns_list(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchall.return_value = [
            {"id": 1, "title": "A", "source_name": "Src"},
            {"id": 2, "title": "B", "source_name": "Src"},
        ]
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        articles = get_articles_for_review(limit=10)
        assert len(articles) == 2


class TestGetSources:
    @patch("src.db.get_conn")
    def test_get_all_sources(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchall.return_value = [
            {"id": 1, "name": "BBC", "rss_url": "https://bbc.com/rss"},
        ]
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        sources = get_sources(active_only=False)
        assert len(sources) == 1
        assert sources[0]["name"] == "BBC"

    @patch("src.db.get_conn")
    def test_get_active_only(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchall.return_value = []
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        sources = get_sources(active_only=True)
        assert sources == []


class TestGetConn:
    @patch("src.db.psycopg.connect")
    def test_connect_string(self, mock_connect):
        mock_conn = MagicMock()
        mock_connect.return_value = mock_conn

        with get_conn() as conn:
            assert conn is not None
