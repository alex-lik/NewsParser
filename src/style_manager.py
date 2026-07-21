"""CRUD operations for the styles table."""

from loguru import logger

from src.db import get_conn


def get_all_styles() -> list[dict]:
    """Return all rows from the styles table ordered by id."""
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM styles ORDER BY id").fetchall()
        return list(rows)


def get_style(style_id: int) -> dict | None:
    """Return a single style by its id, or None if not found."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM styles WHERE id = %s", (style_id,)
        ).fetchone()
        return dict(row) if row else None


def create_style(
    name: str,
    display_name: str,
    prompt_template: str,
    temperature: float = 0.3,
    max_tokens: int = 1100,
    editorial_rules: str = "",
    description: str = "",
) -> int:
    """Insert a new style and return its id."""
    with get_conn() as conn:
        row = conn.execute(
            """INSERT INTO styles
                   (name, display_name, prompt_template, temperature,
                    max_tokens, editorial_rules, description)
               VALUES (%s, %s, %s, %s, %s, %s, %s)
               RETURNING id""",
            (name, display_name, prompt_template, temperature,
             max_tokens, editorial_rules, description),
        ).fetchone()
        new_id = row["id"]
        logger.info("Created style {!r} (id={})", display_name, new_id)
        return new_id


def update_style(style_id: int, **kwargs) -> bool:
    """Update any fields on a style. Returns True if a row was updated."""
    if not kwargs:
        return False

    allowed = {
        "name", "display_name", "prompt_template", "temperature",
        "max_tokens", "editorial_rules", "description",
    }
    filtered = {k: v for k, v in kwargs.items() if k in allowed}
    if not filtered:
        return False

    set_parts = []
    values = []
    for key, value in filtered.items():
        set_parts.append(f"{key} = %s")
        values.append(value)
    set_parts.append("updated_at = NOW()")
    values.append(style_id)

    sql = f"UPDATE styles SET {', '.join(set_parts)} WHERE id = %s"
    with get_conn() as conn:
        result = conn.execute(sql, values)
        updated = result.rowcount > 0
        if updated:
            logger.info("Updated style id={}", style_id)
        else:
            logger.warning("Style id={} not found for update", style_id)
        return updated


def assign_style_to_topic(topic_name: str, style_id: int | None) -> bool:
    """Set the style_id column in the topics table for a given topic name.

    Pass None to clear the style assignment.
    Returns True if a row was updated.
    """
    with get_conn() as conn:
        result = conn.execute(
            "UPDATE topics SET style_id = %s WHERE name = %s",
            (style_id, topic_name),
        )
        updated = result.rowcount > 0
        if updated:
            logger.info("Assigned style {} to topic {!r}", style_id, topic_name)
        else:
            logger.warning("Topic {!r} not found", topic_name)
        return updated


def get_style_by_topic(topic_name: str) -> dict | None:
    """Return the style assigned to a topic via a JOIN, or None."""
    with get_conn() as conn:
        row = conn.execute(
            """SELECT s.*
               FROM styles s
               JOIN topics t ON t.style_id = s.id
               WHERE t.name = %s""",
            (topic_name,),
        ).fetchone()
        return dict(row) if row else None


def get_style_by_id(style_id: int) -> dict | None:
    """Fetch a style by primary key. Returns None if not found."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM styles WHERE id = %s", (style_id,)
        ).fetchone()
        return dict(row) if row else None
