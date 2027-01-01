"""
Funnel audit (12 Dec 2026, Angus: "a proper audit of all the funnels"). Read-only: writes nothing to the database.

Two parts, chosen with AUDIT_PART:
- "db": every saved funnel (kind, market, paused, stages), where its assets sit now (pool / part way / all but the
  last / Candidate), and its runs over the last 7 days per stage (ok, failed, still running, last close checked).
  Counts only: no member-typed funnel names, emails or owner ids are printed (public repo).
- a market ("crypto", "equity", "commodity", "forex"): every provided funnel for that market run once now, top down,
  each stage at its latest closed candle, on the funnel's own pool. Per stage: assets checked, Yes, No, Unknown, and
  the most common reasons for Unknown. This is an operational check of today's market, the same data the funnel job
  already uses every hour; it tunes nothing.
"""

from __future__ import annotations

import collections
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import pandas as pd

import funnel as fn
import funnel_runner as fr
import funnel_templates as ft


def db_part(db) -> dict:
    funnels = db.table("funnels").select("id, name, market, direction, paused, stages, stages_version, pool, "
                                         "updated_at").execute().data or []
    since = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    out = []
    for f in funnels:
        stages = f.get("stages") or []
        coins = db.table("funnel_coins").select("status, stages_version").eq("funnel_id", f["id"]).execute().data or []
        now_v = [c for c in coins if c.get("stages_version") == f.get("stages_version")]
        status = collections.Counter(c["status"] for c in now_v)
        runs = (db.table("funnel_runs").select("stage, cutoff, status, checked").eq("funnel_id", f["id"])
                .gte("started_at", since).execute().data or [])
        per = {}
        for k in range(len(stages)):
            mine = [r for r in runs if r["stage"] == k]
            per[k + 1] = {"timeframe": stages[k].get("timeframe"),
                          "runs": len(mine), "ok": sum(r["status"] == "ok" for r in mine),
                          "failed": sum(r["status"] == "failed" for r in mine),
                          "running": sum(r["status"] == "running" for r in mine),
                          "last_close": max((r["cutoff"] for r in mine), default=None)}
        names = {ft.provided_funnel(k, d, m)["name"] for k in ft.PROVIDED_FUNNELS for d in ("long", "short")
                 for m in ("crypto", "equity", "commodity", "forex")}
        out.append({"funnel": f["id"][:8], "provided_name": f["name"] in names, "kind": ft.kind_of(stages), "market": f.get("market"),
                    "direction": f["direction"], "paused": f["paused"], "stages": len(stages),
                    "pool": f.get("pool") or {}, "updated": (f.get("updated_at") or "")[:16],
                    "assets": dict(status), "stage_runs_7d": per})
    return {"saved_funnels": len(funnels), "funnels": out}


def uses_part(db, signal_id: str) -> dict:
    """How many saved items read a signal (13 Dec 2026, before a signal's meaning changes): current versions of saved
    Groups and Sets (starters and members'), Radar scans and funnels. Counts only (public repo)."""
    needle = f'"{signal_id}"'
    out = {"signal": signal_id}
    cfgs = db.table("analysis_configs").select("id, kind, owner_id, current_version, archived").execute().data or []
    for kind in ("group", "set"):
        mine = [c for c in cfgs if c["kind"] == kind and not c.get("archived") and c.get("current_version")]
        hit = {"starter": 0, "member": 0}
        for c in mine:
            body = (db.table("analysis_config_versions").select("body").eq("config_id", c["id"])
                    .eq("version", c["current_version"]).execute().data or [{}])[0].get("body")
            if needle in json.dumps(body or {}):
                hit["member" if c.get("owner_id") else "starter"] += 1
        out[f"{kind}s"] = {"saved": len(mine), "using_it": hit}
    scans = db.table("prism_scans").select("set_body").execute().data or []
    out["radar_scans"] = {"saved": len(scans), "using_it": sum(needle in json.dumps(r.get("set_body") or {}) for r in scans)}
    funnels = [f for f in db.table("funnels").select("owner_id, stages").execute().data or [] if f.get("owner_id")]
    out["funnels"] = {"saved": len(funnels), "using_it": sum(needle in json.dumps(r.get("stages") or []) for r in funnels)}
    return out


