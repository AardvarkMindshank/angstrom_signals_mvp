"""
First signals: thin wrappers over calculations the app already has, to prove the interface.
They add no new formulas: direction uses regime._direction and regime uses regime.regime_series.
"""

from __future__ import annotations

import pandas as pd

import chart_data
import regime as regime_rules

from .context import confirmed_frame
from .core import (
    CATEGORY, CONFIRMED, DIRECTION, INSUFFICIENT, MISSING, OBSERVATION, OK, SCOPE_ASSET, TIMEFRAMES,
    Param, SignalResult, iso, keep, signal,
)

YAHOO = "Yahoo Finance candles (via chart_data)"


def closed_candles(ctx, timeframe: str, minimum: int):
    """(frame of closed candles, loaded dict, failure result or None)."""
    loaded = ctx.candles(timeframe)
    if loaded.get("error"):
        return None, loaded, SignalResult(ref={}, subject=ctx.subject, status=MISSING, notes=[loaded["error"]])
    frame = confirmed_frame(loaded)
    if frame is None or len(frame) < minimum:
        have = 0 if frame is None else len(frame)
        return None, loaded, SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT,
                                          notes=[f"{have} closed {timeframe} candles; {minimum} needed."])
    return frame, loaded, None


NO_VOLUME = "No volume for this asset."


def no_volume(frame, start: int = 0) -> bool:
    """True when the candles from `start` carry no volume at all (forex in our prices: Yahoo reports 0). A volume-based
    signal then answers Unknown with NO_VOLUME rather than a value from zeros (13 Dec 2026)."""
    if frame is None or "volume" not in frame.columns:
        return True
    return float(frame["volume"].iloc[start:].astype(float).fillna(0.0).abs().sum()) <= 0


def bar_times(ctx, loaded: dict, timeframe: str, start) -> tuple[str, str]:
    """observed_at = candle start; available_at = when that candle closed."""
    kind = "crypto" if ctx.kind == "crypto" else "equity"
    end = chart_data.candle_end(pd.Timestamp(start), timeframe, kind, loaded.get("session"))
    return iso(start), iso(end)


@signal(
    id="trend.direction", version=1, name="Trend direction", category="trend",
    output=DIRECTION, unit="label", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    calculation=("On the last closed candle: up when close > SMA 50 > SMA 200, down when close < SMA 50 < SMA 200, "
                 "otherwise mixed. Without SMA 200 yet, close against SMA 50 decides. The asset page's Regime box "
                 "reads this direction."),
    interpretation=("Which way the moving-average stack points on this timeframe: up when price is above its 50 average "
                    "and the 50 above the 200, down when both are the other way round, otherwise mixed (for example "
                    "price above the 50 while the 50 is still below the 200). Descriptive."),
    limitations=("Moving averages lag; after a sharp reversal this stays on the old direction for a while. Whether the "
                 "averages are rising is not checked. With fewer than 200 candles, price against the 50 average only."),
    polarity="up = price above its 50 average and the 50 above the 200", max_age_bars=3,
)
def trend_direction(ctx, timeframe, params):
    frame, loaded, failed = closed_candles(ctx, timeframe, 50)
    if failed:
        return failed
    last = frame.iloc[-1]
    direction = regime_rules._direction(last.get("close"), last.get("sma_50"), last.get("sma_200"))
    observed, available = bar_times(ctx, loaded, timeframe, frame.index[-1])
    return SignalResult(
        ref={}, subject=ctx.subject, status=OK, confirmation=CONFIRMED, value=direction,
        observed_at=observed, available_at=available,
        evidence={"close": float(last["close"]), "sma_50": _num(last.get("sma_50")), "sma_200": _num(last.get("sma_200"))},
        provenance=[loaded.get("source") or YAHOO],
    )


