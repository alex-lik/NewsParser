"""Groq LLM-powered hallucination validator for generated Telegram posts."""

import json
import os

from groq import Groq
from loguru import logger

MODEL = "llama-3.3-70b-versatile"

SYSTEM_PROMPT = (
    "You are a fact-checking assistant. Given an original news text and a generated "
    "Telegram post, verify whether every claim in the generated post is supported by "
    "the original text. Respond ONLY with valid JSON in this exact format: "
    '{"has_hallucination": bool, "confidence": float between 0.0 and 1.0, '
    '"issues": [list of strings describing unsupported claims]} '
    "If the post is fully supported by the original text, set has_hallucination to "
    "false and issues to an empty list."
)

_client = None


def _get_client() -> Groq | None:
    global _client
    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key:
        logger.warning("GROQ_API_KEY is not set — post validation disabled")
        return None
    if _client is None:
        _client = Groq(api_key=api_key)
    return _client


def _truncate(text: str, max_len: int = 4000) -> str:
    if not text:
        return ""
    return text[:max_len] + ("..." if len(text) > max_len else "")


def validate_generated_post(original_text: str, generated_post: str) -> dict:
    """Validate a generated post against the original text for hallucinations.

    Returns a dict with keys: has_hallucination, confidence, issues.
    On API error, has_hallucination is None and issues contains the error message.
    """
    client = _get_client()
    if client is None:
        return {
            "has_hallucination": None,
            "confidence": 0.0,
            "issues": ["Error: GROQ_API_KEY is not set"],
        }

    user_msg = (
        f"Original text:\n{_truncate(original_text)}\n\n"
        f"Generated post:\n{_truncate(generated_post)}"
    )

    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.1,
            max_tokens=500,
        )
        raw = resp.choices[0].message.content.strip()
        result = json.loads(raw)
        return {
            "has_hallucination": result.get("has_hallucination"),
            "confidence": result.get("confidence", 0.0),
            "issues": result.get("issues", []),
        }
    except Exception as exc:
        logger.error("Post validation error: {}", exc)
        return {
            "has_hallucination": None,
            "confidence": 0.0,
            "issues": [f"Error: {exc}"],
        }
