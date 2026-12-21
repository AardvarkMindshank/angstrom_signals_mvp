"""🎫 Looking after the ticket's plans once they are sent (Angus, 21 Dec 2026; rules checked by the trader review).
Runs inside each 5-minute look at a demo account (service/demo_watch.py) and writes 'trade' alerts that open the
ticket. One alert per plan, never one per eToro position (each order is sent as two parts).

Straight away (any pass):
- a part of the plan closed at its safety exit while orders are still waiting: cancel them now (not snoozable);
- take profit 1 reached (its part closed there, or eToro's own price got there): cancel the orders still waiting.
After each close (the daily one; the weekly one for long-term plans; New York 16:00 for shares, 17:00 for forex and
commodities, 00:00 UTC for crypto, a holiday simply adds no bar):
- waiting orders gone stale: 5 days (crypto) or 5 trading days (shares, forex, commodities), 4 weeks long-term, or
  the close more than one daily range past order 1 away from the orders (a weekly range long-term). Snoozable: 1 or
  3 days, 1 or 2 weeks long-term; it comes back while the reason holds;
- shares: earnings before the next close, while the plan has orders or positions;
- the safety exit to trail to, once no order is waiting (swing: from take profit 1): the higher of entry plus costs
  and the best close since entry less 2.5 daily ranges (long-term: the best weekly close less 3 weekly ranges),
  only ever closer, only when at least a quarter of a range closer, kept at eToro's closest allowed for crypto; when
  the price is already past it, the alert says to close instead;
- long-term: a weekly close below the 10-month average: the plan's exit."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np

NY = ZoneInfo("America/New_York")
TRAIL_ATR = {"swing": 2.5, "long": 3.0}
MIN_STEP = 0.25                         # of a range: smaller moves aren't worth a reminder
STALE_DAYS = {"crypto": 5, "other": 5}  # crypto: calendar days; the rest: trading days (daily bars)
STALE_WEEKS = 4
COSTS = {"crypto": 0.02}                # eToro crypto: about 1% each way
MIN_STOP = {"crypto": 0.10}             # eToro: crypto safety exits at least 10% from the price
SNOOZE = {"swing": (1, 3), "long": (7, 14)}
SENT_KEEP = 40


def _f(v):
    try:
        x = float(v)
        return x if x == x and x not in (float("inf"), float("-inf")) else None
    except (TypeError, ValueError):
        return None


def closed_bars(frame, kind: str, now: datetime):
    """Only the daily bars that have closed: crypto at 00:00 UTC, shares at 16:00 New York (with 20 minutes for the
    official close to arrive), forex and commodities at 17:00 New York."""
    if frame is None or not len(frame):
        return frame
    if kind == "crypto":
        cutoff = now.astimezone(timezone.utc).date()
        return frame[[d.date() < cutoff for d in frame.index]]
    ny = now.astimezone(NY)
    close_h = 16 if kind == "equity" else 17
    today_done = (ny.hour, ny.minute) >= (close_h, 20)
    return frame[[(d.date() < ny.date()) or (today_done and d.date() == ny.date()) for d in frame.index]]


def weekly(frame, kind: str):
    """Closed weeks from closed daily bars: crypto weeks end on Sunday; shares, forex and commodities on Friday."""
    rule = "W-SUN" if kind == "crypto" else "W-FRI"
    w = frame.resample(rule).agg({"high": "max", "low": "min", "close": "last"}).dropna()
    last = frame.index[-1].date()
    return w[[end.date() <= last for end in w.index]] if len(w) else w     # a week counts once its last bar has closed


def _atr(df) -> float | None:
    prev = df["close"].shift()
    tr = (df["high"] - df["low"]).combine((df["high"] - prev).abs(), max).combine((df["low"] - prev).abs(), max).iloc[1:]
    return float(tr.tail(14).mean()) if len(tr) >= 8 else None


def trail_level(bars, side: str, style: str, avg: float, kind: str, since) -> tuple[float | None, float | None, bool]:
    """(level, range, clear): where the safety exit should be after this close, the range it was measured in, and
    whether the trail itself (not the entry-plus-costs floor) set it."""
    sign = 1 if side == "long" else -1
    held = bars[[d.date() >= since.date() for d in bars.index]] if since else bars
    if not len(held):
        held = bars.tail(1)
    rng = _atr(bars) if style == "long" else _f(bars["atr"].iloc[-1]) if "atr" in bars else _atr(bars)
    if not rng:
        return None, None, False
    best = float(held["close"].max() if sign > 0 else held["close"].min())
    level = best - sign * TRAIL_ATR[style] * rng
    floor = avg * (1 + sign * COSTS.get(kind, 0.0))          # entry plus costs: not "can't lose", a gap can still pass it
    clear = sign * (level - floor) > 0
    level = max(level, floor) if sign > 0 else min(level, floor)
    return level, rng, clear


LOG_KEEP = 200


def record(plan: dict, snap: dict, events: list[dict], alerts: list[dict], save: dict, now: datetime) -> list[dict]:
    """🎫 The plan's own log (Angus, 21 Dec 2026: plan against what happened): each fill, cancel, safety-exit move,
    take profit 1, reminder and close, with its time, so the trade's page can judge the member's own steps. Read from
    the difference with what the last look saw (kept on the plan as trail.seen)."""
    t = now.isoformat(timespec="seconds")
    log = list(plan.get("events") or [])
    links = save.get("links") or plan.get("links") or {}
    oids = {str(o) for o in links.get("orders") or []}
    pids = {str(q) for q in links.get("positions") or []}
    seen = (plan.get("trail") or {}).get("seen") or {}
    was_orders = set(seen.get("orders") or [])
    was_stops = dict(seen.get("stops") or {})
    now_orders = {oid for oid in snap["orders"] if oid in oids}
    mine = {pid: x for pid, x in snap["positions"].items() if pid in pids or str(x.get("order") or "") in oids}
    if not seen and not log:
        log.append({"t": str(plan.get("created_at") or t), "k": "sent", "n": len(oids)})
    left = len(now_orders)                                   # plan orders still waiting after this look
    for oid in sorted(was_orders - now_orders):
        filled = next((x for x in mine.values() if str(x.get("order") or "") == oid), None)
        log.append({"t": t, "k": "fill", "price": _f(filled.get("open")), "left": left} if filled
                   else {"t": t, "k": "cancel", "order": oid, "left": left})
    from tradelog import real_stop

    for pid, x in mine.items():
        new, old = _f(x.get("stop")), _f(was_stops.get(pid))
        if pid not in was_stops or not old or x.get("tsl"):     # eToro's own trailing stop moves aren't the member's
            continue
        own = real_stop(_f(x.get("open")), new, _f(x.get("lev")) or 1, plan.get("side") != "short") if new else False
        if not own and real_stop(_f(x.get("open")), old, _f(x.get("lev")) or 1, plan.get("side") != "short"):
            log.append({"t": t, "k": "move", "pid": pid, "from": old, "to": None, "removed": True})   # the safety exit taken off
        elif new and abs(new / old - 1) > 1e-6:
            log.append({"t": t, "k": "move", "pid": pid, "from": old, "to": new})
    if save.get("tp1_at") and not plan.get("tp1_at"):
        log.append({"t": t, "k": "tp1"})
    for e in events:
        if str(e.get("pid")) in pids and e.get("kind") in ("stop", "target", "closed"):
            log.append({"t": t, "k": "close", "how": e["kind"], "pid": str(e["pid"]), "price": _f(e.get("price")),
                        "result": _f(e.get("result"))})
    for a in alerts:                                         # the parts open at the reminder: all of them should move
        log.append({"t": t, "k": "remind", "what": a.get("key", "").split(":")[0], "view": a.get("view", ""), "parts": sorted(mine)})
    trail = dict(save.get("trail") or plan.get("trail") or {})
    trail["seen"] = {"orders": sorted(now_orders), "stops": {pid: _f(x.get("stop")) or 0 for pid, x in mine.items()}}
    save["trail"] = trail
    return log[-LOG_KEEP:]


def evaluate(plan: dict, snap: dict, events: list[dict], frame, kind: str, now: datetime, live: dict | None,
             earnings: list[dict] | None = None) -> tuple[list[dict], dict]:
    """The alerts for one plan, and the changes to save on it, its log included. Pure: no database, no eToro."""
    alerts, save = _evaluate(plan, snap, events, frame, kind, now, live, earnings)
    save["events"] = record(plan, snap, events, alerts, save, now)
    return alerts, save


def _evaluate(plan: dict, snap: dict, events: list[dict], frame, kind: str, now: datetime, live: dict | None,
              earnings: list[dict] | None = None) -> tuple[list[dict], dict]:
    p = plan.get("plan") or {}
    side, style = plan["side"], plan["style"]
    sign = 1 if side == "long" else -1
    links = dict(plan.get("links") or {})
    oids = {str(o) for o in links.get("orders") or []}
    waiting = [o for oid, o in snap["orders"].items() if oid in oids]
    mine = {pid: x for pid, x in snap["positions"].items()
            if str(x.get("order") or "") in oids or pid in {str(q) for q in links.get("positions") or []}}
    links["positions"] = sorted({*(str(q) for q in links.get("positions") or []), *mine.keys()})
    trail = dict(plan.get("trail") or {})
    sent = list(trail.get("sent") or [])
    out, save = [], {"links": links}

    def say(key, view, text):
        if key in sent:
            return
        sent.append(key)
        out.append({"view": view, "text": text, "key": key})

    mine_events = [e for e in events if str(e.get("pid")) in set(links["positions"])]
    # 1. a part closed at its safety exit while orders still wait: cancel them now
    if waiting and any(e["kind"] == "stop" for e in mine_events):
        say(f"stop:{now.date()}", "orders", "A part of this plan closed at its safety exit and {n} order(s) are still waiting. "
            "Cancel them now: the plan no longer holds.".replace("{n}", str(len(waiting))))
    # 2. take profit 1
    tp1 = _f(p.get("tp1"))
    reached = any(e["kind"] == "target" for e in mine_events)
    if tp1 and live and not reached:
        quote = _f(live.get("bid") if side == "long" else live.get("ask"))
        reached = bool(quote and sign * (quote - tp1) >= 0)
    if tp1 and reached and not plan.get("tp1_at"):
        save["tp1_at"] = now.isoformat()
        plan = {**plan, "tp1_at": save["tp1_at"]}
        if waiting and mine:
            say("tp1:cancel", "orders", f"Take profit 1 ({tp1:,.6g}) was reached. Cancel the {len(waiting)} order(s) still waiting: "
                "they belong to this plan. Then the rest trails.")
        elif waiting:
            say("tp1:cancel", "orders", f"The price reached take profit 1 ({tp1:,.6g}) before any order filled: the trade went "
                f"without you. Cancel the {len(waiting)} order(s).")
    # after each close
    created = datetime.fromisoformat(str(plan["created_at"]).replace("Z", "+00:00"))
    if not waiting and not mine and (links["positions"] or now - created > timedelta(days=2)):
        save["status"] = "done"                       # eToro may not show a just-sent order for a moment
    bars = closed_bars(frame, kind, now)
    if bars is None or len(bars) < 15:
        save["trail"] = {**trail, "sent": sent[-SENT_KEEP:]}
        return out, save
    # 4. shares: earnings, judged on the daily close even for long-term plans, at the close two sessions ahead: a
    # whole session to act, whether it reports before the open or after the close
    if kind == "equity" and (waiting or mine):
        day = bars.index[-1].date()
        soon = [e for e in (earnings or []) if 0 < int(np.busday_count(day, datetime.fromisoformat(str(e["at"])[:10]).date())) <= 2]
        if soon:
            when = str(soon[0]["at"])[:10]
            say(f"earn:{when}", "orders" if waiting else "", f"Earnings are due on {when}. A safety exit can't protect against "
                "the gap a report can cause: decide on the waiting orders and the open position before then.")
    use = weekly(bars, kind) if style == "long" else bars
    bar = str(use.index[-1].date()) if len(use) else None
    if bar and bar != trail.get("bar"):
        trail["bar"] = bar
        # a snooze ending within 2 hours counts as over: "1 day" set just after an alert means the next close
        snoozed = plan.get("snooze_until") and datetime.fromisoformat(str(plan["snooze_until"]).replace("Z", "+00:00")) - now > timedelta(hours=2)
        rng_d = _f(bars["atr"].iloc[-1]) if "atr" in bars else _atr(bars)
        close = float(use["close"].iloc[-1])
        # 3. waiting orders gone stale
        if waiting and not snoozed:
            why = []
            if style == "long":
                if now - created >= timedelta(weeks=STALE_WEEKS):
                    why.append("4 weeks have passed")
                rng = _atr(use)
            else:
                n = (now - created).days if kind == "crypto" else int(sum(1 for d in bars.index if d.date() > created.date()))
                if n >= STALE_DAYS["crypto" if kind == "crypto" else "other"]:
                    why.append("5 days have passed" if kind == "crypto" else "5 trading days have passed")
                rng = rng_d
            first = (p.get("orders") or [{}])[0]
            o1 = _f(first.get("price"))
            if o1 and rng and sign * (close - o1) > rng:
                why.append("the price closed more than one " + ("weekly" if style == "long" else "daily") + " range past order 1")
            if why:
                say(f"stale:{bar}", "orders", f"{len(waiting)} order(s) from this plan are still waiting and {' and '.join(why)}. "
                    "Cancel them, or snooze this reminder if you want to leave them.")
        # 5. trailing, once nothing waits (swing: from take profit 1)
        if mine and not waiting and (style == "long" or plan.get("tp1_at")):
            avg = _f(p.get("avg")) or close
            level, rng, clear = trail_level(use, side, style, avg, kind, created)
            if style == "long" and not clear:           # long-term: the first safety exit holds until the trail clears entry
                level = None
            stops = [_f(x.get("stop")) for x in mine.values()]
            stops = [s for s in stops if s and s > avg * 0.02]
            cur = (min(stops) if sign > 0 else max(stops)) if stops else None
            step = lambda lv: cur is None or sign * (lv - cur) >= MIN_STEP * rng
            if level and rng and step(level) and sign * (close - level) <= 0:
                say(f"past:{bar}", "", f"The price ({close:,.6g}) is already past where the safety exit should be ({level:,.6g}). "
                    "Close the position now rather than move the exit.")
                level = None
            if level and rng and kind in MIN_STOP:       # eToro keeps crypto safety exits this far from the price
                cap = close * (1 - sign * MIN_STOP[kind])
                level = min(level, cap) if sign > 0 else max(level, cap)
            if level and rng and step(level):
                trail["level"] = round(level, 8)
                say(f"trail:{bar}", f"trail-{level:.8g}", f"Move the safety exit to {level:,.6g} on all {len(mine)} part(s) "
                    f"(it's at {cur:,.6g} now). Tap to do it in the ticket." if cur else
                    f"Set the safety exit at {level:,.6g} on all {len(mine)} part(s). Tap to do it in the ticket.")
        # 6. long-term: a weekly close past the 10-month average (below for a long, above for a short)
        if style == "long" and mine and len(use) >= 43:
            avg10 = float(use["close"].tail(43).mean())
            if sign * (close - avg10) < 0:
                say(f"exit10:{bar}", "", f"The weekly close ({close:,.6g}) is {'below' if sign > 0 else 'above'} the 10-month average ({avg10:,.6g}), "
                    "this plan's exit. Close the position (eToro can't place this exit as an order).")
    save["trail"] = {**trail, "sent": sent[-SENT_KEEP:]}
    return out, save


def check_plans(db, user_id: str, snap: dict, events: list[dict]) -> int:
    """All of a member's open plans on the demo: evaluate, alert, save. Returns the alerts written."""
    from service import etoro_demo as lab
    from service import pro_chart as pro
    from service import trade_ticket as tt

    plans = db.table("trade_ticket_plans").select("*").eq("user_id", user_id).eq("account", "demo") \
        .eq("status", "open").limit(50).execute().data or []
    now, n = datetime.now(timezone.utc), 0
    for plan in plans:
        try:
            key = plan["asset_key"]
            kind_word, _, aid = key.partition("|")
            asset_type = "Crypto" if kind_word == "Crypto" else "Stock"
            kind = tt._kind(asset_type, aid)
            frame = (pro.candles_with_indicators(db, asset_type, aid, "1D", "1Y") or {}).get("frame")
            live = None
            oids = {str(o) for o in (plan.get("links") or {}).get("orders") or []}
            if plan.get("instrument_id") and not plan.get("tp1_at") and (plan.get("plan") or {}).get("tp1") \
                    and (any(oid in oids for oid in snap["orders"]) or plan.get("links", {}).get("positions")):
                try:
                    live = lab.live_rate(user_id, int(plan["instrument_id"]))
                except Exception:
                    live = None
            earnings = [e for e in tt._events(asset_type, aid, kind, now) if e.get("what") == "earnings"] if kind == "equity" else []
            alerts, save = evaluate(plan, snap, events, frame, kind, now, live, earnings)
            for a in alerts:
                db.table("user_notifications").insert({
                    "user_id": user_id, "asset_symbol": f"ticket:{key}:{a['view']}", "asset_name": plan.get("symbol") or aid,
                    "alert_type": "trade", "message": f"eToro demo · {plan.get('symbol') or aid}: {a['text']}"}).execute()
                n += 1
            db.table("trade_ticket_plans").update(save).eq("id", plan["id"]).execute()
        except Exception as exc:
            print(f"ticket watch: a plan was skipped ({type(exc).__name__})", flush=True)
    return n
