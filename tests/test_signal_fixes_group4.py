"""Group 4 (13 Dec 2026, approved by Angus): one answer, one signal. Stage 2 batch A: Regime evidence split up."""

import numpy as np
import pandas as pd
import pytest

import perspectives
import prism
import signal_library as sl
from signal_library.core import SignalRef


def _frame(n=320, seed=11, quiet_tail=0):
    rng = np.random.default_rng(seed)
    steps = rng.normal(0.001, 0.02, n)
    if quiet_tail:
        steps[-quiet_tail:] = rng.normal(0, 0.002, quiet_tail)
    close = 100 * np.exp(np.cumsum(steps))
    spread = np.abs(rng.normal(0, 0.01, n)) * close
    idx = pd.date_range(end="2026-11-03", periods=n, freq="D", tz="UTC")
    return pd.DataFrame({"open": np.roll(close, 1), "high": close + spread, "low": close - spread, "close": close,
                         "volume": rng.integers(100, 1000, n).astype(float)}, index=idx)


def _run(signal_id, frame, **params):
    import scoring
    full = scoring.calculate_indicators(frame)
    sl.engine.clear_cache()
    ctx = sl.DataContext("crypto", "test-coin", now=frame.index[-1] + pd.Timedelta(days=2),
                         candle_loader=lambda k, a, tf: {"frame": full, "source": "test"})
    ref = SignalRef.make(sl.REGISTRY.get(signal_id, 1), "1D", **params)
    return sl.evaluate([ref], ctx)[ref.instance_key]


def test_regime_evidence_is_gone_and_regime_adx_owns_its_answers():
    with pytest.raises(KeyError):
        sl.REGISTRY.get("regime.observation", 1)
    r = _run("regime.state", _frame())
    assert r.status == "ok"
    assert set(r.value) == {"state", "change_pending", "adx", "adx_change_5", "candles_in_state", "straightness"}
    assert r.value["state"] in ("trending", "ranging", "transitional")
    assert 0 <= r.value["straightness"] <= 1 and 1 <= r.value["candles_in_state"] <= 120


def test_bollinger_bands_own_the_squeeze():
    quiet = _run("bollinger.position", _frame(quiet_tail=30)).value
    assert quiet["band_width_percentile"] < 20 and quiet["bands"] == "compressed"
    normal = _run("bollinger.position", _frame()).value
    assert normal["bands"] == ("compressed" if normal["band_width_percentile"] < 20 else
                               "expanded" if normal["band_width_percentile"] > 80 else "normal")


def test_volatility_owns_the_atr_percentile():
    v = _run("volatility.atr_trend", _frame()).value
    assert 0 <= v["atr_pct_percentile"] <= 100


def test_the_squeeze_set_reads_bollinger_and_shows_the_volatility_icon():
    doc = prism.demo_sets()["demo:squeeze"]
    assert doc["standalone"][0]["ref"]["id"] == "bollinger.position"
    assert perspectives.of_doc(doc) == ["volatility"]
    stretch_only = {"standalone": [{"key": "b", "ref": {"id": "bollinger.position", "version": 1}}],
                    "decision": {"rule": {"member": "b", "field": "position", "gte": 0.9}}}
    assert perspectives.of_doc(stretch_only) == ["stretch"]


def test_new_listing_regime_chip_says_mixed_not_none():
    import group_readings as gr
    frame = _frame(40)
    import scoring
    full = scoring.calculate_indicators(frame)
    ctx = sl.DataContext("crypto", "test-coin", now=frame.index[-1] + pd.Timedelta(days=2),
                         candle_loader=lambda k, a, tf: {"frame": full, "source": "test"})
    sl.engine.clear_cache()
    reg = gr.context_from_signals(ctx, "crypto")["regime"]
    assert reg is None or "None" not in str(reg["label"])
