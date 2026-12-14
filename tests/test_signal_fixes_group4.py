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


def _run(signal_id, frame, *, change=None, **params):
    import scoring
    full = scoring.calculate_indicators(frame)
    if change:
        change(full)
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
    assert set(r.value) == {"state", "change_pending", "adx", "adx_change_5", "candles_in_state", "straightness",
                            "plus_di", "minus_di", "di_direction"}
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


# ----------------------------------------------------------------------------------------------- batch B

def test_one_stochastic_matches_the_old_pandas_ta_and_reads_ohlc4_as_a_setting():
    import pandas_ta as ta
    import ta_core
    f = _frame()
    pd.testing.assert_series_equal(ta_core.stochastic(f)["k"], ta.stoch(f.high, f.low, f.close, k=14, d=3).iloc[:, 0],
                                   check_names=False, atol=1e-9)
    close, ohlc4 = _run("stochastic.level", f).value, _run("stochastic.level", f, price="ohlc4").value
    assert close["k"] != ohlc4["k"] and close["zone"] in ("overbought", "oversold", "neutral")
    for v in (close, ohlc4):
        assert 0 <= v["cross_up_ago"] <= 50 and 0 <= v["turned_up_from_oversold_ago"] <= 50
    with pytest.raises(KeyError):
        sl.REGISTRY.get("osc.stoch_ohlc4", 1)


def test_one_macd_carries_both_parts_and_its_crosses():
    import signals_v2 as v2
    import scoring
    f = _frame()
    v = _run("macd.level", f).value
    full = scoring.calculate_indicators(f)
    row = full.iloc[-1]
    assert v["line_score"] == v2.component_macd(row, full)[0]
    assert v["histogram_score"] == v2.component_macd_acceleration(row, full)[0]
    assert v["cross"] in ("up", "down", "none") and v["zero_cross"] in ("up", "down", "none")
    assert 0 <= v["cross_up_ago"] <= 50 and isinstance(v["histogram_rising"], bool)
    with pytest.raises(KeyError):
        sl.REGISTRY.get("macd.acceleration", 1)


def test_volume_backed_candle_answers_only_its_score():
    r = _run("volume.heavy_candle", _frame())
    assert set(r.value) == {"standard_score"} and set(r.evidence["explanation"]) == {
        "volume_ratio", "signed_body_share", "heaviness"}


def test_published_soundings_names_still_open_as_sets():
    import soundings
    assert soundings.condition_lines("Heavy candle 0.5 or more") == ("volume.relative", "", [("gte", "1.5")])
    assert soundings.condition_lines("Stochastic (OHLC4): overbought") == (
        "stochastic.level:ohlc4", "zone", [("is", "overbought")])
    m = soundings.set_model(["Stochastic (OHLC4): overbought"], "n", "p")
    assert m["standalone"][0]["params"] == {"price": "ohlc4"}


def test_a_new_group_scores_the_macd_line():
    import lattice_editor as le
    assert le._score_transform("macd.level@1")["field"] == "line_score"


def test_moving_averages_50_200_answers_only_its_score():
    r = _run("ma.position", _frame())
    assert set(r.value) == {"standard_score"} and "vs_sma_50_pct" in r.evidence["explanation"]


def test_price_change_n_candles():
    import signals_v2 as v2
    import scoring
    f = _frame()
    seven = _run("price.change", f).value
    full = scoring.calculate_indicators(f)
    assert seven["standard_score"] == v2.component_momentum(full.iloc[-1], full)[0]
    one = _run("price.change", f, candles=1).value
    assert one["change_pct"] == pytest.approx((f.close.iloc[-1] / f.close.iloc[-2] - 1) * 100, abs=1e-5)
    with pytest.raises(KeyError):
        sl.REGISTRY.get("move.seven_day", 1)


def test_one_divergence_with_the_oscillator_as_a_setting():
    for osc in ("rsi", "macd_histogram", "macd_line", "wavetrend"):
        assert _run("ta.divergence", _frame(), oscillator=osc).status == "ok", osc
    for gone in ("ta.divergence.rsi", "ta.divergence.macd", "divergence.mtf"):
        with pytest.raises(KeyError):
            sl.REGISTRY.get(gone, 1)


def test_wavetrend_divergence_needs_80_candles():
    # WaveTrend takes about 30 candles to settle and two swings can be 60 apart (trader review, 13 Dec 2026)
    f = _frame(n=71)                                      # 70 closed candles (the last is forming)
    assert _run("ta.divergence", f, oscillator="rsi").status == "ok"
    assert _run("ta.divergence", f, oscillator="wavetrend").status == "insufficient_data"


def test_no_score_means_not_enough_data():
    def no_atr(full):
        full["atr"] = float("nan")
    assert _run("price.change", _frame(), change=no_atr, candles=1).status == "insufficient_data"
    assert _run("ma.position", _frame(), change=no_atr).status == "insufficient_data"


def test_plain_names_for_the_divergence_and_price_change_settings():
    import lattice_editor as le
    assert le.display_name({"id": "ta.divergence", "params": {"oscillator": "macd_histogram"}}) == \
        "Divergence (MACD histogram)"
    assert le.display_name({"id": "price.change", "params": {"candles": 1}}) == "Price change (1 candle)"
    assert le.display_name({"id": "price.change", "params": {}}) == "Price change (7 candles)"
    import funnel_templates as ft
    names = [ft.divergence_group("long", 1)["snapshot"]["name"], ft.divergence_group("short", 2, "intraday")["snapshot"]["name"]]
    assert names == ["Bullish WaveTrend divergence on any of the daily to 1-hour timeframes",
                     "Bearish WaveTrend divergence on 2+ of the 4-hour to 15-minute timeframes"]


