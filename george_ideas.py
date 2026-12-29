"""🧭 George's new ideas: the find funnels run after each daily close (docs/design/whole_trade.md, "The ideas row").

Two funnels, buying only, the two meant for real money:
  Equity breakout (long-term): S&P 500 → strongest tenth over 12 months → fresh breakout → no earnings due
  Crypto breakout (swing):     100 largest coins → strongest fifth over 3 weeks → fresh breakout
"Fresh breakout" and "No earnings due" are the provided Sets (pv:C2, pv:E1), run by the funnels' own engine. An idea keeps
the rank it had at its breakout close and stays for 3 daily closes (coins) or 10 (equities), unless a close falls back below
the level it broke, the price has already run a daily (coins) or weekly (equities) range past the breakout, or a report is due.
Each one gets the six questions and the score (service/george.py, trade "breakout"); below +20 it is only counted.

Writes to the private bucket "george": history/<market>/<close>.json (every score kept, never overwritten), strength/<market>/<close>.json,
then ideas.json, one block per market with its own close and state: a market that fails or waits keeps its earlier block.
Never the public briefings bucket: Yahoo's prices are not ours to publish. The log prints counts only.

    python george_ideas.py            both markets, whichever has a new close
    python george_ideas.py --again    even when tonight's is complete
"""
from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pandas as pd

import strength
import trade_case

BUCKET, FILE, VERSION = "george", "ideas.json", 1
FUNNEL = {"equity": "Equity breakout", "crypto": "Crypto breakout"}
STYLE = {"equity": "long", "crypto": "swing"}
STAYS = {"equity": 10, "crypto": 3}                    # daily closes after the breakout
TOP_COINS = 100
MIN_SCORE = 20
LISTING_DAYS = 90
KEY = {"equity": "Stock", "crypto": "Crypto"}


# ---- the breakout, by the same rule as the Set "Fresh breakout" (the breakout.channel signal's own functions)
def fresh_breaks(frame: pd.DataFrame) -> pd.DataFrame:
    """Per close: broke (a first close above the 52-week or 55-day high after 20 without one), the level it broke, and which."""
    from signal_library.signals_trend import FRESH_GAP, breakout_flags

    out = pd.DataFrame({"broke": False, "level": float("nan"), "kind": ""}, index=frame.index)
    year = breakout_flags(frame, "52w")
    if year["high"].isna().iloc[-1]:                    # listed within the year: its high since listing
        high = frame["high"].expanding().max().shift(1)
        old = pd.Series((frame.index - frame.index[0]).days >= LISTING_DAYS, index=frame.index)
        year = pd.DataFrame({"high": high.where(old), "up": (frame["close"] > high) & old}, index=frame.index)
    for f, kind in ((breakout_flags(frame, 55), "55d"), (year, "52w")):          # the 52-week level wins when both break
        up = f["up"].fillna(False).astype(bool)
        before = up.shift(1, fill_value=False).rolling(FRESH_GAP).sum()
        known = f["high"].notna().rolling(FRESH_GAP + 1).sum() == FRESH_GAP + 1
        hit = up & (before == 0) & known
        out.loc[hit, "broke"], out.loc[hit, "level"], out.loc[hit, "kind"] = True, f["high"][hit], kind
    return out


def day_range(frame: pd.DataFrame, market: str) -> float | None:
    """The distance past the breakout close at which it is too late: one daily range (coins) or one weekly (equities)."""
    if market == "equity":
        from service.trade_ticket import _weekly_atr

        return _weekly_atr(frame)
    import ta_core

    return float(ta_core.atr(frame, 14).iloc[-1])


def live_break(frame: pd.DataFrame, market: str) -> tuple[dict | None, str]:
    """(the newest breakout still worth showing, "") or (None, why it isn't). frame: closed daily candles."""
    got = fresh_breaks(frame).iloc[-STAYS[market] - 1:]
    hits = got.index[got["broke"]]
    if not len(hits):
        return None, "none"
    at = hits[-1]
    level, close, last = float(got.at[at, "level"]), float(frame.at[at, "close"]), float(frame["close"].iloc[-1])
    after = frame["close"].loc[at:].iloc[1:]
    room = day_range(frame.loc[:at], market)
    if (after < level).any():
        return None, "fell_back"
    if room and last > close + room:
        return None, "ran_on"
    return {"day": at.date().isoformat(), "level": level, "close": close, "kind": got.at[at, "kind"], "closes_ago": len(after),
            "stays": STAYS[market], "last": last, "room": room, "_at": at}, ""


