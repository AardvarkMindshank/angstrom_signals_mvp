"""The freshness gate before the Morning Outlook and the daily video (freshness.py)."""
import time
from datetime import datetime, timezone

import freshness


NOW = datetime(2026, 12, 2, 21, 40, tzinfo=timezone.utc)      # Wed 16:40 New York: Wednesday's session finished


def test_missing_closes_named():
    facts = {"key_markets": [{"name": "SPY fund", "session_day": "2026-12-01"},
                             {"name": "QQQ fund", "session_day": "2026-12-02"},
                             {"name": "Gold"}]}                 # a Tides market: no session to check
    out = freshness.missing_closes(facts, NOW)
    assert out == ["SPY fund: closes only to 2026-12-01, not yet 2026-12-02"]


def test_before_the_close_yesterday_is_enough():
    morning = datetime(2026, 12, 2, 13, 0, tzinfo=timezone.utc)   # 08:00 New York
    facts = {"key_markets": [{"name": "SPY fund", "session_day": "2026-12-01"}]}
    assert freshness.missing_closes(facts, morning) == []


def test_stale_inputs(monkeypatch):
    import tides
    monkeypatch.setattr(freshness, "_mood_ages", lambda db: {"Crypto": 11.2, "Stocks": 0.3})
    monkeypatch.setattr(freshness, "_tides_made", lambda db: datetime(2026, 12, 2, 10, tzinfo=timezone.utc))
    out = freshness.stale_inputs(object(), NOW)
    assert out == ["Crypto market sentiment is 11 hours old", "The Tides are from before the last US close"]
    monkeypatch.setattr(freshness, "_mood_ages", lambda db: {"Crypto": 0.2, "Stocks": 0.3})
    monkeypatch.setattr(freshness, "_tides_made", lambda db: datetime(2026, 12, 2, 21, 35, tzinfo=timezone.utc))
    assert freshness.stale_inputs(object(), NOW) == []


def test_social_post_hold(monkeypatch):
    import social_post

    class R:
        ok = True
        def json(self):
            return [{"value": {"2026-12-03": True, "2026-12-02": False}}]
    import requests
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k")
    monkeypatch.setattr(requests, "get", lambda *a, **k: R())
    assert social_post.held("2026-12-03") and not social_post.held("2026-12-02") and not social_post.held("2026-12-04")
