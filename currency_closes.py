"""💱 Each currency pair's real Friday close, saved once (27 Dec 2026, Angus: "you should obviously fix currency prices
being a day late"; trader review the same day).

Yahoo's daily rows give no true close (data_fetchers.currency_days): Monday to Thursday it is the next row's open, the
same moment, but after a Friday the next open is Monday's, a weekend later. So Friday's last price (17:00 New York, when
the market shuts) is read from Yahoo's hourly prices once and kept: a finished close never changes.

  prices bucket (private: Yahoo's prices are not ours to publish)  currency/fridays.json  {made_at, closes: {pair: {day: close}}}

Written each night by the cf-drivers job (17 past 23:00 UTC, after the Friday close); read by currency_days, once every
six hours a process. A Friday that isn't there yet falls back to Monday's open, kept within Friday's own range.

check() is the daily proof against someone who isn't Yahoo: the Federal Reserve's noon rates. Our closes must sit nearest
to the Fed's rate of the SAME day, not of the next one, for every pair the Fed publishes.
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone

import pandas as pd

BUCKET, PATH = "prices", "currency/fridays.json"
_HELD: dict = {"at": 0.0, "closes": {}}
KEEP_SECONDS = 6 * 3600
_LOCK = threading.Lock()
FED = {"EURUSD=X": "DEXUSEU", "GBPUSD=X": "DEXUSUK", "USDJPY=X": "DEXJPUS", "AUDUSD=X": "DEXUSAL", "USDCAD=X": "DEXCAUS",
       "USDCHF=X": "DEXSZUS", "NZDUSD=X": "DEXUSNZ", "USDMXN=X": "DEXMXUS", "USDINR=X": "DEXINUS", "USDCNY=X": "DEXCHUS",
       "USDTHB=X": "DEXTHUS"}


def pairs() -> list[str]:
    import cf_markets

    return [t for t in cf_markets.listed("forex") if t.endswith("=X")]


def fridays_of(hourly: pd.DataFrame, now: datetime | None = None) -> dict[str, float]:
    """{Friday: the last price before 17:00 New York} of the Fridays that are over."""
    if hourly is None or hourly.empty or getattr(hourly.index, "tz", None) is None:
        return {}
    now = pd.Timestamp(now or datetime.now(timezone.utc))
    closes = hourly["Close"].dropna()
    at = closes.index.tz_convert("America/New_York")
    out = {}
    for when, value in zip(at, closes):
        end = when.normalize() + pd.Timedelta(hours=17)
        if when.dayofweek == 4 and 13 <= when.hour < 17 and now >= end:      # traded up to the close, or it isn't one
            out[when.date().isoformat()] = float(value)
    return out


def fridays(symbol: str) -> dict[str, float]:
    """The pair's saved Friday closes; {} when they can't be read (said in the log). Threads that ask at the same moment
    wait for the one read, so none works with Monday's opens meanwhile (architecture review, 27 Dec 2026)."""
    with _LOCK:
        if time.time() - _HELD["at"] > KEEP_SECONDS:
            url, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
            if not url or not key:
                print("Friday currency closes: no storage sign-in here, so Mondays' opens stand in")
                _HELD["at"] = time.time()
            else:
                try:
                    import requests

                    r = requests.get(f"{url.rstrip('/')}/storage/v1/object/{BUCKET}/{PATH}", timeout=10,
                                     headers={"Authorization": f"Bearer {key}", "apikey": key})
                    r.raise_for_status()
                    _HELD.update(at=time.time(), closes=r.json()["closes"])
                except Exception as exc:
                    print(f"Friday currency closes not read: {type(exc).__name__}")
                    _HELD["at"] = time.time() - KEEP_SECONDS + 300                 # what was held stays; again in 5 minutes
        return _HELD["closes"].get(str(symbol).upper()) or {}


_ENDS: dict = {}          # (pair, day) -> its last price, so a running app asks once


def day_end(symbol: str, day, zone) -> float | None:
    """The last hourly price of that finished day (a few days back at most), or None. For the rare day whose next row is
    blank or not there yet and whose own quote has gone (25 Dec 2026: Christmas Day's row was blank)."""
    if (symbol, day) not in _ENDS:
        try:
            from data_fetchers import _yahoo

            c = _yahoo().Ticker(symbol).history(period="10d", interval="1h", auto_adjust=False)["Close"].dropna()
            c = c[c.index.tz_convert(zone).date == day]
            _ENDS[(symbol, day)] = float(c.iloc[-1]) if len(c) else None
        except Exception as exc:
            print(f"{symbol}: hourly prices of {day} not read ({type(exc).__name__})")
            return None
    return _ENDS[(symbol, day)]


