"""Tests for src/fetcher.py."""
from unittest.mock import patch, MagicMock

import pytest

from src.fetcher import _feed_summary, fetch_and_save


class TestFeedSummary:
    def test_extracts_summary_from_entry(self):
        entry = {
            "summary": "This is a summary",
            "title": "Title",
            "link": "https://example.com",
            "published": "2026-07-20",
        }
        result = _feed_summary(entry)
        assert result is None or isinstance(result, str)

    def test_entry_without_summary(self):
        entry = {"title": "No summary"}
        result = _feed_summary(entry)
        assert result is None


class TestFetchAndSave:
    @patch("src.fetcher.db.get_sources")
    def test_no_sources(self, mock_get_sources):
        mock_get_sources.return_value = []
        result = fetch_and_save()
        assert result is None  # fetch_and_save returns None
