"""
The asset-insight readings as Signal Library signals (6 Dec 2026, mock-up 11 of "New asset insights"), usable in
Groups, Sets, Radar and funnels:

    insights.analyst_momentum   stocks: upgrades minus downgrades and the change in price targets, 30 days (−100..+100)
    insights.target_room        stocks: the average analyst target against the price, in usual daily moves (−100..+100)
    insights.insider_buying     stocks: open-market buys by insiders over 90 days (0..100; selling never counts)
    insights.squeeze            stocks: short interest, days to cover and their rise (0..100)
    insights.earnings_drift     stocks: after a report, surprise and first-day move agreeing, fading over 60 days
    insights.crowding           coins: how one-sided the futures crowd is (+100 longs crowded … −100 shorts crowded)

Each is one stored reading a day (insight_readings: asset_insights.py for the stocks, the data service's
service/crowding.py hourly for coins). The newest row known by the evaluation time is read (13 Dec 2026: from when its
values were last written; a rebuilt row, or one from before the times were kept, from the end of its day); older than
4 days is stale. These are new and descriptive: none is in the certified replay set yet, so Soundings can test them only once
enough days are recorded and the replay suite covers them.
"""

from __future__ import annotations

import os

import pandas as pd

from .core import (
    CONFIRMED, MISSING, OBSERVATION, OK, SCOPE_ASSET, SCOPE_CRYPTO_ASSET, STALE, Param, SignalResult, iso, signal,
)

STALE_DAYS = 4
ROWS = 400
SOURCE = "MarketNavi asset insights (Yahoo Finance for stocks; Binance futures for coins), one reading a day"


def subject_key(ctx) -> str:
    identity = str(ctx.asset_id or "").strip()
    return f"Stock|{identity.upper()}" if ctx.kind == "equity" else f"Crypto|{identity.lower()}"


def default_loader(subject: str) -> dict:
    """insight_readings rows for one asset, oldest first (the server's key)."""
    from supabase import create_client

    url, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        return {"error": "No database configured for the insight readings."}
    db = create_client(url, key)
    rows = (db.table("insight_readings").select("*").eq("asset_key", subject).order("day", desc=True).limit(ROWS)
            .execute().data or [])
    return {"rows": list(reversed(rows))} if rows else {"error": f"No insight readings recorded for {subject} yet."}


LOADER = default_loader          # tests swap this


def _rows(ctx) -> dict:
    memo = getattr(ctx, "_memo", None)
    k = ("insights", subject_key(ctx))
    if memo is not None and k in memo:
        return memo[k]
    try:
        got = LOADER(k[1])
    except Exception as exc:
        got = {"error": f"Could not load the insight readings ({exc})"}
    if memo is not None:
        memo[k] = got
    return got


def known_at(row: dict, day: pd.Timestamp, stock: bool = True) -> pd.Timestamp:
    """When a stored reading became known (13 Dec 2026, sql/2027-01-28_insight_reading_times.sql): when its values
    were last written, for a row recorded on the day; the end of its day for a row rebuilt from a feed's history (it
    uses only facts public by then) or written before the times were kept. A stock's day ends in New York (05:00 UTC
    the next day); a coin's at 00:00 UTC, plus 5 minutes for the last hour to arrive."""
    end = day + pd.Timedelta(hours=29) if stock else day + pd.Timedelta(days=1, minutes=5)
    if row.get("rebuilt") is True or not row.get("updated_at"):
        return end
    try:
        t = pd.Timestamp(str(row["updated_at"]))
    except (TypeError, ValueError):
        return end
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def _evaluate(ctx, column: str, stocks_only: bool = True, recorded_only: bool = False, sign: int = 1) -> SignalResult:
    if stocks_only and ctx.kind != "equity":
        return SignalResult(ref={}, subject=ctx.subject, status=MISSING, notes=["This reading is for stocks only."])
    loaded = _rows(ctx)
    if loaded.get("error"):
        return SignalResult(ref={}, subject=ctx.subject, status=MISSING, notes=[loaded["error"]])
    today = ctx.now.normalize()
    pts = []
    for r in loaded.get("rows") or []:
        if r.get(column) is None:
            continue
        try:
            d = pd.Timestamp(str(r["day"])[:10], tz="UTC")
        except (TypeError, ValueError, KeyError):
            continue
        if recorded_only and r.get("rebuilt") is True:
            continue                              # studies: only rows recorded on the day (13 Dec 2026)
        known = known_at(r, d, stock=ctx.kind == "equity")
        if known <= ctx.now:                      # only what was known by this moment (13 Dec 2026)
            pts.append((d, sign * float(r[column]) + 0.0, known, r.get("rebuilt") is True))
    if not pts:
        return SignalResult(ref={}, subject=ctx.subject, status=MISSING, notes=[f"No {column.replace('_', ' ')} reading recorded by {iso(ctx.now)}."])
    day, v, known, rebuilt = pts[-1]
    week = [p for p in pts if p[0] <= day - pd.Timedelta(days=7)]
    age = (today - day).days
    value = {"score": round(v, 2), "standard_score": round(v / 100, 4), "change_7d": round(v - week[-1][1], 2) if week else None, "age_days": age, "day": str(day.date()),
             "recent": [{"day": str(p[0].date()), "score": p[1]} for p in pts[-10:]]}
    stale = age > STALE_DAYS
    return SignalResult(ref={}, subject=ctx.subject, status=STALE if stale else OK, confirmation=CONFIRMED, value=value,
                        observed_at=iso(day), available_at=iso(known), backfilled=rebuilt,
                        evidence={"readings": len(pts), "rebuilt": rebuilt}, provenance=[SOURCE],
                        notes=[f"The newest reading is {age} days old (stale after {STALE_DAYS})."] if stale else [])


