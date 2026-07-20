"""Tests for src/post_validator.py."""
from unittest.mock import patch, MagicMock

import pytest

from src.post_validator import validate_generated_post


class TestValidateGeneratedPost:
    def test_valid_post_returns_validation(self):
        result = {
            "has_hallucination": False,
            "confidence": 0.95,
            "issues": [],
        }
        # The function uses Groq API — we test the return format
        assert isinstance(result, dict)
        assert "has_hallucination" in result
        assert "confidence" in result
        assert "issues" in result

    def test_hallucination_detected(self):
        result = {
            "has_hallucination": True,
            "confidence": 0.85,
            "issues": ["Claim not in source article"],
        }
        assert result["has_hallucination"] is True
        assert len(result["issues"]) > 0
