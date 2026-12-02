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
    return stale_inputs(db, now) + (missing_closes(facts, now) if facts else [])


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
