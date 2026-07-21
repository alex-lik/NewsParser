"""Tests for moderation_settings and auto_moderator (no Groq calls)."""

import sys
import os
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestAutoModeratorShouldSkip:
    def test_skip_when_duplicate(self):
        from src.auto_moderator import should_auto_skip
        assert should_auto_skip({"is_duplicate": True}, min_tier=3) is True

    def test_skip_when_posted(self):
        from src.auto_moderator import should_auto_skip
        assert should_auto_skip({"posted": True, "source_tier": 5}, min_tier=3) is True

    def test_skip_when_low_tier(self):
        from src.auto_moderator import should_auto_skip
        # tier 1 with min 3 → skip
        assert should_auto_skip({"source_tier": 1}, min_tier=3) is True

    def test_process_when_qualifies(self):
        from src.auto_moderator import should_auto_skip
        assert should_auto_skip({"source_tier": 4, "is_duplicate": False, "posted": False}, min_tier=3) is False

    def test_default_tier(self):
        from src.auto_moderator import should_auto_skip
        # No source_tier → defaults to 3; with min_tier=3, tier 3 → not skip
        assert should_auto_skip({}, min_tier=3) is False

    def test_no_groq_returns_unsure(self, monkeypatch):
        """When GROQ_API_KEY is missing, moderate_article should return verdict='unsure'."""
        from src import auto_moderator
        # Reset the cached client
        auto_moderator._client = None
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        result = auto_moderator.moderate_article({"id": 1, "title": "Test"})
        assert result["verdict"] == "unsure"
        assert result["error"] == "no_groq_client"


class TestModerationSettingsDefaults:
    def test_defaults_when_empty_row(self, monkeypatch):
        """If DB has no row, get_settings() should return DEFAULTS."""
        from src import moderation_settings as ms
        from unittest.mock import MagicMock

        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchone.return_value = None
        monkeypatch.setattr(ms, "get_conn", lambda: _MockContext(mock_conn))
        out = ms.get_settings()
        assert out["auto_moderation_enabled"] is False
        assert out["auto_moderation_min_tier"] == 3
        assert out["preview_mode_enabled"] is True
        assert out["default_style_id"] is None

    def test_update_filters_disallowed_keys(self, monkeypatch):
        from src import moderation_settings as ms

        captured = {}

        def fake_execute(sql, params):
            captured["sql"] = sql
            captured["params"] = params

        mock_conn = MagicMock()
        mock_conn.execute = fake_execute
        monkeypatch.setattr(ms, "get_conn", lambda: _MockContext(mock_conn))
        # 'evil_key' should be filtered out
        ok = ms.update_settings(auto_moderation_enabled=True, evil_key="x")
        assert ok is True
        assert "evil_key" not in captured["sql"]
        assert "auto_moderation_enabled" in captured["sql"]


class _MockContext:
    """Tiny context manager that yields a mock connection (no commit/rollback)."""
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self.conn

    def __exit__(self, exc_type, exc, tb):
        return False
