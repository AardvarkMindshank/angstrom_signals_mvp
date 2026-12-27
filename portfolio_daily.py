"""💼 Portfolio value by day (7 Dec 2026, agreed with Angus; mock-up "Portfolio value"): what the member's open
positions were worth at each day's close, and what they had paid for them, for the Journal's Daily log (the week's
value line, the summary line, each position's value that day) and the Overview's Portfolio value chart.

The platforms only give trades and today's balances, so each day is worked out here: every position open at that
day's close (the member's own trades; copied trades and staking rewards left out, as in the Daily log), valued from
the asset's daily close in MarketNavi's price store (asset_market.prices) as

    value = invested × (1 + direction × leverage × (close / entry price − 1)), never below 0

(an unleveraged buy is simply units × close). A position whose asset has no stored price keeps what was paid for it
and is counted as "unpriced". Days are UTC dates of the daily bars: crypto closes at 00:00 UTC, shares at their
market's close. Cash is not included.

One row per member per finished day in portfolio_daily (sql/2027-01-13_portfolio_daily.sql): value, paid, positions,
by platform and by asset. Worked out with the Trade log's summaries (tradelog_insights.refresh_stale): the whole
history the first time, then the last REDO_DAYS each time (a sync can add or change recent trades). Counts only in logs.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import price_basis

REDO_DAYS = 10
MAX_DAYS = 3 * 366                # the price store keeps about three years
TRIP_COLS = "asset_key,platform,symbol,asset_class,direction,opened_at,closed_at,entry_price,invested_usd,leverage,copied,reward"
OPEN_COLS = "asset_key,platform,symbol,asset_class,direction,opened_at,entry_price,invested_usd,leverage,copied"


def _num(v):
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None


def _day(ts) -> str | None:
    if not ts:
        return None
    s = str(ts).replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return s[:10]
    return (d.astimezone(timezone.utc) if d.tzinfo else d).date().isoformat()


def value_of(p: dict, close: float | None) -> float:
    """A position's value at a close (what was paid when there is no price)."""
    invested = _num(p.get("invested_usd")) or 0.0
    entry = _num(p.get("entry_price"))
    if not close or not entry:
        return invested
    way = -1.0 if p.get("direction") == "short" else 1.0
    lev = _num(p.get("leverage")) or 1.0
    return max(0.0, invested * (1 + way * lev * (close / entry - 1)))


def held(positions: list[dict], day: str) -> list[dict]:
    """Positions open at the close of `day` (UTC): opened on or before it, not closed by its end."""
    return [p for p in positions if (_day(p.get("opened_at")) or "9999") <= day
            and (p.get("closed_at") is None or (_day(p.get("closed_at")) or "") > day)]


def close_on(series: dict[str, float], day: str) -> float | None:
    """The close on the day, or the last one before it (a weekend or holiday for shares)."""
    if day in series:
        return series[day]
    earlier = [d for d in series if d <= day]
    return series[max(earlier)] if earlier and max(earlier) >= (date.fromisoformat(day) - timedelta(days=5)).isoformat() else None


def days_for(positions: list[dict], closes: dict[str, dict[str, float]], first: str, last: str) -> list[dict]:
    """One row per day from first to last (inclusive): value, paid, positions, unpriced, by platform and by asset."""
    out = []
    d = date.fromisoformat(first)
    end = date.fromisoformat(last)
    while d <= end:
        day = d.isoformat()
        rows = held(positions, day)
        value = paid = 0.0
        unpriced = 0
        by_platform: dict[str, float] = {}
        by_asset: dict[str, dict] = {}
        for p in rows:
            close = close_on(closes.get(p.get("asset_key") or "", {}), day)
            v = value_of(p, close)
            cost = _num(p.get("invested_usd")) or 0.0
            unpriced += close is None
            value += v
            paid += cost
            by_platform[p.get("platform") or "other"] = by_platform.get(p.get("platform") or "other", 0.0) + v
            if p.get("asset_key"):
                a = by_asset.setdefault(p["asset_key"], {"v": 0.0, "p": 0.0})
                a["v"] += v
                a["p"] += cost
        if rows:
            out.append({"day": day, "value_usd": round(value, 2), "paid_usd": round(paid, 2), "positions": len(rows),
                        "unpriced": unpriced, "by_platform": {k: round(v, 2) for k, v in by_platform.items()},
                        "by_asset": {k: {"v": round(a["v"], 2), "p": round(a["p"], 2)} for k, a in by_asset.items()}})
        d += timedelta(days=1)
    return out


