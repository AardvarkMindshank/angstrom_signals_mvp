"""📔 The Journal's Review (29 Nov 2026, approved mock-up G): a graphical review of a member's week or month.

What it is made of, all worked out here from the member's own data (their trades, the plans they gave them, their daily
check-ins, and MarketNavi's readings saved with each trade):
- findings: up to four charts, each only when the data holds something, each with its evidence ("early" while the
  sample is small): trades that ran past their plan, how days you kept your plan went, what you traded against the
  market it met, and how Tired days compare with the rest;
- "still gathering": the comparisons that need more data first, with how far along they are;
- the words: a two-sentence headline, a short title per finding, one line for the list of past reviews and up to two
  questions, written by the AI from the same numbers and checked with the Trade log's advice guard. When the AI is not
  available or its answer fails the check, the app writes plain words from the numbers itself (none stored here).

When (1 Dec 2026): written by themselves, never asked for: each week's review the Monday after (from 06:00 in the
member's time zone) and each month's on the 1st, for every member, with a bell notification and an email for the
newest. The last 12 weeks and 6 months are filled in too. A period with no trading day of their own (trading_days.py)
gets an empty review saying so (or that there were only copied trades). A recent review is written again, once, when
trades for its period arrive after it (the broker syncs daily). Rows live in trade_reviews with scope "journal:week"
or "journal:month" and week_start = the period's first day.
Logs only counts, never trades, amounts, notes or names.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

KINDS = ("trend", "dip", "swing", "hold", "hedge", "punt")
KIND_WORDS = {"trend": "follow a trend", "dip": "buy a dip", "swing": "short swing", "hold": "long-term hold", "hedge": "hedge", "punt": "a punt"}
STATES = ("up", "mixed", "side", "down")
MAX_PER_PASS = 8
EARLY_BELOW = {"ran_past": 5, "kept": 30, "matrix": 10, "tired": 5}     # under these counts a finding is "early"
GATHER = {"sure": 15, "mood": 30, "holds": 5}


def _zone(name) -> ZoneInfo:
    try:
        return ZoneInfo(str(name or "UTC"))
    except Exception:
        return ZoneInfo("UTC")


def _day(iso, zone) -> date | None:
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(zone).date()
    except Exception:
        return None


def period(kind: str, start: date) -> tuple[date, date]:
    if kind == "month":
        first = start.replace(day=1)
        nxt = (first + timedelta(days=32)).replace(day=1)
        return first, nxt - timedelta(days=1)
    monday = start - timedelta(days=start.weekday())
    return monday, monday + timedelta(days=6)


def _state(readings) -> str | None:
    r = str((readings or {}).get("regime") or "")
    try:
        t = float((readings or {}).get("trend") or 0)
    except (TypeError, ValueError):
        t = 0.0
    if r == "trending_mixed":
        return "mixed"
    if r == "trending_up" or (r == "trending" and t > 0):
        return "up"
    if r == "trending_down" or (r == "trending" and t <= 0):
        return "down"
    return "side" if r else None


def _held(t) -> int:
    a, b = _day(t.get("opened_at"), timezone.utc), _day(t.get("closed_at"), timezone.utc)
    return max(1, (b - a).days) if a and b else 1


def _past(held, out) -> bool:
    return bool(out and held > out * 1.25)


def _day_state(row) -> str:
    answered = [p.get("s") for p in (row.get("plan") or []) if isinstance(p, dict) and p.get("s")]
    if not answered:
        return ""
    if all(s == "k" for s in answered):
        return "k"
    if "k" not in answered and "p" not in answered:
        return "n"
    return "p"


def _avg(xs):
    xs = [float(x) for x in xs if x is not None]
    return round(sum(xs) / len(xs), 2) if xs else None


def compute(trips: list[dict], plans: dict, days: dict, snaps: dict, kind: str, start: date, end: date, zone,
            open_days: set | None = None) -> dict:
    """The review's numbers. trips: the member's own trades (closed), plans by (connection_id, position_id), days: check-in
    rows by date, snaps: entry readings by trade id, open_days: days a position still open was opened (their own).
    Days are counted on trading days only (trading_days.py, 1 Dec 2026)."""
    import trading_days
    own = [t for t in trips if not t.get("copied") and not t.get("reward")]
    plan = lambda t: plans.get((str(t.get("connection_id")), str(t.get("position_id"))))        # noqa: E731
    cday = lambda t: _day(t.get("closed_at"), zone)                                            # noqa: E731
    oday = lambda t: _day(t.get("opened_at"), zone)                                            # noqa: E731
    look_from = end - timedelta(days=89)                     # patterns read over the last 90 days to the period's end
    closed_in = [t for t in own if cday(t) and start <= cday(t) <= end]
    opened_in = [t for t in own if oday(t) and start <= oday(t) <= end]
    closed_90 = [t for t in own if cday(t) and look_from <= cday(t) <= end]
    findings = []

    # 1 · trades that ran past their plan (this period)
    timed = [t for t in closed_in if plan(t) and plan(t).get("out_days")]
    rows = [{"name": t.get("symbol") or t.get("name") or "?", "kind": plan(t)["kind"], "plan": int(plan(t)["out_days"]), "held": _held(t),
             "res": t.get("result_pct")} for t in timed]
    rows.sort(key=lambda r: (not _past(r["held"], r["plan"]), -r["held"]))
    over = [r for r in rows if _past(r["held"], r["plan"])]
    if over:
        kinds = {r["kind"] for r in over}
        findings.append({"id": "ran_past", "n": len(rows), "over": len(over), "kind": next(iter(kinds)) if len(kinds) == 1 else None,
                         "rows": rows[:6], "early": len(rows) < EARLY_BELOW["ran_past"], "weight": len(over) / max(1, len(rows)) + .5})

    # 2 · days you kept your plan, and how the trades closed on those days went (last 90 days)
    groups = {"k": [], "p": [], "n": []}
    counted = 0
    for d, row in days.items():
        st = _day_state(row)
        if not st or not (look_from <= d <= end):
            continue
        res = [t.get("result_pct") for t in closed_90 if cday(t) == d]
        if res:
            groups[st].append(_avg(res))
            counted += 1
    if counted >= 3 and sum(1 for g in groups.values() if g) >= 2:
        findings.append({"id": "kept", "days": counted, "need": EARLY_BELOW["kept"],
                         "groups": {k: {"days": len(v), "avg": _avg(v)} for k, v in groups.items()},
                         "early": counted < EARLY_BELOW["kept"], "weight": .9})

    # 3 · what you traded, and the market it met (closed in the last 90 days, with a purpose and a reading at entry)
    cells, n_m = {}, 0
    for t in closed_90:
        p, s = plan(t), _state(snaps.get(t.get("id")))
        if p and s and t.get("result_pct") is not None:
            cells.setdefault(p["kind"], {}).setdefault(s, []).append(float(t["result_pct"]))
            n_m += 1
    if n_m >= 3:
        top = sorted(cells, key=lambda k: -sum(len(v) for v in cells[k].values()))[:4]
        findings.append({"id": "matrix", "n": n_m, "rows": [{"kind": k, "cells": {s: {"n": len(cells[k].get(s, [])), "avg": _avg(cells[k].get(s, []))}
                                                                                    for s in STATES}} for k in top],
                         "early": n_m < EARLY_BELOW["matrix"], "weight": .8})

    # 4 · Tired days against the rest: trades opened per day, and how many had a take-profit or a stop (last 90 days)
    tired_days = [d for d, r in days.items() if look_from <= d <= end and "tired" in (r.get("tags") or [])]
    other_days = [d for d, r in days.items() if look_from <= d <= end and (r.get("mood") or r.get("checked_in_at")) and "tired" not in (r.get("tags") or [])]
    if len(tired_days) >= 2 and other_days:
        def opened_on(ds):
            got = [t for t in own if oday(t) in set(ds)]
            return {"days": len(ds), "trades": len(got), "planned": sum(1 for t in got if plan(t) and (plan(t).get("take_profit") or plan(t).get("stop")))}
        ti, ot = opened_on(tired_days), opened_on(other_days)
        if ti["trades"]:
            findings.append({"id": "tired", "tired": ti, "other": ot, "early": len(tired_days) < EARLY_BELOW["tired"],
                             "weight": .7 + (.3 if ti["trades"] / ti["days"] > ot["trades"] / max(1, ot["days"]) else 0)})

    findings.sort(key=lambda f: -f["weight"])
    # still gathering
    sure_n = sum(1 for t in closed_90 if plan(t) and plan(t).get("sure"))
    mood_n = sum(1 for d, r in days.items() if r.get("mood") and any(cday(t) == d for t in closed_90))
    holds_n = sum(1 for t in closed_90 if plan(t) and plan(t)["kind"] in ("hedge", "hold"))
    gathering = [{"id": k, "have": v, "need": GATHER[k]} for k, v in (("sure", sure_n), ("mood", mood_n), ("holds", holds_n)) if v < GATHER[k]]
    traded = ({oday(t) for t in own} | {cday(t) for t in own} | set(open_days or ())) - {None}
    period_days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    tdays = [d for d in period_days if trading_days.trading_day(days.get(d), d in traded)]
    checked = sum(1 for d in tdays if trading_days.checked_in(days.get(d)))
    return {"kind": kind, "start": start.isoformat(), "end": end.isoformat(), "closed": len(closed_in), "opened": len(opened_in),
            "checked_in": checked, "days": (end - start).days + 1, "trading_days": len(tdays),
            "journaled": sum(1 for d in tdays if trading_days.journaled(days.get(d))),
            "net_pct": _avg([t.get("result_pct") for t in closed_in]), "findings": findings[:4], "gathering": gathering}


# ---- the words ------------------------------------------------------------------------------------------------------
SYSTEM = (
    "You write the words for a trader's {kind}ly Journal review in MarketNavi, a descriptive market-readings app. The "
    "charts are already drawn from the numbers you are given; you add a headline, a short title for each finding, one "
    "line for a list of past reviews, and up to two questions. You are a mirror, not a tipster.\n"
    "Rules, all mandatory:\n"
    "1. Use ONLY the numbers given. Never invent trades, numbers or dates.\n"
    "2. Never give advice: no buy, sell or hold suggestions, no targets, no predictions, no 'you should'.\n"
    "3. Describe what happened together, never a cause.\n"
    "4. A finding marked early is 'early': say so gently or keep the title modest.\n"
    "5. Words: the member's own plan for each day is their course (they chart a trading day's course and say at its "
    "check-in, that evening or the next morning, whether they kept it); a trade's purpose, take-profit, stop and out-by "
    "time are its plan. Only trading days count: trading_days is how many days they traded, checked_in and journaled "
    "(a course and a check-in) count trading days only; never count days off against them.\n"
    "6. Plain, friendly words, in {language}. Titles at most 7 words. Headline at most 2 short sentences. Line at most 8 words. "
    "Questions are open questions to think about, at most 20 words each.\n"
    "Answer with JSON only: {{\"headline\": str, \"line\": str, \"titles\": {{finding id: str}}, \"questions\": [str]}}."
)


def _forbidden(text: str) -> bool:
    import tradelog_coach

    low = text.lower()
    return any(re.search(rule, low) for rule in tradelog_coach.FORBIDDEN)


def words(nums: dict, provider: str, language: str = "English", chat=None) -> dict | None:
    """The AI's words for these numbers, checked; None when there is no AI answer that passes (the app then writes
    plain words itself)."""
    if not nums["findings"] and not nums["closed"] and not nums["checked_in"]:
        return None
    if chat is None:
        import ai_providers

        chat = lambda system, msgs: ai_providers.chat(provider, system, msgs, max_tokens=700, json_only=True)[0]  # noqa: E731
    system = SYSTEM.format(kind=nums["kind"], language=language)
    msgs = [{"role": "user", "content": "Numbers:\n" + json.dumps(nums, default=str)}]
    for _ in range(2):
        try:
            text = chat(system, msgs)
            m = re.search(r"\{.*\}", text or "", re.S)
            got = json.loads(m.group(0)) if m else None
        except Exception:
            return None
        ok = isinstance(got, dict) and isinstance(got.get("headline"), str) and isinstance(got.get("titles", {}), dict)
        if ok:
            ids = {f["id"] for f in nums["findings"]}
            out = {"headline": got["headline"][:400], "line": str(got.get("line") or "")[:90],
                   "titles": {k: str(v)[:80] for k, v in (got.get("titles") or {}).items() if k in ids},
                   "questions": [str(q)[:200] for q in (got.get("questions") or []) if isinstance(q, str)][:2]}
            blob = " ".join([out["headline"], out["line"], *out["titles"].values(), *out["questions"]])
            if not _forbidden(blob):
                return out
        msgs = msgs + [{"role": "assistant", "content": text or ""},
                       {"role": "user", "content": "That broke the rules (advice-like wording or wrong shape). Write it again, JSON only."}]
    return None


# ---- writing rows ---------------------------------------------------------------------------------------------------
def _load(supabase, user_id: str, end: date, zone, back: int = 220) -> tuple[list, dict, dict, dict]:
    """Their trades, plans, days (the <back> days before end) and entry readings: enough for every review still filled in."""
    from tradelog_insights import _rows

    trips = [t for t in _rows(supabase, "trade_round_trips", "*", user_id) if not t.get("reward")]
    try:
        prow = supabase.table("trade_plans").select("connection_id,position_id,kind,take_profit,stop,out_days,sure").eq("user_id", user_id).limit(5000).execute().data or []
    except Exception:
        prow = []
    plans = {(str(p["connection_id"]), str(p["position_id"])): p for p in prow}
    drows = []
    for cols in ("day,mood,plan,tags,checked_in_at,traded", "day,mood,plan,tags,checked_in_at"):   # "traded": sql/2026-12-31
        try:
            drows = supabase.table("journal_days").select(cols).eq("user_id", user_id) \
                .gte("day", (end - timedelta(days=back)).isoformat()).lte("day", end.isoformat()).limit(800).execute().data or []
            break
        except Exception:
            continue
    days = {date.fromisoformat(str(r["day"])[:10]): r for r in drows}
    since = (end - timedelta(days=back)).isoformat()
    ids = {t["id"] for t in trips if str(t.get("closed_at") or "")[:10] >= since}
    snaps = {}
    if ids:
        for s in _rows(supabase, "trade_snapshots", "round_trip_id,moment,readings", user_id, "round_trip_id", "moment"):
            if s["round_trip_id"] in ids and s.get("moment") == "entry":
                snaps[s["round_trip_id"]] = s.get("readings") or {}
    return trips, plans, days, snaps


def _open_days(supabase, user_id: str, zone) -> set:
    """The days their positions still open were opened (their own: no copies, staking rewards or airdrops)."""
    import journal_waypoints

    try:
        rows = supabase.table("trade_open_positions").select("opened_at,copied,asset_class,leverage,direction,invested_usd,symbol") \
            .eq("user_id", user_id).limit(2000).execute().data or []
    except Exception:
        return set()
    return {_day(p.get("opened_at"), zone) for p in rows if not p.get("copied") and not journal_waypoints.reward_position(p)} - {None}


def _bounds(start: date, end: date, zone) -> tuple[str, str]:
    """A period's local days as UTC times: [from, to)."""
    lo = datetime.combine(start, datetime.min.time(), zone).astimezone(timezone.utc)
    hi = datetime.combine(end + timedelta(days=1), datetime.min.time(), zone).astimezone(timezone.utc)
    return lo.isoformat(), hi.isoformat()


