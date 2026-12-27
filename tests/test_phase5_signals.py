"""Phase 5 (approved by Angus, 14 Dec 2026): the missing basic signals, part A (no new data): +DI/-DI on Regime (ADX),
the Money Flow Index, and engulfing / pin-bar patterns on the Candle signal. Rules: docs/research/
phase5_rules_brief_2026-12-14.md.

The must-pass cases run on the certification prices (development data only: each file is cut at 29 Oct 2024 as it is
loaded, before any value is used, as the certification's own loader does). They need PHASE5_PRICES pointing at that
folder and are skipped without it.
"""

import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import scoring
import signal_library as sl
import ta_core
from signal_library.core import SignalRef

CUTOFF = pd.Timestamp("2024-10-29")
PRICES = Path(os.environ.get("PHASE5_PRICES", "/nonexistent"))
needs_prices = pytest.mark.skipif(not PRICES.is_dir(), reason="PHASE5_PRICES (certification prices) not set")


def _prices(ticker: str) -> pd.DataFrame:
    d = pd.read_csv(PRICES / f"{ticker}.csv.gz", index_col=0, parse_dates=True)
    d.index = pd.to_datetime(d.index, utc=True).tz_localize(None).normalize()
    d = d[d.index <= CUTOFF]                                  # the hold-out is never read
    d.columns = [c.lower() for c in d.columns]
    d.index = d.index.tz_localize("UTC")
    return d[["open", "high", "low", "close", "volume"]]


def _run(signal_id, frame, *, kind="crypto", asset="test-coin", on=None, others=None, **params):
    if on is not None:
        frame = frame[frame.index <= pd.Timestamp(on, tz="UTC")]
        others = {k: v[v.index <= pd.Timestamp(on, tz="UTC")] for k, v in (others or {}).items()}
    full = scoring.calculate_indicators(frame)
    sl.engine.clear_cache()

    def load(k, a, tf):
        if a != asset and others and a in others:
            return {"frame": others[a], "source": "test"}
        return {"frame": full, "source": "test"}
    ctx = sl.DataContext(kind, asset, now=frame.index[-1] + pd.Timedelta(days=2), candle_loader=load)
    ref = SignalRef.make(sl.REGISTRY.get(signal_id), "1D", **params)
    return sl.evaluate([ref], ctx)[ref.instance_key]


def _frame(n=320, seed=5):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0005, 0.02, n)))
    spread = np.abs(rng.normal(0, 0.01, n)) * close
    idx = pd.date_range(end="2024-06-03", periods=n, freq="D", tz="UTC")
    return pd.DataFrame({"open": np.roll(close, 1), "high": close + spread, "low": close - spread, "close": close,
                         "volume": rng.integers(100, 1000, n).astype(float)}, index=idx)


# ------------------------------------------------------------------------------------------------ A1 +DI / -DI

def test_dmi_matches_pandas_ta_once_settled_and_owns_the_adx():
    import pandas_ta as ta
    f = _frame(600)
    ours, theirs = ta_core.dmi(f), ta.adx(f["high"], f["low"], f["close"], length=14)
    assert (ours["plus_di"] - theirs["DMP_14"]).abs().iloc[100:].max() < 0.05
    assert (ours["adx"] - theirs["ADX_14"]).abs().iloc[300:].max() < 0.001       # only the warm-up differs
    assert (scoring.calculate_indicators(f)["adx"] - ours["adx"]).abs().max() == 0


def test_di_fields_need_100_candles_and_a_clear_gap():
    assert _run("regime.state", _frame(80)).value["di_direction"] is None
    v = _run("regime.state", _frame(320)).value
    assert v["di_direction"] in ("up", "down", "level")
    gap = v["plus_di"] - v["minus_di"]
    assert v["di_direction"] == ("up" if gap > 0.5 else "down" if gap < -0.5 else "level")


