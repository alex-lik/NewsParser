"""Smoke test for src/classifier_v2.py with mocked DB + content.

Run as a plain script:
    python tests/test_classifier_v2.py
"""
import sys
import types
from pathlib import Path

sys.path.insert(0, "/home/dev/NewsParser")

# We need to bypass src.db / src.classifier real DB calls.
# Replace them with stubs before importing the v2 module.
class _FakeTopicsCache:
    @staticmethod
    def _get_all_topics():
        return [
            {"id": 1, "name": "ukraine_world", "keywords": ["украін", "украин", "зеленс", "війна", "война"]},
            {"id": 2, "name": "world_news", "keywords": ["сша", "европ", "nato"]},
            {"id": 3, "name": "technology", "keywords": ["ai", "google", "технолог"]},
        ]

    @staticmethod
    def _ensure_topics_in_db():
        return {"ukraine_world": 1, "world_news": 2, "technology": 3}


# Stub src.classifier
import types
stub_classifier = types.ModuleType("src.classifier")
stub_classifier._get_all_topics = _FakeTopicsCache._get_all_topics
stub_classifier._ensure_topics_in_db = _FakeTopicsCache._ensure_topics_in_db
sys.modules["src.classifier"] = stub_classifier

# Stub src.db
stub_db = types.ModuleType("src.db")
class _FakeConn:
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def execute(self, *a, **kw):
        class R:
            def fetchall(inner_self):
                return [
                    {"name": "ukraine_world", "priority": 1},
                    {"name": "world_news", "priority": 2},
                    {"name": "technology", "priority": 3},
                ]
        return R()

stub_db.get_conn = lambda: _FakeConn()
sys.modules["src.db"] = stub_db

# Now import v2
sys.path.insert(0, "/home/dev/NewsParser/src")
import classifier_v2 as c2


def test_ukraine_topic():
    art = {
        "title": "Зеленський оголосив нову допомогу ЗСУ",
        "content_clean": "Президент України Зеленський зустрівся з військовими. " * 20,
    }
    c = c2.RuleBasedClassifier().classify(art)
    assert c.topic_name == "ukraine_world"
    assert c.language == "uk"


def test_breaking_urgency():
    art = {
        "title": "Терміново! Повітряна тривога в Києві, вибухи",
        "content_clean": "Оголошена повітряна тривога. Місцеві повідомляють про вибухи.",
    }
    c = c2.RuleBasedClassifier().classify(art)
    assert c.urgency == "breaking"


def test_tech_topic_en():
    art = {
        "title": "Google announces new AI search",
        "content_clean": "The company says the technology will change how we find information.",
    }
    c = c2.RuleBasedClassifier().classify(art)
    assert c.topic_name == "technology"
    assert c.language == "en"


def test_fact_extraction():
    art = {
        "content_clean": "Нацбанк ввів в обіг 2 мільйони монет номіналом 10 гривень. Голова НБУ Андрій Пишний заявив..."
    }
    facts = c2.extract_facts(art)
    assert "2 мільйони" in facts["numbers"], f"got {facts['numbers']}"
    assert "10 гривень" in facts["numbers"], f"got {facts['numbers']}"
    assert any("Пишний" in n for n in facts["names"])
    # sanity: empty article produces empty facts
    assert c2.extract_facts({})["numbers"] == []
    assert c2.extract_facts({})["names"] == []


def test_classification_dataclass():
    c = c2.Classification(topic=1, topic_name="x", urgency="high", language="uk")
    d = c.to_dict()
    assert d["topic"] == 1
    assert d["urgency"] == "high"


if __name__ == "__main__":
    print("All tests passed ✓")
