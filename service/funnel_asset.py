"""🔻 One asset in the member's funnels (5 Dec 2026): for each funnel it is in, where it stands and exactly when.

Each stage: its answer, the close it was checked at, when it began holding (held_since, or "at least since" when that
was worked out from stored answers that start there), the newest close it should have been checked at and whether
the check is late (stale), and when it is next checked. The whole: when the asset reached its place (a Candidate
since …), and a chart on the last stage's timeframe with that moment marked, the price then and now.

Times are UTC ISO; the page shows them in the member's own time. Logs print counts only."""
from __future__ import annotations

import time

import pandas as pd

LATE = pd.Timedelta(hours=2)     # a check this long after its close still hasn't happened: the answer shown is old
LATE_SHARES = pd.Timedelta(hours=6)     # shares wait for the night's saved prices, about 2 hours (5 on an early day)
CHART_BARS = 120
RANGE = {"15m": "7D", "30m": "1M", "1h": "1M", "4h": "3M", "12h": "1Y", "1D": "1Y", "1W": "All"}


def next_close(timeframe: str, now: pd.Timestamp, market: str) -> pd.Timestamp | None:
    """The next close after the newest one: when the stage is next checked (it runs a few minutes after it)."""
    from funnel_runner import latest_close

    try:
        newest = latest_close(timeframe, now, market)
    except ValueError:
        return None
    step = pd.Timedelta(minutes=15 if timeframe in ("15m", "30m", "1h") else 60)
    t = now
    for _ in range(int(pd.Timedelta(days=9) / step)):
        t = t + step
        try:
            c = latest_close(timeframe, t, market)
        except ValueError:
            continue
        if c > newest:
            return c
    return None


def _market_closed(market: str, now: pd.Timestamp) -> bool:
    """Shares: no hourly New York close for over 75 minutes means the market is shut (as funnel_rows.status).
    Commodities and Forex: shut from Friday 22:00 to Sunday 22:00 UTC."""
    if market in ("commodity", "forex"):
        import cf_markets

        return cf_markets.shut(now.tz_convert("UTC") if now.tzinfo else now.tz_localize("UTC"))
    if market != "equity":
        return False
    from funnel_runner import latest_close
    try:
        return now - latest_close("1h", now, "equity") > pd.Timedelta(minutes=75)
    except ValueError:
        return True


def _late_after(market: str, close: pd.Timestamp) -> pd.Timedelta:
    """Shares' checks at the day's last close wait for the night's prices; the ones during the day don't."""
    if market != "equity":
        return LATE
    from funnel_runner import latest_close

    last = latest_close("1D", close + pd.Timedelta(minutes=30), "equity")
    return LATE_SHARES if last == close else LATE


def stage_clock(f: dict, state, now: pd.Timestamp) -> list[dict]:
    """Per stage: answer, checked close, held and since, the newest close, late or not, and the next close."""
    import funnel as fn
    from funnel_runner import latest_close

    market = f.get("market") or "crypto"
    out = []
    for k, (stage, s) in enumerate(zip(f["stages"], state.stages)):
        reachable = fn.reachable(state, k)
        try:
            newest = latest_close(stage["timeframe"], now, market)
        except ValueError:
            newest = None
        checked = pd.Timestamp(s.checked_at) if s.checked_at else None
        late = bool(reachable and newest is not None and not f.get("paused")
                    and (checked is None or checked < newest) and now - newest > _late_after(market, newest))
        nxt = next_close(stage["timeframe"], now, market) if reachable and not f.get("paused") else None
        out.append({"label": stage.get("label") or "", "set": (stage.get("set_body") or {}).get("name") or "",
                    "track": [list(x) for x in (s.track or [])], "timeframe": stage["timeframe"], "reachable": reachable,
                    "answer": s.answer if reachable else None, "held": bool(s.held), "line": s.line if reachable else None,
                    "checked_at": s.checked_at if reachable else None, "since": s.held_since if s.held else None,
                    "since_floor": bool(s.since_floor) if s.held else False,
                    "newest_close": newest.isoformat() if newest is not None else None, "late": late,
                    "next_close": nxt.isoformat() if nxt is not None else None})
    return out