def trade_count(supabase, user_id: str, start: date, end: date, zone) -> int | None:
    """How many trades of their own the Trade log holds for a period (round trips opened or closed in it, and
    positions still open that were opened in it), counted in the database. Stored with each review, so a trade that
    arrives later (the broker syncs daily) is noticed and the review written again, once. None when it can't be read."""
    lo, hi = _bounds(start, end, zone)
    span = f"and(opened_at.gte.{lo},opened_at.lt.{hi}),and(closed_at.gte.{lo},closed_at.lt.{hi})"
    try:
        trips = supabase.table("trade_round_trips").select("id", count="exact", head=True).eq("user_id", user_id) \
            .eq("reward", False).not_.is_("copied", True).or_(span).execute()
        opens = supabase.table("trade_open_positions").select("id", count="exact", head=True).eq("user_id", user_id) \
            .not_.is_("copied", True).gte("opened_at", lo).lt("opened_at", hi).execute()
        return int(trips.count or 0) + int(opens.count or 0)
    except Exception:
        return None


def write_one(supabase, row: dict, chat=None, notify=None, loaded=None) -> str:
    """Write one waiting review. A period with no trading day of their own (no trade of theirs opened or closed, no
    course charted) gets an empty review that says why: nothing at all, or only copied trades. Returns "written",
    "empty" or "failed". loaded: this member's data, already read for another of their reviews."""
    import tradelog_reviews

    user_id, scope = row["user_id"], str(row.get("scope") or "journal:week")
    kind = "month" if scope.endswith("month") else "week"
    start, end = period(kind, date.fromisoformat(str(row["week_start"])[:10]))
    ask = row.get("review") or {}
    zone = _zone(ask.get("zone"))
    trips, plans, days, snaps, open_days = loaded or (*_load(supabase, user_id, date.today(), zone), _open_days(supabase, user_id, zone))
    nums = compute(trips, plans, days, snaps, kind, start, end, zone, open_days)
    base = {"zone": ask.get("zone") or "UTC", "trade_count": trade_count(supabase, user_id, start, end, zone),
            "rewritten": bool(ask.get("rewritten")), "auto": bool(ask.get("auto")), "written_at": datetime.now(timezone.utc).isoformat()}
    provider = ""
    if not nums["trading_days"]:
        copied = any(t.get("copied") and (start <= (_day(t.get("opened_at"), zone) or date.min) <= end
                                         or start <= (_day(t.get("closed_at"), zone) or date.min) <= end) for t in trips)
        review = {"empty": True, "reason": "copied" if copied else "none", "kind": kind, "start": start.isoformat(),
                  "end": end.isoformat(), **base}
    else:
        said = None
        if nums["findings"] or nums["closed"]:
            try:
                import ai_providers

                provider = ai_providers.pick("navigator", tradelog_reviews._ai_choice(supabase, user_id))
                said = words(nums, provider, tradelog_reviews._language(row.get("language")), chat)
            except Exception:
                said = None
        review = {**nums, "words": said, **base}
    try:
        supabase.table("trade_reviews").update({"review": review, "provider": provider[:20]}) \
            .eq("user_id", user_id).eq("week_start", row["week_start"]).eq("scope", scope).execute()
    except Exception:
        return "failed"
    if ask.get("auto") and not review.get("empty"):
        (notify or tell_member)(supabase, user_id, kind, start, end)
    return "empty" if review.get("empty") else "written"


