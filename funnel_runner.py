"""
Runs every active funnel (funnel.py has the rules; sql/2026-11-17_funnels.sql the tables). Called by the funnel job
(.github/workflows/funnel.yml) once an hour, a few minutes after the hour so the closed candles have reached Binance.

Each pass, for each funnel, stage by stage from the first:
1. the stage is due when its latest candle close (UTC; weeks start Monday) has no run yet. Claiming the run is one
   unique row per (funnel, stage, close), so a retry or a second job never repeats it or its alerts. Missed closes
   are not back-filled: a late pass checks the latest one;
2. only the coins that hold every stage before it are checked (point-in-time at the close, through the same
   reconstruction Prism scans use), and their answers go through funnel.record;
3. after all stages, coins that newly became Candidates are alerted in one message per funnel (latched until they
   leave), and every coin's place is saved.
The coins are the crypto universe's included coins (the crypto-universe job). A failure is recorded for that stage
only; its coins keep their places.
"""

from __future__ import annotations

from i18n import t

import time
from datetime import datetime, timedelta, timezone

import pandas as pd

import cf_markets
import funnel as fn

SETTLE = timedelta(minutes=8)
# Futures prices from Yahoo arrive late (exchange delay; 12 Dec 2026 audit): commodities are read 20 minutes after a
# close, so the newest candle is complete when it is read.
SETTLE_BY_MARKET = {"commodity": timedelta(minutes=20)}
BUDGET_SECONDS = 35 * 60
STALE_CLAIM = timedelta(minutes=60)
MAX_SENTIMENT = 10                  # news-sentiment runs per funnel pass (each one is a paid AI call)
FREQ = {"15m": "15min", "30m": "30min", "1h": "1h", "4h": "4h", "12h": "12h", "1D": "1D"}
WORDS = {"15m": "15-minute", "30m": "30-minute", "1h": "1-hour", "4h": "4-hour", "12h": "12-hour", "1D": "daily",
         "1W": "weekly"}
ALERT_TYPE = "funnel"
OLD_NAMES = {("crypto", "long"): ("Trend longs ▲", "Trend crypto longs ▲"),
             ("crypto", "short"): ("Trend shorts ▼", "Trend crypto shorts ▼"),
             ("equity", "long"): ("Trend share longs ▲", "Trend equity longs ▲"),
             ("equity", "short"): ("Trend share shorts ▼", "Trend equity shorts ▼")}
CHUNK = 40                                      # prism.MAX_ASSETS


NEW_YORK = "America/New_York"
# NYSE full holidays and early closes (13:00). Extend each year; tests/test_funnel_runner.py fails when the coming
# year is missing, so it can't be forgotten.
US_HOLIDAYS = {
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07",
    "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06",
    "2027-11-25", "2027-12-24",
}
US_EARLY_CLOSE = {"2026-11-27", "2026-12-24", "2027-11-26"}
STEP_MINUTES = {"15m": 15, "30m": 30, "1h": 60, "4h": 240, "12h": 720}


def _session_closes(timeframe: str, day) -> list[pd.Timestamp]:
    """The candle closes of one New York trading day (candles counted from the 09:30 open, as the chart builds them)."""
    key = day.strftime("%Y-%m-%d")
    if day.weekday() >= 5 or key in US_HOLIDAYS:
        return []
    open_ = pd.Timestamp(f"{key} 09:30", tz=NEW_YORK)
    close = pd.Timestamp(f"{key} {'13:00' if key in US_EARLY_CLOSE else '16:00'}", tz=NEW_YORK)
    if timeframe in ("1D", "1W"):
        return [close]
    step = pd.Timedelta(minutes=STEP_MINUTES[timeframe])
    ends, t = [], open_ + step
    while t < close:
        ends.append(t)
        t += step
    return ends + [close]


def latest_close(timeframe: str, now: pd.Timestamp, market: str = "crypto") -> pd.Timestamp:
    """The moment the newest closed (and settled) candle closed. Crypto: UTC blocks, weeks from Monday. Equities: New
    York sessions, holidays skipped; a week closes on its last trading day."""
    ready = now - SETTLE_BY_MARKET.get(market, SETTLE)
    if market in ("commodity", "forex"):
        return cf_close(timeframe, ready)
    if market != "equity":
        if timeframe == "1W":
            day = ready.floor("1D")
            return day - pd.Timedelta(days=day.weekday())
        return ready.floor(FREQ[timeframe])
    local = ready.tz_convert(NEW_YORK)
    for back in range(0, 15):
        day = (local - pd.Timedelta(days=back)).date()
        closes = [c for c in _session_closes(timeframe, pd.Timestamp(day)) if c <= local]
        if not closes:
            continue
        if timeframe == "1W":                   # the last trading day of that week must be over
            later = [pd.Timestamp(day) + pd.Timedelta(days=d) for d in range(1, 5 - pd.Timestamp(day).weekday())]
            if any(_session_closes("1D", x) for x in later):
                continue
        return closes[-1].tz_convert("UTC")
    raise ValueError("no New York close in the last two weeks")


