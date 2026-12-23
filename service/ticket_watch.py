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
- long-term: a weekly close below the 10-month average: the plan's exit.

🛡️ Automatic (Angus, 23 Dec 2026; trader, security and compliance reviews): with the member's setting "Move my safety
exit automatically" on (Settings › Trading, on unless switched off; eToro demo only: with real money it would be
managing money), the trail and the exits above are done, not suggested: evaluate() returns them as actions, and
check_plans() carries them out through the same checked calls the ticket uses (move_closer: only closer, against
eToro's own position and price; close: claimed with a request ID made from the plan, the bar and the position, so it
is never sent twice). Every action is done once per bar, re-read on the next look (a move eToro didn't apply gives an
alert), and told to the member. A close is only sent when eToro's own live price agrees the level is passed. If the
member widens or removes the safety exit by hand, the plan stops moving it by itself and says so. One switch in
app_settings ("trade_auto": {"off": true}) stops all of it at once."""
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
            lv = _f(((plan.get("trail") or {}).get("auto") or {}).get("level"))
            by = {"by": "auto"} if lv and abs(new - lv) <= lv * 2e-3 else {}
            log.append({"t": t, "k": "move", "pid": pid, "from": old, "to": new, **by})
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
             earnings: list[dict] | None = None, auto: bool = False) -> tuple[list[dict], dict]:
    """The alerts for one plan, and the changes to save on it, its log included (and, with auto, save["acts"]: the
    moves and closes to carry out). Pure: no database, no eToro."""
    alerts, save = _evaluate(plan, snap, events, frame, kind, now, live, earnings, auto)
    save["events"] = record(plan, snap, events, alerts, save, now)
    return alerts, save


AUTO_LATE = timedelta(minutes=15)       # a move eToro still doesn't show after this is reported
BAD_BAR = 4.0                           # a last bar this many ranges tall is taken as a bad print: no automatic action
STALE_BAR = {"crypto": 2, "other": 5}   # days: an older last bar means the prices stopped; no automatic action


def _freak(bars, since) -> bool:
    """A bar since the plan began (and the week before it) that is far taller than the usual range, or far from the
    close before it."""
    look = bars[[d.date() >= (since - timedelta(days=7)).date() for d in bars.index]] if since else bars.tail(30)
    base = _atr(bars[[d.date() < (since - timedelta(days=7)).date() for d in bars.index]]) if since else None
    base = base or _atr(bars)
    if not base:
        return True
    prev = bars["close"].shift()
    for d, row in look.iterrows():
        jump = abs(float(row["close"]) - float(prev.loc[d])) if prev.loc[d] == prev.loc[d] else 0.0
        if float(row["high"] - row["low"]) > BAD_BAR * base or jump > BAD_BAR * base:
            return True
    return False


def _hand_widened(plan: dict, mine: dict, sign: int) -> bool:
    """The member moved a safety exit further away, or took it off, since the last look."""
    was = ((plan.get("trail") or {}).get("seen") or {}).get("stops") or {}
    for pid, x in mine.items():
        old, new = _f(was.get(pid)), _f(x.get("stop"))
        if old and pid in was and not x.get("tsl") and (not new or sign * (new - old) < -abs(old) * 1e-6):
            return True
    return False


def _evaluate(plan: dict, snap: dict, events: list[dict], frame, kind: str, now: datetime, live: dict | None,
              earnings: list[dict] | None = None, auto: bool = False) -> tuple[list[dict], dict]:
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
    out, save, acts = [], {"links": links}, []

    def say(key, view, text):
        if key in sent:
            return
        sent.append(key)
        out.append({"view": view, "text": text, "key": key})

    def act(key, what, **kw):                            # once per key, like an alert
        if key in sent or (what == "close" and any(a["do"] == "close" for a in acts)):   # one close is enough (security review)
            return
        sent.append(key)
        acts.append({"key": key, "do": what, "positions": sorted(mine), **kw})

    # 🛡️ automatic: the member widened or took off a safety exit by hand: stop moving it on this plan, and say so
    if auto and mine and not trail.get("paused") and _hand_widened(plan, mine, sign):
        trail["paused"] = now.isoformat(timespec="seconds")
        say("auto:paused", "", "You moved the safety exit yourself, so MarketNavi has stopped moving it on this plan. "
            "From now on you move it by hand (the reminders carry on).")
    auto = auto and not trail.get("paused")
    # a move sent on an earlier look that eToro still doesn't show
    want = trail.get("auto") or {}
    if want.get("level") and mine:
        got = [_f(x.get("stop")) for x in mine.values()]
        if all(s and abs(s - want["level"]) <= want["level"] * 2e-3 or (s and sign * (s - want["level"]) > 0) for s in got):
            trail.pop("auto", None)
        elif now - datetime.fromisoformat(want["at"]) > AUTO_LATE:
            cur_s = [s for s in got if s]
            say(f"auto:late:{want.get('bar')}", "", f"MarketNavi asked eToro to move the safety exit to {want['level']:,.6g}, but eToro "
                + (f"still has it at {(min(cur_s) if sign > 0 else max(cur_s)):,.6g}." if cur_s else "shows none.") + " Move it by hand in the ticket.")
            trail.pop("auto", None)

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
    # automatic actions only on sound prices (code review): a recent last bar, and no freak bar since the plan began,
    # neither a bar far taller than usual nor a jump from the close before (a bad print or an unadjusted split would
    # otherwise set the trail itself, the best close since entry)
    if auto and len(bars):
        age = (now.date() - bars.index[-1].date()).days
        if age > STALE_BAR["crypto" if kind == "crypto" else "other"] or _freak(bars, created):
            auto = False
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
                if auto:                                 # the close is past the trail: the plan's exit, done
                    act(f"past:{bar}", "close", bar=bar, level=round(level, 8), close=close,
                        why=f"the {bar} close ({close:,.6g}) was past the trailing exit ({level:,.6g})")
                else:
                    say(f"past:{bar}", "", f"The price ({close:,.6g}) is already past where the safety exit should be ({level:,.6g}). "
                        "Close the position now rather than move the exit.")
                level = None
            if level and rng and kind in MIN_STOP:       # eToro keeps crypto safety exits this far from the price
                cap = close * (1 - sign * MIN_STOP[kind])
                level = min(level, cap) if sign > 0 else max(level, cap)
            if level and rng and step(level) and auto:
                trail["level"] = round(level, 8)
                act(f"trail:{bar}", "move", bar=bar, level=round(level, 8), was=cur)
                level = None
            if level and rng and step(level):
                trail["level"] = round(level, 8)
                say(f"trail:{bar}", f"trail-{level:.8g}", f"Move the safety exit to {level:,.6g} on all {len(mine)} part(s) "
                    f"(it's at {cur:,.6g} now). Tap to do it in the ticket." if cur else
                    f"Set the safety exit at {level:,.6g} on all {len(mine)} part(s). Tap to do it in the ticket.")
        # 6. long-term: a weekly close past the 10-month average (below for a long, above for a short)
        if style == "long" and mine and len(use) >= 43:
            avg10 = float(use["close"].tail(43).mean())
            if sign * (close - avg10) < 0 and auto and not waiting:
                act(f"exit10:{bar}", "close", bar=bar, level=round(avg10, 8), close=close,
                    why=f"the weekly close ({close:,.6g}) was {'below' if sign > 0 else 'above'} the 10-month average ({avg10:,.6g}), this plan's exit")
            elif sign * (close - avg10) < 0:
                say(f"exit10:{bar}", "", f"The weekly close ({close:,.6g}) is {'below' if sign > 0 else 'above'} the 10-month average ({avg10:,.6g}), "
                    "this plan's exit. Close the position (eToro can't place this exit as an order).")
    save["trail"] = {**trail, "sent": sent[-SENT_KEEP:]}
    if acts:
        save["acts"] = acts
    return out, save


def auto_allowed(db, user_id: str) -> bool:
    """The member's setting (on unless switched off) and the switch that stops all automatic actions."""
    try:
        off = (db.table("app_settings").select("value").eq("key", "trade_auto").limit(1).execute().data or [{}])[0].get("value") or {}
        if off.get("off"):
            return False
        roles = db.table("profiles").select("role").eq("user_id", user_id).limit(1).execute().data or []
        if not (roles and roles[0].get("role") == "admin"):   # trading is admins-only while in testing
            return False
        rows = db.table("user_preferences").select("settings").eq("user_id", user_id).limit(1).execute().data or []
        return ((rows[0].get("settings") if rows else None) or {}).get("auto_trail") is not False
    except Exception:
        return False                                   # unsure: do nothing by itself; the reminders still go