def test_di_level_when_equal():
    flat = _frame(200)
    flat["high"], flat["low"] = flat["close"] * 1.01, flat["close"] * 0.99
    flat["close"] = flat["open"] = 100.0
    flat["high"], flat["low"] = 101.0, 99.0                    # no directional movement at all
    assert _run("regime.state", flat).value["di_direction"] in ("level", None)


@needs_prices
@pytest.mark.parametrize("ticker,on,plus,minus,direction,tol", [
    ("BTC-USD", "2020-03-12", 7.6, 61.2, "down", 0.5),
    ("BTC-USD", "2020-12-16", 39.4, 14.0, "up", 0.5),
    ("NVDA", "2022-06-13", 15.5, 31.8, "down", 0.5),
    ("NVDA", "2020-12-16", 20.38, 21.23, "down", 0.1),           # the near miss: 0.85 apart
])
def test_di_must_pass(ticker, on, plus, minus, direction, tol):
    kind = "crypto" if ticker.endswith("-USD") else "equity"
    v = _run("regime.state", _prices(ticker), kind=kind, asset=ticker, on=on).value
    assert abs(v["plus_di"] - plus) <= tol and abs(v["minus_di"] - minus) <= tol
    assert v["di_direction"] == direction


# ------------------------------------------------------------------------------------------------ A2 MFI

def test_mfi_rules():
    f = _frame(60)
    tp = (f["high"] + f["low"] + f["close"]) / 3
    flow, ch = tp * f["volume"], tp.diff()
    up, down = flow.where(ch > 0, 0).iloc[-14:].sum(), flow.where(ch < 0, 0).iloc[-14:].sum()
    r = _run("volume.mfi", f)
    assert r.value["mfi"] == pytest.approx(100 - 100 / (1 + up / down), abs=0.01)
    rising = f.copy()
    rising["high"] = rising["low"] = rising["close"] = np.linspace(100, 160, len(f))
    assert ta_core.mfi(rising, 14).iloc[-1] == 100.0               # nothing fell
    still = f.copy()
    still["high"] = still["low"] = still["close"] = 100.0
    assert np.isnan(ta_core.mfi(still, 14).iloc[-1])               # nothing moved: Unknown


def test_mfi_unknown_without_volume_and_on_commodities():
    f = _frame(60)
    f.iloc[-3, f.columns.get_loc("volume")] = 0.0
    assert _run("volume.mfi", f).status != "ok"
    assert _run("volume.mfi", _frame(60), kind="equity", asset="GC=F").status != "ok"


@needs_prices
@pytest.mark.parametrize("ticker,on,mfi,zone", [
    ("BTC-USD", "2022-06-17", 12.0, "oversold"), ("BTC-USD", "2021-10-15", 92.1, "overbought"),
    ("NVDA", "2018-12-24", 11.5, "oversold")])
def test_mfi_must_pass(ticker, on, mfi, zone):
    kind = "crypto" if ticker.endswith("-USD") else "equity"
    v = _run("volume.mfi", _prices(ticker), kind=kind, asset=ticker, on=on).value
    assert abs(v["mfi"] - mfi) <= 1.0 and v["zone"] == zone


# ------------------------------------------------------------------------------------------------ A3 patterns

def _candles(rows):
    idx = pd.date_range(end="2024-06-03", periods=len(rows), freq="D", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx).assign(volume=1000.0)


def test_engulfing_needs_a_bigger_body_than_usual():
    base = [[100, 101.2, 98.8, 100.5], [100.5, 101.7, 99.3, 100]] * 20        # bodies of 0.5
    engulf = _candles(base + [[100, 100.2, 98.8, 99], [98.8, 101, 98.7, 100.5]])
    f = sl.signals_candles.pattern_flags(engulf)
    assert bool(f["engulf_up"].iloc[-1]) and f["ratio"].iloc[-1] > 1
    small = _candles(base + [[100, 100.2, 99.6, 99.8], [99.7, 100.3, 99.6, 100.1]])   # 0.4 body: below average
    g = sl.signals_candles.pattern_flags(small)
    assert not bool(g["engulf_up"].iloc[-1])


