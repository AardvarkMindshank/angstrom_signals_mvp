"""
Priority 1 (and volume) signals on candles: momentum, multi-timeframe alignment, divergences,
market structure, price zones, regime evidence, CMF and relative volume.

Indicator columns come from scoring.calculate_indicators via the DataContext (the same formulas
as the charts and the v2 readings). New formulas here are only those with no existing version:
swing points and everything built on them, Kaufman's efficiency ratio, Bollinger bandwidth
percentile and Chaikin Money Flow. Each is documented in its definition.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import regime as regime_rules
import ta_core

from . import swings as sw
from .core import (
    CONFIRMED, DIRECTION, EVENTS, INSUFFICIENT, LEVELS, NUMERIC, OBSERVATION, OK,
    REGISTRY, SCOPE_ASSET, TIMEFRAMES, Param, SignalRef, SignalResult, iso, signal,
)
from .signals_basic import CONTRACT_VOLUME, NO_VOLUME, YAHOO, _num, bar_times, closed_candles, is_commodity, no_volume

PIVOT_PARAMS = {
    "left": Param(5, "int", 2, 20, doc="bars before a swing point that must be lower (highs) / higher (lows)"),
    "right": Param(5, "int", 2, 20, doc="bars after it needed to confirm it; this is the confirmation delay"),
}


def _col(frame, prefix):
    return next((c for c in frame.columns if str(c).startswith(prefix)), None)


def _when(ctx, loaded, timeframe, frame, index):
    """(candle start, candle close) of a bar index, ISO UTC."""
    return bar_times(ctx, loaded, timeframe, frame.index[int(index)])


def _ok(ctx, loaded, timeframe, frame, value, evidence, confirmation=CONFIRMED, notes=None):
    observed, available = bar_times(ctx, loaded, timeframe, frame.index[-1])
    return SignalResult(ref={}, subject=ctx.subject, status=OK, confirmation=confirmation, value=value,
                        observed_at=observed, available_at=available, evidence=evidence,
                        provenance=[loaded.get("source") or YAHOO], notes=list(notes or []))


# ============================================================================ momentum and MTF

@signal(
    id="momentum.direction", version=1, name="Momentum direction", category="momentum",
    output=DIRECTION, unit="label", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    calculation=("On the last closed candle: up when the MACD(12,26,9) histogram is above 0 and RSI(14) is above 50; "
                 "down when the histogram is below 0 and RSI below 50; otherwise mixed. The histogram's change over "
                 "the last 3 candles is shown as evidence (rising/falling)."),
    interpretation="Which way short-term momentum points on this timeframe, separate from the moving-average trend.",
    limitations="Momentum turns early and often; in ranges it flips back and forth.",
    polarity="up = momentum rising", max_age_bars=3,
)
def momentum_direction(ctx, timeframe, params):
    frame, loaded, failed = closed_candles(ctx, timeframe, 40)
    if failed:
        return failed
    hist_col = _col(frame, "MACDh_")
    if not hist_col or "rsi" not in frame.columns:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["MACD or RSI not available."])
    hist, rsi = frame[hist_col], frame["rsi"]
    h, r = _num(hist.iloc[-1]), _num(rsi.iloc[-1])
    if h is None or r is None:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["MACD or RSI not settled yet."])
    value = "up" if h > 0 and r > 50 else "down" if h < 0 and r < 50 else "mixed"
    slope = _num(hist.iloc[-1] - hist.iloc[-4]) if len(hist) >= 4 else None
    return _ok(ctx, loaded, timeframe, frame, value, {
        "macd_histogram": h, "rsi": r, "histogram_change_3": slope,
        "histogram_trend": None if slope is None else ("rising" if slope > 0 else "falling" if slope < 0 else "flat"),
    })


MTF_SETS = {
    "all": ("15m", "1h", "4h", "1D", "1W"),
    "intraday": ("15m", "1h", "4h"),
    "swing": ("1h", "4h", "1D"),
    "position": ("4h", "1D", "1W"),
}


@signal(
    id="mtf.alignment", version=1, name="Multi-timeframe alignment", category="trend",
    output=OBSERVATION, unit="per-timeframe labels", scope=SCOPE_ASSET, timeframes=("1D",),
    requires=("candles", "signals"),
    calculation=("Evaluates trend.direction@1 and momentum.direction@1 on each timeframe of the chosen set and lists "
                 "them side by side, with counts of up/down/mixed, the timeframes whose trend disagrees with the "
                 "next larger one, and the timeframes where momentum opposes trend (possible transition)."),
    interpretation=("Shows where timeframes agree and where they conflict. There is deliberately no single alignment "
                    "score: agreement is descriptive, not evidence of a future move."),
    limitations=("Intraday candles come from Yahoo (15m: about 60 days, 1h/4h: about 2 years). A timeframe that cannot "
                 "be loaded is listed as missing, not dropped silently. Trend and momentum share price inputs, so they "
                 "are not independent confirmations."),
    params={"set": Param("all", "choice", choices=tuple(MTF_SETS), doc="which timeframes to compare")},
)
def mtf_alignment(ctx, timeframe, params):
    from .engine import evaluate

    rows, latest_close = [], None
    for tf in MTF_SETS[params["set"]]:
        t_ref = SignalRef.make(REGISTRY.get("trend.direction", 1), tf)
        m_ref = SignalRef.make(REGISTRY.get("momentum.direction", 1), tf)
        got = evaluate([t_ref, m_ref], ctx)
        t, m = got[t_ref.instance_key], got[m_ref.instance_key]
        rows.append({"timeframe": tf, "trend": t.value if t.status == OK else None,
                     "momentum": m.value if m.status == OK else None,
                     "status": t.status if t.status != OK else m.status,
                     "observed_at": t.observed_at, "trend_evidence": t.evidence, "momentum_evidence": m.evidence,
                     "notes": t.notes + m.notes})
        if t.available_at and (latest_close is None or t.available_at > latest_close):
            latest_close = t.available_at
    usable = [r for r in rows if r["trend"]]
    if len(usable) < 2:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, evidence={"timeframes": rows},
                            notes=["Fewer than two timeframes could be read."])
    counts = {k: sum(r["trend"] == k for r in usable) for k in ("up", "down", "mixed")}
    conflicts = []
    for small, big in zip(usable, usable[1:]):
        if {small["trend"], big["trend"]} == {"up", "down"}:
            conflicts.append(f"{small['timeframe']} trend {small['trend']} vs {big['timeframe']} {big['trend']}")
    transitions = [r["timeframe"] for r in usable
                   if {r["trend"], r["momentum"]} == {"up", "down"}]
    summary = f"Trend up on {counts['up']} of {len(usable)}, down on {counts['down']}, mixed on {counts['mixed']}"
    return SignalResult(
        ref={}, subject=ctx.subject, status=OK, confirmation=CONFIRMED,
        value={"timeframes": [{k: r[k] for k in ("timeframe", "trend", "momentum", "status")} for r in rows],
               "trend_counts": counts, "conflicts": conflicts, "momentum_against_trend": transitions,
               "summary": summary},
        observed_at=max((r["observed_at"] for r in usable if r["observed_at"]), default=None),
        available_at=latest_close, evidence={"timeframes": rows},
        provenance=[YAHOO], notes=[r["timeframe"] + ": " + "; ".join(r["notes"]) for r in rows if r["notes"]],
    )


# ============================================================================ divergences

# v2 (19 Dec 2026, quant review): the oscillator is worked out inside the signal from the last W closed candles only,
# so a run over the whole history and a run over the live app's window read identical inputs at the same moment
# (v1 read the frame's RSI and MACD columns, worked out on whatever history was loaded: AAPL closed at the same price
# on 15 and 16 May 2023, the two RSI values differed by 3e-10 between runs, and the swing was dated a day apart).
# W = settle + lookback + max_gap + left + right + near, capped at WINDOW_CAP (the smallest live window: shares on the
# daily chart hold about 512 candles). With less history than W, all of it is used (both runs then hold all of it).
OSC_SETTLE = {"rsi": 300, "macd_histogram": 300, "macd_line": 300, "wavetrend": 150}
WINDOW_CAP = 500
NEAR = 2


def window_len(params: dict) -> int:
    need = (OSC_SETTLE[params["oscillator"]] + params["lookback"] + params["max_gap"] + params["left"]
            + params["right"] + NEAR)
    return min(WINDOW_CAP, need)


def _sig9(series):
    """Rounded to 9 significant figures, so values equal to machine noise compare as a tie (the earlier bar wins)."""
    import numpy as np
    arr = series.to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        mag = np.where(np.isfinite(arr) & (arr != 0), np.floor(np.log10(np.abs(arr))), 0)
        out = np.round(arr / 10 ** (mag - 8)) * 10 ** (mag - 8)
    return series.__class__(np.where(np.isfinite(arr), out, np.nan), index=series.index)


def _oscillator(frame, which: str):
    """The oscillator worked out from this frame's own candles (no columns computed on other history)."""
    close = frame["close"]
    if which == "rsi":
        return ta_core.rsi(close, 14)
    if which in ("macd_histogram", "macd_line"):
        line = ta_core.ema(close, 12) - ta_core.ema(close, 26)
        return line if which == "macd_line" else line - ta_core.ema(line, 9)
    return _wavetrend_line(frame)


