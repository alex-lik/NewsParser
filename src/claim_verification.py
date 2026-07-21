"""Feature 11: Claim verification — extract factual claims and cross-check.

For high-importance articles, extracts key factual claims and verifies them
against other sources in the database. This goes beyond auto-moderation:
it actively checks whether the claims are corroborated.

Flow:
1. Extract 3-5 factual claims from the article via LLM.
2. Search the DB for other articles covering the same event (via embeddings).
3. For each claim, check if it appears in / is consistent with other sources.
4. Assign a verification score: corroborated / partially / unverified / contradicted.
"""

import json
from datetime import datetime, timezone

from loguru import logger

from src.db import get_conn
from src.llm_provider import chat_completion

EXTRACT_PROMPT = (
    "You are a fact-checker. Extract 3-5 key factual claims from the following news article. "
    "Focus on specific, verifiable facts: numbers, dates, names, locations, causes, outcomes. "
    "Do NOT extract opinions or speculation. "
    "Respond ONLY with valid JSON: {\"claims\": [\"claim1\", \"claim2\", ...]}"
)

VERIFY_PROMPT = (
    "You are a fact-checker. Given a claim and a set of texts from other sources "
    "covering the same event, determine if the claim is supported. "
    "Respond ONLY with valid JSON: "
    "{\"status\": \"corroborated\"|\"partially\"|\"unverified\"|\"contradicted\", "
    "\"reason\": string, \"sources\": [list of source_ids that support it]}"
)

# Only verify articles from tier 1-2 sources (lower credibility) or breaking news
MIN_TIER_FOR_VERIFICATION = 3  # Verify only sources with tier <= 3 (lower credibility)


def extract_claims(article: dict) -> list[str]:
    """Extract factual claims from an article via LLM.

    Args:
        article: Article dict with content_clean.

    Returns:
        List of claim strings.
    """
    content = (article.get("content_clean") or "")[:4000]
    if not content:
        return []

    raw = chat_completion(
        messages=[
            {"role": "system", "content": EXTRACT_PROMPT},
            {"role": "user", "content": content},
        ],
        temperature=0.0,
        max_tokens=512,
        response_format={"type": "json_object"},
    )

    if raw is None:
        return []

    try:
        result = json.loads(raw)
        return result.get("claims", [])
    except json.JSONDecodeError:
        logger.warning("Claim extraction returned non-JSON: {}", raw[:200])
        return []


def _find_related_articles(article_id: int, embedding: list[float] | None = None, limit: int = 5) -> list[dict]:
    """Find other articles covering the same event via embeddings."""
    with get_conn() as conn:
        if embedding is None:
            row = conn.execute(
                "SELECT embedding FROM articles WHERE id = %s", (article_id,)
            ).fetchone()
            if not row or row["embedding"] is None:
                return []
            embedding = list(row["embedding"])

        rows = conn.execute(
            """SELECT a.id, a.title, a.content_clean, s.name AS source_name,
                      a.embedding <=> %s::vector AS distance
               FROM articles a
               JOIN sources s ON a.source_id = s.id
               WHERE a.id != %s
                 AND a.embedding IS NOT NULL
                 AND a.is_duplicate = FALSE
                 AND a.content_clean IS NOT NULL
               ORDER BY distance
               LIMIT %s""",
            (embedding, article_id, limit),
        ).fetchall()

    return [dict(r) for r in rows]


def verify_claim(claim: str, related_articles: list[dict]) -> dict:
    """Verify a single claim against related articles.

    Returns dict with status, reason, and corroborating source names.
    """
    if not related_articles:
        return {
            "claim": claim,
            "status": "unverified",
            "reason": "No related articles found for cross-checking",
            "sources": [],
        }

    # Build context from related articles
    context_parts = []
    for art in related_articles[:5]:
        context_parts.append(
            f"[{art['source_name']}]: {(art.get('content_clean') or '')[:1000]}"
        )
    context = "\n\n".join(context_parts)

    raw = chat_completion(
        messages=[
            {"role": "system", "content": VERIFY_PROMPT},
            {"role": "user", "content": f"Claim to verify: {claim}\n\nRelated sources:\n{context}"},
        ],
        temperature=0.0,
        max_tokens=256,
        response_format={"type": "json_object"},
    )

    if raw is None:
        return {
            "claim": claim,
            "status": "unverified",
            "reason": "LLM unavailable for verification",
            "sources": [],
        }

    try:
        result = json.loads(raw)
        result["claim"] = claim
        return result
    except json.JSONDecodeError:
        return {
            "claim": claim,
            "status": "unverified",
            "reason": f"Parse error: {raw[:100]}",
            "sources": [],
        }


def verify_article(article: dict) -> dict | None:
    """Full claim verification pipeline for a single article.

    Extracts claims, finds related articles, verifies each claim.
    Stores results in the claim_verifications table.

    Returns summary dict with verification_score and per-claim results.
    """
    article_id = article.get("id")
    if not article_id:
        return None

    source_tier = article.get("source_tier", 3)
    # Only verify low-credibility sources or breaking news
    if source_tier > MIN_TIER_FOR_VERIFICATION and not article.get("is_breaking"):
        logger.debug("Skipping claim verification for article {} (tier {})", article_id, source_tier)
        return None

    logger.info("Starting claim verification for article {}", article_id)

    # 1. Extract claims
    claims = extract_claims(article)
    if not claims:
        logger.info("No claims extracted from article {}", article_id)
        return {"article_id": article_id, "claims": [], "score": "n/a"}

    # 2. Find related articles
    related = _find_related_articles(article_id)

    # 3. Verify each claim
    results = []
    for claim in claims:
        result = verify_claim(claim, related)
        results.append(result)
        logger.debug(
            "Claim verification [{}]: '{}' => {}",
            article_id, claim[:60], result.get("status"),
        )

    # 4. Calculate overall score
    statuses = [r.get("status", "unverified") for r in results]
    if all(s == "corroborated" for s in statuses):
        score = "verified"
    elif any(s == "contradicted" for s in statuses):
        score = "contradicted"
    elif any(s == "corroborated" for s in statuses):
        score = "partially_verified"
    else:
        score = "unverified"

    # 5. Store in DB
    try:
        with get_conn() as conn:
            conn.execute("DELETE FROM claim_verifications WHERE article_id = %s", (article_id,))
            for r in results:
                conn.execute(
                    """INSERT INTO claim_verifications
                       (article_id, claim, status, reason, source_names, created_at)
                       VALUES (%s, %s, %s, %s, %s, %s)""",
                    (
                        article_id,
                        r.get("claim", ""),
                        r.get("status", "unverified"),
                        r.get("reason", ""),
                        json.dumps(r.get("sources", [])),
                        datetime.now(timezone.utc),
                    ),
                )
            # Update article verification score
            conn.execute(
                "UPDATE articles SET verification_score = %s WHERE id = %s",
                (score, article_id),
            )
    except Exception as exc:
        logger.error("Failed to store claim verifications for {}: {}", article_id, exc)

    logger.info(
        "Claim verification for article {id}: score={score}, claims={n}",
        id=article_id, score=score, n=len(results),
    )

    return {"article_id": article_id, "claims": results, "score": score}