def test_pin_bar_needs_a_long_wick_and_a_wide_candle():
    base = [[100, 101, 99, 100.2], [100.2, 101.2, 99.2, 100]] * 20
    f = sl.signals_candles.pattern_flags(_candles(base + [[100, 100.5, 95, 100.3]]))
    assert bool(f["pin_up"].iloc[-1]) and not bool(f["pin_down"].iloc[-1])
    g = sl.signals_candles.pattern_flags(_candles(base + [[100, 100.2, 99.4, 100.1]]))    # narrow: no pin
    assert not bool(g["pin_up"].iloc[-1])


def test_candle_pattern_fields_and_commodities():
    v = _run("candle.shape", _frame(200)).value
    assert v["engulfing"] in ("up", "down", "none") and v["pin_bar"] in ("up", "down", "none")
    for k in ("engulfing_up_ago", "engulfing_down_ago", "pin_up_ago", "pin_down_ago"):
        assert v[k] is None or 0 <= v[k] < 20
    c = _run("candle.shape", _frame(200), kind="equity", asset="GC=F").value          # contracts are joined now (28 Dec 2026)
    assert c["engulfing"] == v["engulfing"] and c["colour"] in ("green", "red", "flat")


@needs_prices
@pytest.mark.parametrize("on,field,expected", [
    ("2020-04-02", "engulfing", "up"), ("2020-05-05", "engulfing", "down"),
    ("2020-03-30", "engulfing", "none"),                       # engulfing shape, body only 0.89 of the average
    ("2021-03-19", "pin_bar", "up"), ("2021-11-26", "pin_bar", "up"), ("2020-03-12", "pin_bar", "down")])
def test_candle_must_pass(on, field, expected):
    assert _run("candle.shape", _prices("JPM"), kind="equity", asset="JPM", on=on).value[field] == expected


# ------------------------------------------------------------------------------------------------ B1 12-month momentum

def test_momentum_uses_calendar_dates_and_skip():
    from signal_library import signals_trend as st
    idx = pd.date_range("2022-01-01", "2023-06-30", freq="D")
    close = pd.Series(np.linspace(100, 200, len(idx)), index=idx)
    m = st.momentum(close, 0)
    start = close[close.index <= pd.Timestamp("2022-06-30")].iloc[-1]
    assert m["return_pct"] == pytest.approx((200 / start - 1) * 100)
    m1 = st.momentum(close, 1)
    assert m1["to"] == pd.Timestamp("2023-05-30") and m1["return_pct"] < m["return_pct"]
    assert st.momentum(close.iloc[-300:], 0) is None                    # under 12 months


def test_month_end_rule_ignores_a_month_in_progress():
    idx = pd.bdate_range("2023-01-02", "2023-11-15")
    ends = ta_core.month_end_closes(pd.Series(range(len(idx)), index=idx, dtype=float), crypto=False)
    assert ends.index[-1] == pd.Timestamp("2023-10-31")
    full = pd.bdate_range("2023-01-02", "2023-11-30")
    assert ta_core.month_end_closes(pd.Series(range(len(full)), index=full, dtype=float), False).index[-1] == \
        pd.Timestamp("2023-11-30")
    cal = pd.date_range("2023-01-01", "2023-11-30")
    assert ta_core.month_end_closes(pd.Series(range(len(cal)), index=cal, dtype=float), True).index[-1] == \
        pd.Timestamp("2023-11-30")


def _joined(monkeypatch, errors=(), clean="2000-01-01"):
    import futures_rolls

    monkeypatch.setattr(futures_rolls, "FIXED", {"GC=F": {"contract": "GCG27.CMX", "clean_from": clean, "errors": list(errors), "legs": []}})


