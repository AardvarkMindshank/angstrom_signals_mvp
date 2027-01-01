"""🛡️ What Admin flags, as one plain list for the daily admin check (9 Dec 2026, Angus: "monitor anything flagged in
the admin area and try to resolve it"). Read-only. The repository is public, so this prints market data and counts
only: never a member's name, email, message or feedback text (those stay in Admin).

    python admin_watch.py      # needs SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY
"""
from __future__ import annotations

import os
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo


def share_basis_line(db, frames: dict | None = None, sample: int = 25) -> str:
    """Stored share prices must be as traded, never lowered for dividends (R5, price_basis.py): nothing on a page would
    show it. Dividend payers' stored closes about a year back are compared with the nightly file's two closes."""
    import price_basis as pb
    import price_store

    if frames is None:
        frames, _ = price_store.load(db, "equity")
    payers = {}
    for name, f in frames.items():
        part = (f["adj_close"] / f["close"]).iloc[-250:]
        if len(part) >= 200 and part.iloc[0] < 0.99:
            payers[f"Stock|{name}"] = f
    rows = []
    keys = sorted(payers)
    for i in range(0, len(keys), 100):
        rows += db.table("asset_market").select("asset_key, prices_updated_at").in_("asset_key", keys[i:i + 100]).execute().data or []
    fresh = [r["asset_key"] for r in rows if not pb.saved_before(r.get("prices_updated_at"))][:sample]
    traded = lowered = 0
    for row in (db.table("asset_market").select("asset_key, prices").in_("asset_key", fresh).execute().data or []) if fresh else []:
        f = payers[row["asset_key"]]
        held = {str(b.get("t"))[:10]: float(b["c"]) for b in row.get("prices") or [] if b.get("c")}
        days = [d for d in (str(x)[:10] for x in f.index[-250:]) if d in held]
        if len(days) < 100:
            continue
        saved = f.set_axis([str(x)[:10] for x in f.index])
        first, last = days[0], days[-1]
        scale = held[last] / float(saved.at[last, "close"])                # a split since the file was made
        gap = lambda c: abs(held[first] / scale - float(saved.at[first, c]))
        if gap("close") <= gap("adj_close"):
            traded += 1
        else:
            lowered += 1
    old = (db.table("asset_market").select("asset_key").eq("kind", "Stock").lt("prices_updated_at", pb.SINCE.isoformat())
           .limit(1000).execute().data or [])
    old = sum(pb.is_share(r["asset_key"]) for r in old)
    cards = db.table("asset_evidence").select("asset_key, basis:payload->>basis").like("asset_key", "Stock|%").limit(2000).execute().data or []
    due = sum(pb.is_share(r["asset_key"]) and r.get("basis") != pb.BASIS for r in cards)
    state = "PROBLEM" if lowered or not traded else "ok"
    return (f"SHARE PRICE BASIS: {state}, {traded} of {traded + lowered} dividend payers as traded, {lowered} lowered; "
            f"{old} shares and {due} evidence cards still from before the switch")


def _count(db, table: str, column: str, values: list[str]) -> int | str:
    try:
        return db.table(table).select("id", count="exact").in_(column, values).limit(1).execute().count or 0
    except Exception as exc:
        return f"not read ({type(exc).__name__})"


