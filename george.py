"""
⛵ George, the autopilot (10 Dec 2026, Angus and Drew): the app finds the trades itself.

Members who want the AI to do the heavy lifting get a list of possible long and short trades without building
anything. Every 4 hours George:

1. reads each market's state from its breadth: the share of its assets in a daily uptrend (EMA 20 above EMA 50).
   60% or more is an uptrend, 40% or less a downtrend, anything between is mixed (consolidating);
2. picks the ready-made funnels that suit that state (PLAYBOOK);
3. runs them on the market's assets (the biggest by rank: POOL), stage by stage at each stage's latest close, sharing
   the answers the funnel runner already stores;
4. for every asset that passes every stage, works out levels to watch from the app's own data: the nearest Sonar
   support and resistance zones, the daily range (ATR 14), the estimated liquidation clusters (coins) and options
   max pain (where an options market is recorded);
5. writes one short summary with an AI call (one per run, shared by every member; a plain template if it fails);
6. publishes it all as briefings/george/opportunities.json for the Trade page.

Members still decide: George describes what fits tested rules and where conditions change, never what to buy.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone

import pandas as pd

from ta_core import keep

import funnel_runner as fr
import funnel_templates as ft

BUCKET, PATH = "briefings", "george/opportunities.json"
MARKETS = ("crypto", "equity", "commodity", "forex")
POOL = {"crypto": 40, "equity": 25, "commodity": 30, "forex": 30}
UP, DOWN = 0.6, 0.4
STATES = ("uptrend", "downtrend", "mixed")
# The ready-made funnels for each state: (kind, direction). Kinds are funnel_templates.PROVIDED_FUNNELS.
PLAYBOOK = {
    "uptrend": [("dip", "long"), ("trend", "long"), ("top", "short")],
    "downtrend": [("dip", "short"), ("trend", "short"), ("top", "long")],
    "mixed": [("dip", "long"), ("dip", "short"), ("top", "short"), ("top", "long")],
}
STOP_ATR, ENTRY_NEAR_ATR = 0.5, 1.5
BUDGET_SECONDS = 40 * 60
MAX_ALMOST = 16         # "almost ready" (all but the entry trigger) kept per run


def market_state(share_up: float | None) -> str:
    if share_up is None:
        return "mixed"
    return "uptrend" if share_up >= UP else "downtrend" if share_up <= DOWN else "mixed"


def pool(universe: dict[str, dict], market: str) -> dict[str, dict]:
    return fr.pool_members(universe, {"top": POOL[market]})


def assets_of(market: str, members: dict[str, dict], ids) -> list[tuple]:
    kind = fr.cf_markets.engine(market)
    return [(kind, i, members[i].get("name") or i) for i in ids]


def breadth(store, evaluate, market: str, members: dict[str, dict], now) -> dict:
    """{share_up, up, down, checked}: the share of answers that are Yes for the daily EMA uptrend Set."""
    doc = ft.trend_set("1D", "long")
    cutoff = fr.close_to_check(evaluate, doc, "1D", now, market)
    rows = []
    ids = list(members)
    for i in range(0, len(ids), fr.CHUNK):
        rows += fr.shared_evaluate(store, evaluate, doc, assets_of(market, members, ids[i:i + fr.CHUNK]), cutoff)
    up = sum(1 for r in rows if r.get("answer") == "yes")
    down = sum(1 for r in rows if r.get("answer") == "no")
    share = up / (up + down) if up + down else None
    return {"share_up": None if share is None else round(share, 3), "up": up, "down": down, "checked": len(rows),
            "close": cutoff.isoformat()}


def run_through(store, evaluate, funnel: dict, members: dict[str, dict], now, log=print, near: list | None = None) -> list[dict]:
    """The assets that pass every stage of `funnel` now, each with the reasons its stages gave."""
    market = funnel.get("market") or "crypto"
    alive = {i: [] for i in members}
    for k, stage in enumerate(funnel["stages"]):
        if not alive:
            break
        cutoff = fr.close_to_check(evaluate, stage["set_body"], stage["timeframe"], now, market)
        ids = list(alive)
        passed = {}
        for i in range(0, len(ids), fr.CHUNK):
            for row in fr.shared_evaluate(store, evaluate, stage["set_body"],
                                          assets_of(market, members, ids[i:i + fr.CHUNK]), cutoff):
                if row.get("answer") == "yes":
                    passed[row["id"]] = alive[row["id"]] + [{"stage": stage["label"], "timeframe": stage["timeframe"],
                                                              "close": cutoff.isoformat(),
                                                              "reason": (row.get("reason") or "")[:240]}]
        log(f"George · {funnel['name']} · stage {k + 1} ({stage['timeframe']}): {len(passed)} of {len(alive)} pass")
        if k == len(funnel["stages"]) - 1 and near is not None:
            # passed every stage but the last (the entry trigger): "almost ready"
            near.extend({"id": i, "stages": alive[i], "waiting_for": stage["label"]} for i in alive if i not in passed)
        alive = passed
    return [{"id": i, "stages": s} for i, s in alive.items()]


# ------------------------------------------------------------------------------------------------- levels to watch
def _zone(z) -> dict | None:
    if not z:
        return None
    lo, hi = z.get("low"), z.get("high")
    if lo is None or hi is None:
        return None
    return {"low": float(lo), "high": float(hi), "touches": z.get("touches")}


def plan_levels(direction: str, price: float, atr: float | None, support: list, resistance: list,
                liq: dict | None = None, max_pain: float | None = None, near_atr: float = ENTRY_NEAR_ATR) -> dict:
    """Entry zone, a laddered entry, where the idea is wrong, two targets and reward : risk. Long: the entry zone is
    the nearest support zone if it is within 1.5 ATR (else around today's price); the ladder's steps sit at the zone's
    edges and the strongest liquidation cluster or max pain in reach; wrong half an ATR beyond the deepest step;
    targets one ATR above the average entry and the nearest resistance zone (or the biggest short-liquidation cluster
    above, if nearer). Short is the mirror."""
    if not price or not atr:
        return {"price": price, "atr": atr, "note": "Not enough candles for levels."}
    long = direction == "long"
    nearest = lambda zs: sorted((z for z in zs or [] if _zone(z)), key=lambda z: abs(float(z.get("mid") or z["low"]) - price))  # noqa: E731
    near = nearest(support if long else resistance)
    far = nearest(resistance if long else support)
    z = _zone(near[0]) if near else None
    if z and abs(((z["low"] + z["high"]) / 2) - price) <= near_atr * atr:
        entry = {"low": z["low"], "high": z["high"], "from": "zone", "touches": z["touches"]}
    else:
        entry = {"low": price - 0.25 * atr, "high": price + 0.25 * atr, "from": "price"}
    liq = liq or {}
    ladder = ladder_steps(long, price, atr, entry, liq, max_pain)
    total = sum(x["share"] for x in ladder)
    mid = sum(x["price"] * x["share"] for x in ladder) / total            # the average entry if every step fills
    deepest = min(x["price"] for x in ladder) if long else max(x["price"] for x in ladder)
    stop = deepest - STOP_ATR * atr if long else deepest + STOP_ATR * atr
    stop_from = "beyond the deepest step"
    t1 = mid + atr if long else mid - atr
    t2, t2_from = None, None
    fz = _zone(far[0]) if far else None
    if fz:
        t2, t2_from = (fz["low"], "zone") if long else (fz["high"], "zone")
    opposite = (liq.get("largest_short_level") if long else liq.get("largest_long_level")) or {}
    if opposite.get("price") and (t2 is None or (long and float(opposite["price"]) < t2) or
                                  (not long and float(opposite["price"]) > t2)):
        t2, t2_from = float(opposite["price"]), "liquidation"
    if t2 is not None and ((long and t2 <= t1) or (not long and t2 >= t1)):
        t2, t2_from = None, None
    risk = abs(mid - stop)
    return {"ladder": ladder, "average_entry": mid, "price": price, "atr": keep(atr, 6), "entry": entry,
            "wrong_if": {"price": stop, "from": stop_from},
            "target_1": {"price": t1, "from": "atr"},
            "target_2": None if t2 is None else {"price": t2, "from": t2_from},
            "max_pain": max_pain, "reward_risk": round(abs(t1 - mid) / risk, 2) if risk else None}


LADDER_DEPTH_ATR = 1.0       # how far past the entry zone a ladder may reach for a liquidation cluster or max pain


def ladder_steps(long: bool, price: float, atr: float, entry: dict, liq: dict, max_pain) -> list[dict]:
    """Three entry steps at the levels that matter (Angus and Drew, 10 Dec 2026): the near edge of the entry zone,
    then the strongest "magnet" in reach (a liquidation cluster, just before it, or options max pain), then the far
    edge, each with why. Reach: from the near edge to one ATR past the far edge. Shares 30% / 40% / 30%; steps
    closer than a quarter ATR are merged."""
    near_edge, far_edge = (entry["high"], entry["low"]) if long else (entry["low"], entry["high"])
    near_edge = min(near_edge, price) if long else max(near_edge, price)
    reach = far_edge - LADDER_DEPTH_ATR * atr if long else far_edge + LADDER_DEPTH_ATR * atr
    inside = lambda p: (reach <= p <= near_edge) if long else (near_edge <= p <= reach)  # noqa: E731
    magnets = []
    for key, why in (("largest_long_level", "just before the biggest long-liquidation cluster"),
                     ("nearest_long_level", "just before the nearest long-liquidation cluster"),
                     ("largest_short_level", "just before the biggest short-liquidation cluster"),
                     ("nearest_short_level", "just before the nearest short-liquidation cluster")):
        lvl = liq.get(key) or {}
        if lvl.get("price") and (("long" in key) == long):
            p = float(lvl["price"]) * (1.003 if long else 0.997)       # fill before the cascade, not in it
            if inside(p):
                magnets.append((p, why, float(lvl.get("usd_estimate") or 0)))
    if max_pain and inside(float(max_pain)):
        magnets.append((float(max_pain), "options max pain", -1.0))
    magnets.sort(key=lambda m: -m[2])
    middle = magnets[0][:2] if magnets else ((near_edge + far_edge) / 2, "the middle of the entry zone")
    far = (far_edge, "the far edge of the Sonar zone" if entry.get("from") == "zone" else "half a daily range away")
    steps = [(near_edge, "the near edge of the Sonar zone" if entry.get("from") == "zone" else "around today's price"),
             middle, far]
    steps.sort(key=lambda s: -s[0] if long else s[0])               # nearest to price first
    out = []
    for p, why in steps:
        if out and abs(p - out[-1]["price"]) < 0.25 * atr:
            continue
        out.append({"price": p, "why": why})
    shares = {1: [1.0], 2: [0.5, 0.5], 3: [0.3, 0.4, 0.3]}[len(out)]
    return [{**s, "share": sh} for s, sh in zip(out, shares)]


def exit_ladder(held: str, price: float, atr: float, support: list, resistance: list, liq: dict | None = None,
                max_pain: float | None = None) -> list[dict]:
    """A laddered exit for a position already held (the rotation, Angus 10 Dec 2026): for a long, steps at the next
    resistance zone, the liquidation cluster or max pain in reach above, nearest first; a short is the mirror. The
    same rule as an entry the other way round."""
    opposite = "short" if held == "long" else "long"
    lv = plan_levels(opposite, price, atr, support, resistance, liq, max_pain, near_atr=float("inf"))
    return lv.get("ladder") or []


def levels_for(kind: str, asset_id: str, direction: str, db=None) -> dict:
    import signal_library as sl
    from signal_library import REGISTRY, SignalRef, loaders
    from signal_library.engine import evaluate as run_refs

    ctx = sl.DataContext(kind, asset_id,
                         derivatives_loader=loaders.derivatives_loader(db) if db else None,
                         options_loader=loaders.options_loader(db) if db else None)
    refs = {"zones": SignalRef.make(REGISTRY.get("levels.zones", 1), "1D")}
    if kind == "crypto":
        refs["liq"] = SignalRef.make(REGISTRY.get("positioning.liquidation_levels", 1), "1h")
    refs["pain"] = SignalRef.make(REGISTRY.get("options.max_pain", 1), "1D")
    got = run_refs(list(refs.values()), ctx)
    val = lambda k: (getattr(got.get(refs[k].instance_key), "value", None) or {}) if k in refs else {}  # noqa: E731
    ok = lambda k: k in refs and str(getattr(got.get(refs[k].instance_key), "status", "")).lower() in ("ok", "stale")  # noqa: E731
    zones = val("zones") if ok("zones") else {}
    return plan_levels(direction, zones.get("close"), zones.get("atr"), zones.get("support") or [],
                       zones.get("resistance") or [], val("liq") if ok("liq") else None,
                       (val("pain") or {}).get("max_pain") if ok("pain") else None)


# ----------------------------------------------------------------------------------------------------- the context
# What the charts don't show (Angus and Drew, 10 Dec 2026): the Tides and the macro calendar for everyone, and for each
# candidate the app's other readings, each marked as with the idea, against it or neutral. (signal, timeframe, label,
# sign): sign +1 when a positive reading supports a long, -1 when it supports a short.
CONTEXT = {
    "all": [("sentiment.asset", "1D", "News mood", 1), ("drivers.seasonal", "1D", "Time of year", 1)],
    "crypto": [("insights.crowding", "1D", "Futures crowding", -1), ("positioning.funding", "1D", "Funding", 0)],
    "equity": [("insights.analyst_momentum", "1D", "Analysts", 1), ("insights.target_room", "1D", "Room to the analysts' target", 1),
               ("insights.earnings_drift", "1D", "Earnings drift", 1)],
    "commodity": [("drivers.positioning", "1D", "Speculators", -1), ("drivers.stocks", "1D", "US stocks", 1)],
    "forex": [("drivers.positioning", "1D", "Speculators", -1), ("drivers.rate_gap", "1D", "Rate gap", 1)],
}
LEAN = 20          # a reading of +20 or more (or -20 or less) counts as leaning
EARNINGS_DAYS = 7


def lean(score, sign: int, direction: str) -> str:
    if score is None or abs(score) < LEAN or not sign:
        return "neutral"
    good = (score > 0) == (sign > 0)
    return "with" if good == (direction == "long") else "against"


def candidate_context(o: dict, member: dict, db=None, now=None) -> list[dict]:
    """[{label, score, lean, note}] for one candidate, from the signal library (live), plus an earnings date."""
    import signal_library as sl
    from signal_library import REGISTRY, SignalRef, loaders
    from signal_library.engine import evaluate as run_refs

    now = now or pd.Timestamp.now(tz="UTC")
    items = CONTEXT["all"] + CONTEXT.get(o["market"], [])
    ctx = sl.DataContext(o["kind"], o["id"],
                         derivatives_loader=loaders.derivatives_loader(db) if db else None,
                         sentiment_loader=loaders.sentiment_loader(db) if db else None)
    refs = []
    for sid, tf, label, sign in items:
        try:
            refs.append((SignalRef.make(REGISTRY.get(sid, 1), tf), label, sign))
        except Exception:
            continue
    got = run_refs([r for r, _, _ in refs], ctx)
    out = []
    for ref, label, sign in refs:
        res = got.get(ref.instance_key)
        if res is None or str(getattr(res, "status", "")).lower() not in ("ok", "stale"):
            continue
        v = res.value or {}
        score = v.get("score")
        if score is None and v.get("standard_score") is not None:
            score = 100 * float(v["standard_score"])
        if ref.id == "positioning.funding":
            word = v.get("reading")
            out.append({"label": label, "score": None, "note": word,
                        "lean": "against" if (word == "crowded longs" and o["direction"] == "long") or
                        (word == "crowded shorts" and o["direction"] == "short") else
                        "with" if word in ("crowded longs", "crowded shorts") else "neutral"})
            continue
        if score is None:
            continue
        out.append({"label": label, "score": round(float(score)), "lean": lean(float(score), sign, o["direction"])})
    nxt = member.get("next_earnings")
    if nxt:
        try:
            days = (pd.Timestamp(str(nxt)[:10], tz="UTC") - now.normalize()).days
            if 0 <= days <= EARNINGS_DAYS:
                out.append({"label": "Earnings", "score": None, "lean": "caution", "note": f"in {days} days", "days": days,
                            "day": str(nxt)[:10]})
        except Exception:
            pass
    return out


def market_context(db, now) -> dict:
    """{tide, sea, storm, soon}: the Tides tide and sea state, rocks ahead (a big release within a day) and the
    big releases in the next 2 days."""
    out = {"tide": None, "sea": None, "storm": None, "soon": []}
    try:
        import tides

        snap = tides.latest(db) if db else None
        t, sea = (snap or {}).get("tide") or {}, (snap or {}).get("sea") or {}
        if t.get("status") == "ok":
            out["tide"] = {"label": t.get("label"), "days": t.get("held_days")}
        if sea.get("status") == "ok":
            out["sea"] = sea.get("state")
    except Exception as exc:
        print(f"George: Tides not read ({str(exc)[:80]})")
    try:
        import macro_calendar as mc

        pick = lambda e: {"name": e["name"], "at": e["at"].isoformat(), "tier": e["tier"], "why": e.get("why")}  # noqa: E731
        storm = mc.storm_warning(now.to_pydatetime())
        out["storm"] = pick(storm) if storm else None
        out["soon"] = [pick(e) for e in mc.upcoming(now.to_pydatetime(), days=2)
                       if e["tier"] in (2, "flag") and e["at"] >= now.to_pydatetime()][:4]
    except Exception as exc:
        print(f"George: calendar not read ({str(exc)[:80]})")
    return out


# ------------------------------------------------------------------------------------------------------ the summary
def template_summary(markets: dict, opps: list[dict], context: dict | None = None) -> str:
    words = {"uptrend": "in an uptrend", "downtrend": "in a downtrend", "mixed": "mixed, without a clear trend"}
    parts = [f"{ft.market_word(m).title() if m != 'crypto' else 'Crypto'} is {words[v['state']]}"
             for m, v in markets.items() if v.get("checked")]
    longs = sum(1 for o in opps if o["direction"] == "long")
    head = "; ".join(parts) + "." if parts else ""
    storm = (context or {}).get("storm")
    tail = f" Rocks ahead: {storm['name']} is within a day, so moves can be sharp." if storm else ""
    return (f"{head} George found {len(opps)} possible trade{'s' if len(opps) != 1 else ''}: {longs} long and "
            f"{len(opps) - longs} short.{tail}").strip()


def ai_summary(markets: dict, opps: list[dict], context: dict | None = None) -> dict:
    """{"text", "tr"}: two or three plain sentences on the state of the markets and what George found. One call."""
    import ai_providers
    import i18n
    import sentiment

    langs = [x["code"] for x in i18n.LANGUAGES if x.get("status") == "live" and x["code"] != "en"]
    facts = {"markets": {m: {k: v.get(k) for k in ("state", "share_up", "checked")} for m, v in markets.items()},
             "opportunities": [{"name": o["name"], "market": o["market"], "direction": o["direction"],
                                "setup": o["setup"], "context_with": o.get("with"), "context_against": o.get("against")}
                               for o in opps[:12]],
             "tides_and_calendar": context or {}}
    ask = ("Write 2 or 3 short plain sentences for traders new to markets: the state of each market (from share_up, "
           "the share of assets in a daily uptrend), the Tides and any rocks ahead (a big release within a day: say moves "
           "can be sharp around it), and what was found. Never advise buying or selling; say "
           "'fits' or 'possible'. Facts only from this JSON:\n" + json.dumps(facts) +
           f'\nReply as JSON: {{"text": "...", "tr": {{{", ".join(f"{json.dumps(l)}: " + chr(34) + "..." + chr(34) for l in langs)}}}}}')
    try:
        text, _ = ai_providers.chat(sentiment.scoring_provider(), "You summarise market facts. Reply with JSON only.",
                                    [{"role": "user", "content": ask}], max_tokens=2500, json_only=True, timeout=90)
        got = json.loads(text[text.find("{"): text.rfind("}") + 1])
        if got.get("text"):
            return {"text": str(got["text"])[:700],
                    "tr": {k: str(v)[:900] for k, v in (got.get("tr") or {}).items() if k in langs and v}}
    except Exception as exc:
        print(f"George: summary by template ({str(exc)[:120]})")
    return {"text": template_summary(markets, opps, context), "tr": {}}


# --------------------------------------------------------------------------------------------------------- the run
def build(store, evaluate, db=None, now=None, log=print, clock=time.monotonic, summarise=ai_summary) -> dict:
    now = pd.Timestamp(now or datetime.now(timezone.utc))
    now = now.tz_localize("UTC") if now.tzinfo is None else now.tz_convert("UTC")
    started = clock()
    markets, opps = {}, []
    for market in MARKETS:
        if clock() - started > BUDGET_SECONDS:
            log(f"George: out of time before {market}.")
            break
        try:
            members = pool(store.universe(market), market)
        except Exception as exc:
            log(f"George: the {market} universe could not be read: {str(exc)[:160]}")
            continue
        if not members:
            continue
        b = breadth(store, evaluate, market, members, now)
        state = market_state(b["share_up"])
        markets[market] = {**b, "state": state, "assets": len(members), "playbook": []}
        log(f"George · {market}: {state} ({b['up']} up, {b['down']} down of {b['checked']})")
        for kind, direction in PLAYBOOK[state]:
            if clock() - started > BUDGET_SECONDS:
                break
            f = ft.legacy_funnel(kind, direction, market)   # George's playbook keeps the old funnels until George is rebuilt
            markets[market]["playbook"].append({"kind": kind, "direction": direction, "name": f["name"]})
            almost = []
            try:
                found = run_through(store, evaluate, f, members, now, log, near=almost)
            except Exception as exc:
                log(f"George · {f['name']} failed: {str(exc)[:200]}")
                continue
            for hit in found + [{**a, "almost": True} for a in almost]:
                m = members[hit["id"]]
                opps.append({"market": market, "kind": fr.cf_markets.engine(market), "id": hit["id"],
                             "name": m.get("name") or hit["id"], "symbol": m.get("symbol") or m.get("ticker") or hit["id"],
                             "direction": direction, "setup": f["name"], "setup_kind": kind, "stages": hit["stages"],
                             "almost": bool(hit.get("almost")), "waiting_for": hit.get("waiting_for"),
                             "_member": {"next_earnings": m.get("next_earnings")}})
    # one entry per asset and direction (two setups can find the same one): keep the first, note the others
    seen: dict[tuple, dict] = {}
    opps.sort(key=lambda o: o["almost"])                     # the ready ones first, so they win a tie
    for o in opps:
        key = (o["market"], o["id"], o["direction"])
        if key in seen:
            seen[key].setdefault("also", []).append(o["setup"])
        else:
            seen[key] = o
    opps = list(seen.values())
    members_of = {}
    for o in opps:
        try:
            o["levels"] = levels_for(o["kind"], o["id"], o["direction"], db)
        except Exception as exc:
            o["levels"] = {"note": f"Levels unavailable ({str(exc)[:80]})"}
        try:
            o["context"] = candidate_context(o, o.pop("_member", {}), db, now)
        except Exception as exc:
            o["context"] = []
            log(f"George: context for {o['name']} failed: {str(exc)[:120]}")
        o["with"] = sum(1 for c in o["context"] if c["lean"] == "with")
        o["against"] = sum(1 for c in o["context"] if c["lean"] == "against")
    # the strongest first: most context with the idea, least against
    opps.sort(key=lambda o: (o["almost"], o["against"] - o["with"], o["market"], o["name"]))
    context = market_context(db, now) if db is not None else {}
    for o in opps:
        o.pop("_member", None)
    summary = summarise(markets, opps, context) if opps or markets else {"text": "", "tr": {}}
    return {"schema": "george/1", "generated_at": now.isoformat(), "markets": markets, "opportunities": opps,
            "context": context, "summary": summary, "every_hours": 4}


def publish(db, data: dict) -> None:
    body = json.dumps(data, default=str).encode()
    opts = {"content-type": "application/json", "upsert": "true", "cache-control": "300"}
    db.storage.from_(BUCKET).upload(PATH, body, opts)
    stamp = pd.Timestamp(data["generated_at"]).strftime("%Y-%m-%d_%H%M")
    db.storage.from_(BUCKET).upload(f"george/history/{stamp}.json", body, opts)


def main() -> int:
    from supabase import create_client

    db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    import tides_store

    tides_store.configure(db)              # the Tides signals read the daily record too (12 Dec 2026)
    data = build(fr.SupabaseStore(db), fr.default_evaluate(db), db, log=lambda m: print(m, flush=True))
    print(f"George: {len(data['opportunities'])} opportunities across {len(data['markets'])} markets")
    publish(db, data)
    return 0


if __name__ == "__main__":
    import db_meter

    db_meter.install()
    try:
        raise SystemExit(main())
    finally:
        db_meter.report("george")


# ------------------------------------------------------------------------------------------ what the Trade page reads
_READ = {"at": 0.0, "data": None}
READ_SECONDS = 300


def latest(db) -> dict | None:
    """The newest published run (kept for 5 minutes)."""
    if _READ["data"] is not None and time.time() - _READ["at"] < READ_SECONDS:
        return _READ["data"]
    try:
        _READ.update(at=time.time(), data=json.loads(db.storage.from_(BUCKET).download(PATH)))
    except Exception as exc:
        print(f"George file not read: {type(exc).__name__}")
        _READ.update(at=time.time(), data=_READ["data"])
    return _READ["data"]


def asset_key(o: dict) -> str:
    return f"{'Crypto' if o.get('kind') == 'crypto' else 'Stock'}|{o['id']}"


def view(db, lang: str = "en") -> dict:
    """{available, generated_at, next_at, summary, markets, opportunities}: the page's data in the member's language
    (the summary's translation when there is one; the page translates its own words)."""
    data = latest(db)
    if not data:
        return {"available": False}
    s = data.get("summary") or {}
    text = (s.get("tr") or {}).get(lang) or s.get("text") or ""
    at = pd.Timestamp(data["generated_at"])
    opps = [{**o, "key": asset_key(o)} for o in data.get("opportunities") or []]
    return {"available": True, "generated_at": data["generated_at"],
            "next_at": (at + pd.Timedelta(hours=data.get("every_hours") or 4)).isoformat(),
            "summary": text, "markets": data.get("markets") or {}, "opportunities": opps,
            "context": data.get("context") or {}}
