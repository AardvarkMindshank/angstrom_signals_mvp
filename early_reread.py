"""🌊 Early re-reads (4 Dec 2026, agreed with Angus).

Each asset's and each market's sentiment is a balanced reading made every 12 hours (shared_refresh.py), each on its own
clock. When Ripples (the news wire, news_wire.py) sees something big break about one of them, that one is read again
straight away instead of waiting, and its 12-hour clock starts again from there. Ripples doesn't feed the score itself
(live coverage fades in hours, so a score built on it would yo-yo); it only decides when a fresh, balanced reading is
due. The reading is the usual one: the searched headlines, plus the stories that set it off, each marked with how many
outlets carry it. Members see nothing new: just a reading that is up to date when big news breaks.

It works on events, not single headlines: outlets word one event differently ("Bitcoin plunges to a two-year low",
"Bitcoin hits 2-year low"), so Ripples may hold it as several stories; the AI's tag puts them in one thread, and the
outlets are counted across the thread. An event sets off a re-read when it has escalated fast (Angus, 4 Dec 2026: news
that hasn't spread to many outlets within 6 hours of its first report probably isn't that important):
- its first report was within the last FRESH_HOURS, and by now it is carried by at least
- ASSET_OUTLETS outlets, for each watched asset it is about;
- MARKET_OUTLETS for the crypto or stock market when it is crypto or stocks news, or MACRO_OUTLETS when it is macro
  news (the Fed, rates, a war...), which counts for both markets.
And the limits allow it: at most MAX_PER_DAY early re-reads for one asset or market a day, at least GAP_MINUTES after
its last reading of any kind, never twice for the same event, and at most PER_ROUND in one round (the rest wait for
the next round, ten minutes later).

Every early re-read goes in a log (app_settings "reread_log", Admin → Bulletins), so the bar can be tuned. Prints counts
only.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

FRESH_HOURS = 6
ASSET_OUTLETS = 6
MARKET_OUTLETS = 10
MACRO_OUTLETS = 12
MAX_PER_DAY = 2
GAP_MINUTES = 60
PER_ROUND = 3
LOG_KEY, LOG_KEEP = "reread_log", 80
STORIES_EACH = 2                       # the biggest stories that go into one re-read


def _rows(query) -> list[dict]:
    try:
        return query.execute().data or []
    except Exception:
        return []


def _ts(text) -> float | None:
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def load_log(db) -> list[dict]:
    rows = _rows(db.table("app_settings").select("value").eq("key", LOG_KEY).limit(1))
    value = rows[0].get("value") if rows else None
    return value.get("rereads", []) if isinstance(value, dict) else []


def save_log(db, rereads: list[dict], now: datetime) -> None:
    try:
        db.table("app_settings").upsert({"key": LOG_KEY, "value": {"rereads": rereads[-LOG_KEEP:]},
                                         "updated_at": now.isoformat()}).execute()
    except Exception:
        pass


def _first(s: dict) -> float | None:
    return _ts(s.get("published_at")) or _ts(s.get("first_seen"))


def events(stories: list[dict]) -> list[dict]:
    """The stories grouped into events by the AI's thread (a story without one is an event of its own):
    [{key, stories (most outlets first), outlets, first, rail, assets}]."""
    groups: dict[str, list[dict]] = {}
    for s in stories:
        thread = str(s.get("thread") or "").strip().lower()
        groups.setdefault(f"t:{thread}" if thread else f"s:{s.get('id')}", []).append(s)
    out = []
    for key, sts in groups.items():
        sts = sorted(sts, key=lambda s: -int(s.get("outlets") or 0))
        names = {str(x.get("source") or "").strip().lower() for s in sts for x in (s.get("sources") or [])
                 if isinstance(x, dict) and x.get("source")}
        # distinct outlets across the event; a story's own count goes on past the outlets it lists
        outlets = max(len(names), max(int(s.get("outlets") or 0) for s in sts))
        firsts = [f for f in (_first(s) for s in sts) if f]
        rails = {str(s.get("rail") or "") for s in sts}
        rail = "macro" if "macro" in rails else "crypto" if "crypto" in rails else "stocks" if "stocks" in rails else ""
        assets = list(dict.fromkeys(str(a).upper() for s in sts for a in (s.get("assets") or [])))
        out.append({"key": key, "stories": sts, "outlets": outlets, "first": min(firsts) if firsts else None,
                    "rail": rail, "assets": assets})
    return out


def targets_for(event: dict, symbols: dict[str, tuple]) -> list[tuple]:
    """What one event could set off: [("market", "crypto"|"stock") or ("asset", kind, asset_id)], before limits."""
    n = int(event.get("outlets") or 0)
    rail = event.get("rail") or ""
    out = []
    if rail == "macro" and n >= MACRO_OUTLETS:
        out += [("market", "crypto"), ("market", "stock")]
    elif rail == "crypto" and n >= MARKET_OUTLETS:
        out.append(("market", "crypto"))
    elif rail == "stocks" and n >= MARKET_OUTLETS:
        out.append(("market", "stock"))
    if n >= ASSET_OUTLETS:
        for sym in event.get("assets") or []:
            hit = symbols.get(str(sym).upper())
            if hit:
                out.append(("asset",) + hit)
    return out


def target_name(t: tuple) -> str:
    return f"{t[0]}|{t[1]}" if t[0] == "market" else f"{t[1]}|{t[2]}"


def plan(stories: list[dict], symbols: dict[str, tuple], log: list[dict], read_at: dict[str, float], now: float) -> list[dict]:
    """The re-reads due this round: [{target, event, stories, reach}], the widest events first, within the limits."""
    evs = [e for e in events(stories) if e["first"] is not None and e["first"] >= now - FRESH_HOURS * 3600]
    evs.sort(key=lambda e: -e["outlets"])
    best: dict[tuple, list] = {}
    for e in evs:
        for t in targets_for(e, symbols):
            best.setdefault(t, []).append(e)
    due = []
    for t, es in best.items():
        name = target_name(t)
        mine = [r for r in log if r.get("target") == name]
        done_events = {k for r in mine for k in r.get("events") or []}
        done_ids = {i for r in mine for i in r.get("stories") or []}
        es = [e for e in es if e["key"] not in done_events and not any(s.get("id") in done_ids for s in e["stories"])]
        if not es:
            continue
        if sum(1 for r in mine if (_ts(r.get("at")) or 0) >= now - 86400) >= MAX_PER_DAY:
            continue
        last = read_at.get(name)
        if last is not None and now - last < GAP_MINUTES * 60:
            continue
        e = es[0]
        due.append({"target": t, "event": e["key"], "stories": e["stories"][:STORIES_EACH], "reach": e["outlets"]})
    due.sort(key=lambda d: -d["reach"])
    return due[:PER_ROUND]


def _story_rows(stories: list[dict], reach: int | None = None) -> list[dict]:
    """The stories in the headline shape the sentiment reading takes; the first carries the whole event's reach."""
    from email.utils import format_datetime

    out = []
    for i, s in enumerate(stories):
        when = _ts(s.get("published_at")) or _ts(s.get("first_seen"))
        stamp = datetime.fromtimestamp(when, timezone.utc) if when else None
        out.append({"title": s.get("title"), "source": s.get("source"), "link": s.get("link"),
                    "outlets": max(int(s.get("outlets") or 0), int(reach or 0)) if i == 0 else s.get("outlets"),
                    "published": format_datetime(stamp) if stamp else "", "published_at": stamp.isoformat() if stamp else None})
    return out


