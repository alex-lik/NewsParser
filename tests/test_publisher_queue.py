"""Tests for src/publisher_queue.py — priority queue logic."""
import json
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock

import pytest

from src.publisher_queue import calculate_priority, get_next_publish_time, schedule_article, process_queue


class TestCalculatePriority:
    def test_tier_1_lowest_priority(self, sample_article):
        sample_article["source_tier"] = 1
        p = calculate_priority(sample_article)
        assert 3 <= p <= 5  # low credibility = higher priority number (less urgent)

    def test_tier_5_highest_priority(self, sample_article):
        sample_article["source_tier"] = 5
        p = calculate_priority(sample_article)
        assert 1 <= p <= 4  # high credibility

    def test_default_tier(self, sample_article):
        del sample_article["source_tier"]
        p = calculate_priority(sample_article)
        assert 1 <= p <= 5

    def test_missing_published_at(self, sample_article):
        sample_article["published_at"] = None
        p = calculate_priority(sample_article)
        assert 1 <= p <= 5

    def test_very_fresh_article(self, sample_article):
        sample_article["published_at"] = datetime.now(timezone.utc) - timedelta(minutes=5)
        p = calculate_priority(sample_article)
        assert 1 <= p <= 5


class TestGetNextPublishTime:
    def test_priority_1_fast(self):
        t = get_next_publish_time(priority=1)
        assert isinstance(t, datetime)
        assert t > datetime.now(timezone.utc)

    def test_priority_5_default(self):
        t = get_next_publish_time()  # default priority=5
        assert isinstance(t, datetime)

    def test_priority_10_slowest(self):
        t = get_next_publish_time(priority=10)
        assert isinstance(t, datetime)

    def test_jitter_range(self):
        times = [get_next_publish_time(priority=5) for _ in range(20)]
        base_minutes = 180 / 5
        deltas = [(t - datetime.now(timezone.utc)).total_seconds() / 60 for t in times]
        for d in deltas:
            assert base_minutes * 0.7 <= d <= base_minutes * 1.3, f"Jitter out of range: {d}"


class TestScheduleArticle:
    @patch("src.publisher_queue.get_conn")
    def test_schedule_success(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_cur.rowcount = 1  # Return an int, not MagicMock
        mock_conn.execute.return_value = mock_cur
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        result = schedule_article(article_id=42, priority=3)
        assert result is True
        mock_conn.execute.assert_called_once()

    @patch("src.publisher_queue.get_conn")
    def test_schedule_default_priority(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_cur.rowcount = 1
        mock_conn.execute.return_value = mock_cur
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        result = schedule_article(article_id=42)
        assert result is True


class TestProcessQueue:
    @patch("src.publisher_queue.get_conn")
    @patch("src.publisher_queue.poster")
    def test_empty_queue(self, mock_poster, mock_get_conn):
        mock_conn = MagicMock()
        mock_get_conn.return_value.__enter__.return_value = mock_conn
        mock_conn.execute.return_value.fetchall.return_value = []

        stats = process_queue(batch_size=5)
        assert stats["total"] == 0
        assert stats["published"] == 0
        assert stats["skipped"] == 0

    @patch("src.publisher_queue.get_conn")
    @patch("src.publisher_queue.poster")
    def test_publish_one_article(self, mock_poster, mock_conn_get):
        mock_poster.publish_article.return_value = True
        mock_conn = MagicMock()
        now = datetime.now(timezone.utc)

        # Return one article ready for publishing
        mock_conn.execute.return_value.fetchall.return_value = [
            {"id": 1, "publish_priority": 1, "scheduled_publish_at": now - timedelta(minutes=5),
             "source_name": "Test", "title": "Test", "content_clean": "Content"},
        ]
        mock_conn_get.return_value.__enter__.return_value = mock_conn

        stats = process_queue(batch_size=5)
        assert stats["total"] == 1
        assert stats["published"] == 1
        assert mock_poster.publish_article.called

    @patch("src.publisher_queue.get_conn")
    @patch("src.publisher_queue.poster")
    def test_skip_future_scheduled(self, mock_poster, mock_conn_get):
        mock_conn = MagicMock()
        future = datetime.now(timezone.utc) + timedelta(hours=2)
        mock_conn.execute.return_value.fetchall.return_value = [
            {"id": 2, "publish_priority": 1, "scheduled_publish_at": future,
             "source_name": "Test", "title": "Test", "content_clean": "Content"},
        ]
        mock_conn_get.return_value.__enter__.return_value = mock_conn

        stats = process_queue(batch_size=5)
        assert stats["skipped"] == 1
        assert stats["published"] == 0
        assert not mock_poster.publish_article.called

    @patch("src.publisher_queue.get_conn")
    @patch("src.publisher_queue.poster")
    def test_publish_fails_counted(self, mock_poster, mock_conn_get):
        mock_poster.publish_article.return_value = False
        mock_conn = MagicMock()
        past = datetime.now(timezone.utc) - timedelta(minutes=30)
        mock_conn.execute.return_value.fetchall.return_value = [
            {"id": 3, "publish_priority": 1, "scheduled_publish_at": past,
             "source_name": "Test", "title": "Test", "content_clean": "Content"},
        ]
        mock_conn_get.return_value.__enter__.return_value = mock_conn

        stats = process_queue(batch_size=5)
        assert stats["failed"] == 1
        assert stats["published"] == 0
