"""
📅 Past earnings report days for the S&P 500, from the SEC's free filing index (phase 5 C2, 16 Dec 2026).

A company announces its quarterly results in an 8-K filing with item 2.02 ("Results of Operations and Financial
Condition"). This reads each share's filing list (data.sec.gov/submissions/CIK##########.json, including the older
pages) and keeps every 8-K carrying item 2.02 since 2016: the filing day and the exact time the SEC accepted it, which
gives the report time (before the open, during the session, after the close; New York time).

Rules (docs/research/phase5_rules_brief_2026-12-14.md, C2): these are ACTUAL report days. A study never treats one as
known in advance; before the live recorder (Dec 2026) the point-in-time estimate is the same quarter a year earlier
plus 364 days. A filing a few days after a report (a late 8-K) is possible; the study counts the price reaction from
the first candle after the acceptance time.

    python earnings_8k_history.py --out data/earnings_8k.csv.gz          # all S&P 500 shares
    python earnings_8k_history.py --out x.csv.gz --tickers AAPL,JPM,NVDA # a few, to check
    python earnings_8k_history.py --out r.csv.gz --sample DIR --since 2012-01-01
        # research (22 Dec 2026): every share with a price file in DIR (the research sample, including shares that have
        # left the S&P 500), from 2012; read by the Set tests only, never by the app
"""

from __future__ import annotations

import gzip
import io
import json
import os
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

AGENT = os.environ.get("SEC_USER_AGENT") or "MarketNavi research support@marketnavi.ai"
NY = ZoneInfo("America/New_York")
SINCE = "2016-01-01"
PAUSE = 0.12                       # the SEC asks for at most 10 requests a second


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": AGENT, "Accept-Encoding": "gzip, deflate"})
    return s


def ciks(s: requests.Session) -> dict[str, int]:
    """Ticker (Yahoo style, BRK-B) -> the SEC's company number."""
    data = s.get("https://www.sec.gov/files/company_tickers.json", timeout=60).json()
    return {str(v["ticker"]).upper().replace(".", "-"): int(v["cik_str"]) for v in data.values()}


def _rows(block: dict) -> list[dict]:
    keys = ("form", "filingDate", "acceptanceDateTime", "items", "accessionNumber")
    cols = [block.get(k) or [] for k in keys]
    return [dict(zip(keys, vals)) for vals in zip(*cols)]


def report_time(accepted: str) -> str:
    """'before_open' (before 09:30 New York), 'during_session' (09:30-16:00) or 'after_close'."""
    try:
        at = datetime.fromisoformat(accepted.replace("Z", "+00:00")).astimezone(NY)
    except ValueError:
        return "unknown"
    hm = (at.hour, at.minute)
    return "before_open" if hm < (9, 30) else "during_session" if hm < (16, 0) else "after_close"


def filings(s: requests.Session, cik: int) -> list[dict]:
    first = s.get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", timeout=60).json()
    out = _rows(first.get("filings", {}).get("recent", {}))
    for page in first.get("filings", {}).get("files", []):
        if str(page.get("filingTo", "9999")) < SINCE:
            continue
        time.sleep(PAUSE)
        out += _rows(s.get(f"https://data.sec.gov/submissions/{page['name']}", timeout=60).json())
    return out


def main() -> int:
    a = sys.argv
    global SINCE
    out_path = a[a.index("--out") + 1] if "--out" in a else "data/earnings_8k.csv.gz"
    if "--since" in a:
        SINCE = a[a.index("--since") + 1]
    s = session()
    if "--sample" in a:
        from pathlib import Path
        tickers = sorted(p.name.split(".csv")[0].upper() for p in Path(a[a.index("--sample") + 1]).glob("*.csv.gz"))
    elif "--tickers" in a:
        tickers = [t.strip().upper() for t in a[a.index("--tickers") + 1].split(",") if t.strip()]
    else:
        import equity_universe
        tickers = sorted({c["ticker"].upper() for c in equity_universe.constituents()})
    numbers = ciks(s)
    lines = ["ticker,form,filing_date,accepted_at,report_time,accession"]
    missing, failed = [], []
    for t in tickers:
        cik = numbers.get(t) or numbers.get(t.replace("-", ""))
        if not cik:
            missing.append(t)
            continue
        try:
            rows = filings(s, cik)
        except Exception as exc:                                     # noqa: BLE001
            failed.append(f"{t} ({type(exc).__name__})")
            continue
        seen = set()
        for r in rows:
            if r["form"] not in ("8-K", "8-K/A") or "2.02" not in str(r["items"]).split(","):
                continue
            if r["filingDate"] < SINCE or r["accessionNumber"] in seen:
                continue
            seen.add(r["accessionNumber"])
            lines.append(f"{t},{r['form']},{r['filingDate']},{r['acceptanceDateTime']},{report_time(r['acceptanceDateTime'])},"
                         f"{r['accessionNumber']}")
        time.sleep(PAUSE)
    with gzip.open(out_path, "wt") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"{len(lines) - 1} report filings for {len(tickers) - len(missing) - len(failed)} of {len(tickers)} shares "
          f"-> {out_path}")
    if missing:
        print(f"no SEC number for {len(missing)}: {', '.join(missing[:30])}")
    if failed:
        print(f"failed for {len(failed)}: {', '.join(failed[:30])}")
    return 0 if len(failed) + len(missing) < max(10, len(tickers) // 20) else 1


if __name__ == "__main__":
    sys.exit(main())
