"""LLM-powered article moderation.

Used in 'auto-moderation' mode: before queueing a fetched article for human
review, ask Groq to score the article for:
- relevance (is it real news, not spam/adult/clickbait)
- credibility (does the article have a clear factual claim, source attribution)
- safety (no harmful content)

Returns a verdict: 'approve' | 'reject' | 'unsure' with a confidence score.

Why this isn't just post_validator:
  post_validator checks if a *generated post* hallucinates vs the *article*.
  auto_moderation checks the *article itself* — is it worth publishing at all?
"""

import json
import os
from typing import Literal

from groq import Groq
from loguru import logger

MODEL = "llama-3.3-70b-versatile"

Verdict = Literal["approve", "reject", "unsure"]

SYSTEM_PROMPT = (
    "You are a news article moderator. Given a news article, decide if it should "
    "be approved for a Ukrainian news aggregation channel.\n\n"
    "Approve if the article is: real, factual, relevant news (politics, world, "
    "tech, business, society, sport, culture) with no spam/adult/clickbait.\n"
    "Reject if the article is: spam, adult content, clickbait, advertorial, "
    "or unrelated to news.\n"
    "Unsure if the article is borderline, has unclear source, or is a minor "
    "local story that may not be interesting.\n\n"
    "Respond ONLY with valid JSON: "
    '{"verdict": "approve"|"reject"|"unsure", '
    '"confidence": float 0.0-1.0, '
    '"reason": "short explanation in Russian"}'
)

_client = None


def _get_client() -> Groq | None:
    global _client
    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key:
        logger.warning("GROQ_API_KEY is not set — auto-moderation disabled")
        return None
    if _client is None:
        _client = Groq(api_key=api_key)
    return _client


def _truncate(text: str, max_len: int = 4000) -> str:
    if not text:
        return ""
    return text[:max_len] + ("..." if len(text) > max_len else "")


def moderate_article(article: dict) -> dict:
    """Ask Groq to moderate an article.

    Returns dict with keys: verdict, confidence, reason, error.
    On any failure returns verdict='unsure' so the article falls through to
    manual review (safe default).
    """
    fallback = {"verdict": "unsure", "confidence": 0.0, "reason": "", "error": None}
    client = _get_client()
    if client is None:
        fallback["error"] = "no_groq_client"
        return fallback

    user_msg = (
        f"Title: {article.get('title', '')}\n"
        f"Source: {article.get('source_name', 'unknown')}\n"
        f"Published: {article.get('published_at', '')}\n\n"
        f"Content:\n{_truncate(article.get('content_clean', ''))}"
    )

    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.1,
            max_tokens=300,
        )
        raw = resp.choices[0].message.content.strip()
        result = json.loads(raw)
        verdict = result.get("verdict", "unsure")
        if verdict not in ("approve", "reject", "unsure"):
            verdict = "unsure"
        return {
            "verdict": verdict,
            "confidence": float(result.get("confidence", 0.0)),
            "reason": str(result.get("reason", ""))[:500],
            "error": None,
        }
    except json.JSONDecodeError as e:
        logger.warning("Auto-moderation: non-JSON response for article {}: {}",
                       article.get("id"), e)
        return {"verdict": "unsure", "confidence": 0.0, "reason": "", "error": "json_decode"}
    except Exception as e:
        logger.error("Auto-moderation error for article {}: {}", article.get("id"), e)
        return {"verdict": "unsure", "confidence": 0.0, "reason": "", "error": str(e)[:200]}


def should_auto_skip(article: dict, min_tier: int) -> bool:
    """Whether to even consider auto-moderating this article.

    - If source_tier is below min_tier, we don't auto-moderate (low-credibility
      articles still go to manual review).
    - If article is already a duplicate or posted, skip.
    """
    if article.get("is_duplicate"):
        return True
    if article.get("posted"):
        return True
    if article.get("source_tier", 3) < min_tier:
        return True
    return False
