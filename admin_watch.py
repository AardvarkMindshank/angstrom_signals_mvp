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
    # queues waiting for an admin (counts only)
    out.append(f"WAITING IN ADMIN: reported comments {_count(db, 'comment_reports', 'status', ['reported', 'under_review'])}, "
               f"beta requests {_count(db, 'beta_requests', 'status', ['pending'])}")
    return out


def main() -> None:
    from supabase import create_client

    db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    for line in report(db):
        print(line, flush=True)


if __name__ == "__main__":
    main()