def cf_close(timeframe: str, ready: pd.Timestamp) -> pd.Timestamp:
    """Commodities and Forex (9 Dec 2026): UTC blocks like crypto (chart_data.round_the_clock), but nothing trades from
    Friday 22:00 to Sunday 22:00 UTC, so a weekend close falls back to the last one before Friday 22:00 and the same
    close isn't checked again all weekend."""
    if timeframe == "1W":
        day = ready.floor("1D")
        return day - pd.Timedelta(days=day.weekday())
    if timeframe == "1D":
        day = ready.floor("1D")
        while day.weekday() in (6, 0):          # Sunday or Monday 00:00: Friday's candle is still the newest
            day -= pd.Timedelta(days=1)
        return day
    cut = ready.floor(FREQ[timeframe])
    friday = (ready - pd.Timedelta(days=(ready.weekday() - 4) % 7)).normalize() + pd.Timedelta(hours=22)
    if friday <= ready < friday + pd.Timedelta(days=2):
        return friday.floor(FREQ[timeframe])
    return cut


def hover(f: dict) -> dict:
    stages = f["stages"]
    names = [WORDS.get(s["timeframe"], s["timeframe"]) for s in stages[:-1]]
    agree = ", ".join(names[:-1]) + f" and {names[-1]}" if len(names) > 1 else names[0]
    entry = WORDS.get(stages[-1]["timeframe"], stages[-1]["timeframe"])
    return {"flagged": fn.FLAGGED_HOVER.format(stages=agree, entry=entry),
            "candidate": fn.CANDIDATE_HOVER.format(entry=entry)}


def candidate_message(f: dict, coins: list[tuple[str, str]]) -> str:
    arrow = fn.DIRECTION_ICONS[f["direction"]]
    names = ", ".join(f"{name} ({symbol})" for symbol, name in coins[:12])
    more = t(" and {n} more", n=len(coins) - 12) if len(coins) > 12 else ""
    label = f["name"] if f["name"].rstrip().endswith(arrow) else f"{f['name']} {arrow}"
    if f["direction"] == "long":
        head = (t("Funnel “{label}”: new long Candidates: {names}.", label=label, names=names + more) if len(coins) > 1
                else t("Funnel “{label}”: new long Candidate: {names}.", label=label, names=names + more))
    else:
        head = (t("Funnel “{label}”: new short Candidates: {names}.", label=label, names=names + more) if len(coins) > 1
                else t("Funnel “{label}”: new short Candidate: {names}.", label=label, names=names + more))
    return (head + " " + t("Every stage holds, including the entry conditions. A coin to look at, not a "
                           "recommendation."))[:500]


LOOKBACK = {"1W": 730, "1D": 400, "12h": 120}       # days of stored answers read to find when a stage began holding


def backfill_since(store, f: dict, states: dict, market: str, now: pd.Timestamp) -> set:
    """For stages that hold but were saved before held_since was kept (5 Dec 2026), work out when they began holding
    from the Set's stored answers (fn.since_from_answers). Returns the coins changed. Without a store that keeps
    answers (tests), nothing changes."""
    if not hasattr(store, "answer_history"):
        return set()
    import what_followed

    changed: set = set()
    flicker = f.get("flicker", True)
    prev: dict = {}                                  # coin -> (since, floor) of the stage before
    for k, stage in enumerate(f["stages"]):
        need = [c for c, st in states.items() if all(s.held for s in st.stages[:k + 1]) and not st.stages[k].held_since]
        keep = {c: (st.stages[k].held_since, st.stages[k].since_floor) for c, st in states.items()
                if st.stages[k].held and st.stages[k].held_since}
        if need:
            since = now - pd.Timedelta(days=LOOKBACK.get(stage["timeframe"], 60))
            try:
                hist = store.answer_history(what_followed.logic_hash(stage["set_body"]),
                                            [f"{cf_markets.engine(market)}:{c}" for c in need], since)
            except Exception:
                hist = {}
            for c in need:
                before, floor_before = prev.get(c, (None, False))
                when, ran_out = fn.since_from_answers(hist.get(f"{cf_markets.engine(market)}:{c}") or [],
                                                      flicker and k < len(f["stages"]) - 1, before)
                if when:
                    st = states[c].stages[k]
                    # a break in its answers dates it exactly; running out of them gives "at least", unless they ran
                    # out where the stage before began holding (and that one is exact)
                    st.held_since, st.since_floor = when, bool(ran_out and (before is None or floor_before))
                    keep[c] = (when, st.since_floor)
                    changed.add(c)
        prev = keep
    return changed