def report(db, now: datetime | None = None) -> list[str]:
    now = now or datetime.now(timezone.utc)
    out = []
    # price health: the newest check
    try:
        run = (db.table("price_health_runs").select("at, checked, mended, problems").order("at", desc=True).limit(1)
               .execute().data or [None])[0]
    except Exception as exc:
        run = None
        out.append(f"PRICE HEALTH: not read ({type(exc).__name__})")
    if run:
        probs = run.get("problems") or []
        out.append(f"PRICE HEALTH {str(run['at'])[:16]} UTC: {run.get('checked')} checked, {run.get('mended')} fetched again, "
                   f"{len(probs)} with problems")
        out += [f"  {p.get('asset_key')}: {'; '.join(p.get('issues') or [])}" for p in probs[:40]]
    # the freshness watch (freshness.watch, every 15 minutes)
    try:
        rows = db.table("app_settings").select("value").eq("key", "freshness_watch").limit(1).execute().data or []
        v = (rows[0].get("value") if rows else None) or {}
        probs = v.get("problems") or []
        out.append(f"FRESHNESS {str(v.get('at') or 'never')[:16]} UTC: {'all fresh' if not probs else f'{len(probs)} stale'}")
        out += [f"  {p}" for p in probs[:12]]
    except Exception as exc:
        out.append(f"FRESHNESS: not read ({type(exc).__name__})")
    # market overview strip
    try:
        import market_overview as mo

        saved = mo.load_overview(db) or {}
        age = time.time() - float(saved.get("fetched_at") or 0)
        flag = "STALE" if age > mo.STALE_SECONDS else "ok"
        out.append(f"MARKET OVERVIEW: {flag}, {len(saved.get('items') or {})} readings, fetched {age / 60:.0f} min ago")
        out += [f"  error: {str(e)[:200]}" for e in (saved.get("errors") or [])[:12]]
    except Exception as exc:
        out.append(f"MARKET OVERVIEW: not read ({type(exc).__name__})")
    # earnings dates
    try:
        import market_store as ms

        st = ms.load_earnings_status(db)
        if st is None:
            out.append("EARNINGS DATES: not read")
        else:
            out.append("EARNINGS DATES: " + ", ".join(f"{k} {round(v / 86400, 1) if k.endswith('_ago') and v else v}"
                                                       + (" days" if k.endswith("_ago") else "")
                                                       for k, v in st.items() if k != "lines"))
    except Exception as exc:
        out.append(f"EARNINGS DATES: not read ({type(exc).__name__})")
    # the phase 5 recorders (14 Dec 2026): a day not recorded can't be fetched later, so a gap must be seen
    try:
        newest = (db.table("futures_contracts").select("trade_date").order("trade_date", desc=True).limit(1)
                  .execute().data or [{}])[0].get("trade_date")
        roots = {r["root"] for r in (db.table("futures_contracts").select("root").eq("trade_date", newest).limit(1000)
                                      .execute().data or [])} if newest else set()
        day = (db.table("earnings_dates_seen").select("seen_on").eq("source", "yahoo").order("seen_on", desc=True).limit(1)
               .execute().data or [{}])[0].get("seen_on")
        shares = len(db.table("earnings_dates_seen").select("ticker").eq("source", "yahoo").eq("seen_on", day).limit(1000)
                     .execute().data or []) if day else 0
        oi = (db.table("futures_open_interest").select("read_on").order("read_on", desc=True).limit(1)
              .execute().data or [{}])[0].get("read_on")
        today = now.astimezone(ZoneInfo("America/New_York")).date()
        old = lambda d, days: not d or (today - date.fromisoformat(str(d)[:10])).days > days
        # report dates are read once a New York trading day (equity-universe, 22:41 UTC): count the trading days
        # missed, not calendar days, so a holiday next to a weekend is not called stale (28 Dec 2026, after 25 Dec);
        # one missed read is allowed, as before
        import earnings_dates
        missed_reads = lambda d: not d or sum(earnings_dates.trading_day(date.fromisoformat(str(d)[:10]) + timedelta(days=i))
                                              for i in range(1, (today - date.fromisoformat(str(d)[:10])).days)) > 1
        flag = "STALE" if old(newest, 4) or missed_reads(day) or old(oi, 4) else "ok"   # a missed day can't be fetched later
        out.append(f"RECORDERS: {flag}, futures newest day {newest or 'none'} ({len(roots)} commodities), open interest "
                   f"newest {oi or 'none'}; report dates newest day {day or 'none'} ({shares} shares)")
        # 📅 the SEC earnings reads (sec_filings_read.py, twice a weekday): a missed read, not a quiet week, is the
        # problem, so count the shares read on the last trading day against the Yahoo list
        import earnings_dates
        last = today - timedelta(days=1)
        while not earnings_dates.trading_day(last):
            last -= timedelta(days=1)
        sec = {r["ticker"] for r in (db.table("sec_reads").select("ticker").eq("read_on", last.isoformat())
                                     .limit(1000).execute().data or [])}
        want = {r["ticker"] for r in (db.table("earnings_dates_seen").select("ticker").eq("source", "yahoo")
                                      .eq("seen_on", day).limit(1000).execute().data or [])} if day else set()
        missed = sorted(want - sec)
        out.append(f"SEC FILINGS: {'STALE' if not sec or len(missed) > 10 else 'ok'}, {len(sec)} shares read on {last}"
                   + (f"; not read: {', '.join(missed[:20])}" if missed else ""))
    except Exception as exc:
        out.append(f"RECORDERS: not read ({type(exc).__name__})")
    # commodities' joined prices (futures_rolls.py): every one must have the newest finished session
    try:
        import price_store

        info = price_store.manifest(db, "commodity")
        newest = info.get("newest") or {}
        late = sorted(t for t, d in newest.items() if d < (info.get("last") or ""))
        today = now.astimezone(ZoneInfo("America/New_York")).date()
        flag = "STALE" if (today - date.fromisoformat(info["last"])).days > 4 or late or info.get("failed") else "ok"
        out.append(f"COMMODITY PRICES: {flag}, {len(newest)} joined to {info.get('last')}; contracts "
                   + ", ".join(f"{t} {s['contract'].split('.')[0]}" for t, s in sorted(info["rolls"].items()))
                   + (f"; behind: {', '.join(late)}" if late else "") + "".join(f"; {x}" for x in [*(info.get("failed") or []), *(info.get("notes") or [])]))
    except Exception as exc:
        out.append(f"COMMODITY PRICES: not read ({type(exc).__name__})")
    # Radar scans whose run failed in the last day: how many, and what went wrong (quoted text blanked, since an error
    # can quote a member's own Set or Group name)
    try:
        import re

        since = (now - timedelta(days=1)).isoformat()
        runs = (db.table("prism_scan_runs").select("error").eq("status", "failed").gte("started_at", since).limit(500)
                .execute().data or [])
        kinds: dict[str, int] = {}
        for r in runs:
            k = re.sub(r"(['\"]).*?\1", "'…'", str(r.get("error") or "no message"))[:120]
            kinds[k] = kinds.get(k, 0) + 1
        out.append(f"RADAR RUNS FAILED (last 24 h): {len(runs)}")
        out += [f"  {n} × {k}" for k, n in sorted(kinds.items(), key=lambda x: -x[1])[:12]]
    except Exception as exc:
        out.append(f"RADAR RUNS FAILED: not read ({type(exc).__name__})")
    # 24 Dec 2026 (fixes register R1-R3): faults that used to pass silently
    # certification: a changed certified file switches replays off (every scan and funnel answer turns Unknown)
    try:
        from signal_library import certification

        out.append("CERTIFICATION: " + ("ok" if certification.current() else
                                        "BROKEN: a certified file changed; replays are off until it is re-certified"))
    except Exception as exc:
        out.append(f"CERTIFICATION: not read ({type(exc).__name__})")
    # the commodity and forex drivers file: its own problems list and how old it is
    try:
        import json

        import cf_drivers

        out += drivers_lines(json.loads(db.storage.from_(cf_drivers.BUCKET).download(cf_drivers.PATH)), now)
    except Exception as exc:
        out.append(f"DRIVERS: not read ({type(exc).__name__})")
    # shares' saved daily prices (price_store.py): the funnels' daily share stages wait until these are in
    try:
        import price_store

        info, day = price_store.manifest(db, "equity"), price_store.finished(now=now)
        have = sum(d >= day.isoformat() for d in info["newest"].values())
        ok = price_store.current(info, day)
        due = (now - price_store.close_of(day)).total_seconds() > 5 * 3600
        out.append(f"SAVED SHARE PRICES {info['made_at'][:16]} UTC: {'ok' if ok else 'LATE' if due else 'tonight still to come'}, "
                   f"{have} of {len(info['newest'])} up to {day}")
    except Exception as exc:
        out.append(f"SAVED SHARE PRICES: not read ({type(exc).__name__})")
    try:
        out.append(share_basis_line(db))
    except Exception as exc:
        out.append(f"SHARE PRICE BASIS: PROBLEM, not read ({type(exc).__name__})")
    # the frozen research prices (private_files.py): all there, and the lists unchanged since the copy
    try:
        import json

        import private_files as pf

        store = db.storage.from_(pf.BUCKET)
        done = json.loads(store.download(pf.COMPLETE))["folders"]
        off = [f for f in pf.FOLDERS if pf.list_id(json.loads(store.download(pf.list_path(f)))) != (done.get(f) or {}).get("list")]
        out.append(f"RESEARCH PRICE FILES: {'ok' if not off else 'CHANGED ' + ', '.join(off)}, {sum(d['count'] for d in done.values())} files in {len(done)} folders")
    except Exception as exc:
        out.append(f"RESEARCH PRICE FILES: not read ({type(exc).__name__})")
    out += feed_lines(db, now)
    # funnel stages in the last day: how many answers were Unknown, and how many weren't evaluated (candles not loaded)
    try:
        since = (now - timedelta(days=1)).isoformat()
        runs = (db.table("funnel_runs").select("status, checked, answers").gte("finished_at", since).limit(2000)
                .execute().data or [])
        import funnel_runner as fr

        # a run waiting for a few assets' prices is asked again at the next pass: counted apart, a problem only when it ends unanswered
        again = sum(1 for r in runs if fr.partial(r))
        checked = sum(int(r.get("checked") or 0) for r in runs if r.get("status") == "ok")
        unknown = sum(int((r.get("answers") or {}).get("unknown") or 0) for r in runs if r.get("status") == "ok")
        notapply = sum(int((r.get("answers") or {}).get("not_applicable") or 0) for r in runs if r.get("status") == "ok")
        unknown -= notapply
        noteval = sum(int((r.get("answers") or {}).get("not_evaluated") or 0) for r in runs if r.get("status") == "ok")
        failed = sum(1 for r in runs if r.get("status") == "failed") - again
        share = unknown / checked if checked else 0
        flag = "PROBLEM" if checked and (share > 0.10 or noteval) or failed else "ok"
        out.append(f"FUNNEL STAGES (last 24 h): {flag}, {len(runs)} stage runs, {failed} failed, {checked} answers, "
                   f"{unknown} Unknown ({share:.0%}), {notapply} not applicable, {noteval} not evaluated, {again} runs waiting for prices")
    except Exception as exc:
        out.append(f"FUNNEL STAGES: not read ({type(exc).__name__})")
    out.append(provided_line(db, now))
    try:                                                   # 🧭 how old members' open positions are (30 Dec 2026)
        import tradelog_sync

        conns = db.table("trade_connections").select("platform,status,portfolio_at").eq("status", "ok").limit(5000).execute().data or []
        states: dict = {}
        for c in conns:
            states.setdefault(c.get("platform"), []).append(tradelog_sync.positions_state(c, now))
        bad = {p: sum(s != "fresh" for s in v) for p, v in states.items() if any(s != "fresh" for s in v)}
        out.append(f"OPEN POSITIONS: {'PROBLEM, old or never read: ' + ', '.join(f'{p} {n} of {len(states[p])}' for p, n in sorted(bad.items())) if bad else 'ok'}"
                   f", {len(conns)} working connections")
    except Exception as exc:
        out.append(f"OPEN POSITIONS: not read ({type(exc).__name__})")
    out += idea_lines(db, now)
    # queues waiting for an admin (counts only)
    out.append(f"WAITING IN ADMIN: reported comments {_count(db, 'comment_reports', 'status', ['reported', 'under_review'])}, "
               f"beta requests {_count(db, 'beta_requests', 'status', ['pending'])}")
    return out


