"""🧭 One open position through the position funnels (provided.position_funnels; docs/design/whole_trade.md C). It works out the
position's facts from the platform's own figures and finished candles, hands them with the Groups' labels and the signals to the Sets'
decision engine, and turns the reasons that fire into one action. It holds no rule and no threshold: those are provided.py's.

facts(...) and run(...) are pure (tests/test_position_runner.py). read(...) gathers what is the same for every member holding the asset."""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

import provided
from signal_groups import decision, rules

SPEC = provided.POSITION


def _f(v) -> float | None:
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _day(v) -> date | None:
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(timezone.utc).date()
    except (TypeError, ValueError):
        return None


# ---- the same for everyone: finished candles, Group labels, signals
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


def read(ctx, kind: str, side: str, style: str, case: dict | None) -> dict:
    """What the funnels need that no member's data touches. A fault in one reading leaves that one unknown."""
    import signal_groups as sg
    import signal_library as sl
    from signal_groups import settings
    from signal_library import engine

    want, latest = provided.position_readings(kind, side, style), {d.id: d for d in sl.REGISTRY.latest()}
    members, groups = {}, {}
    for k, (sid, chart, params) in want["signals"].items():
        got = engine.evaluate_one(sl.SignalRef.make(latest[sid], chart, **params), ctx)
        members[k] = {"available": got.status == "ok", "value": got.value, "note": (got.notes or [""])[0]}
    shared = provided.groups()
    for k, (alias, chart) in want["groups"].items():
        got = sg.evaluate_group(settings.settle_group(shared[alias][1], chart), ctx, validated=True)
        groups[k] = {"status": got.get("status"), "outcome": got.get("outcome")}
    said = lambda q: ((case or {}).get("questions") or {}).get(q)                       # noqa: E731
    for q in ("reason", "crowd", "context"):
        members[q] = {"available": bool(said(q)) and said(q)["answer"] != "U", "value": said(q) and said(q)["answer"]}
    stage = said("stage") or {}
    members["stage"] = {"available": bool(stage.get("word")), "value": str(stage.get("word") or "").lower()}
    shape = stage.get("shape")
    members["shape"] = {"available": bool(stage), "value": "none" if not shape else "with" if shape["with"] else "against"}
    members["score"] = {"available": (case or {}).get("score") is not None, "value": (case or {}).get("score")}
    daily = bars((ctx.candles("1D") or {}).get("frame"), False)
    live = (ctx.candles("1D") or {}).get("frame")
    return {"kind": kind, "daily": daily, "weekly": bars((ctx.candles("1W") or {}).get("frame"), True) if style != "swing" else [],
            "last": _f(live["close"].dropna().iloc[-1]) if live is not None and len(live) else None, "members": members, "groups": groups}


# ---- this member's position
def _sessions(first: date, days: float | None) -> int | None:
    """New York sessions from the day after `first` up to `days` calendar days later."""
    import price_health

    if days is None:
        return None
    return sum(price_health.trading_day(first + timedelta(days=i)) for i in range(1, int(days) + 1))


def dollars(h: dict) -> float:
    """Dollars per unit and per 1 of its price: 1 for a price in dollars, 0.0127 for pence, 0.0065 for yen."""
    units, price, size = _f(h.get("units")), _f(h.get("price")), _f(h.get("controls"))
    return size / (units * price) if units and price and size else 1.0


