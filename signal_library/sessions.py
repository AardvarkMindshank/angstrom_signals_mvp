"""
Trading days and session opens for every market (18 Dec 2026, Angus approved the session-based fixes: the day's VWAP,
Session levels and relative volume by time of day). Reviewed by the trader and quant reviewers before it was written.

- Times are exchange local time with daylight saving (zoneinfo), never fixed UTC hours.
- A trading day is the period a market's daily settlement covers:
    crypto       00:00-24:00 UTC
    US shares    09:30-16:00 New York (regular session; early closes from the exchange calendar)
    forex        17:00-17:00 New York; Sunday evening's trading belongs to Monday
    CME energy   18:00-17:00 New York (Brent with them)
    CME metals   18:00-17:00 New York
    CBOT grains  19:00-13:20 Chicago
    ICE softs    each product's day session in New York (cotton opens the evening before)
- The main open is where traders take the opening range: the share market's open, 08:00 London for forex, each
  futures product's day-session open. The UTC day open for crypto is a convention, and is labelled as one.
- Holidays and early closes come from exchange calendars (exchange_calendars: XNYS, CMES, IEPA). A trading day the
  calendar says should have candles but has none is a data fault: session readings are Unknown, never a "prior day"
  that is really two days ago.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time
from functools import lru_cache

import pandas as pd

UTC, NEW_YORK, CHICAGO, LONDON = "UTC", "America/New_York", "America/Chicago", "Europe/London"


@dataclass(frozen=True)
class Session:
    name: str
    tz: str                      # the zone the times below are in
    day_end: time                # the moment one trading day ends and the next begins (local)
    main_open: time | None       # where the opening range starts (local); None: no opening range
    main_open_tz: str            # zone of main_open (forex opens in London)
    calendar: str | None         # exchange_calendars name for holidays and early closes; None: weekends only
    regular_only: bool = False   # shares: only candles inside the regular session count
    open_is_convention: bool = False
    first_open: time | None = None   # local time the trading day's first candle may start (shares: 09:30)
    open_note: str | None = None     # said beside the opening range when its start is a convention (metals)


CRYPTO = Session("crypto", UTC, time(0, 0), time(0, 0), UTC, None, open_is_convention=True)
SHARES = Session("US shares", NEW_YORK, time(16, 0), time(9, 30), NEW_YORK, "XNYS", regular_only=True,
                 first_open=time(9, 30))
FOREX = Session("forex", NEW_YORK, time(17, 0), time(8, 0), LONDON, None)
ENERGY = Session("CME energy", NEW_YORK, time(17, 0), time(9, 0), NEW_YORK, "CMES")
GRAINS = Session("CBOT grains", CHICAGO, time(13, 20), time(8, 30), CHICAGO, "CMES")


# Metals' pit-era opens (08:10-08:25 New York) sit on no 15-minute candle boundary, so their opening range starts at
# 08:30 New York, the first boundary after them and the time US economic figures come out (trader review, 18 Dec 2026).
METALS_RANGE_OPEN = time(8, 30)


def _metal(open_: time) -> Session:
    note = None if open_ == METALS_RANGE_OPEN else (
        f"Metals: the opening range starts at 08:30 New York (the pit open is {open_:%H:%M}, on no candle boundary), "
        "a convention.")
    return Session("CME metals", NEW_YORK, time(17, 0), METALS_RANGE_OPEN, NEW_YORK, "CMES", open_note=note)


def _soft(open_: time, close: time) -> Session:
    return Session("ICE softs", NEW_YORK, close, open_, NEW_YORK, "IEPA")


# Yahoo futures tickers (continuous front month) -> session
FUTURES = {
    "CL=F": ENERGY, "BZ=F": ENERGY, "NG=F": ENERGY, "RB=F": ENERGY, "HO=F": ENERGY,
    "GC=F": _metal(time(8, 20)), "PL=F": _metal(time(8, 20)), "SI=F": _metal(time(8, 25)),
    "HG=F": _metal(time(8, 10)), "PA=F": _metal(time(8, 30)),
    "ZC=F": GRAINS, "ZS=F": GRAINS, "ZW=F": GRAINS,
    "KC=F": _soft(time(4, 15), time(13, 30)), "CC=F": _soft(time(4, 45), time(13, 30)),
    "SB=F": _soft(time(3, 30), time(13, 0)), "CT=F": _soft(time(21, 0), time(14, 20)),
}
FOREX_LIKE = {"DX-Y.NYB"}         # the dollar index trades with forex


def session_for(market: str, asset_id: str | None) -> Session | None:
    """The session table entry, or None when we have no session times for this asset (session signals then say so)."""
    if market == "crypto":
        return CRYPTO
    if market == "equity":
        return SHARES
    ticker = str(asset_id or "").upper()
    if market == "forex" or ticker in FOREX_LIKE:
        return FOREX
    if market == "commodity":
        return FUTURES.get(ticker)
    return None


@lru_cache(maxsize=8)
def _calendar(name: str):
    import exchange_calendars as xc
    return xc.get_calendar(name, start="2000-01-03")


def _local(index: pd.DatetimeIndex, tz: str) -> pd.DatetimeIndex:
    idx = index if index.tz is not None else index.tz_localize(UTC)
    return idx.tz_convert(tz)


def trading_day(index: pd.DatetimeIndex, s: Session) -> pd.Series:
    """The trading day (a date) each candle belongs to, by its open time; NaT for a candle outside the session (a
    share's pre-market or after-hours candle). A day that ends at 17:00 begins at 17:00 the evening before, so its
    date is the local date of (open time + (24h - day end)); Sunday evening's forex trading is Monday's."""
    local = _local(index, s.tz)
    shift = pd.Timedelta(hours=24) - pd.Timedelta(hours=s.day_end.hour, minutes=s.day_end.minute)
    if s.regular_only:
        mins = local.hour * 60 + local.minute
        start = s.first_open.hour * 60 + s.first_open.minute
        end = s.day_end.hour * 60 + s.day_end.minute
        days = pd.Series(local.normalize().tz_localize(None), index=index)
        return days.where((mins >= start) & (mins < end))
    if s.day_end == time(0, 0):
        return pd.Series(local.normalize().tz_localize(None), index=index)
    days = (local + shift).normalize().tz_localize(None)
    out = pd.Series(days, index=index)
    # a "day" that falls on Saturday or Sunday is the weekend's thin trading: it belongs to Monday
    wd = out.dt.weekday
    return out.where(wd < 5, out + pd.to_timedelta(7 - wd, unit="D"))


def expected_days(s: Session, first, last) -> list:
    """The trading days the calendar says should exist between two dates (inclusive), as Timestamps (naive dates).
    Crypto: every day. Forex: weekdays except 25 Dec and 1 Jan."""
    first, last = pd.Timestamp(first).normalize(), pd.Timestamp(last).normalize()
    if s is CRYPTO:
        return list(pd.date_range(first, last, freq="D"))
    if s.calendar is None:          # forex: weekdays, less 25 December and 1 January (thin, often absent in feeds)
        return [d for d in pd.bdate_range(first, last) if (d.month, d.day) not in ((12, 25), (1, 1))]
    cal = _calendar(s.calendar)
    lo, hi = max(first, cal.first_session.tz_localize(None) if cal.first_session.tz else cal.first_session), last
    if lo > hi:
        return []
    return [pd.Timestamp(d).tz_localize(None) if pd.Timestamp(d).tz else pd.Timestamp(d)
            for d in cal.sessions_in_range(lo, hi)]


def early_close(s: Session, day) -> pd.Timestamp | None:
    """The session's early close on this day (UTC), or None."""
    if s.calendar is None:
        return None
    cal = _calendar(s.calendar)
    day = pd.Timestamp(day).normalize()
    try:
        closes = cal.early_closes
    except Exception:
        return None
    if day in set(pd.DatetimeIndex(closes).tz_localize(None) if getattr(closes, "tz", None) else closes):
        return pd.Timestamp(cal.session_close(day)).tz_convert(UTC)
    return None


def main_open_utc(s: Session, day) -> pd.Timestamp | None:
    """When the opening range starts on this trading day, in UTC; None when the market has no main open."""
    if s.main_open is None:
        return None
    day = pd.Timestamp(day).normalize()
    local_day = day
    if s.main_open_tz == s.tz and s.day_end != time(0, 0) and not s.regular_only and \
            (s.main_open.hour, s.main_open.minute) > (s.day_end.hour, s.day_end.minute):
        local_day = day - pd.Timedelta(days=1)          # opens the evening before (cotton at 21:00)
    stamp = pd.Timestamp(f"{local_day:%Y-%m-%d} {s.main_open:%H:%M}", tz=s.main_open_tz)
    return stamp.tz_convert(UTC)


def on_boundary(s: Session, minutes: int, day) -> bool:
    """True when the main open falls on a candle boundary for candles `minutes` long. Shares' candles are counted from
    the 09:30 open, so it always does; other markets' intraday candles are UTC blocks."""
    if s.regular_only:
        return True
    start = main_open_utc(s, day)
    if start is None:
        return False
    return (start.hour * 60 + start.minute) % minutes == 0