def tell_member(supabase, user_id: str, kind: str, start: date, end: date) -> None:
    """A bell notification and an email: the review is ready."""
    label = f"{start.strftime('%d %b')} to {end.strftime('%d %b')}" if kind == "week" else start.strftime("%B %Y")
    msg = f"Your Journal review for {label} is ready."
    try:
        supabase.table("user_notifications").insert({"user_id": user_id, "alert_type": "journal_review", "asset_name": "",
                                                     "message": msg}).execute()
    except Exception:
        pass
    try:
        import beta_worker as bw
        from email_brand import render_email
        from run_alerts import user_email

        to = user_email(supabase, user_id)
        if not to:
            return
        page, plain = render_email(f"Your {kind}ly Journal review", [
            msg, "It shows how your trades went against their plans, how your days went, and a question or two to think about.",
            "Open it in MarketNavi: Journal › Review."], button=("Open the review", "https://app.marketnavi.ai/#journal/review"))
        bw._send_resend(to, f"Your {kind}ly Journal review is ready", page, plain)
    except Exception:
        pass


BACK_WEEKS, BACK_MONTHS = 12, 6       # how far back every member's reviews are filled in
NOTIFY_DAYS = 3                       # a review is announced (bell and email) only while it is this fresh
LATE_CHECK = {"week": 2, "month": 1}  # the newest weeks / months checked for trades that arrived after their review