def backfill_tracks(store, f: dict, states: dict, market: str, now: pd.Timestamp) -> set:
    """Each stage's track (when it held, the last fn.TRACK_DAYS) for assets saved before tracks were kept (5 Dec 2026),
    replayed from the Sets' stored answers (fn.track_from_answers). Only assets holding at least the first stage
    need one (the chart that draws it is for Candidates and Flagged); the rest are left to be marked later."""
    if not hasattr(store, "answer_history"):
        return set()
    import what_followed

    need = [c for c, st in states.items() if not st.tracked and st.stages and st.stages[0].held]
    if not need:
        return set()
    since = now - pd.Timedelta(days=fn.TRACK_DAYS)
    per_stage = []
    for stage in f["stages"]:
        try:
            per_stage.append(store.answer_history(what_followed.logic_hash(stage["set_body"]),
                                                  [f"{cf_markets.engine(market)}:{c}" for c in need], since))
        except Exception:
            return set()
    flicker = f.get("flicker", True)
    for c in need:
        st = states[c]
        tracks = fn.track_from_answers([h.get(f"{cf_markets.engine(market)}:{c}") or [] for h in per_stage], flicker)
        for s, track in zip(st.stages, tracks):
            if s.held and not (track and track[-1][1] is None):   # holding now but the answers don't show it start
                track = track + [[s.held_since or s.checked_at, None]]
            s.track = track[-20:]
        st.tracked = True
    return set(need)


