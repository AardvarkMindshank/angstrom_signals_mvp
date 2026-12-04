"""🌊 Early re-reads (4 Dec 2026, agreed with Angus).

Each asset's and each market's sentiment is a balanced reading made every 12 hours (shared_refresh.py), each on its own
clock. When Ripples (the news wire, news_wire.py) sees something big break about one of them, that one is read again
straight away instead of waiting, and its 12-hour clock starts again from there. Ripples doesn't feed the score itself
(live coverage fades in hours, so a score built on it would yo-yo); it only decides when a fresh, balanced reading is
due. The reading is the usual one: the searched headlines, plus the stories that set it off, each marked with how many
outlets carry it. Members see nothing new: just a reading that is up to date when big news breaks.

A story sets off a re-read when it is fresh and has spread fast:
- an asset (one on someone's watchlist): a story about it first seen in the last FRESH_HOURS, already carried by at
  least ASSET_OUTLETS outlets;
- the crypto or stock market: a story on that rail (crypto or stocks) with at least MARKET_OUTLETS, or a macro story
  (the Fed, rates, a war...) with at least MACRO_OUTLETS, which counts for both markets.
And the limits allow it: at most MAX_PER_DAY early re-reads for one asset or market a day, at least GAP_MINUTES after
its last reading of any kind, never twice for the same story, and at most PER_ROUND in one round (the rest wait for
the next round, ten minutes later).

Every early re-read goes in a log (app_settings "reread_log", Admin → Bulletins), so the bar can be tuned. Prints counts
only.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

FRESH_HOURS = 2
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


def targets_for(story: dict, symbols: dict[str, tuple]) -> list[tuple]:
    """What one story could set off: [("market", "crypto"|"stock") or ("asset", kind, asset_id)], before limits."""
    n = int(story.get("outlets") or 0)
    rail = str(story.get("rail") or "")
    out = []
    if rail == "macro" and n >= MACRO_OUTLETS:
        out += [("market", "crypto"), ("market", "stock")]
    elif rail == "crypto" and n >= MARKET_OUTLETS:
        out.append(("market", "crypto"))
    elif rail == "stocks" and n >= MARKET_OUTLETS:
        out.append(("market", "stock"))
    if n >= ASSET_OUTLETS:
        for sym in story.get("assets") or []:
            hit = symbols.get(str(sym).upper())
            if hit:
                out.append(("asset",) + hit)
    return out


def target_name(t: tuple) -> str:
    return f"{t[0]}|{t[1]}" if t[0] == "market" else f"{t[1]}|{t[2]}"


def plan(stories: list[dict], symbols: dict[str, tuple], log: list[dict], read_at: dict[str, float], now: float) -> list[dict]:
    """The re-reads due this round: [{target, stories}], biggest stories first, within the limits."""
    fresh = [s for s in stories if (_ts(s.get("first_seen")) or 0) >= now - FRESH_HOURS * 3600]
    fresh.sort(key=lambda s: -int(s.get("outlets") or 0))
    by_target: dict[tuple, list[dict]] = {}
    for st in fresh:
        for t in targets_for(st, symbols):
            by_target.setdefault(t, []).append(st)
    due = []
    for t, sts in by_target.items():
        name = target_name(t)
        mine = [r for r in log if r.get("target") == name]
        done_ids = {i for r in mine for i in r.get("stories") or []}
        sts = [s for s in sts if s.get("id") not in done_ids]
        if not sts:
            continue
        if sum(1 for r in mine if (_ts(r.get("at")) or 0) >= now - 86400) >= MAX_PER_DAY:
            continue
        last = read_at.get(name)
        if last is not None and now - last < GAP_MINUTES * 60:
            continue
        due.append({"target": t, "stories": sts[:STORIES_EACH], "reach": int(sts[0].get("outlets") or 0)})
    due.sort(key=lambda d: -d["reach"])
    return due[:PER_ROUND]


def _story_rows(stories: list[dict]) -> list[dict]:
    """The stories in the headline shape the sentiment reading takes."""
    from email.utils import format_datetime

    out = []
    for s in stories:
        when = _ts(s.get("published_at")) or _ts(s.get("first_seen"))
        stamp = datetime.fromtimestamp(when, timezone.utc) if when else None
        out.append({"title": s.get("title"), "source": s.get("source"), "link": s.get("link"), "outlets": s.get("outlets"),
                    "published": format_datetime(stamp) if stamp else "", "published_at": stamp.isoformat() if stamp else None})
    return out


def run(db, catalog: dict, minute: int | None = None, now: datetime | None = None, reread=None) -> str:
    """Once every 10 minutes, right after the news wire. catalog: {(kind, asset_id): name}, the watched assets.
    reread(target, stories) -> bool does the reading (the real one unless a test passes its own)."""
    if minute is not None and minute % 10 >= 5:
        return "not this round"
    now_dt = now or datetime.now(timezone.utc)
    now_ts = now_dt.timestamp()
    stories = _rows(db.table("news_stories").select("id,title,link,source,first_seen,published_at,outlets,rail,assets")
                    .gte("first_seen", (now_dt - timedelta(hours=FRESH_HOURS)).isoformat()).gte("outlets", ASSET_OUTLETS)
                    .order("outlets", desc=True).limit(40))
    if not stories:
        return "0 big stories"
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
        return f"{len(stories)} big stories, 0 re-reads due"
    reread = reread or (lambda t, rows: do_reread(db, catalog, t, rows))
    done = 0
    for d in due:
        t = d["target"]
        try:
            ok = bool(reread(t, _story_rows(d["stories"])))
        except Exception as exc:
            print(f"Early re-read failed: {type(exc).__name__}")
            ok = False
        log.append({"target": target_name(t), "name": catalog.get(t[1:], "") if t[0] == "asset" else
                    ("Crypto market" if t[1] == "crypto" else "Stock market"),
                    "stories": [s.get("id") for s in d["stories"]], "titles": [str(s.get("title") or "")[:140] for s in d["stories"]],
                    "outlets": d["reach"], "ok": ok, "at": now_dt.isoformat()})
        done += ok
    save_log(db, log, now_dt)
    return f"{len(stories)} big stories, {done} of {len(due)} re-reads done"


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