def test_momentum_on_commodities_is_as_sure_as_the_joins(monkeypatch):
    f = _frame(600)
    before = f"{f.index[-10]:%Y-%m-%d}"
    assert _run("momentum.twelve_month", f, kind="equity", asset="GC=F").status != "ok"       # the joined history can't be read
    _joined(monkeypatch)
    v = _run("momentum.twelve_month", f, kind="equity", asset="GC=F").value
    assert v["direction"] in ("up", "down") and isinstance(v["month_end_above_10m_average"], bool)
    _joined(monkeypatch, [[before, 5.0]])                                                       # joined, but only roughly
    got = _run("momentum.twelve_month", f, kind="equity", asset="GC=F")
    assert got.value["direction"] is None and got.value["return_pct"] is None and got.evidence["return_pct"] == v["return_pct"] and got.notes
    _joined(monkeypatch, clean=before)                                                          # measured only from ten days ago
    assert _run("momentum.twelve_month", f, kind="equity", asset="GC=F").status != "ok"


def test_breakouts_on_commodities_are_as_sure_as_the_joins(monkeypatch):
    f = _frame(400)
    _joined(monkeypatch)
    assert _run("breakout.channel", f, kind="equity", asset="GC=F").value == _run("breakout.channel", f).value
    _joined(monkeypatch, [[f"{f.index[-2]:%Y-%m-%d}", 5.0]])
    assert _run("breakout.channel", f, kind="equity", asset="GC=F").status != "ok"


def test_an_older_high_before_a_rough_join_is_not_forgotten(monkeypatch):
    """The top is after the join and exact; an older high just below it could really have been above today's close."""
    days = pd.bdate_range("2024-01-01", periods=300)
    close = np.full(300, 90.0); close[285] = 99.0; close[290] = 99.5; close[-1] = 100.5
    f = pd.DataFrame({"open": close, "high": close + 0.2, "low": close - 0.2, "close": close, "volume": 1.0}, index=days)
    _joined(monkeypatch, [[f"{days[288]:%Y-%m-%d}", 0.02]])
    assert _run("breakout.channel", f, kind="equity", asset="GC=F").status != "ok"
    _joined(monkeypatch, [[f"{days[288]:%Y-%m-%d}", 0.001]])
    v = _run("breakout.channel", f, kind="equity", asset="GC=F").value
    assert v["breakout_today"] == "up"


def test_later_joins_do_not_blur_the_past():
    import futures_rolls as r

    r.FIXED = {"GC=F": {"clean_from": "2016-01-01", "errors": [["2017-06-01", 0.03], ["2024-06-03", 0.4]]}}
    try:
        assert r.error_since("GC=F", "2017-01-02", "2018-01-02") == pytest.approx(0.03) and r.error_since("GC=F", "2017-01-02") > 0.4
        assert list(r.errors_since("GC=F", pd.DatetimeIndex(["2015-06-01", "2018-01-02"]), "2020-01-01")) == [float("inf"), 0.0]
    finally:
        r.FIXED = None


def test_momentum_unknown_on_short_history():
    assert _run("momentum.twelve_month", _frame(250)).status != "ok"
    v = _run("momentum.twelve_month", _frame(600)).value
    assert v["direction"] in ("up", "down", "flat") and isinstance(v["month_end_above_10m_average"], bool)


@needs_prices
@pytest.mark.parametrize("ticker,on,ret,mv,k", [
    ("BTC-USD", "2018-12-15", -81.7, -1.99, 365), ("BTC-USD", "2021-04-14", 822.3, 3.38, 365),
    ("NVDA", "2022-11-21", -62.2, -1.61, 231), ("NVDA", "2023-10-20", 246.6, 2.44, 229)])
def test_momentum_must_pass(ticker, on, ret, mv, k):
    """Default skip ("auto"): 0 for crypto, 1 month for shares."""
    kind = "crypto" if ticker.endswith("-USD") else "equity"
    r = _run("momentum.twelve_month", _prices(ticker), kind=kind, asset=ticker, on=on)
    v = r.value
    assert abs(v["return_pct"] - ret) <= 1.0 and abs(v["move_in_volatility"] - mv) <= 0.05
    assert v["direction"] == ("up" if ret > 0 else "down") and r.evidence["daily_returns"] == k
    assert r.evidence["skip_months"] == (0 if kind == "crypto" else 1)