def drivers_lines(d: dict, now: datetime) -> list[str]:
    """The drivers file's age and its problems list. A missing part is never "ok" (31 Dec 2026: the oil and gas stocks
    were left out on two runs and the line still said ok, 3 problems)."""
    made = datetime.fromisoformat(str(d.get("made_at")).replace("Z", "+00:00"))
    probs = d.get("problems") or []
    age = (now - made).total_seconds() / 3600
    flag = "STALE" if age > 30 else "PROBLEMS" if probs else "ok"
    return [f"DRIVERS {str(d.get('made_at'))[:16]} UTC: {flag}, {len(d.get('assets') or {})} assets, {len(probs)} problems",
            *[f"  {p}" for p in probs[:12]]]


def provided_line(db, now) -> str:
    """MarketNavi's own funnels: is each one there, the same as its definition, and up to date? The first stage checks every asset, so it
    is due at every close; a later one only when assets have reached it. And how big the shared answers have grown (they are never cleared)."""
    try:
        import pandas as pd

        import funnel_view as fv

        fr = fv.fr
        rows = db.table("funnels").select("id, provided_key, provided, paused, stages_version").is_("owner_id", "null").execute().data or []
        live, wanted = {r["provided_key"]: r for r in rows if not r.get("paused")}, fr.provided_wanted()
        bad: dict[str, list] = {"missing": [], "not the current version": [], "failed or late": []}
        for key, f in sorted(wanted.items()):
            row = live.get(key)
            if row is None:
                bad["missing"].append(key)
                continue
            if any((row.get("provided") or {}).get(k) != v for k, v in fr.provided_note(f).items()):
                bad["not the current version"].append(key)
            for k, run in enumerate(fv.last_runs(db, row["id"], len(f["stages"]))):
                if k and not (db.table("funnel_coins").select("coin_id", count="exact").eq("funnel_id", row["id"])
                              .eq("stages_version", row["stages_version"]).gte("depth", k).limit(1).execute().count):
                    break
                if run is None or run.get("status") == "failed" and not fr.partial(run) or \
                        fv.behind(f["stages"][k], run, f["market"], pd.Timestamp(now)):
                    bad["failed or late"].append(f"{key} stage {k + 1}")
                    break
        answers = db.table("set_answers").select("answer", count="estimated").limit(1).execute().count
        what = "; ".join(f"{w} {', '.join(v)}" for w, v in bad.items() if v)
        return f"PROVIDED FUNNELS: {'PROBLEM, ' + what if what else 'ok'}, {len(live)} running, about {answers} shared answers kept"
    except Exception as exc:
        return f"PROVIDED FUNNELS: not read ({type(exc).__name__})"