def configs_part(db) -> dict:
    """What saved configs remain (18 Dec 2026, after the members' reset): Groups and Sets by starter or member,
    Radar scans by built-in alert switch or member scan, funnels, drafts. Counts only (public repo)."""
    cfgs = db.table("analysis_configs").select("kind, owner_id, archived").execute().data or []
    out = {}
    for kind in ("group", "set"):
        mine = [c for c in cfgs if c["kind"] == kind]
        out[f"{kind}s"] = {"starter": sum(not c.get("owner_id") for c in mine),
                           "member": sum(bool(c.get("owner_id")) for c in mine),
                           "archived": sum(bool(c.get("archived")) for c in mine)}
    scans = db.table("prism_scans").select("builtin").execute().data or []
    out["radar_scans"] = {"built_in_alert_switches": sum(r.get("builtin") is not None for r in scans),
                          "member_scans": sum(r.get("builtin") is None for r in scans)}
    out["funnels"] = sum(bool(f.get("owner_id")) for f in db.table("funnels").select("owner_id").execute().data or [])
    out["editor_drafts"] = len(db.table("editor_drafts").select("kind").execute().data or [])
    return out


# 26 Dec 2026 (fixes register H4): the stage's reason for Unknown names only the outcome ("Session VWAP ... could not
# be decided"), so a fault in one asset's readings could not be traced. Each Unknown now lists the asset (a public
# ticker or coin id, never member data) and the reading's own reason, for the first few assets.
UNKNOWN_NAMES = 12


def unknown_line(asset_id: str, detail: str) -> str:
    return f"{asset_id}: {detail}" if detail else asset_id


def market_part(db, market: str) -> dict:
    store = fr.SupabaseStore(db)
    universe = store.universe(market)
    evaluate = fr.default_evaluate(db)
    now = pd.Timestamp.now(tz="UTC")
    cache: dict = {}
    results = []
    for kind in ft.PROVIDED_FUNNELS:
        for direction in ("long", "short"):
            f = ft.provided_funnel(kind, direction, market)
            if f["market"] != market:
                continue                                   # the flush funnel is crypto only
            members = fr.pool_members(universe, f.get("pool"))
            alive = list(members)
            began = time.monotonic()
            rows = []
            for k, stage in enumerate(f["stages"]):
                cutoff = fr.close_to_check(evaluate, fr.stage_doc(f, stage), stage["timeframe"], now, market)
                tally = collections.Counter()
                why = collections.Counter()
                passed = []
                unknown_assets: list[str] = []
                if alive:
                    doc = fr.stage_doc(f, stage)   # as the live runner does: settled for the chart and direction
                    key = json.dumps(doc, sort_keys=True, default=str) + cutoff.isoformat()
                    todo = [a for a in alive if (key, a) not in cache]
                    for i in range(0, len(todo), fr.CHUNK):
                        part = [(fr.cf_markets.engine(market), c, members[c].get("name") or c)
                                for c in todo[i:i + fr.CHUNK]]
                        try:
                            got = evaluate(doc, part, cutoff)
                        except Exception as exc:                       # the whole chunk failed
                            got = [{"id": a[1], "answer": "unknown", "reason": f"error: {str(exc)[:120]}"} for a in part]
                        for r in got:
                            cache[(key, r["id"])] = (r.get("answer"), (r.get("reason") or "")[:300],
                                                     (r.get("available_detail") or "")[:160])
                    for a in alive:
                        ans, reason, detail = cache.get((key, a), ("unknown", "no answer returned", ""))
                        ans = ans if ans in ("yes", "no") else "not_applicable" if reason.startswith("Not applicable") else "unknown"
                        tally[ans] += 1
                        if ans == "unknown":
                            why[reason[:300]] += 1
                            if len(unknown_assets) < UNKNOWN_NAMES:
                                unknown_assets.append(unknown_line(a, detail))
                        if ans == "yes":
                            passed.append(a)
                rows.append({"stage": k + 1, "label": stage["label"], "timeframe": stage["timeframe"],
                             "close": cutoff.strftime("%d %b %H:%M"), "checked": len(alive), **dict(tally),
                             "unknown_why": why.most_common(3), "unknown_assets": unknown_assets})
                alive = passed
            results.append({"funnel": f["name"], "kind": kind, "direction": direction, "pool": len(members),
                            "stages": rows, "candidates_now": len(alive), "seconds": round(time.monotonic() - began)})
            print(json.dumps(results[-1], ensure_ascii=False), flush=True)
    return {"market": market, "universe": len(universe), "checked_at": now.isoformat(), "funnels": results}


