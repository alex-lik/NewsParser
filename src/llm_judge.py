"""Groq-based LLM judge for final article deduplication decisions.

Uses the unified llm_provider with automatic fallback chain.
"""

import json

from loguru import logger

from src.llm_provider import chat_completion

JUDGE_MODEL = "llama-3.3-70b-versatile"  # legacy reference; provider chain handles model selection

SYSTEM_PROMPT = (
    "You are a news deduplication judge. Given two news articles, decide if they "
    "report the same event. Respond ONLY with valid JSON in this exact format: "
    '{"same_event": bool, "confidence": float between 0.0 and 1.0, "reason": string}'
)

_client = None  # deprecated — kept for backward compat


def _get_client():
    """Deprecated. Use chat_completion() from llm_provider instead."""
    return None


def _truncate(text: str, max_len: int = 1500) -> str:
    if not text:
        return ""
    return text[:max_len] + ("..." if len(text) > max_len else "")


def judge_pair(article_a: dict, article_b: dict) -> dict:
    """Compare two articles via LLM and return a verdict dict."""
    user_msg = (
        f"Article A:\nTitle: {article_a.get('title', '')}\n"
        f"Source: {article_a.get('source_name', '')}\n"
        f"Published: {article_a.get('published_at', '')}\n"
        f"Content: {_truncate(article_a.get('content_clean', ''))}\n\n"
        f"Article B:\nTitle: {article_b.get('title', '')}\n"
        f"Source: {article_b.get('source_name', '')}\n"
        f"Published: {article_b.get('published_at', '')}\n"
        f"Content: {_truncate(article_b.get('content_clean', ''))}"
    )

    raw = chat_completion(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        temperature=0.0,
        max_tokens=256,
        response_format={"type": "json_object"},
    )

    if raw is None:
        return {
            "same_event": False,
            "confidence": 0.0,
            "reason": "All LLM providers unavailable",
            "article_a_id": article_a.get("id"),
            "article_b_id": article_b.get("id"),
        }

    try:
        result = json.loads(raw)
        result["article_a_id"] = article_a.get("id")
        result["article_b_id"] = article_b.get("id")
        return result
    except json.JSONDecodeError:
        logger.warning("LLM judge returned non-JSON: {}", raw[:200])
        return {
            "same_event": False,
            "confidence": 0.0,
            "reason": f"Non-JSON response: {raw[:100]}",
            "article_a_id": article_a.get("id"),
            "article_b_id": article_b.get("id"),
        }


def judge_candidates(candidates: list[tuple[dict, dict]]) -> list[dict]:
    """Run the LLM judge on every candidate pair and return results."""
    results = []
    for art_a, art_b in candidates:
        verdict = judge_pair(art_a, art_b)
        results.append(verdict)
        logger.debug(
            "LLM judge: pair ({}, {}) => same_event={}, confidence={:.2f}",
            art_a.get("id"), art_b.get("id"),
            verdict.get("same_event"), verdict.get("confidence"),
        )
    return results
