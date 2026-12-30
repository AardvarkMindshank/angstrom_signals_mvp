"""🧭 George's new ideas: what the app's own provided funnels let through, scored (docs/design/whole_trade.md, "The ideas row").

Nothing here decides what to buy. The two provided breakout funnels (provided.FUNNELS) are run stage by stage through the
funnels' own engine and shared answer store, so George's list is what a member sees for the same funnel at the same close.
Each asset that passes every stage gets the six questions and the score (service/george.py). Buying only: shorts are for paper. The page shows +20 and above, best first; the rest are counted.

Writes to the private bucket "george": history/<market>/<close>.json (every score kept, never overwritten), then ideas.json,
one block per market with its own close and state: a market that fails keeps its earlier block, dated. Never the public
briefings bucket: Yahoo's prices are not ours to publish. The log prints counts only.

    python george_ideas.py            each market that has a close it hasn't read
    python george_ideas.py --again    both, whatever was read
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import pandas as pd

import trade_case

BUCKET, FILE, VERSION = "george", "ideas.json", 1
MARKETS = ("crypto", "equity")
MIN_SCORE = 20
TRIES = 7                                               # every start of a day, so the later price loads are used too
COINS_FROM = (1, 30)                                    # UTC: the day's coin list starts at 01:15
STYLE = {"Swing": "swing", "Position": "long"}         # a funnel's style → the ticket's and the questions' style
# How "how far along is the move?" is read (whole_trade.md B2): buying a stretched breakout counts against, a dip isn't judged on momentum
TRADE = {"Crypto breakout": "breakout", "Equity breakout": "breakout"}       # the provided funnels George reads
KEY = {"equity": "Stock", "crypto": "Crypto"}


def funnels(market: str) -> list[dict]:
    """The provided funnels George reads in a market, buying side, each as the engine runs it."""
    import funnel_templates as ft
    import provided

    out = []
    for name, style, own, _stages, _note in provided.FUNNELS:
        if own == market and name in TRADE:
            out.append({**ft.provided_funnel(ft._slug(name), "long"), "title": name, "style": STYLE[style], "trade": TRADE[name]})
    return out


def run_funnel(store, evaluate, funnel: dict, members: dict, now) -> dict:
    """One funnel now: {"stages": [{label, close, passed, unknown}], "candidates": [ids]}. The members' own engine: the same
    settled Sets, the same closes, the same stored answers (funnel_runner)."""
    import funnel_runner as fr

    market, alive, stages = funnel["market"], list(members), []
    kind = fr.cf_markets.engine(market)
    for s in funnel["stages"]:
        doc = fr.stage_doc(funnel, s)
        cutoff = fr.close_to_check(evaluate, doc, s["timeframe"], now, market)
        said, failed = {}, 0
        for i in range(0, len(alive), fr.CHUNK):
            for r in fr.shared_evaluate(store, evaluate, doc, [(kind, a, members[a].get("name") or a) for a in alive[i:i + fr.CHUNK]], cutoff):
                said[str(r["id"])] = r.get("answer") or "unknown"
                failed += str(r.get("reason") or "").startswith("Not evaluated")
        passed = [a for a in alive if said.get(a) == "yes"]
        stages.append({"label": s["label"], "set": (s.get("set_source") or {}).get("provided"), "close": cutoff.isoformat(), "checked": len(alive),
                       "passed": len(passed), "unknown": sum(said.get(a) not in ("yes", "no") for a in alive), "failed": failed})
        alive = passed
    return {"stages": stages, "candidates": alive}


def judge(db, market: str, members: dict, found: dict, loader) -> list[dict]:
    """The candidates with their case. found: {funnel title: (funnel, ids)}. An asset several funnels let through is one idea,
    scored for each kind of trade; the best score is the one shown, with that funnel's style."""
    from service import george

    who: dict = {}
    for title, (f, ids) in found.items():
        for a in ids:
            who.setdefault(a, []).append((title, f))
    out = []
    for a, fs in who.items():
        m, key, best = members[a], f"{KEY[market]}|{a}", None
        for title, f in fs:
            try:
                got = george.case(db, key, "long", f["style"], f["trade"], loader)
            except Exception as exc:
                print(f"George ideas: a case failed ({type(exc).__name__})")
                continue
            score = (got["case"] or {}).get("score")
            if best is None or (score is not None and (best[0] is None or score > best[0])):
                best = (score, title, f, got)
        base = {"id": a, "key": key, "name": m.get("name") or a, "symbol": str(m.get("symbol") or a).upper(), "market": market, "side": "long",
                "funnels": [t for t, _f in fs]}
        if best is None:
            out.append({**base, "funnel": fs[0][0], "style": fs[0][1]["style"], "case": None})
            continue
        _score, title, f, got = best
        out.append({**base, "funnel": title, "style": f["style"], "stages": [s["label"] for s in f["stages"]], "case": got["case"],
                    "market_name": got["market"], "pictures": got["pictures"], "at": got["at"]})
    return out


def loader_of():
    """Candles for the six questions: equities from the night's saved file (daily and weekly), so nothing is downloaded again."""
    import chart_data
    import funnel_runner as fr
    from scoring import calculate_indicators
    from signal_library.context import RANGE_FOR, default_candle_loader

    def load(kind, asset_id, timeframe):
        if kind != "equity" or timeframe not in fr.SAVED_SIZES or fr.SAVED is None:
            return default_candle_loader(kind, asset_id, timeframe)
        got = chart_data.load_candles(kind, asset_id, timeframe, RANGE_FOR[timeframe], fetch=fr.SAVED.fetch)
        if got.get("error"):
            return got
        c = got["candles"]
        frame = calculate_indicators(c[["open", "high", "low", "close", "volume"]])
        frame["forming"] = c["forming"]
        return {**got, "frame": frame}
    return load


