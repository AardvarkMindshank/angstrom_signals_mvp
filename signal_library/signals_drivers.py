"""
🧭 The commodity and currency drivers as Signal Library signals (Commodities and Forex phase 2, 10 Dec 2026; mock-up
"Commodities and Forex: Drivers (phase 2)", board 9), usable in Groups, Sets, Radar and funnels:

    drivers.positioning   where big speculators sit against their own 3-year range (CFTC, weekly), −100..+100
    drivers.rate_gap      how fast a currency pair's interest-rate gap is widening (+) or narrowing (−), −100..+100
    drivers.stocks        US oil, gasoline or gas stocks against their 5-year normal; above normal reads −, −100..+100
    drivers.seasonal      how one-sided this calendar month has been over the years, from the asset's own weekly
                          closes (so it can be replayed and studied), −100..+100

The first three read the daily drivers file (cf_drivers.py, the public briefings bucket) and, since 13 Dec 2026, its
history: each value counts only from when it was first seen (a CFTC Tuesday is published on Friday, an EIA week the
next Wednesday), so a past date reads the value known then; before the history begins it answers Missing. Commodities and currencies only; on a coin
or a share they answer Missing, said in their notes.
"""

from __future__ import annotations

import json
import os
import time

import pandas as pd

from .context import confirmed_frame
from .core import CONFIRMED, INSUFFICIENT, MISSING, OBSERVATION, OK, SCOPE_ASSET, STALE, SignalResult, iso, signal

SOURCE = "MarketNavi drivers: CFTC Commitments of Traders, FRED interest rates, US EIA weekly stocks (cf_drivers.py)"
PATH = "storage/v1/object/public/briefings/drivers/cf_drivers.json"
_CACHE: dict = {"at": 0.0, "data": None}


HISTORY = "storage/v1/object/public/briefings/drivers/cf_drivers_history.json"


def default_loader() -> dict:
    """The newest values, plus (13 Dec 2026) their history with when each was first seen, as "history"."""
    import requests

    url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    if not url:
        return {"error": "No database configured for the drivers."}
    if _CACHE["data"] is not None and time.time() - _CACHE["at"] < 600:
        return _CACHE["data"]
    r = requests.get(f"{url}/{PATH}", timeout=30)
    r.raise_for_status()
    data = json.loads(r.text)
    try:
        h = requests.get(f"{url}/{HISTORY}", timeout=30)
        data["history"] = json.loads(h.text) if h.ok else {}
        if not h.ok:
            data["history_error"] = f"The drivers history could not be loaded (HTTP {h.status_code})."
    except Exception as exc:
        data["history"] = {}
        data["history_error"] = f"The drivers history could not be loaded ({type(exc).__name__})."
    _CACHE.update(at=time.time(), data=data)
    return _CACHE["data"]


LOADER = default_loader          # tests swap this


def _ticker(ctx) -> str | None:
    import cf_markets

    if ctx.kind != "equity":
        return None
    t = str(ctx.asset_id or "").upper()
    return t if t in cf_markets.assets() else None


def _seen(entry: dict):
    try:
        t = pd.Timestamp(str(entry.get("first_seen_at")))
    except (TypeError, ValueError):
        return None
    if pd.isna(t):
        return None
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def _from_file(ctx, part: str, stale_days: int, extra) -> SignalResult:
    t = _ticker(ctx)
    if not t:
        return SignalResult(ref={}, subject=ctx.subject, status=MISSING, notes=["For commodities and currencies only."])
    if hasattr(ctx, "drivers"):
        data = ctx.drivers()
    else:                                         # a bare test context
        try:
            data = LOADER()
        except Exception as exc:
            data = {"error": f"Could not load the drivers ({exc})"}
    if data.get("error"):
        return SignalResult(ref={}, subject=ctx.subject, status=MISSING, notes=[data["error"]])
    newest = ((data.get("assets") or {}).get(t) or {}).get(part) or {}
    # 13 Dec 2026: a value counts only from when it was first seen (the history, cf_drivers.merge_history). Without a
    # history yet, the newest value counts from when the file was made. A day the newest file lacks this driver (one
    # fetch failed) still reads the history.
    past = (((data.get("history") or {}).get("assets") or {}).get(t) or {}).get(part) or []
    if not past and newest:
        past = [{**newest, "first_seen_at": newest.get("first_seen_at") or data.get("made_at")}]
    if not past:
        return SignalResult(ref={}, subject=ctx.subject, status=MISSING, notes=[f"No {part} reading for {t}."])
    known = [e for e in past if _seen(e) is not None and _seen(e) <= ctx.now]
    if not known:
        return SignalResult(ref={}, subject=ctx.subject, status=MISSING,
                            notes=[f"No {part} reading for {t} known by {iso(ctx.now)}."])
    d = max(known, key=lambda e: (str(e.get("as_of")), _seen(e)))
    if newest and d.get("as_of") == newest.get("as_of") and d.get("reading") == newest.get("reading"):
        d = {**newest, **d}                       # the newest values keep their extra detail (e.g. 12 weeks)
    seen = _seen(d)
    day = pd.Timestamp(str(d.get("as_of"))[:10], tz="UTC")
    age = int((ctx.now.normalize() - day).days)
    value = {"score": d["reading"], "age_days": age,
             "day": str(day.date()), **extra(d)}
    stale = age > stale_days
    return SignalResult(ref={}, subject=ctx.subject, status=STALE if stale else OK, confirmation=CONFIRMED, value=value,
                        observed_at=iso(day), available_at=iso(seen), provenance=[SOURCE],
                        notes=[f"The newest reading is {age} days old (stale after {stale_days})."] if stale else [])


