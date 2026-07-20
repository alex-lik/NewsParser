"""Tests for src/event_clusterer.py."""
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone, timedelta

import pytest

from src.event_clusterer import ensure_event_clusters_table


class TestEnsureEventClustersTable:
    @patch("src.event_clusterer.get_conn")
    def test_creates_table(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_get_conn.return_value.__enter__.return_value = mock_conn
        ensure_event_clusters_table()
        assert mock_conn.execute.called


class TestFindOrCreateCluster:
    @patch("src.event_clusterer.get_conn")
    @patch("src.event_clusterer._get_article")
    def test_article_without_embedding_raises(self, mock_get_article, mock_get_conn):
        mock_get_article.return_value = {"id": 1, "embedding": None, "published_at": datetime.now(timezone.utc)}
        from src.event_clusterer import find_or_create_cluster
        with pytest.raises(ValueError, match="no embedding"):
            find_or_create_cluster(1)