def facts(h: dict, parts: list[dict], base: dict, *, money: float, controls: float, sold: float | None, planned: dict | None = None, score_then: float | None = None, excess: float | None = None,
          since: datetime | None = None, now: datetime) -> dict:
    """h: the holding (service/george.py holdings). parts: its rows [{position_id, entry, units, stop, leverage, opened_at}]. controls: what the asset
    controls on every platform. sold: units sold at a profit since it opened, None when the history hasn't been read. planned: {position: the
    plan's safety exit}. excess: the dollars over the size limit this holding is to sell (the asset may be held on several platforms) since: a trail crossed before this isn't acted on. → {name: (value or None, why it isn't known)}"""
    side, style, kind = h["side"], h.get("style"), base["kind"]
    sign, weekly = 1 if side == "long" else -1, style in ("long", "hold")
    price, units, entry = _f(h.get("price")), _f(h.get("units")), _f(h.get("entry"))
    out: dict = {}
    put = lambda k, v, why="": out.__setitem__(k, (v, "" if v is not None else why))      # noqa: E731
    put("share_pct", round(controls / money * 100, 1) if money > 0 and h.get("value") is not None else None, "Its value isn't known")
    put("sells_here", controls > SPEC["share_kept"] / 100 * money if excess is None else excess > 0)
    readable = h.get("no_stop") is not None
    have = [p for p in parts if p["stop"]]
    put("parts_without_exit", h["no_stop"] if readable else None, "This platform doesn't give us safety exits")
    put("exits_unread", None if readable else True, "")
    put("parts_past_exit", sum(sign * (price - p["stop"]) < 0 for p in have) if readable and price else None, "This platform doesn't give us safety exits" if not readable else "No price")
    levs = [p for p in parts if (p["leverage"] or 1) > 1 and p["entry"]]
    # candles on the platform's own price scale
    scale = price / base["last"] if price and base.get("last") else None
    series = base["weekly"] if weekly else base["daily"]
    opened = min((d for d in (_day(p["opened_at"]) for p in parts) if d), default=None)
    lines_up = None
    if scale and base["daily"] and opened:
        def fits(p, scale):
            d, e = _day(p["opened_at"]), p["entry"]
            if not (d and e):
                return None
            days = [b for b in base["daily"] if (b[0] == d if h["platform"] == "etoro" else b[0] >= d)] or [b for b in base["weekly"] if b[0] <= d <= b[1]]
            slack = SPEC["entry_slack"]
            return None if not days else min(b[3] for b in days) * scale * (1 - slack) <= e <= max(b[2] for b in days) * scale * (1 + slack)
        # the same currency first: a big move since the last close must not pass for another one
        for one_scale in ([1.0] if 0.9 < scale < 1.1 else [1.0, scale]):
            seen = [x for x in (fits(p, one_scale) for p in parts) if x is not None]
            lines_up = all(seen) if seen else None
            if lines_up:
                scale = one_scale
                break
    off = "The price you paid doesn't match our prices for that day" if lines_up is False else "Our prices don't go back to when you bought" if lines_up is None else ""
    held = [b for b in series if opened and b[1] >= opened] if series and opened and series[0][0] <= opened else []
    before = [b for b in series if opened and b[1] < opened]
    pct = series[-1][5] / series[-1][4] if series and series[-1][5] else None
    rng = pct * price if pct and price else None
    n = {"swing": "swing", "long": "long", "hold": "long"}.get(style)
    ok = bool(lines_up and scale and held and rng and n)
    # 1R: the plan's own safety exit, else the usual one at the time, marked as an estimate
    exits = [(planned or {}).get(p["position_id"]) for p in parts]
    one, estimated = None, False
    if entry and all(exits):
        one = sum(abs(p["entry"] - e) * p["units"] for p, e in zip(parts, exits) if p["entry"]) / units if units else None
    elif entry and before and before[-1][5] and n and lines_up:
        one, estimated = before[-1][5] / before[-1][4] * SPEC["exit_ranges"][n] * entry, True
    r = sign * (price - entry) / one if one and price and entry else None
    put("profit_r", None if r is None else round(r, 2), off or "The risk taken isn't known")
    total = (units or 0) + (sold or 0)
    part_sold = "unknown" if sold is None else "yes" if total and sold >= SPEC["part_sold_from"] * total else "no"
    put("part_sold", part_sold)
    best = (max if sign > 0 else min)((b[4] for b in held), default=None)
    best = best * scale if ok and best is not None else None
    # the trail: long-term from the start; a swing as the member chose: once its first third is sold, or from the start when no profit is taken early
    way = h.get("way") or {}
    takes, trails = way.get("tp", True) is not False, style != "swing" or way.get("trail", True) is not False
    put("takes_profit", takes)
    put("trails", trails)
    floored = style == "swing" and takes                                       # what was paid is the least a swing leaves at, once a third is sold
    follows = style == "long" or (style == "swing" and (part_sold == "yes" if takes else trails))
    trail = best - sign * SPEC["trail_ranges"][n] * rng if ok and best is not None and follows else None
    if trail is not None and floored and entry:
        trail = entry if not trails else max(trail, entry) if sign > 0 else min(trail, entry)
    no_trail = off or ("Starts once the first third is sold" if style == "swing" else "Not enough prices")
    last = held[-1] if held else None
    crossed, fresh, right = None, False, None
    if trail is not None and last:
        # when this crossing began: the first close of the present run beyond the trail as it stood then
        run_, began, top = SPEC["trail_ranges"][n] * rng, None, None
        for b in held:
            c = b[4] * scale
            top = c if top is None else (max if sign > 0 else min)(top, c)
            line = top - sign * run_
            if floored and entry:                                          # it never sits past what was paid
                line = max(line, entry) if sign > 0 else min(line, entry)
            beyond = sign * (c - line) < 0
            began, right = ((began or b[1]), right) if beyond else (None, b[1])
        crossed = sign * (last[4] * scale - trail) < 0
        fresh = crossed and (began or last[1]) >= max(date.fromisoformat(SPEC["acts_from"]), since.date() if since else date.min)
    put("closed_past_trail", None if crossed is None else bool(crossed and fresh), no_trail)
    put("closed_past_trail_before", None if crossed is None else bool(crossed and not fresh), no_trail)
    # the new safety exit
    worst = (min if sign > 0 else max)((p["stop"] for p in have), default=None)
    floor = SPEC["venue_min"].get((h["platform"], kind))
    nearest = price * (1 - sign * floor) if floor and price else None
    clip = lambda x: x if nearest is None or x is None else (min if sign > 0 else max)(x, nearest)       # noqa: E731
    follow = clip(trail) if trail is not None and price and sign * (price - trail) > 0 else None
    fallback = clip(price - sign * SPEC["exit_ranges"][n] * rng) if price and rng and n else None
    missing = bool(readable and h["no_stop"])
    new_exit = follow
    if missing and fallback is not None:
        new_exit = fallback if follow is None else (max if sign > 0 else min)(fallback, follow)
    gain = sign * (follow - worst) / rng if follow is not None and worst and readable and not missing else None
    at_floor = "entry" if trail is not None and entry and abs(trail - entry) < 1e-9 * entry else "platform" if nearest is not None and new_exit == nearest else None
    put("exit_gain", None if gain is None else round(gain, 2), "No safety exit to move" if missing else "This platform doesn't give us safety exits" if not readable else "Decided at the next close" if trail is not None else no_trail)
    put("exit_worse_than_entry", sign * (worst - entry) < 0 if worst and entry else None, "No safety exit")
    # borrowed money: where the platform would close it by force (an estimate)
    if levs and price and rng:
        forced = [p["entry"] * (1 - sign / p["leverage"]) for p in levs]
        put("forced_close_ranges", round(min(sign * (price - x) for x in forced) / rng, 1))
        put("forced_before_exit", any(p["stop"] and sign * (p["stop"] - x) < 0 for p, x in zip(levs, forced)))
    else:
        put("forced_close_ranges", None if levs else math.inf, "No price")
        put("forced_before_exit", False)
    # the level it broke, when it was bought within days of a fresh break
    day, ch, below = base["daily"], SPEC["breakout_channel"], None
    level = None
    if ok and style == "swing":
        at = next((i for i, b in enumerate(day) if b[0] >= opened), len(day))
        for i in range(max(ch, at - SPEC["breakout_within"]), min(at + 1, len(day))):
            edge = max(b[2] for b in day[i - ch:i]) if sign > 0 else min(b[3] for b in day[i - ch:i])
            if sign * (day[i][4] - edge) > 0:
                level = edge * scale
                break
        if level is not None:
            below = sign * (level - day[-1][4] * scale) / rng
    put("below_break_ranges", None if below is None else round(below, 2), off or "No breakout found when you bought")
    last_day = day[-1][0] if day else None
    days = None
    if opened:
        days = (now.date() - opened).days if kind == "crypto" else _sessions(opened, (now.date() - opened).days)
    put("days_held", days, "Its opening date isn't known")
    avg = [(b, sum(x[4] for x in series[i - 42:i + 1]) / 43) for i, b in enumerate(series) if i >= 42] if weekly else []
    put("was_past_average", any(sign * (b[4] - a) > 0 for b, a in avg if opened and b[1] >= opened) if weekly and avg and opened and held else None, "Not enough weekly prices")
    e = base["members"].get("earnings") or {}
    left = _sessions(last_day, (e.get("value") or {}).get("days_to_report")) if e.get("available") and last_day else None
    if left == 1 and price_open(last_day, now):
        left = 0                                                       # that session has opened: the jump has happened
    put("sessions_to_report", left, "No report date")
    now_score = (base["members"].get("score") or {}).get("value")
    put("score_drop", score_then - now_score if score_then is not None and now_score is not None else None, "The score when you bought wasn't saved")
    extra = {"price": price, "range": rng, "range_word": "week" if weekly else "day", "best": best, "trail": trail, "exit": worst, "new_exit": new_exit, "at_floor": at_floor, "missing": h["no_stop"] if readable else None, "one_r": one, "one_r_estimated": estimated,
             "level": level, "sold": sold, "total": total, "close": last[4] * scale if last and scale else None, "average": avg[-1][1] * scale if avg and scale else None, "opened": opened and opened.isoformat(), "off": off, "belongs": follow if follow is not None else fallback,
             "report_in": (e.get("value") or {}).get("days_to_report"), "report_day": (last_day + timedelta(days=int((e.get("value") or {})["days_to_report"]))).isoformat() if e.get("available") and last_day and (e.get("value") or {}).get("days_to_report") is not None else None,
             "right_side_trail": right and right.isoformat(), "right_side_trend": max((b[1].isoformat() for b, a in avg if sign * (b[4] - a) > 0), default=None),
             "forced": (max if sign > 0 else min)([p["entry"] * (1 - sign / p["leverage"]) for p in levs], default=None)}
    return {"facts": out, "extra": extra}


