"""
🌊 News on the asset (7 Dec 2026, agreed with Angus): what Ripples' news wire says about one asset right now, and how
the price has taken it, as one Signal Library signal.

Read from news_stories (news_wire.py): each story is one event however many outlets carry it, first seen by the wire,
tagged by an AI with its mood (-1..+1), the assets it is about, a thread (stories on the same event) and, since
7 Dec 2026, whether it was expected (announced or scheduled beforehand) or a surprise, and a scheduled date it names.

    news.asset   coverage, mood and mood swing, a market-wide shock, a quiet move, the price's reaction, and two
                 sequences: "sell the news" (an expected good event lands after a run-up, and the price fails) and
                 its mirror "bad news priced in" (expected bad news after a fall, and the price rises)

Point in time: a story counts at T only once the wire had it (first_seen) and the AI had tagged it (tagged_at), and
its outlets are those the wire had found by T (each outlet's "seen", stamped since 7 Dec 2026; older entries count in
live readings only). The price parts read closed 1-hour candles. Descriptions, not forecasts: Ripples' history starts
on 3 Dec 2026, so nothing here has been tested for what followed.
"""

from __future__ import annotations

import math

import pandas as pd

from .core import (
    CONFIRMED, MISSING, OBSERVATION, OK, SCOPE_ASSET, Param, SignalResult, iso, signal,
)
from .signals_basic import closed_candles

SOURCE = "Ripples news wire (outlets' feeds and Google News, grouped into events and tagged by an AI)"
MIN_OUTLETS = 2              # a story counts as news once two outlets carry it (as Ripples' alerts)
SHOCK_OUTLETS = 10           # a market-wide shock: a story this many outlets carried within SHOCK_HOURS
SHOCK_HOURS = 3
SHOCK_MOOD = 0.4
LANDED_MOOD = 0.3            # the event's news reads clearly good (or bad, for the mirror)
LANDED_OUTLETS = 4
LANDED_WITHIN = 24           # hours: an event that landed in the last day
ANTICIPATED_HOURS = 48       # the thread was in the news at least this long before it landed
RUN_UP = 1.5                 # the 7 days before it landed moved at least this many usual weekly moves
QUIET_MOVE = 2.0             # a move of this many usual moves with no story behind it
USUAL_HOURS = 30 * 24        # the usual hourly move is measured over the last 30 days of hourly closes


