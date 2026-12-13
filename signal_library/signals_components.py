"""
The ten readings behind Trend, Stretch and Flow, as Signal Library signals (docs/design/library_completion.md).

Each signal reports its native measurement (an RSI of 63, a position within the Bollinger bands) and one extra
field, `standard_score`: the same reading on -1..+1 exactly as the dashboard's Trend, Stretch and Flow compute it.
The calculation is not repeated here: it calls the component functions in signals_v2, which stay the single
source of truth. Starter Groups (signal_groups/starters/trend.json, stretch.json, flow.json) average the standard
scores and reproduce the dashboard's readings on the same input data.

On timeframes other than 1D the standard score keeps the daily definitions' scaling; it is labelled as
daily-derived, not calibrated for that timeframe.
"""

from __future__ import annotations

import math

import ta_core

import signals_v2 as v2

from .core import (CONFIRMED, INSUFFICIENT, OBSERVATION, OK, SCOPE_ASSET, TIMEFRAMES, Param, SignalDefinition,
                   SignalResult, REGISTRY, signal)
from .signals_basic import NO_VOLUME, YAHOO, _num, bar_times, closed_candles, no_volume

MIN_CANDLES = 15     # signals_v2 needs at least 15 completed bars
DAILY_ONLY_NOTE = ("Standard score uses daily-derived scaling (the Trend, Stretch and Flow readings' daily "
                   "definitions); it is not calibrated for this timeframe.")
STANDARD_TEXT = ("standard_score is this candle's {name} part of the {reading} reading, on -1..+1 (positive = up "
                 "or stretched up), computed by signals_v2.{fn} (definitions fingerprint recorded in the evidence).")
READING_OF = {c: spec["name"] for spec in v2.CLUSTERS.values() for c in spec["components"]}


def _r(x, digits=6):
    x = _num(x)
    return None if x is None else round(x, digits)


def _natives_ma(row, frame, readings):
    close, atr = _num(row.get("close")), _num(row.get("atr"))
    out = {"close": close}
    for n in v2.DEFINITIONS["ma_lengths"]:
        sma = _num(row.get(f"sma_{n}"))
        out[f"sma_{n}"] = sma
        out[f"vs_sma_{n}_pct"] = _r(readings.get(f"vs_sma_{n}_pct"))
        out[f"distance_atr_{n}"] = _r((close - sma) / atr) if None not in (close, sma) and atr else None
    return out, out.get("vs_sma_50_pct")


def _natives_ichimoku(row, frame, readings):
    close, atr = _num(row.get("close")), _num(row.get("atr"))
    a, b = _num(row.get("ichi_span_a")), _num(row.get("ichi_span_b"))
    t, k = _num(row.get("ichi_tenkan")), _num(row.get("ichi_kijun"))
    outside = None
    if None not in (a, b, close) and atr:
        top, bottom = max(a, b), min(a, b)
        outside = _r((close - top if close > top else close - bottom if close < bottom else 0.0) / atr)
    out = {"cloud": readings.get("cloud"), "outside_cloud_atr": outside,
           "tenkan_kijun_gap_atr": _r((t - k) / atr) if None not in (t, k) and atr else None,
           "span_a": a, "span_b": b, "tenkan": t, "kijun": k, "close": close}
    return out, out["cloud"]


def _natives_momentum(row, frame, readings):
    change, atr_pct = readings.get("change_7d"), readings.get("atr_pct")
    expected = atr_pct * math.sqrt(v2.DEFINITIONS["momentum_days"]) if atr_pct else None
    out = {"change_7d_pct": _r(change), "atr_pct": _r(atr_pct), "expected_7d_move_pct": _r(expected),
           "move_in_expected_units": _r(change / expected) if change is not None and expected else None}
    return out, out["change_7d_pct"]


def _natives_rsi(row, frame, readings):
    return {"rsi": _r(readings.get("rsi"))}, readings.get("rsi")