def _members(supabase) -> list[str]:
    """Every member (each account has a preferences row: sql/2027-01-01_new_member_rows.sql)."""
    try:
        return sorted({r["user_id"] for r in supabase.table("user_preferences").select("user_id").limit(10000).execute().data or []})
    except Exception:
        return []


def due_periods(local: datetime) -> dict:
    """The finished weeks and months whose review is due by now (a week's from 06:00 on the Monday after, a month's
    from 06:00 on the 1st), newest first: {"week": [monday, ...], "month": [first, ...]}."""
    cutoff = (local - timedelta(hours=6)).date()
    week = cutoff - timedelta(days=cutoff.weekday()) - timedelta(days=7)
    month = (cutoff.replace(day=1) - timedelta(days=1)).replace(day=1)
    weeks = [week - timedelta(days=7 * i) for i in range(BACK_WEEKS)]
    months = [month]
    for _ in range(BACK_MONTHS - 1):
        months.append((months[-1] - timedelta(days=1)).replace(day=1))
    return {"week": weeks, "month": months}


def _zone_name(supabase, uid: str, settings: dict) -> str:
    if settings.get("timezone"):
        return settings["timezone"]
    try:
        a = supabase.table("alert_preferences").select("digest_tz").eq("user_id", uid).limit(1).execute().data or []
        return (a[0] or {}).get("digest_tz") or "UTC" if a else "UTC"
    except Exception:
        return "UTC"