def _ts(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        stamp = pd.Timestamp(value)
    except (TypeError, ValueError):
        return None
    stamp = stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp
    return stamp.timestamp()


def outlets_by(story: dict, end: float, strict: bool) -> int:
    """The outlets the wire had found for a story by `end`. The first is the story itself (first seen); later ones
    say when the wire found them ("seen"); entries without it (before 7 Dec 2026) count only in live readings."""
    sources = story.get("sources") or []
    n = 0
    for i, src in enumerate(sources):
        seen = _ts(src.get("seen")) if isinstance(src, dict) else None
        if i == 0 and seen is None:
            seen = _ts(story.get("first_seen"))
        if seen is not None:
            n += seen <= end
        elif not strict:
            n += 1
    if not strict and len(sources) < int(story.get("outlets") or 0):
        n += int(story["outlets"]) - len(sources)          # beyond the listed outlets the wire only counts
    return n


def known(rows: list[dict], end: float, strict: bool) -> list[dict]:
    """Stories the wire had by `end` and the AI had tagged by then, each with its outlets by then."""
    out = []
    for r in rows:
        first, tagged = _ts(r.get("first_seen")), _ts(r.get("tagged_at"))
        if first is None or first > end or tagged is None or tagged > end:
            continue
        out.append({**r, "_t": first, "_outlets": outlets_by(r, end, strict)})
    return out


def _mood(stories: list[dict]) -> float | None:
    """Outlet-weighted mood of the stories (wider stories count more)."""
    w = [(float(s["sentiment"]), max(1, s["_outlets"])) for s in stories if s.get("sentiment") is not None]
    total = sum(n for _m, n in w)
    return round(sum(m * n for m, n in w) / total, 3) if total else None


def _events(stories: list[dict]) -> dict[str, list[dict]]:
    by: dict[str, list[dict]] = {}
    for s in stories:
        by.setdefault(str(s.get("thread") or f"story-{s.get('id')}"), []).append(s)
    return by


def _side(mood: float | None) -> str:
    if mood is None:
        return "none"
    return "good" if mood >= 0.15 else "bad" if mood <= -0.15 else "mixed"


def _close_at(frame: pd.DataFrame, t: float) -> float | None:
    """The close of the last hourly candle that had closed by t."""
    ends = frame.index + pd.Timedelta(hours=1)
    done = frame[ends <= pd.Timestamp(t, unit="s", tz="UTC")]
    return float(done["close"].iloc[-1]) if len(done) else None


def _usual_hour(frame: pd.DataFrame) -> float | None:
    """The usual size of an hourly move: mean absolute log return of the last 30 days of hourly closes (a fraction)."""
    closes = frame["close"].iloc[-USUAL_HOURS:].astype(float)
    r = (closes / closes.shift(1)).apply(lambda x: math.log(x) if x and x > 0 else float("nan")).dropna().abs()
    return float(r.mean()) if len(r) >= 48 else None


def _in_moves(now: float | None, then: float | None, usual: float | None, hours: float) -> float | None:
    if not now or not then or not usual or hours <= 0:
        return None
    return round(math.log(now / then) / (usual * math.sqrt(hours)), 2)


@signal(
    id="news.asset", version=1, name="News on the asset", category="news",
    output=OBSERVATION, unit="counts, mood and labels", scope=SCOPE_ASSET, timeframes=("1h",),
    requires=("news", "candles"),
    params={"hours": Param(6, "int", 1, 48, doc="the recent window, in hours")},
    calculation=(
        "From the news wire's events about this asset that two or more outlets carried, as known at the time: how many "
        "events and outlets in the last `hours`, against the asset's usual (the 7 days before); their outlet-weighted "
        "mood (-1 to +1) and its swing from the `hours` before; whether a market-wide shock broke (a story 10 or more "
        "outlets carried within 3 hours, in the last `hours`, clearly good or bad); the price move over `hours` in "
        "usual moves (the mean hourly move of the last 30 days, scaled by the square root of the hours), and a quiet "
        "move: 2 or more usual moves with no event behind it. Sell the news: an event that was expected (tagged so, or "
        "in the news for 2 days or more) landed in the last day with clearly good news carried by 4 or more outlets, "
        "after the 7 days before it rose 1.5 or more usual weekly moves ('watch'), and the price is now below where it "
        "was when the news landed ('showing'). Bad news priced in mirrors it. Also: days to the next scheduled event "
        "a headline named for this asset."),
    interpretation=(
        "How much news there is on the asset, which way it reads, and whether the price agrees. A quiet move is a "
        "price move with no story behind it (a flush or squeeze rather than news). Sell the news: good news that was "
        "already expected and already in the price can mark a top; bad news priced in can mark a bottom."),
    limitations=(
        "AI-tagged headlines, not articles; tags can be wrong. Ripples' history starts on 3 Dec 2026 and outlets have "
        "been stamped with when the wire found them since 7 Dec 2026, so replays before then count fewer outlets. "
        "Small assets often have no news at all ('none'), which says nothing either way. Not tested for what "
        "followed."),
)
def news_asset(ctx, timeframe, params):
    loaded = ctx.news()
    if not loaded or loaded.get("error"):
        return SignalResult(ref={}, subject=ctx.subject, status=MISSING,
                            notes=[(loaded or {}).get("error") or "No news loaded."])
    frame, _candles, failed = closed_candles(ctx, "1h", 30)
    if failed:
        return failed
    now = pd.Timestamp(ctx.now)
    now = now.tz_localize("UTC") if now.tzinfo is None else now
    end = now.timestamp()
    strict = bool(loaded.get("strict"))
    hours = params["hours"]
    mine = [s for s in known(loaded.get("asset") or [], end, strict) if s["_outlets"] >= MIN_OUTLETS]
    market = known(loaded.get("market") or [], end, strict)

    recent = [s for s in mine if end - s["_t"] <= hours * 3600]
    before = [s for s in mine if hours * 3600 < end - s["_t"] <= 2 * hours * 3600]
    week = [s for s in mine if hours * 3600 < end - s["_t"] <= 7 * 24 * 3600]
    ev_recent, ev_week = _events(recent), _events(week)
    usual_events = len(ev_week) / ((7 * 24 - hours) / hours) if ev_week else 0.0
    mood_now, mood_before = _mood(recent), _mood(before)
    top = max(recent, key=lambda s: (s["_outlets"], s["_t"])) if recent else None

    shocks = [s for s in market if end - s["_t"] <= hours * 3600 and s.get("sentiment") is not None
              and abs(float(s["sentiment"])) >= SHOCK_MOOD
              and outlets_by(s, min(end, s["_t"] + SHOCK_HOURS * 3600), strict) >= SHOCK_OUTLETS]
    shock = max(shocks, key=lambda s: s["_outlets"]) if shocks else None

    close = float(frame["close"].iloc[-1])
    usual = _usual_hour(frame)
    moved = _in_moves(close, _close_at(frame, end - hours * 3600), usual, hours)

    # sell the news / bad news priced in
    threads = _events([s for s in mine if end - s["_t"] <= 10 * 24 * 3600])
    stn, pin, landed_info = "none", "none", None
    for name, stories in threads.items():
        landed = [s for s in stories if end - s["_t"] <= LANDED_WITHIN * 3600 and s["_outlets"] >= LANDED_OUTLETS
                  and s.get("sentiment") is not None and abs(float(s["sentiment"])) >= LANDED_MOOD]
        if not landed:
            continue
        peak = max(landed, key=lambda s: s["_outlets"])
        good = float(peak["sentiment"]) > 0
        first = min(s["_t"] for s in stories)
        expected = any(s.get("expected") == "expected" for s in stories) or peak["_t"] - first >= ANTICIPATED_HOURS * 3600
        if not expected:
            continue
        at = _close_at(frame, peak["_t"])
        run = _in_moves(at, _close_at(frame, peak["_t"] - 7 * 24 * 3600), usual, 7 * 24)
        if run is None or (run < RUN_UP if good else run > -RUN_UP):
            continue
        since = (end - peak["_t"]) / 3600
        failed_now = at is not None and since >= 1 and (close < at if good else close > at)
        label = "showing" if failed_now else "watch"
        if good and (stn == "none" or label == "showing"):
            stn = label
        if not good and (pin == "none" or label == "showing"):
            pin = label
        if landed_info is None or label == "showing":
            landed_info = {"title": str(peak.get("title") or "")[:160], "outlets": peak["_outlets"],
                           "mood": float(peak["sentiment"]), "hours_ago": round(since, 1), "thread": name,
                           "run_up_x_usual": run, "price_then": at, "price_now": close}

    today = now.date().isoformat()
    ahead = sorted(str(s["event_on"])[:10] for s in mine if s.get("event_on") and str(s["event_on"])[:10] >= today)
    value = {
        "stories_recent": len(ev_recent),
        "outlets_recent": sum(max(s["_outlets"] for s in v) for v in ev_recent.values()),
        "coverage_vs_usual": round(len(ev_recent) / usual_events, 2) if usual_events else None,
        "mood_recent": mood_now, "mood_before": mood_before,
        "mood_swing": round(mood_now - mood_before, 3) if mood_now is not None and mood_before is not None else None,
        "news_side": _side(mood_now),
        "top_story": None if top is None else {
            "title": str(top.get("title") or "")[:160], "outlets": top["_outlets"],
            "mood": None if top.get("sentiment") is None else float(top["sentiment"]),
            "hours_ago": round((end - top["_t"]) / 3600, 1), "thread": top.get("thread"),
            "expected": top.get("expected")},
        "market_shock": shock is not None,
        "market_shock_side": "none" if shock is None else _side(float(shock["sentiment"])),
        "move_x_usual": moved,
        "quiet_move": bool(moved is not None and abs(moved) >= QUIET_MOVE and not recent),
        "sell_the_news": stn, "bad_news_priced_in": pin, "landed": landed_info,
        "event_in_days": (pd.Timestamp(ahead[0]).date() - now.date()).days if ahead else None,
        "window_hours": hours,
    }
    last_seen = max([s["_t"] for s in mine] or [0])
    return SignalResult(
        ref={}, subject=ctx.subject, status=OK, confirmation=CONFIRMED, value=value,
        observed_at=iso(frame.index[-1]), available_at=iso(pd.Timestamp(last_seen, unit="s", tz="UTC")) if last_seen else None,
        evidence={"events_recent": list(ev_recent)[:10], "events_week": len(ev_week),
                  "market_shock": None if shock is None else str(shock.get("title") or "")[:160]},
        provenance=[SOURCE],
        notes=["AI-tagged headlines; descriptions, not forecasts."],
    )