def _divergence(ctx, timeframe, params, osc_name, osc_series_fn, minimum=60):
    frame, loaded, failed = closed_candles(ctx, timeframe, minimum)
    if failed:
        return failed
    frame = frame.iloc[-window_len(params):]
    osc = osc_series_fn(frame)
    osc = None if osc is None else _sig9(osc)
    if osc is None or osc.dropna().empty:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[f"{osc_name} not available."])
    found = sw.divergences(frame["high"], frame["low"], frame["close"], osc, params["left"], params["right"],
                           params["min_gap"], params["max_gap"], active_bars=params["active_bars"])
    lookback_start = max(0, len(frame) - params["lookback"])

    def stamp(event):
        out = dict(event)
        out["price_pivots"] = [{**p, "time": iso(frame.index[p["index"]])} for p in event["price_pivots"]]
        out["indicator_pivots"] = [{**p, "time": iso(frame.index[p["index"]])} for p in event["indicator_pivots"]]
        if "confirmed_index" in event:
            out["confirmed_at"] = _when(ctx, loaded, timeframe, frame, event["confirmed_index"])[1]
        if event.get("invalidated_index") is not None:
            out["invalidated_at"] = _when(ctx, loaded, timeframe, frame, event["invalidated_index"])[1]
        if "expires_index" in event:
            n = len(frame)
            out["active_window_candles"] = params["active_bars"]
            out["expires_after_candles"] = event["expires_index"] - (n - 1) if event["expires_index"] > n - 1 else 0
            if event["status"] == "expired":
                out["expired_at"] = _when(ctx, loaded, timeframe, frame, event["expires_index"])[1]
        for key in ("confirmed_index", "invalidated_index", "expires_index"):
            out.pop(key, None)
        for p in out["price_pivots"] + out["indicator_pivots"]:
            p.pop("index", None)
        return out

    # 13 Dec 2026 (group 4): answers a rule can use, as candles ago (0 = confirmed on the last closed candle,
    # `lookback` = none still standing in the window): each kind of divergence that is confirmed and not broken
    last = len(frame) - 1
    standing = [e for e in found["events"] if e["confirmed_index"] >= lookback_start and e["status"] == "confirmed"]

    def ago(types):
        hits = [last - e["confirmed_index"] for e in standing if e["type"] in types]
        return int(min(hits)) if hits else int(params["lookback"])
    kinds = {f"{k}_ago": ago({k}) for k in ("regular_bullish", "hidden_bullish", "regular_bearish", "hidden_bearish")}
    kinds.update(bullish_ago=ago({"regular_bullish", "hidden_bullish"}), bearish_ago=ago({"regular_bearish", "hidden_bearish"}))
    recent = [stamp(e) for e in found["events"] if e["confirmed_index"] >= lookback_start]
    developing = [stamp(e) for e in found["developing"]]
    active = [e for e in recent if e["status"] == "confirmed"]
    value = {"events": recent, "active": active[-4:], "developing": developing, **kinds}
    return _ok(ctx, loaded, timeframe, frame, value,
               {"oscillator": osc_name, "candles_scanned": len(frame) - lookback_start, "swing_rule": params},
               notes=["Developing divergences can still disappear; they are listed separately."] if developing else [])


