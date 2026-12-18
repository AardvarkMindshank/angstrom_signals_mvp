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
# The one-off file (data/earnings_8k.csv.gz, to mid-December 2026) is all that studies, replays and certification ever
# read. LIVE answers (the service and the live signal; live=True) also read the twice-daily SEC reads in the database
# (sec_earnings_filings, from SEC_FROM; plan docs/research/phase5_c2_sec_daily_plan_2026-12-16.md): a filing counts on
# day X only if the SEC accepted it before 16:00 New York on X AND our read had seen it by the end of X, so an answer
# for a past day never changes when it is worked out again later.
SEC_FROM = date(2026, 12, 16)        # the file ends on 15 Dec 2026
DB_REFRESH_SECONDS = 15 * 60          # with the engine's own 15-minute cache, a new filing shows live within 30 minutes
CHECK_DAYS = 7                        # sec_reads rows held in memory; an older day's reads are looked up when asked
# The live switch: only processes that act on today's data set this (the service, the funnel runner); inside them any
# answer that isn't a replay reads the database too (safe for past days: rows count from when they were first seen).
# Set studies, Group histories run as jobs and any other script read the SEC file alone, like replays and certification.
# Replays of days after the file's end therefore can't see later reports (a known limit, docs/design/point_in_time.md).
LIVE = False


def _time_of(at: datetime) -> str:
    hm = (at.hour, at.minute)
    return "before_open" if hm < (10, 0) else "during_session" if hm < (16, 0) else "after_close"


@lru_cache(maxsize=1)
def _file_filings() -> dict:
    """{ticker: [(accepted_at NY, None, accession)]} from the SEC file (8-K only), oldest first."""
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
            out.setdefault(r["ticker"].upper(), []).append((at, None, r.get("accession") or ""))
    return {t: sorted(v) for t, v in out.items()}


def covered(ticker: str) -> bool:
    """Whether this share gets earnings answers at all (18 Dec 2026): it is in the SEC earnings file, or (live) the
    twice-daily SEC reads cover it, which takes in shares added to the S&P 500 after the file was made. Funds and
    shares outside the index never get an answer, so a Group skips the member for them instead of reading Unknown.
    With no file at all, every share counts as covered, so the signal's own Unknown shows (a missing file must never
    quietly switch every earnings rule off)."""
    t = str(ticker or "").upper()
    file = _file_filings()
    if not file or t in file:
        return True
    if LIVE:
        _db_refresh()
        return t in _DB["checks"] or t in _DB["filings"]
    return False


_DB: dict = {"read_at": None, "version": 0, "filings": {}, "checks": {}}


def _db_get(table: str, params: list) -> list | None:
    """All rows of a database read, a page at a time; None when it failed."""
    import os
    url, key = os.getenv("SUPABASE_URL", "").rstrip("/"), os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not (url and key):
        return None
    import requests
    rows, start = [], 0
    while True:
        r = requests.get(f"{url}/rest/v1/{table}", params=params, timeout=20,
                         headers={"apikey": key, "Authorization": f"Bearer {key}", "Range": f"{start}-{start + 999}"})
        if not r.ok:
            return None
        page = r.json()
        rows += page
        if len(page) < 1000:
            return rows
        start += 1000


_LOCK = __import__("threading").Lock()


def _db_refresh() -> None:
    """The database SEC filings and successful reads, read again every 15 minutes (a failed read keeps the last good
    copy; with none, live answers fall back to the file and every share counts as not checked). One thread reads;
    the first load makes the others wait, a later refresh lets them use the copy they have."""
    now = datetime.now(NY)
    if _DB["read_at"] and (now - _DB["read_at"]).total_seconds() < DB_REFRESH_SECONDS:
        return
    first = _DB["version"] == 0 and not _DB.get("loaded")
    if not _LOCK.acquire(blocking=first):
        return
    try:
        if _DB["read_at"] and (datetime.now(NY) - _DB["read_at"]).total_seconds() < DB_REFRESH_SECONDS:
            return
        _db_load(now)
        # a first load that failed is tried again after a minute, not 15 (every share would read "not checked")
        _DB["read_at"] = now if _DB.get("loaded") else now - timedelta(seconds=DB_REFRESH_SECONDS - 60)
    finally:
        _LOCK.release()


