"""
The market's own cost of a trade, the same on any platform (Set test plan, docs/research/set_tests_plan_2026-12-21.md,
section 3; quant review of 21 Dec 2026): half the bid-ask spread on entry and again on exit.

Why not the Abdi-Ranaldo estimate from daily highs and lows (the plan's first choice): on development data its
monthly figure sits below the floors for almost every share and coin, ranks large coins dearer than thin ones, and
shows the March 2020 rise in only a fraction of assets. Daily range noise outweighs the spread on these markets.

The model (point in time: a trade in a month uses only what was known at that month's start):
- crypto: half spread = max(floor, a + b * log10(previous calendar month's median daily dollar volume)), the line
  fitted on Binance's own trade archive in 2018-2020 (spread_history.py: effective spreads from buyer- and
  seller-initiated trades, a few days a month, the frozen research list), times 1.25 (a trade pays above the median
  minute). Floors: 0.01% for BTC and ETH, 0.02% for other coins (quant, 22 Dec 2026: the first floors were guesses 2-5x
  the measured spreads).
- shares: half spread = 0.02% (the floor; the S&P 500 sample's spreads are below it).
- then the volatile-day scaling: x (previous day's high-low range / the previous calendar month's median daily range),
  never below 1 and capped at 5, so Sets that fire on stress days pay more (the March 2020 must-pass comes from this
  scaling by construction; the trade-archive spreads must also show the rise).
The fit's a and b are set from development data, hashed with the claim cards, and never changed after results.
The live order-book week (spread_sampler.py, Dec 2026, inside the hold-out years) only checks that today's costs sit
at or below the model; it never sets a cost.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FLOOR_SHARES = 0.0002
FLOOR_MAJOR = 0.0001
FLOOR_COIN = 0.0002
MAJORS = {"BTC", "ETH", "BTC-USD", "ETH-USD"}
SCALE_CAP = 5.0
MIN_VOLUME = 250_000.0     # the coin list's lowest eligible median daily dollar volume
FIT = {"a": 0.001474, "b": -0.000175, "margin": 1.25, "r2": 0.233, "coin_days": 1196, "years": "2018-2020",
       "run": "reports branch spread_history/2026-12-21_1556", "fitted_on": "2026-12-22"}   # set from spread_history's
# development fit before freezing: each sample day's spread against the previous month's median daily dollar volume
# (USDT pair, as the research prices); gates: b < 0, thin coins dearest, 12-13 Mar 2020 above that month's other days
METHOD = "volume-fit-1"


def params() -> dict:
    """Everything that decides the cost, for the freeze hash."""
    return {"method": METHOD, "floor_shares": FLOOR_SHARES, "floor_major": FLOOR_MAJOR, "floor_coin": FLOOR_COIN,
            "majors": sorted(MAJORS), "scale_cap": SCALE_CAP, "min_volume": MIN_VOLUME, "fit": FIT}


def floor_for(asset: str, market: str) -> float:
    if market == "shares":
        return FLOOR_SHARES
    return FLOOR_MAJOR if asset in MAJORS else FLOOR_COIN


def _months(index) -> pd.PeriodIndex:
    idx = pd.DatetimeIndex(index)
    if idx.tz is not None:
        idx = idx.tz_convert(None)
    return idx.to_period("M")


def previous_month(values: pd.Series, how: str = "median") -> pd.Series:
    """Each day's value of the previous calendar month's statistic (a missing month gives NaN, never an older one)."""
    months = _months(values.index)
    per = values.groupby(months).agg(how)
    full = pd.period_range(per.index.min(), per.index.max(), freq="M") if len(per) else per.index
    per = per.reindex(full)
    prev = per.shift(1)
    return pd.Series(prev.reindex(months).to_numpy(), index=values.index)


def half_spread(frame: pd.DataFrame, asset: str, market: str) -> pd.Series:
    """Base half spread for a trade on each day (fraction of price), before the volatile-day scaling."""
    floor = floor_for(asset, market)
    if market == "shares" or FIT["a"] is None:
        return pd.Series(floor, index=frame.index)
    dollar = (frame["close"] * frame["volume"]).where(lambda s: s > 0)
    vol = previous_month(dollar, "median").fillna(MIN_VOLUME)     # no previous month: priced as the thinnest eligible
    vol = vol.clip(lower=MIN_VOLUME)                                # coin, never dropped (quant, 21 Dec 2026)
    fitted = FIT.get("margin", 1.0) * (FIT["a"] + FIT["b"] * np.log10(vol))   # x1.25: a trade pays above the median minute
    return fitted.clip(lower=floor)


def scaling(frame: pd.DataFrame) -> pd.Series:
    """The volatile-day multiplier: previous day's range over the previous month's median range, 1 to SCALE_CAP."""
    rng = np.log(frame["high"].astype(float) / frame["low"].astype(float))
    med = previous_month(rng, "median")
    return (rng.shift(1) / med).clip(lower=1.0, upper=SCALE_CAP).fillna(1.0)


def daily_cost(frame: pd.DataFrame, asset: str, market: str) -> pd.Series:
    """One side's market cost (fraction of price) for a trade entered or exited on each day."""
    return half_spread(frame, asset, market) * scaling(frame)
