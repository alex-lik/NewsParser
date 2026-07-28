"""Tests for scripts/scheduled_fetch.py cron-matching logic.

Run as a plain script (pytest not in venv):
    python tests/test_scheduled_fetch_cron.py
"""
import sys
import types
from datetime import datetime, timedelta

# Stubs so the script imports cleanly without DB / network
class _FakeConn:
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def execute(self, *a, **kw):
        class R:
            def fetchall(inner_self): return []
            def fetchone(inner_self): return None
        return R()
stub_db = types.ModuleType("src.db")
stub_db.get_due_sources = lambda: []
stub_db.get_conn = lambda: _FakeConn()
sys.modules["src.db"] = stub_db

stub_alerts = types.ModuleType("src.alerts")
stub_alerts.send_alert = lambda *a, **kw: False
sys.modules["src.alerts"] = stub_alerts

stub_fetcher = types.ModuleType("src.fetcher")
stub_fetcher.fetch_one_source = lambda *a, **kw: 0
sys.modules["src.fetcher"] = stub_fetcher

sys.path.insert(0, "/home/dev/NewsParser")
sys.path.insert(0, "/home/dev/NewsParser/scripts")
from scheduled_fetch import _is_due  # type: ignore


def test_basic_due_at_0900():
    src = {"name": "A", "id": 1, "schedule_cron": "0 9 * * *", "schedule_enabled": True}
    now = datetime(2026, 7, 28, 9, 0, 30)
    last = datetime(2026, 7, 28, 8, 59, 0)
    assert _is_due(src, now, last) is True


def test_not_due_away_from_match():
    src = {"name": "B", "id": 2, "schedule_cron": "0 9 * * *", "schedule_enabled": True}
    now = datetime(2026, 7, 28, 12, 0, 0)
    last = datetime(2026, 7, 28, 11, 59, 0)
    assert _is_due(src, now, last) is False


def test_disabled_source():
    src = {"name": "C", "id": 3, "schedule_cron": "*/1 * * * *", "schedule_enabled": False}
    now = datetime.now()
    last = now - timedelta(seconds=60)
    assert _is_due(src, now, last) is False


def test_every_minute():
    src = {"name": "D", "id": 4, "schedule_cron": "*/1 * * * *", "schedule_enabled": True}
    now = datetime(2026, 7, 28, 14, 23, 30)
    last = now - timedelta(seconds=60)
    assert _is_due(src, now, last) is True


def test_every_15_minutes_at_quarter():
    src = {"name": "E", "id": 5, "schedule_cron": "*/15 * * * *", "schedule_enabled": True}
    now = datetime(2026, 7, 28, 14, 15, 5)
    last = datetime(2026, 7, 28, 14, 14, 0)
    assert _is_due(src, now, last) is True


def test_last_tick_60s_ago_default():
    src = {"name": "F", "id": 6, "schedule_cron": "*/1 * * * *", "schedule_enabled": True}
    now = datetime.now()
    assert _is_due(src, now) is True  # no last_tick → defaults to now-60s


def test_malformed_cron_does_not_crash():
    src = {"name": "G", "id": 7, "schedule_cron": "totally garbage not cron", "schedule_enabled": True}
    now = datetime.now()
    assert _is_due(src, now) is False


def test_catch_up_after_long_gap():
    """Process offline 2h → on restart, hourly cron is due once (not 8x)."""
    src = {"name": "H", "id": 8, "schedule_cron": "0 * * * *", "schedule_enabled": True}
    now = datetime(2026, 7, 28, 16, 0, 30)
    last = datetime(2026, 7, 28, 14, 0, 0)
    assert _is_due(src, now, last) is True


if __name__ == "__main__":
    test_basic_due_at_0900()
    test_not_due_away_from_match()
    test_disabled_source()
    test_every_minute()
    test_every_15_minutes_at_quarter()
    test_last_tick_60s_ago_default()
    test_malformed_cron_does_not_crash()
    test_catch_up_after_long_gap()
    print("All 8 tests passed ✓")
