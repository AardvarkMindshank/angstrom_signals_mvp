"""24 Dec 2026, data review: guards so the waste it found can't come back quietly (docs/fixes_register.md, W rows)."""
import json
import sys
from datetime import datetime, timezone
from types import SimpleNamespace

import binance_data as bn

CATALOG = {("Stock", "AAPL"): "Apple", ("Stock", "CC=F"): "Cocoa", ("Stock", "EURUSD=X"): "Euro"}


def _fresh(monkeypatch, known):
    monkeypatch.setattr(bn, "_DAY", {"at": 0.0, "asked": set(), "rows": {}})
    monkeypatch.setattr(bn, "KNOWN_PAIRS", known)


def test_the_day_change_asks_only_for_our_pairs_and_once(monkeypatch):
    _fresh(monkeypatch, {"bitcoin": "BTCUSDT", "solana": "SOLUSDT", "gone": None})
    calls = []

    def get(path, params, timeout=0):
        calls.append(json.loads(params["symbols"]))
        return [{"symbol": s, "lastPrice": "2", "openPrice": "1", "closeTime": 0} for s in calls[-1]]
    assert bn.day_ticker("BTCUSDT", get)["last"] == 2
    assert bn.day_ticker("SOLUSDT", get)["open"] == 1
    assert calls == [["BTCUSDT", "SOLUSDT"]]


def test_one_unknown_pair_does_not_lose_the_others(monkeypatch):
    _fresh(monkeypatch, {"bitcoin": "BTCUSDT"})

    def get(path, params, timeout=0):
        names = json.loads(params["symbols"])
        if "OLDUSDT" in names:
            exc = RuntimeError("bad symbol")
            exc.response = SimpleNamespace(status_code=400)
            raise exc
        return [{"symbol": s, "lastPrice": "2", "openPrice": "1", "closeTime": 0} for s in names]
    assert bn.day_ticker("OLDUSDT", get) is None
    assert bn.day_ticker("BTCUSDT", get)["last"] == 2


def test_futures_and_currencies_are_never_asked_for_options_or_analysts(monkeypatch):
    import asset_insights
    import options_snapshots as op
    asked = []
    monkeypatch.setattr(op, "latest_snapshots", lambda *a: {})
    monkeypatch.setattr(op, "equity_book", lambda t, now, chain=None: (asked.append(t) or (None, None, "none")))
    monkeypatch.setattr(op, "crypto_book", lambda *a: (None, "none"))
    op.refresh_due(None, CATALOG, now=datetime(2026, 12, 23, 20, 0, tzinfo=timezone.utc), log=lambda *_: None)
    assert asked == ["AAPL"]
    asked.clear()
    monkeypatch.setattr(asset_insights, "_checked", lambda s, keys: ({}, set()))
    monkeypatch.setattr(asset_insights, "stock", lambda s: asked.append(s))
    asset_insights.refresh_due(None, CATALOG)
    assert asked == ["AAPL"]


def test_a_search_with_no_headlines_waits(monkeypatch):
    import shared_refresh as sr
    saved = {}

    class T:
        def __getattr__(self, name): return lambda *a, **k: self
        def upsert(self, row, **k): saved[row["key"]] = row["value"]; return self
        def execute(self): return SimpleNamespace(data=[{"value": saved.get(sr.NO_NEWS_KEY, {})}])
    db = SimpleNamespace(table=lambda name: T())
    sr.remember_no_news(db, "Stock|CC=F", "no_headlines")
    sr.remember_no_news(db, "Stock|AAPL", "model_error")            # the AI was busy: tried again next pass, as before
    waits = sr.no_news_until(db)
    assert list(waits) == ["Stock|CC=F"]


def test_coingecko_is_not_asked_for_a_symbol_we_have(monkeypatch):
    import data_fetchers as df
    monkeypatch.setattr(df, "_coingecko_symbol", lambda c: (_ for _ in ()).throw(AssertionError("asked")))
    monkeypatch.setattr(bn, "pair_for", lambda *a, **k: None)
    monkeypatch.setattr(df, "_history_from_yahoo", lambda *a: (_ for _ in ()).throw(RuntimeError("none")))
    monkeypatch.setattr(df, "_coingecko_ohlc", lambda *a: (_ for _ in ()).throw(RuntimeError("none")))
    frame, err = df._fetch_crypto("some-new-coin", 200, "SNC")
    assert frame.empty and "asked" not in err