def _db_load(now: datetime) -> None:
    try:
        # only filings that can count: first seen from SEC_FROM (the file covers everything before)
        f = _db_get("sec_earnings_filings", [("select", "accession,ticker,form,accepted_at,first_seen_at"),
                                             ("form", "eq.8-K"), ("accepted_at", "gte.2026-11-01"),
                                             ("order", "accession")])
        c = _db_get("sec_reads", [("select", "ticker,read_at"), ("order", "ticker,read_on"),
                                 ("read_on", f"gte.{(now.date() - timedelta(days=CHECK_DAYS)).isoformat()}")])
    except Exception:                                           # noqa: BLE001
        return
    if f is None or c is None:
        return
    filings: dict = {}
    for r in f:
        try:
            at = datetime.fromisoformat(str(r["accepted_at"]).replace("Z", "+00:00")).astimezone(NY)
            seen = datetime.fromisoformat(str(r["first_seen_at"]).replace("Z", "+00:00")).astimezone(NY)
        except (TypeError, ValueError):
            continue
        filings.setdefault(str(r["ticker"]).upper(), []).append((at, seen, r["accession"]))
    checks: dict = {}
    for r in c:
        try:
            checks.setdefault(str(r["ticker"]).upper(), []).append(
                datetime.fromisoformat(str(r["read_at"]).replace("Z", "+00:00")).astimezone(NY))
        except (TypeError, ValueError):
            continue
    _DB["loaded"] = True
    _DB["checks_from"] = now.date() - timedelta(days=CHECK_DAYS)   # set on every good load, empty tables included
    if filings != _DB["filings"] or checks != _DB["checks"]:
        _DB.update(filings=filings, checks={t: sorted(v) for t, v in checks.items()}, version=_DB["version"] + 1)


_OLD_CHECKS: dict = {}
_FAILED: dict = {}


def _failed_recently(key, mark: bool = False) -> bool:
    """A database lookup that failed is not tried again for a minute (a slow database must not hang a page)."""
    import time
    if mark:
        _FAILED[key] = time.monotonic()
        return True
    return time.monotonic() - _FAILED.get(key, -1e9) < 60


def _checks(ticker: str, day: date) -> list:
    """The share's successful SEC read times near `day`: from memory for recent days, else looked up once (so an
    older day's answer is the same when worked out again)."""
    t = str(ticker).upper()
    start = day - timedelta(days=1)                     # checked() looks from 16:00 on the trading day before
    while not trading_day(start):
        start -= timedelta(days=1)
    if _DB.get("checks_from") and start >= _DB["checks_from"]:
        return _DB["checks"].get(t, [])
    k = (t, day)
    if k not in _OLD_CHECKS:
        try:
            rows = None if _failed_recently(("checks", t)) else _db_get(
                "sec_reads", [("select", "read_at"), ("ticker", f"eq.{t}"), ("order", "read_on"),
                              ("read_on", f"gte.{(day - timedelta(days=7)).isoformat()}"),
                              ("read_on", f"lte.{(day + timedelta(days=1)).isoformat()}")])
        except Exception:                                       # noqa: BLE001
            rows = None
        if rows is None:
            _failed_recently(("checks", t), mark=True)
            return []                                           # not kept: tried again after a minute
        got = sorted(datetime.fromisoformat(str(r["read_at"]).replace("Z", "+00:00")).astimezone(NY) for r in rows)
        if day >= datetime.now(NY).date() - timedelta(days=2):
            return got                                          # a recent day may still get reads: not kept
        _OLD_CHECKS[k] = got
    return _OLD_CHECKS[k]


def _filings(ticker: str, live: bool) -> list:
    """The share's 8-K item 2.02 filings, oldest first: the file, plus (live only) the database reads not already in
    it (matched by the SEC's accession number)."""
    t = str(ticker).upper()
    base = _file_filings().get(t, [])
    if not live:
        return base
    _db_refresh()
    have = {a for _, _, a in base if a}
    return sorted(base + [x for x in _DB["filings"].get(t, []) if x[2] not in have], key=lambda x: (x[0], x[2]))


