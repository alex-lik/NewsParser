"""Tests for auto_approve_pipeline (without actual LLM calls)."""

import sys
import os
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _make_article(**overrides):
    base = {
        "id": 1,
        "title": "Test",
        "source_name": "BBC Ukrainian",
        "source_id": 1,
        "source_tier": 3,
        "is_duplicate": False,
        "posted": False,
        "validation_issues": None,
        "content_clean": "Some text",
    }
    base.update(overrides)
    return base


class TestRunAutoApprove:
    def test_skips_duplicate_article(self):
        """Duplicate articles should be skipped, not moderated."""
        from src.auto_approve_pipeline import run_auto_approve

        with patch("src.auto_approve_pipeline.get_articles_for_review",
                   return_value=[_make_article(is_duplicate=True)]):
            stats = run_auto_approve(limit=10, dry_run=True)
        assert stats["scanned"] == 1
        assert stats["skipped"] == 1
        assert stats["approved"] == 0

    def test_skips_posted_article(self):
        from src.auto_approve_pipeline import run_auto_approve

        with patch("src.auto_approve_pipeline.get_articles_for_review",
                   return_value=[_make_article(posted=True)]):
            stats = run_auto_approve(limit=10, dry_run=True)
        assert stats["skipped"] == 1

    def test_skips_already_automoderated(self):
        from src.auto_approve_pipeline import run_auto_approve

        with patch("src.auto_approve_pipeline.get_articles_for_review",
                   return_value=[_make_article(validation_issues="[auto_mod] auto_approved")]):
            stats = run_auto_approve(limit=10, dry_run=True)
        assert stats["skipped"] == 1

    def test_unsure_article_counted_as_unsure(self):
        """When LLM says 'unsure', article falls through to manual."""
        from src.auto_approve_pipeline import run_auto_approve

        article = _make_article()
        with patch("src.auto_approve_pipeline.get_articles_for_review",
                   return_value=[article]), \
             patch("src.auto_approve_pipeline.auto_moderator.moderate_article",
                   return_value={"verdict": "unsure", "confidence": 0.9,
                                 "reason": "непонятно", "error": None}):
            stats = run_auto_approve(limit=10, dry_run=True)
        assert stats["unsure"] == 1
        assert stats["approved"] == 0
        assert stats["rejected"] == 0

    def test_low_confidence_approve_is_unsure(self):
        """Approve with low confidence → unsure (manual review)."""
        from src.auto_approve_pipeline import run_auto_approve

        with patch("src.auto_approve_pipeline.get_articles_for_review",
                   return_value=[_make_article()]), \
             patch("src.auto_approve_pipeline.auto_moderator.moderate_article",
                   return_value={"verdict": "approve", "confidence": 0.5,
                                 "reason": "ok", "error": None}):
            stats = run_auto_approve(limit=10, min_confidence=0.7, dry_run=True)
        assert stats["unsure"] == 1
        assert stats["approved"] == 0

    def test_high_confidence_approve_in_dryrun(self):
        from src.auto_approve_pipeline import run_auto_approve

        with patch("src.auto_approve_pipeline.get_articles_for_review",
                   return_value=[_make_article()]), \
             patch("src.auto_approve_pipeline.auto_moderator.moderate_article",
                   return_value={"verdict": "approve", "confidence": 0.95,
                                 "reason": "ok", "error": None}):
            stats = run_auto_approve(limit=10, min_confidence=0.7, dry_run=True)
        assert stats["approved"] == 1

    def test_high_confidence_reject_marked(self):
        from src.auto_approve_pipeline import run_auto_approve

        with patch("src.auto_approve_pipeline.get_articles_for_review",
                   return_value=[_make_article()]), \
             patch("src.auto_approve_pipeline.auto_moderator.moderate_article",
                   return_value={"verdict": "reject", "confidence": 0.9,
                                 "reason": "spam", "error": None}), \
             patch("src.auto_approve_pipeline.db.set_auto_moderation") as mock_set:
            stats = run_auto_approve(limit=10, min_confidence=0.7, dry_run=False)
        assert stats["rejected"] == 1
        mock_set.assert_called_once()
        args, _ = mock_set.call_args
        assert args[1] == "auto_rejected"

    def test_groq_error_counted_as_error(self):
        from src.auto_approve_pipeline import run_auto_approve

        with patch("src.auto_approve_pipeline.get_articles_for_review",
                   return_value=[_make_article()]), \
             patch("src.auto_approve_pipeline.auto_moderator.moderate_article",
                   return_value={"verdict": "unsure", "confidence": 0.0,
                                 "reason": "", "error": "no_groq_client"}):
            stats = run_auto_approve(limit=10, dry_run=True)
        assert stats["errors"] == 1
        assert stats["approved"] == 0
        assert stats["rejected"] == 0

    def test_respects_limit(self):
        """Even if more articles returned, stop at limit."""
        from src.auto_approve_pipeline import run_auto_approve

        articles = [_make_article(id=i) for i in range(20)]
        with patch("src.auto_approve_pipeline.get_articles_for_review",
                   return_value=articles), \
             patch("src.auto_approve_pipeline.auto_moderator.moderate_article",
                   return_value={"verdict": "unsure", "confidence": 0.5,
                                 "reason": "", "error": None}):
            stats = run_auto_approve(limit=5, dry_run=True)
        assert stats["scanned"] == 5
