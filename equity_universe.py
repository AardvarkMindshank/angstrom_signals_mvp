"""
The equity universe for equity funnels (asked 10 Nov 2026): the S&P 500, with a quality gate, and every share left out
listed with its reason. Candles come from Yahoo Finance, as for every share in the app.

Gate: a price of at least MIN_PRICE, a median daily dollar volume over the last 30 sessions of at least MIN_DOLLAR_VOLUME,
and about 3 years of history (the weekly stage). The next earnings date is kept (shown in the Stage hover; prices can jump on a report).

Run: python equity_universe.py out/ [--save]   (GitHub runs it after the New York close; needs Wikipedia and Yahoo)
"""

from __future__ import annotations

import io
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

MIN_PRICE = 5.0
MIN_DOLLAR_VOLUME = 20_000_000
MIN_DAYS = 1100                  # about 3 years: the weekly stage reads EMA 50 on weekly candles (~150 weeks)
LIST_URLS = ("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
             "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv")
RULES = {"list": "S&P 500", "min_price": MIN_PRICE, "min_dollar_volume": MIN_DOLLAR_VOLUME, "min_days": MIN_DAYS,
         "venue": "Yahoo Finance (US exchanges)"}
_HEADERS = {"User-Agent": "AngstromSignals/1.0 (market research dashboard)"}


def yahoo_ticker(symbol: str) -> str:
    """Wikipedia writes BRK.B; Yahoo writes BRK-B."""
    return str(symbol).strip().upper().replace(".", "-")


def constituents() -> list[dict]:
    """[{ticker, name, sector}] for the S&P 500: Wikipedia, else the datasets CSV on GitHub."""
    try:
        html = requests.get(LIST_URLS[0], headers=_HEADERS, timeout=30).text
        table = pd.read_html(io.StringIO(html))[0]
        return [{"ticker": yahoo_ticker(r["Symbol"]), "name": str(r["Security"]), "sector": str(r["GICS Sector"])}
                for _, r in table.iterrows()]
    except Exception as exc:
        print(f"Wikipedia list failed ({type(exc).__name__}); using the GitHub copy")
    table = pd.read_csv(io.StringIO(requests.get(LIST_URLS[1], headers=_HEADERS, timeout=30).text))
    name_col = "Security" if "Security" in table.columns else "Name"
    sector_col = "GICS Sector" if "GICS Sector" in table.columns else "Sector"
    return [{"ticker": yahoo_ticker(r["Symbol"]), "name": str(r[name_col]), "sector": str(r.get(sector_col) or "")}
            for _, r in table.iterrows()]


def quality(ticker: str, now: pd.Timestamp, keep: dict | None = None) -> dict | None:
    """Price, median dollar volume (30 sessions), days of history, market cap and next earnings, from Yahoo. keep: gets
    the ticker's 10 years of daily prices, for the saved prices (price_store.py)."""
    import yfinance as yf

    t = yf.Ticker(ticker)
    daily = t.history(period="10y", interval="1d", auto_adjust=False)
    if daily is None or daily.empty:
        return None
    from data_fetchers import fill_late_session

    daily = fill_late_session(ticker, daily, getattr(t, "history_metadata", None))
    if keep is not None:
        import price_store

        keep[ticker] = price_store.bars_of(daily, price_store.finished(now=now.to_pydatetime()))
    daily = daily.dropna(subset=["Close"])          # a session Yahoo hasn't priced yet: a blank price passed every check
    if daily.empty:
        return None
    recent = daily.tail(30)
    first = pd.Timestamp(daily.index[0])
    first = first.tz_convert("UTC") if first.tzinfo else first.tz_localize("UTC")
    out = {"price": float(daily["Close"].iloc[-1]),
           "volume_usd": float((recent["Close"] * recent["Volume"]).median()),
           "days": int((now.normalize() - first.normalize()).days),          # 5 years asked
           "market_cap": None, "next_earnings": None}
    try:
        out["market_cap"] = float(t.fast_info.get("market_cap") or 0) or None
    except Exception:
        pass
    out["report_checked"], out["report"], out["report_raw"], out["report_reason"] = False, None, {}, None
    today = now.tz_convert("America/New_York").date().isoformat()
    try:                # the next report as Yahoo states it, for the recorder (phase 5, 14 Dec 2026)
        info = t.info or {}
        out["report_raw"] = {"yahoo_start": _int(info.get("earningsTimestampStart") or info.get("earningsTimestamp")),
                             "yahoo_end": _int(info.get("earningsTimestampEnd")),
                             "yahoo_estimate": info.get("isEarningsDateEstimate")}
        out["report"] = next_report(info, today)
        out["report_checked"] = True
        out["report_reason"] = ("shown" if out["report"] else "past_only" if out["report_raw"]["yahoo_start"]
                                else "none_shown" if info.get("quoteType") else "no_quote")
    except Exception:
        pass
    try:                # the funnels' next_earnings still comes from the calendar, as before (unchanged live input)
        cal = t.calendar
        dates = cal.get("Earnings Date") if isinstance(cal, dict) else None
        upcoming = [pd.Timestamp(d) for d in (dates or []) if pd.Timestamp(d) >= now.normalize().tz_localize(None)]
        out["next_earnings"] = min(upcoming).strftime("%Y-%m-%d") if upcoming else None
        if out["next_earnings"] and out["report_checked"] and not out["report"]:   # the quote had none: the calendar's
            out["report"] = {"report_date": out["next_earnings"], "report_time": "unknown", "state": "unknown"}
            out["report_reason"] = "calendar" if out["report_reason"] != "no_quote" else "calendar_no_quote"
    except Exception:
        pass
    return out