DIV_PARAMS = {
    **PIVOT_PARAMS,
    "min_gap": Param(5, "int", 2, 50, doc="fewest bars between the two swings"),
    # v2 (19 Dec 2026, quant review): at most 80 and 200, so the 500-candle window always leaves the oscillator at
    # least about 180 candles to settle before the oldest swing it reads
    "max_gap": Param(60, "int", 10, 80, doc="most bars between the two swings"),
    "lookback": Param(150, "int", 20, 200, doc="candles back to report confirmed divergences"),
    "active_bars": Param(30, "int", 5, 200, doc="candles a confirmed divergence stays active before it expires"),
}
DIV_TEXT = dict(
    output=EVENTS, unit="events", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",), category="momentum",
    interpretation=("Regular divergence: price makes a new extreme the indicator does not confirm (possible exhaustion). "
                    "Hidden divergence: price holds a higher low / lower high while the indicator overshoots (possible "
                    "continuation). Each event lists the price and indicator swing points, when it was confirmed, the "
                    "confirmation delay and the price that invalidates it. Not a trade signal by itself."),
    limitations=("Confirmation needs `right` closed candles after the swing, so events arrive late by design. In strong "
                 "trends regular divergences can repeat many times before any turn. Swing settings change what counts."),
    polarity="bullish types point up, bearish types point down (descriptive)",
)


