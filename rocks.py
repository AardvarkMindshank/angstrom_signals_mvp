"""
Rocks: scheduled, dated events that can move a price sharply, and when "Rocks ahead" shows for them (phase 5 C1,
16 Dec 2026; rules: docs/research/phase5_rules_brief_2026-12-14.md section 4).

Scope: whole-market rocks (Fed, CPI, jobs) stay in macro_calendar.storm_warning (Tides, briefings, George). This module
gives an ASSET's own rocks: the central bank of each currency it trades in (not the Fed, which is whole-market).
Earnings join here with C2, once dates carry a confirmed state and a report time.

The warning window, the same for every kind:
- the reaction moment R is the event itself when the asset's market is open then, otherwise the next open after it
  (a decision after Tuesday's close reacts at Wednesday's open);
- the warning starts at 00:00 (market time) of the last trading day before R's day, so a member can act before that
  close, and ends at R. It never runs on after an in-session event has happened (Angus, 11 Dec 2026).
Markets: US shares on New York hours; forex, commodities and crypto on UTC days (forex and commodities shut from Friday
22:00 to Sunday 22:00 UTC; crypto never); shares listed abroad on UTC weekdays (their exchanges' hours aren't held).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import central_banks

NY = ZoneInfo("America/New_York")
UTC = timezone.utc


def _market(asset_id: str, kind: str) -> str:
    if kind == "crypto":
        return "crypto"
    t = str(asset_id or "").upper()
    if t.endswith("=X") or t == "DX-Y.NYB":
        return "forex"
    if t.endswith("=F"):
        return "commodity"
    if t in central_banks.INDEX_CURRENCY or ("." in t and t.rsplit(".", 1)[1] in central_banks.SUFFIX_CURRENCY):
        return "abroad"          # a share on another exchange: its hours aren't in our calendar, so UTC weekdays
    return "equity"


def _ny_holidays() -> set:
    try:
        from signal_library import market_hours
        return set(market_hours.US_HOLIDAYS)
    except Exception:
        return set()


def _ny_trading_day(d) -> bool:
    return d.weekday() < 5 and d.isoformat() not in _ny_holidays()


def _is_open(market: str, at: datetime) -> bool:
    if market == "crypto":
        return True
    if market == "equity":
        local = at.astimezone(NY)
        return _ny_trading_day(local.date()) and (9, 30) <= (local.hour, local.minute) < (16, 0)
    if market == "abroad":                     # weekdays, any hour (we don't hold foreign exchange hours)
        return at.astimezone(UTC).weekday() < 5
    u = at.astimezone(UTC)                     # forex, commodities: shut Fri 22:00 - Sun 22:00 UTC
    wd, h = u.weekday(), u.hour
    return not (wd == 5 or (wd == 4 and h >= 22) or (wd == 6 and h < 22))


def reaction_moment(market: str, event: datetime) -> datetime:
    """The event if the market is open then, else the next open after it."""
    if _is_open(market, event):
        return event
    if market == "equity":
        local = event.astimezone(NY)
        d = local.date() if (local.hour, local.minute) < (9, 30) else local.date() + timedelta(days=1)
        while not _ny_trading_day(d):
            d += timedelta(days=1)
        return datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY).astimezone(UTC)
    if market == "abroad":                     # next weekday, 00:00 UTC
        d = event.astimezone(UTC).date() + timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
        return datetime(d.year, d.month, d.day, tzinfo=UTC)
    u = event.astimezone(UTC)                  # forex, commodities: Sunday 22:00 UTC
    days = (6 - u.weekday()) % 7
    sunday = (u + timedelta(days=days)).replace(hour=22, minute=0, second=0, microsecond=0)
    return sunday if sunday > u else sunday + timedelta(days=7)


def warning_window(market: str, event: datetime) -> tuple[datetime, datetime]:
    """(start, end) of Rocks ahead for one event on one market."""
    r = reaction_moment(market, event)
    if market == "equity":
        d = r.astimezone(NY).date() - timedelta(days=1)
        while not _ny_trading_day(d):
            d -= timedelta(days=1)
        return datetime(d.year, d.month, d.day, tzinfo=NY).astimezone(UTC), r
    day = r.astimezone(UTC)
    if market in ("forex", "commodity") and day.weekday() == 6:    # forex reopening on Sunday evening: its trading day is Monday's
        day = day + timedelta(days=1)
    d = day.date() - timedelta(days=1)
    if market != "crypto":
        while d.weekday() >= 5:
            d -= timedelta(days=1)
    return datetime(d.year, d.month, d.day, tzinfo=UTC), r


def own_banks(asset_id: str, kind: str = "equity") -> list[str]:
    """The banks of the currencies the asset trades in, when one of them isn't the dollar: EURJPY -> ECB, BoJ;
    USDJPY -> Fed, BoJ (the Fed is that pair's own bank); 7203.T -> BoJ. US shares, crypto and commodities trade
    only in dollars, so none: their Fed stays a whole-market rock (Tides, briefings)."""
    cur, _missing = central_banks.currencies_of(asset_id, kind)
    if all(c == "USD" for c in cur):
        return []
    return [b for b in dict.fromkeys(central_banks.bank_of(c) for c in cur) if b]


def asset_rocks(asset_id: str, kind: str = "equity", now: datetime | None = None,
                ahead_days: int | None = 14) -> list[dict]:
    """The asset's own banks' next decisions (own_banks), each with its warning window and whether Rocks ahead is on
    now; ahead_days limits how far ahead (None: no limit). Uses the dates as known today (moves only once public)."""
    now = now or datetime.now(UTC)
    market = _market(asset_id, kind)
    out = []
    for bank in own_banks(asset_id, kind):
        probe = central_banks.next_decision(bank, now.astimezone(UTC).date() - timedelta(days=1))
        if "date" in probe and warning_window(market, central_banks.decision_time_utc(bank, probe["date"]))[1] <= now:
            probe = central_banks.next_decision(bank, probe["date"] + timedelta(days=1))   # happened: the one after
        if "date" not in probe:
            out.append({"bank": bank, "name": central_banks.name(bank), "unknown": probe["unknown"]})
            continue
        at = central_banks.decision_time_utc(bank, probe["date"])
        if ahead_days is not None and at - now > timedelta(days=ahead_days):
            continue
        start, end = warning_window(market, at)
        out.append({"bank": bank, "name": central_banks.name(bank), "at": at, "warn_from": start, "warn_to": end,
                    "warning": start <= now < end})
    return out


def box(asset_id: str, kind: str = "equity", now: datetime | None = None) -> dict | None:
    """The asset page's "Next rate decision" box (Angus approved the design, 16 Dec 2026), or None for an asset whose
    only bank is the Fed. warning: Rocks ahead is on for the soonest decision(s). Times are UTC; the page shows them
    in the member's own time zone."""
    now = now or datetime.now(UTC)
    rocks = asset_rocks(asset_id, kind, now, ahead_days=None)
    if not rocks:
        return None
    known = sorted((r for r in rocks if "at" in r), key=lambda r: r["at"])
    # the soonest day's decisions, plus any other whose warning is already on (EURJPY on 17 Dec 2026: ECB that day and
    # the Bank of Japan the next morning are both in their windows), so the page and the watchlist rock agree
    soon = [r for r in known if r["at"].date() == known[0]["at"].date() or r["warning"]] if known else []
    return {"warning": any(r["warning"] for r in soon),
            "next": [{"bank": r["bank"], "name": r["name"], "at": r["at"].isoformat(),
                      "approx": bool(central_banks.table()["banks"][r["bank"]].get("time_note"))} for r in soon],
            "unknown": [{"bank": r["bank"], "name": r["name"], "why": r["unknown"]} for r in rocks if "unknown" in r],
            "no_bank": central_banks.currencies_of(asset_id, kind)[1]}


def watch_rock(asset_id: str, kind: str = "equity", now: datetime | None = None) -> dict | None:
    """The watchlist's small rock: the asset's own bank decision(s) while Rocks ahead is on, else None."""
    on = sorted((r for r in asset_rocks(asset_id, kind, now, ahead_days=7) if r.get("warning")), key=lambda r: r["at"])
    return {"names": [r["name"] for r in on], "at": [r["at"].isoformat() for r in on]} if on else None