def carry_out(db, user_id: str, plan: dict, acts: list[dict], kind: str, symbol: str, now: datetime,
              snap: dict | None = None) -> tuple[list[str], dict]:
    """Do the plan's automatic actions on the eToro demo. Returns the notes for the member, and the trail changes."""
    import uuid

    from service import etoro_demo as lab

    notes, change, side = [], {}, plan["side"]
    sign = 1 if side == "long" else -1
    inst = int(plan.get("instrument_id") or 0)
    for a in acts:
        # only positions of the plan's own asset (security review: a backup to the plan's own order links)
        pos = (snap or {}).get("positions") or {}
        pids = [int(p) for p in a["positions"] if not snap or (inst and int(((pos.get(str(p)) or {}).get("inst")) or 0) == inst)]
        if not pids:
            continue
        note = f"auto · plan {plan.get('id')} · {a['key']}"
        if a["do"] == "move":
            moved, why = 0, ""
            for pid in pids:
                try:
                    lab.move_closer(user_id, pid, a["level"], symbol, kind, note=note)
                    moved += 1
                except lab.LabError as exc:
                    why = str(exc)
                except Exception as exc:                 # whatever went wrong, the member hears of it (code review)
                    why = type(exc).__name__
            if moved:
                change["auto"] = {"level": a["level"], "bar": a["bar"], "at": now.isoformat(timespec="seconds")}
                notes.append(f"MarketNavi moved your safety exit to {a['level']:,.6g} on {moved} part(s)"
                             + (f" (it was at {a['was']:,.6g})" if a.get("was") else "") + f", after the {a['bar']} close."
                             + (" eToro may set it a little further away: the ticket shows where it is." if kind == "crypto" else ""))
            if why and moved < len(pids):
                notes.append(f"MarketNavi couldn't move the safety exit on {len(pids) - moved} part(s) ({why.replace('_', ' ')}). "
                             "Check it in the ticket and move it by hand.")
        elif a["do"] == "close":
            try:
                quote = lab.live_rate(user_id, int(plan["instrument_id"])) if plan.get("instrument_id") else None
            except Exception:
                quote = None
            px = _f((quote or {}).get("bid" if side == "long" else "ask"))
            # eToro's own price must agree: a chart print alone never closes a position (shares after the close: the
            # last price eToro shows, which is the close it adjusts itself)
            if not (px and sign * (px - a["level"]) <= 0):
                notes.append(f"The {a['bar']} close was past the trailing exit ({a['level']:,.6g}), but eToro's price "
                             + (f"({px:,.6g}) isn't, " if px else "couldn't be read, ") + "so MarketNavi didn't close the position. "
                             "Decide in the ticket.")
                continue
            done, why = 0, ""
            for pid in pids:
                rid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"marketnavi:auto-close:{plan['id']}:{a['key']}:{pid}"))
                try:
                    lab.close(user_id, pid, {"instrumentId": plan.get("instrument_id"), "symbol": symbol, "requestId": rid, "note": note})
                    done += 1
                except lab.LabError as exc:
                    if str(exc) == "already_sent":       # sent on an earlier look: say so only if eToro has it
                        try:
                            found = lab.lookup_reference(user_id, rid).get("reply") or {}
                        except Exception:
                            found = {}
                        if found.get("orderId") or found.get("orders") or found.get("positions"):
                            done += 1
                        else:
                            why = "sent before, and eToro doesn't show it"
                    else:
                        why = str(exc)
                except Exception as exc:
                    why = type(exc).__name__
            if done:
                notes.append(f"MarketNavi closed the position ({done} part(s)): {a['why']}."
                             + (" Shares close at the next open, at the price then." if kind == "equity" else ""))
            if why:
                notes.append(f"MarketNavi couldn't close {len(pids) - done} part(s) ({why.replace('_', ' ')}). Close it by hand in the ticket.")
    return notes, change