def _end_of(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=NY) + timedelta(days=1)


def _seen_by(x: tuple, day: date) -> bool:
    """Public by the close of `day` and, for a database row, read by us by the end of `day`."""
    return _known(x[0], day) and (x[1] is None or x[1] < _end_of(day))


def checked(ticker: str, day: date, live: bool, end_of_day: bool = False) -> bool:
    """Is the share's report history up to date for `day`? Studies and days before SEC_FROM: the file is the whole
    truth. Live, during the day (the share page): a successful read of this share since 16:00 New York on the trading
    day before. Live, the day's closing answer (the signal, end_of_day): a read at or after 16:00 on the day itself,
    so every filing accepted by the close is in (quant review). Either way seen by the end of `day`."""
    if not live or day < SEC_FROM:
        return True
    _db_refresh()
    prev = day - timedelta(days=1)
    while not trading_day(prev):
        prev -= timedelta(days=1)
    base = day if end_of_day else prev
    since = datetime(base.year, base.month, base.day, 16, 0, tzinfo=NY)
    return any(since <= s < _end_of(day) for s in _checks(ticker, day))


def reports(ticker: str, day: date | None = None, live: bool = False) -> tuple:
    """Kept reports, oldest first: ((report day, report time, accepted_at), ...), one per quarter, built ONLY from the
    filings public by the close of `day` (all filings when day is None), so a later filing can never change the past.
    The report time is the filing's own (16 Dec 2026: overriding it with the share's usual time was checked against
    the opening gaps and was right in only 13 of 52 cases, so the filing time stands)."""
    if live:
        _db_refresh()                                  # before reading the version the cache keys on
    return _reports(str(ticker).upper(), day, live, _DB["version"] if live else 0)


@lru_cache(maxsize=50000)
def _reports(ticker: str, day, live: bool, version: int) -> tuple:
    filings = [x[0] for x in _filings(ticker, live) if day is None or _seen_by(x, day)]
    groups: list[list[datetime]] = []
    for at in filings:
        if groups and (at.date() - groups[-1][-1].date()).days < GROUP_DAYS:
            groups[-1].append(at)
        else:
            groups.append([at])
    return tuple((g[-1].date(), _time_of(g[-1]), g[-1]) for g in groups)


def _known(at: datetime, day: date) -> bool:
    """Public by the close of `day` (accepted before 16:00 New York on X, or earlier)."""
    return at.date() < day or (at.date() == day and (at.hour, at.minute) < (16, 0))


def estimate(ticker: str, day: date, live: bool = False) -> dict:
    """The next report as known on `day` from the SEC history alone (no Yahoo data)."""
    if live:
        _db_refresh()
    reps = reports(ticker, day, live)
    if not reps:
        return {"unknown": "no SEC report history for this share (the signal covers S&P 500 shares)"}
    # every filing known on the day, kept or not (a preliminary counts as "reported" only near the estimate)
    filed = [x[0].date() for x in _filings(ticker, live) if _seen_by(x, day)]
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


def last_report(ticker: str, day: date, live: bool = False) -> dict | None:
    """The newest report public by the close of `day`, with its reaction day (for days_since_report)."""
    known = list(reports(ticker, day, live))
    if not known:
        return None
    d, t, _at = known[-1]
    return {"date": d, "time": t, "reaction": reaction_day(d, t)}


def next_report(ticker: str, day: date, live_row: dict | None = None, *, live: bool = False, rules: int = 1) -> dict:
    """The answer on `day`. live_row: Yahoo's newest row seen on or before `day` ({report_date, report_time, state}),
    used from RECORDER_FROM on. rules=2 (dates.earnings@2, 16 Dec 2026, trader review): a confirmed date is kept
    through its own reaction day (days_to_report 0), so it never turns into "due any day" on the day it lands; overdue
    starts only on the trading day after."""
    est = estimate(ticker, day, live)
    if live_row and day >= RECORDER_FROM and live_row.get("report_date"):
        d = date.fromisoformat(str(live_row["report_date"])[:10])
        t = live_row.get("report_time") or "unknown"
        confirmed = live_row.get("state") == "confirmed"
        if not confirmed and est.get("date") and abs((d - est["date"]).days) > 7 and est["date"] < d:
            d, t = est["date"], est["time"]
        react = reaction_day(d, t)
        last = last_report(ticker, day, live) if rules >= 2 else None
        reported = last is not None and abs((last["date"] - d).days) <= REPORTED_WITHIN
        if react > day or (rules >= 2 and confirmed and react == day and not reported):
            return {"date": d, "time": t, "estimated": not confirmed, "overdue": False, "reaction": react}
    return est


