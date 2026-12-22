"""▦ The last 30 days for one asset (the classic app's Signal matrix, 5 Dec 2026): the daily close, then each reading on
the same dates, every day using only the prices up to that day, and how closely each row lined up with the price move
that followed (its lead) over the next 1, 3 and 7 days.

Rows: Trend, Stretch and Flow (replayed by signal_matrix.build_matrix), the market's and the asset's news sentiment
(the saved readings, each kept until the next), then the member's own Groups (their score, replayed day by day) and
own Sets (Yes or No on each day, from the stored day-by-day answers that Visualize History uses).

build() returns plain data; the page draws it. Logs print counts only."""
from __future__ import annotations

import time
from datetime import datetime, timezone

GROUPS_MAX = 3
SETS_MAX = 3
HORIZONS = (1, 3, 7)


def _leads(values, closes) -> dict:
    """{horizon: {lead, noise, reliable, effective}} for one row."""
    import signal_matrix as sm

    out = {}
    for h in HORIZONS:
        returns = sm._forward_returns(closes, h)
        lead = sm._correlation(values, returns)
        sup = sm._support(values, returns, lead, h)
        out[str(h)] = {"lead": None if lead is None else round(lead, 3),
                       "noise": None if sup["noise_floor"] is None else round(sup["noise_floor"], 3),
                       "reliable": bool(sup["reliable"]), "effective": round(sup["effective_n"], 1)}
    return out


def _sentiment_points(db, keys: list[str], since: float) -> dict:
    """{key: [(YYYY-MM-DD, stored 0..100)]}: build_matrix keeps each saved score until the next one."""
    import sentiment_series

    got = sentiment_series.history(db, keys, since=since)
    return {k: [(datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d"), (v + 100.0) / 2.0) for t, v in pts]
            for k, pts in got.items()}


def _own(db, uid: str, kind: str) -> list[dict]:
    import signal_groups_inspector as gi

    saved, _ = gi.saved_configs(db)
    return [c for c in (saved or []) if c.get("kind") == kind and c.get("owner_id") == uid]


def _group_values(doc: dict, frame, kind: str, aid: str, dates: list[str], others: dict | None = None) -> list:
    """The Group's score (−100..+100) at each day's close, or None where it can't be worked out."""
    import pandas as pd
    import set_history
    from signal_groups.evaluate import evaluate_group

    out = []
    for day in dates:
        try:
            ctx, _last = set_history.context_at(frame, kind, pd.Timestamp(day, tz="UTC"), aid, others=others)
            from signal_groups import settings as st
            res = evaluate_group(st.plain_for(doc, "group", ctx), ctx)
            value = ((res.get("score") or {}).get("value"))
            out.append(None if value is None else round(max(-1.0, min(1.0, float(value))) * 100.0, 1))
        except Exception:
            out.append(None)
    return out


def _stored_frame(db, kind: str, aid: str):
    """The asset's daily bars as the rest of the app keeps them (asset_market.prices: the same bars every reading and
    the page's price come from), finished days only, with indicators. None when there are too few."""
    import market_store as ms
    import signals_v2
    from scoring import calculate_indicators

    key = f"Crypto|{aid}" if kind == "crypto" else f"Stock|{str(aid).upper()}"
    try:
        rows = db.table("asset_market").select("prices").eq("asset_key", key).limit(1).execute().data or []
    except Exception:
        return None
    frame = ms.frame_from_records((rows[0] if rows else {}).get("prices"))
    if frame is None or len(frame) < 260:
        return None
    if frame.index.tz is None:
        frame.index = frame.index.tz_localize("UTC")
    frame.index = frame.index.normalize()
    pos = signals_v2.last_completed_position(frame.index, kind)
    if pos is None:
        return None
    return calculate_indicators(frame.iloc[: pos + 1])


def build(db, uid: str, kind: str, aid: str) -> dict:
    import set_history
    import signal_matrix as sm

    started = time.time()
    frame = _stored_frame(db, kind, aid)
    if frame is None:
        frame = set_history.full_daily(kind, aid)      # an asset the app keeps no bars for yet: Yahoo's history
    if frame is None or len(frame) < 60:
        return {"status": "no_prices"}
    recent = frame.tail(400)                     # the readings need about a year behind the first day shown
    since = recent.index[-sm.MATRIX_DAYS - 2].timestamp() - 400 * 86400
    market = "crypto" if kind == "crypto" else "stock"
    asset_key = f"Crypto|{aid}" if kind == "crypto" else f"Stock|{str(aid).upper()}"     # as sentiment_history keeps it
    sent = _sentiment_points(db, [market, asset_key], since)
    matrix = sm.build_matrix(recent, kind, {"market": sent.get(market) or [], "asset": sent.get(asset_key) or []},
                             1, sm.MATRIX_DAYS)
    dates, closes = matrix["dates"], matrix["closes"]
    if len(dates) < 2:
        return {"status": "no_prices"}
    ids = {"📈 Trend": "trend", "🎯 Stretch": "stretch", "🔊 Flow": "flow", "market": "market", "asset": "asset"}
    rows = [{"id": ids.get(r["name"], r["name"]), "kind": "reading" if not r.get("sentiment") else "sentiment",
             "values": [None if v is None else round(v, 1) for v in r["values"]]} for r in matrix["rows"]]

    groups = _own(db, uid, "group")
    bench = {}                                   # relative strength's benchmark, loaded once if a Group reads it
    if any("strength.relative" in str(c["versions"][-1]["body"]) for c in groups[:GROUPS_MAX]):
        bench = {i: f for (k, i), f in set_history.subject_frames(
            {"groups": [], "members": [{"ref": {"id": "strength.relative"}}]}, kind, aid,
            lambda k, i: _stored_frame(db, k, i)).items()}
    for c in groups[:GROUPS_MAX]:
        doc = c["versions"][-1]["body"]
        if doc.get("score") is None:
            continue
        rows.append({"id": f"group:{c['id']}", "kind": "group", "name": c.get("name") or doc.get("name") or "",
                     "values": _group_values(doc, frame, kind, aid, dates, bench)})

    sets = _own(db, uid, "set")
    for c in sets[:SETS_MAX]:
        doc = c["versions"][-1]["body"]
        try:
            spans = set_history.recent_spans(db, doc, kind, aid, dates[0],
                                             frames=lambda k, i: frame if (k, i) == (kind, aid) else set_history.full_daily(k, i))
        except Exception:
            spans = []
        answers = set_history.answers_for(dates, spans)
        rows.append({"id": f"set:{c['id']}", "kind": "set", "name": c.get("name") or doc.get("name") or "",
                     "answers": [a if a in ("yes", "no") else None for a in answers],
                     # Yes as +100 and No as −100, so a Set's lead is worked out like any other row's
                     "values": [100.0 if a == "yes" else -100.0 if a == "no" else None for a in answers]})

    for r in rows:
        r["leads"] = _leads(r["values"], closes)
    print(f"matrix: {len(rows)} rows, {len(dates)} days in {time.time() - started:.1f}s", flush=True)
    return {"status": "ok", "dates": dates, "closes": [round(c, 8) for c in closes], "rows": rows,
            "more_groups": max(0, len(groups) - GROUPS_MAX), "more_sets": max(0, len(sets) - SETS_MAX),
            "at": datetime.now(timezone.utc).isoformat()}