@signal(
    id="regime.state", version=1, name="Regime (ADX)", category="regime",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    calculation=("ADX(14) >= 25 trending, < 20 ranging, otherwise transitional; a new state is accepted after it "
                 "holds for `confirm` closed candles in a row (state). change_pending = yes when the latest ADX already "
                 "falls in a different band (trending >= 25, transitional 20-25, ranging < 20) from the confirmed "
                 "state but has not yet held `confirm` candles; it often flips back: a heads-up, not a change. adx "
                 "and its change over 5 candles; candles_in_state = closed candles since the state was confirmed, "
                 "counted within the last 120 (120 means at least that long); straightness = Kaufman's efficiency "
                 "ratio over 20 candles (net move / the sum of every candle's move: 0 = choppy, 1 = a straight "
                 "line). plus_di and minus_di: TradingView's ta.dmi(14, 14) (+DI, -DI); di_direction = up when +DI "
                 "exceeds -DI by more than 0.5, down when -DI exceeds +DI by more than 0.5, otherwise level; the DI "
                 "fields need 100 closed candles (Wilder smoothing settles slowly). "
                 "The asset page's Regime box reads this signal."),
    interpretation=("Trending or ranging on this timeframe, and how cleanly. di_direction: which side has pushed "
                    "harder; read it only when ADX is 20-25 or higher (on its own it flips often). Which way it trends "
                    "is Trend direction. ADX can still read strong after a sharp V-shaped turn while straightness "
                    "reads choppy. Descriptive."),
    limitations=("ADX thresholds are conventions; ADX says how strong a move is, not which way. ADX lags: it rises "
                 "late and stays high after a move ends."),
    params={"confirm": Param(3, "int", 1, 10, doc="closed candles a new state must hold before it is accepted")},
    polarity="describes the kind of market, not a direction",
)
def regime_state(ctx, timeframe, params):
    frame, loaded, failed = closed_candles(ctx, timeframe, 30)
    if failed:
        return failed
    table = regime_rules.regime_series(frame.iloc[-120:], confirm=params["confirm"])
    if table.empty or table["state"].iloc[-1] is None:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["ADX not available yet."])
    observed, available = bar_times(ctx, loaded, timeframe, frame.index[-1])
    changes = table["state"].ne(table["state"].shift()).cumsum()
    held = int((changes == changes.iloc[-1]).sum())
    adx = frame["adx"]
    state = table["state"].iloc[-1]
    straight = efficiency_ratio(frame["close"], 20)
    value = {"state": state, "change_pending": table["raw"].iloc[-1] not in (None, state),
             "adx": _num(adx.iloc[-1]), "adx_change_5": _num(adx.iloc[-1] - adx.iloc[-6]) if len(adx) > 6 else None,
             "candles_in_state": held, "straightness": None if straight is None else round(straight, 3),
             **_di_fields(frame, ctx)}
    return SignalResult(
        ref={}, subject=ctx.subject, status=OK, confirmation=CONFIRMED, value=value,
        observed_at=observed, available_at=available,
        evidence={"raw_state_now": table["raw"].iloc[-1],
                  "thresholds": {"trend_adx": regime_rules.TREND_ADX, "range_adx": regime_rules.RANGE_ADX}},
        provenance=[loaded.get("source") or YAHOO],
    )


DI_MIN_CANDLES = 100        # Wilder smoothing needs time to settle (phase 5 brief, A1)
DI_LEVEL_BAND = 0.5         # +DI and -DI closer than this: level


def _di_fields(frame: pd.DataFrame, ctx) -> dict:
    """+DI, -DI and which side is pushing harder (phase 5, 14 Dec 2026). Unknown (None) under DI_MIN_CANDLES closed
    candles."""
    plus, minus = frame.get("plus_di"), frame.get("minus_di")
    if plus is None or minus is None or len(frame) < DI_MIN_CANDLES:
        return {"plus_di": None, "minus_di": None, "di_direction": None}
    p, m = _num(plus.iloc[-1]), _num(minus.iloc[-1])
    if p is None or m is None:
        return {"plus_di": None, "minus_di": None, "di_direction": None}
    direction = "up" if p - m > DI_LEVEL_BAND else "down" if m - p > DI_LEVEL_BAND else "level"
    return {"plus_di": round(p, 2), "minus_di": round(m, 2), "di_direction": direction}


CONTRACT_VOLUME = "Unknown for commodities: trading moves from one futures contract to the next, so volumes can't be compared."
CONTRACT_HISTORY = "The history joining this commodity's futures contracts could not be read."


def is_commodity(ctx) -> bool:
    """Commodities read futures contracts joined one to the next (futures_rolls.py)."""
    try:
        import cf_markets
        return cf_markets.market_of(ctx.asset_id) == "commodity"
    except Exception:
        return False


def joined_from(ctx, frame: pd.DataFrame) -> pd.DataFrame | None:
    """A commodity's candles from the day its joined history is measured (futures_rolls.clean_from); None when that can't be read."""
    import futures_rolls

    try:
        first = pd.Timestamp(futures_rolls.clean_from(ctx.asset_id))
    except Exception:
        return None
    days = pd.DatetimeIndex(frame.index)
    return frame[(days.tz_localize(None) if days.tz is not None else days) >= first]


def joined_error(ctx, day, until) -> float:
    """Twice the likely error, as a share, of a commodity's price change from `day` to `until`: the switches between contracts in that time that could
    only be measured beside a fund or a later contract (futures_rolls.error_since). A change smaller than this can't be told from none."""
    import futures_rolls

    return 2 * futures_rolls.error_since(ctx.asset_id, day, until)


def efficiency_ratio(close: pd.Series, n: int) -> float | None:
    """Kaufman efficiency ratio: net move over n candles divided by the sum of every candle's move (0..1)."""
    if len(close) <= n:
        return None
    window = close.iloc[-(n + 1):]
    path = window.diff().abs().sum()
    if not path:
        return None
    return float(abs(window.iloc[-1] - window.iloc[0]) / path)


def _num(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return None if value != value else keep(value, 6)