def answer(ticker: str, day: date, live_row: dict | None = None, *, live: bool = False, rules: int = 1,
           end_of_day: bool = False) -> dict:
    """days_to_report (to the reaction day; None when overdue or unknown), days_since_report, and the details.
    rules=2 also says whether the share's report history was up to date (checked): when it wasn't (live only: the
    day's SEC read failed for it), days_since_report is Unknown (it could count from the quarter before) and an
    overdue answer is kept (a warning is safer than none) but marked unchecked."""
    n = next_report(ticker, day, live_row, live=live, rules=rules)
    last = last_report(ticker, day, live)
    ok = checked(ticker, day, live, end_of_day) if rules >= 2 else True
    out = {"days_since_report": (day - last["reaction"]).days if ok and last and last["reaction"] <= day else None}
    if rules >= 2:
        out["checked"] = ok
        out["last_report"] = last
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
        if _failed_recently(("live",)):
            return None                                    # the database failed a moment ago: don't wait on it again
        try:
            import requests
            r = requests.get(f"{url}/rest/v1/earnings_dates_seen", timeout=20, params={
                "select": "report_date,report_time,state", "ticker": f"eq.{k[0]}", "seen_on": f"lte.{day.isoformat()}",
                "source": "eq.yahoo",
                "report_date": "not.is.null", "order": "seen_on.desc", "limit": "1"},
                headers={"apikey": key, "Authorization": f"Bearer {key}"})
            if not r.ok:
                _failed_recently(("live",), mark=True)
                return None                                # not kept: tried again after a minute
            rows = r.json()
            _LIVE[k] = rows[0] if rows else None
        except Exception:                                  # noqa: BLE001 (the SEC estimate still answers; not kept)
            _failed_recently(("live",), mark=True)
            return None
    return _LIVE[k]


def prefetch_live(tickers, days) -> None:
    """One database call for a whole watchlist: each share's newest Yahoo row seen on or before each of `days`, from
    the last 10 days (the recorder checks every share each weekday). Shares with no row in that span are left for
    live_row to look up on its own."""
    import os
    days = sorted({d for d in days if d >= RECORDER_FROM})
    url, key = os.getenv("SUPABASE_URL", "").rstrip("/"), os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    want = sorted({str(t).upper() for t in tickers if any((str(t).upper(), d) not in _LIVE for d in days)})
    if not (url and key and days and want):
        return
    if _failed_recently(("live",)):
        return
    try:                                                   # paged (the database returns 1,000 rows at most a call)
        rows = _db_get("earnings_dates_seen", [
            ("select", "ticker,seen_on,report_date,report_time,state"), ("ticker", f"in.({','.join(want)})"),
            ("source", "eq.yahoo"), ("report_date", "not.is.null"),
            ("seen_on", f"gte.{(days[0] - timedelta(days=10)).isoformat()}"), ("seen_on", f"lte.{days[-1].isoformat()}"),
            ("order", "seen_on.desc,ticker")])
    except Exception:                                      # noqa: BLE001
        rows = None
    if rows is None:
        _failed_recently(("live",), mark=True)
        return
    if not isinstance(rows, list):
        return
    by: dict = {}
    for row in rows:                                       # newest first
        by.setdefault(str(row["ticker"]).upper(), []).append(row)
    for t, rs in by.items():
        for d in days:
            hit = next((x for x in rs if str(x["seen_on"])[:10] <= d.isoformat()), None)
            if hit:
                _LIVE[(t, d)] = {k: hit[k] for k in ("report_date", "report_time", "state")}