COMMON = dict(output=OBSERVATION, timeframes=("1D",), unit="score", scope=SCOPE_ASSET, category="positioning",
              limitations="New in December 2026: each value counts from when it was first seen, recorded daily from 13 "
                          "Dec 2026; not yet tested for what followed it. Commodities and currencies only.")


@signal(id="drivers.positioning", version=1, name="Speculator positioning", requires=("drivers",), **COMMON,
        calculation=("Big speculators' net position (long minus short contracts, CFTC Commitments of Traders) as a "
                     "percentile of its last 3 years, turned into −100 (most short) .. +100 (most long). Weekly, as of "
                     "Tuesday. For a pair quoted against the dollar the other way round (USD/JPY), the future is read "
                     "upside down."),
        interpretation="How one-sided speculators are. Near +100 or −100 is often read as a crowded trade.",
        polarity="positive = speculators unusually long (descriptive)")
def positioning(ctx, timeframe, params):
    return _from_file(ctx, "positioning", 14, lambda d: {"percentile": d.get("percentile"), "long_pct": d.get("long_pct")})


@signal(id="drivers.rate_gap", version=1, name="Rate gap trend", requires=("drivers",),
        **{**COMMON, "limitations": COMMON["limitations"] + (
            " Only the Fed and ECB rates are policy rates; the others are the 3-month interbank rate (OECD, monthly, "
            "published weeks late). Unknown after 120 days without a new value.")},
        calculation=("The interest-rate gap between a pair's two currencies (base minus quote: the Fed's target, the "
                     "ECB's deposit rate, others the 3-month interbank rate, from FRED) and its change over 3 months: "
                     "one point of widening = +100, narrowing = −100."),
        interpretation=("gap: the interest gap in your favour (+) or against you (−) when holding the pair (buying the "
                        "first currency); reversed for a short. change_3m: whether it is moving in the pair's favour (+) "
                        "or against it (−). eToro's overnight fee is set by eToro and is usually still a charge even "
                        "when the gap is in your favour. Price trends on currency pairs leave this carry out. Currency "
                        "pairs only."),
        polarity="positive = the gap widening in the base currency's favour")
def rate_gap(ctx, timeframe, params):
    return _from_file(ctx, "rates", 120, lambda d: {"gap": d.get("gap"), "change_3m": d.get("change_3m")})


@signal(id="drivers.stocks", version=1, name="Stocks against normal", requires=("drivers",), **COMMON,
        calculation=("US crude, gasoline or natural gas stocks (EIA, weekly) against the same week of the 5 years "
                     "before: 10% above normal = −100, 10% below = +100."),
        interpretation="Comfortable supply (−) or tight supply (+). Oil, gasoline and natural gas only.",
        polarity="positive = stocks below normal (tighter supply)")
def stocks(ctx, timeframe, params):
    return _from_file(ctx, "stocks", 14, lambda d: {"vs_normal_pct": d.get("vs_normal_pct")})


@signal(id="drivers.seasonal", version=1, name="Seasonal tendency", output=OBSERVATION, timeframes=("1D",),
        unit="score", scope=SCOPE_ASSET, category="regime", requires=("candles",),
        calculation=("From the asset's own weekly closes: in each of the years before this one, did this calendar month "
                     "end higher than it began? The share of years it rose, as −100 (fell every year) .. +100 (rose "
                     "every year). At least 5 years needed; up to the last 15 are used."),
        interpretation="A tendency for this time of year, not a rule. Best as context beside a trend reading.",
        limitations="Months with very few years of history read Insufficient. Past seasons can change.",
        polarity="positive = this month has usually risen",
        max_age_bars=14)          # it reads weekly candles: the last full week can start up to 13 days back
def seasonal(ctx, timeframe, params):
    loaded = ctx.candles("1W")
    if loaded.get("error"):
        return SignalResult(ref={}, subject=ctx.subject, status=MISSING, notes=[loaded["error"]])
    frame = confirmed_frame(loaded)
    if frame is None or len(frame) < 260:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=["At least 5 years of weekly closes are needed."])
    s = frame["close"].astype(float)
    idx = s.index.tz_convert(None) if s.index.tz is not None else s.index
    s = pd.Series(s.values, index=idx)
    now = ctx.now.tz_convert(None) if ctx.now.tzinfo else ctx.now
    s = s[s.index < now]
    monthly = s.resample("ME").last().dropna()
    moves = monthly.pct_change().dropna()
    moves = moves[(moves.index.month == now.month) & (moves.index.year < now.year) & (moves.index.year >= now.year - 15)]
    if len(moves) < 5:
        return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[f"{len(moves)} past years of this month; 5 needed."])
    share = float((moves > 0).mean())
    score = round(200 * share - 100)
    return SignalResult(ref={}, subject=ctx.subject, status=OK, confirmation=CONFIRMED,
                        value={"score": score, "years": int(len(moves)),
                               "rose": int((moves > 0).sum()), "middle_pct": round(float(moves.median()) * 100, 2)},
                        observed_at=iso(pd.Timestamp(s.index[-1], tz="UTC")), available_at=iso(pd.Timestamp(s.index[-1], tz="UTC")),
                        provenance=["Weekly closes (via chart_data)"])
