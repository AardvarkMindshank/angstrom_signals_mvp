"""Database egress: whole price histories are read only when needed, and writes send nothing back."""

import market_store as ms
import shared_refresh as sr


class Fake:
    def __init__(self, rows):
        self.rows, self.selects, self.upserts, self.payloads = rows, [], [], []

    def table(self, name):
        return Query(self, name)


class Query:
    def __init__(self, db, name):
        self.db, self.name, self.cols, self.keys = db, name, "*", None

    def select(self, cols):
        self.cols = cols
        self.db.selects.append(cols)
        return self

    def in_(self, col, keys):
        self.keys = keys
        return self

    def upsert(self, payload, **kw):
        self.db.upserts.append(kw)
        self.db.payloads.append(payload)
        return self

    def execute(self):
        class R:
            pass
        r = R()
        cols = [c.strip() for c in self.cols.split(",")]
        r.data = [{c: row.get(c) for c in cols} for k, row in self.db.rows.items() if not self.keys or k in self.keys]
        return r


ROW = {"asset_key": "Crypto|bitcoin", "prices_updated_at": "2026-11-07T00:00:00+00:00", "sentiment_updated_at": None,
       "closes_updated_at": None, "market_stats_updated_at": None, "earnings_checked_at": None,
       "prices": [{"t": 1}], "closes": [1, 2], "logo_url": "", "sentiment_report": None}


def test_the_app_rereads_a_row_only_when_it_changed(monkeypatch):
    monkeypatch.setattr(ms, "_ROW_CACHE", {})
    db = Fake({"Crypto|bitcoin": dict(ROW)})
    ms.load_shared_market(db, ["Crypto|bitcoin"])
    full = sum("sentiment_report" in c for c in db.selects)
    assert full == 1
    ms.load_shared_market(db, ["Crypto|bitcoin"])
    assert sum("sentiment_report" in c for c in db.selects) == full               # second load: times only
    db.rows["Crypto|bitcoin"]["prices_updated_at"] = "2026-11-07T00:05:00+00:00"
    ms.load_shared_market(db, ["Crypto|bitcoin"])
    assert sum("sentiment_report" in c for c in db.selects) == full + 1


def test_without_the_cache_rows_are_read_directly(monkeypatch):
    monkeypatch.setattr(ms, "_ROW_CACHE", None)
    db = Fake({"Crypto|bitcoin": dict(ROW)})
    assert "Crypto|bitcoin" in ms.load_shared_market(db, ["Crypto|bitcoin"])


def test_the_worker_reads_only_save_times_when_prices_are_fresh(monkeypatch):
    monkeypatch.setattr(sr, "technical_refresh_due", lambda stamp, margin=0: False)
    db = Fake({"Crypto|bitcoin": dict(ROW)})
    frames = sr.refresh_price_catalog(db, {("Crypto", "bitcoin"): "Bitcoin"}, 200)
    assert db.selects == ["asset_key, prices_updated_at, closes_updated_at, closes"]
    assert ("Crypto", "bitcoin") in frames.pending                 # read later, only if something asks


def test_price_saves_send_nothing_back():
    import pandas as pd

    db = Fake({})
    idx = pd.date_range("2026-01-01", periods=30, freq="D", tz="UTC")
    frame = pd.DataFrame({"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 10.0}, index=idx)
    ms.save_price_frame(db, "Crypto", "bitcoin", frame)
    assert db.upserts and all(kw.get("returning") is ms.MINIMAL for kw in db.upserts)


def test_prices_a_few_seconds_short_of_five_minutes_are_refreshed_by_the_worker():
    from datetime import datetime, timezone

    import market_store as ms

    saved = datetime.now(timezone.utc).timestamp() - (5 * 60 - 10)     # saved 4 min 50 s ago
    assert ms.technical_refresh_due(saved) is False                    # the page's own 5-minute window
    assert ms.technical_refresh_due(saved, margin=60) is True          # the worker's pass refreshes them


def _bars(last_close):
    import pandas as pd

    idx = pd.date_range("2026-11-01", periods=40, freq="D", tz="UTC")
    closes = [100.0 + i for i in range(39)] + [last_close]
    return pd.DataFrame({"open": closes, "high": closes, "low": closes, "close": closes, "volume": 10.0}, index=idx)


def _refresh(monkeypatch, stored, last_close, minute=17):
    from datetime import datetime, timezone

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 10, 6, minute, tzinfo=timezone.utc)

    monkeypatch.setattr(sr, "datetime", Clock)
    monkeypatch.setattr(sr, "technical_refresh_due", lambda stamp, margin=0: True)
    monkeypatch.setattr(sr, "fetch_bars", lambda *a: (_bars(last_close), None))
    db = Fake({"Stock|AAPL": stored})
    sr.refresh_price_catalog(db, {("Stock", "AAPL"): "Apple"}, 200)
    return [row for part in db.payloads for row in (part if isinstance(part, list) else [part])]


def _stored(last_close, closes_at="2026-12-10T06:12:00+00:00"):
    closes = ms.recent_closes([100.0 + i for i in range(39)] + [last_close])
    return {"asset_key": "Stock|AAPL", "prices_updated_at": "2026-12-10T06:12:00+00:00",
            "closes_updated_at": closes_at, "closes": closes}


def test_unchanged_prices_only_move_the_save_time(monkeypatch):
    import price_basis

    monkeypatch.setattr(price_basis, "SINCE", price_basis.SINCE.replace(year=2025))      # saved after the switch (R5)
    rows = _refresh(monkeypatch, _stored(150.0), 150.0)
    assert rows and all("prices" not in r and "readings" not in r for r in rows)
    assert rows[0]["prices_updated_at"] == rows[0]["closes_updated_at"]


def test_changed_prices_are_saved_in_full(monkeypatch):
    rows = _refresh(monkeypatch, _stored(150.0), 151.5)
    assert rows and "prices" in rows[0]


def test_closes_saved_apart_from_the_prices_dont_count(monkeypatch):
    rows = _refresh(monkeypatch, _stored(150.0, closes_at="2026-12-10T06:14:00+00:00"), 150.0)
    assert rows and "prices" in rows[0]                    # the app saved those closes; the prices may be older


def test_every_history_is_saved_in_full_once_an_hour(monkeypatch):
    rows = _refresh(monkeypatch, _stored(150.0), 150.0, minute=2)
    assert rows and "prices" in rows[0]
