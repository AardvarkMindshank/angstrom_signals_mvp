"""
Crashes and bear markets, told apart the way traders do (11 Dec 2026, after Angus: "A crash can't take 9 months to
unwind. They are bear cycles. That's something totally different.").

- Crash: a FAST fall. From the highest close of the last 40 trading days (crypto: 56 days, it trades every day), a fall
  of at least `need`: shares, funds, bonds and commodities max(15%, 3 x a typical month's move at the high);
  crypto 40%. The crash low is the lowest close before the old high is regained or 60 trading days pass.
- Bear market: a fall of 20% or more from a high (crypto 50%) whose low comes more than 60 trading days after the high.
  It ends when the old high is regained.
- A crash whose low was a trap is tagged went_lower: a bear market went on to a low more than 20 trading days later
  (2001, 2008, 2022: the first leg of something longer). Crash legs don't overlap: each starts after the last low.

Must-pass (checked by tests on a stand-in series and by the studies on real prices): 1998, Dec 2018, Mar 2020 and
Apr 2025 are crashes not in a bear market; 2000-02, 2007-09 and 2022 are bear markets.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _need(c: np.ndarray, crypto: bool) -> np.ndarray:
    if crypto:
        return np.full(len(c), 0.40)
    r = np.r_[np.nan, c[1:] / c[:-1] - 1]
    m = pd.Series(r).rolling(60, min_periods=20).std().values * np.sqrt(21)
    return np.maximum(0.15, np.nan_to_num(3 * m, nan=0.15))


def bears(close: pd.Series, crypto: bool = False) -> list[dict]:
    """Bear markets the standard way (alternating peaks and troughs): a fall of `depth` from a peak starts a bear;
    it ends at the low that is followed by a rise of `depth` with no new low in the following year (so bear-market
    rallies such as 2001 don't split 2000-02 in pieces). Only slow falls count (low more than 60
    trading days after the peak); fast ones are crashes. Finds bears that start below an old all-time high (the Nasdaq
    in 2007-09, inside the long climb back from 2000)."""
    c, n = close.values, len(close)
    depth, slow = (0.50 if crypto else 0.20), 60
    out, state, pk, tr = [], "bull", 0, 0
    for i in range(n):
        if state == "bull":
            if c[i] > c[pk]:
                pk = i
            elif c[i] / c[pk] - 1 <= -depth:
                state, tr = "bear", i
        else:
            if c[i] < c[tr]:
                tr = i
            elif c[i] / c[tr] - 1 >= depth and not (c[i + 1:i + 251] < c[tr]).any():
                # a rally of `depth` that sets no new low for a year ends the bear (hindsight: for scoring events)
                if tr - pk > slow:
                    back = next((t for t in range(tr, n) if c[t] >= c[pk]), None)
                    out.append({"kind": "bear", "peak": pk, "low": tr, "back": back, "fall": float(c[tr] / c[pk] - 1)})
                state, pk = "bull", i
    if state == "bear" and tr - pk > slow:
        out.append({"kind": "bear", "peak": pk, "low": tr, "back": None, "fall": float(c[tr] / c[pk] - 1)})
    return out


def crashes(close: pd.Series, crypto: bool = False) -> list[dict]:
    c, n = close.values, len(close)
    look = 56 if crypto else 40
    need = _need(c, crypto)
    bear = bears(close, crypto)
    out, i, last_low = [], 1, -1
    while i < n:
        j0 = max(0, i - look, last_low + 1)
        pk = j0 + int(np.argmax(c[j0:i + 1]))
        if c[i] / c[pk] - 1 <= -need[pk]:
            k = i
            while k < n - 1 and c[k + 1] < c[pk] and k + 1 - i <= 60:
                k += 1
            low = pk + int(np.argmin(c[pk:k + 1]))
            back = next((t for t in range(low, n) if c[t] >= c[pk]), None)
            went_lower = any(b["peak"] <= low and b["low"] - low > 20 for b in bear)
            out.append({"kind": "crash", "peak": pk, "low": low, "back": back, "fall": float(c[low] / c[pk] - 1),
                        "days": low - pk, "went_lower": went_lower})
            last_low = low
            i = max(low + 1, i + 1)
            continue
        i += 1
    return out


def label(close: pd.Series, e: dict) -> dict:
    idx = close.index
    return {**{k: v for k, v in e.items() if k not in ("peak", "low", "back")},
            "peak": str(idx[e["peak"]].date()), "low": str(idx[e["low"]].date()),
            "back": str(idx[e["back"]].date()) if e["back"] is not None else None}


def must_pass_sp500(close: pd.Series) -> list[tuple[str, str]]:
    """The checks on the S&P 500 that any study using these events reports first: PASS, FAIL or not covered (the
    data starts after the event)."""
    from research_guard import cut
    close = cut(close)                                     # never the protected hold-out (Apr 2025 dropped, 12 Dec)
    cr = [label(close, e) for e in crashes(close)]
    be = [label(close, e) for e in bears(close)]
    start = close.index[0] + pd.Timedelta(days=400)        # needs a year of history before an event

    def crash_near(day, trap=False):
        d = pd.Timestamp(day)
        return any(abs((pd.Timestamp(x["low"]) - d).days) <= 45 and x["went_lower"] == trap for x in cr)

    def bear_over(day):
        d = pd.Timestamp(day)
        return any(pd.Timestamp(x["peak"]) <= d <= pd.Timestamp(x["back"] or "2100-01-01") for x in be)
    checks = [("Aug 1998 is a crash", "1998-07-01", lambda: crash_near("1998-08-31")),
              ("Dec 2018 is a crash", "2018-09-01", lambda: crash_near("2018-12-24")),
              ("Mar 2020 is a crash", "2020-02-01", lambda: crash_near("2020-03-23")),
              ("2000-02 is a bear market", "2000-08-01", lambda: bear_over("2001-09-01")),
              ("2007-09 is a bear market", "2007-09-01", lambda: bear_over("2008-11-01")),
              ("2022 is a bear market", "2021-12-01", lambda: bear_over("2022-07-01")),
              ("Mar 2020 is not a bear market", "2020-02-01", lambda: not bear_over("2020-03-23")),
              ("Sep 2001 crash low was a trap", "2001-07-01", lambda: crash_near("2001-09-21", trap=True)),
              ("Nov 2008 crash low was a trap", "2008-07-01", lambda: crash_near("2008-11-20", trap=True))]
    out = []
    for name, need_from, test in checks:
        if pd.Timestamp(need_from) < start or pd.Timestamp(need_from) > close.index[-1]:
            out.append((name, "not covered"))
        else:
            out.append((name, "PASS" if test() else "FAIL"))
    return out