def price_open(last_day: date, now: datetime) -> bool:
    """Has the first New York session after last_day opened?"""
    from zoneinfo import ZoneInfo

    import price_health

    d = last_day + timedelta(days=1)
    while not price_health.trading_day(d):
        d += timedelta(days=1)
    return now.astimezone(ZoneInfo("America/New_York")) >= datetime(d.year, d.month, d.day, 9, 30, tzinfo=ZoneInfo("America/New_York"))


def amount(act: str, reasons: list[str], h: dict, extra: dict, *, money: float, controls: float, excess: float | None = None) -> dict:
    """How much the action sells, or where the safety exit goes. The larger sale when two reasons fire."""
    units, price, sign = _f(h.get("units")) or 0, extra["price"] or 0, 1 if h["side"] == "long" else -1
    worse = lambda to: sum(not p["stop"] or sign * (to - p["stop"]) > 0 for p in h.get("rows") or []) if to else 0          # noqa: E731  the parts a new exit is better for
    if act == "raise":
        return {"exit": extra["new_exit"], "from": None if extra["missing"] else extra["exit"], "bare": extra["missing"] or 0, "improves": extra["missing"] or worse(extra["new_exit"])}
    parts = [p["position_id"] for p in h.get("rows") or []]
    if act == "close":
        only = [p for p in h.get("rows") or [] if p["stop"] and sign * (price - p["stop"]) < 0] if reasons == ["exit_passed"] else []
        sell, parts = (sum(p["units"] for p in only), [p["position_id"] for p in only]) if only else (units, parts)
    else:
        sells = []
        if "too_big" in reasons and h.get("controls"):
            sells.append((controls - SPEC["share_kept"] / 100 * money if excess is None else excess) / h["controls"] * units)
        if "target" in reasons:
            sells.append(extra["total"] / SPEC["third"] - (extra["sold"] or 0))
        sell = min(units, max(sells, default=0))
    share = sell / units if units else 0
    then = None
    if act == "part" and h.get("style") != "hold" and extra["missing"] is not None:
        then = extra["new_exit"]
        if "target" in reasons and h.get("entry") and extra["range"]:           # the first third sold starts the trail
            follow = (extra["best"] or price) - sign * SPEC["trail_ranges"]["swing"] * extra["range"]
            then = max(follow, h["entry"]) if sign > 0 else min(follow, h["entry"])
            if sign * (price - then) <= 0:                                     # the price has already fallen back past the trail: what was paid, for now
                then = h["entry"]
            if (h.get("way") or {}).get("trail", True) is False:
                then = h["entry"]
            floor = SPEC["venue_min"].get((h["platform"], h.get("kind")))
            then = (min if sign > 0 else max)(then, price * (1 - sign * floor)) if floor else then
        if then is not None and (sign * (price - then) <= 0 or not worse(then)):
            then = None                                                       # never looser than the one that is set
    return {"units": sell, "of": units, "parts": parts, "share": round(share, 4), "usd": round((h.get("value") or 0) * share, 2), "gain": round((h.get("pnl") or 0) * share, 2), "exit": then, "from": extra["exit"], "improves": worse(then)}


