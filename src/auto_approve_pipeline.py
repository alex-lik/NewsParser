"""Auto-approve pipeline: bulk-moderate pending articles with LLM.

Flow per article:
  1. Skip if already auto-moderated, posted, or duplicate.
  2. Skip if source_tier below min_tier (low-credibility sources need human).
  3. Call auto_moderator.moderate_article().
  4. If verdict='approve' and confidence >= threshold → generate post + publish.
  5. If verdict='reject' and confidence >= threshold → mark as rejected.
  6. Otherwise leave for manual review.

This is the "background" mode Alex asked for. Each batch is bounded
so a single run doesn't take forever. Run from:
  - Dashboard button "▶️ Запустить автопроверку" (Settings tab)
  - CLI: `python -m src.auto_approve_pipeline --limit 50`
  - Cron: every hour via existing publisher cadence
"""

from loguru import logger

from src import auto_moderator
from src import db
from src.poster import publish_article
from src.post_generator import generate_post
from src.db import save_generated_post, get_articles_for_review


def run_auto_approve(
    limit: int = 50,
    min_confidence: float = 0.7,
    dry_run: bool = False,
) -> dict:
    """Process up to `limit` pending articles through the LLM auto-moderator.

    Returns stats:
        {
            "scanned": int,
            "skipped": int,        # duplicates / posted / low-tier
            "approved": int,       # auto-approved + published
            "rejected": int,       # auto-rejected
            "unsure": int,         # left for manual review
            "errors": int,
        }
    """
    stats = {
        "scanned": 0, "skipped": 0, "approved": 0,
        "rejected": 0, "unsure": 0, "errors": 0,
    }
    articles = get_articles_for_review(limit=limit * 2)  # extra in case many skip
    settings_min_tier = 3  # default — caller can pass via Settings

    for art in articles:
        if stats["scanned"] >= limit:
            break
        stats["scanned"] += 1

        # Skip if already auto-moderated (has [auto_mod] tag)
        if art.get("validation_issues") and "[auto_mod]" in (art.get("validation_issues") or ""):
            stats["skipped"] += 1
            continue

        if auto_moderator.should_auto_skip(art, min_tier=settings_min_tier):
            stats["skipped"] += 1
            continue

        verdict = auto_moderator.moderate_article(art)
        art_id = art["id"]
        reason = verdict["reason"]

        if verdict["error"] in ("no_groq_client", "json_decode"):
            stats["errors"] += 1
            continue

        if verdict["verdict"] == "approve" and verdict["confidence"] >= min_confidence:
            if dry_run:
                logger.info("[DRY-RUN] Would auto-approve article {}", art_id)
                stats["approved"] += 1
                continue
            post_text = generate_post(art)
            if not post_text:
                stats["errors"] += 1
                continue
            save_generated_post(art_id, post_text)
            art_dict = dict(art)
            art_dict["generated_post_text"] = post_text
            try:
                ok = publish_article(art_dict)
            except Exception as e:
                logger.error("publish failed in auto-approve for {}: {}", art_id, e)
                ok = False
            if ok:
                db.set_auto_moderation(art_id, "auto_approved", reason)
                stats["approved"] += 1
            else:
                # Post generated but not published — leave for manual review
                db.set_auto_moderation(art_id, "auto_publish_failed", reason)
                stats["unsure"] += 1
        elif verdict["verdict"] == "reject" and verdict["confidence"] >= min_confidence:
            if not dry_run:
                db.set_auto_moderation(art_id, "auto_rejected", reason)
            stats["rejected"] += 1
        else:
            # unsure OR low confidence → leave for manual review
            stats["unsure"] += 1

    logger.info("auto-approve run finished: {}", stats)
    return stats