@needs_prices
@pytest.mark.parametrize("on,above,month_end,gap", [
    ("2022-05-10", False, "2022-04-29", -24.3), ("2022-04-10", True, "2022-03-31", 10.8),
    ("2023-02-10", True, "2023-01-31", 20.4), ("2023-01-10", False, "2022-12-30", -14.0)])
def test_faber_must_pass(on, above, month_end, gap):
    r = _run("momentum.twelve_month", _prices("NVDA"), kind="equity", asset="NVDA", on=on)
    assert r.value["month_end_above_10m_average"] is above and r.value["month_end"] == month_end
    assert abs(r.evidence["month_end_gap_pct"] - gap) <= 0.1


# ------------------------------------------------------------------------------------------------ B2 breakouts

def test_breakout_channel_excludes_the_judged_candle():
    from signal_library import signals_trend as st
    rows = [[100, 101, 99, 100]] * 30 + [[100, 103, 100, 102.5]]
    f = st.breakout_flags(_candles(rows), 20)
    assert f["high"].iloc[-1] == 101 and bool(f["up"].iloc[-1]) and bool(f["first_up"].iloc[-1])
    again = st.breakout_flags(_candles(rows + [[102.5, 104, 102, 103.5]]), 20)
    assert bool(again["up"].iloc[-1]) and not bool(again["first_up"].iloc[-1])      # a run counts once


def test_breakout_fields():
    v = _run("breakout.channel", _frame(400)).value
    assert v["breakout_today"] in ("up", "down", "none") and v["last_breakout"] in ("up", "down", "none")
    assert v["to_high_pct"] >= -100 and v["from_52w_high_pct"] <= 0
    short = _run("breakout.channel", _frame(100)).value
    assert short["last_breakout"] in ("up", "down", None) and short["first_break_up_ago"] is None   # never "none"
    assert _run("breakout.channel", _frame(400), length=55).value["breakout_today"] in ("up", "down", "none")


@needs_prices
@pytest.mark.parametrize("ticker,on,state,margin", [
    ("BTC-USD", "2020-03-12", "down", 35.0), ("NVDA", "2020-03-12", "down", 9.2), ("NVDA", "2022-01-19", "down", 2.3),
    ("BTC-USD", "2020-01-06", "up", 1.5), ("NVDA", "2020-01-09", "up", 0.4)])
def test_breakout_must_pass(ticker, on, state, margin):
    """margin: how far the close was beyond the channel edge, in % of that edge."""
    kind = "crypto" if ticker.endswith("-USD") else "equity"
    r = _run("breakout.channel", _prices(ticker), kind=kind, asset=ticker, on=on)
    v, e = r.value, r.evidence
    assert v["breakout_today"] == state and v["last_breakout"] == state
    close = e["channel_low"] / (1 + v["to_low_pct"] / 100)
    edge = e["channel_high"] if state == "up" else e["channel_low"]
    assert abs(abs(close / edge - 1) * 100 - margin) <= 0.1


# ------------------------------------------------------------------------------------------------ B3 relative strength

def test_relative_strength_ratio_on_shared_dates():
    from signal_library import signals_trend as st
    idx = pd.date_range("2022-01-01", "2023-12-31", freq="D")
    a = pd.Series(np.linspace(100, 300, len(idx)), index=idx)
    b = pd.Series(100.0, index=idx[::2])                         # the benchmark misses every other day
    rs = st.relative_strength(a, b)
    ratio = (a / b).dropna()                                     # shared dates only
    judged = ratio.index[-1]
    then = ratio[ratio.index <= judged - pd.DateOffset(months=12)]
    assert rs["date"] == judged and judged in b.index
    assert rs["change_12m"] == pytest.approx((ratio.iloc[-1] / then.iloc[-1] - 1) * 100)
    assert rs["above_200_average"] is True


