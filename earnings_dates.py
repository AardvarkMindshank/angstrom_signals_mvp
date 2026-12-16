"""
📅 A share's next earnings report, as it was known on a given day (phase 5 C2, 16 Dec 2026).

Rules: docs/research/phase5_c2_earnings_plan_2026-12-16.md (cleared by the trader and quant reviewers) and the brief
docs/research/phase5_rules_brief_2026-12-14.md section 4.

- Past reports: data/earnings_8k.csv.gz, the SEC's 8-K item 2.02 filings. Report day = the New York date of the SEC
  acceptance time; 8-K/A amendments dropped; filings within 45 days of each other are one quarter, whose report is the
  group's LAST filing (a preliminary result or profit warning comes first); report time from the acceptance time
  (before 10:00 New York: before the open; to 16:00: during the session; after: after the close).
- A filing is KNOWN on day X only if accepted before 16:00 New York on X.
- Before the live recorder (14 Dec 2026) the next report is ESTIMATED: last year's same-quarter report + 364 days,
  with last year's report time. A candidate estimate e counts on X when X - 45 days <= e <= X + 120 days; its quarter
  has reported when a filing known on X lies within 21 days of e. An estimate whose reaction day has come with no
  filing is OVERDUE ("due any day") for up to 45 days. Actual reports are never treated as known in advance.
- From 14 Dec 2026 the recorder's rows (earnings_dates_seen, Yahoo's next date as seen each day) are used: a
  confirmed date wins; an estimated Yahoo date more than 7 days from the cadence estimate gives the earlier of the two.
- The reaction day: after the close on D -> the next trading day (Friday -> Monday, holidays skipped); before the
  open, during the session or unknown time -> D.
"""

from __future__ import annotations

import gzip
import io
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
FILE = Path(__file__).resolve().parent / "data" / "earnings_8k.csv.gz"
RECORDER_FROM = date(2026, 12, 14)
GROUP_DAYS, WINDOW_BEFORE, WINDOW_AFTER, REPORTED_WITHIN, OVERDUE_DAYS = 45, 45, 120, 21, 45


# ---- New York trading days -------------------------------------------------------------------------------------------
def _easter(y: int) -> date:
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    return date(y, month, (h + l - 7 * m + 114) % 31 + 1)


