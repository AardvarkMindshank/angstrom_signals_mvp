"""
Candle-level building blocks with adjustable settings (asked for 10 Nov 2026 to write setups such as a beta tester's
"BTC Hybrid" entry rules as Sets):

* ma.line      a moving average of any length, EMA or SMA: where the close sits, and whether this candle touched it and
               closed back on one side (a retest) or crossed it;
* ma.pair      two moving averages (for example EMA 20 over EMA 50): their order, the gap and a cross on this candle;
* candle.shape the last closed candle: green or red, a higher or lower close than the candle before, its body against
               the average body of recent candles;
* volatility.atr_trend  ATR against its own average: is volatility expanding?

Each reads closed candles only, on the timeframe asked for. The formulas are the usual chart ones (TradingView's
ta.ema, ta.sma, ta.rma, ta.tr), written out here; nothing is tuned on outcomes. Descriptive readings, not forecasts.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import ta_core
from .core import OBSERVATION, OK, SCOPE_ASSET, TIMEFRAMES, Param, SignalResult, signal, INSUFFICIENT, CONFIRMED
from .signals_basic import ROLLS, YAHOO, _num, keep, bar_times, closed_candles, is_commodity

KINDS = ("EMA", "SMA")


def _ok(ctx, loaded, timeframe, frame, value, evidence, notes=None):
    observed, available = bar_times(ctx, loaded, timeframe, frame.index[-1])
    return SignalResult(ref={}, subject=ctx.subject, status=OK, confirmation=CONFIRMED, value=value,
                        observed_at=observed, available_at=available, evidence=evidence,
                        provenance=[loaded.get("source") or YAHOO], notes=notes or [])


def _r(x, digits=6):
    x = _num(x)
    return None if x is None else keep(x, digits)


def average(close: pd.Series, kind: str, length: int) -> pd.Series:
    """EMA as TradingView's ta.ema; SMA as ta.sma (one copy of each: ta_core, 13 Dec 2026)."""
    return ta_core.ema(close, length) if kind == "EMA" else ta_core.sma(close, length)


true_range = ta_core.true_range


def wilder_atr(frame: pd.DataFrame, length: int) -> pd.Series:
    """ATR as TradingView's ta.atr (ta_core.atr, the dashboard's ATR)."""
    return ta_core.atr(frame, length)


def average_crosses(close: pd.Series, kind: str, fast: int, slow: int) -> tuple[pd.Series, pd.Series]:
    """Per candle: the fast average crossed above the slow one (it was at or below the candle before) / below it.
    One copy (13 Dec 2026): Two moving averages' answers and the chart's golden and death cross stars."""
    f, s = average(close, kind, fast), average(close, kind, slow)
    return (f > s) & (f.shift(1) <= s.shift(1)), (f < s) & (f.shift(1) >= s.shift(1))


def _need(kind: str, length: int) -> int:
    """Closed candles needed: an EMA settles after about three lengths."""
    return length * 3 + 2 if kind == "EMA" else length + 2


# ----------------------------------------------------------------------------------------------- one average