def run(h: dict, got: dict, base: dict, *, money: float, controls: float, excess: float | None = None) -> dict:
    """The holding through every funnel. → {act, reasons, amount, funnels: [{key, rows: [{key, state, why}]}], warnings: [key]}"""
    members = {k: {"available": v is not None, "value": v, "instance": f"position.{k}", "roots": {f"position.{k}"}} for k, (v, _w) in got["facts"].items()}
    members.update({k: {"available": bool(m["available"]), "value": m.get("value"), "instance": f"signal.{k}", "roots": {f"signal.{k}"}} for k, m in base["members"].items()})
    blank = {"available": False, "value": None, "instance": "none", "roots": set()}
    ctx = rules.Context(_Members(members, blank), None, set(), {}, lambda *_a: None)
    style, kind, funnels, fired = h.get("style"), base["kind"], [], {}
    for f in provided.position_funnels(h["side"]):
        rows = []
        for q in f["reasons"]:
            if style not in q["styles"] or kind not in q.get("kinds", (kind,)):
                continue
            if q["key"] in ("too_big", "nearly_big", "too_big_elsewhere") and h.get("fund") and not (h.get("leverage") or 1) > 1:       # a broad fund without borrowing has no size limit
                continue
            said = decision.evaluate({"version": decision.VERSION, "rule": q["rule"]}, base["groups"], ctx)["answer"]
            need = [k for k in _keys(q["rule"]) if k in got["facts"] and got["facts"][k][0] is None]
            why = next((got["facts"][k][1] for k in need if got["facts"][k][1]), "") or next((base["members"][k].get("note") or "" for k in _keys(q["rule"]) if k in base["members"] and not base["members"][k]["available"]), "")
            rows.append({"key": q["key"], "name": q["name"], "state": said if said in ("yes", "no") else "unknown", "why": why if said not in ("yes", "no") else ""})
        funnels.append({"key": f["key"], "name": f["name"], "rows": rows})
        fired[f["key"]] = [r["key"] for r in rows if r["state"] == "yes"]
    act = next((k for k in ("close", "part", "raise") if fired[k]), "hold")
    if act == "raise" and got["extra"]["new_exit"] is None:
        act = "hold"
    return {"act": act, "reasons": fired.get(act, []) if act != "hold" else [], "amount": amount(act, fired.get(act, []), h, got["extra"], money=money, controls=controls, excess=excess) if act != "hold" else {},
            "funnels": funnels, "warnings": fired["warn"], "facts": {k: v for k, (v, _w) in got["facts"].items() if v is not None and v != math.inf}, "extra": got["extra"]}


