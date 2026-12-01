"""🧭 Your waypoints: the member's own Journal in their Passage Plan (30 Nov 2026).

The facts, gathered without AI, for the "Your waypoints" part of the morning Passage Plan (navigator.write_plan):
- yesterday's closed trades (the member's own day), each with its result (percent, and money for the written plan)
  and how it ended against its plan: closed within its time, ran past it (held over 1.25 x its out-by days), its
  take-profit or stop;
- open positions that need a look: past their out-by day, reaching it within two days, within a normal day's move of
  their take-profit or stop (the asset's own average daily move over its last 20 days), or whose purpose the readings
  now run against (a trend trade whose Trend reading has turned against it, a long hold in a strong downtrend);
- loose ends: open positions with no purpose yet, and the last trading day if it still needs its check-in (the
  morning's first step, 1 Dec 2026: the Journal counts trading days only, trading_days.py);
- the run of trading days journaled and, on Mondays, the headline of the weekly Review.

Copied trades are left out (as in the Journal and the Review). Mood and notes never leave the Journal. A member who
has not used the Journal or traded gets None (no waypoints at all). Prints nothing about members.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

RAN_PAST = 1.25          # held over 1.25 x the out-by days: ran past its plan (as lib/plans.js ranPast)
SOON_DAYS = 2            # out-by within this many days: "due soon"
NORMAL_DAYS = 20         # the asset's normal daily move: its average absolute daily change over this many days


def _local_day(stamp, zone: ZoneInfo) -> str | None:
    try:
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).astimezone(zone).date().isoformat()
    except (TypeError, ValueError):
        return None


def _rows(query) -> list[dict]:
    try:
        return query.execute().data or []
    except Exception:
        return []


def normal_move(prices) -> float | None:
    """The average absolute daily change (percent) over the last NORMAL_DAYS closes of {t, c} bars."""
    closes = [b.get("c") for b in (prices or []) if isinstance(b, dict) and b.get("c")]
    closes = closes[-(NORMAL_DAYS + 1):]
    moves = [abs(b / a - 1) * 100 for a, b in zip(closes, closes[1:]) if a]
    return round(sum(moves) / len(moves), 2) if len(moves) >= 5 else None


def _plan_key(row: dict) -> tuple:
    return (str(row.get("connection_id") or ""), str(row.get("position_id") or ""))


def _name(row: dict) -> str:
    return str(row.get("symbol") or row.get("name") or "a position")


def _when(stamp) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _held_days(opened, until: datetime) -> int | None:
    try:
        start = datetime.fromisoformat(str(opened).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return max(0, (until - start).days)


def gather(db, user_id: str, zone: str = "UTC", now: datetime | None = None) -> dict | None:
    """The waypoints' facts, or None when there is nothing of the member's own to say."""
    now = now or datetime.now(timezone.utc)
    try:
        tz = ZoneInfo(zone or "UTC")
    except Exception:
        tz = ZoneInfo("UTC")
    today = now.astimezone(tz).date()
    yesterday = (today - timedelta(days=1)).isoformat()

    plans = {_plan_key(p): p for p in _rows(db.table("trade_plans").select(
        "connection_id,position_id,kind,take_profit,stop,out_days").eq("user_id", user_id))}
    since = (now - timedelta(days=3)).isoformat()
    closed_rows = _rows(db.table("trade_round_trips").select(
        "connection_id,position_id,asset_key,symbol,name,direction,opened_at,closed_at,result_pct,net_result_usd,"
        "exit_kind,copied").eq("user_id", user_id).gte("closed_at", since).order("closed_at").limit(200))
    open_rows = _rows(db.table("trade_open_positions").select(
        "connection_id,position_id,asset_key,symbol,name,direction,opened_at,entry_price,current_price,pnl_usd,"
        "invested_usd,copied,asset_class,leverage").eq("user_id", user_id).limit(2000))
    ask = lambda cols: db.table("journal_days").select(cols).eq("user_id", user_id).gte("day", (today - timedelta(days=60)).isoformat())  # noqa: E731
    try:                                       # "traded" needs sql/2026-12-31_journal_trading_days.sql
        got = ask("day,plan,mood,checked_in_at,traded").execute().data or []
    except Exception:
        got = _rows(ask("day,plan,mood,checked_in_at"))
    days = {str(r["day"])[:10]: r for r in got}

    closed = []
    for t in closed_rows:
        if t.get("copied") or _local_day(t.get("closed_at"), tz) != yesterday:
            continue
        plan = plans.get(_plan_key(t)) or {}
        held = None
        try:
            held = _held_days(t.get("opened_at"), datetime.fromisoformat(str(t["closed_at"]).replace("Z", "+00:00")))
        except (TypeError, ValueError, KeyError):
            pass
        out_days = plan.get("out_days")
        if plan and out_days and held is not None:
            against = "ran past its time" if held > out_days * RAN_PAST else "within its time"
        else:
            against = None
        closed.append({
            "asset": _name(t), "direction": t.get("direction"), "purpose": plan.get("kind"),
            "result_pct": None if t.get("result_pct") is None else round(float(t["result_pct"]), 1),
            "result_usd": None if t.get("net_result_usd") is None else round(float(t["net_result_usd"]), 2),
            "held_days": held, "out_by_days": out_days, "against_plan": against,
            "how_it_closed": t.get("exit_kind"),
        })

    # The member's own positions: not copied ones, and not eToro's staking rewards and airdrops, which arrive as small
    # positions of their own each month (1 Dec 2026: "200 new positions" counted those).
    own_open = [p for p in open_rows if not p.get("copied") and not reward_position(p)]
    keys = sorted({p["asset_key"] for p in own_open if p.get("asset_key")})
    market = {r["asset_key"]: r for r in _rows(db.table("asset_market").select("asset_key,prices").in_(
        "asset_key", keys[:80]))} if keys else {}
    trend = {}
    if keys:
        for r in _rows(db.table("readings_daily").select("asset_key,day,trend").in_("asset_key", keys[:80]).gte(
                "day", (today - timedelta(days=5)).isoformat()).order("day", desc=True)):
            trend.setdefault(r["asset_key"], r.get("trend"))

    attention, no_purpose = [], 0
    for p in own_open:
        plan = plans.get(_plan_key(p))
        if not plan:
            opened = _when(p.get("opened_at"))
            if opened and now - opened <= timedelta(days=NEW_DAYS):      # only new ones: older ones aren't nagged
                no_purpose += 1
            continue
        short = p.get("direction") == "short"
        held = _held_days(p.get("opened_at"), now)
        notes = []
        out_days = plan.get("out_days")
        if out_days and held is not None:
            if held > out_days * RAN_PAST:
                notes.append(f"held {held} days, past its out-by of {out_days} days")
            elif held >= out_days:
                notes.append(f"reached its out-by of {out_days} days")
            elif out_days - held <= SOON_DAYS:
                notes.append(f"reaches its out-by of {out_days} days in {out_days - held} day{'s' if out_days - held != 1 else ''}")
        price = p.get("current_price")
        move = normal_move((market.get(p.get("asset_key")) or {}).get("prices"))
        try:
            price = float(price) if price else None
        except (TypeError, ValueError):
            price = None
        for label, level in (("take-profit", plan.get("take_profit")), ("stop", plan.get("stop"))):
            try:
                level = float(level) if level else None
            except (TypeError, ValueError):
                level = None
            if price and level and move:
                gap = abs(level / price - 1) * 100
                if gap <= move:
                    notes.append(f"{gap:.1f}% from its {label} ({level:g}), within a normal day's move of about {move:.1f}%")
        reading = trend.get(p.get("asset_key"))
        kind = plan.get("kind")
        if reading is not None:
            if kind == "trend" and ((reading <= -20 and not short) or (reading >= 20 and short)):
                notes.append(f"opened to follow a trend; its Trend reading is now {reading:+.0f}, against it")
            elif kind == "hold" and not short and reading <= -50:
                notes.append(f"a long-term hold; its Trend reading is {reading:+.0f}, a strong downtrend")
        if notes:
            pnl_pct = None
            try:
                if p.get("pnl_usd") is not None and p.get("invested_usd"):
                    pnl_pct = round(float(p["pnl_usd"]) / float(p["invested_usd"]) * 100, 1)
            except (TypeError, ValueError, ZeroDivisionError):
                pass
            attention.append({"asset": _name(p), "direction": p.get("direction"), "purpose": kind,
                              "open_result_pct": pnl_pct,
                              "open_result_usd": None if p.get("pnl_usd") is None else round(float(p["pnl_usd"]), 2),
                              "notes": notes})

    # trading days: days with a trade of their own opened or closed (no copies, rewards or airdrops), or a course
    import trading_days

    since = (today - timedelta(days=60)).isoformat()
    lo = (now - timedelta(days=62)).isoformat()
    traded = set()
    for col in ("opened_at", "closed_at"):
        for t in _rows(db.table("trade_round_trips").select("opened_at,closed_at,copied,reward").eq("user_id", user_id)
                       .gte(col, lo).limit(2000)):
            if not t.get("copied") and not t.get("reward"):
                traded.add(_local_day(t.get(col), tz))
    for p in open_rows:
        if not p.get("copied") and not reward_position(p):
            traded.add(_local_day(p.get("opened_at"), tz))
    traded.discard(None)
    last = trading_days.last_trading_day(days, traded, today.isoformat(), (today - timedelta(days=14)).isoformat())
    run = trading_days.streak(days, traded, today.isoformat(), since)
    uses_journal = bool(days) or bool(plans)

    review = None
    if today.weekday() == 0:
        rows = _rows(db.table("trade_reviews").select("week_start,review").eq("user_id", user_id).eq(
            "scope", "journal:week").order("week_start", desc=True).limit(1))
        words = ((rows[0].get("review") or {}).get("words") or {}) if rows else {}
        if words.get("headline"):
            review = str(words["headline"])[:400]

    if not (closed or attention or no_purpose or uses_journal or review):
        return None
    return {
        "yesterday": yesterday,
        "closed_yesterday": closed,
        "open_needing_a_look": attention,
        "open_without_a_purpose": no_purpose,
        "last_trading_day": last,
        "last_trading_day_checked_in": bool(last and trading_days.checked_in(days.get(last))),
        "trading_days_in_a_row_journaled": run,
        "uses_journal": uses_journal,
        "weekly_review_headline": review,
    }


NEW_DAYS = 7                      # a position opened this recently counts as new


def reward_position(p: dict) -> bool:
    """An open staking reward or airdrop (tradelog.is_reward's rule, from what the open position keeps): a small
    unleveraged crypto buy in a coin eToro stakes, credited in the first two weeks of a month, or an airdropped coin."""
    import tradelog
    if (p.get("asset_class") or "crypto") != "crypto" or (p.get("leverage") or 1) != 1 or p.get("direction") == "short":
        return False
    try:
        invested = float(p.get("invested_usd") or 0)
    except (TypeError, ValueError):
        return False
    if not invested or invested >= tradelog.REWARD_MAX_USD:
        return False
    sym = str(p.get("symbol") or "").upper()
    if sym in tradelog.AIRDROPS:
        return True
    opened = _when(p.get("opened_at"))
    return sym in tradelog.STAKING and opened is not None and opened.day <= 14


def todo_line(facts: dict | None) -> str:
    """The closing to-do, written without AI: one visit to the Daily log this morning (the check-in on the last trading
    day if it's still to do, then today's course), and the loose ends."""
    if not facts:
        return ""
    last = facts.get("last_trading_day")
    if last and not facts.get("last_trading_day_checked_in"):
        when = "yesterday" if last == facts.get("yesterday") else date.fromisoformat(last).strftime("%A")
        line = f"Start in your Daily log: check in on {when}, your last trading day, then chart today's course."
    else:
        line = "Chart today's course in your Daily log this morning, and check in on how it went this evening or tomorrow morning."
    n = facts.get("open_without_a_purpose") or 0
    if n:
        line += f" Give {'your new position' if n == 1 else f'your {n} new positions'} a purpose while you're there."
    run = facts.get("trading_days_in_a_row_journaled") or 0
    if run >= 2:
        line += f" You've journaled {run} trading days in a row: keep it going."
    return line