@signal(
    id="ma.line", version=1, name="Moving average (EMA or SMA, any length)", category="trend",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={"kind": Param("EMA", "choice", choices=KINDS, doc="exponential (EMA) or simple (SMA) average"),
            "length": Param(20, "int", 2, 400, doc="candles averaged")},
    calculation=("On the last closed candle, with the average of closes over `length` candles (EMA as TradingView's "
                 "ta.ema, SMA as ta.sma): position = above or below the close; distance in % and in ATR(14); "
                 "retest_from_above = the low reached the average and the close finished above it; retest_from_below = "
                 "the high reached it and the close finished below; crossed_up = the previous close was below the "
                 "average and this close is above it; crossed_down the reverse; slope = the average higher or lower "
                 "than one candle before."),
    interpretation=("Where price sits against one moving average, and whether this candle pulled back to it and held "
                    "(a retest) or crossed it. Descriptive; not a forecast."),
    limitations=("Averages lag. A retest on one candle is common in choppy markets; pair it with a trend reading. An EMA "
                 "needs about three lengths of history to settle, so new listings say not enough data."),
)
def ma_line(ctx, timeframe, params):
    kind, length = params["kind"], params["length"]
    frame, loaded, failed = closed_candles(ctx, timeframe, _need(kind, length))
    if failed:
        return failed
    avg = average(frame["close"], kind, length)
    a, a_prev = _num(avg.iloc[-1]), _num(avg.iloc[-2])
    close, prev_close = _num(frame["close"].iloc[-1]), _num(frame["close"].iloc[-2])
    high, low = _num(frame["high"].iloc[-1]), _num(frame["low"].iloc[-1])
    atr = _num(wilder_atr(frame, 14).iloc[-1])
    if None in (a, close, prev_close, high, low):
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["The average is not ready yet."])
    value = {
        "average": _r(a), "close": close,
        "position": "above" if close > a else "below" if close < a else "on",
        "distance_pct": _r((close - a) / a * 100) if a else None,
        "distance_atr": _r((close - a) / atr) if atr else None,
        "retest_from_above": bool(low <= a and close > a),
        "retest_from_below": bool(high >= a and close < a),
        "crossed_up": bool(prev_close < a and close > a),
        "crossed_down": bool(prev_close > a and close < a),
        "slope": None if a_prev is None else "up" if a > a_prev else "down" if a < a_prev else "flat",
    }
    return _ok(ctx, loaded, timeframe, frame, value, {"kind": kind, "length": length, "previous_close": prev_close,
                                                       "high": high, "low": low, "atr_14": _r(atr)})


# ----------------------------------------------------------------------------------------------- two averages

@signal(
    id="ma.pair", version=1, name="Two moving averages (fast vs slow)", category="trend",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={"kind": Param("EMA", "choice", choices=KINDS, doc="exponential (EMA) or simple (SMA) averages"),
            "fast": Param(20, "int", 2, 400, doc="candles in the fast average"),
            "slow": Param(50, "int", 3, 400, doc="candles in the slow average"),
            "lookback": Param(50, "int", 5, 300, doc="candles searched for a cross; none found reads this number")},
    calculation=("On the last closed candle: order = fast_above when the fast average is above the slow one, "
                 "fast_below when under; gap_pct = (fast - slow) / slow x 100; cross = up when the fast average "
                 "moved above the slow one on this candle, down when it moved below, none otherwise; cross_up_ago / "
                 "cross_down_ago = candles since the last such cross (0 = on the last closed candle, `lookback` = "
                 "none in the last `lookback` candles; no answer while there is too little history to search the whole window). The golden cross is SMA 50 crossing above SMA 200 (the death "
                 "cross below); the Sonar's trend turn is EMA 11 over 15, its long and short crosses EMA 11 and 34, its "
                 "red cross EMA 5 below 11."),
    interpretation=("The trend as two averages see it, such as EMA 20 over EMA 50 for an uptrend, and how recently "
                    "they crossed. Descriptive."),
    limitations="Both averages lag; crosses come late and repeat in sideways markets.",
)
def ma_pair(ctx, timeframe, params):
    kind, fast, slow = params["kind"], params["fast"], params["slow"]
    if fast >= slow:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT,
                            notes=["The fast average must be shorter than the slow one."])
    frame, loaded, failed = closed_candles(ctx, timeframe, _need(kind, slow))
    if failed:
        return failed
    f, s = average(frame["close"], kind, fast), average(frame["close"], kind, slow)
    ups, downs = average_crosses(frame["close"], kind, fast, slow)
    f1, s1, f0, s0 = (_num(x) for x in (f.iloc[-1], s.iloc[-1], f.iloc[-2], s.iloc[-2]))
    if None in (f1, s1):
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["The averages are not ready yet."])
    crossed = "none"
    if None not in (f0, s0):
        if f0 <= s0 and f1 > s1:
            crossed = "up"
        elif f0 >= s0 and f1 < s1:
            crossed = "down"
    lookback = params["lookback"]
    enough = len(frame) >= _need(kind, slow) + lookback      # else "no cross in the window" can't be told (Unknown)
    value = {"fast": _r(f1), "slow": _r(s1), "order": "fast_above" if f1 > s1 else "fast_below",
             "gap_pct": _r((f1 - s1) / s1 * 100) if s1 else None, "cross": crossed,
             "cross_up_ago": ta_core.candles_ago(ups, lookback) if enough else None,
             "cross_down_ago": ta_core.candles_ago(downs, lookback) if enough else None}
    return _ok(ctx, loaded, timeframe, frame, value, {"kind": kind, "fast": fast, "slow": slow, "lookback": lookback})