def newest(market: str, evaluate, now) -> str:
    """The newest close any of the market's funnels reads: a market is run again only when there is a new one."""
    import funnel_runner as fr

    return max(fr.close_to_check(evaluate, fr.stage_doc(f, s), s["timeframe"], now, market) for f in funnels(market) for s in f["stages"]).isoformat()


def run_market(db, store, evaluate, market: str, now: datetime) -> dict:
    at = pd.Timestamp(now)
    members = store.universe(market)
    if not members:
        raise RuntimeError("the list of assets is empty")
    found, blocks = {}, []
    for f in funnels(market):
        got = run_funnel(store, evaluate, f, members, at)
        found[f["title"]] = (f, got["candidates"])
        blocks.append({"name": f["title"], "style": f["style"], "stages": got["stages"], "candidates": len(got["candidates"])})
    ideas = judge(db, market, members, found, loader_of())
    score = lambda x: ((x.get("case") or {}).get("score"))                 # noqa: E731
    ideas.sort(key=lambda x: (score(x) is None, -(score(x) or 0), members[x["id"]].get("rank") or 10**6))
    counts = {"pool": len(members), "ideas": len(ideas), "shown": sum((score(x) or -999) >= MIN_SCORE for x in ideas), "no_score": sum(score(x) is None for x in ideas),
              "unknown": sum(s["unknown"] for b in blocks for s in b["stages"]), "checked": sum(s["checked"] for b in blocks for s in b["stages"]),
              "faults": sum(bool((x.get("case") or {"faults": 1}).get("faults")) for x in ideas)}
    counts["failed"] = sum(s["failed"] for b in blocks for s in b["stages"])
    # the pictures only for what the page can show: the rest are counted, and kept in the history without them
    for x in ideas:
        if (score(x) or -999) < MIN_SCORE:
            x.pop("pictures", None)
    return {"market": market, "status": "partial" if counts["failed"] or counts["faults"] else "ok", "as_of": newest(market, evaluate, at), "made_at": now.isoformat(), "counts": counts, "funnels": blocks, "ideas": ideas}


# ---- the private file
def bucket(db) -> None:
    try:
        got = db.storage.get_bucket(BUCKET)
    except Exception:
        db.storage.create_bucket(BUCKET, options={"public": False})
        return
    if getattr(got, "public", True):
        raise RuntimeError("the george bucket is public")


def read(db) -> dict:
    try:
        return json.loads(db.storage.from_(BUCKET).download(FILE))
    except Exception as exc:
        if "not found" in str(exc).lower() or "404" in str(exc):
            return {"v": VERSION, "markets": {}}
        raise


def put(db, path: str, data: dict, once: bool = False) -> None:
    body = json.dumps(data, default=str, allow_nan=False).encode()
    try:
        db.storage.from_(BUCKET).upload(path, body, {"content-type": "application/json", "cache-control": "0", "upsert": "false" if once else "true"})
    except Exception as exc:
        if not (once and ("exists" in str(exc).lower() or "duplicate" in str(exc).lower() or "409" in str(exc))):
            raise


def main(argv: list[str]) -> int:
    from supabase import create_client

    import earnings_dates
    import funnel_runner as fr
    import tides_store

    db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    earnings_dates.LIVE = True
    tides_store.configure(db)
    bucket(db)
    doc = read(db)                                      # unreadable for any reason but "not there yet" stops the job
    now, failed = datetime.now(timezone.utc), 0
    store, evaluate = fr.SupabaseStore(db), fr.default_evaluate(db)
    for market in MARKETS:
        old = doc["markets"].get(market) or {}
        try:
            if old.get("status") == "ok" and old.get("as_of") == newest(market, evaluate, pd.Timestamp(now)) and "--again" not in argv:
                print(f"George ideas · {market}: {old['as_of']} is complete")
                continue
            if market == "crypto" and (now.hour, now.minute) < COINS_FROM and "--again" not in argv:
                print("George ideas · crypto: waits for the day's coin list")
                continue
            new = run_market(db, store, evaluate, market, now)
            # something couldn't be read: shown as it is, and tried again at the next start, up to TRIES times for one close
            new["tries"] = (old.get("tries") or 0) + 1 if old.get("as_of") == new["as_of"] else 1
            if new["status"] == "partial" and new["tries"] >= TRIES:
                new["status"] = "ok"
            stamp = pd.Timestamp(new["as_of"]).strftime("%Y-%m-%d_%H%M") + (f"-{now:%H%M}" if "--again" in argv else "")
            part = "" if new["status"] == "ok" else f"-part{new['tries']}"          # an incomplete run is kept too, under its own name
            put(db, f"history/{market}/{stamp}{part}.json", {"code": fr._code_id(), "score_version": trade_case.VERSION, "v": VERSION, **new,
                                                       "ideas": [{k: v for k, v in x.items() if k != "pictures"} for x in new["ideas"]]}, once=True)
            doc["markets"][market] = new
            print(f"George ideas · {market}: close {new['as_of']}, {json.dumps(new['counts'])}, " + ", ".join(f"{b['name']} " + ">".join(str(s["passed"]) for s in b["stages"]) for b in new["funnels"]))
        except Exception as exc:
            failed += 1
            doc["markets"][market] = {**old, "market": market, "status": "failed", "checked_at": now.isoformat()}
            print(f"George ideas · {market}: FAILED {type(exc).__name__}")
        put(db, FILE, {**doc, "v": VERSION})
    return 1 if failed else 0


if __name__ == "__main__":
    import db_meter

    db_meter.install()
    try:
        raise SystemExit(main(sys.argv[1:]))
    finally:
        db_meter.report("george ideas")
