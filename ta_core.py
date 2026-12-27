"""
One copy of each basic indicator calculation (13 Dec 2026, signal fixes group 4, stage 1, approved by Angus).

Before this, the same building blocks were written out two or three times (three ATRs, two ways of starting an EMA,
three RSIs, two Stoch RSIs, three percentiles), giving slightly different numbers on short histories. Every signal,
the dashboard (scoring.py, signals_v2.py) and the chart now call these, so one rule gives one number everywhere.

The rules match TradingView, which members compare against:
    true range  the largest of high - low, |high - previous close|, |low - previous close| (first candle: high - low)
    ATR         ta.atr: Wilder's average of the true range, started from the simple average of the first `length`
                (identical to pandas_ta's atr, which the dashboard used)
    EMA         ta.ema: alpha 2 / (length + 1), started from the first value
    SMA         ta.sma
    RSI         ta.rsi: Wilder's averages (ta.rma, as for the ATR) of the rises and the falls,
                100 x rises / (rises + falls); 100 when there are no falls (flat prices too), as TradingView
    Stoch RSI   where the RSI sits in its own range over `stoch_length` candles, 0 to 100, smoothed into %K (SMA k)
                and %D (SMA d of %K)
    percentile  where today's value sits among the earlier values (today never counts against itself; ties count
                half), 0 to 100; the Trend, Stretch and Flow readings' validated rule (signals_v2). The Tides and
                the commodity drivers keep their own stored histories and rules for now (backlog).

ADX and the Bollinger bands are each worked out once only, in scoring.py (pandas_ta).

Pure functions of a price frame or series; no data loading, nothing tuned on outcomes. Certified (CODE_FILES).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd


def true_range(frame: pd.DataFrame) -> pd.Series:
    prev = frame["close"].shift(1)
    return pd.concat([frame["high"] - frame["low"], (frame["high"] - prev).abs(), (frame["low"] - prev).abs()],
                     axis=1).max(axis=1)


def wilder(series: pd.Series, length: int) -> pd.Series:
    """TradingView's ta.rma: the simple average of the first `length` values, then Wilder's smoothing."""
    values = pd.to_numeric(series, errors="coerce").astype(float)
    positions = np.flatnonzero(values.notna().to_numpy())
    out = pd.Series(np.nan, index=values.index)
    if len(positions) < length:
        return out
    start = int(positions[length - 1])                      # by position, so repeated timestamps are safe
    seeded = values.copy()
    seeded.iloc[:start] = np.nan
    seeded.iloc[start] = values.iloc[positions[:length]].mean()
    out.iloc[start:] = seeded.iloc[start:].ewm(alpha=1 / length, adjust=False).mean()
    return out


def atr(frame: pd.DataFrame, length: int = 14) -> pd.Series:
    """Average true range (TradingView's ta.atr)."""
    return wilder(true_range(frame), length)


def dmi(frame: pd.DataFrame, length: int = 14, adx_smoothing: int = 14) -> pd.DataFrame:
    """TradingView's ta.dmi: +DI, -DI and ADX with Wilder smoothing (phase 5, 14 Dec 2026). Up move = high - previous
    high, down move = previous low - low; +DM is the up move when it is larger than the down move and positive (else
    0), -DM likewise, so when they are equal neither counts. Columns plus_di, minus_di, adx."""
    up = frame["high"].diff()
    down = -frame["low"].diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0).where(up.notna())
    minus_dm = down.where((down > up) & (down > 0), 0.0).where(down.notna())
    tr = wilder(true_range(frame), length)
    plus = (100 * wilder(plus_dm, length) / tr).ffill()           # TradingView's fixnan
    minus = (100 * wilder(minus_dm, length) / tr).ffill()
    total = (plus + minus).replace(0, 1)
    adx = 100 * wilder((plus - minus).abs() / total, adx_smoothing)
    return pd.DataFrame({"plus_di": plus, "minus_di": minus, "adx": adx}, index=frame.index)


