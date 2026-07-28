"""Article classifier v2 — two backends with a single interface.

Backends:
- RuleBasedClassifier: keyword-based, deterministic, instant. Used as the
  fallback when LLM providers are down, and as the canonical classifier
  for incoming RSS articles (zero-cost first pass).
- LLMClassifier: thin wrapper around src.llm_provider.chat_completion().
  Used when we need richer signals (sub-topic, sentiment, named entities).

Both backends return a `Classification` dataclass with:
- topic: best matching topic id (int) or None
- urgency: 'breaking' | 'high' | 'normal' | 'low'
- language: detected language code ('uk', 'ru', 'en') — simple heuristik

The classifier also exposes:
- extract_facts(article) -> dict: pure rules-based extraction of (numbers,
  names, quotes) from article content. Used as input to the template
  fallback-post generator (see src/post_generator.py).

Why two backends?
- LLM gives high-quality topic + urgency, but it costs API calls and is
  down when providers fail. We hit that exact failure mode today
  (Groq 429 → OpenAI fallback).
- Keyword-based is free, deterministic, instant. Not as nuanced, but for
  binary "is this about Ukraine-war?" it's enough for 90% of cases.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


# ── URGENCY signals (regex/keyword patterns) ──────────────────────────────────

_BREAKING_PATTERNS = [
    r"\bтревога\b",
    r"\bповітряна тривога\b",
    r"\bавіаудар\b",
    r"\bвибух\b",
    r"\bобстріл\b",
    r"\bракетн[аиі] удар\b",
    r"\bкарабель.*збито\b",
    r"\bзагибл[иі]\b",
    r"\bзагинули?\b",
    r"\b[0-9]+ (загиблих|поранених|жертв)\b",
    r"\bтерміново\b",
    r"\bекстрено\b",
]

_HIGH_PATTERNS = [
    r"\bпрезидент.* (підписав|оголосив|заявив)\b",
    r"\b(рф|росія|кремль).* (атакувал|вдарив|обстріляв)\b",
    r"\b(мер|голова).* (заявив|повідомив)\b",
]

_LANGUAGE_RANGES = {
    "uk": ("і", "ї", "є", "ґ", "України", "україн"),
    "ru": ("ы", "э", "ё", "Москв", "Росс"),
    "en": ("the ", " is ", " war ", " with "),
}


# ── Result dataclass ──────────────────────────────────────────────────────────

@dataclass
class Classification:
    topic: int | None = None
    topic_name: str | None = None
    urgency: str = "normal"          # 'breaking' | 'high' | 'normal' | 'low'
    language: str = "ru"             # 'uk' | 'ru' | 'en'
    matched_keywords: list[str] = field(default_factory=list)
    score: float = 0.0               # confidence 0..1

    def to_dict(self) -> dict[str, Any]:
        return {
            "topic": self.topic,
            "topic_name": self.topic_name,
            "urgency": self.urgency,
            "language": self.language,
            "matched_keywords": self.matched_keywords,
            "score": self.score,
        }


# ── RuleBasedClassifier ───────────────────────────────────────────────────────

class RuleBasedClassifier:
    """Keyword + regex classifier. Zero network, deterministic.

    Caches topic definitions on first call. Pass an explicit `topics`
    argument in tests; otherwise reads from src.classifier._get_all_topics().
    """

    def __init__(self, topics: list[dict] | None = None):
        self._topics = topics
        self._breaking_re = re.compile("|".join(_BREAKING_PATTERNS), re.IGNORECASE)
        self._high_re = re.compile("|".join(_HIGH_PATTERNS), re.IGNORECASE)

    def _topics_lazy(self) -> list[dict]:
        if self._topics is None:
            # Lazy import: classifier_v2 doesn't require src.classifier
            # until we actually need topic definitions from DB.
            from src.classifier import _get_all_topics
            self._topics = _get_all_topics()
        return self._topics

    def classify(self, article: dict) -> Classification:
        title = (article.get("title") or "").strip()
        content = (article.get("content_clean") or "").strip()
        text = (title + " " + content).lower()

        if not text.strip():
            return Classification()

        # Topic matching — pick the highest-priority match
        matched: list[tuple[int, str, str, int]] = []  # (priority, kw, name, id)
        topics = self._topics_lazy()
        # topics from _get_all_topics() is list of dicts with id, name, keywords
        # but priority is not in that shape — get it from a fresh query
        priority_map = self._priority_map()

        for t in topics:
            for kw in t["keywords"]:
                if kw.lower() in text:
                    matched.append((
                        priority_map.get(t["name"], 5),
                        kw,
                        t["name"],
                        t["id"],
                    ))
                    break

        topic_id = None
        topic_name = None
        matched_kws: list[str] = []
        if matched:
            matched.sort(key=lambda x: x[0])  # lowest priority value = highest prio
            _, _, topic_name, topic_id = matched[0]
            matched_kws = [m[1] for m in matched]

        # Urgency
        urgency = "normal"
        if self._breaking_re.search(text):
            urgency = "breaking"
        elif self._high_re.search(text):
            urgency = "high"

        # Language (super lightweight heuristic — first match wins)
        language = self._detect_language(title + " " + content[:500])

        # Score — 0..1 based on how many keywords matched
        score = min(len(matched_kws) / 5.0, 1.0) if matched_kws else 0.0
        # Boost for urgency patterns
        if urgency == "breaking":
            score = min(score + 0.5, 1.0)
        elif urgency == "high":
            score = min(score + 0.2, 1.0)

        return Classification(
            topic=topic_id,
            topic_name=topic_name,
            urgency=urgency,
            language=language,
            matched_keywords=matched_kws,
            score=round(score, 2),
        )

    def _priority_map(self) -> dict[str, int]:
        """Get topic_name → priority from DB. Cached in process."""
        if hasattr(self, "_pri_map_cache"):
            return self._pri_map_cache
        from src.db import get_conn
        with get_conn() as conn:
            rows = conn.execute(
                "SELECT name, priority FROM topics WHERE active = TRUE"
            ).fetchall()
        self._pri_map_cache = {r["name"]: r["priority"] for r in rows}
        return self._pri_map_cache

    @staticmethod
    def _detect_language(text: str) -> str:
        text_l = text.lower()
        for code in ("uk", "ru", "en"):
            for marker in _LANGUAGE_RANGES[code]:
                if marker.lower() in text_l:
                    return code
        return "ru"  # safe default


# ── Fact extraction (used by template fallback post) ──────────────────────────

_NUMBER_RE = re.compile(
    r"(\d+(?:[.,]\d+)?\s+(?:млн|млрд|тыс|тис|мільйон[а-яіїєґА-ЯІЇЄҐ']*"
    r"|миллион[а-яА-Я']*|million|m\b"
    r"|грн|гривень|долар(?:а|ів|ов|а|ов)?|доллар(?:а|ов)?|евро"
    r"|%|годин|хвилин|днів|дні|лет|років|шт))",
    re.IGNORECASE,
)
_CAPITAL_PAIR_RE = re.compile(
    r"\b([А-ЯІЇЄҐ][а-яіїєґА-ЯІЇЄҐ']+)\s+([А-ЯІЇЄҐ][а-яіїєґА-ЯІЇЄҐ']+)\b"
)


def extract_facts(article: dict) -> dict[str, list[str]]:
    """Pure-rules extraction of (numbers, person_names) from article.

    Used by the template-based fallback-post generator when all LLM
    providers are down. Cheap, deterministic.
    """
    text = (article.get("content_clean") or "")[:3000]  # cap for speed
    if not text:
        return {"numbers": [], "names": []}

    numbers_raw = _NUMBER_RE.findall(text)
    numbers = sorted({n.strip() for n in numbers_raw if n.strip()})[:6]  # type: ignore[misc] - findall returns mixed

    # Names: words that follow another capitalized word, dedup, length>=4
    names_raw = _CAPITAL_PAIR_RE.findall(text)
    names = sorted({f"{a} {b}" for a, b in names_raw if len(a) >= 4 and len(b) >= 4})[:5]

    return {"numbers": numbers, "names": names}


# ── LLMClassifier (thin wrapper) ──────────────────────────────────────────────

class LLMClassifier:
    """Thin LLM wrapper for richer topic + urgency + sentiment.

    This is optional — not used by the current pipeline. Kept here so
    we have a single import surface when we want to experiment with
    LLM-based classification vs rules-based.
    """

    def __init__(self, model: str | None = None, temperature: float = 0.0):
        self.model = model
        self.temperature = temperature

    def classify(self, article: dict) -> Classification:
        from src.llm_provider import chat_completion

        title = (article.get("title") or "").strip()
        content = (article.get("content_clean") or "")[:2000]
        if not title and not content:
            return Classification()

        prompt = (
            "Classify this news article. Respond ONLY with valid JSON.\n"
            "Schema: {\"topic\": one of [ukraine_world, world_news, technology, finance, sport, other],"
            " \"urgency\": one of [breaking, high, normal, low],"
            " \"language\": one of [uk, ru, en]}\n\n"
            f"Title: {title}\n\nContent: {content}"
        )
        out = chat_completion(
            messages=[{"role": "user", "content": prompt}],
            temperature=self.temperature,
            max_tokens=200,
            response_format={"type": "json_object"},
        )
        if not out:
            return Classification()  # failure → caller should fall back to rules

        try:
            import json
            obj = json.loads(out)
            return Classification(
                topic=None,  # not wired into topic_id mapping yet
                topic_name=obj.get("topic"),
                urgency=obj.get("urgency", "normal"),
                language=obj.get("language", "ru"),
                matched_keywords=[],
                score=1.0,  # LLM is the high-trust path
            )
        except Exception:
            return Classification()


# ── Convenience: fallback chain ────────────────────────────────────────────────

def classify_with_fallback(article: dict) -> Classification:
    """Try LLM first, fall back to rules on any failure.

    Use this when the caller doesn't care which backend wins —
    they just want the best available signal.
    """
    try:
        llm = LLMClassifier().classify(article)
        # If LLM gave a usable topic and urgency, return it.
        if llm.topic_name and llm.urgency:
            return llm
    except Exception:
        pass
    return RuleBasedClassifier().classify(article)


__all__ = [
    "Classification",
    "RuleBasedClassifier",
    "LLMClassifier",
    "classify_with_fallback",
    "extract_facts",
]
