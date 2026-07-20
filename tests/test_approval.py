"""Tests for src/approval.py."""
from unittest.mock import patch, MagicMock

import pytest

from src.approval import should_force_moderation, approve_and_schedule


class TestShouldForceModeration:
    def test_tier_1_no(self):
        assert should_force_moderation({"source_tier": 1}) is False

    def test_tier_3_no(self):
        assert should_force_moderation({"source_tier": 3}) is False

    def test_tier_4_yes(self):
        assert should_force_moderation({"source_tier": 4}) is True

    def test_tier_5_yes(self):
        assert should_force_moderation({"source_tier": 5}) is True

    def test_missing_tier_no(self):
        assert should_force_moderation({}) is False

    def test_default_tier_no(self):
        assert should_force_moderation({"source_tier": 3}) is False


class TestApproveAndSchedule:
    @patch("src.approval.schedule_article")
    @patch("src.approval.calculate_priority")
    @patch("src.approval.db.set_approval_status")
    @patch("src.approval.db.get_conn")
    def test_approve_and_schedule_success(
        self, mock_get_conn, mock_set_status, mock_calc_prio, mock_schedule
    ):
        mock_conn = MagicMock()
        mock_row = MagicMock()
        mock_row.__getitem__.return_value = "some_value"
        mock_conn.execute.return_value.fetchone.return_value = {"id": 1, "source_tier": 3}
        mock_get_conn.return_value.__enter__.return_value = mock_conn
        mock_calc_prio.return_value = 3
        mock_schedule.return_value = True

        result = approve_and_schedule(42)
        assert result is True
        mock_calc_prio.assert_called_once()
        mock_schedule.assert_called_once_with(42, 3)

    @patch("src.approval.schedule_article")
    @patch("src.approval.db.get_conn")
    def test_schedule_fails_returns_false(self, mock_get_conn, mock_schedule):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchone.return_value = {"id": 1}
        mock_get_conn.return_value.__enter__.return_value = mock_conn
        mock_schedule.return_value = False

        result = approve_and_schedule(42)
        assert result is False

    @patch("src.approval.db.get_conn")
    def test_article_not_found(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchone.return_value = None
        mock_get_conn.return_value.__enter__.return_value = mock_conn

        result = approve_and_schedule(999)
        assert result is False

    def test_force_moderate_tier4(self):
        assert should_force_moderation({"source_tier": 4}) is True
