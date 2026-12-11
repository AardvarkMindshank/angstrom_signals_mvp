"""
✨ AI Navigator on Tides: what it knows about the macro layer, and Today's AI Passage Plan.

Opened from the Tides panel, the Navigator (the app's one AI, advisor.py) is also given the day's Tides record, the
macro calendar, and this person's watchlist and funnels with their Candidates, so it can answer questions about the
currents and the tide from the readings themselves.

Today's AI Passage Plan is a fixed request with a fixed layout (Conditions, Weather on the route, Your vessels,
Hazards, Things to watch). One plan per person per day: it is saved in the logbook (navigator_logbook,
sql/2026-11-24_navigator_logbook.sql) with the readings it used, so it can be read again later and graded once its
horizon has passed. Without the table, the plan is kept for this browser session only.

House rules (the Tides brief): grounded in the readings only, plain trading words beside the sailing words,
descriptions and things to watch, never buy or sell; facts kept apart from expectations, which are marked as such.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import macro_calendar as mc
import tides as td

PASSAGE_KIND = "passage_plan"

TIDES_RULES = """Tides (the macro layer): its readings and the macro calendar are below, and this person's watchlist
and funnels are in their part. When they ask about the currents, the tide, the sea state, the winds or the macro
calendar, from any entry point:
- Answer only from these readings and events. Quote the reading behind each statement (for example "dollar: rising,
  band high, 30-day change +2.1%"). If something is not in the readings, say so; never bring in outside news, prices
  or forecasts.
- Use the sailing words with the plain trading words beside them: tide coming in (risk-supportive), slack (mixed),
  going out (risk-defensive); sea calm/moderate/rough/storm (low/normal/high/extreme volatility); headwind or
  tailwind for a market and direction.
- Keep facts and expectations apart. Facts are the readings. Anything about what may happen next is an expectation:
  label it "Expectation:" and say what would show it right or wrong, and over what time.
- Describe conditions, risks and what to watch. Never say buy, sell, enter or exit; the person decides.
- Macro conditions are slow: they frame risk, they do not time trades. Say so when someone asks about timing.
- How Tides works (fixed rules): each current's band is its level against its own last 5 years (very low to very
  high, 0-100); its pull is its 30-day move against the usual size of such a move (rising or falling, else flat);
  each family averages its voting currents; the Tide is the weighted sum (money and rates 30%, growth and credit 30%,
  safe havens 20%, rotation 20%): above +0.20 coming in, below -0.20 going out, else slack, and a new label counts
  only after 5 daily closes. Gold, oil and the yield curve are shown but do not vote. Sea state averages the VIX's and
  Bitcoin's volatility scores. Crypto Fear & Greed is shown on its own and never votes."""

PASSAGE_REQUEST = """Write Today's AI Passage Plan for me from the Tides readings, the calendar and my watchlist and
funnels. Use exactly these headings, short and plain, in this order:

**⚓ Conditions** - the tide and the sea in one or two lines, with the plain trading words, and how long the tide has
held or whether it is turning.
**🌦️ Weather on the route** - the scheduled events in the next 7 days, each with the currents it is most likely to
move and which of my assets or funnels lean on those currents.
**⛵ Your vessels** - my funnel Candidates first, then my watchlist assets, grouped by market: the wind for that market
and direction (tailwind, headwind or neither) and the currents behind it. Name the assets.
**🪨 Hazards** - currents running against my positions, events to be careful around, anything at an extreme band.
**🔭 Things to watch** - what would change the picture (for example the tide holding 5 closes, a current turning),
each as a labelled Expectation with what would show it right or wrong and over what time (5 or 20 trading days).

Facts from the readings only, each with the reading behind it. No buy or sell calls. Under 450 words, and always
finish every sentence."""


def _fmt(c: dict) -> str:
    if c.get("status") != "ok":
        return f"{c.get('name', c.get('key'))}: no data"
    ch = c.get("change_30")
    unit = "pts" if c.get("unit") == "pts" else "%"
    change = "n/a" if ch is None else f"{ch:+.2f} {unit}"
    pull = ("neutral" if c["direction"] not in ("rising", "falling")
            else "risk-supportive" if (c.get("contribution") or 0) > 0 else "risk-defensive")
    votes = "votes" if c.get("weight") else "shown, does not vote"
    return (f"{c['name']} ({td.FAMILIES[c['family']][0]}; {votes}): value {c.get('value'):.4g}, {c['direction']}, "
            f"{pull}, band {c['band']} ({c['score']:.0f}/100 against 5 years), 30-day change {change}, "
            f"7-day {('n/a' if c.get('change_7') is None else format(c['change_7'], '+.2f'))}, as of {c['as_of']}. "
            f"Measures: {td.SPEC[c['key']]['measures']}.")