COMMON = dict(output=OBSERVATION, timeframes=("1D",), requires=("candles", "insights"), unit="score",
              params={"recorded_only": Param(False, "bool", doc="only days recorded on the day, never days rebuilt "
                                                              "from a feed's history (for studies)")},
              limitations="New in December 2026 and descriptive: recorded daily from then (some rebuilt from the feed's "
                          "own history); not yet tested for what followed it. Missing when the asset hasn't been looked up.")


@signal(id="insights.analyst_momentum", version=1, name="Analyst momentum", scope=SCOPE_ASSET, category="sentiment", **COMMON,
        calculation=("Over the last 30 days: 20 points for each upgrade less each downgrade (at most ±60), plus 5 points "
                     "per 1% average change in the price targets set (at most ±40); −100..+100. Stocks only."),
        interpretation="Whether analysts' views are improving (+) or souring (−). Rising views, not high views.",
        polarity="positive = analysts turning more positive (descriptive)")
def analyst_momentum(ctx, timeframe, params):
    return _evaluate(ctx, "analyst_momentum", recorded_only=params["recorded_only"])


@signal(id="insights.target_room", version=1, name="Room to target", scope=SCOPE_ASSET, category="sentiment", **COMMON,
        calculation=("The average analyst price target against the price, in the stock's usual daily moves (30-day "
                     "standard deviation of daily returns), 10 points each; −100..+100. Stocks only."),
        interpretation="How far the price sits below (+) or above (−) the average target. Context more than a trigger.",
        polarity="positive = price below the average target")
def target_room(ctx, timeframe, params):
    return _evaluate(ctx, "target_room", recorded_only=params["recorded_only"])


@signal(id="insights.insider_buying", version=1, name="Insider buying", scope=SCOPE_ASSET, category="company", **COMMON,
        calculation=("Open-market purchases by insiders in the last 90 days: 30 points for each insider buying outside "
                     "their usual pattern, plus up to 40 for their money (10 per tenfold above $10,000); 0..100. "
                     "Insiders who bought in the same month in each of the three years before (routine buyers) add only "
                     "5 points each, and their money is not counted (if the SEC filing history cannot be read, every buy "
                     "counts in full). Selling never counts. US stocks."),
        interpretation="Insiders buying their own company's shares with their own money. Higher is more and bigger buying.",
        polarity="higher = more insider buying")
def insider_buying(ctx, timeframe, params):
    return _evaluate(ctx, "insider_buying", recorded_only=params["recorded_only"])


@signal(id="insights.squeeze", version=1, name="Short interest", scope=SCOPE_ASSET, category="positioning", **COMMON,
        calculation=("3 points per 1% of the free shares sold short, 5 per day to cover, 5 per 10% rise in short interest "
                     "since the month before; 0..100. Short interest is published twice a month, about 2 weeks late."),
        interpretation=("How much of the stock is sold short, how long it would take to cover, and whether short "
                        "interest has risen since last month. High short interest can fuel a sharp rise if price turns "
                        "up, but in published research on US stocks it has, on average, come before weaker returns."),
        polarity="higher = more short interest")
def squeeze(ctx, timeframe, params):
    return _evaluate(ctx, "squeeze", recorded_only=params["recorded_only"])


@signal(id="insights.earnings_drift", version=1, name="Earnings drift", scope=SCOPE_ASSET, category="company", **COMMON,
        calculation=("After the latest report, when the earnings surprise and the next-day move agree: 5 points per 1% "
                     "surprise plus 8 per 1% move (at most 100), signed by the move, fading to 0 over 60 days; 0 when "
                     "they disagree. Stocks only."),
        interpretation="Prices often keep drifting the way of a clear surprise for weeks after a report.",
        polarity="positive = drift upwards after a beat and a rise")
def earnings_drift(ctx, timeframe, params):
    return _evaluate(ctx, "earnings_drift", recorded_only=params["recorded_only"])


@signal(id="insights.crowding", version=1, name="Crowding", scope=SCOPE_CRYPTO_ASSET, category="positioning", **COMMON,
        calculation=("From Binance futures each hour: the share of all accounts long, the gap to the top traders' money, "
                     "funding and aggressive buying and selling, combined to +100 (longs crowded) … −100 (shorts "
                     "crowded); the day's latest. Twelve large coins. (The stored reading runs the other way; since 13 "
                     "Dec 2026 the signal turns it round, so high means longs crowded, as for Funding and Speculator "
                     "positioning.)"),
        interpretation="How one-sided the futures crowd is. Strongly positive warns that longs are crowded.",
        polarity="positive = longs crowded")
def crowding(ctx, timeframe, params):
    return _evaluate(ctx, "crowding", stocks_only=False, recorded_only=params["recorded_only"], sign=-1)
