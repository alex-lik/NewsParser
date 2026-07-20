"""Tests for src/analytics.py."""
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone, timedelta

import pytest

from src.analytics import get_basic_stats, get_posts_by_topic, get_top_sources, get_daily_activity


class TestGetBasicStats:
    @patch("src.analytics.get_conn")
    def test_basic_stats(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_row = {"total_articles": 100, "published": 50, "duplicates": 10, "pending": 40}
        mock_conn.execute.return_value.fetchone.return_value = mock_row
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        stats = get_basic_stats(days=7)
        assert stats["total_articles"] == 100
        assert stats["published"] == 50
        assert stats["duplicates"] == 10

    @patch("src.analytics.get_conn")
    def test_empty_stats(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_row = {"total_articles": 0, "published": 0, "duplicates": 0, "pending": 0}
        mock_conn.execute.return_value.fetchone.return_value = mock_row
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        stats = get_basic_stats(days=30)
        assert stats["total_articles"] == 0


class TestGetPostsByTopic:
    @patch("src.analytics.get_conn")
    def test_returns_list(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchall.return_value = [
            {"topic_name": "Politics", "count": 15},
            {"topic_name": "Economy", "count": 10},
        ]
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        result = get_posts_by_topic(days=7)
        assert len(result) == 2
        assert result[0]["topic_name"] == "Politics"

    @patch("src.analytics.get_conn")
    def test_empty(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchall.return_value = []
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        result = get_posts_by_topic(days=7)
        assert result == []


class TestGetTopSources:
    @patch("src.analytics.get_conn")
    def test_returns_list(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchall.return_value = [
            {"source_name": "BBC", "article_count": 30, "avg_credibility_tier": 4.5},
            {"source_name": "UP", "article_count": 20, "avg_credibility_tier": 3.2},
        ]
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        result = get_top_sources(days=7, limit=10)
        assert len(result) == 2
        assert result[0]["source_name"] == "BBC"


class TestGetDailyActivity:
    @patch("src.analytics.get_conn")
    def test_returns_list(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchall.return_value = [
            {"date": "2026-07-19", "count": 12},
            {"date": "2026-07-20", "count": 8},
        ]
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        result = get_daily_activity(days=7)
        assert len(result) == 2
