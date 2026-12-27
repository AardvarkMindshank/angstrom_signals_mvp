"""Records each commodity's futures contracts once a day (phase 5, approved by Angus 14 Dec 2026).

Why: the futures curve (is the next contract dearer or cheaper than the front one?) tells whether a commodity is in
contango or backwardation, and roll back-adjustment needs both contracts' prices on the switch day. Yahoo drops a
contract's history once it expires, so these prices can't be fetched later: every day not recorded is lost.

What: every active contract of each commodity in the next 13 months (monthly ones: 13 contracts, so natural gas's
12-month gap is there), the last few daily closes of each, in public.futures_contracts (sql/2027-01-31_recorders.sql).
A close seen again is updated (Yahoo sometimes corrects it) and keeps its first-seen time. A day's close is only taken
once that day has settled: before 18:00 New York time the newest day kept is yesterday, whenever the job runs. Open
interest is read for the 3 nearest contracts on the evening run and kept in its own table with the time it was read
(the usual sign of when traders move to the next one).
Run every weekday evening (.github/workflows/futures-recorder.yml). "--probe" prints counts only and writes nothing.
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta

HORIZON_MONTHS = 13                # every active month up to 13 months ahead
STALE_DAYS = 5                     # a contract whose newest close is older than this has expired: left out
OPEN_INTEREST_CONTRACTS = 3        # the nearest contracts whose open interest is read
SETTLED_HOUR = 18                  # New York hour after which today's close counts as final
MONTH_CODES = "FGHJKMNQUVXZ"       # January .. December, the exchanges' letters
ALL = tuple(range(1, 13))

# continuous ticker -> (root letters, Yahoo exchange suffix, active delivery months)
ROOTS = {
    "GC=F": ("GC", "CMX", (2, 4, 6, 8, 10, 12)), "SI=F": ("SI", "CMX", (3, 5, 7, 9, 12)),
    "HG=F": ("HG", "CMX", (3, 5, 7, 9, 12)), "PL=F": ("PL", "NYM", (1, 4, 7, 10)), "PA=F": ("PA", "NYM", (3, 6, 9, 12)),
    "CL=F": ("CL", "NYM", ALL), "BZ=F": ("BZ", "NYM", ALL), "NG=F": ("NG", "NYM", ALL), "RB=F": ("RB", "NYM", ALL),
    "ZW=F": ("ZW", "CBT", (3, 5, 7, 9, 12)), "ZC=F": ("ZC", "CBT", (3, 5, 7, 9, 12)),
    "ZS=F": ("ZS", "CBT", (1, 3, 5, 7, 8, 9, 11)),
    "KC=F": ("KC", "NYB", (3, 5, 7, 9, 12)), "SB=F": ("SB", "NYB", (3, 5, 7, 10)), "CC=F": ("CC", "NYB", (3, 5, 7, 9, 12)),
    "CT=F": ("CT", "NYB", (3, 5, 7, 10, 12)), "LE=F": ("LE", "CME", (2, 4, 6, 8, 10, 12)),
}


def contracts(root: str, today: date) -> list[tuple[str, date]]:
    """(Yahoo contract ticker, delivery month) for every active month from this month to HORIZON_MONTHS ahead.
    Contracts already expired return no recent prices and are dropped by rows_for."""
    letters, suffix, months = ROOTS[root]
    out, y, m = [], today.year, today.month
    for _ in range(HORIZON_MONTHS + 1):
        if m in months:
            out.append((f"{letters}{MONTH_CODES[m - 1]}{y % 100:02d}.{suffix}", date(y, m, 1)))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def last_final_day(now_ny: datetime) -> date:
    """The newest exchange day whose close is final: today after SETTLED_HOUR, else yesterday."""
    return now_ny.date() if now_ny.hour >= SETTLED_HOUR else now_ny.date() - timedelta(days=1)


def rows_for(root: str, now_ny: datetime, prices: dict) -> list[dict]:
    """The rows to record for one commodity. prices: contract ticker -> list of (YYYY-MM-DD, close, volume)."""
    final = last_final_day(now_ny).isoformat()
    oldest = (now_ny.date() - timedelta(days=STALE_DAYS)).isoformat()
    rows = []
    for contract, month in contracts(root, now_ny.date()):
        got = [r for r in prices.get(contract) or [] if r[1] == r[1] and r[1] is not None and r[0] <= final]
        if not got or got[-1][0] < oldest:            # no prices, or only old ones: expired
            continue
        rows += [{"root": root, "contract": contract, "contract_month": month.isoformat(), "trade_date": d,
                  "close": round(float(c), 6), "volume": None if v is None or v != v else float(v)}
                 for d, c, v in got[-5:]]
    return rows


def _download(tickers: list[str]) -> dict:
    """One request for every contract (with a retry): contract -> [(date, close, volume)]."""
    import time

    import yfinance as yf
    out: dict = {}
    for attempt in range(3):        # Yahoo's rate limit usually gives empty columns, not an error: retry on those too
        try:
            frame = yf.download(tickers, period="10d", interval="1d", group_by="ticker", auto_adjust=False,
                                progress=False, threads=False)
            out = _closes(frame, tickers)
        except Exception:
            if attempt == 2:
                raise
        roots = {t.split(".")[0][:-3] for t in out}      # e.g. CLF27.NYM -> CL: far months often have no data on
        if len(roots) >= len(ROOTS) / 2 or attempt == 2:  # Yahoo, so judge by commodities, not contracts
            return out
        time.sleep(20 * (attempt + 1))
    return out


def _closes(frame, tickers: list[str]) -> dict:
    """contract -> [(date, close, volume)] from one batched download; contracts with no closes are left out."""
    out = {}
    for t in tickers:
        try:
            sub = frame[t].dropna(subset=["Close"])
        except (KeyError, TypeError):
            continue
        if len(sub):
            out[t] = [(str(i)[:10], float(r["Close"]), float(r.get("Volume", float("nan")))) for i, r in sub.iterrows()]
    return out


def last_settlement(contract: str) -> float | None:
    """The official settlement of the contract's last finished session. Yahoo's newest daily bar for oil and gas is only the
    last trade until the next session opens; its "previous close" is the settlement (27 Dec 2026: US oil and Brent matched
    the published settlements to the cent). None when Yahoo has none."""
    import yfinance as yf
    try:
        v = yf.Ticker(contract).info.get("previousClose")
        return float(v) if v else None
    except Exception:
        return None


def _open_interest(contract: str):
    import yfinance as yf
    try:
        v = yf.Ticker(contract).info.get("openInterest")
        return float(v) if v is not None else None
    except Exception:
        return None


def main(probe: bool = False) -> str:
    from zoneinfo import ZoneInfo
    now_ny = datetime.now(ZoneInfo("America/New_York"))
    wanted = {c: root for root in ROOTS for c, _ in contracts(root, now_ny.date())}
    prices = _download(sorted(wanted))
    rows, short = [], []
    for root in ROOTS:
        got = rows_for(root, now_ny, prices)
        rows += got
        if len({r["contract"] for r in got}) < 2:
            short.append(root)
    # open interest for the nearest few live contracts, read on the evening run only and kept as read (its own table,
    # keyed by the read time): Yahoo's figure usually describes an earlier session, so the study decides which one
    reads = []
    if now_ny.hour >= SETTLED_HOUR:
        read_at = datetime.now(ZoneInfo("UTC")).isoformat()
        for root in ROOTS:
            near = sorted({r["contract_month"]: r["contract"] for r in rows if r["root"] == root}.items())[:OPEN_INTEREST_CONTRACTS]
            for _, contract in near:
                oi = _open_interest(contract)
                if oi is not None:
                    reads.append({"root": root, "contract": contract, "read_at": read_at, "read_on": now_ny.date().isoformat(),
                                  "open_interest": oi,
                                  "newest_trade_date": max(r["trade_date"] for r in rows if r["contract"] == contract)})
    summary = (f"{len(ROOTS)} commodities, {len({r['contract'] for r in rows})} contracts, {len(rows)} closes up to "
               f"{last_final_day(now_ny)}, {len(reads)} open interest readings; {len(short)} with fewer than 2 contracts")
    if probe:
        return "probe: " + summary + (f" ({', '.join(short)})" if short else "")
    if rows:
        import os

        from postgrest.types import ReturnMethod
        from supabase import create_client
        db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
        seen = datetime.now(ZoneInfo("UTC")).isoformat()
        for r in rows:          # first_seen_at isn't sent, so it keeps its first value; the rest is brought up to date
            r["last_seen_at"] = seen
        for i in range(0, len(rows), 200):
            db.table("futures_contracts").upsert(rows[i:i + 200], on_conflict="contract,trade_date",
                                                 returning=ReturnMethod.minimal).execute()
        if reads:
            db.table("futures_open_interest").insert(reads, returning=ReturnMethod.minimal).execute()
    if len(short) > 3:                          # Yahoo stopped serving contracts: fail, so the fix routine sees it
        raise SystemExit(f"Futures recorder: {len(short)} commodities with fewer than 2 contracts ({summary})")
    return summary


if __name__ == "__main__":
    print(main(probe="--probe" in sys.argv))
