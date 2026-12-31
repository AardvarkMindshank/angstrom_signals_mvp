"""Daily price health check (29 Nov 2026): every stored price history, checked, mended where it can be, and reported.

For each asset in asset_market (the prices every page and alert reads):
- crypto: every calendar day present over the last 30 days, and the last finished day (yesterday, UTC) there;
- stocks: every New York trading day present over the last 30 days (weekends and exchange holidays don't count), and
  the last finished session there;
- the stored readings dated on the last finished day of those prices;
- prices saved within the last day.
A history that fails is fetched again (shared_refresh.fetch_bars: Binance first for crypto, missing days filled) and
saved with fresh readings, then checked again. What still fails is listed in Admin › System (price_health_runs).
Only the last 40 bars of each asset are read, a page of assets at a time (sql/2026-12-21_price_health.sql, then
sql/2026-12-22_price_health_faster.sql), to keep the database's traffic small.

    python price_health.py            # check, mend and save the report (needs SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY)
    python price_health.py --dry      # check only, print counts
"""

from __future__ import annotations

import os
import sys
from datetime import date, datetime, time, timedelta, timezone

WINDOW_DAYS = 30
STALE_HOURS = 26


# ---- the New York exchange calendar (NYSE full-day holidays) ------------------------------------------------------

