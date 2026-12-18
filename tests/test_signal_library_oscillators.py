"""Oscillators in the Market Cipher style (signal_library/signals_oscillators.py), checked against the published
WaveTrend / VuManChu Cipher B formulas written out independently here."""

import pytest
import numpy as np
import pandas as pd

from signal_library import DataContext, SignalRef, REGISTRY, engine, evaluate
from signal_library.core import INSUFFICIENT, OK


def _frame(close, freq="1D", open_=None, spread=0.01):
    close = np.asarray(close, float)
    n = len(close)
    df = pd.DataFrame({"open": open_ if open_ is not None else np.r_[close[0], close[:-1]],
                       "high": close * (1 + spread), "low": close * (1 - spread), "close": close,
                       "volume": np.full(n, 100.0)},
                      index=pd.date_range("2023-01-01", periods=n, freq=freq, tz="UTC"))
    df["forming"] = False
    df.iloc[-1, df.columns.get_loc("forming")] = True            # the newest candle is still forming
    return df


def _run(signal_id, frame, tf="1D", frames=None, **params):
    engine.clear_cache()
    loader = (lambda kind, asset, t: {"frame": frames[t], "session": None, "source": "t"}) if frames else \
        (lambda *a: {"frame": frame, "session": None, "source": "t"})
    ctx = DataContext("crypto", "bitcoin", candle_loader=loader)
    ref = SignalRef.make(REGISTRY.get(signal_id, 1), tf, **params)
    return evaluate([ref], ctx)[ref.instance_key]


def _walk(n=500, seed=4):
    rng = np.random.default_rng(seed)
    return 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))


def test_wavetrend_matches_the_published_formula():
    f = _frame(_walk())
    r = _run("osc.wavetrend", f)
    assert r.status == OK
    c = f.iloc[:-1]
    ap = (c["high"] + c["low"] + c["close"]) / 3
    esa = ap.ewm(span=9, adjust=False).mean()
    d = (ap - esa).abs().ewm(span=9, adjust=False).mean()
    wt1 = ((ap - esa) / (0.015 * d)).ewm(span=12, adjust=False).mean()
    wt2 = wt1.rolling(3).mean()
    assert abs(r.value["wt1"] - wt1.iloc[-1]) < 1e-3 and abs(r.value["wt2"] - wt2.iloc[-1]) < 1e-3
    assert r.value["zone"] in ("overbought", "oversold", "neutral")


def test_wavetrend_turn_up_from_oversold():
    close = np.r_[np.linspace(200, 100, 120) * (1 + 0.004 * np.sin(np.arange(120))), [100.5, 102, 104], 0]   # a long fall, then a bounce
    r = _run("osc.wavetrend", _frame(close))
    found = False
    for cut in range(len(close) - 6, len(close)):
        res = _run("osc.wavetrend", _frame(np.r_[close[:cut], 0]))
        if res.status == OK and res.value["turned_up_from_oversold_ago"] == 0:     # on the last closed candle
            found = True
            assert res.value["zone"] == "oversold" and res.value["cross"] == "up"
    assert found and r.status == OK


def test_money_flow_in_and_out():
    up_close = np.linspace(100, 130, 200)
    rising = _run("flow.money", _frame(np.r_[up_close, 0], open_=np.r_[up_close * 0.995, 0]))
    assert rising.status == OK and rising.value["direction"] == "up" and rising.value["value"] > 0
    falling = _run("flow.money", _frame(np.r_[up_close, 0], open_=np.r_[up_close * 1.005, 0]))
    assert falling.value["direction"] == "down"


def test_stochastic_on_ohlc4():
    f = _frame(_walk(200))
    r = _run("stochastic.level", f, price="ohlc4")      # the one Stochastic, price set to OHLC4 (13 Dec 2026)
    c = f.iloc[:-1]
    src = (c["open"] + c["high"] + c["low"] + c["close"]) / 4
    raw = 100 * (src - c["low"].rolling(14).min()) / (c["high"].rolling(14).max() - c["low"].rolling(14).min())
    k = raw.rolling(3).mean()
    assert abs(r.value["k"] - k.iloc[-1]) < 0.01 and abs(r.value["d"] - k.rolling(3).mean().iloc[-1]) < 0.01