def run_funnel(store, f: dict, universe: dict[str, dict], evaluate, now: pd.Timestamp, log=print,
               out_of_time=lambda: False) -> dict:
    """One pass of one funnel. universe: coin id -> {symbol, name}. evaluate(set_body, assets, cutoff) -> rows.
    Places are saved after every stage, and no new stage starts once out_of_time() says so (the next pass picks up
    the stages left, at the same close)."""
    n = len(f["stages"])
    version = f.get("stages_version") or 1
    saved = store.coins(f["id"])
    states: dict[str, fn.CoinState] = {}
    for coin_id in universe:
        row = saved.get(coin_id)
        same = row is not None and row.get("stages_version") == version
        states[coin_id] = fn.CoinState.from_dict(row["state"] if same else None, n)
        if states[coin_id].left_pool:                       # back in the pool: start again
            states[coin_id] = fn.CoinState.new(n)
    # Assets that left the pool (the daily universe dropped them): kept as "left the pool", back to the start, never
    # alerted and never counted as failing a stage. One that returns starts again from the pool.
    gone = {}
    for coin_id, row in saved.items():
        if coin_id not in universe and row.get("stages_version") == version and not (row.get("state") or {}).get("left_pool"):
            gone[coin_id] = fn.CoinState(stages=fn.CoinState.new(n).stages, left_pool=True)
    if gone:
        store.save_coins(f["id"], version, gone)
        log(f"Funnel {f['name']}: {len(gone)} left the pool.")
    for coin_id, st in states.items():
        st.left_pool = False
    # A new or restarted version starts silently: its first pass sets every asset's place (and latches the Candidates
    # it finds) without a flood of "new Candidate" alerts (reviews of 10 Nov; ask "alert on first matches" to opt in).
    filled = backfill_since(store, f, {c: st for c, st in states.items() if c in saved}, f.get("market") or "crypto", now)
    filled |= backfill_tracks(store, f, {c: st for c, st in states.items() if c in saved}, f.get("market") or "crypto", now)
    if filled:
        store.save_coins(f["id"], version, {c: states[c] for c in filled})
        log(f"Funnel {f['name']}: when {len(filled)} assets began holding their stages, worked out from stored answers.")
    first_pass = not any(r.get("stages_version") == version for r in saved.values())
    summary = {"stages_run": 0, "failed": 0, "alerted": 0}
    keep = lambda: {c: st for c, st in states.items() if st.to_dict() != fn.CoinState.new(n).to_dict() or c in saved}
    for k, stage in enumerate(f["stages"]):
        if out_of_time():
            log(f"Funnel {f['name']}: out of time; stages from {k + 1} wait for the next pass.")
            summary["waiting"] = True
            break
        market = f.get("market") or "crypto"
        cutoff = latest_close(stage["timeframe"], now, market)
        coins = [c for c, st in states.items() if fn.reachable(st, k)]
        if not coins:                             # nothing reaches this stage yet: leave the close unclaimed, so
            continue                              # coins promoted later (at this close) are still checked
        run_id = store.claim(f["id"], k, cutoff, now, version=version, saved_at=f.get("updated_at"))
        if run_id is None:
            continue
        began = time.monotonic()
        before = {c: fn.CoinState.from_dict(states[c].to_dict(), n) for c in coins}   # put back if the stage fails
        try:
            tally = {"yes": 0, "no": 0, "unknown": 0}
            stale = 0
            # Commodities and forex have breaks (grain sessions, the CME daily break, weekends) where a close has no
            # candle; crypto has a candle at every close and equities' closes follow their sessions, so only those two
            # markets read candle times (newest_close), from the candles the check has just loaded.
            newest = getattr(evaluate, "newest", None) if market in cf_markets.MARKETS else None
            for i in range(0, len(coins), CHUNK):
                part = [(cf_markets.engine(market), c, universe[c].get("name") or c) for c in coins[i:i + CHUNK]]
                log(f"Funnel {f['name']} · stage {k + 1} ({stage['timeframe']}, close {cutoff:%d %b %H:%M} UTC): "
                    f"{i}/{len(coins)} checked, {time.monotonic() - began:.0f}s")
                for row in shared_evaluate(store, evaluate, stage["set_body"], part, cutoff, summary):
                    answer = row.get("answer") if row.get("answer") in tally else fn.UNKNOWN
                    tally[answer] += 1
                    at = (newest(cf_markets.engine(market), row["id"], stage["timeframe"], cutoff) if newest
                          else cutoff)
                    if at != cutoff:
                        stale += 1
                    fn.record(states[row["id"]], k, answer, at.isoformat(), row.get("reason"),
                              flicker=f.get("flicker", True) and k < n - 1)     # the entry stage: one No ends it
            store.finish(run_id, {"status": "ok", "finished_at": datetime.now(timezone.utc).isoformat(),
                                  "checked": len(coins), "answers": {**tally, "version": version}})
            store.save_coins(f["id"], version, keep())
            log(f"Funnel {f['name']} · stage {k + 1}: {len(coins)} checked in {time.monotonic() - began:.0f}s, {tally}"
                + (f", {stale} with no new candle at this close (not counted again)" if stale else ""))
            summary["stages_run"] += 1
        except Exception as exc:                 # this stage only; its coins keep their places
            for c, st in before.items():
                states[c] = st
            summary["failed"] += 1
            log(f"Funnel {f['id']} stage {k + 1} failed: {str(exc)[:200]}")
            store.finish(run_id, {"status": "failed", "error": str(exc)[:500],
                                  "finished_at": datetime.now(timezone.utc).isoformat()})
    new = [c for c, st in states.items() if fn.alert_due(st)]
    # a first run alerts only when asked: Settings › Alerts & email (10 Dec 2026), or the funnel's own older switch
    first_ok = (f.get("alerts") or {}).get("first_matches") or getattr(store, "first_run_alerts", lambda _o: False)(f["owner_id"])
    if first_pass and not first_ok:
        summary["bootstrap"] = len(new)
        log(f"Funnel {f['name']}: first pass of this version; {len(new)} Candidates set without alerts.")
        new = []
    if new and (f.get("alerts") or {}).get("in_app", True) and getattr(store, "alerts_on", lambda _o: True)(f["owner_id"]):
        try:
            store.notify([{"user_id": f["owner_id"], "asset_symbol": f"funnel:{f['id']}", "asset_name": f["name"],
                           "alert_type": ALERT_TYPE,
                           "message": candidate_message(f, [(universe[c].get("symbol") or universe[c].get("ticker") or c,
                                                             universe[c].get("name") or c)
                                                            for c in new])}])
        finally:
            import i18n

            i18n.set_language(None)
        summary["alerted"] = len(new)
    # News sentiment only for Candidates: new ones first, then the others still Candidates (refreshed only when their
    # reading is over 12 hours old). A coin that leaves the Candidates is no longer refreshed by the funnel.
    current = new + sorted(c for c, st in states.items()
                           if c not in new and fn.place(st)["status"] == fn.CANDIDATE and not fn.place(st)["pending"])
    if current and hasattr(store, "refresh_sentiment"):
        market = f.get("market") or "crypto"
        try:
            summary["sentiment"] = store.refresh_sentiment(
                market, [(c, universe[c].get("name") or c) for c in current[:MAX_SENTIMENT]], log)
        except Exception as exc:
            log(f"Funnel {f['name']}: sentiment for new Candidates failed: {str(exc)[:160]}")
    store.save_coins(f["id"], version, keep())                      # the alert latches
    return summary


def _code_id() -> str:
    try:
        from signal_library import certification

        return certification.code_hash()[:12]
    except Exception:
        return "uncertified"


