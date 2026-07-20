"""Groq-based LLM judge for final article deduplication decisions."""

import json
import os

from loguru import logger
from groq import Groq

JUDGE_MODEL = "llama-3.3-70b-versatile"

SYSTEM_PROMPT = (
    "You are a news deduplication judge. Given two news articles, decide if they "
    "report the same event. Respond ONLY with valid JSON in this exact format: "
    '{"same_event": bool, "confidence": float between 0.0 and 1.0, "reason": string}'
)

_client = None


def _get_client() -> Groq | None:
    global _client
    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key:
        logger.warning("GROQ_API_KEY is not set — LLM judge disabled")
        return None
    if _client is None:
        _client = Groq(api_key=api_key)
    return _client


def _truncate(text: str, max_len: int = 1500) -> str:
    if not text:
        return ""
    return text[:max_len] + ("..." if len(text) > max_len else "")


def judge_pair(article_a: dict, article_b: dict) -> dict:
    """Compare two articles via Groq LLM and return a verdict dict."""
    client = _get_client()
    if client is None:
        return {"same_event": False, "confidence": 0.0, "reason": "LLM judge disabled", "article_a_id": article_a.get("id"), "article_b_id": article_b.get("id")}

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

    try:
        resp = client.chat.completions.create(
            model=JUDGE_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.0,
            max_tokens=256,
        )
        raw = resp.choices[0].message.content.strip()
        result = json.loads(raw)
        result["article_a_id"] = article_a.get("id")
        result["article_b_id"] = article_b.get("id")
        return result
    except Exception as exc:
        logger.error("LLM judge error: {}", exc)
        return {
            "same_event": False,
            "confidence": 0.0,
            "reason": f"API error: {exc}",
            "article_a_id": article_a.get("id"),
            "article_b_id": article_b.get("id"),
        }


def judge_candidates(candidates: list[tuple[dict, dict]]) -> list[dict]:
    """Run the LLM judge on every candidate pair and return results."""
    client = _get_client()
    if client is None:
        return []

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
