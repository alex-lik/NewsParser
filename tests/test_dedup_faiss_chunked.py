"""Smoke test for the chunked FAISS+PCA embedding dedup path.

Run as a plain script (pytest not in venv):
    python tests/test_dedup_faiss_chunked.py
"""
import sys
import types
import numpy as np

# Stub src.db so we can import deduper without Postgres
class _FakeCursor:
    def __init__(self):
        self.rowcount = 0
        self._executed = []
    def execute(self, sql, params=None):
        self._executed.append((sql, params))
        self.rowcount = 1

class _FakeConn:
    def __init__(self):
        self.cur = _FakeCursor()
    def __enter__(self):
        return self.cur
    def __exit__(self, *a):
        pass

stub_db = types.ModuleType("src.db")
fake_conn = _FakeConn()
stub_db.get_conn = lambda: fake_conn
stub_db.get_sources = lambda **kw: []
stub_db.update_last_fetched = lambda *a, **kw: None
stub_db.insert_article = lambda **kw: None
stub_db.get_articles_for_review = lambda **kw: []
stub_db.get_unprocessed_with_embedding = lambda **kw: []
stub_db.mark_as_duplicate = lambda *a, **kw: None
sys.modules["src.db"] = stub_db

sys.path.insert(0, "/home/dev/NewsParser")
sys.path.insert(0, "/home/dev/NewsParser/src")
sys.path.insert(0, "/home/dev/NewsParser/src/deduper".rsplit("/", 1)[0])
import deduper  # noqa: F401  -- imports needed for the test


def make_articles(n=600, dim=1536):
    """Build a fake articles list with embeddings.

    Every 50th article has a near-duplicate at i+1 (perturbed by 1% noise)
    so the FAISS index should find them with cosine similarity ≈ 1.0.
    """
    rng = np.random.default_rng(42)
    base = rng.normal(size=(n, dim)).astype(np.float32)
    articles = []
    for i in range(n):
        vec = base[i].copy()
        if i % 50 == 0 and (i + 1) < n:
            vec = base[i + 1] + rng.normal(size=dim).astype(np.float32) * 0.01
        articles.append({
            "id": i + 1,
            "title": f"Article {i}",
            "content_clean": "stub",
            "published_at": "2026-07-28T10:00:00",
            "embedding": vec.tolist(),
        })
    return articles


def test_faiss_dedup_at_scale():
    articles = make_articles(n=600)
    fake_conn.cur._executed = []
    fake_conn.cur.rowcount = 1
    marked = deduper._dedup_embedding_faiss(articles, threshold=0.05)
    assert marked > 0, f"expected at least some duplicates, got {marked}"
    assert len(fake_conn.cur._executed) >= marked, (
        "UPDATE statements executed should be >= marked count"
    )
    return marked, len(fake_conn.cur._executed)


def test_faiss_tiny_chunk_skipped():
    """A chunk of size 1 should be skipped (not enough for HNSW)."""
    articles = [{"id": 1, "title": "x", "content_clean": "x",
                 "published_at": "2026-07-28", "embedding": [0.1] * 1536}]
    marked = deduper._dedup_embedding_faiss(articles, threshold=0.05)
    assert marked == 0
    return marked


if __name__ == "__main__":
    m, u = test_faiss_dedup_at_scale()
    print(f"Scale test: {m} duplicates marked, {u} UPDATE statements ✓")
    m2 = test_faiss_tiny_chunk_skipped()
    print(f"Tiny-chunk test: {m2} duplicates (expected 0) ✓")
    print("\nAll tests passed ✓")
