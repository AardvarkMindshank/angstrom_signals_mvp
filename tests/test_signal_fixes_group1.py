"""The five signal fixes Angus approved on 13 Dec 2026 (group 1: wrong answers instead of Unknown)."""

import numpy as np
import pandas as pd
import pytest

import signal_library  # noqa: F401
import signal_library.signals_market as sm
from scoring import calculate_indicators
from signal_library.context import DataContext
from signal_library.core import REGISTRY, SignalRef
from signal_library.engine import clear_cache, closes_behind, evaluate_one

T = pd.Timestamp


def _candles(zero_volume=False, n=400, start="2022-01-03"):
    rng = np.random.default_rng(1)
    idx = pd.date_range(start, periods=n, freq="D", tz="UTC")
    c = 1.1 * np.exp(np.cumsum(rng.normal(0, 0.005, n)))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.002, n)))
    l = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.002, n)))
    v = np.zeros(n) if zero_volume else rng.uniform(1e6, 2e6, n)
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}, index=idx)


def _ctx(df, kind="equity", asset="EURUSD=X", now=None):
    def load(_k, _a, _tf):
        frame = calculate_indicators(df)
        frame["forming"] = False
        return {"frame": frame, "candles": df, "source": "synthetic", "session": None}
    return DataContext(kind, asset, candle_loader=load, now=now or (df.index[-1] + pd.Timedelta(days=1, minutes=10)))


def _run(sid, ctx, tf="1D"):
    return evaluate_one(SignalRef.make(REGISTRY.get(sid), tf), ctx)


VOLUME_SIGNALS = ("volume.relative", "volume.heavy_candle", "obv.balance", "volume.cmf", "level.avwap",
                  "level.volume_profile")


@pytest.mark.parametrize("sid", VOLUME_SIGNALS)
def test_1_volume_signals_answer_unknown_without_volume(sid):
    clear_cache()
    r = _run(sid, _ctx(_candles(zero_volume=True)))
    assert r.status != "ok" and r.notes == ["No volume for this asset."]
    clear_cache()
    assert _run(sid, _ctx(_candles(), kind="crypto", asset="c")).status == "ok"


@pytest.mark.age_check
def test_2_old_prices_answer_unknown_by_each_markets_hours():
    assert closes_behind("1h", "crypto", T("2026-12-10 10:00Z"), T("2026-12-10 15:10Z"), 3) > 3
    assert closes_behind("1h", "crypto", T("2026-12-10 15:00Z"), T("2026-12-10 15:10Z"), 3) == 0
    assert closes_behind("1D", "equity", T("2026-12-11 21:00Z"), T("2026-12-14 15:00Z"), 3) == 0   # Fri -> Mon
    assert closes_behind("1D", "equity", T("2026-12-04 21:00Z"), T("2026-12-14 22:00Z"), 3) > 3    # a week
    assert closes_behind("1h", "forex", T("2026-12-11 22:00Z"), T("2026-12-13 12:00Z"), 48) == 0   # weekend
    df = _candles()
    clear_cache()
    fresh = _run("trend.direction", _ctx(df, kind="crypto", asset="c"))
    clear_cache()
    old = _run("trend.direction", _ctx(df, kind="crypto", asset="c", now=df.index[-1] + pd.Timedelta(days=6)))
    assert fresh.status == "ok" and old.status == "stale" and "Prices out of date" in old.notes[0]


def _tides(kind, asset, now, sid):
    days = pd.bdate_range("2023-05-01", "2023-06-20")
    rows = [{"day": d.strftime("%Y-%m-%d"), "recorded_at": (d + pd.Timedelta(hours=20)).tz_localize("UTC").isoformat(),
             "first_seen_at": (d + pd.Timedelta(hours=22)).tz_localize("UTC").isoformat(), "tide": "in", "sea": "calm",
             "tide_score": 0.3, "sea_score": 40, "wind_equity": "tailwind", "wind_equity_score": 0.4,
             "wind_crypto": "headwind", "wind_crypto_score": -0.3} for d in days]
    events = [("cpi", "2023-06-13"), ("fomc", "2023-06-14")]
    clear_cache()
    ctx = DataContext(kind, asset, tides_loader=lambda: {"rows": rows, "events": events}, now=now)
    return _run(sid, ctx)


