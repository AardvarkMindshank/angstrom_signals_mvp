"""The standing freshness watch (11 Dec 2026)."""
from datetime import datetime, timedelta, timezone

import freshness

NOW = datetime(2026, 12, 11, 5, 0, tzinfo=timezone.utc)


class _R:
    def __init__(self, data):
        self.data = data


class _Q:
    def __init__(self, db, name):
        self.db, self.name = db, name

    def __getattr__(self, attr):
        return lambda *a, **k: self

    def execute(self):
        return _R(self.db.tables.get(self.name, []))

    def upsert(self, row):
        self.db.saved.append(row)
        return self


class _Db:
    def __init__(self, tables):
        self.tables, self.saved = tables, []

    def table(self, name):
        return _Q(self, name)


def test_stale_prices_and_news_are_listed_and_kept(monkeypatch):
    monkeypatch.setattr(freshness, "_mood_ages", lambda db: {"Crypto": 1.0, "Stock": 2.0})
    monkeypatch.setattr(freshness, "_tides_made", lambda db: NOW)
    db = _Db({"asset_market": [{"asset_key": "Crypto|bitcoin", "prices_updated_at": (NOW - timedelta(minutes=3)).isoformat()},
                               {"asset_key": "Stock|NVDA", "prices_updated_at": (NOW - timedelta(minutes=95)).isoformat()}],
              "news_stories": [{"first_seen": (NOW - timedelta(minutes=50)).isoformat()}]})
    import market_overview
    monkeypatch.setattr(market_overview, "load_overview", lambda db: {"fetched_at": NOW.timestamp()})
    out = freshness.watch(db, 0, NOW)
    assert "2 stale" in out and "Stock|NVDA 95 min" in out and "News" in out
    assert db.saved[-1]["key"] == "freshness_watch" and len(db.saved[-1]["value"]["problems"]) == 2
    assert freshness.watch(db, 7, NOW) == "not this time"


def test_only_the_assets_the_worker_prices_are_checked(monkeypatch):
    # 11 Dec 2026: a stock off every watchlist (saved 6 days ago by a chart view) was listed stale at 9,200 minutes.
    monkeypatch.setattr(freshness, "_mood_ages", lambda db: {"Crypto": 1.0, "Stock": 2.0})
    monkeypatch.setattr(freshness, "_tides_made", lambda db: NOW)
    db = _Db({"asset_market": [{"asset_key": "Crypto|bitcoin", "prices_updated_at": (NOW - timedelta(minutes=40)).isoformat()},
                               {"asset_key": "Stock|PFE", "prices_updated_at": (NOW - timedelta(days=6)).isoformat()}],
              "news_stories": [{"first_seen": NOW.isoformat()}]})
    import market_overview
    monkeypatch.setattr(market_overview, "load_overview", lambda db: {"fetched_at": NOW.timestamp()})
    out = freshness.watch(db, 0, NOW, kept=["Crypto|bitcoin"])
    assert "Crypto|bitcoin 40 min" in out and "PFE" not in out and "1 of 1 assets" in out