def shared_evaluate(store, evaluate, doc: dict, assets: list[tuple], cutoff, summary: dict | None = None) -> list[dict]:
    """Answers for these assets at this close (docs/design/funnels_v2_spec.md, part 1): stored ones are read, the rest
    worked out and stored when finished. A failed check ("Not evaluated") is returned as Unknown and not stored, so a
    later funnel or pass at the same close tries again. Without a shared store (tests, or the table not installed yet)
    everything is worked out."""
    if not hasattr(store, "get_answers"):
        return evaluate(doc, assets, cutoff)
    import what_followed

    lh, code = what_followed.logic_hash(doc), _code_id()
    keys = {f"{kind}:{asset_id}": (kind, asset_id, name) for kind, asset_id, name in assets}
    try:
        stored = store.get_answers(lh, code, list(keys), cutoff)
    except Exception:
        stored = {}
    rows = [{"id": keys[k][1], "answer": a["answer"], "reason": a.get("reason"), "shared": True}
            for k, a in stored.items() if k in keys]
    missing = [keys[k] for k in keys if k not in stored]
    fresh = evaluate(doc, missing, cutoff) if missing else []
    rows += fresh
    key_of = {asset_id: f"{kind}:{asset_id}" for kind, asset_id, _ in missing}
    keep = [{"logic_hash": lh, "code_id": code, "asset_key": key_of[r["id"]], "cutoff": cutoff.isoformat(),
             "answer": r["answer"], "reason": (r.get("reason") or "")[:500] or None}
            for r in fresh if r.get("id") in key_of and r.get("answer") in ("yes", "no", "unknown")
            and not str(r.get("reason") or "").startswith("Not evaluated")]
    if keep:
        try:
            store.put_answers(keep)
        except Exception:
            pass
    if summary is not None:
        summary["shared"] = summary.get("shared", 0) + len(stored)
    return rows


def pool_members(universe: dict[str, dict], pool: dict | None, watchlist: set[str] | None = None) -> dict[str, dict]:
    """The funnel's own pool (spec: pools are versioned with the funnel): the eligible universe narrowed to the top N
    by market cap, a minimum daily volume, or the owner's watchlist only. {} keeps the whole universe."""
    pool = pool or {}
    out = dict(universe)
    if pool.get("watchlist_only"):
        wanted = {str(w).lower() for w in (watchlist or set())}
        out = {k: v for k, v in out.items() if str(k).lower() in wanted}
    if pool.get("min_volume") is not None:
        floor = float(pool["min_volume"])
        out = {k: v for k, v in out.items() if float(v.get("volume_usd") or 0) >= floor}
    if pool.get("top"):
        ranked = sorted(out.items(), key=lambda kv: kv[1].get("rank") or 10**6)[: int(pool["top"])]
        out = dict(ranked)
    return out


def fair_order(funnels: list[dict]) -> list[dict]:
    """Accounts take turns (spec part 3): each account's first funnel, then each one's second, and so on, so one
    account with many funnels cannot fill the hour. Within an account, funnels sharing their first stage's Set with
    other accounts come first (their answers serve more people)."""
    import what_followed

    use: dict[str, int] = {}
    for f in funnels:
        if f.get("stages"):
            h = what_followed.logic_hash(f["stages"][0].get("set_body") or {})
            use[h] = use.get(h, 0) + 1
    by_owner: dict[str, list[dict]] = {}
    for f in funnels:
        by_owner.setdefault(str(f.get("owner_id")), []).append(f)
    for owner, mine in by_owner.items():
        mine.sort(key=lambda f: -use.get(what_followed.logic_hash((f.get("stages") or [{}])[0].get("set_body") or {}), 0))
    out = []
    for turn in range(max((len(v) for v in by_owner.values()), default=0)):
        out += [mine[turn] for mine in by_owner.values() if turn < len(mine)]
    return out


def run_all(store, evaluate, now=None, log=print, budget_seconds=BUDGET_SECONDS, clock=time.monotonic,
            only: str | None = None) -> dict:
    """Every active funnel (or `only` that one: the app asks for it straight after a save)."""
    now = pd.Timestamp(now or datetime.now(timezone.utc))
    now = now.tz_localize("UTC") if now.tzinfo is None else now.tz_convert("UTC")
    started = clock()
    out = {"funnels": 0, "waiting": 0}
    if hasattr(store, "rename_old_names"):
        try:
            store.rename_old_names()
        except Exception as exc:
            log(f"Renaming ready-made funnels failed: {str(exc)[:160]}")
    funnels = fair_order(store.active_funnels())
    if only:
        funnels = [f for f in funnels if str(f.get("id")) == str(only)]
        log(f"Checking one funnel now: {funnels[0]['name'] if funnels else only + ' (not active)'}")
    universes: dict[str, dict] = {}
    for i, f in enumerate(funnels):
        if clock() - started > budget_seconds:
            out["waiting"] = len(funnels) - i
            break
        market = f.get("market") or "crypto"
        if market not in universes:
            try:
                universes[market] = store.universe(market)
            except Exception as exc:
                log(f"Funnel: the {market} universe could not be read: {str(exc)[:160]}")
                universes[market] = {}
        if not universes[market]:
            log(f"Funnel: the {market} universe is empty (has the {market}-universe job run?)")
            continue
        members = universes[market]
        if f.get("pool"):
            watch = None
            if (f.get("pool") or {}).get("watchlist_only") and hasattr(store, "watchlist"):
                try:
                    watch = store.watchlist(f["owner_id"], market)
                except Exception:
                    watch = set()
            members = pool_members(members, f.get("pool"), watch)
        try:
            out[f["id"]] = run_funnel(store, f, members, evaluate, now, log,
                                      out_of_time=lambda: clock() - started > budget_seconds)
            out["funnels"] += 1
        except Exception as exc:
            log(f"Funnel {f['id']} failed: {str(exc)[:200]}")
    return out