def _int(v):
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def next_report(info: dict, today: str | None = None) -> dict | None:
    """The next report from Yahoo's quote: its New York date, when in the day, and Yahoo's own estimated/confirmed
    flag (isEarningsDateEstimate). Start and end differ when Yahoo gives a window: then it is estimated whatever the
    flag says. A date-only stamp (midnight New York, or midnight UTC, which is the evening before in New York) has no
    time and keeps its own calendar day. A date before today (New York) is the report just made, not the next one."""
    from zoneinfo import ZoneInfo
    start, end = info.get("earningsTimestampStart") or info.get("earningsTimestamp"), info.get("earningsTimestampEnd")
    if not start:
        return None
    utc = datetime.fromtimestamp(int(start), timezone.utc)
    at = utc.astimezone(ZoneInfo("America/New_York"))
    flag = info.get("isEarningsDateEstimate")
    window = bool(end) and int(end) - int(start) > 24 * 3600
    state = "estimated" if window or flag is True else "confirmed" if flag is False else "unknown"
    hour = at.hour + at.minute / 60
    if (utc.hour, utc.minute, utc.second) == (0, 0, 0):
        day, when = utc.date(), "unknown"
    else:
        day = at.date()
        when = ("unknown" if window or (at.hour, at.minute) == (0, 0) else "before_open" if hour < 9.5
                else "after_close" if hour >= 16 else "during_session")
    today = today or datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    if day.isoformat() < today:
        return None
    return {"report_date": day.isoformat(), "report_time": when, "state": state}


def record_reports(supabase, u: dict, day: str) -> int:
    """One row per S&P 500 share checked today, in the app's list or not: its next report as Yahoo showed it, the raw
    Yahoo fields it came from, and why a row has no date. Shares with no prices or whose lookup failed get no row."""
    from postgrest.types import ReturnMethod
    seen = datetime.now(timezone.utc).isoformat()
    rows = [{"ticker": c["ticker"], "seen_on": day, "source": "yahoo", "seen_at": seen, "in_universe": c["in_universe"],
             "reason": c["reason"], **(c["report"] or {"report_date": None, "report_time": None, "state": None}),
             **{k: c["raw"].get(k) for k in ("yahoo_start", "yahoo_end", "yahoo_estimate")}}
            for c in u.get("reports", [])]
    for i in range(0, len(rows), 200):
        supabase.table("earnings_dates_seen").upsert(rows[i:i + 200], on_conflict="ticker,seen_on,source",
                                                     returning=ReturnMethod.minimal).execute()
    return len(rows)


def build(shares=None, quality_of=None, now=None, pause: float = 0.0, keep: dict | None = None) -> dict:
    now = pd.Timestamp.now(tz="UTC") if now is None else now
    shares = constituents() if shares is None else shares
    quality_of = (lambda t: quality(t, now, keep)) if quality_of is None else quality_of
    included, excluded, reports = [], [], []
    for s in shares:
        base = {"ticker": s["ticker"], "name": s.get("name") or s["ticker"], "sector": s.get("sector")}
        try:
            q = quality_of(s["ticker"])
        except Exception as e:
            excluded.append({**base, "reason": f"Yahoo could not be read ({type(e).__name__})"})
            continue
        if pause:
            time.sleep(pause)
        if q is not None and q.get("report_checked"):
            reports.append({"ticker": s["ticker"], "report": q.get("report"), "raw": q.get("report_raw") or {},
                            "reason": q.get("report_reason"), "in_universe": False})
        if q is None:
            excluded.append({**base, "reason": "no prices on Yahoo Finance"})
        elif q["days"] < MIN_DAYS:
            excluded.append({**base, "reason": f"only {q['days']} days of history (the weekly stage needs about 3 "
                                               "years)"})
        elif q["price"] < MIN_PRICE:
            excluded.append({**base, "reason": f"price under ${MIN_PRICE:.0f} (${q['price']:.2f})"})
        elif q["volume_usd"] < MIN_DOLLAR_VOLUME:
            excluded.append({**base, "reason": f"thin trading (about ${q['volume_usd'] / 1e6:.0f}M a day; needs "
                                               f"${MIN_DOLLAR_VOLUME / 1e6:.0f}M)"})
        else:
            included.append({**base, "price": round(q["price"], 4), "volume_usd": round(q["volume_usd"]),
                             "market_cap": q.get("market_cap"), "next_earnings": q.get("next_earnings")})
            if reports and reports[-1]["ticker"] == s["ticker"]:
                reports[-1]["in_universe"] = True
    included.sort(key=lambda c: -(c.get("market_cap") or 0))
    for rank, c in enumerate(included, 1):
        c["rank"] = rank
    return {"built_at": now.isoformat(), "rules": {**RULES, "size": len(shares)}, "included": included,
            "excluded": excluded, "reports": reports}