# 13 Dec 2026 (group 4): one Divergence. RSI divergence, MACD divergence and the per-timeframe part of "Divergence
# across timeframes" were the same method on a different indicator; the indicator is now a setting. Reading it on
# several timeframes at once is a Group (the same signal on each timeframe, counted).
OSCILLATORS = {
    "rsi": ("RSI(14)", lambda f: _oscillator(f, "rsi")),
    "macd_histogram": ("MACD histogram", lambda f: _oscillator(f, "macd_histogram")),
    "macd_line": ("MACD line", lambda f: _oscillator(f, "macd_line")),
    "wavetrend": ("WaveTrend (WT2)", lambda f: _oscillator(f, "wavetrend")),
}


def _wavetrend_line(frame):
    from .signals_oscillators import wavetrend       # the Sonar's WaveTrend (9, 12, 3), its slow line
    return wavetrend(frame)["wt2"]


@signal(id="ta.divergence", version=2, name="Divergence", params={
    **DIV_PARAMS, "oscillator": Param("rsi", "choice", choices=tuple(OSCILLATORS),
                                      doc="the momentum line compared with price swings: RSI(14), the MACD(12,26,9) "
                                          "histogram or line, or the Sonar's WaveTrend")},
    **DIV_TEXT, calculation=(
    "Confirmed swing lows/highs (pivot rule, left/right bars). For consecutive swings of the same kind, min_gap..max_gap "
    "bars apart, take the oscillator's lowest/highest value within 2 bars of each swing (never past the confirmation "
    "bar). The oscillator is RSI(14) (default), the MACD(12,26,9) histogram or line, or WaveTrend's slow line (WT2). "
    "Regular bullish: lower price low, higher oscillator low. Hidden bullish: higher price low, lower oscillator low. "
    "Regular bearish: higher price high, lower oscillator high. Hidden bearish: lower price high, higher oscillator "
    "high. Confirmed when the second swing is confirmed; invalidated by a close beyond the second swing's price within "
    "the next active_bars candles, otherwise expired after active_bars candles (active until then). bullish_ago / "
    "bearish_ago (and each of regular_bullish_ago, hidden_bullish_ago, regular_bearish_ago, hidden_bearish_ago) = "
    "candles since the latest such divergence still standing was confirmed; `lookback` when there is none. Needs 60 closed "
    "candles (80 with WaveTrend, which takes about 30 to settle). Several "
    "timeframes at once: a Group of this signal on each timeframe. v2 (19 Dec 2026): the oscillator is worked out "
    "from the last W closed candles only (W = 300 for RSI and MACD, 150 for WaveTrend, plus lookback + max_gap + "
    "left + right + 2, at most 500; all of the history when there is less), and its values are rounded to 9 "
    "significant figures before the swings are picked, so the same moment always gives the same swings."))
def divergence(ctx, timeframe, params):
    name, series = OSCILLATORS[params["oscillator"]]
    # WaveTrend needs about 30 candles to settle and two swings can be 60 apart: 80 candles, as the old
    # across-timeframes signal required.
    return _divergence(ctx, timeframe, params, name, series,
                       minimum=80 if params["oscillator"] == "wavetrend" else 60)


# ============================================================================ structure and zones

