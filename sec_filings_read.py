"""
📅 The SEC's new earnings filings, read twice a weekday (about 10:30 and 16:20 New York; approved by Angus, 16 Dec 2026;
plan docs/research/phase5_c2_sec_daily_plan_2026-12-16.md, cleared by the trader and quant reviewers).

For every S&P 500 share: its recent SEC filing list (data.sec.gov submissions, the "recent" block only, which covers at
least a year), every 8-K / 8-K/A with item 2.02 ("Results of Operations"), saved to sec_earnings_filings keyed by the
SEC's accession number and the share (first sighting kept: a rerun never changes when we first saw a filing). Each
share read without error gets a row in sec_reads (the run's New York day, read_at = the read time):
earnings_dates.py takes a share's history as up to date only after such a read, so a share whose read failed is
never mistaken for one that hasn't reported. The SEC list is permanent, so a missed run loses nothing: the next one
catches up.

    python sec_filings_read.py --save          # all S&P 500 shares, to the database
    python sec_filings_read.py --tickers AAPL  # a few, printed only
"""

from __future__ import annotations

import os
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from earnings_8k_history import PAUSE, _rows, ciks, session

NY = ZoneInfo("America/New_York")
SINCE = "2026-11-01"                 # the one-off file covers everything before; overlap is harmless (keyed by accession)
TRIES = 3


def recent(s, cik: int) -> list[dict]:
    """Item 2.02 8-K / 8-K/A filings in the share's recent filing list."""
    data = s.get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", timeout=30).json()
    return [r for r in _rows(data.get("filings", {}).get("recent", {}))
            if r["form"] in ("8-K", "8-K/A") and "2.02" in str(r["items"]).split(",") and r["filingDate"] >= SINCE]


def read(tickers: list[str]) -> tuple[list[dict], list[str], list[str]]:
    """(filings, shares read, shares that failed or have no SEC number)."""
    s = session()
    numbers = ciks(s)
    out, ok, bad = [], [], []
    for t in tickers:
        cik = numbers.get(t) or numbers.get(t.replace("-", ""))
        if not cik:
            bad.append(t)
            continue
        for attempt in range(TRIES):
            try:
                rows = recent(s, cik)
                break
            except Exception:                                     # noqa: BLE001
                time.sleep(1 + attempt * 2)
        else:
            bad.append(t)
            continue
        ok.append(t)
        out += [{"accession": r["accessionNumber"], "ticker": t, "form": r["form"],
                 "accepted_at": datetime.fromisoformat(r["acceptanceDateTime"].replace("Z", "+00:00")).isoformat()}
                for r in rows if r.get("acceptanceDateTime")]
        time.sleep(PAUSE)
    return out, ok, bad


def save(db, filings: list[dict], ok: list[str], now: datetime) -> None:
    from postgrest.types import ReturnMethod
    for i in range(0, len(filings), 200):                         # first sighting kept
        db.table("sec_earnings_filings").upsert(filings[i:i + 200], on_conflict="accession,ticker", ignore_duplicates=True,
                                                returning=ReturnMethod.minimal).execute()
    day, seen = now.astimezone(NY).date().isoformat(), now.isoformat()
    rows = [{"ticker": t, "read_on": day, "read_at": seen} for t in ok]
    for i in range(0, len(rows), 200):                            # written after the filings: a read means they're in
        db.table("sec_reads").upsert(rows[i:i + 200], on_conflict="ticker,read_on",
                                               returning=ReturnMethod.minimal).execute()


def slot_taken(db, now: datetime, timed: bool = True) -> str | None:
    """Why a timed run has nothing to do, or None. GitHub's clock is UTC, so each New York time is planned twice, for
    summer and winter: the run at the wrong hour stops (before 10:00, or 15:00 to 16:00 New York), and so does one within
    3 hours of a full read (24 Dec 2026, data review step 4: all four ran, about 2,000 requests a day instead of 1,000)."""
    ny = now.astimezone(NY)
    if timed and (ny.hour < 10 or ny.hour == 15):        # the worker starts it by New York time already
        return f"{ny:%H:%M} New York is the other season's slot"
    close = ny.replace(hour=16, minute=0, second=0, microsecond=0)
    since = max(ny - timedelta(hours=3), close if ny >= close else ny - timedelta(hours=3))    # after 16:00: only reads since the close
    since = since.astimezone(timezone.utc).isoformat()
    try:
        got = db.table("sec_reads").select("ticker").gte("read_at", since).limit(1000).execute().data or []
    except Exception as exc:
        print(f"Earlier reads not checked ({type(exc).__name__}): reading anyway")
        return None
    return f"{len(got)} shares were already read for this slot" if len(got) >= 480 else None


def main() -> int:
    a = sys.argv
    if os.environ.get("GITHUB_EVENT_NAME") and "--save" in a:
        from supabase import create_client
        why = slot_taken(create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]),
                         datetime.now(timezone.utc), timed=os.environ["GITHUB_EVENT_NAME"] == "schedule")
        if why:
            print(f"Nothing to do: {why}.")
            return 0
    if "--tickers" in a:
        tickers = [t.strip().upper() for t in a[a.index("--tickers") + 1].split(",") if t.strip()]
    else:
        import equity_universe
        tickers = sorted({c["ticker"].upper() for c in equity_universe.constituents()})
    now = datetime.now(timezone.utc)
    filings, ok, bad = read(tickers)
    print(f"{len(filings)} earnings filings since {SINCE}; {len(ok)} of {len(tickers)} shares read")
    if bad:
        print(f"not read ({len(bad)}): {', '.join(bad)}")         # tickers only (public company codes)
    if "--save" in a:
        from supabase import create_client
        save(create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]), filings, ok, now)
        print("saved")
    return 0 if len(bad) <= max(2, len(tickers) // 50) else 1      # more than 2% not read: the job fails (fix routine)


if __name__ == "__main__":
    sys.exit(main())