def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    d = date(year, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _last_weekday(year: int, month: int, weekday: int) -> date:
    d = date(year, month + 1, 1) - timedelta(days=1) if month < 12 else date(year, 12, 31)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def _easter(year: int) -> date:
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    return date(year, month, (h + l - 7 * m + 114) % 31 + 1)


def _observed(d: date) -> date:
    return d - timedelta(days=1) if d.weekday() == 5 else d + timedelta(days=1) if d.weekday() == 6 else d


def nyse_holidays(year: int) -> set[date]:
    out = {
        _nth_weekday(year, 1, 0, 3),            # Martin Luther King Jr. Day
        _nth_weekday(year, 2, 0, 3),            # Presidents' Day
        _easter(year) - timedelta(days=2),      # Good Friday
        _last_weekday(year, 5, 0),              # Memorial Day
        _nth_weekday(year, 9, 0, 1),            # Labor Day
        _nth_weekday(year, 11, 3, 4),           # Thanksgiving
        _observed(date(year, 7, 4)),
        _observed(date(year, 12, 25)),
    }
    if year >= 2022:
        out.add(_observed(date(year, 6, 19)))   # Juneteenth
    ny = date(year, 1, 1)
    if ny.weekday() != 5:                       # a Saturday New Year's Day is not made up on the Friday before
        out.add(_observed(ny))
    return out


def trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in nyse_holidays(d.year)


def last_finished(kind: str, now: datetime) -> date:
    """The last daily bar that has finished: yesterday (UTC) for crypto; the last NY session closed by 16:30 for stocks."""
    if kind == "Crypto":
        return now.astimezone(timezone.utc).date() - timedelta(days=1)
    from zoneinfo import ZoneInfo

    ny = now.astimezone(ZoneInfo("America/New_York"))
    d = ny.date() if ny.time() >= time(16, 30) else ny.date() - timedelta(days=1)
    while not trading_day(d):
        d -= timedelta(days=1)
    return d


def expected_days(kind: str, last: date, window: int = WINDOW_DAYS, us: bool = True,
                  calendar: str | None = None) -> list[date]:
    """The days a history should hold: every day for crypto; New York trading days for US stocks; another exchange's
    own trading days when its calendar is known (calendar: an exchange_calendars name, see exchange_calendar), else
    weekdays (that exchange's holidays then show as gaps, and the report says no calendar is known)."""
    days = [last - timedelta(days=i) for i in range(window)]
    if kind != "Crypto" and not us and calendar:
        sessions = _sessions(calendar, days[-1], last)
        if sessions is not None:
            return sorted(d for d in days if d in sessions)
    return sorted(d for d in days if kind == "Crypto" or (trading_day(d) if us else d.weekday() < 5))


# Exchanges abroad (29 Dec 2026): Yahoo's suffix -> exchange_calendars name, so an exchange's own holidays (Xetra's
# 24 and 31 December, London's Boxing Day) are not reported as missing prices. The same library gives New York,
# CME and ICE their sessions in signal_library/sessions.py.
SUFFIX_CALENDARS = {
    "DE": "XETR", "F": "XFRA", "L": "XLON", "IL": "XLON", "PA": "XPAR", "AS": "XAMS", "BR": "XBRU", "MI": "XMIL",
    "MC": "XMAD", "SW": "XSWX", "ST": "XSTO", "CO": "XCSE", "OL": "XOSL", "HE": "XHEL", "VI": "XWBO", "LS": "XLIS",
    "IR": "XDUB", "TO": "XTSE", "AX": "XASX", "HK": "XHKG", "T": "XTKS", "KS": "XKRX", "SS": "XSHG", "NS": "XBOM",
    "BO": "XBOM", "SI": "XSES", "TW": "XTAI", "NZ": "XNZE", "SA": "BVMF", "MX": "XMEX", "JO": "XJSE", "WA": "XWAR",
    "IS": "XIST", "BK": "XBKK", "KL": "XKLS", "JK": "XIDX", "TA": "XTAE", "PR": "XPRA", "BD": "XBUD", "AT": "ASEX",
}


def exchange_calendar(asset_key: str) -> str | None:
    """The exchange_calendars name for a share listed abroad (by its Yahoo suffix), or None when unknown."""
    t = str(asset_key).split("|", 1)[-1].upper()
    return SUFFIX_CALENDARS.get(t.rsplit(".", 1)[-1]) if "." in t else None


def _sessions(name: str, first: date, last: date) -> set[date] | None:
    """That exchange's trading days between two dates, or None when the calendar can't be read (weekdays then)."""
    try:
        import exchange_calendars as xc

        cal = xc.get_calendar(name, start=(first - timedelta(days=7)).isoformat(),
                              end=(last + timedelta(days=7)).isoformat())
        return {d.date() for d in cal.sessions_in_range(first.isoformat(), last.isoformat())}
    except Exception as exc:
        print(f"  calendar {name} not read: {type(exc).__name__}: {str(exc)[:120]}")
        return None


# Days the price source has no bars for and never will, so they aren't reported every day for a month.
# asset key -> {day: why}
# Yahoo suffixes that are New York markets despite the dot, so they keep New York's calendar: .NYB is ICE Futures US
# (the old New York Board of Trade), home of the US dollar index DX-Y.NYB, which has no bar on Thanksgiving.
NEW_YORK_SUFFIXES = (".NYB",)


def new_york(asset_key: str) -> bool:
    """Does this stock trade on New York's calendar? Plain tickers do; a suffix means another exchange, unless it is
    one of NEW_YORK_SUFFIXES."""
    t = str(asset_key).split("|", 1)[-1].upper()
    return "." not in t or t.endswith(NEW_YORK_SUFFIXES)


KNOWN_GAPS = {"Stock|CAN": {"2026-12-02": "the ADS ratio change", "2026-12-03": "the ADS ratio change"}}


def check(row: dict, now: datetime) -> list[str]:
    """What is wrong with one asset's stored prices: [] when healthy. Pure: the row is what the database returned."""
    kind = row.get("kind") or ("Crypto" if str(row.get("asset_key", "")).startswith("Crypto|") else "Stock")
    days = set()
    for d in row.get("days") or []:
        try:
            days.add(date.fromisoformat(str(d)[:10]))
        except ValueError:
            continue
    if not days:
        return ["no prices stored"]
    last = last_finished(kind, now)
    problems = []
    first_held = min(days)
    us = kind == "Crypto" or new_york(row.get("asset_key", ""))
    if not us:                                   # another exchange: its last weekday, not New York's session
        last = max(d for d in days if d <= now.date()) if any(d <= now.date() for d in days) else last
    known = KNOWN_GAPS.get(str(row.get("asset_key", "")), {})
    calendar = None if us else exchange_calendar(row.get("asset_key", ""))
    missing = [d for d in expected_days(kind, last, us=us, calendar=calendar)
               if d >= first_held and d not in days and d.isoformat() not in known]
    if last not in days and last not in missing and last >= first_held:
        missing.append(last)
    if missing:
        problems.append("missing " + ", ".join(sorted(d.isoformat() for d in missing)[:6])
                        + (f" and {len(missing) - 6} more" if len(missing) > 6 else "")
                        + ("" if us or calendar else " (no exchange calendar known for this listing: weekdays assumed;"
                           " add its suffix to price_health.SUFFIX_CALENDARS)"))
    as_of = str(row.get("as_of") or "")[:10]
    if as_of and as_of < last.isoformat() and last in days:
        problems.append(f"readings dated {as_of}, prices reach {last.isoformat()}")
    try:
        saved = datetime.fromisoformat(str(row.get("prices_updated_at")).replace("Z", "+00:00"))
        if now - saved > timedelta(hours=STALE_HOURS):
            problems.append(f"prices last saved {saved:%Y-%m-%d %H:%M} UTC")
    except (TypeError, ValueError):
        problems.append("no save time")
    return problems


def _rows(supabase) -> list[dict]:
    """Every asset's last 40 bar dates, a page at a time (sql/2026-12-22_price_health_faster.sql)."""
    out, after = [], ""
    while True:
        page = supabase.rpc("price_health_rows", {"p_bars": 40, "p_after": after, "p_limit": 100}).execute().data or []
        out += page
        if len(page) < 100:
            return out
        after = page[-1]["asset_key"]


def watched(supabase) -> dict:
    """(kind, id) → watchlist name for every asset the worker keeps fresh: on any member's watchlist, or held by a
    funnel. Other stored rows (old, or only news) aren't refreshed by design, so they aren't checked."""
    out = {}
    for p in supabase.table("user_preferences").select("crypto_watchlist,stock_watchlist").execute().data or []:
        for cid, name in (p.get("crypto_watchlist") or {}).items():
            out[("Crypto", str(cid))] = str(name)
        for t, name in (p.get("stock_watchlist") or {}).items():
            out[("Stock", str(t).upper())] = str(name)
    try:
        import funnel_view

        out.update({k: v for k, v in funnel_view.watched_by_funnels(supabase).items() if k not in out})
    except Exception:
        pass
    return out


def mend(supabase, row: dict, label: str | None = None) -> bool:
    """Fetch the asset's prices again and save them with fresh readings. True when saved."""
    import shared_refresh as sr
    from market_store import save_price_frame

    kind, aid = row["kind"], row["asset_id"]
    try:
        frame, err = sr.fetch_bars(kind, aid, sr.PRICE_HISTORY_CAP, label)
        if err or frame is None or len(frame) < 15:
            print(f"  {row['asset_key']} not fetched: {str(err or 'too few bars')[:160]}")   # market data only
            return False
        if not save_price_frame(supabase, kind, aid, frame, with_readings=True):
            print(f"  {row['asset_key']} fetched ({len(frame)} bars) but not saved")
            return False
        return True
    except Exception as exc:
        print(f"  {row['asset_key']} not mended: {type(exc).__name__}: {str(exc)[:160]}")
        return False


def run(supabase, now: datetime | None = None, dry: bool = False) -> dict:
    now = now or datetime.now(timezone.utc)
    keep = watched(supabase)
    try:
        import shared_refresh as sr

        keep = sr.with_crypto_sources(supabase, keep)     # each coin's checked source and symbol, not CoinGecko's word
    except Exception:
        pass
    every = [r for r in _rows(supabase) if r.get("kind") in ("Crypto", "Stock")]
    rows = [r for r in every if (r["kind"], r["asset_id"] if r["kind"] == "Crypto" else str(r["asset_id"]).upper()) in keep]
    bad = {r["asset_key"]: check(r, now) for r in rows}
    bad = {k: v for k, v in bad.items() if v}
    fixed = 0
    if not dry and bad:
        for r in rows:
            if r["asset_key"] in bad and mend(supabase, r, keep.get((r["kind"], r["asset_id"] if r["kind"] == "Crypto" else str(r["asset_id"]).upper()))):
                fixed += 1
        again = {r["asset_key"]: r for r in _rows(supabase)}
        bad = {k: check(again.get(k, {}), now) for k in bad}
        bad = {k: v for k, v in bad.items() if v}
    report = {"checked": len(rows), "not_watched": len(every) - len(rows), "mended": fixed, "problems": [{"asset_key": k, "issues": v} for k, v in sorted(bad.items())]}
    if not dry:
        try:
            supabase.table("price_health_runs").insert({k: report[k] for k in ("checked", "mended", "problems")}).execute()
        except Exception as exc:
            print(f"Price health report not saved: {type(exc).__name__}")
    return report


def told_before(supabase, now: datetime) -> set[tuple[str, str]]:
    """(asset key, problem) pairs already found by a check on the day before (UTC): told then, so not told again
    (9 Dec 2026: the same gap was emailed every day). They stay listed in Admin › System › Price health."""
    start = datetime.combine(now.astimezone(timezone.utc).date(), time(0), tzinfo=timezone.utc)
    try:
        rows = (supabase.table("price_health_runs").select("problems").gte("at", (start - timedelta(days=1)).isoformat())
                .lt("at", start.isoformat()).execute().data or [])
    except Exception:
        return set()
    return {(p.get("asset_key"), i) for r in rows for p in (r.get("problems") or []) for i in (p.get("issues") or [])}


def only_new(report: dict, seen: set[tuple[str, str]]) -> dict:
    """The report with only the problems not already told (an asset stays in if any of its problems is new)."""
    probs = [p for p in report.get("problems") or [] if any((p["asset_key"], i) not in seen for i in p.get("issues") or [])]
    return {**report, "problems": probs}


def tell_admins(supabase, report: dict, send=None, admins=None) -> int:
    """When problems are left after mending: a notification under each admin's bell (and on their phone, when they
    have phone notifications on), and an email. Nothing when all is healthy. Returns how many admins were told."""
    probs = report.get("problems") or []
    if not probs:
        return 0
    import html

    import beta_worker as bw

    try:
        ids = [r["user_id"] for r in (supabase.table("profiles").select("user_id").eq("role", "admin").execute().data or [])]
    except Exception:
        ids = []
    n = len(probs)
    msg = (f"Price health: {n} asset{'s' if n != 1 else ''} still with a problem after mending "
           f"({', '.join(p['asset_key'].split('|', 1)[-1] for p in probs[:5])}{' …' if n > 5 else ''}). See Admin › System.")
    for uid in ids:
        try:
            supabase.table("user_notifications").insert({"user_id": uid, "alert_type": "price_health", "asset_name": "", "asset_symbol": "price_health",
                                                         "message": msg}).execute()
        except Exception:
            pass
    try:
        from email_brand import render_email

        send = send or bw._send_resend
        emails = admins if admins is not None else bw._admin_emails(supabase)
        rows = "<br>".join(html.escape(f"{p['asset_key']}: {'; '.join(p['issues'])}") for p in probs[:40])
        page, plain = render_email("Price health: problems left", [
            f"The daily check looked at {report.get('checked', 0)} price histories and fetched {report.get('mended', 0)} again. "
            f"{n} still {'have' if n != 1 else 'has'} a problem:", rows, "Also in Admin › System › Price health."])
        for e in emails:
            send(e, f"MarketNavi price health: {n} problem{'s' if n != 1 else ''} left", page, plain)
    except Exception as exc:
        print(f"Price health email not sent: {type(exc).__name__}")
    return len(ids)


SECOND_PASS_HOUR = 6        # UTC: the second check of the day (alerts.yml starts one at 02:20 and one at 06:20)


def only_late(problem: dict, now: datetime) -> bool:
    """A stock whose only problem is its newest session: the price source sometimes publishes it hours after New York
    closes (1 Dec 2026: 14 stocks missing it at 02:20 UTC, all there by 03:00). The first check of the day waits for
    the second before telling anyone."""
    key = problem.get("asset_key", "")
    return (key.startswith("Stock|") and len(problem.get("issues") or []) == 1
            and problem["issues"][0] == f"missing {last_finished('Stock', now).isoformat()}")


def to_tell(report: dict, now: datetime) -> dict:
    """What the admins hear about from this check: on the first check, everything but the late newest sessions; on the
    second, only those (the rest was told on the first)."""
    first = now.astimezone(timezone.utc).hour < SECOND_PASS_HOUR
    probs = [p for p in report.get("problems") or [] if only_late(p, now) != first]
    return {**report, "problems": probs}


# 19 Dec 2026: Yahoo's daily series for cocoa futures (CC=F) came back as one row for every range while its hourly bars
# and the single contracts were fine. Telling that apart took a throwaway branch (which the daily check can't delete);
# the probe now tries the other ranges, the hourly bars and the next contracts itself when the daily series is short.
PROBE_RANGES = ({"period": "1y"}, {"period": "max"}, {"start": "2026-01-01"}, {"period": "1y", "interval": "1wk"},
                {"period": "1mo", "interval": "1h"})
_MONTH_CODES = "FGHJKMNQUVXZ"


def next_contracts(ticker: str, exchange: str | None, today=None, months: int = 6) -> list[str]:
    """For a continuous future such as CC=F, the contracts of the next `months` months as Yahoo names them (CCH27.NYB:
    root, month code, year, the exchange Yahoo gives for the continuous ticker). Months a market doesn't trade return
    nothing, which the probe shows as 0 rows."""
    if not ticker.endswith("=F") or not exchange:
        return []
    root = ticker[:-2]
    today = today or datetime.now(timezone.utc).date()
    out, y, m = [], today.year, today.month
    for _ in range(months):
        m += 1
        if m > 12:
            y, m = y + 1, 1
        out.append(f"{root}{_MONTH_CODES[m - 1]}{y % 100:02d}.{exchange}")
    return out


def probe_ranges(yf, ticker: str, today=None) -> list[str]:
    """When the daily series is short: what other ranges, the hourly bars and the next contracts give (market data)."""
    lines = []
    try:
        exchange = (yf.Ticker(ticker).history_metadata or {}).get("exchangeName")
    except Exception:
        exchange = None
    for label, sym, kw in [(str(kw), ticker, kw) for kw in PROBE_RANGES] + \
            [(alt, alt, {"period": "1mo"}) for alt in next_contracts(ticker, exchange, today)]:
        try:
            h = yf.Ticker(sym).history(**kw)
            last = f", last {h.index[-1]}, close {h['Close'].iloc[-1]}" if len(h) else ""
            lines.append(f"  TRY {label}: {len(h)} rows{last}")
        except Exception as exc:
            lines.append(f"  TRY {label}: {type(exc).__name__} {str(exc)[:120]}")
    return lines


def probe(supabase, ticker: str) -> None:
    """What the price source gives for one stock right now, beside what is stored (market data only)."""
    import yfinance as yf
    from market_store import asset_market_key, frame_from_row, load_shared_market

    raw = yf.Ticker(ticker).history(period="1mo")
    print(f"Source rows for {ticker}: {len(raw)}; last 5:")
    print(raw.tail(5)[["Open", "Close", "Volume"]].to_string())
    if len(raw) < 15:
        for line in probe_ranges(yf, ticker):
            print(line)
    if ticker.endswith("=F"):                     # the fallback for a short daily series, beside Yahoo's own rows
        import data_fetchers

        try:
            built = data_fetchers.daily_from_hourly(yf.Ticker(ticker).history(period="1mo", interval="1h"), raw.index.tz)
            print("  Daily bars from hourly ones, last 5:\n" + built.tail(5)[["Open", "High", "Low", "Close", "Volume"]].to_string())
        except Exception as exc:
            print(f"  Daily bars from hourly ones not made: {type(exc).__name__}: {str(exc)[:160]}")
    try:                                          # the same source's finer bars and quote, when its daily row is blank
        t = yf.Ticker(ticker)
        fine = t.history(period="5d", interval="5m", prepost=False)
        if fine.empty:
            raise ValueError("no 5-minute bars")
        for day, g in fine.groupby(fine.index.date):
            done = g.dropna(subset=["Close"])
            if len(done):
                print(f"  5-minute bars {day}: {len(done)} of {len(g)} priced, {done.index[0]:%H:%M}-{done.index[-1]:%H:%M}, "
                      f"open {done['Open'].iloc[0]:.4f} high {done['High'].max():.4f} low {done['Low'].min():.4f} "
                      f"close {done['Close'].iloc[-1]:.4f} volume {done['Volume'].sum():.0f}")
                if done.index[-1].hour >= 17:        # trades past New York's 17:00: which time does the daily bar close at?
                    print("    last price before " + ", ".join(
                        f"{h}:00 {done['Close'][done.index.hour < h].iloc[-1]:.4f}" for h in (15, 16, 17, 18, 20)
                        if (done.index.hour < h).any()))
        m = t.history_metadata or {}
        print(f"  Quote: {m.get('regularMarketPrice')} at {m.get('regularMarketTime')}, day high {m.get('regularMarketDayHigh')}, "
              f"low {m.get('regularMarketDayLow')}, volume {m.get('regularMarketVolume')}, exchange {m.get('exchangeName')}")
    except Exception as exc:
        print(f"  Finer bars not read: {type(exc).__name__}: {str(exc)[:160]}")
    import chart_data                             # what the app makes of it: the saved prices and the daily chart
    import data_fetchers

    for name, got in (("prices", data_fetchers.fetch_stock_data(ticker, "3mo")[0]),
                      ("chart", chart_data._yahoo_fetch(ticker, "1d", None, "3mo")[0])):
        print(f"App's {name}, last 3: {[(str(i)[:10], *(round(float(v), 4) for v in r)) for i, r in zip(got.index[-3:], got.tail(3).to_numpy())]}")
    key = asset_market_key("Stock", ticker)
    frame = frame_from_row(load_shared_market(supabase, [key]).get(key))
    if frame is None or "close" not in getattr(frame, "columns", []):      # a futures contract or a ticker the app doesn't keep
        print("Stored rows: none (not kept by the app)")
        return
    print(f"Stored rows: {len(frame)}; last 8: {[(str(i)[:10], round(float(c), 4)) for i, c in zip(frame.index[-8:], frame['close'].iloc[-8:])]}")


def probe_crypto(supabase, coin_id: str) -> None:
    """What each crypto price source gives for one coin right now, beside what is stored (market data only)."""
    import binance_data as bn
    import data_fetchers as df_
    import shared_refresh as sr
    from market_store import asset_market_key, frame_from_row, load_shared_market

    coin_id = coin_id.lower()
    rows = supabase.table("crypto_universe").select("coin_id, symbol, pair, included").eq("coin_id", coin_id).execute().data
    print(f"Universe row for {coin_id}: {rows}")
    try:
        print(f"CoinGecko symbol: {df_._coingecko_symbol(coin_id)}")
    except Exception as exc:
        print(f"CoinGecko symbol: {type(exc).__name__}: {exc}")
    print(f"Yahoo ticker known: {df_.YAHOO_TICKER_BY_ID.get(coin_id) or df_.YF_BY_COINGECKO_ID.get(coin_id)}")
    pairs = bn.trading_pairs()
    sym = str((rows or [{}])[0].get("symbol") or "").upper()
    print(f"Binance pairs read: {len(pairs)}; pair for {sym or '?'}: {pairs.get(sym)}")
    labelled = sr.with_crypto_sources(supabase, {("Crypto", coin_id): coin_id})
    print(f"Name after sources: {labelled}; known pair: {bn.KNOWN_PAIRS.get(coin_id, 'not registered')}")
    frame, err = sr.fetch_bars("Crypto", coin_id, 200, labelled.get(("Crypto", coin_id)))
    print(f"Fetch: {len(frame)} rows, error: {err}; last 3: {frame.tail(3)[['close']].to_dict() if len(frame) else None}")
    key = asset_market_key("Crypto", coin_id)
    row = load_shared_market(supabase, [key]).get(key) or {}
    stored = frame_from_row(row)
    print(f"Stored rows: {len(stored)}; prices_updated_at: {row.get('prices_updated_at')}; last 3: "
          f"{[(str(i)[:10], float(c)) for i, c in zip(stored.index[-3:], stored['close'].iloc[-3:])] if len(stored) else []}")


def main() -> None:
    from supabase import create_client

    supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    if "--probe" in sys.argv and sys.argv[sys.argv.index("--probe") + 1].lower().startswith("crypto:"):
        probe_crypto(supabase, sys.argv[sys.argv.index("--probe") + 1].split(":", 1)[1])
        return
    if "--probe" in sys.argv:
        probe(supabase, sys.argv[sys.argv.index("--probe") + 1].upper())
        return
    now = datetime.now(timezone.utc)
    r = run(supabase, now=now, dry="--dry" in sys.argv)
    if "--dry" not in sys.argv:
        # No email or bell (9 Dec 2026, Angus): what the repair can't fix goes to the daily admin check, which fixes it
        # in the code and notes the fix in Admin › System (ops/self_heal.json). tell_admins stays for a manual run.
        if now.hour < SECOND_PASS_HOUR and any(only_late(p, now) for p in r["problems"]):
            print(f"Newest session not yet published for some stocks: checked again after 0{SECOND_PASS_HOUR}:20 UTC before anyone is told")
    print(f"Price health: {r['checked']} watched assets checked ({r['not_watched']} stored but not watched, so not kept fresh), "
          f"{r['mended']} fetched again, {len(r['problems'])} still with problems")
    for p in r["problems"][:40]:                  # market assets only (no member data)
        print(f"  {p['asset_key']}: {'; '.join(p['issues'])}")


if __name__ == "__main__":
    main()