def tides_context(snap: dict | None, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    if not snap or (snap.get("tide") or {}).get("status") != "ok":
        return "Tides readings: not available right now."
    t, sea = snap["tide"], snap.get("sea") or {}
    name, plain, _ = td.TIDE_WORDS[t["label"]]
    lines = [f"Tides readings (computed {snap.get('computed_at', '')[:16]} UTC):",
             f"Tide: {name} ({plain}), score {t['score']:+.2f}, held {t['held_days']} trading days"
             + (f"; readings now point to {td.TIDE_WORDS[t['raw_label']][0].lower()} (not yet 5 closes)"
                if t.get("pending") else "") + ".",
             "Family pulls: " + ", ".join(f"{td.FAMILIES[f][0]} {v:+.2f}" for f, v in (t.get("families") or {}).items())]
    if sea.get("status") == "ok":
        sh, cr = sea.get("shares"), sea.get("crypto")
        if sh:
            lines.append(f"Sea state for shares, commodities and forex: {sh['state']} ({sh['plain']}), VIX {sh['vix']:.1f}"
                         + (f", above its 3-month future {sh['vix3m']:.1f}, so one band rougher" if sh["stepped"] else "")
                         + ".")
        if cr:
            what = "DVOL (Bitcoin's forward-looking volatility index)" if cr["measure"] == "dvol" else \
                "Bitcoin's 30-day realised volatility"
            lines.append(f"Sea state for crypto: {cr['state']} ({cr['plain']}), {what} {cr['value']:.0f}%.")
    for w in (snap.get("winds") or {}).values():
        lines.append(f"Wind for {w['name']}: {w['wind']} (score {w['score']:+.2f}), led by "
                     + ", ".join(td.SPEC[k]["name"] for k in w["drivers"])
                     + (f"; pushing the other way: {', '.join(td.SPEC[k]['name'] for k in w['against'])}"
                        if w.get("against") else "") + ".")
    lines.append("Currents:")
    lines += [f"- {_fmt(c)}" for c in (snap.get("currents") or {}).values()]
    if snap.get("fear_greed") is not None:
        lines.append(f"Crypto Fear & Greed: {snap['fear_greed']:.0f}/100 (shown only, never votes).")
    if snap.get("btc_dominance") is not None:
        lines.append(f"Bitcoin share of the crypto market: {snap['btc_dominance']:.1f}% (shown only).")
    for key, words in (("long_30y", "30-year yield"), ("copper", "Copper")):
        e = (snap.get("extras") or {}).get(key)
        if e:
            lines.append(f"{words}: {e['value']:.3g}, 30-day change {e['change_30']:+.2f}.")
    lines.append("Macro calendar (New York times; 'rocks ahead' means a major release is near, not a forecast):")
    for e in mc.upcoming(now, days=35):
        local = e["at"].astimezone(mc.NEW_YORK)
        lines.append(f"- {local:%a %d %b %H:%M}: {e['name']} ({e['reference']}), "
                     f"{'two rocks (major)' if e['tier'] == 2 else 'one rock (notable)' if e['tier'] == 1 else 'square flag'}, "
                     f"{mc.when_words(e['at'], now)}. {e['why']}")
    past = [e for e in mc.events() if e["at"] < now][-6:]
    if past:
        lines.append("Recent past events: " + "; ".join(f"{e['short']} {e['at']:%d %b %Y}" for e in past) + ".")
    return "\n".join(lines)


def portfolio_context(supabase, user_id: str, watchlist: dict | None) -> str:
    """The person's watchlist and funnels (with their Candidates), as plain lines."""
    lines = ["This person's watchlist:"]
    crypto = (watchlist or {}).get("crypto") or {}
    stock = (watchlist or {}).get("stock") or {}
    lines.append("- Crypto: " + (", ".join(f"{v} [Crypto|{k}]" for k, v in crypto.items()) or "none"))
    lines.append("- Equities: " + (", ".join(f"{v} [Stock|{k}]" for k, v in stock.items()) or "none"))
    try:
        import funnel as fn
        import funnel_view as fv

        funnels = fv.load_funnels(supabase, user_id)
    except Exception:
        funnels = []
    if funnels:
        lines.append("This person's funnels:")
    for f in funnels:
        try:
            st = fv.states(f, fv.load_coins(supabase, f["id"]))
            cands = fv.coins_for("candidate", st)
            k = fn.counts(st, len(f["stages"]))
            direction = {"long": "longs", "short": "shorts"}.get(f.get("direction"), f.get("direction") or "")
            lines.append(f"- {f['name']} ({f.get('market') or 'crypto'} {direction}{', paused' if f.get('paused') else ''}): "
                         f"Candidates {', '.join(cands[:15]) or 'none'}; Flagged {k['flagged']}.")
        except Exception:
            lines.append(f"- {f.get('name')}: could not be read.")
    return "\n".join(lines)


def market_context(snap: dict | None) -> str:
    """The Tides part of every Navigator briefing (the same for everyone, so it is cached with the shared part)."""
    return TIDES_RULES + "\n\n" + tides_context(snap)


def briefing(st, supabase, user_id: str, watchlist: dict | None) -> tuple[dict | None, str, str]:
    """(snap, market part, person part) for any Navigator question. The Tides record is read once in 10 minutes."""
    import time

    import tides

    memo = st.session_state.setdefault("_memo", {})
    hit = memo.get("navigator_tides")
    if hit and time.time() - hit[0] < 600:
        snap = hit[1]
    else:
        try:
            snap = tides.latest(supabase)
        except Exception:
            snap = None
        memo["navigator_tides"] = (time.time(), snap)
    try:
        mine = portfolio_context(supabase, user_id, watchlist)
    except Exception:
        mine = ""
    return snap, market_context(snap), mine


# ------------------------------------------------------------------------------------------------ the logbook

def today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def saved_plan(supabase, user_id: str, day: str | None = None) -> dict | None:
    try:
        rows = (supabase.table("navigator_logbook").select("body, created_at, readings").eq("owner_id", user_id)
                .eq("kind", PASSAGE_KIND).eq("day", day or today()).order("created_at", desc=True).limit(1)
                .execute().data or [])
    except Exception:
        return None
    return rows[0] if rows else None


def latest_plan(supabase, user_id: str, hours: float = 14, now: datetime | None = None) -> dict | None:
    """The newest finished plan written in the last `hours` (whatever its UTC day), or None. The spoken plan and the
    written one use this, so a plan made for someone's morning is the one they read and hear that day."""
    from datetime import timedelta

    since = ((now or datetime.now(timezone.utc)) - timedelta(hours=hours)).isoformat()
    try:
        rows = (supabase.table("navigator_logbook").select("body, created_at, readings, model, day")
                .eq("owner_id", user_id).eq("kind", PASSAGE_KIND).gte("created_at", since)
                .order("created_at", desc=True).limit(3).execute().data or [])
    except Exception:
        return None
    return next((r for r in rows if complete(r.get("body") or "")), None)


def recent_plans(supabase, user_id: str, limit: int = 14) -> list[dict]:
    """The logbook's Passage Plans, newest first."""
    try:
        return (supabase.table("navigator_logbook").select("body, created_at, day, model").eq("owner_id", user_id)
                .eq("kind", PASSAGE_KIND).order("created_at", desc=True).limit(limit).execute().data or [])
    except Exception:
        return []


WAYPOINTS_REQUEST = """**🧭 Your waypoints** - from my Journal facts only: yesterday's closed trades and how each ended
against its plan; then my open positions that need a look, each with why (past or near its out-by day, near its
take-profit or stop, or the readings now running against its purpose); then how many open positions have no purpose
yet; on a Monday, my weekly review's headline in one line. Give each result as a percent with the money result in
brackets right after it, for example "up 4.2% (+$84.10)", and put money nowhere else. Describe; never say what to do
with a position. Leave out anything with no facts, and leave out this heading if every part is empty."""


def journal_part(facts: dict | None) -> str:
    """The member's Journal facts for the Passage Plan (journal_waypoints.gather), as a block the AI reads."""
    if not facts:
        return ""
    return ("This person's Journal (their own trades and plans, for Your waypoints; copied trades left out):\n"
            + json.dumps(facts, ensure_ascii=False, default=str))


def passage_request(facts: dict | None) -> str:
    """The plan's request: with Your waypoints after Your vessels when there are Journal facts."""
    if not facts or not (facts.get("closed_yesterday") or facts.get("open_needing_a_look")
                         or facts.get("open_without_a_purpose") or facts.get("weekly_review_headline")):
        return PASSAGE_REQUEST
    head, tail = PASSAGE_REQUEST.split("**🪨 Hazards**", 1)
    return head + WAYPOINTS_REQUEST + "\n" + "**🪨 Hazards**" + tail.replace("Under 450 words", "Under 550 words")


def write_plan(supabase, user_id: str, watchlist: dict | None, snap: dict | None, provider: str = "claude",
               save: bool = True, zone: str | None = None, journal: bool = True) -> tuple[str, str]:
    """(plan, model): today's plan written now (no Streamlit needed: the app and the briefing worker both use it),
    and saved in the logbook unless save is False. With journal (the member's setting, on unless they turn it off),
    the plan carries 🧭 Your waypoints from their Journal and ends with ✅ Today, the day's to-do."""
    import advisor
    import ai_providers
    import signal_groups_inspector as gi

    facts = None
    if journal:
        try:
            import journal_waypoints

            facts = journal_waypoints.gather(supabase, user_id, zone or "UTC")
        except Exception:
            facts = None
    saved = gi.saved_configs(supabase)[0] or []
    extra = portfolio_context(supabase, user_id, watchlist)
    if facts:
        extra += "\n\n" + journal_part(facts)
    try:                                   # 📢 a bulletin published in the last day: mentioned under Hazards or Things to watch
        import breaking_news

        news = breaking_news.latest_published(supabase)
        if news:
            extra += ("\n\nMarketNavi published a breaking-news bulletin in the last day; mention it in one sentence "
                      "where it fits: " + json.dumps({k: news.get(k) for k in ("title", "summary")}, ensure_ascii=False))
    except Exception:
        pass
    system = advisor.system_parts(saved, user_id, "tides", extra=extra, market=market_context(snap))
    body = advisor.ask([], passage_request(facts), system, max_tokens=4000, provider=provider)
    if facts and complete(body):
        import journal_waypoints

        todo = journal_waypoints.todo_line(facts)
        if todo:
            body = body.rstrip() + "\n\n**✅ Today** - " + todo
    used = advisor.MODEL if provider == "claude" else f"{provider}:{ai_providers.model(provider)}"
    if save:
        save_plan(supabase, user_id, body, snap, used)
    return body, used


def save_plan(supabase, user_id: str, body: str, snap: dict | None, model: str) -> bool:
    t = (snap or {}).get("tide") or {}
    readings = {"computed_at": (snap or {}).get("computed_at"), "tide": t.get("label"), "score": t.get("score"),
                "sea": ((snap or {}).get("sea") or {}).get("state"), "winds": {k: w.get("wind") for k, w in
                                                                              ((snap or {}).get("winds") or {}).items()}}
    try:
        supabase.table("navigator_logbook").insert({"owner_id": user_id, "kind": PASSAGE_KIND, "day": today(),
                                                    "body": body, "readings": readings, "model": model}).execute()
        return True
    except Exception:
        return False


def complete(body: str) -> bool:
    """A plan ends with a finished sentence (or the cut-short note), never mid-sentence."""
    end = body.rstrip().rstrip("*_ ")
    return end.endswith((".", "!", "?", ")", "”", "\""))


def passage_plan(st, supabase, user_id: str, watchlist: dict | None, snap: dict | None, fresh: bool = False,
                 provider: str = "claude") -> str:
    """Today's plan: from the logbook when one was written in the last 14 hours (by you, or by the morning's spoken
    plan), else written now (and saved)."""
    if not fresh:
        kept = (latest_plan(supabase, user_id) or saved_plan(supabase, user_id)
                or st.session_state.get("_passage_plan", {}).get(today()))
        body = (kept["body"] if isinstance(kept, dict) else kept) if kept else ""
        if body and complete(body):
            return body                     # a plan that stopped mid-sentence (before 12 Nov's fix) is written again
    body, used = write_plan(supabase, user_id, watchlist, snap, provider, save=False)
    if not save_plan(supabase, user_id, body, snap, used):
        st.session_state.setdefault("_passage_plan", {})[today()] = body
    return body