def _natives_bollinger(row, frame, readings):
    up, lo, mid = v2._col(frame, "BBU_"), v2._col(frame, "BBL_"), v2._col(frame, "BBM_")
    out = {"position": _r(readings.get("bb_position")), "upper": _num(row.get(up)) if up else None,
           "lower": _num(row.get(lo)) if lo else None, "close": _num(row.get("close"))}
    # band width and the squeeze (13 Dec 2026, from Regime evidence): width = (upper - lower) / middle; its
    # percentile among up to a year of earlier candles (ta_core's rule); compressed below 20, expanded above 80
    width = ((frame[up] - frame[lo]) / frame[mid].replace(0, float("nan"))) if up and lo and mid else None
    pct = ta_core.percentile(width.dropna()) if width is not None else None
    out.update({"band_width": _num(width.iloc[-1]) if width is not None else None,
                "band_width_percentile": None if pct is None else round(pct, 1),
                "bands": None if pct is None else
                ("compressed" if pct < 20 else "expanded" if pct > 80 else "normal")})
    return out, out["position"]


def _natives_obv(row, frame, readings):
    obv, avg, vol = _num(row.get("obv")), _num(row.get("obv_sma_20")), _num(row.get("vol_sma_20"))
    scale = vol * math.sqrt(v2.DEFINITIONS["obv_scale_sqrt_days"]) if vol else None
    out = {"obv": obv, "obv_average_20": avg, "has_volume": bool(vol and vol > 0),
           "balance_in_scaled_volumes": _r((obv - avg) / scale) if None not in (obv, avg) and scale else None}
    return out, out["balance_in_scaled_volumes"]


def _natives_heavy(row, frame, readings):
    o, h, l, c = (_num(row.get(k)) for k in ("open", "high", "low", "close"))
    ratio = readings.get("volume_ratio")
    span = (h - l) if None not in (h, l) else None
    body = ((c - o) / span if span > 0 else 0.0) if None not in (o, c) and span is not None else None
    heavy = (max(0.0, min(1.0, (ratio - 1.0) / (v2.DEFINITIONS["heavy_volume_full_at"] - 1.0)))
             if ratio is not None else None)
    # 13 Dec 2026 (group 4): its only answer is the score; the volume ratio (Relative volume's answer), the body
    # (Candle's) and their heaviness are kept as explanation in the evidence, not as answers
    explain = {"volume_ratio": _r(ratio), "signed_body_share": _r(body), "heaviness": _r(heavy)}
    return {"_explain": explain}, ratio


SPECS = (
    # id, component, natives, name, category, unit, calculation, interpretation, limitations
    ("ma.position", "moving_averages", _natives_ma, "Moving averages (50, 200)", "trend", "% and ATRs",
     "Close against the 50- and 200-candle simple moving averages: the gap in % and in ATR(14) units.",
     "How far price sits above or below its longer averages. The standard score (Trend reading) averages "
     "tanh(distance / (ATR x 0.5 x sqrt(length))) over the two averages.",
     "Averages lag. Without 200 candles of history only the 50 is used."),
    ("ichimoku.position", "ichimoku", _natives_ichimoku, "Ichimoku cloud position", "trend", "label and ATRs",
     "Close above, inside or below the Ichimoku cloud; the distance outside it and the Tenkan-Kijun gap, in ATR(14).",
     "Where price sits relative to the cloud. The standard score (Trend reading) is 0 inside the cloud and "
     "grows with distance outside it, averaged with the Tenkan-Kijun gap (both scaled by 3 ATRs).",
     "The cloud is plotted 26 candles ahead from past prices; it needs about 78 candles of history."),
    ("move.seven_day", "momentum", _natives_momentum, "7-candle move", "momentum", "% and expected moves",
     "Close-to-close change over 7 candles, and the same change in units of the expected move (ATR% x sqrt(7)).",
     "How large the recent move is for this asset. Standard score (Stretch reading): tanh(change / expected).",
     "On daily candles this is the 7-day move; on other timeframes it is 7 of those candles."),
    ("rsi.level", "rsi", _natives_rsi, "RSI (14)", "momentum", "0-100",
     "Relative Strength Index over 14 candles.",
     "How strongly recent closes have risen versus fallen. Standard score (Stretch reading): "
     "(RSI - 50) / 30, clipped to -1..+1 (80 = +1, 20 = -1).",
     "Stays stretched for long periods in strong trends."),
    ("bollinger.position", "bollinger", _natives_bollinger, "Bollinger Bands (20, 2)", "momentum",
     "mixed (labelled fields)",
     "Where the close sits between the 20-candle Bollinger bands (2 standard deviations): 0 = lower band, 1 = upper "
     "band. Band width = (upper - lower) / middle, and its percentile among up to 252 earlier candles (earlier "
     "candles only, ties count half, at least 60); bands = compressed below the 20th percentile (the squeeze), "
     "expanded above the 80th, else normal.",
     "Near 1: at the upper band. A compressed band (the squeeze) means unusually quiet trading; it says nothing "
     "about which way a later move goes. Standard score (Stretch reading): tanh(2 x (position - 0.5)).",
     "Bands widen in volatile periods, so the same position means a different move. The percentile needs 60 "
     "earlier candles. Band width uses closes only; overnight gaps count only through the close, so it can read "
     "calm while ATR reads high."),
    ("obv.balance", "obv", _natives_obv, "On-balance volume balance", "volume", "scaled volumes",
     "On-balance volume minus its 20-candle average, in average-candle volumes x sqrt(20).",
     "Whether volume has recently come on up-candles or down-candles. Standard score (Flow reading): "
     "tanh(balance).",
     "Needs a source with real volume; crypto volume differs by venue."),
    ("volume.heavy_candle", "heavy_volume", _natives_heavy, "Volume-backed candle", "volume", "score -1..+1",
     "The last candle's direction weighted by how heavy its volume was: standard_score = heaviness x signed body "
     "share, clipped to -1..+1, where heaviness = volume / its 20-candle average - 1, kept between 0 and 1 (average "
     "volume or less counts 0; 2x or more counts fully), and signed body share = (close - open) / (high - low). The volume ratio is "
     "Relative volume's answer and the body Candle's; they are shown as explanation.",
     "Which way the last candle moved from open to close, weighted by how far its volume was above usual: near +1, a big up candle on heavy volume; near -1, a "
     "big down candle on heavy volume; near 0, ordinary volume or a small body. It is the Flow reading's second "
     "part (with On-balance volume).",
     "One candle only, so one odd day (earnings, a liquidation wick, a thin weekend) moves it a lot. On shares the "
     "open-to-close body ignores the overnight gap: a gap up that fades on heavy volume reads as selling. Needs "
     "real volume."),
)