def idea_lines(db, now: datetime) -> list[str]:
    """🧭 George's new ideas (george_ideas.py), a line per market: the close held against the close expected, and the counts."""
    import json

    import george_ideas
    from service import george

    try:
        if getattr(db.storage.get_bucket(george_ideas.BUCKET), "public", True):
            return ["GEORGE IDEAS: PROBLEM, the bucket is public"]
        got = george.ideas(db, now)["markets"]
    except Exception as exc:
        return [f"GEORGE IDEAS: not read ({type(exc).__name__})"]
    out = []
    for market in ("equity", "crypto"):
        b = got[market]
        c = b.get("counts") or {}
        late = b["late"] and (market == "equity" and now.hour not in (21, 22, 23) or market == "crypto" and now.hour >= 3)
        bad = b.get("status") == "failed" or c.get("faults") or (c.get("checked") and c["unknown"] > 0.1 * c["checked"])
        out.append(f"GEORGE IDEAS {market}: {'LATE' if late else 'PROBLEM' if bad else 'ok'}, close of {b['day'] or 'none'} (expected {b['want']}), {json.dumps(c)}")
    return out


def feed_lines(db, now: datetime) -> list[str]:
    """25 Dec 2026 (data review step 7): what the newest Tides records lack, and how old each feed's newest row is, one
    line per provider, so a live one can't hide a dead one. Limits allow for a long weekend where a feed has one."""
    out = []
    try:
        rows = (db.table("tides_snapshots").select("computed_at, missing:body->missing, currents:body->currents, "
                                                   "backup:body->fred_backup")
                .order("computed_at", desc=True).limit(1).execute().data or [])
        body = rows[0] if rows else {}
        lost = list(body.get("missing") or [])
        lost += [f"{k} (no current reading)" for k, c in (body.get("currents") or {}).items() if (c or {}).get("status") != "ok"]
        if body.get("backup"):
            lost.append(f"FRED's service for {', '.join(body['backup'])} (the backup answered: check the key)")
        out.append(f"TIDES {str(body.get('computed_at'))[:16]} UTC: "
                   + (f"PROBLEM, without {', '.join(lost)}" if lost else "ok, every input in" if rows else "PROBLEM, no record"))
    except Exception as exc:
        out.append(f"TIDES: not read ({type(exc).__name__})")
    try:                                    # the permanent daily record: its newest day, and fields the days before it had
        rows = db.table("tides_daily").select("day, body").order("day", desc=True).limit(4).execute().data or []
        due = (now - timedelta(hours=22 + 14)).date()          # final at 22:00 UTC, up to 12 hours waiting for an input
        while due.weekday() >= 5:
            due -= timedelta(days=1)
        lost = sorted({k for r in rows[1:] for k in (r.get("body") or {})} - set((rows[0].get("body") or {}))) if rows else []
        newest = str(rows[0]["day"])[:10] if rows else "none"
        late = not rows or newest < due.isoformat()
        out.append(f"TIDES DAILY: {'STALE' if late else 'PROBLEM' if lost else 'ok'}, newest day {newest}"
                   + (f", without {', '.join(lost[:12])}" if lost else ""))
    except Exception as exc:
        out.append(f"TIDES DAILY: not read ({type(exc).__name__})")
    try:
        import capital_flows

        flows = [(f"CAPITAL FLOWS {s}", "capital_flow_observations", "fetched_at", 108, ("eq", "source", s))
                 for s in capital_flows.SOURCES if capital_flows.SOURCES[s].get("status") == "active"]
    except Exception as exc:
        flows = []
        out.append(f"CAPITAL FLOWS: not read ({type(exc).__name__})")
    for name, table, column, hours, (how, field, value) in (
            ("OPTIONS shares", "options_pain", "recorded_at", 108, ("like", "asset_key", "Stock|%")),
            ("OPTIONS coins", "options_pain", "recorded_at", 12, ("like", "asset_key", "Crypto|%")), *flows,
            ("DERIVATIVES", "asset_market", "liq_updated_at", 4, ("like", "asset_key", "Crypto|%"))):
        try:
            asked = getattr(db.table(table).select(column), how)(field, value)
            rows = asked.not_.is_(column, "null").order(column, desc=True).limit(1).execute().data or []
            if not rows:
                out.append(f"{name}: PROBLEM, nothing stored")
                continue
            age = (now - datetime.fromisoformat(str(rows[0][column]).replace("Z", "+00:00"))).total_seconds() / 3600
            out.append(f"{name}: {'ok' if age <= hours else 'STALE'}, newest {age:.1f} hours old")
        except Exception as exc:
            out.append(f"{name}: not read ({type(exc).__name__})")
    try:                                    # the top coins one by one: a run that stops half way still has a new newest row
        ids = [r["coin_id"] for r in (db.table("crypto_universe").select("coin_id").eq("included", True).order("rank")
                                      .execute().data or [])]
        rows = []
        for k in range(0, len(ids), 100):
            rows += (db.table("asset_market").select("asset_key, liq_updated_at")
                     .in_("asset_key", [f"Crypto|{i}" for i in ids[k:k + 100]]).execute().data or [])
        limit = (now - timedelta(hours=3)).isoformat()
        at = {r["asset_key"]: str(r.get("liq_updated_at") or "") for r in rows}
        old = sum(at.get(f"Crypto|{i}", "") < limit for i in ids)
        out.append(f"DERIVATIVES by coin: {'PROBLEM' if old > 5 or not ids else 'ok'}, {old} of {len(ids)} coins over 3 hours old")
    except Exception as exc:
        out.append(f"DERIVATIVES by coin: not read ({type(exc).__name__})")
    try:                                    # trades waiting for a reading (tradelog_sync.FEAR_WAIT)
        since = [(now - timedelta(days=d)).isoformat() for d in (4, 1)]
        ids = [r["id"] for r in (db.table("trade_round_trips").select("id").eq("copied", False)
                                 .gte("imported_at", since[0]).lt("imported_at", since[1]).limit(300).execute().data or [])]
        have = {}
        for r in (db.table("trade_snapshots").select("round_trip_id").in_("round_trip_id", ids).limit(1000).execute().data or []) if ids else []:
            have[r["round_trip_id"]] = have.get(r["round_trip_id"], 0) + 1
        waiting = sum(have.get(i, 0) < 2 for i in ids)
        out.append(f"JOURNAL READINGS: {'PROBLEM' if waiting else 'ok'}, {waiting} trades waiting over a day")
    except Exception as exc:
        out.append(f"JOURNAL READINGS: not read ({type(exc).__name__})")
    return out


