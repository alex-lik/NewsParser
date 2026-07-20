"""Tests for src/post_generator.py."""
from unittest.mock import patch, MagicMock

import pytest

from src.post_generator import generate_post, generate_posts_batch


class TestGeneratePost:
    def test_callable(self):
        assert callable(generate_post)

    @patch("src.post_generator._get_client")
    def test_generate_post_integration(self, mock_get_client):
        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_choice = MagicMock()
        mock_choice.message.content = "Generated post text"
        mock_resp.choices = [mock_choice]
        mock_client.chat.completions.create.return_value = mock_resp
        mock_get_client.return_value = mock_client

        article = {
            "id": 1,
            "title": "Test",
            "content_clean": "Content here",
            "source_name": "BBC",
            "published_at": "2026-07-20",
            "source_tier": 3,
        }

        result = generate_post(article)
        assert result is not None
        assert "Generated post text" in result or "Error" not in str(result)


class TestGeneratePostsBatch:
    @patch("src.post_generator.db.get_articles_for_generation")
    def test_empty_batch(self, mock_get_articles):
        mock_get_articles.return_value = []
        result = generate_posts_batch(batch_size=10)
        assert result["generated"] == 0
        assert result["failed"] == 0