def mfi(frame: pd.DataFrame, length: int = 14) -> pd.Series:
    """TradingView's ta.mfi(hlc3, length) (phase 5, 14 Dec 2026). Typical price = (high + low + close) / 3; its money
    flow (typical price x volume) is positive when the typical price rose from the candle before, negative when it
    fell, neither when unchanged. 100 - 100 / (1 + positive sum / negative sum) over `length` candles; 100 when the
    negative sum is 0 and the positive sum isn't; NaN (Unknown) when both are 0."""
    typical = (frame["high"] + frame["low"] + frame["close"]) / 3
    flow = typical * frame["volume"].astype(float)
    change = typical.diff()
    up = flow.where(change > 0, 0.0).where(change.notna()).rolling(length).sum()
    down = flow.where(change < 0, 0.0).where(change.notna()).rolling(length).sum()
    out = 100 - 100 / (1 + up / down.replace(0, np.nan))
    out = out.where(~((down == 0) & (up > 0)), 100.0)
    return out.where(~((down == 0) & (up == 0)))


def donchian(frame: pd.DataFrame, length: int) -> pd.DataFrame:
    """The Donchian channel of the `length` closed candles before each candle (the candle itself is not in its own
    channel): columns high, low (phase 5, 14 Dec 2026)."""
    return pd.DataFrame({"high": frame["high"].rolling(length).max().shift(1),
                         "low": frame["low"].rolling(length).min().shift(1)}, index=frame.index)


def close_on_or_before(close: pd.Series, when) -> tuple[pd.Timestamp | None, float | None]:
    """(date, close) of the last candle on or before `when` (calendar-date look-backs, phase 5)."""
    earlier = close[close.index <= when].dropna()
    if earlier.empty:
        return None, None
    return earlier.index[-1], float(earlier.iloc[-1])


def month_end_closes(close: pd.Series, crypto: bool) -> pd.Series:
    """The close of each completed calendar month, dated on its last candle. The month of the newest candle counts
    only when it has ended: a later month's candle exists, or the newest candle is the month's last calendar day
    (crypto) or its last weekday (shares and forex: no weekday is left in the month)."""
    close = close.dropna()
    if close.empty:
        return close
    last = close.groupby([close.index.year, close.index.month]).tail(1)
    newest = close.index[-1]
    if crypto:
        ended = (newest + pd.Timedelta(days=1)).month != newest.month
    else:
        ended = (newest + pd.offsets.BDay(1)).month != newest.month
    if not ended:
        last = last[~((last.index.year == newest.year) & (last.index.month == newest.month))]
    return last


def ema(series: pd.Series, length: int) -> pd.Series:
    """TradingView's ta.ema: alpha 2 / (length + 1), started from the first value; shown from `length` values on."""
    return series.ewm(span=length, adjust=False, min_periods=length).mean()


def sma(series: pd.Series, length: int) -> pd.Series:
    return series.rolling(length, min_periods=length).mean()


def rsi(series: pd.Series, length: int = 14) -> pd.Series:
    """TradingView's ta.rsi: Wilder's averages (ta.rma) of the rises and the falls; from `length` changes on."""
    change = pd.to_numeric(series, errors="coerce").diff()
    rises = wilder(change.clip(lower=0), length)
    falls = wilder((-change.clip(upper=0)), length)
    out = 100 * rises / (rises + falls).replace(0, np.nan)
    return out.mask(falls == 0, 100.0).mask((rises == 0) & (falls > 0), 0.0).where(rises.notna())   # as TradingView


def stochastic(frame: pd.DataFrame, length: int = 14, smooth_k: int = 3, smooth_d: int = 3,
               source: str = "close") -> pd.DataFrame:
    """TradingView's slow Stochastic: %K = SMA(100 x (price - lowest low) / (highest high - lowest low), smooth_k)
    over `length` candles, %D = SMA(%K, smooth_d); price = the close, or OHLC4. No value while the range is zero."""
    price = ohlc4(frame) if source == "ohlc4" else frame["close"]
    lo = frame["low"].rolling(length, min_periods=length).min()
    hi = frame["high"].rolling(length, min_periods=length).max()
    raw = 100 * (price - lo) / (hi - lo).replace(0, np.nan)
    k = raw.rolling(smooth_k, min_periods=smooth_k).mean()
    return pd.DataFrame({"k": k, "d": k.rolling(smooth_d, min_periods=smooth_d).mean()}, index=frame.index)


