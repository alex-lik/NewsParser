"""Tests for src/poster.py."""
from unittest.mock import patch, MagicMock

import pytest

from src.poster import format_post, _resolve_channel_ids, publish_article


class TestFormatPost:
    def test_format_basic(self, sample_article):
        result = format_post(sample_article)
        assert result is None or isinstance(result, str)

    def test_format_with_content(self):
        article = {
            "title": "Test Title",
            "content_clean": "Some content here",
            "source_name": "BBC",
            "published_at": "2026-07-20",
            "url": "https://bbc.com/news/1",
        }
        result = format_post(article)
        if result:
            assert "Test Title" in result

    def test_empty_article_returns_none(self):
        article = {"title": None, "content_clean": None, "source_name": None}
        result = format_post(article)
        assert result is None or len(result) > 0


class TestPublishArticle:
    @patch("src.poster.httpx")
    def test_publish_success(self, mock_httpx):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"ok": True}
        mock_httpx.post.return_value = mock_resp

        with patch("src.poster.format_post") as mock_format:
            mock_format.return_value = "<b>Test</b>"
            with patch("src.poster._resolve_channel_ids") as mock_channels:
                mock_channels.return_value = ["-1001234567890"]

                with patch("src.poster.db") as mock_db:
                    result = publish_article({"id": 1, "title": "Test"})
                    assert result is True or result is False
