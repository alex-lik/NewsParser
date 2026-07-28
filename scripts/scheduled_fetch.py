#!/usr/bin/env python3
"""Per-source scheduled fetcher.

Run every minute from systemd timer / cron. Reads each active source's
schedule_cron (or the global default if NULL) and triggers fetch_one_source
when the current minute matches.

Usage:
    python scripts/scheduled_fetch.py           # run once, exit
    python scripts/scheduled_fetch.py --loop     # run forever (1min interval)

Environment:
    GLOBAL_DEFAULT_CRON — cron string used when source.schedule_cron IS NULL.
        Default: '*/15 * * * *' (every 15 minutes)

Cron format:
    5 fields: minute hour day month weekday
    Examples: '*/15 * * * *', '0 9 * * *', '0 9,14 * * *'
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Make NewsParser importable when invoked from /home/dev/NewsParser
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from croniter import croniter  # type: ignore

from loguru import logger

from src import db
from src.fetcher import fetch_one_source


GLOBAL_DEFAULT_CRON = os.environ.get("GLOBAL_DEFAULT_CRON", "*/15 * * * *")


def _resolve_cron(source: dict) -> str:
    """Get the cron string for a source: per-source if set, else global default."""
    return source.get("schedule_cron") or GLOBAL_DEFAULT_CRON


def _is_due(source: dict, now: datetime, last_tick: datetime | None = None) -> bool:
    """Is this source due for fetch at the given moment?

    A source is 'due' if any cron match occurred between `last_tick`
    and `now` (inclusive of both endpoints for first-ever invocation).
    last_tick defaults to (now - 60s) so the very first invocation
    after process startup checks the current minute.

    A malformed cron string returns False + a logged error so the
    scheduler doesn't crash.
    """
    if not source.get("schedule_enabled", True):
        return False
    cron_str = _resolve_cron(source)
    if last_tick is None:
        last_tick = now - timedelta(seconds=60)

    try:
        itr = croniter(cron_str, last_tick)
        next_match = itr.get_next(datetime)
    except Exception as exc:
        logger.error("Bad cron for source {} (id={}): {} — {}",
                     source.get("name"), source.get("id"), cron_str, exc)
        return False

    # next_match is the first cron occurrence strictly AFTER last_tick.
    # If it's within [last_tick, now] → we missed it → fetch now.
    return last_tick <= next_match <= now


_LAST_TICK: datetime | None = None


def _fetch_due_sources() -> list[tuple[str, int]]:
    """Fetch every source whose cron matches since the last tick.

    A persistent _LAST_TICK module variable stores the previous run's
    timestamp so missed slots are caught up. Resets to None on each process
    start, which causes the very first tick to check the last 60 seconds.
    """
    global _LAST_TICK
    sources = db.get_due_sources()
    now = datetime.now(timezone.utc).replace(tzinfo=None)  # croniter expects naive
    last_tick = _LAST_TICK
    _LAST_TICK = now

    fetched: list[tuple[str, int]] = []
    for src in sources:
        name = src.get("name", "?")
        if not _is_due(src, now, last_tick=last_tick):
            continue
        logger.info("Due: {name} — fetching", name=name)
        try:
            new = fetch_one_source(src)
            fetched.append((name, new))
        except Exception as exc:
            logger.error("Failed to fetch {name}: {e}", name=name, e=exc)
    return fetched


def run_once() -> None:
    fetched = _fetch_due_sources()
    if fetched:
        logger.info("Fetched {n} sources: {list}",
                    n=len(fetched), list=[f"{n} (+{c})" for n, c in fetched])
    else:
        logger.info("No sources due at this minute.")


def run_forever() -> None:
    logger.info("Scheduler started (loop mode, 60s tick). Ctrl+C to stop.")
    while True:
        try:
            run_once()
        except Exception as exc:
            logger.error("Scheduler tick failed: {e}", e=exc)
        # Sleep until the next minute boundary plus 5s slack
        now = time.time()
        sleep_for = 60 - (now % 60) + 5
        time.sleep(sleep_for)


def main() -> None:
    parser = argparse.ArgumentParser(description="Per-source scheduled fetcher.")
    parser.add_argument("--loop", action="store_true",
                        help="Run forever, ticking every minute")
    args = parser.parse_args()
    if args.loop:
        run_forever()
    else:
        run_once()


if __name__ == "__main__":
    main()