def run(db, catalog: dict, minute: int | None = None, now: datetime | None = None, reread=None) -> str:
    """Once every 10 minutes, right after the news wire. catalog: {(kind, asset_id): name}, the watched assets.
    reread(target, stories) -> bool does the reading (the real one unless a test passes its own)."""
    if minute is not None and minute % 10 >= 5:
        return "not this round"
    now_dt = now or datetime.now(timezone.utc)
    now_ts = now_dt.timestamp()
    # twice the window, so an event's older stories are seen too and its first report is the real first
    stories = _rows(db.table("news_stories").select("id,title,link,source,first_seen,published_at,outlets,rail,assets,thread,sources")
                    .gte("first_seen", (now_dt - timedelta(hours=2 * FRESH_HOURS)).isoformat()).gte("outlets", 2)
                    .order("outlets", desc=True).limit(400))
    if not stories:
        return "0 stories"
    symbols: dict[str, tuple] = {}
    if catalog:
        from data_fetchers import crypto_ticker

        for kind, asset_id in catalog:
            try:
                sym = crypto_ticker(asset_id) if kind == "Crypto" else asset_id
            except Exception:
                sym = None
            if sym:
                symbols[str(sym).upper()] = (kind, asset_id)
    read_at = last_readings(db, catalog, symbols)
    log = load_log(db)
    due = plan(stories, symbols, log, read_at, now_ts)
    if not due:
        return f"{len(stories)} stories, 0 re-reads due"
    reread = reread or (lambda t, rows: do_reread(db, catalog, t, rows))
    done = 0
    for d in due:
        t = d["target"]
        try:
            ok = bool(reread(t, _story_rows(d["stories"], d["reach"])))
        except Exception as exc:
            print(f"Early re-read failed: {type(exc).__name__}")
            ok = False
        log.append({"target": target_name(t), "name": catalog.get(t[1:], "") if t[0] == "asset" else
                    ("Crypto market" if t[1] == "crypto" else "Stock market"),
                    "events": [d["event"]], "stories": [s.get("id") for s in d["stories"]], "titles": [str(s.get("title") or "")[:140] for s in d["stories"]],
                    "outlets": d["reach"], "ok": ok, "at": now_dt.isoformat()})
        done += ok
    save_log(db, log, now_dt)
    return f"{len(stories)} stories, {done} of {len(due)} re-reads done"


