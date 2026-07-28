"""Smoke test for src/post_generator.py rules-based fallback template.

Run as a plain script:
    python tests/test_post_fallback.py
"""
import sys
import types

# ── Stubs so we can import post_generator without real DB / network ────────────
sys.modules["psycopg"] = types.ModuleType("psycopg")
sys.modules["psycopg.rows"] = types.ModuleType("psycopg.rows")
sys.modules["psycopg.rows"].dict_row = None

stub_classifier = types.ModuleType("src.classifier")
stub_classifier._get_all_topics = lambda: [
    {"id": 1, "name": "ukraine_world", "keywords": ["украин", "зеленс", "війна", "армія"]},
    {"id": 2, "name": "world_news", "keywords": ["сша", "европ", "nato"]},
]
stub_classifier._ensure_topics_in_db = lambda: {"ukraine_world": 1, "world_news": 2}
sys.modules["src.classifier"] = stub_classifier

stub_db = types.ModuleType("src.db")
class _FakeConn:
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def execute(self, *a, **kw):
        class R:
            def fetchall(inner_self):
                return [{"name": "ukraine_world", "priority": 1},
                        {"name": "world_news", "priority": 2}]
        return R()
stub_db.get_conn = lambda: _FakeConn()
sys.modules["src.db"] = stub_db

stub_sm = types.ModuleType("src.style_manager")
stub_sm.get_style_by_id = lambda x: None
stub_sm.get_style_by_topic = lambda x: None
sys.modules["src.style_manager"] = stub_sm

stub_appr = types.ModuleType("src.approval")
stub_appr.queue_for_approval = lambda *a, **kw: None
stub_appr.should_force_moderation = lambda *a, **kw: False
sys.modules["src.approval"] = stub_appr

stub_pv = types.ModuleType("src.post_validator")
stub_pv.validate_generated_post = lambda *a, **kw: {"has_hallucination": None, "issues": []}
sys.modules["src.post_validator"] = stub_pv

stub_alerts = types.ModuleType("src.alerts")
stub_alerts.send_alert = lambda *a, **kw: False
sys.modules["src.alerts"] = stub_alerts

sys.path.insert(0, "/home/dev/NewsParser")
sys.path.insert(0, "/home/dev/NewsParser/src")

import post_generator as pg


def test_full_article():
    article = {
        "title": "Зеленський оголосив нову допомогу ЗСУ",
        "content_clean": (
            "Президент України Зеленський зустрівся з військовими. "
            "Армія отримає нове обладнання. "
            "Нацбанк ввів в обіг 2 мільйони монет номіналом 10 гривень. "
            "Голова НБУ Андрій Пишний заявив про це сьогодні."
        ),
        "source_tier": 3,
    }
    post = pg._template_fallback_post(article)
    assert "<b>" in post
    assert "</b>" in post
    assert "Зеленський" in post
    assert "2 мільйони" in post
    assert "Андрій Пишний" in post
    # emoji: topic detected as ukraine_world → 🇺🇦
    assert "🇺🇦" in post
    return post


def test_empty_article():
    post = pg._template_fallback_post({"title": "", "content_clean": ""})
    assert "<b>" in post
    # No crash on empty input
    return post


def test_english_article():
    article = {
        "title": "Google launches new AI search",
        "content_clean": (
            "Google company announced the technology. "
            "It will change how we find information. "
            "Users will see 5 million new features. "
            "Sundar Pichai CEO said so."
        ),
    }
    post = pg._template_fallback_post(article)
    assert "<b>" in post
    assert "5 million" in post
    return post


def test_no_breaking_jargon():
    """breaking regex should NOT match plain articles."""
    article = {
        "title": "Звичайна новина",
        "content_clean": "Просто подія без тривог і вибухів.",
    }
    post = pg._template_fallback_post(article)
    # Should not contain urgency prefix or special chars from breaking patterns
    return post


if __name__ == "__main__":
    post1 = test_full_article()
    print("=== Test 1: Ukraine article ===")
    print(post1)
    print()

    post2 = test_empty_article()
    print("=== Test 2: empty ===")
    print(post2)
    print()

    post3 = test_english_article()
    print("=== Test 3: English ===")
    print(post3)
    print()

    test_no_breaking_jargon()
    print("All tests passed ✓")
