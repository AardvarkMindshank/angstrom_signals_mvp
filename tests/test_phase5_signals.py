"""Phase 5 (approved by Angus, 14 Dec 2026): the missing basic signals, part A (no new data): +DI/-DI on Regime (ADX),
the Money Flow Index, and engulfing / pin-bar patterns on the Candle signal. Rules: docs/research/
phase5_rules_brief_2026-12-14.md.

The must-pass cases run on the certification prices (development data only: every frame is cut at 29 Oct 2024 before
anything is read). They need PHASE5_PRICES pointing at that folder and are skipped without it.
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


def _run(signal_id, frame, *, kind="crypto", asset="test-coin", on=None, **params):
    if on is not None:
        frame = frame[frame.index <= pd.Timestamp(on, tz="UTC")]
    full = scoring.calculate_indicators(frame)
    sl.engine.clear_cache()
    ctx = sl.DataContext(kind, asset, now=frame.index[-1] + pd.Timedelta(days=2),
                         candle_loader=lambda k, a, tf: {"frame": full, "source": "test"})
    ref = SignalRef.make(sl.REGISTRY.get(signal_id, 1), "1D", **params)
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
    c = _run("candle.shape", _frame(200), kind="equity", asset="GC=F").value
    assert c["engulfing"] is None and c["colour"] in ("green", "red", "flat")


@needs_prices
@pytest.mark.parametrize("on,field,expected", [
    ("2020-04-02", "engulfing", "up"), ("2020-05-05", "engulfing", "down"),
    ("2020-03-30", "engulfing", "none"),                       # engulfing shape, body only 0.89 of the average
    ("2021-03-19", "pin_bar", "up"), ("2021-11-26", "pin_bar", "up"), ("2020-03-12", "pin_bar", "down")])
def test_candle_must_pass(on, field, expected):
    assert _run("candle.shape", _prices("JPM"), kind="equity", asset="JPM", on=on).value[field] == expected