def earlier_version(run: dict, version, saved_at) -> bool:
    """True when a finished run at this close belongs to an earlier version of the funnel. Runs record their version
    (answers.version); older runs that don't are earlier when they started before the funnel was last saved."""
    if version is None or run.get("status") != "ok":
        return False
    ran = (run.get("answers") or {}).get("version")
    if ran is not None:
        return ran != version
    if not saved_at:
        return False
    try:
        return pd.Timestamp(run["started_at"]) < pd.Timestamp(saved_at)
    except (TypeError, ValueError, KeyError):
        return False

class SupabaseStore:
    """The funnel job's database access (service role)."""

    def __init__(self, supabase):
        self.db = supabase

    def universe(self, market: str = "crypto") -> dict[str, dict]:
        if market in cf_markets.MARKETS:
            return cf_markets.universe(market)
        if market == "equity":
            rows = (self.db.table("equity_universe").select("ticker, name, rank, sector, next_earnings, volume_usd")
                    .eq("included", True).order("rank").execute().data or [])
            return {r["ticker"]: {**r, "symbol": r["ticker"]} for r in rows}
        rows = (self.db.table("crypto_universe").select("coin_id, symbol, name, rank, pair, volume_usd")
                .eq("included", True)
                .order("rank").execute().data or [])
        import crypto_universe

        crypto_universe.register(rows)
        return {r["coin_id"]: r for r in rows}

    def active_funnels(self) -> list[dict]:
        return self.db.table("funnels").select("*").eq("paused", False).execute().data or []

    def coins(self, funnel_id) -> dict[str, dict]:
        rows = self.db.table("funnel_coins").select("*").eq("funnel_id", funnel_id).execute().data or []
        self._stored = getattr(self, "_stored", {})
        for r in rows:
            self._stored[(funnel_id, r["coin_id"])] = _coin_fields(r)
        return {r["coin_id"]: r for r in rows}

    def claim(self, funnel_id, stage, cutoff, started, version=None, saved_at=None) -> int | None:
        try:
            rows = (self.db.table("funnel_runs").insert({"funnel_id": funnel_id, "stage": stage,
                                                         "cutoff": cutoff.isoformat(),
                                                         "started_at": started.isoformat()}).execute().data or [])
        except Exception as exc:
            if "duplicate" in str(exc).lower() or "23505" in str(exc):
                return self._take_over(funnel_id, stage, cutoff, started, version, saved_at)
            raise
        return rows[0]["id"] if rows else None

    def _take_over(self, funnel_id, stage, cutoff, started, version=None, saved_at=None) -> int | None:
        """A claim for this close already exists. Run it again only if it failed, if it has been 'running' for
        longer than STALE_CLAIM (the job that claimed it was stopped), or if an earlier version of the funnel ran it
        (a saved change starts again from the pool, so the new version must check this close itself). The update is
        conditional on the row being unchanged, so two jobs never both take it."""
        rows = (self.db.table("funnel_runs").select("id, status, started_at, answers").eq("funnel_id", funnel_id)
                .eq("stage", stage).eq("cutoff", cutoff.isoformat()).execute().data or [])
        if not rows:
            return None
        r = rows[0]
        stale = r["status"] == "running" and pd.Timestamp(r["started_at"]) < started - STALE_CLAIM
        if r["status"] != "failed" and not stale and not earlier_version(r, version, saved_at):
            return None
        got = (self.db.table("funnel_runs").update({"status": "running", "started_at": started.isoformat(),
                                                     "error": None, "finished_at": None})
               .eq("id", r["id"]).eq("started_at", r["started_at"]).execute().data or [])
        return r["id"] if got else None

    def finish(self, run_id, fields: dict) -> None:  # noqa: D401
        self.db.table("funnel_runs").update(fields).eq("id", run_id).execute()

    def refresh_sentiment(self, market: str, items: list[tuple[str, str]], log=print) -> int:
        """News sentiment for new Candidates when their shared reading is missing or older than 12 hours (the
        usual refresh window); the prices row is created first for an asset nobody watches yet. Returns how many
        were refreshed."""
        import shared_refresh as sr
        from market_store import asset_market_key, load_market_columns, row_timestamp, sentiment_refresh_due
        from sentiment import sentiment_ready

        if not sentiment_ready():
            return 0
        kind = "Crypto" if market == "crypto" else "Stock"
        done = 0
        for asset_id, name in items:
            key = asset_market_key(kind, asset_id)
            try:
                row = load_market_columns(self.db, [key], "sentiment_report, sentiment_updated_at").get(key)
                if row is None:
                    sr.ensure_new_asset(self.db, kind, asset_id, name, 400)     # prices and the first reading
                    done += 1
                    continue
                if not sentiment_refresh_due(row_timestamp(row, "sentiment_updated_at")):
                    continue
                sr._save_asset_sentiment(self.db, kind, asset_id, name, previous=sr._previous_report(row))
                done += 1
            except Exception as exc:
                log(f"Sentiment for {name} failed: {str(exc)[:160]}")
        return done

    def rename_old_names(self) -> None:
        """The ready-made funnels were first named "Trend longs ▲" (crypto) and "Trend share longs ▲" (equities); since
        10 Nov they say "crypto" and "equity" (one word everywhere). Funnels still carrying an old name, and their
        notes, take the new one."""
        for (market, direction), (old, new) in OLD_NAMES.items():
            rows = (self.db.table("funnels").select("id").eq("name", old).eq("market", market)
                    .eq("direction", direction).execute().data or [])
            for r in rows:
                self.db.table("funnels").update({"name": new}).eq("id", r["id"]).execute()
            notes = (self.db.table("user_notifications").select("id, message").eq("alert_type", ALERT_TYPE)
                     .eq("asset_name", old).execute().data or [])
            for n in notes:
                self.db.table("user_notifications").update({
                    "asset_name": new, "message": str(n.get("message") or "").replace(f"“{old}”", f"“{new}”")
                }).eq("id", n["id"]).execute()

    def first_run_alerts(self, owner_id: str) -> bool:
        """Settings › Alerts & email: "A new funnel or scan's first run" (canvas_first_alerts; off unless chosen)."""
        try:
            rows = (self.db.table("user_preferences").select("settings").eq("user_id", owner_id).execute().data or [])
            return bool(((rows[0].get("settings") if rows else None) or {}).get("canvas_first_alerts"))
        except Exception:
            return False

    def alerts_on(self, owner_id: str) -> bool:
        """The account's 🔻 Funnel alerts switch (Notifications → Configure Alert Rules); on unless switched off.
        Also sets the language of the alert text to the account's own (i18n.account_language)."""
        try:
            rows = (self.db.table("user_preferences").select("settings").eq("user_id", owner_id).execute().data or [])
            settings = (rows[0].get("settings") if rows else None) or {}
            import i18n

            i18n.set_language(i18n.account_language(settings))
            return bool(settings.get("funnel_alerts", True))
        except Exception:
            return True

    def watchlist(self, owner_id: str, market: str) -> set[str]:
        rows = (self.db.table("user_preferences").select("crypto_watchlist, stock_watchlist").eq("user_id", owner_id)
                .execute().data or [])
        if not rows:
            return set()
        lists = rows[0].get("crypto_watchlist" if market == "crypto" else "stock_watchlist") or {}
        keys = {str(k) for k in (lists.keys() if isinstance(lists, dict) else lists)}
        if market == "crypto":
            return keys
        return {k for k in keys if cf_markets.market_of(k) == market}

    def get_answers(self, logic_hash: str, code_id: str, asset_keys: list[str], cutoff) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for i in range(0, len(asset_keys), 150):
            rows = (self.db.table("set_answers").select("asset_key, answer, reason").eq("logic_hash", logic_hash)
                    .eq("code_id", code_id).eq("cutoff", cutoff.isoformat()).in_("asset_key", asset_keys[i:i + 150])
                    .execute().data or [])
            out.update({r["asset_key"]: r for r in rows})
        return out

    def answer_history(self, logic_hash: str, asset_keys: list[str], since) -> dict[str, list[tuple[str, str]]]:
        """{asset key: [(close ISO, answer), ...]} of a Set's stored answers since a time, oldest first (any code
        version: an answer at a close doesn't change). For backfill_since."""
        import pandas as pd

        out: dict[str, dict] = {}
        for i in range(0, len(asset_keys), 100):
            start = 0
            while True:
                rows = (self.db.table("set_answers").select("asset_key, cutoff, answer").eq("logic_hash", logic_hash)
                        .in_("asset_key", asset_keys[i:i + 100]).gte("cutoff", since.isoformat())
                        .order("cutoff").range(start, start + 999).execute().data or [])
                for r in rows:
                    out.setdefault(r["asset_key"], {})[pd.Timestamp(r["cutoff"]).tz_convert("UTC").isoformat()] = r["answer"]
                if len(rows) < 1000:
                    break
                start += 1000
        return {k: sorted(v.items()) for k, v in out.items()}

    def put_answers(self, rows: list[dict]) -> None:
        for i in range(0, len(rows), 200):
            self.db.table("set_answers").upsert(rows[i:i + 200], on_conflict="logic_hash,code_id,asset_key,cutoff",
                                                ignore_duplicates=True).execute()

    def notify(self, rows: list[dict]) -> None:
        if rows:
            self.db.table("user_notifications").insert(rows).execute()

    def save_coins(self, funnel_id, version, states: dict) -> None:
        self._stored = getattr(self, "_stored", {})
        now = datetime.now(timezone.utc).isoformat()
        rows = []
        for coin_id, st in states.items():
            p = fn.place(st)
            row = {"funnel_id": funnel_id, "coin_id": coin_id, "stages_version": version,
                   "state": st.to_dict(), "status": p["status"], "depth": p["depth"],
                   "pending": p["pending"], "updated_at": now}
            # Only the coins whose place changed, and nothing sent back (17 Nov 2026: each pass rewrote every coin
            # after every stage and downloaded them all again, about 2 MB an hour).
            if self._stored.get((funnel_id, coin_id)) == _coin_fields(row):
                continue
            self._stored[(funnel_id, coin_id)] = _coin_fields(row)
            rows.append(row)
        for i in range(0, len(rows), 200):
            self.db.table("funnel_coins").upsert(rows[i:i + 200], returning="minimal").execute()