def test_in_the_last_n_candles_never_reaches_past_the_lookback():
    import signal_groups as sg
    import lattice_editor as le
    import lattice_sets

    def body(rule, params=None):
        return {"schema": "angstrom.set/1", "name": "t", "lineage_version": 3, "score": None, "market_context": [],
                "groups": [], "standalone": [{"key": "w", "label": "WaveTrend", "role": "condition",
                                              "ref": {"id": "osc.wavetrend", "version": 1, "timeframe": "1D",
                                                      "params": params or {}}}],
                "decision": {"version": 1, "rule": {"member": "w", "field": "turned_up_from_oversold_ago", **rule}}}
    ok = [{"lte": 49}, {"gte": 50}, {"between": [0, 49]}, {"eq": 0}]
    bad = [{"lte": 50}, {"gte": 51}, {"between": [0, 50]}, {"eq": 50}]
    assert all(sg.validate_set(body(r)) == [] for r in ok)
    assert all(any("looks back 50 candles" in e for e in sg.validate_set(body(r))) for r in bad)
    assert sg.validate_set(body({"lte": 79}, {"lookback": "80"})) == []          # a lookback typed as text
    member = {"key": "w", "id": "osc.wavetrend", "version": 1, "timeframe": "1D", "role": "condition", "params": {}}
    assert le.recency_limit(member) == 50
    t = [x for x in lattice_sets.targets({"standalone": [member], "groups": []}, {}) if x["type"] == le.RECENCY]
    assert t and all(x["max"] == 50 for x in t)


def test_company_and_driver_scores_reach_a_group_as_score_over_100():
    import lattice_editor as le
    from signal_groups import transforms
    t = le._score_transform("insights.analyst_momentum@1")
    assert t["field"] == "score" and (t["low"], t["high"]) == (-100, 100)
    assert transforms.apply(t, {"score": 40})[0] == pytest.approx(0.4)
    assert transforms.apply(t, {"score": -100})[0] == pytest.approx(-1)


def test_soundings_presets_and_old_names():
    import soundings
    assert soundings.preset_params("ma.pair", "golden") == {"kind": "SMA", "fast": 50, "slow": 200}
    assert soundings.condition_lines("Golden cross in the last 5 candles") == ("ma.pair:golden", "cross_up_ago",
                                                                              [("within", "5")])
    assert soundings.condition_lines("Sonar long cross in the last 3 candles")[0] == "ma.pair:ema_11_34"
    assert soundings.condition_lines("Stoch RSI: both low") == ("osc.stoch_rsi", "zone", [("is", "oversold")])
    assert soundings.condition_lines("Candle pressure: out") == ("flow.money", "direction", [("is", "down")])


def test_structure_distances_and_two_averages_with_too_little_history():
    r = _run("structure.swings", _frame())
    v = r.value
    assert v["below_last_high_pct"] == pytest.approx((v["last_swing_high"] - v["close"]) / v["last_swing_high"] * 100,
                                                     abs=1e-5)
    assert v["above_last_low_pct"] == pytest.approx((v["close"] - v["last_swing_low"]) / v["last_swing_low"] * 100,
                                                    abs=1e-5)
    short = _run("ma.pair", _frame(n=230), kind="SMA", fast=50, slow=200)   # 229 closed: too few to search 50 back
    assert short.status == "ok" and short.value["cross_up_ago"] is None and short.value["cross"] in ("up", "down", "none")
    full = _run("ma.pair", _frame(n=320), kind="SMA", fast=50, slow=200)
    assert full.value["cross_up_ago"] is not None and 0 <= full.value["cross_up_ago"] <= 50


def test_wavetrend_cross_on_nearly_level_lines_uses_the_raw_values():
    # 13 Dec 2026: the cross uses the unrounded wave, as the chart's dots always did (a difference of 2e-7 counts)
    from signal_library.signals_oscillators import wave_turns
    wt2 = pd.Series([-60.0, -60.0, -59.0])
    wt1 = pd.Series([-61.0, -60.0 + 2e-7, -58.0])         # above by 2e-7 on the middle candle: the cross is there
    t = wave_turns(wt1, wt2, 53, -53)
    assert t["cross_up"].tolist() == [False, True, False]


def test_divergence_answers_a_member_can_use():
    # QA, 13 Dec 2026: members can write "a bullish divergence in the last N candles" with the one Divergence signal
    import lattice_editor as le
    r = _run("ta.divergence", _frame(), oscillator="wavetrend")
    v = r.value
    standing = [e for e in v["events"] if e["status"] == "confirmed"]
    assert set(k for k in v if k.endswith("_ago")) == {"bullish_ago", "bearish_ago", "regular_bullish_ago",
                                                       "hidden_bullish_ago", "regular_bearish_ago", "hidden_bearish_ago"}
    assert v["bullish_ago"] == min(v["regular_bullish_ago"], v["hidden_bullish_ago"])
    if not any(e["type"].endswith("bearish") for e in standing):
        assert v["bearish_ago"] == 150                                   # none standing reads the lookback
    ops = {o["field"] for o in {s["id"]: s for s in le.catalogue()}["ta.divergence"]["operands"]}
    assert {"bullish_ago", "bearish_ago"} <= ops
