"""One copy of each basic indicator (ta_core, signal fixes group 4 stage 1, 13 Dec 2026): TradingView's rules, and
every user calls it. ATR equals the old pandas_ta exactly; RSI and MACD differ from it only in their first ~100
candles (they start as TradingView does), so readings on long histories are unchanged."""

import numpy as np
import pandas as pd
import pandas_ta as ta
import pytest

import ta_core


def _frame(n=400, seed=5):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    spread = np.abs(rng.normal(0, 0.01, n)) * close
    return pd.DataFrame({"open": np.roll(close, 1), "high": close + spread, "low": close - spread, "close": close},
                        index=pd.date_range("2020-01-01", periods=n, freq="D"))


@pytest.mark.parametrize("n", [20, 40, 120, 400])
def test_atr_matches_the_old_pandas_ta_exactly(n):
    df = _frame(n)
    pd.testing.assert_series_equal(ta_core.atr(df, 14), ta.atr(df.high, df.low, df.close, length=14),
                                   check_names=False, atol=1e-9)


def test_rsi_starts_as_tradingview_and_settles_to_the_old_pandas_ta():
    df = _frame(400)
    change = df.close.diff()
    first_rise, first_fall = change.iloc[1:15].clip(lower=0).mean(), (-change.iloc[1:15].clip(upper=0)).mean()
    r = ta_core.rsi(df.close, 14)
    assert np.isnan(r.iloc[13]) and r.iloc[14] == pytest.approx(100 * first_rise / (first_rise + first_fall))
    assert abs(r.iloc[-1] - ta.rsi(df.close, length=14).iloc[-1]) < 1e-6        # the start no longer matters
    assert ta_core.rsi(pd.Series([5.0] * 30), 14).iloc[-1] == 100.0               # no falls: 100, as TradingView
    assert ta_core.rsi(pd.Series(np.arange(30.0, 0, -1)), 14).iloc[-1] == 0.0      # no rises: 0


def test_wilder_handles_repeated_timestamps():
    df = _frame(40)
    df.index = [df.index[0]] * 40
    assert ta_core.atr(df, 14).notna().sum() == 27


def test_short_history_rsi_differs_from_the_old_start_but_settles():
    df = _frame(200)
    old, new = ta.rsi(df.close, length=14), ta_core.rsi(df.close, 14)
    assert np.isnan(new.iloc[10]) and not np.isnan(old.iloc[10])               # shown from 14 changes on, as TradingView
    assert abs(new.iloc[150] - old.iloc[150]) < 0.01


def test_atr_is_tradingviews_wilder_average_started_from_a_simple_average():
    df = _frame(60)
    tr = ta_core.true_range(df).to_numpy()
    assert tr[0] == pytest.approx(df.high.iloc[0] - df.low.iloc[0])
    first = tr[:14].mean()
    a = ta_core.atr(df, 14)
    assert a.iloc[12] != a.iloc[12] and a.iloc[13] == pytest.approx(first)
    assert a.iloc[14] == pytest.approx((first * 13 + tr[14]) / 14)


def test_ema_is_tradingviews_started_from_the_first_value():
    s = pd.Series(np.arange(1.0, 31.0))
    e = ta_core.ema(s, 10)
    manual, alpha = 1.0, 2 / 11
    for x in s.iloc[1:10]:
        manual = alpha * x + (1 - alpha) * manual
    assert np.isnan(e.iloc[8]) and e.iloc[9] == pytest.approx(manual)


def test_dashboard_macd_matches_pandas_ta_once_the_averages_have_settled():
    df = _frame(400)
    from scoring import calculate_indicators
    mine = calculate_indicators(df)
    old = ta.macd(df.close)
    for col in ("MACD_12_26_9", "MACDh_12_26_9", "MACDs_12_26_9"):
        assert mine[col].iloc[-1] == pytest.approx(old[col].iloc[-1], rel=1e-6)


def test_percentile_counts_only_earlier_values_and_ties_half():
    s = pd.Series([1.0] * 60 + [2.0] * 10 + [1.5])
    assert ta_core.percentile(s) == pytest.approx(100 * 60 / 70)
    assert ta_core.percentile(pd.Series([3.0] * 61)) == pytest.approx(50.0)
    assert ta_core.percentile(pd.Series([1.0] * 30)) is None
    assert ta_core.percentile(pd.Series(np.arange(400.0)), window=100) == pytest.approx(100.0)


def test_one_copy_used_everywhere():
    import chart_indicators
    import signals_v2
    from signal_library import signals_candles, signals_oscillators, signals_shapes, signals_sonar

    df = _frame(300)
    pd.testing.assert_series_equal(signals_candles.wilder_atr(df, 14), ta_core.atr(df, 14))
    pd.testing.assert_series_equal(signals_shapes.atr(df, 14), ta_core.atr(df, 14))
    pd.testing.assert_series_equal(signals_oscillators._rsi_series(df, 14), ta_core.rsi(df.close, 14))
    pd.testing.assert_frame_equal(signals_sonar.stoch_rsi_frame(df), chart_indicators.stoch_rsi(df))
    assert signals_v2._percentile(df.close, 299) == ta_core.percentile(df.close, 299, 252, 60)


def test_rank_settings_at_their_minimum_still_answer():
    from signal_library import REGISTRY
    assert REGISTRY.get("positioning.funding", 1).params["lookback"].minimum >= 61
    assert REGISTRY.get("regime.observation", 1).params["window"].minimum >= 60
    from signal_library.signals_market import _percentile
    assert _percentile(5.0, pd.Series(np.arange(61.0))) is not None