def _coin_fields(row: dict) -> tuple:
    import json

    return (row.get("stages_version"), json.dumps(row.get("state"), sort_keys=True, default=str), row.get("status"),
            row.get("depth"), json.dumps(row.get("pending"), sort_keys=True, default=str))


def default_evaluate(supabase):
    import prism
    from signal_library.replay_display import display_run

    def evaluate(doc, assets, cutoff):
        prefetch(doc, assets)
        run = display_run(supabase, max_steps=prism.steps_needed(doc), shortcut=True, candles=short_candles)
        return prism.run_now(doc, assets, live_context=None, replay=(run, cutoff))
    evaluate.newest = newest_close
    return evaluate


# How much history a funnel check loads per timeframe: enough for the longest average in the provided Sets (EMA 50
# settles in ~150 candles) plus the chart's 260 warm-up candles, instead of the longest range the chart offers.
# Loading a year of hourly candles per coin made the 1-hour stage take ~9 s a coin (10 Nov 2026).
FUNNEL_RANGE = {"15m": "7D", "30m": "1M", "1h": "1M", "4h": "3M", "12h": "1Y", "1D": "1Y", "1W": "All"}


def newest_close(kind: str, asset_id: str, timeframe: str, cutoff: pd.Timestamp) -> pd.Timestamp:
    """When the newest candle closed that a check at `cutoff` reads (12 Dec 2026). Usually `cutoff` itself; earlier
    when no candle closed there (a market's break: grains between sessions, the CME daily break, weekends, US
    half-days and holidays, or data that hasn't arrived). The stage's answer is recorded at this time, so re-reading
    the same old candle at a later close is not counted as a second answer (funnel.record ignores a repeat). Falls
    back to `cutoff` when the candles can't be read (the check itself then answers Unknown)."""
    key = (kind, asset_id, timeframe, cutoff.value)
    if key in _NEWEST:
        return _NEWEST[key]
    _NEWEST[key] = at = _newest_close(kind, asset_id, timeframe, cutoff)
    return at


