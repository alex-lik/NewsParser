#!/usr/bin/env python3
"""Seed the styles table from config/styles.yaml."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import yaml
from loguru import logger

from src.style_manager import create_style


def seed_styles(path: str = "config/styles.yaml") -> int:
    data = yaml.safe_load(Path(path).read_text())
    styles = data.get("styles", [])
    count = 0
    for s in styles:
        try:
            create_style(
                name=s["name"],
                display_name=s["display_name"],
                prompt_template=s["prompt_template"],
                temperature=s.get("temperature", 0.3),
                max_tokens=s.get("max_tokens", 1100),
                editorial_rules=s.get("editorial_rules", ""),
                description=s.get("description", ""),
            )
            count += 1
        except Exception as exc:
            logger.error("Failed to seed style {!r}: {}", s["name"], exc)
    logger.info("Seeded {} styles", count)
    return count


if __name__ == "__main__":
    seed_styles()
