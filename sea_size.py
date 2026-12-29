"""
🌊 How rough each market is now (29 Dec 2026, Angus: one sea, from volatility, the rougher market, never averaged).

size = the largest of the last full day's move, today's move so far and the root-mean-square of the last five full days'
moves, in units of that market's own fixed long-run normal daily move. Rules and reasons: docs/design/conditions.md;
levels checked on data before 30 Oct 2024 only (sea_check.py, run 29 Dec 2026: every mark passed first time).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

DAYS = 5
MARKETS = {"shares": "SPY", "crypto": "BTC-USD"}           # the series tides.py already loads
NORMAL = {"shares": 1.177, "crypto": 3.584}                # % a day: standard deviation before 30 Oct 2024 (from 1993; 2018)
BANDS = ((0.8, "calm", "low volatility"), (1.4, "moderate", "normal volatility"),
         (2.5, "rough", "high volatility"), (float("inf"), "storm", "extreme volatility"))      # "storm" is shown as "stormy"
ORDER = ("calm", "moderate", "rough", "storm")
OLD_AFTER = {"shares": 5, "crypto": 2}                     # days: an older last close is not "now"


def moves(closes: pd.Series) -> pd.Series:
    """Daily log moves, in percent."""
    return (np.log(closes.dropna()).diff().dropna()) * 100


def sizes(closes: pd.Series, normal: float) -> pd.Series:
    """The size on every full day (history and calibration)."""
    r = moves(closes)
    five = np.sqrt((r ** 2).rolling(DAYS).mean())
    return (pd.concat([five, r.abs()], axis=1).max(axis=1, skipna=False) / normal).dropna()


def band(size: float) -> str:
    return next(name for top, name, _plain in BANDS if size < top)


def plain(state: str) -> str:
    return next(p for _top, name, p in BANDS if name == state)


def read(market: str, closes: pd.Series | None, now: datetime | None = None) -> dict | None:
    """{state, size, week, as_of} for one market now, or None when its closes are missing or old. week: the move over the
    last five days (today's so far included) in units of a normal five-day move, + up."""
    now = now or datetime.now(timezone.utc)
    s = closes.dropna() if closes is not None else pd.Series(dtype=float)
    if len(s) < DAYS + 3:
        return None
    last = s.index[-1].date()
    if (now.date() - last).days > OLD_AFTER[market]:
        return None
    # a session is full half an hour after the US close; a coin's day at midnight UTC
    over = datetime(last.year, last.month, last.day, tzinfo=timezone.utc) + (timedelta(hours=21, minutes=30) if market == "shares"
                                                                             else timedelta(days=1))
    r, n = moves(s), NORMAL[market]
    if market == "crypto":                             # a coin trades every day: a move across a missing day isn't one day's
        r = r[pd.Series(s.index, index=s.index).diff().reindex(r.index) <= pd.Timedelta(days=1)]
        if len(r) < DAYS + 1:
            return None
    full = r if now >= over else r.iloc[:-1]
    size = max(float(np.sqrt((full.iloc[-DAYS:] ** 2).mean())), abs(float(full.iloc[-1])), abs(float(r.iloc[-1]))) / n
    return {"state": band(size), "size": round(size, 2), "week": round(float(r.iloc[-DAYS:].sum()) / (n * DAYS ** 0.5), 2),
            "as_of": last.isoformat()}


def sea(raw: dict, now: datetime | None = None) -> dict:
    """The one sea: the rougher market's state, which market or markets set it, and each market's own reading."""
    got = {m: r for m, r in ((m, read(m, raw.get(sym), now)) for m, sym in MARKETS.items()) if r}
    if not got:
        return {"status": "missing"}
    state = max((r["state"] for r in got.values()), key=ORDER.index)
    by = sorted((m for m in got if got[m]["state"] == state), key=lambda m: -got[m]["size"])     # the larger first
    size = got[by[0]]["size"]
    return {"status": "ok", "state": state, "plain": plain(state), "set_by": by, "markets": got,
            "score": round(min(size / BANDS[2][0], 1) * 85, 1)}       # 0-100 for a server still on the version before this one