@signal(
    id="structure.swings", version=1, name="Market structure", category="structure",
    output=OBSERVATION, unit="price", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={**PIVOT_PARAMS, "count": Param(6, "int", 2, 30, doc="recent confirmed swings to list")},
    calculation=("Confirmed swing highs and lows (pivot rule). Each is labelled against the previous swing of the same "
                 "kind: HH/LH for highs, HL/LL for lows (EH/EL when equal). Structure is up when the latest high is HH "
                 "and the latest low HL, down for LH and LL, otherwise mixed. The current unconfirmed extremes are "
                 "listed separately as tentative swings. below_last_high_pct = (last swing high − close) / last swing "
                 "high × 100 (negative: above it); above_last_low_pct = (close − last swing low) / last swing low × 100 "
                 "(negative: below it); the _atr answers are the same distances in ATR(14) (Wilder)."),
    interpretation="The sequence of confirmed swing points and what they say about structure on this timeframe.",
    limitations="Swings are confirmed `right` candles late. Small swing settings give noisy structure on low timeframes.",
)
def structure_swings(ctx, timeframe, params):
    frame, loaded, failed = closed_candles(ctx, timeframe, 30)
    if failed:
        return failed
    labelled = sw.label_swings(sw.pivots(frame["high"], frame["low"], params["left"], params["right"]))
    if len([p for p in labelled if p["label"]]) < 2:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["Too few confirmed swings."])
    state = sw.structure_state(labelled)
    recent = [{"kind": p["kind"], "label": p["label"], "price": p["price"], "time": iso(frame.index[p["index"]]),
               "confirmed_at": _when(ctx, loaded, timeframe, frame, p["confirmed_index"])[1]}
              for p in labelled[-params["count"]:]]
    tentative = []
    for kind in ("high", "low"):
        cand = sw.candidate(frame["high"], frame["low"], kind, params["left"], params["right"])
        if cand:
            tentative.append({"kind": kind, "price": cand["price"], "time": iso(frame.index[cand["index"]]),
                              "bars_to_confirm": cand["bars_to_confirm"]})
    last_high = next((p for p in reversed(labelled) if p["kind"] == "high"), None)
    last_low = next((p for p in reversed(labelled) if p["kind"] == "low"), None)
    close = float(frame["close"].iloc[-1])
    from .signals_candles import wilder_atr
    atr = _num(wilder_atr(frame, 14).iloc[-1])

    def gap(level, sign):        # sign +1: close above the level; -1: close below it (13 Dec 2026, group 4)
        if not level:
            return None, None
        d = sign * (close - level)
        return round(d / level * 100, 6), (round(d / atr, 6) if atr else None)

    above_low_pct, above_low_atr = gap(last_low and last_low["price"], 1)
    below_high_pct, below_high_atr = gap(last_high and last_high["price"], -1)
    value = {"structure": state, "swings": recent, "tentative": tentative,
             "last_swing_high": last_high and last_high["price"], "last_swing_low": last_low and last_low["price"],
             "close": close, "below_last_high_pct": below_high_pct, "below_last_high_atr": below_high_atr,
             "above_last_low_pct": above_low_pct, "above_last_low_atr": above_low_atr}
    return _ok(ctx, loaded, timeframe, frame, value, {"swing_rule": {"left": params["left"], "right": params["right"]},
                                                      "swings_found": len(labelled)})


@signal(
    id="structure.breaks", version=1, name="Structure breaks (BOS / CHoCH)", category="structure",
    output=EVENTS, unit="events", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={**PIVOT_PARAMS, "lookback": Param(150, "int", 20, 1000, doc="candles back to report breaks")},
    calculation=("Walking forward candle by candle with only the swings confirmed before that candle: a close above the "
                 "latest swing high is a bullish break, a close below the latest swing low a bearish break. It is a "
                 "break of structure (BOS) when it continues the existing structure, and a potential change of "
                 "character (CHoCH) when it goes against it. Each swing level counts once."),
    interpretation="Where price closed through recent structure, and whether that continued or challenged it.",
    limitations="A CHoCH is only a potential change; many fail. Wicks through a level without a close do not count.",
    polarity="bullish breaks point up",
)
def structure_breaks(ctx, timeframe, params):
    frame, loaded, failed = closed_candles(ctx, timeframe, 30)
    if failed:
        return failed
    events = sw.structure_breaks(frame["high"], frame["low"], frame["close"], params["left"], params["right"])
    start = max(0, len(frame) - params["lookback"])
    out = [{"kind": e["kind"], "direction": e["direction"], "level": e["level"], "structure_before": e["structure_before"],
            "time": iso(frame.index[e["index"]]), "confirmed_at": _when(ctx, loaded, timeframe, frame, e["index"])[1],
            "swing_time": iso(frame.index[e["swing_index"]])}
           for e in events if e["index"] >= start]
    return _ok(ctx, loaded, timeframe, frame, {"events": out, "latest": out[-1] if out else None},
               {"swing_rule": {"left": params["left"], "right": params["right"]}})