def test_relative_strength_needs_a_benchmark_and_skips_itself():
    f = _frame(500)
    bench = _frame(500, seed=9)
    v = _run("strength.relative", f, others={"bitcoin": bench}).value         # the app names coins by CoinGecko id
    assert v["change_6m"] is not None and isinstance(v["above_200_average"], bool)
    assert _run("strength.relative", f, asset="ETH-USD", others={"BTC-USD": bench}).status == "ok"   # research names
    for me in ("bitcoin", "BTC-USD"):
        assert _run("strength.relative", f, asset=me, others={"bitcoin": bench, "BTC-USD": bench}).status != "ok"
    assert _run("strength.relative", f, kind="equity", asset="SPY", others={"SPY": bench}).status != "ok"
    assert _run("strength.relative", f, kind="equity", asset="EURUSD=X", others={"SPY": bench}).status != "ok"
    assert _run("strength.relative", f, kind="equity", asset="AAPL", others={"SPY": bench}).status == "ok"


def test_relative_strength_unknown_when_the_benchmark_is_late():
    f = _frame(500)
    late = _frame(500, seed=9).iloc[:-2]                                       # the benchmark misses the last 2 days
    assert _run("strength.relative", f, others={"bitcoin": late}).status != "ok"
    abroad = _run("strength.relative", f, kind="equity", asset="7203.T", others={"SPY": late})
    assert abroad.status == "ok" and abroad.evidence["ratio_date"] == str(late.index[-1].date())
    assert abroad.observed_at.startswith(str(late.index[-1].date()))         # labelled with the day it is about
    assert abroad.available_at >= late.index[-1].isoformat()[:10] + "T20"       # once New York has closed too


BENCH = Path(os.environ.get("PHASE5_BENCH", "/nonexistent"))     # SPY and NVDA unadjusted, cut at 29 Oct 2024


@pytest.mark.skipif(not BENCH.is_dir(), reason="PHASE5_BENCH (unadjusted SPY and NVDA) not set")
@pytest.mark.parametrize("on,change_12m,above", [("2023-10-20", 194.5, True), ("2022-10-14", -36.1, False)])
def test_relative_strength_shares_must_pass(on, change_12m, above):
    """Both sides in the app's convention (splits adjusted, dividends left out), fetched on 15 Dec 2026."""
    global PRICES
    keep, PRICES = PRICES, BENCH
    try:
        nvda, spy = _prices("NVDA"), _prices("SPY")
    finally:
        PRICES = keep
    v = _run("strength.relative", nvda, kind="equity", asset="NVDA", on=on, others={"SPY": spy}).value
    assert abs(v["change_12m"] - change_12m) <= 1.0 and v["above_200_average"] is above


@needs_prices
@pytest.mark.parametrize("on,change_6m", [("2021-05-12", 171.9), ("2019-09-01", -50.2)])
def test_relative_strength_must_pass(on, change_6m):
    v = _run("strength.relative", _prices("ETH-USD"), asset="ETH-USD", on=on,
             others={"BTC-USD": _prices("BTC-USD")}).value
    assert abs(v["change_6m"] - change_6m) <= 1.0


def test_month_end_change_by_calendar_month():
    """v2: the 12-month change at the month-end close, by calendar month, Unknown when that month is missing."""
    from signal_library import signals_trend as st
    idx = pd.date_range("2022-01-01", "2023-06-30", freq="D")
    close = pd.Series(np.linspace(100, 200, len(idx)), index=idx)
    me = st.month_end_change(close, True)
    assert abs(me - (200 / close[pd.Timestamp("2022-06-30")] - 1) * 100) < 1e-9
    gap = close[(close.index < "2022-06-01") | (close.index > "2022-06-30")]
    assert st.month_end_change(gap, True) is None


def test_month_end_fields_ignore_skip():
    v1 = _run("momentum.twelve_month", _frame(600), skip="1").value
    v0 = _run("momentum.twelve_month", _frame(600), skip="0").value
    assert v1["month_end_return_pct"] == v0["month_end_return_pct"] and v1["month_end_direction"] in ("up", "down", "flat")
