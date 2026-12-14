"""One-off check of what Yahoo really sends the phase 5 recorders (14 Dec 2026). Writes nothing.

Prints, for 26 S&P 500 shares, the raw earnings fields (earningsTimestampStart/End/earningsTimestamp,
isEarningsDateEstimate) in UTC and New York time beside how the recorder reads them; and, for the 3 nearest contracts
of crude, natural gas and gold, the dates of Yahoo's newest daily bars and its open interest figure. Run it through the
futures-recorder workflow with "probe" ticked, once in the New York evening (after 18:00) and once during the day.
"""
from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import yfinance as yf

import equity_universe as eu
import futures_recorder as fr

NY = ZoneInfo("America/New_York")
SHARES = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "JPM", "XOM", "JNJ", "PG", "WMT", "KO", "CAT", "BA",
          "NKE", "ORCL", "COST", "DE", "FDX", "MU",
          "CPB", "HRL", "SJM", "KMX", "LULU", "DG"]          # later in the season: dates often still estimated


def _when(ts):
    if not ts:
        return "-"
    t = datetime.fromtimestamp(int(ts), timezone.utc)
    return f"{t:%Y-%m-%d %H:%M} UTC / {t.astimezone(NY):%Y-%m-%d %H:%M} NY"


def main() -> None:
    now = datetime.now(NY)
    print(f"Run at {now:%Y-%m-%d %H:%M} New York\n\nEARNINGS (raw Yahoo fields -> recorder reading)")
    for s in SHARES:
        try:
            info = yf.Ticker(s).info or {}
            raw = {k: info.get(k) for k in ("earningsTimestamp", "earningsTimestampStart", "earningsTimestampEnd",
                                             "isEarningsDateEstimate")}
            print(f"{s:6} start {_when(raw['earningsTimestampStart'] or raw['earningsTimestamp'])} | end "
                  f"{_when(raw['earningsTimestampEnd'])} | estimate {raw['isEarningsDateEstimate']} -> "
                  f"{eu.next_report(info, now.date().isoformat())}")
        except Exception as exc:
            print(f"{s:6} not read ({type(exc).__name__})")
    print("\nFUTURES (newest daily bars and open interest)")
    for root in ("CL=F", "NG=F", "GC=F"):
        for c, _ in fr.contracts(root, now.date())[:3]:
            try:
                bars = yf.Ticker(c).history(period="5d", interval="1d", auto_adjust=False)
                last = ", ".join(f"{i:%Y-%m-%d %H:%M%z} {r['Close']:.2f}" for i, r in bars.tail(3).iterrows())
                print(f"{c:11} bars: {last or 'none'} | open interest {fr._open_interest(c)}")
            except Exception as exc:
                print(f"{c:11} not read ({type(exc).__name__})")


if __name__ == "__main__":
    main()