@signal(
    id="levels.zones", version=1, name="Support and resistance zones", category="structure",
    output=LEVELS, unit="price", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={**PIVOT_PARAMS,
            "lookback": Param(300, "int", 50, 2000, doc="candles back to collect swing points"),
            "width_atr": Param(0.5, "float", 0.1, 3.0, doc="swings within this many ATRs of each other form one zone"),
            "min_touches": Param(2, "int", 1, 10, doc="fewest swing points for a zone"),
            "per_side": Param(3, "int", 1, 10, doc="most zones kept above and below price"),
            "max_width_mult": Param(2.0, "float", 1.0, 10.0,
                                    doc="a zone spans at most this many grouping widths (convention, not tuned)")},
    calculation=("Confirmed swing points from the lookback are sorted by price and grouped while neighbours are within "
                 "width_atr x ATR(14), and no group grows wider than max_width_mult times that (default 2, a convention). Each group with at least min_touches swings is a zone spanning their prices. The "
                 "strongest per_side zones above (resistance) and below (support) the last close are kept: most "
                 "touches first, then most recent. Each zone gives its distance from price in price, % and ATRs, "
                 "the latest close through it and any retest after that. Swings in groups below min_touches and zones beyond "
                 "per_side are kept in the evidence (ungrouped_swings, other_zones), not discarded."),
    interpretation=("Price areas where swings have repeatedly turned. Values are real prices, not scores. For levels "
                    "built from traded volume, see Levels made by trading (volume profile, anchored VWAP)."),
    limitations=("Zones from few touches are weak; they are dropped below min_touches. No volume information "
                 "(see Levels made by trading). A zone far from price may be irrelevant for the current trade."),
)
def level_zones(ctx, timeframe, params):
    frame, loaded, failed = closed_candles(ctx, timeframe, 60)
    if failed:
        return failed
    atr = _num(frame["atr"].iloc[-1]) if "atr" in frame.columns else None
    if not atr:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["ATR not available."])
    found = sw.zones(frame["high"], frame["low"], frame["close"], atr, params["left"], params["right"],
                     params["lookback"], params["width_atr"], params["min_touches"], params["per_side"],
                     params["max_width_mult"])

    def stamp(z):
        z = dict(z)
        z["last_touch"] = iso(frame.index[z.pop("last_touch_index")])
        z["swing_times"] = [iso(frame.index[i]) for i in z.pop("swing_indexes", [])]
        for key in ("broken_index", "retest_index"):
            idx = z.pop(key)
            z[key.replace("_index", "_at")] = None if idx is None else _when(ctx, loaded, timeframe, frame, idx)[1]
        return z

    value = {side: [stamp(z) for z in found[side]] for side in ("support", "resistance", "at_price")}
    value["close"] = float(frame["close"].iloc[-1])
    value["atr"] = atr
    evidence = {
        "tolerance": found["tolerance"], "max_width": found["max_width"],
        "swings_considered": found["swings_considered"],
        "ungrouped_swings": [{"kind": p["kind"], "price": p["price"], "time": iso(frame.index[p["index"]])}
                             for p in found["ungrouped_swings"]],
        "other_zones": [stamp(z) for z in found["other_zones"]],
    }
    return _ok(ctx, loaded, timeframe, frame, value, evidence)


# ============================================================================ regime evidence

from .signals_basic import efficiency_ratio   # noqa: E402 (moved with Regime (ADX), 13 Dec 2026)


# Regime evidence (regime.observation) was split up on 13 Dec 2026 (group 4): its trending / ranging, ADX and
# straightness answers are Regime (ADX)'s, its direction is Trend direction's, ATR % and its percentile are
# Volatility vs its average's, and band width, its percentile and the squeeze are the Bollinger Bands signal's.


# ============================================================================ volume

def chaikin_money_flow(frame: pd.DataFrame, length: int = 20) -> pd.Series:
    """CMF: sum over `length` candles of money-flow volume divided by the sum of volume.
    Money-flow multiplier = ((close - low) - (high - close)) / (high - low); 0 when high == low."""
    span = (frame["high"] - frame["low"]).replace(0, np.nan)
    multiplier = (((frame["close"] - frame["low"]) - (frame["high"] - frame["close"])) / span).fillna(0.0)
    volume = frame["volume"].astype(float)
    return (multiplier * volume).rolling(length).sum() / volume.rolling(length).sum().replace(0, np.nan)


