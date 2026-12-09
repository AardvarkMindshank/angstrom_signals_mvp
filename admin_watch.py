"""🛡️ What Admin flags, as one plain list for the daily admin check (9 Dec 2026, Angus: "monitor anything flagged in
the admin area and try to resolve it"). Read-only. The repository is public, so this prints market data and counts
only: never a member's name, email, message or feedback text (those stay in Admin).

    python admin_watch.py      # needs SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone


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
        out.append(f"EARNINGS DATES: {st}" if st is not None else "EARNINGS DATES: not read")
    except Exception as exc:
        out.append(f"EARNINGS DATES: not read ({type(exc).__name__})")
    # today's briefings (the daily video and the Morning Outlook)
    try:
        since = (now - timedelta(hours=26)).isoformat()
        rows = db.table("briefings").select("*").gte("created_at", since).limit(20).execute().data or []
        out.append(f"BRIEFINGS in the last 26 hours: {len(rows)}"
                   + (f" ({', '.join(sorted({str(r.get('kind') or r.get('edition') or '?') for r in rows}))})" if rows else " (none: check the daily video)"))
    except Exception as exc:
        out.append(f"BRIEFINGS: not read ({type(exc).__name__})")
    # queues waiting for an admin (counts only)
    out.append(f"WAITING IN ADMIN: feedback submitted {_count(db, 'feedback', 'status', ['submitted'])}, "
               f"reported comments {_count(db, 'comment_reports', 'status', ['reported', 'under_review'])}, "
               f"beta requests {_count(db, 'beta_requests', 'status', ['pending'])}")
    return out


def main() -> None:
    from supabase import create_client

    db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    for line in report(db):
        print(line, flush=True)


if __name__ == "__main__":
    main()