def _make(spec):
    signal_id, component, natives, name, category, unit, calculation, interpretation, limitations = spec
    fn = v2.COMPONENT_FUNCTIONS[component]

    def compute(ctx, timeframe, params):
        frame, loaded, failed = closed_candles(ctx, timeframe, MIN_CANDLES)
        if failed:
            return failed
        if category == "volume" and no_volume(frame, -20):
            return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[NO_VOLUME])
        row = frame.iloc[-1]
        score, readings = fn(row, frame)
        value, primary = natives(row, frame, readings)
        explain = value.pop("_explain", None)
        if score is None and primary is None:
            return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT,
                                notes=[f"{name}: inputs not available on the last closed candle."])
        value = {**value, "standard_score": score}
        observed, available = bar_times(ctx, loaded, timeframe, frame.index[-1])
        notes = [] if timeframe == "1D" else [DAILY_ONLY_NOTE]
        if score is None:
            notes.append("No standard score: an input it needs (ATR, volume or a band) is missing.")
        return SignalResult(ref={}, subject=ctx.subject, status=OK, confirmation=CONFIRMED, value=value,
                            observed_at=observed, available_at=available,
                            evidence={"component": component, "definitions_fingerprint": v2.FINGERPRINT,
                                      "definitions_version": v2.VERSION, **({"explanation": explain} if explain else {})},
                            provenance=[loaded.get("source") or YAHOO], notes=notes)

    compute.__name__ = signal_id.replace(".", "_")
    REGISTRY.register(SignalDefinition(
        id=signal_id, version=1, name=name, category=category, output=OBSERVATION, unit=unit, scope=SCOPE_ASSET,
        timeframes=TIMEFRAMES, requires=("candles",), compute=compute,
        calculation=calculation + " " + STANDARD_TEXT.format(name=name, fn=fn.__name__, reading=READING_OF[component]),
        interpretation=interpretation + " Descriptive; not a forecast.",
        limitations=limitations + " On timeframes other than 1D the standard score is daily-derived scaling.",
        polarity="standard_score positive = up / stretched up / volume backing rises",
    ))


for _spec in SPECS:
    _make(_spec)

COMPONENT_SIGNALS = {spec[1]: spec[0] for spec in SPECS}   # v2 component -> signal id
COMPONENT_SIGNALS.update({"macd": "macd.level", "macd_acceleration": "macd.level", "stochastic": "stochastic.level"})