@signal(
    id="volume.cmf", version=1, name="Chaikin Money Flow", category="volume",
    output=NUMERIC, unit="ratio (-1..+1)", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={"length": Param(20, "int", 5, 100, doc="candles summed")},
    calculation=("CMF(length) = sum of ((close-low)-(high-close))/(high-low) x volume over `length` closed candles, "
                 "divided by the sum of volume. Above 0: closes tend to sit near the highs on volume."),
    interpretation=("Where candles close within their range, weighted by volume. Unlike OBV (whole-candle direction) it "
                    "uses the close's position in the range, so it can differ from price direction. The coverage audit "
                    "found it more distinct from the existing readings than OBV; predictive value is unproven."),
    limitations="Gaps between candles are ignored. Crypto volume differs by venue; zero-volume candles are skipped.",
)
def volume_cmf(ctx, timeframe, params):
    frame, loaded, failed = closed_candles(ctx, timeframe, params["length"] + 5)
    if failed:
        return failed
    if no_volume(frame, -params["length"]):
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[NO_VOLUME])
    cmf = chaikin_money_flow(frame, params["length"])
    value = _num(cmf.iloc[-1])
    obv_dir = None
    if "obv" in frame.columns and len(frame) > params["length"]:
        obv_dir = "up" if frame["obv"].iloc[-1] > frame["obv"].iloc[-params["length"]] else "down"
    return _ok(ctx, loaded, timeframe, frame, None if value is None else round(value, 4),
               {"cmf_5_candles_ago": _num(cmf.iloc[-6]) if len(cmf) > 6 else None,
                "obv_direction_same_window": obv_dir})


@signal(
    id="volume.mfi", version=1, name="Money Flow Index", category="volume",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={"length": Param(14, "int", 5, 100, doc="candles summed"),
            "upper": Param(80, "int", 50, 95, doc="overbought at or above"),
            "lower": Param(20, "int", 5, 50, doc="oversold at or below")},
    calculation=("TradingView's ta.mfi(hlc3, length) on closed candles: typical price = (high + low + close) / 3; money "
                 "flow = typical price x volume, positive when the typical price rose from the candle before, negative "
                 "when it fell, neither when unchanged; mfi = 100 - 100 / (1 + positive sum / negative sum) over "
                 "`length` candles (100 when nothing fell). zone = overbought at or above `upper`, oversold at or below "
                 "`lower`, otherwise neutral."),
    interpretation=("A volume-weighted RSI: whether money has been flowing in on rising candles or out on falling "
                    "ones. Overbought is not a sell signal: in strong trends (often crypto) it can stay overbought for "
                    "weeks. Descriptive."),
    limitations=("Needs volume on every candle: Unknown for forex and for any window with a candle without volume. "
                 "Yahoo's crypto volume is in dollars, so price counts twice: the zones still work, but the value won't "
                 "match TradingView exactly on coins. Unknown on commodities: trading moves from one futures contract to the next."),
)
def volume_mfi(ctx, timeframe, params):
    n = params["length"]
    frame, loaded, failed = closed_candles(ctx, timeframe, n + 1)
    if failed:
        return failed
    if is_commodity(ctx):
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[CONTRACT_VOLUME])
    if params["upper"] <= params["lower"]:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT,
                            notes=["The overbought level must be above the oversold level."])
    window = frame["volume"].iloc[-n:].astype(float)
    if window.isna().any() or (window <= 0).any():
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[NO_VOLUME])
    value = _num(ta_core.mfi(frame, n).iloc[-1])
    if value is None:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["No money moved in the window."])
    zone = ("overbought" if value >= params["upper"] else "oversold" if value <= params["lower"] else "neutral")
    return _ok(ctx, loaded, timeframe, frame, {"mfi": round(value, 2), "zone": zone}, dict(params))


COMPARE = ("recent", "time_of_day", "cumulative")
TOD_DAYS, TOD_MIN_DAYS, TOD_MIN_WEEKEND = 20, 10, 6