def _nth(y, month, weekday, n):
    d = date(y, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _last(y, month, weekday):
    d = date(y, month + 1, 1) - timedelta(days=1) if month < 12 else date(y, 12, 31)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def _observed(d: date) -> date:
    return d + timedelta(days=1) if d.weekday() == 6 else d - timedelta(days=1) if d.weekday() == 5 else d


@lru_cache(maxsize=None)
def nyse_holidays(y: int) -> frozenset:
    """NYSE full-day closures for a year (rules, plus the special closures since 2016)."""
    days = {_nth(y, 1, 0, 3), _nth(y, 2, 0, 3), _easter(y) - timedelta(days=2), _last(y, 5, 0), _nth(y, 9, 0, 1),
            _nth(y, 11, 3, 4), _observed(date(y, 7, 4)), _observed(date(y, 12, 25))}
    ny = date(y, 1, 1)
    if ny.weekday() != 5:                       # a Saturday New Year's Day is not made up on the Friday before
        days.add(_observed(ny))
    if y >= 2022:
        days.add(_observed(date(y, 6, 19)))
    days |= {d for d in (date(2018, 12, 5), date(2025, 1, 9)) if d.year == y}   # national days of mourning
    return frozenset(days)


def trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in nyse_holidays(d.year)


def next_trading_day(d: date) -> date:
    d += timedelta(days=1)
    while not trading_day(d):
        d += timedelta(days=1)
    return d


def reaction_day(report: date, when: str) -> date:
    """The first New York session that carries the report's reaction: after the close -> the next trading day;
    otherwise the report day itself (or the next trading day when it isn't one)."""
    if when == "after_close" or not trading_day(report):
        return next_trading_day(report)
    return report


# ---- the SEC history ---------------------------------------------------------------------------------------------------
def _time_of(at: datetime) -> str:
    hm = (at.hour, at.minute)
    return "before_open" if hm < (10, 0) else "during_session" if hm < (16, 0) else "after_close"


@lru_cache(maxsize=1)
def _filings() -> dict:
    """{ticker: [(accepted_at NY, form)]} from the SEC file, oldest first."""
    import csv
    out: dict = {}
    if not FILE.exists():
        return out
    with gzip.open(FILE, "rt") as fh:
        for r in csv.DictReader(fh):
            if (r.get("form") or "8-K") != "8-K":
                continue
            try:
                at = datetime.fromisoformat(r["accepted_at"].replace("Z", "+00:00")).astimezone(NY)
            except ValueError:
                continue
            out.setdefault(r["ticker"].upper(), []).append(at)
    return {t: sorted(v) for t, v in out.items()}


@lru_cache(maxsize=50000)
def reports(ticker: str, day: date | None = None) -> tuple:
    """Kept reports, oldest first: ((report day, report time, accepted_at), ...), one per quarter, built ONLY from the
    filings public by the close of `day` (all filings when day is None), so a later filing can never change the past.
    The report time is the filing's own (16 Dec 2026: overriding it with the share's usual time was checked against
    the opening gaps and was right in only 13 of 52 cases, so the filing time stands)."""
    filings = [at for at in _filings().get(str(ticker).upper(), []) if day is None or _known(at, day)]
    groups: list[list[datetime]] = []
    for at in filings:
        if groups and (at.date() - groups[-1][-1].date()).days < GROUP_DAYS:
            groups[-1].append(at)
        else:
            groups.append([at])
    return tuple((g[-1].date(), _time_of(g[-1]), g[-1]) for g in groups)


def _known(at: datetime, day: date) -> bool:
    """Public by the close of `day` (accepted before 16:00 New York that day, or earlier)."""
    return at.date() < day or (at.date() == day and (at.hour, at.minute) < (16, 0))


def estimate(ticker: str, day: date) -> dict:
    """The next report as known on `day` from the SEC history alone (no live data)."""
    reps = reports(ticker, day)
    if not reps:
        return {"unknown": "no SEC report history for this share (the signal covers S&P 500 shares)"}
    # every filing known on the day, kept or not (a preliminary counts as "reported" only near the estimate)
    filed = [at.date() for at in _filings().get(str(ticker).upper(), []) if _known(at, day)]
    cands = []
    for d, t, at in reps:
        e = d + timedelta(days=364)
        if not (day - timedelta(days=WINDOW_BEFORE) <= e <= day + timedelta(days=WINDOW_AFTER)):
            continue
        if any(abs((f - e).days) <= REPORTED_WITHIN for f in filed):
            continue                                  # this quarter has reported
        cands.append((e, t))
    if not cands:
        return {"unknown": "no report for the same quarter a year earlier to estimate from"}
    e, t = min(cands)
    react = reaction_day(e, t)
    if react <= day:
        if (day - react).days > OVERDUE_DAYS:
            return {"unknown": "the report is more than 45 days late against last year's timing; no estimate"}
        return {"date": e, "time": t, "estimated": True, "overdue": True, "reaction": react}
    return {"date": e, "time": t, "estimated": True, "overdue": False, "reaction": react}


def last_report(ticker: str, day: date) -> dict | None:
    """The newest report public by the close of `day`, with its reaction day (for days_since_report)."""
    known = list(reports(ticker, day))
    if not known:
        return None
    d, t, _at = known[-1]
    return {"date": d, "time": t, "reaction": reaction_day(d, t)}


def next_report(ticker: str, day: date, live: dict | None = None) -> dict:
    """The answer on `day`. live: the recorder's newest row seen on or before `day` ({report_date, report_time,
    state}), used from RECORDER_FROM on."""
    est = estimate(ticker, day)
    if live and day >= RECORDER_FROM and live.get("report_date"):
        d = date.fromisoformat(str(live["report_date"])[:10])
        t = live.get("report_time") or "unknown"
        confirmed = live.get("state") == "confirmed"
        if not confirmed and est.get("date") and abs((d - est["date"]).days) > 7 and est["date"] < d:
            d, t = est["date"], est["time"]
        react = reaction_day(d, t)
        if react > day:
            return {"date": d, "time": t, "estimated": not confirmed, "overdue": False, "reaction": react}
    return est


def answer(ticker: str, day: date, live: dict | None = None) -> dict:
    """days_to_report (to the reaction day; None when overdue or unknown), days_since_report, and the details."""
    n = next_report(ticker, day, live)
    last = last_report(ticker, day)
    out = {"days_since_report": (day - last["reaction"]).days if last and last["reaction"] <= day else None}
    if "unknown" in n:
        return {**out, "unknown": n["unknown"]}
    out.update({"report_date": n["date"], "report_time": n["time"], "estimated": n["estimated"],
                "overdue": n["overdue"], "reaction": n["reaction"],
                "days_to_report": None if n["overdue"] else (n["reaction"] - day).days})
    return out


_LIVE: dict = {}


def live_row(ticker: str, day: date) -> dict | None:
    """The recorder's newest row for the share seen on or before `day` (earnings_dates_seen), from 14 Dec 2026; None
    before that, or without database access (studies, certification)."""
    import os
    if day < RECORDER_FROM:
        return None
    url, key = os.getenv("SUPABASE_URL", "").rstrip("/"), os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not (url and key):
        return None
    k = (str(ticker).upper(), day)
    if k not in _LIVE:
        try:
            import requests
            r = requests.get(f"{url}/rest/v1/earnings_dates_seen", timeout=20, params={
                "select": "report_date,report_time,state", "ticker": f"eq.{k[0]}", "seen_on": f"lte.{day.isoformat()}",
                "report_date": "not.is.null", "order": "seen_on.desc", "limit": "1"},
                headers={"apikey": key, "Authorization": f"Bearer {key}"})
            rows = r.json() if r.ok else []
            _LIVE[k] = rows[0] if rows else None
        except Exception:                                  # noqa: BLE001 (the SEC estimate still answers)
            _LIVE[k] = None
    return _LIVE[k]