def ohlc4(frame: pd.DataFrame) -> pd.Series:
    return (frame["open"] + frame["high"] + frame["low"] + frame["close"]) / 4


def stoch_rsi(source: pd.Series, rsi_length: int = 14, stoch_length: int = 14, k: int = 3,
              d: int = 3) -> pd.DataFrame:
    """Stoch RSI of `source`: %K and %D, 0 to 100."""
    r = rsi(source, rsi_length)
    low, high = r.rolling(stoch_length).min(), r.rolling(stoch_length).max()
    raw = 100 * (r - low) / (high - low).replace(0, np.nan)
    k_line = raw.rolling(k).mean()
    return pd.DataFrame({"k": k_line, "d": k_line.rolling(d).mean()}, index=source.index)


PERCENTILE_WINDOW = 252          # up to a year of earlier daily values
PERCENTILE_MIN_HISTORY = 60


def percentile_of(value, earlier: pd.Series, min_history: int = PERCENTILE_MIN_HISTORY) -> float | None:
    """Share (0-100) of the earlier values below `value`; ties count half. None with fewer than `min_history`."""
    try:
        today = float(value)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(today):
        return None
    past = pd.to_numeric(earlier, errors="coerce").dropna()
    if len(past) < min_history:
        return None
    below = (past < today).sum() + 0.5 * (past == today).sum()
    return float(100.0 * below / len(past))


def percentile(series: pd.Series, pos: int | None = None, window: int = PERCENTILE_WINDOW,
               min_history: int = PERCENTILE_MIN_HISTORY) -> float | None:
    """Where the value at `pos` (default: the last) sits among up to `window` earlier values."""
    if series is None or len(series) == 0:
        return None
    pos = len(series) - 1 if pos is None else (pos if pos >= 0 else len(series) + pos)
    start = max(0, pos - window)
    return percentile_of(series.iloc[pos], series.iloc[start:pos], min_history)


def rolling_percentile(series: pd.Series, window: int = PERCENTILE_WINDOW,
                       min_history: int = PERCENTILE_MIN_HISTORY) -> pd.Series:
    """percentile() for every position of `series` (NaN where there is too little earlier history)."""
    values = pd.to_numeric(series, errors="coerce").to_numpy(float)
    out = np.full(len(values), np.nan)
    for pos in range(len(values)):
        today = values[pos]
        if not np.isfinite(today):
            continue
        past = values[max(0, pos - window):pos]
        past = past[np.isfinite(past)]
        if len(past) >= min_history:
            out[pos] = 100.0 * ((past < today).sum() + 0.5 * (past == today).sum()) / len(past)
    return pd.Series(out, index=series.index)


def candles_ago(flags: pd.Series, lookback: int) -> int:
    """Candles since the last True in the last `lookback` rows (0 = the last row); `lookback` when there is none."""
    recent = flags.iloc[-lookback:].fillna(False).astype(bool).to_numpy()
    hits = np.flatnonzero(recent)
    return int(len(recent) - 1 - hits[-1]) if len(hits) else int(lookback)


SIG_FIGS = 10          # a 100-dollar price at 6 decimals has 9
PRICE_DIGITS = 6


def keep(value: float, digits: int = 6) -> float:
    """`value` rounded to `digits` decimals; at PRICE_DIGITS decimals or more (the precision prices are kept at), never to fewer
    than SIG_FIGS significant figures. 26 Dec 2026 (fixes register H4): a plain 6 decimals turned the prices of coins
    worth a fraction of a cent (Shiba Inu, Pepe, Bonk, BitTorrent) into one or two figures or 0, so their ATR read 0,
    the VWAP 0 and readings in ATR came back Unknown. Fewer decimals are asked for scale-free values (percentages,
    0-100 oscillators, ATR multiples) whose thresholds assume them (a stochastic's 20.01), so those stay as asked."""
    if digits < PRICE_DIGITS:
        return round(value, digits)
    if not math.isfinite(value):
        return value
    if value == 0 or abs(value) >= 1:        # 1 and above: 6 decimals already hold 7 figures or more, as before
        return round(value, digits)
    return round(value, max(digits, SIG_FIGS - 1 - math.floor(math.log10(abs(value)))))
