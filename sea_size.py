"""
🌊 How rough each market is now (29 Dec 2026, Angus: one sea, from volatility, the rougher market, never averaged).

size = the larger of the last full day's move, today's move so far and the root-mean-square of the last five full days'
moves, in units of that market's own fixed long-run normal daily move. Rules and reasons: docs/design/conditions.md.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

DAYS = 5
MARKETS = {"shares": "SPY", "crypto": "BTC-USD"}           # the series tides.py already loads


def moves(closes: pd.Series) -> pd.Series:
    """Daily log moves, in percent."""
    return (np.log(closes.dropna()).diff().dropna()) * 100


def sizes(closes: pd.Series, normal: float) -> pd.Series:
    """The size on every full day (history and calibration)."""
    r = moves(closes)
    five = np.sqrt((r ** 2).rolling(DAYS).mean())
    return (pd.concat([five, r.abs()], axis=1).max(axis=1, skipna=False) / normal).dropna()