def schedule(supabase, now: datetime | None = None) -> int:
    """Every member's reviews, written by themselves: each finished week and month (the last 12 weeks and 6 months)
    that has no review yet is queued, newest first; the newest week or month is announced (bell and email) when its
    review is written, while fresh. A recent review is queued again, once, when trades arrive for its period after it
    was written. Returns how many were queued."""
    now = now or datetime.now(timezone.utc)
    queued = 0
    for uid in _members(supabase):
        try:
            prefs = supabase.table("user_preferences").select("settings").eq("user_id", uid).limit(1).execute().data or []
            settings = ((prefs[0] or {}).get("settings") or {}) if prefs else {}
        except Exception:
            settings = {}
        zname = _zone_name(supabase, uid, settings)
        zone = _zone(zname)
        local = now.astimezone(zone)
        try:
            have = {(r["scope"], str(r["week_start"])[:10]): r.get("review") or {} for r in supabase.table("trade_reviews")
                    .select("scope,week_start,review").eq("user_id", uid).like("scope", "journal:%").limit(200).execute().data or []}
        except Exception:
            continue
        for kind, starts in due_periods(local).items():
            for i, start in enumerate(starts):
                scope, key = f"journal:{kind}", start.isoformat()
                got = have.get((scope, key))
                fresh = i == 0 and (local.date() - (period(kind, start)[1] + timedelta(days=1))).days < NOTIFY_DAYS
                try:
                    if got is None:
                        supabase.table("trade_reviews").insert({"user_id": uid, "week_start": key, "scope": scope,
                                                                "language": str(settings.get("language") or "en")[:10],
                                                                "review": {"pending": True, "zone": zname, "auto": fresh}}).execute()
                        queued += 1
                    elif i < LATE_CHECK[kind] and not got.get("pending") and not got.get("rewritten") and got.get("trade_count") is not None:
                        s, e = period(kind, start)
                        n = trade_count(supabase, uid, s, e, _zone(got.get("zone") or zname))
                        if n is not None and n > got["trade_count"]:
                            supabase.table("trade_reviews").update({"review": {"pending": True, "zone": got.get("zone") or zname,
                                                                               "auto": False, "rewritten": True}}) \
                                .eq("user_id", uid).eq("scope", scope).eq("week_start", key).execute()
                            queued += 1
                except Exception:
                    pass
    return queued


def run(supabase, minute: int | None = None, chat=None) -> str:
    """One pass: queue what is due (hourly), then write what is waiting, newest first, reading each member's data once."""
    asked = schedule(supabase) if (minute is None or minute < 5) else 0
    try:
        rows = (supabase.table("trade_reviews").select("user_id,week_start,scope,language,review").like("scope", "journal:%")
                .eq("review->>pending", "true").order("week_start", desc=True).limit(MAX_PER_PASS).execute().data or [])
    except Exception:
        rows = []
    done = {"written": 0, "empty": 0, "failed": 0}
    cache = {}
    for r in rows:
        try:
            zone = _zone((r.get("review") or {}).get("zone"))
            key = (r["user_id"], str(zone))
            if key not in cache:
                cache[key] = (*_load(supabase, r["user_id"], date.today(), zone), _open_days(supabase, r["user_id"], zone))
            done[write_one(supabase, r, chat, loaded=cache[key])] += 1
        except Exception:
            done["failed"] += 1
    return f"{asked} queued, {len(rows)} waiting, {done['written']} written, {done['empty']} with no trading day, {done['failed']} failed"