def test_3_rocks_ahead_counts_from_today_in_the_markets_own_time_zone():
    """18 Dec 2026 (QA, approved by Angus): counted from the current day, not the last daily close. CPI 13 Jun 2023
    at 08:30 New York; FOMC 14 Jun."""
    # CPI day before the release: today, for shares (New York day) and crypto (UTC day)
    for kind, asset in (("equity", "SPY"), ("crypto", "bitcoin")):
        before = _tides(kind, asset, "2023-06-13T12:00Z", "tides.storm").value
        assert before["released_today"] and before["today"] == "cpi" and before["days_to_fed"] == 1, kind
    # the evening after, still CPI day in New York
    assert _tides("equity", "SPY", "2023-06-13T23:30Z", "tides.storm").value["today"] == "cpi"
    # the day before: tomorrow
    eve = _tides("equity", "SPY", "2023-06-12T20:30Z", "tides.storm").value
    assert eve["days_to_cpi"] == 1 and not eve["released_today"]
    # crypto after midnight UTC: CPI is yesterday, the Fed today
    after = _tides("crypto", "bitcoin", "2023-06-14T00:10Z", "tides.storm").value
    assert after["today"] == "fed" and after["days_to_cpi"] != 0
    # shares on the Saturday after: nothing today
    assert not _tides("equity", "SPY", "2023-06-17T16:00Z", "tides.storm").value["released_today"]


def test_4_no_stock_wind_for_commodities_and_forex():
    for asset in ("GC=F", "EURUSD=X"):
        r = _tides("equity", asset, "2023-06-13T21:30Z", "tides.tide")
        assert r.value["wind"] is None and r.value["tide"] == "in" and "No wind for commodities or forex yet" in r.notes[-1]
    assert _tides("equity", "AAPL", "2023-06-13T21:30Z", "tides.tide").value["wind"] == "tailwind"
    assert _tides("crypto", "bitcoin", "2023-06-14T00:10Z", "tides.tide").value["wind"] == "headwind"


def _oi(p0, p1, c0, c1, monkeypatch):
    rows = pd.DataFrame({"oi": [c0 * p0, c1 * p1], "price": [p0, p1], "funding": [0, 0], "ls": [1, 1]},
                        index=pd.to_datetime(["2023-01-01 00:00Z", "2023-01-02 00:00Z"]))
    monkeypatch.setattr(sm, "_derivatives", lambda ctx: ({"fetched_at": "2023-01-02T00:05:00+00:00"}, rows, None))

    class C:
        subject, now = "crypto:x", T("2023-01-02 00:10Z")
    return sm.positioning_oi_price(C(), "1h", {"hours": 24}).value


def test_5_open_interest_read_in_coins(monkeypatch):
    v = _oi(100, 103, 1000, 990, monkeypatch)            # price +3%, contracts -1%: US$ open interest still rose
    assert v["open_interest_change_pct"] > 0 and v["open_interest_coins_change_pct"] == -1.0
    assert v["positioning_reading"] == "short covering"
    assert _oi(100, 103, 1000, 1050, monkeypatch)["positioning_reading"] == "long build-up"


@pytest.mark.age_check
def test_2b_news_and_insights_keep_their_own_age_rules():
    from signal_library.engine import _too_old
    from signal_library.core import SignalResult
    for sid in ("news.asset", "insights.crowding"):
        d = REGISTRY.get(sid)
        old = SignalResult(ref={}, subject="crypto:bitcoin", status="ok", value={"x": 1},
                           available_at="2026-12-01T00:00:00+00:00")
        ctx = DataContext("crypto", "bitcoin", now="2026-12-10T00:10:00Z")
        assert _too_old(d, SignalRef.make(d, d.timeframes[0]), ctx, old).status == "ok", sid


@pytest.mark.age_check
def test_2c_a_cached_answer_is_checked_again_at_a_later_time():
    df = _candles()
    clear_cache()
    assert _run("trend.direction", _ctx(df, kind="crypto", asset="c")).status == "ok"
    later = _run("trend.direction", _ctx(df, kind="crypto", asset="c", now=df.index[-1] + pd.Timedelta(days=6)))
    assert later.status == "stale"
    again = _run("trend.direction", _ctx(df, kind="crypto", asset="c"))
    assert again.status == "ok"


def test_2d_shares_on_other_exchanges_are_not_checked_for_age():
    from signal_library import market_hours as mh
    assert mh.market_of("equity", "SIE.DE") is None and mh.market_of("equity", "7203.T") is None
    assert mh.market_of("equity", "AAPL") == "equity" and mh.market_of("equity", "BRK-B") == "equity"
    assert mh.market_of("equity", "GC=F") == "commodity" and mh.market_of("equity", "EURUSD=X") == "forex"
    assert mh.market_of("equity", "DX-Y.NYB") == "forex" and mh.market_of("crypto", "bitcoin") == "crypto"


def test_2e_market_hours_agree_with_the_commodity_and_forex_list():
    import cf_markets
    from signal_library import market_hours as mh
    for ticker, a in cf_markets.assets().items():
        assert mh.market_of("equity", ticker) == a["market"], ticker