@signal(
    id="volume.relative", version=1, name="Relative volume", category="volume",
    output=NUMERIC, unit="x average", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={"compare": Param("recent", "choice", choices=COMPARE, added_later=True,
                             doc="recent: the last 20 candles; time_of_day: the same time on recent trading days; "
                                 "cumulative: today's volume so far against the usual by this time")},
    calculation=("recent (default): volume of the last closed candle divided by the 20-candle average volume (the "
                 "existing volume_ratio). time_of_day (intraday only): the last candle's volume divided by the median "
                 "volume of the candle at the same time of the trading day (counted from the session open, local "
                 "exchange time; signal_library/sessions.py) on the prior 20 trading days. cumulative (intraday only): "
                 "today's volume up to and including the last candle divided by the median of the same running total "
                 "at the same time on the prior 20 trading days. Today and early-close days are left out; crypto "
                 "compares weekdays with weekdays and weekends with weekends; at least 10 such days are needed (6 for "
                 "crypto weekends)."),
    interpretation=("How busy trading is compared with usual. 2.0 = twice the normal volume. On intraday candles "
                    "the time-of-day comparisons stop the busy open and close looking like surges; day traders use "
                    "the running total (cumulative)."),
    limitations=("recent on intraday share candles is high at the open on most days. Crypto volume varies by data "
                 "venue. The time-of-day comparisons are Unknown on commodities "
                 "(trading moves from one futures contract to the next) and on forex (no volume)."),
)
def volume_relative(ctx, timeframe, params):
    compare = params.get("compare", "recent")
    if compare != "recent":
        return _volume_by_time(ctx, timeframe, compare)
    frame, loaded, failed = closed_candles(ctx, timeframe, 25)
    if failed:
        return failed
    if no_volume(frame, -20):
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[NO_VOLUME])
    ratio = _num(frame["volume_ratio"].iloc[-1]) if "volume_ratio" in frame.columns else None
    if ratio is None:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["No volume average yet."])
    return _ok(ctx, loaded, timeframe, frame, round(ratio, 3),
               {"volume": _num(frame["volume"].iloc[-1]), "average_20": _num(frame.get("vol_sma_20", pd.Series([None])).iloc[-1])})


def _volume_by_time(ctx, timeframe, compare):
    """Relative volume against the same time of the trading day on the prior trading days (18 Dec 2026)."""
    from . import sessions
    from .signals_levels import market_and_session
    if timeframe not in ("15m", "30m", "1h"):
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT,
                            notes=["The time-of-day comparisons are for 15-minute to 1-hour candles."])
    if is_commodity(ctx):
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[CONTRACT_VOLUME])
    market, s = market_and_session(ctx)
    if s is None:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["No session times for this asset."])
    frame, loaded, failed = closed_candles(ctx, timeframe, 25)
    if failed:
        return failed
    if no_volume(frame, 0):
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[NO_VOLUME])
    days = sessions.trading_day(frame.index, s)
    keep = days.notna()
    if not keep.iloc[-1]:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT,
                            notes=["The last closed candle is outside the trading session."])
    idx = frame.index if frame.index.tz is not None else frame.index.tz_localize("UTC")
    local = idx.tz_convert(s.tz)
    start = (s.first_open or s.day_end)
    slot = pd.Series(((local.hour * 60 + local.minute) - (start.hour * 60 + start.minute)) % 1440, index=frame.index)
    vol = frame["volume"].astype(float)
    today = days.iloc[-1]
    weekend = market == "crypto" and today.weekday() >= 5
    earlier = sorted({d for d in days[keep] if d < today})
    if market == "crypto":
        earlier = [d for d in earlier if (d.weekday() >= 5) == weekend]
    earlier = [d for d in earlier if sessions.early_close(s, d) is None][-TOD_DAYS:]
    need = TOD_MIN_WEEKEND if weekend else TOD_MIN_DAYS
    now_slot = int(slot.iloc[-1])
    past = []
    for d in earlier:
        on = (days == d)
        if compare == "time_of_day":
            hit = vol[on & (slot == now_slot)]
            if len(hit):
                past.append(float(hit.iloc[0]))
        else:
            upto = vol[on & (slot <= now_slot)]
            if len(upto):
                past.append(float(upto.sum()))
    if len(past) < need:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT,
                            notes=[f"{len(past)} earlier trading days with this time slot; {need} needed."])
    usual = float(np.median(past))
    mine = float(vol.iloc[-1]) if compare == "time_of_day" else float(vol[(days == today) & (slot <= now_slot)].sum())
    if not usual:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["No usual volume at this time."])
    return _ok(ctx, loaded, timeframe, frame, round(mine / usual, 3),
               {"compare": compare, "volume": mine, "usual_median": usual, "days_compared": len(past),
                "session": s.name})

