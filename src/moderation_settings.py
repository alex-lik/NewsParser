"""CRUD for moderation_settings singleton (id=1).

Stores global toggles:
- auto_moderation_enabled: whether LLM pre-validates articles before queueing
- auto_moderation_min_tier: minimum source_tier eligible for auto-moderation
  (1 = lowest credibility, 5 = highest; usually 2-3)
- preview_mode_enabled: whether approving shows a preview/edit step before publish
- default_style_id: which style to use when no topic-specific style applies
"""

from loguru import logger

from src.db import get_conn

DEFAULTS = {
    "auto_moderation_enabled": False,
    "auto_moderation_min_tier": 3,
    "preview_mode_enabled": True,
    "default_style_id": None,
}


def get_settings() -> dict:
    """Return current moderation settings. Falls back to defaults if row missing."""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM moderation_settings WHERE id = 1").fetchone()
    if not row:
        return {**DEFAULTS}
    out = dict(DEFAULTS)
    out.update(
        {
            "auto_moderation_enabled": bool(row["auto_moderation_enabled"]),
            "auto_moderation_min_tier": int(row["auto_moderation_min_tier"]),
            "preview_mode_enabled": bool(row["preview_mode_enabled"]),
            "default_style_id": row["default_style_id"],
        }
    )
    return out


def update_settings(**kwargs) -> bool:
    """Update one or more settings. Allowed keys are validated."""
    allowed = set(DEFAULTS.keys())
    fields = {k: v for k, v in kwargs.items() if k in allowed}
    if not fields:
        return False
    sets = ", ".join(f"{k} = %s" for k in fields.keys())
    values = list(fields.values())
    with get_conn() as conn:
        conn.execute(
            f"UPDATE moderation_settings SET {sets}, updated_at = NOW() WHERE id = 1",
            values,
        )
    logger.info("moderation_settings updated: {}", fields)
    return True