_NEWEST: dict = {}


def _newest_close(kind: str, asset_id: str, timeframe: str, cutoff: pd.Timestamp) -> pd.Timestamp:
    try:
        history = short_candles(kind, asset_id, timeframe)
        ends = getattr(history, "ends", None)
        if ends is None or not len(ends):
            return cutoff
        done = ends[ends <= cutoff.value]
        return pd.Timestamp(int(done.max()), tz="UTC") if len(done) else cutoff
    except Exception:
        return cutoff


def short_candles(kind: str, asset_id: str, timeframe: str):
    from signal_library.replay_display import live_candles

    return live_candles(kind, asset_id, timeframe, FUNNEL_RANGE.get(timeframe))


def prefetch(doc: dict, assets, workers: int = 8) -> None:
    """Load the candles every member needs for these assets at once (network-bound), into chart_data's cache, so the
    reconstruction that follows reads them from memory instead of one asset at a time."""
    from concurrent.futures import ThreadPoolExecutor

    timeframes = {m["ref"]["timeframe"] for m in doc.get("standalone") or []}
    for g in doc.get("groups") or []:
        timeframes |= {m["ref"]["timeframe"] for m in (g.get("snapshot") or {}).get("members") or []}
    jobs = [(a[0], a[1], tf) for a in assets for tf in timeframes]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda j: _quiet(short_candles, *j), jobs))


def _quiet(fn_, *args):
    try:
        return fn_(*args)
    except Exception:
        return None


def main() -> int:
    import os

    from supabase import create_client

    supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    import tides_store

    tides_store.configure(supabase)        # the Tides signals read the daily record too, not only the saved history
    try:
        print(run_all(SupabaseStore(supabase), default_evaluate(supabase), log=lambda m: print(m, flush=True),
                      only=(os.environ.get("FUNNEL_ID") or "").strip() or None))
    except Exception as exc:
        if "PGRST205" in str(exc) or "does not exist" in str(exc):
            print("Funnel tables not installed yet (sql/2026-11-17_funnels.sql).")
            return 0
        raise
    return 0


if __name__ == "__main__":
    import db_meter

    db_meter.install()
    try:
        raise SystemExit(main())
    finally:
        db_meter.report("funnel run")