def video_line(db, now: datetime, candles=None, day: str | None = None) -> str:
    """Did the newest daily video tell the right 24-hour moves? (27 Dec 2026: for two weeks it told the day before's.)
    Its own figures, kept with it, against Binance's hourly prices for the same 24 hours."""
    import json

    try:
        meta = json.loads(db.storage.from_("briefings").download("video/videos.json"))
        day = day or max(meta)
        told = meta[day].get("crypto_24h")
        age = (now - datetime.fromisoformat(meta[day]["made_at"])).total_seconds() / 3600
        if age > 30:
            return f"DAILY VIDEO: PROBLEM, the newest is {age:.0f} hours old"
        if not told:
            return "DAILY VIDEO: PROBLEM, no 24-hour prices kept with it"
        if candles is None:
            import binance_data as bn
            import pandas as pd

            def candles(name, at):
                pair = {"Bitcoin": "BTCUSDT", "Ether": "ETHUSDT", "Solana": "SOLUSDT", "XRP": "XRPUSDT", "BNB": "BNBUSDT"}[name]
                end = int(pd.Timestamp(at).timestamp() * 1000)

                def minute(ms):         # one candle each: Binance gives at most 1,000, and a day is 1,440
                    return bn._get("/api/v3/klines", {"symbol": pair, "interval": "1m", "limit": 1, "startTime": ms // 60_000 * 60_000})[0]
                return float(minute(end - 86_400_000)[1]), float(minute(end)[1])
        out = []
        for name, (change, at) in told.items():
            if change is None or not at:
                out.append(f"{name} not the last 24 hours")
                continue
            first, last = candles(name, at)
            real = (last / first - 1) * 100
            if abs(real - change) > 0.3:
                out.append(f"{name} told {change:+.1f}%, was {real:+.1f}%")
        return "DAILY VIDEO: " + ("PROBLEM, " + "; ".join(out) if out else f"ok, 24-hour prices match the market ({day})")
    except Exception as exc:
        return f"DAILY VIDEO: not read ({type(exc).__name__})"


def shore_line(db, now: datetime) -> str:
    """🏮 Is last Sunday's Shore Leave out? It is made from 08:00 UTC on Sundays and tried again until 14:00."""
    import json

    try:
        newest = max(json.loads(db.storage.from_("briefings").download("video/shore.json")))
        by = now - timedelta(hours=14)
        want = (by - timedelta(days=(by.weekday() + 1) % 7)).date().isoformat()
        posts = json.loads(db.storage.from_("briefings").download("video/posts.json")).get(f"shore-{newest}") or []
        gone = {"telegram", "youtube", "x"} - {p.get("platform") for p in posts if p.get("ids")}
        wrong = [f"missing for {want}"] * (newest < want) + [f"not on {', '.join(sorted(gone))}"] * bool(gone)
        return f"SHORE LEAVE: {'PROBLEM, ' + '; '.join(wrong) if wrong else 'ok'}, newest {newest}"
    except Exception as exc:
        return f"SHORE LEAVE: not read ({type(exc).__name__})"


def main() -> None:
    from supabase import create_client

    db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    for line in report(db):
        print(line, flush=True)
    print(video_line(db, datetime.now(timezone.utc)), flush=True)
    print(shore_line(db, datetime.now(timezone.utc)), flush=True)


if __name__ == "__main__":
    main()
