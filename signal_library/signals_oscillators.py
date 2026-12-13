"""
Momentum oscillators in the style a beta tester reads (asked 10 Nov 2026; the charts: docs/research/drew_charts_2026-11-10.md),
with the openly published formulas and default settings of LazyBear's WaveTrend and its open-source "Market Cipher B"
recreation (VuManChu Cipher B). Every setting is a parameter, so his own settings can be matched later without a
rebuild.

* osc.wavetrend       WaveTrend: the wave (WT1) and its signal line (WT2), overbought/oversold bands, a cross, and a
                      turn from an extreme (his yellow arrows: WT1 crossing WT2 while oversold or overbought);
* flow.money          candle pressure (Cipher B's "money flow" area, though it uses no volume): the candle's
                      close-minus-open over its range, averaged (green above zero, red below);
* stochastic.level    the Stochastic, on the close or on OHLC4 ((open + high + low + close) / 4) as he uses it;
* (13 Dec 2026) divergence between price swings and WaveTrend swings is the Divergence signal (ta.divergence,
  oscillator = wavetrend); counting it across several timeframes is a Group (funnel_templates.divergence_group).

Closed candles only. Descriptive readings, not forecasts; nothing is tuned on outcomes.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import signals_v2 as v2
import ta_core
from . import swings as sw
from .core import (CONFIRMED, INSUFFICIENT, OBSERVATION, OK, SCOPE_ASSET, TIMEFRAMES, Param, SignalResult,
                   signal)
from .signals_basic import YAHOO, _num, bar_times, closed_candles


def _ok(ctx, loaded, timeframe, frame, value, evidence, notes=None):
    observed, available = bar_times(ctx, loaded, timeframe, frame.index[-1])
    return SignalResult(ref={}, subject=ctx.subject, status=OK, confirmation=CONFIRMED, value=value,
                        observed_at=observed, available_at=available, evidence=evidence,
                        provenance=[loaded.get("source") or YAHOO], notes=notes or [])


def _r(x, digits=4):
    x = _num(x)
    return None if x is None else round(x, digits)


ema = ta_core.ema          # TradingView's ta.ema (one copy: ta_core, 13 Dec 2026)


# ----------------------------------------------------------------------------------------------- WaveTrend

def wavetrend(frame: pd.DataFrame, channel: int = 9, average: int = 12, signal_len: int = 3) -> pd.DataFrame:
    """WT1 and WT2 as LazyBear's WaveTrend (and VuManChu Cipher B): ap = hlc3; esa = ema(ap, channel);
    d = ema(|ap - esa|, channel); ci = (ap - esa) / (0.015 d); WT1 = ema(ci, average); WT2 = sma(WT1, signal)."""
    ap = (frame["high"] + frame["low"] + frame["close"]) / 3
    esa = ema(ap, channel)
    d = ema((ap - esa).abs(), channel)
    ci = (ap - esa) / (0.015 * d.replace(0, np.nan))
    wt1 = ema(ci, average)
    wt2 = wt1.rolling(signal_len, min_periods=signal_len).mean()
    return pd.DataFrame({"wt1": wt1, "wt2": wt2}, index=frame.index)


WT_PARAMS = {
    "channel": Param(9, "int", 2, 50, doc="channel length (the EMA of price and of its distance)"),
    "average": Param(12, "int", 2, 60, doc="average length (smooths the wave, WT1)"),
    "signal": Param(3, "int", 2, 20, doc="signal line length (WT2 = simple average of WT1)"),
    "overbought": Param(53, "int", 20, 100, doc="overbought line (Market Cipher B: 53; a stronger line at 60)"),
    "oversold": Param(-53, "int", -100, -20, doc="oversold line (Market Cipher B: -53; a stronger line at -60)"),
}


@signal(
    id="osc.wavetrend", version=1, name="WaveTrend momentum (Market Cipher style)", category="momentum",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params=WT_PARAMS,
    calculation=("LazyBear's WaveTrend on the last closed candle: ap = (high + low + close) / 3; esa = EMA(ap, channel); "
                 "d = EMA(|ap - esa|, channel); ci = (ap - esa) / (0.015 x d); WT1 = EMA(ci, average); WT2 = SMA(WT1, "
                 "signal). zone = overbought when WT2 is at or above the overbought line, oversold at or below the "
                 "oversold line, else neutral. cross = up when WT1 moved above WT2 on this candle, down when below. "
                 "turned_up_from_oversold = a cross up while WT2 is at or below the oversold line (Market Cipher's "
                 "green dot); turned_down_from_overbought the mirror (red dot). Defaults are Market Cipher B's."),
    interpretation=("Where the momentum wave is and whether it just turned. A turn up from oversold is what many "
                    "traders mark as a possible bounce point, to be read with the trend and other timeframes. "
                    "Descriptive; not a forecast."),
    limitations=("Oscillators stay overbought or oversold for long stretches in strong trends, and turns repeat. "
                 "Needs about 50 closed candles. Settings change the readings; the defaults follow the published "
                 "Market Cipher B recreation, not any one trader's chart."),
)
def osc_wavetrend(ctx, timeframe, params):
    frame, loaded, failed = closed_candles(ctx, timeframe, 4 * (params["channel"] + params["average"]) + 10)
    if failed:
        return failed
    wt = wavetrend(frame, params["channel"], params["average"], params["signal"])
    w1, w2, p1, p2 = (_num(x) for x in (wt["wt1"].iloc[-1], wt["wt2"].iloc[-1], wt["wt1"].iloc[-2],
                                        wt["wt2"].iloc[-2]))
    if None in (w1, w2, p1, p2):
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["WaveTrend is not ready yet."])
    ob, os_ = params["overbought"], params["oversold"]
    cross = "up" if p1 <= p2 and w1 > w2 else "down" if p1 >= p2 and w1 < w2 else "none"
    value = {
        "wt1": _r(w1), "wt2": _r(w2),
        "zone": "overbought" if w2 >= ob else "oversold" if w2 <= os_ else "neutral",
        "cross": cross,
        "turned_up_from_oversold": bool(cross == "up" and w2 <= os_),
        "turned_down_from_overbought": bool(cross == "down" and w2 >= ob),
        "direction": "rising" if w1 > p1 else "falling" if w1 < p1 else "flat",
    }
    return _ok(ctx, loaded, timeframe, frame, value, {**params, "previous_wt1": _r(p1), "previous_wt2": _r(p2)})


# ------------------------------------------------------------------------------------------ candle pressure

def money_flow(frame: pd.DataFrame, period: int = 60, multiplier: float = 150.0, shift: float = 2.5) -> pd.Series:
    """VuManChu Cipher B's money flow ("RSI+MFI area"): SMA(((close - open) / (high - low)) x multiplier, period)
    - shift. Positive = closes above opens on balance. No volume is used."""
    rng = (frame["high"] - frame["low"]).replace(0, np.nan)
    raw = ((frame["close"] - frame["open"]) / rng * multiplier).fillna(0.0)
    return raw.rolling(period, min_periods=period).mean() - shift


@signal(
    id="flow.money", version=1, name="Candle pressure (Market Cipher style)", category="momentum",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={"period": Param(60, "int", 5, 200, doc="candles averaged"),
            "multiplier": Param(150, "int", 10, 500, doc="scale (Market Cipher B: 150)")},
    calculation=("On the last closed candle: value = the simple average over `period` candles of ((close - open) / "
                 "(high - low)) x multiplier, less 2.5 (VuManChu Cipher B's money-flow area). direction = in when the "
                 "value is above zero, out when below. rising = higher than one candle before."),
    interpretation=("Whether candles have, on balance, been closing above their opens (in, green) or below (out, "
                    "red), and whether that is growing: the Sonar's \"money flow\" area, though it uses no volume. "
                    "Agreement or disagreement across timeframes is how it is usually read. Descriptive."),
    limitations=("Built from candle shapes only: no volume, no order flow. The built-in 2.5 offset puts zero at an "
                 "average body of about +1.7% of the candles' range (at the default scale of 150), so an evenly balanced market reads slightly out. "
                 "A doji (open = close) counts as nothing. Slow by design (60 candles)."),
)
def flow_money(ctx, timeframe, params):
    frame, loaded, failed = closed_candles(ctx, timeframe, params["period"] + 2)
    if failed:
        return failed
    mf = money_flow(frame, params["period"], float(params["multiplier"]))
    v, prev = _num(mf.iloc[-1]), _num(mf.iloc[-2])
    if v is None:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["Candle pressure is not ready yet."])
    value = {"value": _r(v), "direction": "in" if v > 0 else "out" if v < 0 else "flat",
             "rising": None if prev is None else bool(v > prev)}
    return _ok(ctx, loaded, timeframe, frame, value, {**params, "previous": _r(prev)})


# ----------------------------------------------------------------------------------------------- Stochastic
# 13 Dec 2026 (group 4): one Stochastic. "Stochastic %K (14, 3)" and "Stochastic on OHLC4" were the same tool with a
# different price; this is both, with the price as a setting (the close by default, as the Stretch reading uses).

def stoch_ohlc4(frame: pd.DataFrame, length: int = 14, smooth_k: int = 3, smooth_d: int = 3) -> pd.DataFrame:
    return ta_core.stochastic(frame, length, smooth_k, smooth_d, "ohlc4")


@signal(
    id="stochastic.level", version=1, name="Stochastic (14, 3, 3)", category="momentum",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={"price": Param("close", "choice", choices=("close", "ohlc4"),
                           doc="price used: the close (standard), or OHLC4 = (open + high + low + close) / 4"),
            "length": Param(14, "int", 3, 100, doc="candles in the high-low range"),
            "smooth_k": Param(3, "int", 1, 20, doc="smoothing of %K"),
            "smooth_d": Param(3, "int", 1, 20, doc="%D: the average of %K"),
            "overbought": Param(80, "int", 50, 100, doc="overbought line"),
            "oversold": Param(20, "int", 0, 50, doc="oversold line"),
            "lookback": Param(50, "int", 5, 300, doc="candles searched for a cross or turn; none found reads this number")},
    calculation=("On the last closed candle, with price = the close (or OHLC4): %K = SMA(100 x (price - lowest low) / "
                 "(highest high - lowest low), smooth_k) over `length` candles, %D = SMA(%K, smooth_d) (TradingView's "
                 "slow Stochastic). zone = overbought at or above the overbought line, oversold at or below the "
                 "oversold line, else neutral. cross = %K crossing %D on this candle; cross_up_ago / cross_down_ago = "
                 "candles since the last cross; turned_up_from_oversold_ago = candles since %K last crossed up "
                 "through %D with %D at or below the oversold line (mirror for overbought). standard_score = (%K - "
                 "50) / 50, clipped to -1..+1; with the standard settings (close, 14, 3, 3) this is the Stretch "
                 "reading's Stochastic part, otherwise the same formula on this %K."),
    interpretation=("Where price sits in its recent high-low range, smoothed, and whether it just turned. Near 100: "
                    "closing near recent highs. Descriptive; not a forecast."),
    limitations=("Stays pinned near 0 or 100 in strong trends; turns repeat in sideways markets. OHLC4 includes the "
                 "open, so on shares that gap overnight it reads differently from the close. No value while the "
                 "range is zero."),
    polarity="higher = closer to the top of the recent range",
)
def stochastic_level(ctx, timeframe, params):
    length, sk, sd = params["length"], params["smooth_k"], params["smooth_d"]
    frame, loaded, failed = closed_candles(ctx, timeframe, length + sk - 1)      # the first %K
    if failed:
        return failed
    st = ta_core.stochastic(frame, length, sk, sd, params["price"])
    k_s, d_s = st["k"], st["d"]
    k, d = _num(k_s.iloc[-1]), _num(d_s.iloc[-1])
    if k is None:                     # %K needs length + smooth_k - 1 candles; %D and the crosses a few more
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["The Stochastic is not ready."])
    up = (k_s > d_s) & (k_s.shift(1) <= d_s.shift(1))
    down = (k_s < d_s) & (k_s.shift(1) >= d_s.shift(1))
    ob, os_, look = params["overbought"], params["oversold"], params["lookback"]
    # the standard settings read the readings' own %K column (worked out over the whole loaded history)
    # (when that column has no %K on the last candle the score is empty, exactly as in the Stretch reading)
    standard = (params["price"], length, sk, sd) == ("close", 14, 3, 3) and "stoch_k" in frame.columns
    cross = "up" if bool(up.iloc[-1]) else "down" if bool(down.iloc[-1]) else "none"
    value = {"k": _r(k, 2), "d": None if d is None else _r(d, 2),
             "zone": "overbought" if k >= ob else "oversold" if k <= os_ else "neutral", "cross": cross,
             "cross_up_ago": ta_core.candles_ago(up, look), "cross_down_ago": ta_core.candles_ago(down, look),
             "turned_up_from_oversold_ago": ta_core.candles_ago(up & (d_s <= os_), look),
             "turned_down_from_overbought_ago": ta_core.candles_ago(down & (d_s >= ob), look),
             "standard_score": v2.component_stochastic(frame.iloc[-1] if standard else
                                                       pd.Series({"stoch_k": float(k_s.iloc[-1])}), frame)[0]}
    return _ok(ctx, loaded, timeframe, frame, value, {**params, "component": "stochastic",
                                                      "definitions_fingerprint": v2.FINGERPRINT,
                                                      "definitions_version": v2.VERSION})


# ----------------------------------------------------------------------------------------------- timeframe sets
# 13 Dec 2026 (group 4): "Divergence across timeframes" is now a Group (the Divergence signal on each timeframe of a
# set, counted); these are its timeframe sets.

MTF_DIV_SETS = {
    "crypto": ("1D", "12h", "4h", "1h"),
    "equity": ("1W", "1D", "4h", "1h"),
    "intraday": ("4h", "1h", "30m", "15m"),
}


def _rsi_series(frame: pd.DataFrame, length: int = 14) -> pd.Series:
    return ta_core.rsi(frame["close"], length)