# ----------------------------------------------------------------------------------------------- the candle

@signal(
    id="candle.shape", version=1, name="Candle (colour, close vs previous, body size)", category="momentum",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={"average": Param(10, "int", 3, 100, doc="candles in the average body size")},
    calculation=("On the last closed candle: colour = green when close > open, red when close < open; "
                 "close_vs_previous = higher or lower than the previous candle's close (how far: Price change, 1 "
                 "candle); body = |close - open|; body_vs_average = body / the average body of the last `average` "
                 "candles (this one included, as TradingView's ta.sma); body_share_of_range = body / (high - low). "
                 "Patterns (phase 5): engulfing = up when the previous candle closed down, this one closed up, its "
                 "body covers the previous body (open at or below the previous close, close at or above the previous "
                 "open), is strictly larger, and is at least the average body of the `average` candles before it (this "
                 "one not counted); down is the mirror; engulfing_body_ratio = this body / that average, on an "
                 "engulfing candle only. pin_bar = up "
                 "when the lower wick is at least two thirds of the range and the range is at least one ATR(14) of "
                 "the candle before; down when the upper wick is. *_ago = candles since the last one within 20 (0 = "
                 "this candle; empty when none in 20)."),
    interpretation=("What the last candle did, and whether it is an engulfing candle or a pin bar. Patterns time an "
                    "entry inside a setup other signals find; on their own they have little or no edge (a pin bar at "
                    "support is a Group: pin bar + a level signal). A strong green candle has body_vs_average above 1. "
                    "Descriptive."),
    limitations=("One candle is noisy, and gaps between sessions (shares) make the previous close less comparable; "
                 "earnings gaps distort patterns on shares. The crypto daily candle closes at 00:00 UTC, an arbitrary "
                 "cut, and the patterns depend on it. Patterns are Unknown on commodities until futures rolls are "
                 "smoothed."),
)
def candle_shape(ctx, timeframe, params):
    n = params["average"]
    frame, loaded, failed = closed_candles(ctx, timeframe, n + 2)
    if failed:
        return failed
    o, c, h, l = (_num(frame[k].iloc[-1]) for k in ("open", "close", "high", "low"))
    prev = _num(frame["close"].iloc[-2])
    if None in (o, c, h, l, prev):
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["The candle is incomplete."])
    bodies = (frame["close"] - frame["open"]).abs()
    avg_body = _num(bodies.rolling(n).mean().iloc[-1])
    body = abs(c - o)
    value = {
        "colour": "green" if c > o else "red" if c < o else "flat",
        "close_vs_previous": "higher" if c > prev else "lower" if c < prev else "same",
        "body_vs_average": _r(body / avg_body) if avg_body else None,
        "body_share_of_range": _r(body / (h - l)) if h > l else None,
    }
    commodity = is_commodity(ctx)
    value.update(candle_patterns(frame, n, None if commodity else PATTERN_LOOKBACK))
    return _ok(ctx, loaded, timeframe, frame, value, {"open": o, "close": c, "previous_close": prev,
                                                       "average_body": _r(avg_body), "average_of": n},
               notes=[ROLLS + " (the pattern fields)"] if commodity else None)


PATTERN_LOOKBACK = 20
PATTERN_FIELDS = ("engulfing", "engulfing_body_ratio", "pin_bar", "engulfing_up_ago", "engulfing_down_ago",
                  "pin_up_ago", "pin_down_ago")