OFFERED = {"crypto": tuple(ft.PROVIDED_FUNNELS), "equity": tuple(k for k in ft.PROVIDED_FUNNELS if k != "flush"),
           "commodity": ("trend",), "forex": ("trend",)}


def sets_part(db, market: str) -> dict:
    """Every Set used by the funnels offered in this market, each checked on its own on the whole pool now (not only
    on the assets that passed the stages above it): how often does the Set say Yes, No or Unknown by itself?"""
    store = fr.SupabaseStore(db)
    universe = store.universe(market)
    evaluate = fr.default_evaluate(db)
    now = pd.Timestamp.now(tz="UTC")
    seen, results = set(), []
    for kind in OFFERED[market]:
        for direction in ("long", "short"):
            f = ft.provided_funnel(kind, direction, market)
            members = fr.pool_members(universe, f.get("pool"))
            for k, stage in enumerate(f["stages"]):
                doc = fr.stage_doc(f, stage)   # settled for the chart and direction, as the live runner does
                key = (json.dumps(doc, sort_keys=True, default=str), stage["timeframe"], len(members))
                if key in seen:
                    continue
                seen.add(key)
                cutoff = fr.close_to_check(evaluate, doc, stage["timeframe"], now, market)
                tally, why = collections.Counter(), collections.Counter()
                ids = list(members)
                for i in range(0, len(ids), fr.CHUNK):
                    part = [(fr.cf_markets.engine(market), c, members[c].get("name") or c) for c in ids[i:i + fr.CHUNK]]
                    try:
                        got = evaluate(doc, part, cutoff)
                    except Exception as exc:
                        got = [{"id": a[1], "answer": "unknown", "reason": f"error: {str(exc)[:120]}"} for a in part]
                    for r in got:
                        a = (r.get("answer") if r.get("answer") in ("yes", "no")
                             else "not_applicable" if str(r.get("reason") or "").startswith("Not applicable") else "unknown")
                        tally[a] += 1
                        if a == "unknown":
                            why[(r.get("reason") or "")[:90]] += 1
                row = {"set": stage["set_body"]["name"], "timeframe": stage["timeframe"], "used_in": f"{kind} {direction} stage {k + 1}",
                       "pool": len(members), **dict(tally), "unknown_why": why.most_common(2)}
                results.append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
    return {"market": market, "checked_at": now.isoformat(), "sets": results}


def main() -> int:
    from supabase import create_client

    db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    import tides_store

    tides_store.configure(db)              # the Tides signals read the daily record too (12 Dec 2026)
    part = (os.environ.get("AUDIT_PART") or "db").strip()
    if part == "probe":       # 24 Dec 2026: can this machine load share, forex and index candles right now?
        import chart_data
        for kind, sym in (("equity", "^GSPC"), ("equity", "AAPL"), ("equity", "MSFT"), ("equity", "EURUSD=X"), ("crypto", "bitcoin")):
            for tf in ("1D", "1h"):
                got = chart_data.load_candles(kind, sym, tf, "1Y" if tf == "1D" else "1M")
                print(json.dumps({"asset": sym, "tf": tf, "candles": len(got["candles"]), "source": got.get("source"),
                                  "error": (got.get("error") or "")[:300]}), flush=True)
        return 0
    out = (db_part(db) if part == "db" else configs_part(db) if part == "configs" else sets_part(db, part.split(":", 1)[1]) if part.startswith("sets:")
           else uses_part(db, part.split(":", 1)[1]) if part.startswith("uses:") else market_part(db, part))
    os.makedirs("audit", exist_ok=True)
    with open(f"audit/funnel_audit_{part.replace(':', '_')}.json", "w") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=str)
    if part in ("db", "configs") or part.startswith("uses:"):
        print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