def summary(u: dict) -> str:
    reasons = pd.Series(["short history" if "days of history" in e["reason"] else e["reason"].split(" (")[0]
                         for e in u["excluded"]]).value_counts()
    lines = [f"Equity universe: {len(u['included'])} usable of {u['rules']['size']} ({len(u['excluded'])} left out)"]
    lines += [f"  {n:4}  {r}" for r, n in reasons.items()]
    return "\n".join(lines)


def clean_row(row: dict) -> dict:
    """A blank number (NaN, infinite) becomes None: JSON has no NaN, and one in a batch made the whole save fail
    (18, 19, 23 and 24 Dec 2026, while the job still finished green)."""
    import math

    return {k: (None if isinstance(v, float) and not math.isfinite(v) else v) for k, v in row.items()}


def save(supabase, u: dict) -> int:
    rows = [{"ticker": c["ticker"], "name": c["name"], "sector": c.get("sector"), "rank": c["rank"], "included": True,
             "reason": None, "volume_usd": c["volume_usd"], "price": c["price"], "next_earnings": c.get("next_earnings"),
             "built_at": u["built_at"]} for c in u["included"]]
    rows += [{"ticker": c["ticker"], "name": c["name"], "sector": c.get("sector"), "rank": None, "included": False,
              "reason": c["reason"][:300], "volume_usd": None, "price": None, "next_earnings": None,
              "built_at": u["built_at"]} for c in u["excluded"]]
    rows = [clean_row(r) for r in rows]
    for i in range(0, len(rows), 200):
        supabase.table("equity_universe").upsert(rows[i:i + 200]).execute()
    supabase.table("equity_universe").delete().lt("built_at", u["built_at"]).execute()
    return len(rows)


def already_done() -> bool:
    """Has tonight's run saved everything: the prices, the list and the report dates? Later starts are tries again."""
    try:
        from supabase import create_client

        import price_store

        db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
        day = price_store.finished()
        if not price_store.current(price_store.manifest(db, "equity"), day):
            return False
        # the oldest row: a list saved only in part still holds last night's
        built = db.table("equity_universe").select("built_at").order("built_at").limit(1).execute().data or [{}]
        seen = (db.table("earnings_dates_seen").select("ticker").eq("source", "yahoo")
                .gte("seen_on", day.isoformat()).limit(1000).execute().data or [])
        return pd.Timestamp(built[0].get("built_at") or "2000-01-01T00:00:00Z") >= price_store.close_of(day) and len(seen) >= 480
    except Exception as exc:
        print(f"Tonight's saved prices not checked ({type(exc).__name__}): running")
        return False


def main(argv: list[str]) -> int:
    out = Path(argv[0]) if argv else Path("out")
    if "--save" in argv and os.environ.get("GITHUB_EVENT_NAME") and "--again" not in argv and already_done():
        print("Nothing to do: the night's list and prices are already saved.")
        return 0
    prices: dict = {}
    u = build(pause=0.05, keep=prices)
    out.mkdir(parents=True, exist_ok=True)
    (out / "equity_universe.json").write_text(json.dumps(u, indent=1))
    print(summary(u))
    failed = False
    if "--save" in argv and u["included"]:


        from supabase import create_client

        try:
            n = save(create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]), u)
            print(f"Saved {n} rows to equity_universe.")
        except Exception as exc:          # a failed save fails the job (24 Dec 2026: it used to pass silently)
            print(f"Not saved to the database: {str(exc)[:200]}")
            failed = True
        try:                              # the 5 years of daily prices just read, for the funnels (price_store.py)
            import price_store

            for extra in price_store.BENCHMARKS["equity"]:
                try:
                    quality(extra, pd.Timestamp.now(tz="UTC"), prices)
                except Exception as exc:          # its earlier days stand; never a reason to lose the shares
                    print(f"{extra} not read tonight: {type(exc).__name__}")
            db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
            info = price_store.save(db, "equity", prices, [s["ticker"] for s in [*u["included"], *u["excluded"]]])
            have = sum(d >= price_store.finished().isoformat() for d in info["newest"].values())
            print(f"Saved daily prices: {len(info['newest'])} shares, {have} up to {info['last']}.")
            failed = failed or not price_store.current(info, price_store.finished())
        except Exception as exc:
            print(f"Daily prices not saved: {type(exc).__name__}: {str(exc)[:200]}")
            failed = True
        try:                              # on its own: a day of report dates can't be fetched again later
            r = record_reports(create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]), u,
                               pd.Timestamp.now(tz="America/New_York").date().isoformat())
            print(f"Recorded report dates for {r} of {u['rules']['size']} shares.")
        except Exception as exc:          # the tables may not be installed yet (sql/2027-01-31_recorders.sql)
            print(f"Report dates not recorded: {type(exc).__name__}")
    return 0 if u["included"] and not failed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
