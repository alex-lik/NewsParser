"""Tests for src/alerts.py."""
from unittest.mock import patch, MagicMock

import pytest

from src.alerts import send_alert


class TestSendAlert:
    @patch("src.alerts.httpx.post")
    @patch("src.alerts.TG_BOT_TOKEN", "test_token")
    @patch("src.alerts.ADMIN_CHAT_ID", "123456")
    def test_send_alert_success(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"ok": True}
        mock_post.return_value = mock_resp

        result = send_alert("Test message", level="info")
        assert result is True
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        assert "sendMessage" in args[0]
        assert kwargs["json"]["chat_id"] == "123456"

    @patch("src.alerts.TG_BOT_TOKEN", "")
    def test_no_token(self):
        result = send_alert("Test")
        assert result is False

    @patch("src.alerts.TG_BOT_TOKEN", "token")
    @patch("src.alerts.ADMIN_CHAT_ID", "")
    def test_no_chat_id(self):
        result = send_alert("Test")
        assert result is False

    @patch("src.alerts.httpx.post")
    @patch("src.alerts.TG_BOT_TOKEN", "test_token")
    @patch("src.alerts.ADMIN_CHAT_ID", "123")
    def test_api_failure(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"ok": False, "description": "Bad Request"}
        mock_post.return_value = mock_resp

        result = send_alert("Test", level="critical")
        assert result is False

    @patch("src.alerts.httpx.post")
    @patch("src.alerts.TG_BOT_TOKEN", "test")
    @patch("src.alerts.ADMIN_CHAT_ID", "123")
    def test_network_error(self, mock_post):
        mock_post.side_effect = Exception("Connection refused")
        result = send_alert("Test")
        assert result is False

    def test_all_levels_have_emoji(self):
        src = __import__("src.alerts", fromlist=["EMOJI_MAP"])
        assert "info" in src.EMOJI_MAP
        assert "warning" in src.EMOJI_MAP
        assert "critical" in src.EMOJI_MAP
