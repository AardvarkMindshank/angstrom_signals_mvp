"""🔻 The funnel view (5 Dec 2026): one of the member's funnels drawn as a funnel, top to bottom (the pool, each stage
reached, then Candidates) with the assets in each band, and the classic app's "Open in chart" for any band: the
largest assets there over the last months, with green bands on the days the funnel's daily Set said Yes.

bands(): the funnel's shape, fast (the funnel's stored states only).
charts(): one band's assets with daily candles and the Yes days (set_history, the same stored day-by-day answers
Visualize History uses), slower on a first look while the price histories download.
Logs print counts only."""
from __future__ import annotations

import time

BAND_LOGOS = 24          # logos sent for the pool; the rest are counted
STAGE_LOGOS = 80         # logos sent for a stage or Candidates (the page shows two rows, news first; 7 Dec 2026)
CHART_DAYS = 120         # days of daily candles in each chart


def _key(market: str, aid: str) -> str:
    return f"Crypto|{aid}" if market == "crypto" else f"Stock|{str(aid).upper()}"


def _load(db, uid: str, market: str, pick: str | None):
    import funnel_view as fv

    funnels = [f for f in fv.load_funnels(db, uid) if (f.get("market") or "crypto") == market]
    if not funnels:
        return None, [], {}, {}
    f = next((x for x in funnels if str(x["id"]) == str(pick)), None) or next(
        (x for x in funnels if not x.get("paused")), funnels[0])
    universe = fv.load_universe(db, market)
    states = fv.states(f, fv.load_coins(db, f["id"]))
    return f, funnels, universe, states


def _members(stage: str, f: dict, universe: dict, states: dict) -> list[str]:
    """The band's assets, largest by market cap first."""
    import funnel_view as fv

    rank = lambda c: (universe.get(c) or {}).get("rank") or 10**6          # noqa: E731
    if stage == "pool":
        return sorted((c for c, u in universe.items() if u.get("included")), key=rank)
    return sorted(fv.coins_for(stage, states), key=rank)


def _who(market: str, universe: dict, c: str) -> dict:
    u = universe.get(c) or {}
    symbol = (u.get("symbol") or c).upper() if market in ("crypto", "commodity", "forex") else str(c).upper()
    return {"key": _key(market, c), "id": c, "symbol": symbol, "name": u.get("name") or symbol}


def bands(db, uid: str, market: str, pick: str | None) -> dict:
    f, funnels, universe, states = _load(db, uid, market, pick)
    if f is None:
        return {"funnels": [], "bands": []}
    stages = f["stages"]
    out = []
    keys = [("pool", None)] + [(f"stage:{i}", s) for i, s in enumerate(stages[:-1])] + [("candidate", stages[-1])]
    for key, stage in keys:
        members = _members(key, f, universe, states)
        out.append({"key": key, "label": stage["label"] if stage else None, "timeframe": stage["timeframe"] if stage else None,
                    "count": len(members), "assets": [_who(market, universe, c) for c in members[:BAND_LOGOS if key == "pool" else STAGE_LOGOS]]})
    # when the funnel was last checked (the newest close any stage was checked at) and when it is next checked
    import pandas as pd

    import funnel_view as fv
    from service.funnel_asset import next_close
    try:
        runs = [r for r in fv.last_runs(db, f["id"], len(stages)) if r and r.get("status") == "ok" and r.get("cutoff")]
    except Exception:
        runs = []
    now = pd.Timestamp.now(tz="UTC")
    market = f.get("market") or "crypto"
    nexts = [next_close(s["timeframe"], now, market) for s in stages] if not f.get("paused") else []
    nexts = [x for x in nexts if x is not None]
    return {"checked_close": max((pd.Timestamp(r["cutoff"]).isoformat() for r in runs), default=None),
            "next_close": min(nexts).isoformat() if nexts else None, "paused": bool(f.get("paused")), "now": now.isoformat(),
            "market_closed": __import__("service.funnel_asset", fromlist=["_market_closed"])._market_closed(market, now),
            "funnels": [{"id": x["id"], "name": x["name"], "direction": x["direction"], "paused": bool(x.get("paused"))}
                        for x in funnels],
            "picked": f["id"], "name": f["name"], "direction": f["direction"], "entry": stages[-1]["label"], "bands": out}


def _daily_stage(f: dict, stage: str) -> int | None:
    """The Set whose Yes days are drawn: the band's own stage when it reads daily candles, else the funnel's daily
    stage nearest above it (as the classic app did)."""
    stages = f["stages"]
    i = len(stages) - 1 if stage == "candidate" else 0 if stage == "pool" else int(stage.split(":")[1])
    for j in range(i, -1, -1):
        if stages[j]["timeframe"] == "1D":
            return j
    return next((j for j, s in enumerate(stages) if s["timeframe"] == "1D"), None)


def _stored_frame(db, kind, aid):
    from service.matrix import _stored_frame as stored

    return stored(db, kind, aid)


def charts(db, uid: str, market: str, pick: str | None, stage: str, limit: int = 12) -> dict:
    import funnel_view as fv
    import set_history

    started = time.time()
    f, _funnels, universe, states = _load(db, uid, market, pick)
    if f is None:
        return {"rows": []}
    members = _members(stage, f, universe, states)
    shown = members[:limit]
    kind = "crypto" if market == "crypto" else "equity"
    daily = _daily_stage(f, stage)
    doc = f["stages"][daily].get("set_body") if daily is not None else None
    own = {c: _stored_frame(db, kind, c) for c in shown}
    set_history.prefetch(set_history.full_daily, [(kind, c) for c in shown if own[c] is None])
    rows = []
    for c in shown:
        row = {**_who(market, universe, c), "candles": [], "spans": []}
        try:
            frame = own[c]                                   # the app's own bars, as the asset page shows them
            if frame is None:
                frame = set_history.full_daily(kind, c)
            if frame is not None and len(frame):
                tail = frame.tail(CHART_DAYS)
                row["candles"] = [[t.strftime("%Y-%m-%d"), round(float(o), 8), round(float(h), 8), round(float(lo), 8),
                                   round(float(cl), 8)]
                                  for t, o, h, lo, cl in zip(tail.index, tail["open"], tail["high"], tail["low"], tail["close"])]
                if doc:
                    first = row["candles"][0][0]
                    row["spans"] = set_history.recent_spans(db, doc, kind, c, first, frames=lambda k, i, fr=frame, c=c: (
                        fr if (k, i) == (kind, c) else set_history.full_daily(k, i)))
        except Exception:
            pass
        st = states.get(c)
        if st is not None:
            view = fv.chart_view(f, st)
            row["chart"] = list(view) if view else None
            place = fv.fn.place(st)
            held = [s for s in st.stages[:place["depth"]] if s.held]
            if place["status"] in ("candidate", "flagged") and held and all(s.held_since for s in held):
                last = max(held, key=lambda s: s.held_since)            # when it reached its place
                row["since"], row["since_floor"] = last.held_since, bool(last.since_floor)
                row["status"] = place["status"]
        rows.append(row)
    print(f"funnel charts: {len(rows)} assets in {time.time() - started:.1f}s", flush=True)
    return {"stage": stage, "count": len(members), "rows": rows,
            "bands_from": f["stages"][daily]["label"] if daily is not None else None}