class _Members(dict):
    """A reading this style doesn't take is unknown, not a fault."""

    def __init__(self, have, blank):
        super().__init__(have)
        self.blank = blank

    def __missing__(self, _k):
        return self.blank


def _keys(rule: dict) -> list[str]:
    if "member" in rule:
        return [rule["member"]]
    return [k for v in rule.values() for x in (v if isinstance(v, list) else [v]) if isinstance(x, dict) for k in _keys(x)]


def at_risk(h: dict, act: dict | None, money: float) -> dict:
    """What it loses from today's price if its safety exits are hit, and on which line it counts (trade.md section 7).
    After the action George suggests: `after`."""
    sign, price = 1 if h["side"] == "long" else -1, _f(h.get("price"))
    size = h.get("controls") or h.get("value") or 0
    style = h.get("style")
    held = style == "hold" and side_owned(h)
    if held:
        return {"line": "held", "now": round(size * SPEC["fall_if_held"]["fund" if h.get("fund") else "other"], 2), "after": None}
    if h.get("no_stop") is None:
        return {"line": "unread", "now": round(size, 2), "after": None}
    m, all_units = dollars(h), sum(p["units"] for p in h["rows"])
    whole = lambda p: size * p["units"] / all_units if all_units else size / max(1, len(h["rows"]))                      # noqa: E731
    per = lambda p, exit_: whole(p) if not (exit_ and price) else max(0.0, sign * (price - exit_)) * p["units"] * m          # noqa: E731
    a, sold = (act or {}).get("act"), (act or {}).get("amount") or {}
    new, left, rows = sold.get("exit"), 1.0, h["rows"]
    if a == "close":
        rows = [p for p in rows if p["position_id"] not in sold["parts"]]
    elif a == "part":
        left = 1 - sold["share"]
    better = lambda s: new if new and (not s or not sold.get("bare") and sign * (new - s) > 0) else s                         # noqa: E731
    now, after = sum(per(p, p["stop"]) for p in h["rows"]), left * sum(per(p, better(p["stop"])) for p in rows)
    return {"line": "exits", "now": round(now, 2), "after": round(after, 2)}


def side_owned(h: dict) -> bool:
    return h["side"] == "long" and not (h.get("leverage") or 1) > 1
