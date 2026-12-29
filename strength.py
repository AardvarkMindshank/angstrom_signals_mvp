"""💪 Strength ranking: which assets of a market have risen most, close by close (head-trader's rules, 30 Dec 2026;
docs/design/whole_trade.md, "The ideas row").

Equities: the change over 12 months leaving out the latest (the "12-month momentum" signal's own sum), strongest tenth.
Coins: the change over 21 daily closes ("Price change", 21 candles), strongest fifth.
Every asset in one ranking is read at the same close; one without that close is left out and counted, never ranked on an
older price. For now the ranks go to the private george bucket (george_ideas.py); a table, a signal and a "Strongest" Set follow,
so members' funnels can use the same ranking."""
from __future__ import annotations

import pandas as pd

SHARE = {"equity": 0.10, "crypto": 0.20}               # the strongest part of each market
NEED = {"equity": 0.95, "crypto": 0.90}                # of the pool that must have the close, or nothing is ranked
COIN_CANDLES = 21
SECOND_CLASS = {"GOOG", "FOX", "NWS"}                  # one share class per company


def value(close: pd.Series, market: str) -> float | None:
    """The change in % the ranking compares, at the last close given."""
    if market == "crypto":
        if len(close) <= COIN_CANDLES or not close.iloc[-1 - COIN_CANDLES]:
            return None
        return (float(close.iloc[-1]) / float(close.iloc[-1 - COIN_CANDLES]) - 1) * 100
    from signal_library.signals_trend import momentum

    m = momentum(close, 1)
    return None if m is None else m["return_pct"]


def ranking(frames: dict[str, pd.DataFrame], market: str, day: pd.Timestamp, order: dict | None = None) -> dict:
    """{"of": how many were ranked, "missing": without this close, "cut": the last rank that counts as strong,
    "rows": {asset: {"value", "rank"}}}. Equal values share a rank; `order` (largest first) only settles the listing."""
    got, missing = {}, 0
    for a, f in frames.items():
        if day not in f.index:
            missing += 1
            continue
        v = value(f["close"].loc[:day], market)
        if v is not None and v == v:
            got[a] = v
    order = order or {}
    rows, rank, last = {}, 0, None
    for n, a in enumerate(sorted(got, key=lambda x: (-got[x], order.get(x) or 10**6)), 1):
        if got[a] != last:
            rank, last = n, got[a]
        rows[a] = {"value": round(got[a], 2), "rank": rank}
    return {"of": len(rows), "missing": missing, "cut": int(len(rows) * SHARE[market]), "rows": rows}