# ---- one market
def candles(market: str, ids: list[str], saved) -> dict[str, pd.DataFrame]:
    """Closed daily candles, the way the funnels load them: equities from the night's saved file, coins from Binance."""
    import chart_data

    def one(a):
        try:
            got = chart_data.load_candles(market, a, "1D", "1Y", fetch=saved.fetch) if market == "equity" else chart_data.load_candles("crypto", a, "1D", "1Y")
            c = got["candles"]
            if got.get("error") or c is None or c.empty:
                return a, None
            c = c[~c["forming"].astype(bool)][["open", "high", "low", "close", "volume"]].astype(float)
            c.index = pd.DatetimeIndex(c.index).tz_localize(None).normalize() if c.index.tz is None else c.index.tz_convert("UTC").tz_localize(None).normalize()
            return a, c[~c.index.duplicated(keep="last")]
        except Exception:
            return a, None
    with ThreadPoolExecutor(max_workers=3 if market == "equity" else 8) as pool:
        return {a: f for a, f in pool.map(one, ids) if f is not None and len(f) > 60}


def ask(store, evaluate, key: str, market: str, members: dict, ids: list[str], cutoff) -> dict:
    """{asset: yes, no or unknown} from one provided Set at the newest close."""
    import funnel_runner as fr
    import provided

    doc = fr.stage_doc({"direction": "long", "market": market}, {"set_body": provided.sets()[key], "timeframe": "1D"})
    out = {}
    for i in range(0, len(ids), fr.CHUNK):
        for r in fr.shared_evaluate(store, evaluate, doc, [(market, a, members[a].get("name") or a) for a in ids[i:i + fr.CHUNK]], cutoff):
            out[str(r["id"])] = r.get("answer") or "unknown"
    return out


def find(market: str, members: dict, frames: dict, day: pd.Timestamp, sets) -> dict:
    """The funnel for one market at one close: counts and ideas, without scores. sets(key, ids) → {asset: answer}."""
    order = {a: m.get("rank") for a, m in members.items()}
    frames = {a: f.loc[:day] for a, f in frames.items() if len(f.loc[:day])}
    now = strength.ranking(frames, market, day, order)
    counts = {"pool": len(members), "ranked": now["of"], "missing": len(members) - sum(day in f.index for f in frames.values()), "strong": sum(r["rank"] <= now["cut"] for r in now["rows"].values())}
    ranks, ideas, gone = {day: now}, [], {}
    for a, f in frames.items():
        if day not in f.index:
            continue
        got, why = live_break(f, market)
        if got is None:
            if why != "none":
                gone[a] = why
            continue
        at = got.pop("_at")
        if at not in ranks:
            ranks[at] = strength.ranking(frames, market, at, order)
        r = ranks[at]["rows"].get(a)
        if not r or r["rank"] > ranks[at]["cut"]:
            continue
        ideas.append({"id": a, "breakout": got, "rank": r["rank"], "of": ranks[at]["of"], "change": r["value"]})
    counts["breakouts"] = len(ideas)
    # the provided Set must agree on every breakout of the last three closes: a difference is a fault, never hidden
    recent = [x["id"] for x in ideas if x["breakout"]["closes_ago"] <= 2]
    said = sets("pv:C2", recent) if recent else {}
    counts["set_differs"] = sum(said.get(a) != "yes" for a in recent)
    ideas = [x for x in ideas if x["id"] not in recent or said.get(x["id"]) == "yes"]
    if market == "equity" and ideas:
        said = sets("pv:E1", [x["id"] for x in ideas])
        counts["report_due"] = sum(said.get(x["id"]) == "no" for x in ideas)
        counts["report_unknown"] = sum(said.get(x["id"]) not in ("yes", "no") for x in ideas)
        ideas = [x for x in ideas if said.get(x["id"]) == "yes"]
    return {"counts": counts, "ideas": ideas, "ranking": now}


def judge(db, market: str, members: dict, ideas: list[dict], loader) -> list[dict]:
    from service import george

    out = []
    for x in ideas:
        m = members[x["id"]]
        key = f"{KEY[market]}|{x['id']}"
        base = {**x, "key": key, "name": m.get("name") or x["id"], "symbol": str(m.get("symbol") or x["id"]).upper(), "market": market,
                "funnel": FUNNEL[market], "style": STYLE[market], "side": "long"}
        try:
            got = george.case(db, key, "long", STYLE[market], "breakout", loader)
            out.append({**base, "case": got["case"], "market_name": got["market"], "pictures": got["pictures"], "at": got["at"]})
        except Exception as exc:
            print(f"George ideas: a case failed ({type(exc).__name__})")
            out.append({**base, "case": None})
    return out