def check_plans(db, user_id: str, snap: dict, events: list[dict]) -> int:
    """All of a member's open plans on the demo: evaluate, alert, save. Returns the alerts written."""
    from service import etoro_demo as lab
    from service import pro_chart as pro
    from service import trade_ticket as tt

    plans = db.table("trade_ticket_plans").select("*").eq("user_id", user_id).eq("account", "demo") \
        .eq("status", "open").limit(50).execute().data or []
    now, n = datetime.now(timezone.utc), 0
    auto = bool(plans) and auto_allowed(db, user_id)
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
            # only plans sent since the setting exists (sent with "trail by hand" otherwise: left as they were)
            mine_auto = auto and (plan.get("plan") or {}).get("split") in ("third", "all", "none")   # never Bareboat ("whole")
            alerts, save = evaluate(plan, snap, events, frame, kind, now, live, earnings, mine_auto)
            acts = save.pop("acts", [])
            if acts:
                # saved first, so a crash after sending can't send the same action again on the next look
                db.table("trade_ticket_plans").update(save).eq("id", plan["id"]).execute()
                try:
                    notes, change = carry_out(db, user_id, plan, acts, kind, plan.get("symbol") or aid, now, snap)
                except Exception as exc:                 # never lose the notes or the log (code review)
                    print(f"ticket watch: an automatic action failed ({type(exc).__name__})", flush=True)
                    notes, change = ["MarketNavi couldn't finish an automatic step on this plan. Check the safety exit in the ticket."], {}
                if change:
                    save["trail"] = {**save.get("trail", {}), **change}
                save["events"] = list(save.get("events") or []) + [
                    {"t": now.isoformat(timespec="seconds"), "k": "auto", "do": a["do"], "level": a.get("level"), "parts": a["positions"]}
                    for a in acts]
                alerts = alerts + [{"view": "", "text": t, "key": "auto"} for t in notes]
            for a in alerts:
                db.table("user_notifications").insert({
                    "user_id": user_id, "asset_symbol": f"ticket:{key}:{a['view']}", "asset_name": plan.get("symbol") or aid,
                    "alert_type": "trade", "message": f"eToro demo · {plan.get('symbol') or aid}: {a['text']}"}).execute()
                n += 1
            db.table("trade_ticket_plans").update(save).eq("id", plan["id"]).execute()
        except Exception as exc:
            print(f"ticket watch: a plan was skipped ({type(exc).__name__})", flush=True)
    return n