def pattern_flags(frame: pd.DataFrame, average: int = 10) -> pd.DataFrame:
    """Per candle: engulfing up/down, the body against the average of the `average` bodies before it, and pin bars
    up/down (phase 5 brief, A3)."""
    o, c, h, l = frame["open"], frame["close"], frame["high"], frame["low"]
    body = (c - o).abs()
    before = body.shift(1).rolling(average).mean()
    ratio = body / before.replace(0, np.nan)
    po, pc = o.shift(1), c.shift(1)
    bigger = (body > body.shift(1)) & (ratio >= 1)
    up = (pc < po) & (c > o) & (o <= pc) & (c >= po) & bigger
    down = (pc > po) & (c < o) & (o >= pc) & (c <= po) & bigger
    rng = h - l
    wide = rng >= ta_core.atr(frame, 14).shift(1)
    top, bottom = pd.concat([o, c], axis=1).max(axis=1), pd.concat([o, c], axis=1).min(axis=1)
    pin_up = wide & ((bottom - l) >= rng * 2 / 3)
    pin_down = wide & ((h - top) >= rng * 2 / 3)
    return pd.DataFrame({"engulf_up": up, "engulf_down": down, "ratio": ratio, "pin_up": pin_up,
                         "pin_down": pin_down}, index=frame.index)


def candle_patterns(frame: pd.DataFrame, average: int, lookback: int | None) -> dict:
    """The pattern fields of the last closed candle; all None (Unknown) when lookback is None (commodities) or the
    history is too short to say "none in the last `lookback`"."""
    if lookback is None or len(frame) < average + lookback + 15:
        return dict.fromkeys(PATTERN_FIELDS)
    f = pattern_flags(frame, average)
    last = f.iloc[-1]

    def ago(col):
        n = ta_core.candles_ago(f[col], lookback)
        return None if n >= lookback else n
    return {"engulfing": "up" if last["engulf_up"] else "down" if last["engulf_down"] else "none",
            "engulfing_body_ratio": (_r(_num(last["ratio"])) if (last["engulf_up"] or last["engulf_down"])
                                     and _num(last["ratio"]) is not None else None),
            "pin_bar": "up" if last["pin_up"] else "down" if last["pin_down"] else "none",
            "engulfing_up_ago": ago("engulf_up"), "engulfing_down_ago": ago("engulf_down"),
            "pin_up_ago": ago("pin_up"), "pin_down_ago": ago("pin_down")}


# ----------------------------------------------------------------------------------------------- volatility

@signal(
    id="volatility.atr_trend", version=1, name="Volatility vs its average (ATR)", category="regime",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={"length": Param(14, "int", 2, 100, doc="candles in the ATR (Wilder's average of the true range)"),
            "average": Param(20, "int", 2, 200, doc="candles in the average ATR it is compared with")},
    calculation=("On the last closed candle: atr = ATR(`length`) as TradingView's ta.atr (Wilder's average of the true "
                 "range); atr_pct = ATR as % of the close; atr_pct_percentile = where atr_pct sits among up to 252 "
                 "earlier candles (earlier candles only, ties count half, at least 60); ratio = ATR / its simple "
                 "average over `average` candles; expanding = yes when the ratio is above 1 (ATR above its average)."),
    interpretation=("Whether the asset is moving more than usual: the percentile compares with up to the last 252 "
                    "candles (about a year of stock trading days, 8 months of crypto days), the ratio with the last "
                    "few weeks. The asset page's volatility box reads the percentile. Descriptive."),
    limitations=("A single large candle lifts ATR for a while; ratios near 1 flip back and forth. On stocks an "
                 "earnings gap lifts ATR, and its percentile, for about 14 candles."),
)
def atr_trend(ctx, timeframe, params):
    length, n = params["length"], params["average"]
    frame, loaded, failed = closed_candles(ctx, timeframe, length * 3 + n)
    if failed:
        return failed
    # ATR 14 is the readings' own column (worked out over the whole loaded history, so a slice reads the same value)
    atr = frame["atr"] if length == 14 and "atr" in frame.columns else wilder_atr(frame, length)
    a, mean = _num(atr.iloc[-1]), _num(atr.rolling(n).mean().iloc[-1])
    close = _num(frame["close"].iloc[-1])
    if None in (a, mean, close) or not mean:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["ATR is not ready yet."])
    pct = ta_core.percentile((atr / frame["close"] * 100).dropna())
    value = {"atr": _r(a), "atr_pct": _r(a / close * 100) if close else None,
             "atr_pct_percentile": None if pct is None else round(pct, 1), "ratio": _r(a / mean),
             "expanding": bool(a > mean)}
    return _ok(ctx, loaded, timeframe, frame, value, {"length": length, "average_of": n, "average_atr": _r(mean)})