# ----------------------------------------------------------------------------------------------- MACD
# 13 Dec 2026 (group 4): one MACD. "MACD line" and "MACD histogram" were two halves of one indicator; this signal
# carries both, each with its own part of the readings (line: Trend; histogram: Stretch), plus the crosses traders use.

@signal(
    id="macd.level", version=1, name="MACD (12, 26, 9)", category="trend",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={"lookback": Param(50, "int", 5, 300, doc="candles searched for a cross; none found reads this number")},
    calculation=("On the last closed candle: line = EMA(12) - EMA(26) of the close; signal = EMA(9) of the line; "
                 "histogram = line - signal (TradingView's EMA); each also in ATR(14) units (line_atr; "
                 "histogram_quarter_atr in quarter-ATRs). cross = the line crossing its signal on this candle; "
                 "cross_up_ago / cross_down_ago = candles since the last such cross; zero_cross = the line crossing "
                 "0 on this candle; histogram_rising = higher than one candle before. line_score = tanh(line / ATR) "
                 "(the Trend reading's MACD part); histogram_score = tanh(histogram / (ATR/4)) (the Stretch "
                 "reading's MACD part)."),
    interpretation=("Line above 0: the 12-candle average is above the 26-candle one (trend up); histogram above 0 "
                    "and rising: momentum speeding up. The cross of the line through its signal is the most-used "
                    "MACD trigger. Descriptive; not a forecast."),
    limitations=("Built from averages, so it lags; crosses repeat often in ranges. EMAs depend slightly on how much "
                 "history was loaded (about 150 candles settle them)."),
    polarity="positive = trend up (line) / line above its signal (histogram)",
)
def macd(ctx, timeframe, params):
    frame, loaded, failed = closed_candles(ctx, timeframe, MIN_CANDLES)
    if failed:
        return failed
    line_col, hist_col, sig_col = v2._col(frame, "MACD_"), v2._col(frame, "MACDh_"), v2._col(frame, "MACDs_")
    if not (line_col and hist_col and sig_col):
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["MACD is not ready yet."])
    line, sig, hist = frame[line_col], frame[sig_col], frame[hist_col]
    row = frame.iloc[-1]
    l, s, h, ph = (_num(x) for x in (line.iloc[-1], sig.iloc[-1], hist.iloc[-1], hist.iloc[-2]))
    if l is None:                     # the line needs 26 candles, the signal and histogram 34
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["MACD is not ready yet."])
    atr = _num(row.get("atr"))
    line_score, _ = v2.component_macd(row, frame)
    hist_score, _ = v2.component_macd_acceleration(row, frame)
    up = (line > sig) & (line.shift(1) <= sig.shift(1))
    down = (line < sig) & (line.shift(1) >= sig.shift(1))
    zero_up = (line > 0) & (line.shift(1) <= 0)
    zero_down = (line < 0) & (line.shift(1) >= 0)
    look = params["lookback"]
    value = {"line": _r(l), "signal": _r(s), "histogram": _r(h),
             "line_atr": _r(l / atr) if atr else None,
             "histogram_quarter_atr": (_r(h / (atr * v2.DEFINITIONS["macd_accel_scale_atr"]))
                                       if atr and h is not None else None),
             "cross": "up" if bool(up.iloc[-1]) else "down" if bool(down.iloc[-1]) else "none",
             "cross_up_ago": ta_core.candles_ago(up, look), "cross_down_ago": ta_core.candles_ago(down, look),
             "zero_cross": "up" if bool(zero_up.iloc[-1]) else "down" if bool(zero_down.iloc[-1]) else "none",
             "histogram_rising": None if None in (h, ph) else bool(h > ph),
             "line_score": line_score, "histogram_score": hist_score}     # unrounded, as the readings use them
    observed, available = bar_times(ctx, loaded, timeframe, frame.index[-1])
    return SignalResult(ref={}, subject=ctx.subject, status=OK, confirmation=CONFIRMED, value=value,
                        observed_at=observed, available_at=available,
                        evidence={"components": ["macd", "macd_acceleration"], "definitions_fingerprint": v2.FINGERPRINT,
                                  "definitions_version": v2.VERSION},
                        provenance=[loaded.get("source") or YAHOO],
                        notes=[] if timeframe == "1D" else [DAILY_ONLY_NOTE])
