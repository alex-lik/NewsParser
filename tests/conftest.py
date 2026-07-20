"""Shared fixtures and mocks for NewsParser tests."""
import os
import sys
from unittest.mock import MagicMock, patch
from types import ModuleType

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Set required env vars before any imports
os.environ.setdefault("POSTGRES_USER", "test_user")
os.environ.setdefault("POSTGRES_PASSWORD", "test_pass")
os.environ.setdefault("POSTGRES_DB", "test_db")

# Create proper mock modules with submodule support
class MockModule(ModuleType):
    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return MagicMock(name=f"mock_psycopg.{name}")

# Mock psycopg with submodule support
mock_psycopg = MockModule("psycopg")
mock_psycopg.__path__ = []
sys.modules["psycopg"] = mock_psycopg
sys.modules["psycopg.rows"] = MagicMock(name="mock_psycopg.rows")
sys.modules["psycopg.sql"] = MagicMock(name="mock_psycopg.sql")
sys.modules["psycopg.types"] = MagicMock(name="mock_psycopg.types")

# Mock other external deps
for mod_name in ["groq", "sentence_transformers", "streamlit", "feedparser",
                  "trafilatura", "httpx"]:
    sys.modules[mod_name] = MagicMock()

# Mock telegram with submodule support
mock_tg = MockModule("telegram")
sys.modules["telegram"] = mock_tg
sys.modules["telegram.ext"] = MagicMock(name="mock_telegram.ext")

# Mock other flat deps
for mod_name in ["apscheduler", "rapidfuzz", "bs4", "yaml", "dotenv"]:
    sys.modules[mod_name] = MagicMock()


@pytest.fixture
def mock_db():
    """Mock get_conn with MagicMock connection and cursor."""
    with patch("src.db.get_conn") as mock:
        conn = MagicMock()
        mock.return_value.__enter__.return_value = conn
        mock.return_value.__exit__.return_value = None
        yield conn


@pytest.fixture
def sample_article():
    return {
        "id": 1,
        "source_id": 1,
        "url": "https://example.com/news/1",
        "title": "Test Article",
        "content_raw": "Full raw content here...",
        "content_clean": "Clean content for testing",
        "summary": "Test summary",
        "image_url": "https://example.com/img.jpg",
        "published_at": "2026-07-20T12:00:00",
        "language": "ru",
        "source_tier": 3,
        "is_duplicate": False,
        "posted": False,
        "generated_post_text": None,
        "approval_status": "new",
        "publish_priority": 5,
        "source_name": "Test Source",
        "event_cluster_id": None,
        "is_canonical": None,
    }


@pytest.fixture
def sample_source():
    return {
        "id": 1,
        "name": "Test Source",
        "rss_url": "https://example.com/rss",
        "topic": "general",
        "lang": "ru",
        "active": True,
        "credibility_tier": 3,
        "trust_score": 0.7,
    }