def _positions(supabase, user_id: str) -> list[dict]:
    from journal_waypoints import reward_position

    trips, start = [], 0
    while True:
        part = (supabase.table("trade_round_trips").select(TRIP_COLS).eq("user_id", user_id)
                .range(start, start + 999).execute().data or [])
        trips += part
        if len(part) < 1000:
            break
        start += 1000
    open_ = supabase.table("trade_open_positions").select(OPEN_COLS).eq("user_id", user_id).limit(5000).execute().data or []
    keep = [t for t in trips if not t.get("copied") and not t.get("reward")]
    keep += [{**p, "closed_at": None} for p in open_ if not p.get("copied") and not reward_position(p)]
    return keep


def _closes(inputs, keys) -> dict[str, dict[str, float]]:
    out = {}
    for k in keys:
        frame = inputs.bars(k)
        if frame is None or not len(frame):
            continue
        col = "close" if "close" in frame.columns else "Close"
        out[k] = {str(ix)[:10]: float(c) for ix, c in frame[col].items() if c == c}
        if price_basis.is_commodity(k):                # beside an entry price: what it traded at that day, not the adjusted history
            import futures_rolls

            out[k] = futures_rolls.as_traded(k.split("|")[-1], out[k])
    return out


def _old_basis(supabase, user_id: str, newest: dict, switch: datetime) -> bool:
    """No day saved since the switch of the member's prices (price_basis.py). Asked of the newest save, not the newest day: a member with
    nothing open any more keeps old last days that are never written again."""
    if not price_basis.saved_before(newest.get("computed_at"), switch):
        return False
    last = (supabase.table("portfolio_daily").select("computed_at").eq("user_id", user_id).order("computed_at", desc=True)
            .limit(1).execute().data or [])
    return not last or price_basis.saved_before(last[0].get("computed_at"), switch)


def refresh(supabase, user_id: str, inputs, now: datetime) -> int:
    """Work out the member's finished days again (all of them the first time, then the last REDO_DAYS) and save
    them. Returns rows written; 0 until the SQL is run."""
    try:
        got = (supabase.table("portfolio_daily").select("day,computed_at").eq("user_id", user_id).order("day", desc=True)
               .limit(1).execute().data or [])
    except Exception:
        return 0
    positions = _positions(supabase, user_id)
    if not positions:
        return 0
    redo = False
    # A member who has traded a currency or a commodity also waits for that later switch.
    switch = price_basis.latest_switch(p["asset_key"] for p in positions if p.get("asset_key") and price_basis.since(p["asset_key"]) and now >= price_basis.since(p["asset_key"])) \
        or price_basis.SINCE
    if got and _old_basis(supabase, user_id, got[0], switch):
        # Earlier days were valued on dividend-lowered share prices or late currency closes: every day again, once, when all its prices are in.
        if price_basis.waiting(supabase, {p["asset_key"] for p in positions if p.get("asset_key")}, now):
            print("Portfolio days: one member waits for new prices")
            return 0
        got, redo = [], True
    yesterday = (now.astimezone(timezone.utc).date() - timedelta(days=1)).isoformat()
    earliest = min(_day(p.get("opened_at")) or yesterday for p in positions)
    earliest = max(earliest, (now.date() - timedelta(days=MAX_DAYS)).isoformat())
    first = max(earliest, (date.fromisoformat(str(got[0]["day"])[:10]) - timedelta(days=REDO_DAYS)).isoformat()) if got else earliest
    keys = sorted({p["asset_key"] for p in positions if p.get("asset_key") and (p.get("closed_at") is None
                                                                               or (_day(p["closed_at"]) or "") >= first)})
    rows = days_for(positions, _closes(inputs, keys), first, yesterday)
    stamp = now.isoformat()
    for i in range(0, len(rows), 300):
        # In the one full redo only the last part carries the new time: if a part fails, _old_basis still says it isn't done.
        at = stamp if not redo or i + 300 >= len(rows) else (switch - timedelta(seconds=1)).isoformat()
        supabase.table("portfolio_daily").upsert([{**r, "user_id": user_id, "computed_at": at} for r in rows[i:i + 300]],
                                                 on_conflict="user_id,day").execute()
    return len(rows)