def reached(stages: list[dict], depth: int) -> tuple[str | None, bool]:
    """When the asset reached its place: the latest 'since' of the stages it holds (each later stage can only begin
    holding once the ones before it hold)."""
    held = [s for s in stages[:depth] if s["held"]]
    if not held or any(not s["since"] for s in held):
        return None, False
    last = max(held, key=lambda s: s["since"])
    return last["since"], last["since_floor"]


def _chart(kind: str, aid: str, timeframe: str, since: str | None) -> dict | None:
    import chart_data

    try:
        loaded = chart_data.load_candles(kind, aid, timeframe, RANGE.get(timeframe, "1M"))
    except Exception:
        return None
    frame = loaded.get("candles")
    if loaded.get("error") or frame is None or frame.empty:
        return None
    if "forming" in frame.columns:
        frame = frame[~frame["forming"].astype(bool)]
    if frame.empty:
        return None
    tail = frame.tail(CHART_BARS)
    mark = None
    if since:
        t = pd.Timestamp(since)
        before = frame.index[frame.index < t]
        if len(before):
            at = before[-1]                                  # the candle that closed at that moment
            if at < tail.index[0]:
                tail = frame.loc[frame.index >= frame.index[max(0, frame.index.get_loc(at) - 10)]]
            mark = at.isoformat()
    return {"timeframe": timeframe,
            "candles": [[i.isoformat(), round(float(o), 8), round(float(h), 8), round(float(lo), 8), round(float(c), 8)]
                        for i, o, h, lo, c in zip(tail.index, tail["open"], tail["high"], tail["low"], tail["close"])],
            "mark": mark}


def build(db, uid: str, kind: str, aid: str) -> dict:
    import funnel as fn
    import funnel_view as fv

    started = time.time()
    import cf_markets

    market = "crypto" if kind == "crypto" else cf_markets.market_of(aid)      # equity, commodity or forex
    coin = aid if kind == "crypto" else str(aid).upper()
    funnels = {f["id"]: f for f in fv.load_funnels(db, uid) if (f.get("market") or "crypto") == market}
    if not funnels:
        return {"funnels": [], "now": pd.Timestamp.now(tz="UTC").isoformat()}
    rows = (db.table("funnel_coins").select("funnel_id, status, depth, pending, updated_at, state, stages_version")
            .eq("coin_id", coin).in_("funnel_id", list(funnels)).execute().data or [])
    now = pd.Timestamp.now(tz="UTC")
    out, charts = [], {}
    for r in rows:
        f = funnels[r["funnel_id"]]
        if r.get("stages_version") != (f.get("stages_version") or 1):
            continue
        state = fn.CoinState.from_dict(r.get("state"), len(f["stages"]))
        if state.left_pool:
            continue
        place = fn.place(state)
        stages = stage_clock(f, state, now)
        since, floor = reached(stages, place["depth"])
        item = {"market_closed": _market_closed(market, now), "tracked": bool(state.tracked), "id": f["id"], "name": f["name"], "direction": f["direction"], "paused": bool(f.get("paused")),
                "status": place["status"], "depth": place["depth"], "pending": place["pending"],
                "stages": stages, "since": since, "since_floor": floor, "saved_at": r.get("updated_at"),
                "late": any(s["late"] for s in stages),
                "next_close": min((s["next_close"] for s in stages if s["next_close"]), default=None)}
        if place["status"] in ("candidate", "flagged"):
            key = (f["stages"][-1]["timeframe"], since)
            if key not in charts:
                charts[key] = _chart(cf_markets.engine(market), aid, key[0], since)
            item["chart"] = charts[key]
        out.append(item)
    out.sort(key=lambda x: (-x["depth"], x["name"]))
    print(f"funnel asset: {len(out)} funnels in {time.time() - started:.1f}s", flush=True)
    return {"funnels": out, "now": now.isoformat()}