def loader_of(saved):
    """Candles for the six questions: equities from the night's file (daily and weekly), so nothing is downloaded again."""
    from scoring import calculate_indicators
    from signal_library.context import default_candle_loader

    def load(kind, asset_id, timeframe):
        if kind != "equity" or timeframe not in ("1D", "1W"):
            return default_candle_loader(kind, asset_id, timeframe)
        import chart_data
        from signal_library.context import RANGE_FOR

        got = chart_data.load_candles(kind, asset_id, timeframe, RANGE_FOR[timeframe], fetch=saved.fetch)
        if got.get("error"):
            return got
        c = got["candles"]
        frame = calculate_indicators(c[["open", "high", "low", "close", "volume"]])
        frame["forming"] = c["forming"]
        return {**got, "frame": frame}
    return load


def run_market(db, store, evaluate, market: str, now: datetime) -> dict:
    """This market's new block. Raises Waiting when its prices aren't all in."""
    import funnel_runner as fr
    import price_health
    import price_store

    day = price_health.last_finished("Crypto" if market == "crypto" else "Stock", now)
    saved = fr.SAVED if market == "equity" else None
    if market == "equity" and not price_store.current(saved.newest(), day):
        raise Waiting(day.isoformat())
    if market == "equity":
        saved.need = day
    members = store.universe(market)
    if market == "crypto":
        members = fr.pool_members(members, {"top": TOP_COINS})
    else:
        members = {a: m for a, m in members.items() if a not in strength.SECOND_CLASS}
    frames, stamp = candles(market, list(members), saved), pd.Timestamp(day)
    have = sum(stamp in f.index for f in frames.values())
    if have < strength.NEED[market] * len(members):
        raise Waiting(f"{day.isoformat()}: {have} of {len(members)}")
    cutoff = fr.latest_close("1D", pd.Timestamp(now), market)
    got = find(market, members, frames, stamp, lambda key, ids: ask(store, evaluate, key, market, members, ids, cutoff))
    ideas = judge(db, market, members, got["ideas"], loader_of(saved))
    score = lambda x: ((x.get("case") or {}).get("score"))                 # noqa: E731
    counts = {**got["counts"], "ideas": len(ideas), "no_score": sum(score(x) is None for x in ideas), "low": sum(score(x) is not None and score(x) < MIN_SCORE for x in ideas),
              "faults": sum(bool((x.get("case") or {"faults": 1}).get("faults")) for x in ideas)}
    ideas.sort(key=lambda x: (score(x) is None, -(score(x) or 0), x["rank"]))
    return {"market": market, "status": "ok", "as_of": day.isoformat(), "made_at": now.isoformat(), "counts": counts, "ideas": ideas, "ranking": got["ranking"]}


class Waiting(Exception):
    """The market's prices for this close aren't all in yet."""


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
    import price_health
    import tides_store

    db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    earnings_dates.LIVE = True
    tides_store.configure(db)
    bucket(db)
    doc = read(db)                                      # unreadable for any reason but "not there yet" stops the job
    now, failed = datetime.now(timezone.utc), 0
    store, evaluate = fr.SupabaseStore(db), fr.default_evaluate(db)
    for market in ("crypto", "equity"):
        old = doc["markets"].get(market) or {}
        want = price_health.last_finished("Crypto" if market == "crypto" else "Stock", now).isoformat()
        if old.get("as_of") == want and old.get("status") == "ok" and "--again" not in argv:
            print(f"George ideas · {market}: {want} is complete")
            continue
        try:
            new = run_market(db, store, evaluate, market, now)
            ranking = new.pop("ranking")
            stamp = {"code": fr._code_id(), "score_version": trade_case.VERSION, "v": VERSION}
            again = f"-{now:%H%M}" if "--again" in argv else ""
            put(db, f"strength/{market}/{new['as_of']}{again}.json", {**stamp, "market": market, "as_of": new["as_of"], **ranking}, once=True)
            put(db, f"history/{market}/{new['as_of']}{again}.json", {**stamp, **new, "ideas": [{k: v for k, v in x.items() if k != "pictures"} for x in new["ideas"]]}, once=True)
            doc["markets"][market] = new
            print(f"George ideas · {market}: close {new['as_of']}, {json.dumps(new['counts'])}")
        except Waiting as exc:
            doc["markets"][market] = {**old, "market": market, "status": "waiting", "want": want, "checked_at": now.isoformat()}
            print(f"George ideas · {market}: waiting for prices ({exc})")
        except Exception as exc:
            failed += 1
            doc["markets"][market] = {**old, "market": market, "status": "failed", "want": want, "checked_at": now.isoformat()}
            print(f"George ideas · {market}: FAILED {type(exc).__name__}: {str(exc)[:160]}")
        put(db, FILE, {"v": VERSION, **doc})
    return 1 if failed else 0


if __name__ == "__main__":
    import db_meter

    db_meter.install()
    try:
        raise SystemExit(main(sys.argv[1:]))
    finally:
        db_meter.report("george ideas")
