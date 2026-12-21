"""
The market's own cost of a trade, the same on any platform (Set test plan, docs/research/set_tests_plan_2026-12-21.md,
section 3; quant and trader reviews, 21 Dec 2026): half the bid-ask spread on entry and again on exit.

Spread: the Abdi-Ranaldo (2017) estimate from daily high, low and close. For each day t, with the mid-range
eta_t = (ln high_t + ln low_t) / 2 and c_t = ln close_t, the day pair's term is 4 (c_t - eta_t)(c_t - eta_t+1); a
month's spread is the square root of the mean of its terms (0 when the mean is negative). Half of it is the cost of one
side.

Point in time: a trade in a month pays the spread estimated from the previous calendar month only, never its own
month. Then:
1. floor (half spread): 0.02% for shares, 0.05% for BTC and ETH, 0.10% for other coins;
2. cap: three times the median of the asset's previous 12 monthly estimates (from 3 months on), applied before
3. the volatile-day scaling: the half spread is multiplied by the previous day's high-low range over the previous
   month's median daily range, when that ratio is above 1 (never below 1), so Sets that fire on stress days pay more.
These parameters are fixed on development data (before 2021) and reviewed before any confirmation result is read.
Must-pass (development data): BTC and large shares cheapest, thin coins dearest, a spike in March 2020 in both markets.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FLOOR_SHARES = 0.0002
FLOOR_MAJOR = 0.0005
FLOOR_COIN = 0.0010
MAJORS = {"BTC", "ETH", "BTC-USD", "ETH-USD"}
CAP_TIMES = 3.0
CAP_MONTHS = 12
CAP_MIN_MONTHS = 3
METHOD = "abdi-ranaldo-1"


def floor_for(asset: str, market: str) -> float:
    if market == "shares":
        return FLOOR_SHARES
    return FLOOR_MAJOR if asset in MAJORS else FLOOR_COIN


def monthly_spread(frame: pd.DataFrame) -> pd.Series:
    """Abdi-Ranaldo spread (full, as a fraction of price) for each calendar month, from that month's own days."""
    f = frame[["high", "low", "close"]].astype(float)
    f = f[(f > 0).all(axis=1)]
    if len(f) < 3:
        return pd.Series(dtype=float)
    eta = (np.log(f["high"]) + np.log(f["low"])) / 2.0
    c = np.log(f["close"])
    term = 4.0 * (c - eta) * (c - eta.shift(-1))
    term = term.dropna()
    idx = pd.DatetimeIndex(term.index)
    if idx.tz is not None:
        idx = idx.tz_convert(None)
    months = idx.to_period("M")
    mean = term.groupby(months).mean()
    count = term.groupby(months).size()
    mean = mean[count >= 10]                               # a month needs 10 day pairs
    return np.sqrt(mean.clip(lower=0.0))


def half_spread_by_month(frame: pd.DataFrame, asset: str, market: str) -> pd.Series:
    """The half spread a trade in each month pays: previous month's estimate, floored, capped (point in time)."""
    s = monthly_spread(frame) / 2.0
    if s.empty:
        return s
    floor = floor_for(asset, market)
    prior = s.shift(1)                                    # the month before: point in time
    med = s.rolling(CAP_MONTHS, min_periods=CAP_MIN_MONTHS).median().shift(2)   # months before the one used
    capped = np.minimum(prior, CAP_TIMES * med.where(med.notna(), np.inf))
    out = capped.clip(lower=floor)
    out.index = s.index
    return out.dropna()


def daily_cost(frame: pd.DataFrame, asset: str, market: str) -> pd.Series:
    """One side's market cost (fraction of price) for a trade on each day of the frame."""
    hs = half_spread_by_month(frame, asset, market)
    f = frame[["high", "low", "close"]].astype(float)
    idx = pd.DatetimeIndex(f.index)
    if idx.tz is not None:
        idx = idx.tz_convert(None)
    months = idx.to_period("M")
    base = pd.Series(hs.reindex(months).to_numpy(), index=f.index)
    rng = np.log(f["high"] / f["low"])
    prev_month_med = rng.groupby(months).median()
    med_used = pd.Series(prev_month_med.shift(1).reindex(months).to_numpy(), index=f.index)
    ratio = (rng.shift(1) / med_used).clip(lower=1.0).fillna(1.0)
    return (base * ratio).dropna()
