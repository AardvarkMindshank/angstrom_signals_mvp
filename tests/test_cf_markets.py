"""Commodities and Forex (9 Dec 2026): the 32-asset list, their own watchlist split, and plain-name news searches."""
import json
from pathlib import Path

import cf_markets
import sentiment
from service import signals as sig


def test_the_list():
    a = cf_markets.assets()
    assert len(a) == 32 and len(cf_markets.listed("commodity")) == 16 and len(cf_markets.listed("forex")) == 15
    assert "USDTHB=X" not in cf_markets.universe("forex") and cf_markets.market_of("USDTHB=X") == "forex"   # retired
    assert cf_markets.market_of("gc=f") == "commodity" and cf_markets.market_of("EURUSD=X") == "forex"
    assert cf_markets.market_of("AAPL") == "equity"
    raw = json.loads((Path(cf_markets.ROOT) / "web/src/data/cf_assets.json").read_text())
    assert all(x["icon"] and x["group"] for x in raw["assets"])


def test_each_market_takes_its_own_from_the_stock_watchlist():
    p = {"crypto": {"bitcoin": "Bitcoin (BTC)"}, "stock": {"AAPL": "Apple", "GC=F": "Gold", "EURUSD=X": "EUR/USD"}}
    assert sig.own_for(p, "equity") == {"AAPL": "Apple"}
    assert sig.own_for(p, "commodity") == {"GC=F": "Gold"}
    assert sig.own_for(p, "forex") == {"EURUSD=X": "EUR/USD"}
    assert sig.own_for(p, "crypto") == {"bitcoin": "Bitcoin (BTC)"}
    assert set(sig.KEYS) == {"crypto", "equity", "commodity", "forex"}


def test_news_searches_use_plain_names():
    assert sentiment.sentiment_query("Stock", "Gold", "GC=F") == "Gold price"
    assert sentiment.sentiment_query("Stock", "EUR/USD", "EURUSD=X") == "EUR/USD exchange rate"
    assert sentiment.sentiment_query("Stock", "Apple Inc.", "AAPL") == "Apple Inc. AAPL stock"


# ---- funnels, Radar and the Journal for Commodities and Forex (9 Dec 2026) ------------------------------------------

import pandas as pd


def test_cf_close_skips_the_weekend():
    from funnel_runner import cf_close, latest_close

    sat = pd.Timestamp("2026-12-12 15:00", tz="UTC")              # Saturday
    assert cf_close("1h", sat) == pd.Timestamp("2026-12-11 22:00", tz="UTC")
    assert cf_close("4h", sat) == pd.Timestamp("2026-12-11 20:00", tz="UTC")
    assert cf_close("1D", pd.Timestamp("2026-12-14 03:00", tz="UTC")) == pd.Timestamp("2026-12-12", tz="UTC")
    assert cf_close("1D", pd.Timestamp("2026-12-15 03:00", tz="UTC")) == pd.Timestamp("2026-12-15", tz="UTC")
    tue = pd.Timestamp("2026-12-15 10:20", tz="UTC")
    assert latest_close("1h", tue, "forex") == pd.Timestamp("2026-12-15 10:00", tz="UTC")
    sun = pd.Timestamp("2026-12-13 22:30", tz="UTC")              # Sunday 17:30 New York
    assert latest_close("1h", sun, "forex") == pd.Timestamp("2026-12-13 22:00", tz="UTC")   # forex reopened 17:00
    assert latest_close("1h", sun, "commodity") == pd.Timestamp("2026-12-11 22:00", tz="UTC")   # futures: 18:00
    assert latest_close("1h", pd.Timestamp("2026-12-14 00:30", tz="UTC"), "commodity") == \
        pd.Timestamp("2026-12-14 00:00", tz="UTC")
    summer = pd.Timestamp("2026-07-12 21:30", tz="UTC")           # daylight saving: an hour earlier in UTC
    assert latest_close("1h", summer, "forex") == pd.Timestamp("2026-07-12 21:00", tz="UTC")
    assert latest_close("1h", summer, "commodity") == pd.Timestamp("2026-07-10 21:00", tz="UTC")
    # the two weekends the clocks change (02:00 on the Sunday)
    nov = pd.Timestamp("2026-11-01 21:30", tz="UTC")              # 16:30 EST: closed
    assert latest_close("1h", nov, "forex") == pd.Timestamp("2026-10-30 21:00", tz="UTC")
    assert latest_close("1h", pd.Timestamp("2026-11-01 22:30", tz="UTC"), "forex") == \
        pd.Timestamp("2026-11-01 22:00", tz="UTC")
    assert latest_close("1h", pd.Timestamp("2026-11-01 22:30", tz="UTC"), "commodity") == \
        pd.Timestamp("2026-10-30 21:00", tz="UTC")
    mar = pd.Timestamp("2026-03-08 21:30", tz="UTC")              # 17:30 EDT: forex open, futures not yet
    assert latest_close("1h", mar, "forex") == pd.Timestamp("2026-03-08 21:00", tz="UTC")
    assert latest_close("1h", mar, "commodity") == pd.Timestamp("2026-03-06 22:00", tz="UTC")


def test_cf_universes_and_engine():
    import cf_markets

    uni = cf_markets.universe("commodity")
    assert len(uni) == 16 and uni["GC=F"]["rank"] == 1 and uni["GC=F"]["included"]
    assert set(cf_markets.universe("forex")) == set(cf_markets.listed("forex"))
    assert cf_markets.engine("forex") == "equity" and cf_markets.engine("crypto") == "crypto"
    assert cf_markets.shut(pd.Timestamp("2026-12-12 12:00", tz="UTC"))
    assert not cf_markets.shut(pd.Timestamp("2026-12-14 12:00", tz="UTC"))


