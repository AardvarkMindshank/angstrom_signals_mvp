"""🧭 The candles behind a position's chart, and what it loses if its safety exits are hit (trade.md section 7). Facts only: nothing here
says what to do with a position (George's own position checks were removed on 2 Jan 2027)."""
from __future__ import annotations

import math
from datetime import timedelta

import provided

SPEC = provided.POSITION


def _f(v) -> float | None:
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


# ---- finished candles
def bars(frame, weekly: bool) -> list[tuple]:
    """[(first day, last day, high, low, close, range)] of the finished candles, oldest first."""
    if frame is None or not len(frame):
        return []
    f = frame[~frame["forming"].astype(bool)] if "forming" in frame else frame
    out = []
    for t, h, lo, c, a in zip(f.index, f["high"], f["low"], f["close"], f["atr"] if "atr" in f else [None] * len(f)):
        if _f(c) is not None:
            out.append((t.date(), t.date() + timedelta(days=6 if weekly else 0), _f(h), _f(lo), _f(c), _f(a)))
    return out


def read(ctx, style: str | None) -> dict:
    """The asset's finished candles for the position's chart, the same for everyone who holds it."""
    live = (ctx.candles("1D") or {}).get("frame")
    return {"daily": bars(live, False), "weekly": bars((ctx.candles("1W") or {}).get("frame"), True) if style != "swing" else [],
            "last": _f(live["close"].dropna().iloc[-1]) if live is not None and len(live) else None}


# ---- this member's position
def dollars(h: dict) -> float:
    """Dollars per unit and per 1 of its price: 1 for a price in dollars, 0.0127 for pence, 0.0065 for yen."""
    units, price, size = _f(h.get("units")), _f(h.get("price")), _f(h.get("controls"))
    return size / (units * price) if units and price and size else 1.0


def at_risk(h: dict) -> dict:
    """What it loses from today's price if its safety exits are hit, and on which line it counts (trade.md section 7)."""
    sign, price = 1 if h["side"] == "long" else -1, _f(h.get("price"))
    size = h.get("controls") or h.get("value") or 0
    if h.get("style") == "hold" and side_owned(h):
        return {"line": "held", "now": round(size * SPEC["fall_if_held"]["fund" if h.get("fund") else "other"], 2)}
    if h.get("no_stop") is None:
        return {"line": "unread", "now": round(size, 2)}
    m, all_units = dollars(h), sum(p["units"] for p in h["rows"])
    whole = lambda p: size * p["units"] / all_units if all_units else size / max(1, len(h["rows"]))                      # noqa: E731
    per = lambda p: whole(p) if not (p["stop"] and price) else max(0.0, sign * (price - p["stop"])) * p["units"] * m          # noqa: E731
    return {"line": "exits", "now": round(sum(per(p) for p in h["rows"]), 2)}


def side_owned(h: dict) -> bool:
    return h["side"] == "long" and not (h.get("leverage") or 1) > 1