def test_divergence_reads_wavetrend_as_a_setting_and_across_timeframes_is_a_group():
    # 13 Dec 2026 (group 4): one Divergence signal; several timeframes at once is a Group of it
    import funnel_templates as ft
    import signal_groups as sg
    r = _run("ta.divergence", _frame(_walk(400, seed=9)), oscillator="wavetrend")
    assert r.status == OK and r.evidence["oscillator"] == "WaveTrend (WT2)"
    group = ft.wavetrend_group("long")["snapshot"]
    assert [m["ref"]["timeframe"] for m in group["members"]] == ["1D", "12h", "4h", "1h"]
    assert all(m["ref"]["id"] == "ta.divergence" and m["ref"]["params"]["oscillator"] == "wavetrend"
               for m in group["members"])
    assert sg.validate_group(group) == []


def test_not_enough_history_says_so():
    assert _run("osc.wavetrend", _frame(_walk(30))).status == INSUFFICIENT


def test_every_new_signal_is_offered_with_its_settings():
    import lattice_editor as le

    by_id = {s["id"]: s for s in le.catalogue()}
    for sid in ("osc.wavetrend", "flow.money", "stochastic.level", "ta.divergence"):
        assert sid in by_id and by_id[sid]["params"], sid


def _expected_label(per_tf: dict) -> str:
    """Three-valued labels, checked in order: 2+ timeframes, 1 timeframe, None. A timeframe that can't be read is
    unknown, so a label is Unknown unless the readable ones settle it."""
    yes = sum(v is True for v in per_tf.values())
    unknown = sum(v is None for v in per_tf.values())
    if yes >= 2:
        return "two_plus"
    if yes + unknown >= 2:
        return "unknown"
    if yes == 1:
        return "one"
    return "unknown" if unknown else "none"


@pytest.mark.parametrize("missing", [(), ("12h",), ("12h", "4h")])
@pytest.mark.parametrize("direction", ["long", "short"])
def test_wavetrend_group_counts_timeframes_and_an_unreadable_one_is_unknown(missing, direction):
    """18 Dec 2026: the merged WaveTrend divergence Group, evaluated. Each timeframe counts when the Divergence signal
    (WaveTrend) on it has a confirmed, still-standing divergence of the right kind in its window (5 daily, 10 shorter
    candles); a timeframe that cannot be read is unknown."""
    import funnel_templates as ft
    import signal_groups as sg
    from signal_library import REGISTRY, SignalRef, evaluate
    from tests.test_signal_library_ta import _frame as ta_frame
    from signal_library.context import DataContext

    frames = {tf: ta_frame(f, seed=s) for tf, f, s in (("1D", "1D", 3), ("12h", "12h", 5), ("4h", "4h", 7),
                                                         ("1h", "1h", 11))}

    def ctx():
        def loader(kind, asset, tf):
            return {"error": f"no {tf}"} if tf in missing or tf not in frames else \
                {"frame": frames[tf], "session": None, "source": "test"}
        return DataContext("crypto", "bitcoin", candle_loader=loader)

    body = ft.wavetrend_group(direction)["snapshot"]
    word = "bullish" if direction == "long" else "bearish"
    d = REGISTRY.get("ta.divergence", 1)
    per_tf = {}
    for m in body["members"]:
        ref = SignalRef.make(d, m["ref"]["timeframe"], **m["ref"]["params"])
        r = evaluate([ref], ctx())[ref.instance_key]
        if r.status != OK:
            per_tf[ref.timeframe] = None
        else:   # confirmed and still standing (not broken, not expired after its window)
            per_tf[ref.timeframe] = any(e["type"] in (f"regular_{word}", f"hidden_{word}") and e["status"] == "confirmed"
                                        for e in r.value["events"])
    assert [tf for tf, v in per_tf.items() if v is None] == list(missing)
    got = sg.evaluate_group(body, ctx())
    assert got["outcome"]["id"] == _expected_label(per_tf), (per_tf, got["outcome"])


def test_shares_count_three_timeframes_in_the_wavetrend_group():
    import funnel_templates as ft
    import market_fit
    body = ft.wavetrend_group("long")["snapshot"]
    skipped = [m["ref"]["timeframe"] for m in body["members"]
               if market_fit.member_reason("ta.divergence", m["ref"]["params"], m["ref"]["timeframe"], "equity")]
    assert skipped == ["12h"]
    assert [m["transform"]["within_candles"] for m in body["members"]] == [5, 10, 10, 10]


