"""🚦 The freshness gate (backend audit, 2 Dec 2026, agreed with Angus): before the Morning Outlook or the daily video
is published, check that what it tells is this morning's: the Market sentiment rewritten within two hours, the Tides
made after the last US close, and the index funds' closes in for the last finished US session. A failure is fixed by
refreshing and checking once more; what still fails is published anyway (his choice) with a note emailed to him of
what happened.

  problems(db, facts, now) -> ["Crypto market sentiment is 11 hours old", ...]
  gather(db, now)          -> refresh the Tides and the Market sentiment when stale (once, shared by everything after)
  tell(subject, lines)     -> the short email to the owner (the address the posting pack goes to)
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone

SENTIMENT_MAX_HOURS = 2.0
CLOSES_WAIT_MINUTES = 60          # how long after an edition's time the Outlook waits for late US closes


def _mood_ages(db) -> dict:
    """{"crypto": hours, "stock": hours} since each Market sentiment card was rewritten (None: never)."""
    import market_store
    import sentiment

    rows = market_store.load_market_moods(db) or {}
    out = {}
    for spec in sentiment.MACRO_MOODS:
        at = market_store.row_timestamp(rows.get(spec["key"]), "sentiment_updated_at")
        out[spec["label"]] = None if at is None else (time.time() - at) / 3600
    return out


def _tides_made(db) -> datetime | None:
    rows = (db.table("tides_snapshots").select("computed_at").order("computed_at", desc=True).limit(1)
            .execute().data or [])
    return datetime.fromisoformat(str(rows[0]["computed_at"]).replace("Z", "+00:00")) if rows else None


def stale_inputs(db, now: datetime | None = None) -> list[str]:
    """The shared inputs that aren't this morning's: Market sentiment and the Tides."""
    import tides

    now = now or datetime.now(timezone.utc)
    out = []
    try:
        for label, age in _mood_ages(db).items():
            if age is None:
                out.append(f"{label} market sentiment has never been written")
            elif age > SENTIMENT_MAX_HOURS:
                out.append(f"{label} market sentiment is {age:.0f} hours old")
    except Exception as exc:
        out.append(f"Market sentiment couldn't be checked ({type(exc).__name__})")
    try:
        made = _tides_made(db)
        if made is None or made < tides.last_close(now):
            out.append("The Tides are from before the last US close")
    except Exception as exc:
        out.append(f"The Tides couldn't be checked ({type(exc).__name__})")
    return out


def missing_closes(facts: dict, now: datetime | None = None) -> list[str]:
    """Index funds whose last session in the facts is older than the last finished US session."""
    import price_health

    now = now or datetime.now(timezone.utc)
    want = price_health.last_finished("Stock", now).isoformat()
    out = []
    for m in facts.get("key_markets") or []:
        day = m.get("session_day")
        if "session_day" in m and (not day or str(day)[:10] < want):
            out.append(f"{m.get('name')}: closes only to {str(day)[:10] or 'unknown'}, not yet {want}")
    return out


def problems(db, facts: dict | None = None, now: datetime | None = None) -> list[str]:
    return stale_inputs(db, now) + (missing_closes(facts, now) + day_old_coins(facts) + old_markets(facts, now)
                                      if facts else [])


def old_markets(facts: dict, now: datetime | None = None) -> list[str]:
    """Dollar, gold, oil and the fear index whose last value is over a session behind (Tides carries one forward)."""
    import price_health

    want = price_health.last_finished("Stock", now or datetime.now(timezone.utc))
    out = []
    for m in facts.get("key_markets") or []:
        day = str(m.get("last_day") or "")[:10]
        if day and (want - datetime.fromisoformat(day).date()).days > 4:
            out.append(f"{m.get('name')}: last value {day}")
    return out


def day_old_coins(facts: dict) -> list[str]:
    """Coins told by their last full day because the last 24 hours couldn't be read (27 Dec 2026: it went unseen for two
    weeks)."""
    old = [c["name"] for c in facts.get("cryptos") or [] if c.get("change_1d") is not None and not c.get("as_of")]
    return [f"{', '.join(old)}: the last full day is told, not the last 24 hours"] if old else []


def gather(db, now: datetime | None = None, sentiment_hours: float = 1.0) -> None:
    """Step 1 of the pipeline: the Tides after the last close and the Market sentiment rewritten when older than
    `sentiment_hours`. Each at most once; everything after reuses them."""
    try:
        import tides

        tides.refresh_since_close(db, now)
    except Exception as exc:
        print(f"Tides refresh skipped: {type(exc).__name__}")
    try:
        import shared_refresh

        shared_refresh.refresh_market_moods(db, max_age_hours=sentiment_hours)
    except Exception as exc:
        print(f"Market sentiment refresh skipped: {type(exc).__name__}")


def tell(subject: str, lines: list[str], button: tuple[str, str] | None = None, tone: str = "info") -> str:
    """A short email to the owner (SOCIAL_PACK_TO / BULLETIN_TO, the address the morning pack goes to)."""
    to = (os.getenv("BULLETIN_TO") or os.getenv("SOCIAL_PACK_TO") or "").strip()
    if not (to and os.getenv("RESEND_API_KEY")):
        print(f"(not emailed, no address) {subject}: {' / '.join(lines)}")
        return "skipped (no address)"
    try:
        import beta_worker
        from email_brand import render_email

        page, plain = render_email(subject, lines, button=button, tone=tone)
        ok = beta_worker._send_resend(to, subject, page, plain)
        return "sent" if ok else "failed"
    except Exception as exc:
        print(f"Email to the owner failed: {type(exc).__name__}: {str(exc)[:160]}")
        return "failed"


# ------------------------------------------------------------------------------------------------ the standing watch
# 🚦 11 Dec 2026 (Angus: "a freshness check across everything, to make everything as live as possible"). Every 15
# minutes the background worker checks each kind of shared data against how old it may be. What is stale is refreshed
# at once where a refresh exists (the Tides, the Market sentiment); what is still stale is kept in app_settings
# "freshness_watch", shown in Admin › System and read by the daily admin check (admin_watch.py), which fixes the cause
# in the code. Nobody is emailed. Market data and counts only.

PRICE_MAX_MIN = 15          # prices and the readings worked out from them (refreshed every 5 minutes)
NEWS_MAX_MIN = 30           # the news wire (every 10 minutes)
MOOD_MAX_HOURS = 13         # Market sentiment (a 12-hour clock)
OVERVIEW_MAX_MIN = 75       # the markets strip (hourly)
WATCH_KEY = "freshness_watch"


def _ts(v) -> float | None:
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def watch_problems(db, now: datetime | None = None, kept=None) -> list[str]:
    """Each stale kind of data as one plain line (empty: everything is fresh). kept: the asset keys the worker priced
    on this pass (run_alerts.py). 11 Dec 2026: rows saved in the last week by anything (a member opening a chart, an
    asset since taken off every watchlist or funnel) were counted as kept fresh, so assets the worker no longer prices
    by design were listed as stale for a week (a stock at 9,200 minutes). Only the worker's own assets are checked now."""
    now = now or datetime.now(timezone.utc)
    t, out = now.timestamp(), []
    try:      # prices: rows refreshed in the last week (the ones being kept fresh) that have now fallen behind
        rows = (db.table("asset_market").select("asset_key, prices_updated_at").gte(
            "prices_updated_at", datetime.fromtimestamp(t - 7 * 86400, timezone.utc).isoformat()).limit(5000).execute().data or [])
        if kept is not None:
            kept = set(kept)
            rows = [r for r in rows if r.get("asset_key") in kept]
        late = sorted((r["asset_key"], (t - (_ts(r.get("prices_updated_at")) or t)) / 60) for r in rows)
        late = [(k, m) for k, m in late if m > PRICE_MAX_MIN]
        if late:
            out.append(f"Prices: {len(late)} of {len(rows)} assets older than {PRICE_MAX_MIN} minutes ("
                       + ", ".join(f"{k} {m:.0f} min" for k, m in late[:8]) + ")")
    except Exception as exc:
        out.append(f"Prices couldn't be checked ({type(exc).__name__})")
    try:
        rows = db.table("news_stories").select("first_seen").order("first_seen", desc=True).limit(1).execute().data or []
        age = (t - (_ts(rows[0]["first_seen"]) or 0)) / 60 if rows else None
        if age is None or age > NEWS_MAX_MIN:
            out.append(f"News: the newest story is {'missing' if age is None else f'{age:.0f} minutes old'}")
    except Exception as exc:
        out.append(f"News couldn't be checked ({type(exc).__name__})")
    try:      # each news feed and search (news_wire.record_sources, 28 Dec 2026): one that keeps refusing
        import news_wire

        rows = db.table("app_settings").select("value").eq("key", news_wire.SOURCES_KEY).limit(1).execute().data or []
        out += [f"News: {line}" for line in news_wire.refusing((rows[0].get("value") or {}) if rows else {}, now)]
    except Exception as exc:
        out.append(f"News sources couldn't be checked ({type(exc).__name__})")
    try:
        for label, age in _mood_ages(db).items():
            if age is None or age > MOOD_MAX_HOURS:
                out.append(f"{label} market sentiment is {'missing' if age is None else f'{age:.0f} hours old'}")
    except Exception as exc:
        out.append(f"Market sentiment couldn't be checked ({type(exc).__name__})")
    try:
        import tides

        made = _tides_made(db)
        if made is None or made < tides.last_close(now):
            out.append("Tides: from before the last US close")
    except Exception as exc:
        out.append(f"Tides couldn't be checked ({type(exc).__name__})")
    try:
        import market_overview as mo

        saved = mo.load_overview(db) or {}
        age = (t - float(saved.get("fetched_at") or 0)) / 60
        if age > OVERVIEW_MAX_MIN:
            out.append(f"Markets strip: {age:.0f} minutes old")
    except Exception as exc:
        out.append(f"Markets strip couldn't be checked ({type(exc).__name__})")
    return out


def watch(db, minute: int | None = None, now: datetime | None = None, kept=None) -> str:
    """The worker's step (every 15 minutes): check, refresh what can be refreshed, check again, keep the result."""
    if minute is not None and minute % 15 >= 5:
        return "not this time"
    now = now or datetime.now(timezone.utc)
    first = watch_problems(db, now, kept)
    if any(p.startswith(("Tides", "Crypto market", "Stock market")) or "market sentiment" in p for p in first):
        gather(db, now, sentiment_hours=MOOD_MAX_HOURS)
        first = watch_problems(db, now, kept)
    try:
        db.table("app_settings").upsert({"key": WATCH_KEY, "value": {"at": now.isoformat(), "problems": first},
                                         "updated_at": now.isoformat()}).execute()
    except Exception:
        pass
    return "all fresh" if not first else f"{len(first)} stale: " + " | ".join(first)[:400]