def test_trend_funnels_for_the_new_markets():
    import funnel_templates as ft

    f = ft.trend_funnel("long", "commodity")
    assert f["name"] == "Trend commodity longs ▲" and f["market"] == "commodity"
    assert [s["timeframe"] for s in f["stages"]] == [s["timeframe"] for s in ft.trend_funnel("long", "crypto")["stages"]]
    assert ft.trend_funnel("short", "forex")["name"] == "Trend forex shorts ▼"


def test_radar_splits_the_stock_watchlist_by_market():
    import prism_scans as ps

    wl = ({"bitcoin": "Bitcoin"}, {"AAPL": "Apple", "GC=F": "Gold futures", "EURUSD=X": "EUR/USD"})
    scan = {"assets": [{"group": "watchlist"}]}
    assert [a[1] for a in ps.scan_assets(scan, wl, "equity")] == ["AAPL"]
    assert ps.scan_assets(scan, wl, "commodity") == [("equity", "GC=F", "Gold")]
    assert [a[1] for a in ps.scan_assets(scan, wl, "forex")] == ["EURUSD=X"]
    fixed = {"assets": [{"kind": "equity", "id": "si=f"}]}
    assert ps.scan_assets(fixed, wl, "commodity") == [("equity", "SI=F", "Silver")]
    assert ps.scan_assets(fixed, wl, "equity") == []
    sat = pd.Timestamp("2026-12-12 15:00", tz="UTC")
    assert ps.latest_cutoff({"kind": "close", "timeframe": "1D"}, "forex", sat) == pd.Timestamp("2026-12-12", tz="UTC")


def test_etoro_instruments_map_to_the_list():
    import cf_markets

    assert cf_markets.etoro_ticker("commodities", "GOLD") == "GC=F"
    assert cf_markets.etoro_ticker("commodities", "OIL.BRENT") == "BZ=F"
    assert cf_markets.etoro_ticker("commodities", "XYZ", "Natural Gas") == "NG=F"
    assert cf_markets.etoro_ticker("commodities", "LUMBER", "Lumber") is None
    assert cf_markets.etoro_ticker("currencies", "EURUSD") == "EURUSD=X"
    assert cf_markets.etoro_ticker("currencies", "USD/CNH") == "USDCNY=X"
    assert cf_markets.etoro_ticker("currencies", "EURCHF") is None
    assert cf_markets.etoro_ticker("stocks", "GOLD") is None


def test_round_the_clock_candles_are_utc_blocks():
    import chart_data

    idx = pd.date_range("2026-11-20 20:00", periods=600, freq="1h", tz="America/New_York")
    raw = pd.DataFrame({"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 0.0}, index=idx)
    meta = {"exchangeTimezoneName": "America/New_York",
            "currentTradingPeriod": {"regular": {"start": 1765753200, "end": 1765836000, "timezone": "America/New_York"}}}
    got = chart_data.load_candles("equity", "GC=F", "4h", "1M", fetch=lambda *a: (raw, meta),
                                  now=pd.Timestamp("2026-12-15 12:00", tz="UTC"))
    assert chart_data.round_the_clock("GC=F") and not chart_data.round_the_clock("AAPL")
    assert not got["error"] and got["session"] is None and "UTC blocks" in got["source"]
    assert all(t.hour % 4 == 0 for t in got["candles"].index)    # 00, 04, 08 ... UTC, not the 18:00 New York open


def test_the_dollar_index_has_no_rate_gap_and_says_so():
    """Fixes register H2: not a currency pair, so 'Not applicable', counted apart from Unknown."""
    import funnel_runner as fr

    doc = {"groups": [], "standalone": [{"ref": {"id": "drivers.rate_gap"}}]}
    rows = [{"id": "DX-Y.NYB", "answer": "unknown", "reason": "u"}, {"id": "EURUSD=X", "answer": "unknown", "reason": "u"}]
    out = fr.not_applicable(rows, doc)
    assert out[0]["reason"].startswith("Not applicable") and out[1]["reason"] == "u"
    assert fr.not_applicable(rows, {"groups": [], "standalone": []}) == rows


def test_a_coin_without_futures_is_not_applicable_and_yesterday_waits_until_three():
    """Fixes register H1 and its review: said apart from Unknown; the day's file waits for the last hour."""
    from datetime import datetime, timezone

    import derivatives_job as dj
    import funnel_runner as fr

    class Table:
        def __getattr__(self, _name):
            return lambda *a, **k: self

        def execute(self):
            return type("R", (), {"data": [{"asset_id": "nofut"}]})

    db = type("D", (), {"table": lambda self, _n: Table()})()
    doc = {"groups": [], "standalone": [{"ref": {"id": "positioning.liquidation_sweep"}}]}
    rows = [{"id": "nofut", "answer": "unknown", "reason": "u"}, {"id": "fut", "answer": "unknown", "reason": "u"},
            {"id": "ok", "answer": "no", "reason": "n"}]
    out = fr.not_applicable(rows, doc, db)
    assert [r["reason"] for r in out] == ["Not applicable: this coin has no futures market", "u", "n"]
    assert str(dj.archive_day(datetime(2026, 12, 28, 2, 59, tzinfo=timezone.utc))) == "2026-12-27"
    assert str(dj.archive_day(datetime(2026, 12, 28, 3, 0, tzinfo=timezone.utc))) == "2026-12-28"
