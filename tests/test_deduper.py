"""Tests for src/deduper.py."""
from unittest.mock import patch, MagicMock

import pytest

from src.deduper import mark_duplicates, _normalize_title, mark_duplicates_simple, dedup_embedding


class TestNormalizeTitle:
    def test_normalize_title(self):
        assert _normalize_title("  Hello — World! ") == "hello world"
        assert _normalize_title("Test (2024)") == "test 2024"
        assert _normalize_title("") == ""


class TestMarkDuplicatesSimple:
    @patch("src.db.get_conn")
    @patch("src.deduper._normalize_title")
    def test_empty(self, mock_norm, mock_get_conn):
        mock_conn = MagicMock()
        mock_get_conn.return_value.__enter__.return_value = mock_conn
        mock_conn.execute.return_value.fetchall.return_value = []
        result = mark_duplicates_simple()
        assert result == 0


class TestDedupEmbedding:
    @patch("src.db.get_conn")
    @patch("src.deduper.get_unprocessed_with_embedding")
    def test_no_unprocessed(self, mock_get_up, mock_get_conn):
        mock_get_up.return_value = []
        mock_conn = MagicMock()
        mock_get_conn.return_value.__enter__.return_value = mock_conn
        result = dedup_embedding()
        assert result == 0


class TestMarkDuplicates:
    @patch("src.db.get_conn")
    @patch("src.deduper.run_periodic_clustering")
    @patch("src.deduper.mark_duplicates_simple")
    def test_mark_duplicates(self, mock_simple, mock_clustering, mock_get_conn):
        mock_simple.return_value = 0
        mock_conn = MagicMock()
        mock_get_conn.return_value.__enter__.return_value = mock_conn
        result = mark_duplicates()
        assert result is None
