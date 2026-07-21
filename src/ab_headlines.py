"""Feature 10: A/B headline generation and selection.

Generates 2-3 headline variants for an article, then uses an LLM judge
to pick the most engaging one. The selected headline is stored and used
for the final post.

Database:
- ab_headlines table stores all variants per article.
- The best variant is marked as `is_selected = TRUE`.
"""

import json
from datetime import datetime, timezone

from loguru import logger

from src.db import get_conn
from src.llm_provider import chat_completion

VARIANTS_PER_ARTICLE = 3

GENERATE_PROMPT = (
    "You are a Telegram news channel editor. Given a news article, generate "
    f"{VARIANTS_PER_ARTICLE} different headline variants for a Telegram post. "
    "Each variant should have a different angle or style:\n"
    "1. Factual and direct\n"
    "2. Engaging with a hook question\n"
    "3. Bold/urgent with key number or fact\n\n"
    "Respond ONLY with valid JSON: {\"headlines\": [\"variant1\", \"variant2\", \"variant3\"]}"
)

JUDGE_PROMPT = (
    "You are a Telegram channel editor. Given a news article and 3 headline variants, "
    "select the BEST one for engagement. Criteria: clarity, accuracy, click-worthiness "
    "without clickbait, relevance to the article. "
    "Respond ONLY with valid JSON: {\"best_index\": 0|1|2, \"reason\": string}"
)


def generate_headline_variants(article: dict) -> list[str]:
    """Generate N headline variants for an article via LLM.

    Args:
        article: Article dict with title, content_clean, source_name.

    Returns:
        List of headline strings (may be fewer than requested on failure).
    """
    user_msg = (
        f"Title: {article.get('title', '')}\n"
        f"Source: {article.get('source_name', '')}\n\n"
        f"Content:\n{(article.get('content_clean') or '')[:3000]}"
    )

    raw = chat_completion(
        messages=[
            {"role": "system", "content": GENERATE_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        temperature=0.7,
        max_tokens=512,
        response_format={"type": "json_object"},
    )

    if raw is None:
        return [article.get("title", "")]

    try:
        result = json.loads(raw)
        headlines = result.get("headlines", [])
        if not headlines or not isinstance(headlines, list):
            return [article.get("title", "")]
        return [str(h).strip() for h in headlines if h][:VARIANTS_PER_ARTICLE]
    except json.JSONDecodeError:
        logger.warning("A/B headline LLM returned non-JSON: {}", raw[:200])
        return [article.get("title", "")]


def select_best_headline(article: dict, variants: list[str]) -> tuple[int, str]:
    """Use LLM judge to select the best headline variant.

    Args:
        article: Article dict.
        variants: List of headline strings.

    Returns:
        Tuple of (best_index, reason).
    """
    if len(variants) <= 1:
        return 0, "single variant"

    variants_text = "\n".join(f"{i}. {v}" for i, v in enumerate(variants))
    user_msg = (
        f"Article title: {article.get('title', '')}\n"
        f"Article content (excerpt):\n{(article.get('content_clean') or '')[:1500]}\n\n"
        f"Headline variants:\n{variants_text}"
    )

    raw = chat_completion(
        messages=[
            {"role": "system", "content": JUDGE_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        temperature=0.0,
        max_tokens=256,
        response_format={"type": "json_object"},
    )

    if raw is None:
        return 0, "LLM unavailable, using first variant"

    try:
        result = json.loads(raw)
        best_idx = result.get("best_index", 0)
        reason = result.get("reason", "")
        if not isinstance(best_idx, int) or best_idx < 0 or best_idx >= len(variants):
            best_idx = 0
        return best_idx, reason
    except json.JSONDecodeError:
        logger.warning("A/B judge returned non-JSON: {}", raw[:200])
        return 0, "parse error"


def process_ab_headlines(article: dict) -> str | None:
    """Full A/B headline pipeline: generate variants, judge, store, return best.

    Args:
        article: Article dict with at least 'id', 'title', 'content_clean'.

    Returns:
        The selected best headline, or None on failure.
    """
    article_id = article.get("id")
    if not article_id:
        return None

    # Generate variants
    variants = generate_headline_variants(article)
    if not variants:
        return None

    # Select best
    best_idx, reason = select_best_headline(article, variants)
    best_headline = variants[best_idx]

    logger.info(
        "A/B headline for article {id}: selected variant {idx}/{n} — {reason}",
        id=article_id, idx=best_idx, n=len(variants), reason=reason,
    )

    # Store all variants in DB
    try:
        with get_conn() as conn:
            # Clear old variants for this article
            conn.execute("DELETE FROM ab_headlines WHERE article_id = %s", (article_id,))

            for i, variant in enumerate(variants):
                conn.execute(
                    """INSERT INTO ab_headlines (article_id, variant_text, variant_index, is_selected, judge_reason, created_at)
                       VALUES (%s, %s, %s, %s, %s, %s)""",
                    (
                        article_id,
                        variant,
                        i,
                        i == best_idx,
                        reason if i == best_idx else "",
                        datetime.now(timezone.utc),
                    ),
                )
    except Exception as exc:
        logger.error("Failed to store A/B headlines for article {}: {}", article_id, exc)

    return best_headline