def save(db, now: datetime | None = None, hourly=None) -> dict:
    """Add the Fridays missing from the store: two years of them the first time, the last month's afterwards."""
    import price_store

    now = now or datetime.now(timezone.utc)
    if hourly is None:
        import yfinance as yf

        hourly = lambda t, period: yf.Ticker(t).history(period=period, interval="1h", auto_adjust=False)     # noqa: E731
    price_store._bucket(db)                                  # makes it private, and refuses a public one
    try:
        held = json.loads(db.storage.from_(BUCKET).download(PATH))["closes"]
    except Exception as exc:
        if "not found" not in str(exc).lower() and "404" not in str(exc):
            raise                                            # never overwrite a file that is only unreachable
        held = {}
    missed = []
    for t in pairs():
        try:
            new = fridays_of(hourly(t, "1mo" if held.get(t) else "729d"), now)
        except Exception as exc:
            new = {}
            print(f"{t}: hourly prices not read ({type(exc).__name__})")
        held[t] = {**new, **(held.get(t) or {})}             # what was saved first stays
        if not held[t] or max(held[t]) < _last_friday(now).isoformat():
            missed.append(t)
    db.storage.from_(BUCKET).upload(PATH, json.dumps({"made_at": now.isoformat(), "closes": held}).encode(),
                                    {"content-type": "application/json", "upsert": "true", "cache-control": "0"})
    _HELD.update(at=time.time(), closes=held)
    return {"pairs": len(held), "fridays": sum(len(v) for v in held.values()), "missed": missed}


def _last_friday(now: datetime):
    ny = pd.Timestamp(now).tz_convert("America/New_York")
    day = ny.normalize() - pd.Timedelta(days=(ny.dayofweek - 4) % 7)
    if ny < day + pd.Timedelta(hours=17):
        day -= pd.Timedelta(days=7)
    while (day.month, day.day) in ((12, 25), (1, 1)):         # the market is shut or shuts early: the Friday before
        day -= pd.Timedelta(days=7)
    return day.date()


def check(closes_of, fed_key: str, get=None) -> dict:
    """{pair: True/False}: are our stored closes nearest to the Fed's noon rate of the same day? closes_of(pair) -> {day: close}."""
    import cf_drivers

    get = get or (lambda series, start: cf_drivers.fetch_fred(series, fed_key, start))
    start = (datetime.now(timezone.utc) - timedelta(days=100)).date().isoformat()
    out = {}
    for t, series in FED.items():
        ours = closes_of(t) or {}
        days = sorted(ours)
        after = dict(zip(days, days[1:]))
        fed = dict(get(series, start))
        same = [abs(ours[d] / fed[d] - 1) for d in fed if d in after]
        late = [abs(ours[after[d]] / fed[d] - 1) for d in fed if d in after]
        if len(same) >= 20:
            out[t] = float(pd.Series(same).median()) < float(pd.Series(late).median())
    return out


def nightly(db, fed_key: str) -> list[str]:
    """What is wrong, for the drivers file's problems list (admin_watch prints it): nothing means the closes are right."""
    out = []
    try:
        got = save(db)
        print(f"Friday currency closes: {got['pairs']} pairs, {got['fridays']} Fridays, missing the last one: {got['missed'] or 'none'}")
        if got["missed"]:
            out.append(f"currency closes: last Friday missing for {', '.join(got['missed'])}")
    except Exception as exc:
        out.append(f"currency closes: Fridays not saved ({type(exc).__name__})")
    try:
        rows = db.table("asset_market").select("asset_key, prices").in_("asset_key", [f"Stock|{t}" for t in FED]).execute().data or []
        held = {r["asset_key"].split("|", 1)[1]: {str(b["t"])[:10]: float(b["c"]) for b in r.get("prices") or [] if b.get("c")} for r in rows}
        right = check(held.get, fed_key)
        wrong = sorted(t for t, ok in right.items() if not ok)
        print(f"Currency closes against the Federal Reserve's rates: {len(right) - len(wrong)} of {len(right)} pairs on the right day")
        if wrong or len(right) < 8:
            out.append(f"currency closes: on the wrong day for {', '.join(wrong) or 'too few pairs checked'} (against the Fed's rates)")
    except Exception as exc:
        out.append(f"currency closes: not checked against the Fed's rates ({type(exc).__name__})")
    return out
