"""Tests for src/style_manager.py."""
from unittest.mock import patch, MagicMock

import pytest

from src.style_manager import get_all_styles, create_style, update_style


class TestGetAllStyles:
    @patch("src.style_manager.get_conn")
    def test_returns_list(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchall.return_value = [
            {"id": 1, "name": "default", "prompt_template": "Write post"},
        ]
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        styles = get_all_styles()
        assert len(styles) == 1
        assert styles[0]["name"] == "default"


class TestCreateStyle:
    @patch("src.style_manager.get_conn")
    def test_create_style(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = {"id": 5}
        mock_conn.execute.return_value = mock_cur
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        sid = create_style("new_style", "New Display", "Prompt text", 0.5, 500)
        assert sid == 5


class TestUpdateStyle:
    @patch("src.style_manager.get_conn")
    def test_update_nonexistent(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_cur.rowcount = 0
        mock_conn.execute.return_value = mock_cur
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        result = update_style(999, name="ghost")
        assert result is False