def last_readings(db, catalog: dict, symbols: dict) -> dict[str, float]:
    """When each market and watched asset was last read (any reading), by target name."""
    from market_store import asset_market_key, load_market_columns, load_market_moods, row_timestamp

    out: dict[str, float] = {}
    try:
        moods = load_market_moods(db) or {}
        for key in ("crypto", "stock"):
            ts = row_timestamp(moods.get(key), "sentiment_updated_at")
            if ts is not None:
                out[f"market|{key}"] = ts
    except Exception:
        pass
    pairs = list(symbols.values())
    try:
        rows = load_market_columns(db, [asset_market_key(k, a) for k, a in pairs], "sentiment_updated_at")
        for k, a in pairs:
            ts = row_timestamp(rows.get(asset_market_key(k, a)), "sentiment_updated_at")
            if ts is not None:
                out[f"{k}|{a}"] = ts
    except Exception:
        pass
    return out


def do_reread(db, catalog: dict, target: tuple, stories: list[dict]) -> bool:
    """The usual balanced reading, now, with the stories that set it off. Its 12-hour clock restarts from here."""
    import shared_refresh as sr
    from market_store import asset_market_key, load_market_columns, load_market_moods
    from sentiment import MOOD_SPECS, sentiment_ready

    try:
        import ai_providers
        import sentiment as _sentiment

        _sentiment.set_provider(ai_providers.app_choice(db, "sentiment"))
    except Exception:
        pass
    if not sentiment_ready():
        return False
    if target[0] == "market":
        spec = MOOD_SPECS[target[1]]
        row = (load_market_moods(db) or {}).get(target[1])
        return bool(sr._save_mood(db, spec, previous=sr._previous_report(row), stories=stories))
    _, kind, asset_id = target
    key = asset_market_key(kind, asset_id)
    previous = load_market_columns(db, [key], "sentiment_report, sentiment_updated_at").get(key)
    return bool(sr._save_asset_sentiment(db, kind, asset_id, str(catalog.get((kind, asset_id)) or asset_id),
                                         previous=sr._previous_report(previous), stories=stories))

