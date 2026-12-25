"""
Market hours (13 Dec 2026): when each market's candles close. Moved here from funnel_runner.py unchanged, so the
signal library's old-prices rule (engine.py) and the funnel engine read one calendar, and a change to it changes the
certification hash (certification.CODE_FILES).

- Crypto: UTC blocks round the clock; weeks from Monday.
- Stocks: New York sessions from the 09:30 open, holidays and early closes skipped; a week closes on its last
  trading day.
- Commodities and Forex: UTC blocks, but nothing trades from Friday 17:00 New York to the Sunday reopen (forex 17:00,
  CME futures 18:00 New York), daylight saving followed (18 Dec 2026).
"""
from __future__ import annotations

from datetime import timedelta

import pandas as pd

SETTLE = timedelta(minutes=8)
# Futures prices from Yahoo arrive late (exchange delay; 12 Dec 2026 audit): commodities are read 20 minutes after a
# close, so the newest candle is complete when it is read.
SETTLE_BY_MARKET = {"commodity": timedelta(minutes=20)}
FREQ = {"15m": "15min", "30m": "30min", "1h": "1h", "4h": "4h", "12h": "12h", "1D": "1D"}


NEW_YORK = "America/New_York"
# NYSE full holidays and early closes (13:00). Extend each year; tests/test_funnel_runner.py fails when the coming
# year is missing, so it can't be forgotten.
US_HOLIDAYS = {
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07",
    "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06",
    "2027-11-25", "2027-12-24",
}
US_EARLY_CLOSE = {"2026-11-27", "2026-12-24", "2027-11-26"}
STEP_MINUTES = {"15m": 15, "30m": 30, "1h": 60, "4h": 240, "12h": 720}


def close_of(day) -> pd.Timestamp:
    """When New York closed that day (a date): 16:00, or 13:00 on its early days (24 Dec 2026)."""
    key = day.strftime("%Y-%m-%d")
    return pd.Timestamp(f"{key} {'13:00' if key in US_EARLY_CLOSE else '16:00'}", tz=NEW_YORK)


def week_close(monday) -> pd.Timestamp | None:
    """The close of that week's last trading day (monday: a date)."""
    for n in range(4, -1, -1):
        day = monday + timedelta(days=n)
        if day.strftime("%Y-%m-%d") not in US_HOLIDAYS:
            return close_of(day)
    return None


def session_closes(timeframe: str, day) -> list[pd.Timestamp]:
    """The candle closes of one New York trading day (candles counted from the 09:30 open, as the chart builds them)."""
    key = day.strftime("%Y-%m-%d")
    if day.weekday() >= 5 or key in US_HOLIDAYS:
        return []
    open_ = pd.Timestamp(f"{key} 09:30", tz=NEW_YORK)
    close = close_of(day)
    if timeframe in ("1D", "1W"):
        return [close]
    step = pd.Timedelta(minutes=STEP_MINUTES[timeframe])
    ends, t = [], open_ + step
    while t < close:
        ends.append(t)
        t += step
    return ends + [close]


def latest_close(timeframe: str, now: pd.Timestamp, market: str = "crypto") -> pd.Timestamp:
    """The moment the newest closed (and settled) candle closed. Crypto: UTC blocks, weeks from Monday. Equities: New
    York sessions, holidays skipped; a week closes on its last trading day."""
    ready = now - SETTLE_BY_MARKET.get(market, SETTLE)
    if market in ("commodity", "forex"):
        return cf_close(timeframe, ready, market)
    if market != "equity":
        if timeframe == "1W":
            day = ready.floor("1D")
            return day - pd.Timedelta(days=day.weekday())
        return ready.floor(FREQ[timeframe])
    local = ready.tz_convert(NEW_YORK)
    for back in range(0, 15):
        day = (local - pd.Timedelta(days=back)).date()
        closes = [c for c in session_closes(timeframe, pd.Timestamp(day)) if c <= local]
        if not closes:
            continue
        if timeframe == "1W":                   # the last trading day of that week must be over
            later = [pd.Timestamp(day) + pd.Timedelta(days=d) for d in range(1, 5 - pd.Timestamp(day).weekday())]
            if any(session_closes("1D", x) for x in later):
                continue
        return closes[-1].tz_convert("UTC")
    raise ValueError("no New York close in the last two weeks")


def cf_close(timeframe: str, ready: pd.Timestamp, market: str = "forex") -> pd.Timestamp:
    """Commodities and Forex (9 Dec 2026): UTC blocks like crypto (chart_data.round_the_clock), but nothing trades from
    Friday 17:00 New York until the Sunday reopen (forex 17:00, CME futures 18:00 New York), so a weekend close falls
    back to the last one before Friday's close and the same close isn't checked again all weekend. 18 Dec 2026
    (Angus approved): in New York time with daylight saving; it was fixed at Friday to Sunday 22:00 UTC, an hour out
    for half the year, and CME reopened an hour early."""
    if timeframe == "1W":
        day = ready.floor("1D")
        return day - pd.Timedelta(days=day.weekday())
    if timeframe == "1D":
        day = ready.floor("1D")
        while day.weekday() in (6, 0):          # Sunday or Monday 00:00: Friday's candle is still the newest
            day -= pd.Timedelta(days=1)
        return day
    cut = ready.floor(FREQ[timeframe])
    local = ready.tz_convert(NEW_YORK)
    friday = (local - pd.Timedelta(days=(local.weekday() - 4) % 7)).date()
    sunday = friday + pd.Timedelta(days=2)
    # clock times in New York, built from the date (the clocks change at 02:00 on a Sunday, so no elapsed-time sums)
    close = pd.Timestamp(f"{friday:%Y-%m-%d} 17:00", tz=NEW_YORK).tz_convert("UTC")
    reopen = pd.Timestamp(f"{sunday:%Y-%m-%d} {'18' if market == 'commodity' else '17'}:00",
                          tz=NEW_YORK).tz_convert("UTC")
    if close <= ready < reopen:
        return close.floor(FREQ[timeframe])
    return cut




def market_of(kind: str, asset_id: str) -> str | None:
    """'crypto', 'equity' (New York hours), 'commodity' or 'forex' for a signal subject; None for market-level subjects
    and for shares on other exchanges, whose hours aren't in this calendar. Commodity and
    forex assets come as Yahoo tickers with kind 'equity': futures end in =F, currency pairs in =X (plus the dollar
    index), the same as web/src/data/cf_assets.json."""
    if kind == "crypto":
        return "crypto"
    if kind != "equity":
        return None
    t = str(asset_id or "").upper()
    if t.endswith("=F"):
        return "commodity"
    if t.endswith("=X") or t == "DX-Y.NYB":
        return "forex"
    if "." in t:                    # a share on another exchange (SIE.DE, 7203.T): its hours aren't in this calendar
        return None
    return "equity"
