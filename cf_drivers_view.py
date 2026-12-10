"""🧭 The Drivers tab of a commodity or currency asset page (phase 2 of Commodities and Forex, 10 Dec 2026; mock-up
"Commodities and Forex: Drivers (phase 2)", approved). Everything a card needs, as plain numbers and words:

- positioning, rates and stocks from the daily drivers file (cf_drivers.py, briefings bucket drivers/cf_drivers.json);
- seasonality (each calendar month over the last 15 years) and the links to Bitcoin, the S&P 500 and the dollar
  (30-day correlation of daily moves), worked out here from daily prices;
- the Tides currents that matter for this asset, from the latest Tides snapshot;
- the next scheduled events that matter for it (the macro calendar).

Only the cards that fit an asset are returned. Every card says how its number reads, with a plain verdict, and each
reading runs from -100 to +100 like Trend, Stretch and Flow. Descriptive, not a forecast.
"""
from __future__ import annotations

import json
import math
import time
from datetime import datetime, timedelta, timezone

from i18n import t

BUCKET, PATH = "briefings", "drivers/cf_drivers.json"
_FILE: dict = {"at": 0.0, "data": None}
FILE_SECONDS = 600
SEASON_YEARS = 15
LINK_DAYS = 30

# The Tides currents that matter for each kind of asset, and how a rise in the current tends to push it (+1 with,
# -1 against). Group keys are those in cf_assets.json.
CURRENTS = {
    "GC=F": [("dollar", -1), ("long_rates", -1), ("fear", 1)],
    "SI=F": [("dollar", -1), ("long_rates", -1), ("copper_gold", 1)],
    "metals_precious": [("dollar", -1), ("copper_gold", 1)],
    "metals_industrial": [("copper_gold", 1), ("dollar", -1)],
    "energy": [("copper_gold", 1), ("dollar", -1)],
    "grains": [("dollar", -1)],
    "softs": [("dollar", -1)],
    "usd_base": [("dollar", 1), ("short_rates", 1)],
    "usd_quote": [("dollar", -1), ("short_rates", -1)],
    "yen_quote": [("fear", -1)],
    "DX-Y.NYB": [("short_rates", 1), ("fear", 1)],
}
# Scheduled events from the macro calendar that matter for each kind (by the calendar's kinds)
EVENTS = {"commodity": ("fomc", "cpi", "jobs"), "forex": ("fomc", "cpi", "jobs", "ppi")}


def _file(db) -> dict:
    if _FILE["data"] is not None and time.time() - _FILE["at"] < FILE_SECONDS:
        return _FILE["data"]
    try:
        raw = db.storage.from_(BUCKET).download(PATH)
        _FILE.update(at=time.time(), data=json.loads(raw))
    except Exception as exc:
        print(f"Drivers file not read: {type(exc).__name__}")
        _FILE.update(at=time.time(), data=_FILE["data"] or {"assets": {}})
    return _FILE["data"]


def _closes(kind: str, asset_id: str):
    import set_history

    frame = set_history.full_daily(kind, asset_id)
    if frame is None or frame.empty or "close" not in frame:
        return None
    return frame["close"].astype(float)


# --------------------------------------------------------------------------------------------------- pure parts

def verdict(reading: float | None, up: str, down: str, middle: str, edge: float = 30) -> tuple[str, str]:
    """(words, tone) for a reading: tone "up", "down" or "flat"."""
    if reading is None:
        return "", "flat"
    return (up, "up") if reading >= edge else (down, "down") if reading <= -edge else (middle, "flat")


def seasonality(closes, now: datetime) -> dict | None:
    """Each calendar month over the last SEASON_YEARS full years: the share of years it rose and its middle move, and
    this month so far. Reading: how one-sided this month has been (all years up = +100, all down = -100)."""
    import pandas as pd

    if closes is None or len(closes) < 400:
        return None
    s = closes.copy()
    s.index = pd.to_datetime(s.index).tz_localize(None) if getattr(s.index, "tz", None) is not None else pd.to_datetime(s.index)
    monthly = s.resample("ME").last().dropna()
    moves = monthly.pct_change().dropna() * 100
    moves = moves[(moves.index.year >= now.year - SEASON_YEARS) & (moves.index.year < now.year)]
    if moves.index.year.nunique() < 5:
        return None
    months = []
    for m in range(1, 13):
        mv = moves[moves.index.month == m]
        if len(mv):
            months.append({"month": m, "years": len(mv), "rose": int((mv > 0).sum()), "share_up": round(100 * (mv > 0).mean()),
                           "middle": round(float(mv.median()), 1)})
    this = next((x for x in months if x["month"] == now.month), None)
    if not this:
        return None
    start = s[s.index < pd.Timestamp(now.year, now.month, 1)]
    so_far = round(100 * (float(s.iloc[-1]) / float(start.iloc[-1]) - 1), 1) if len(start) else None
    return {"months": months, "now": {**this, "so_far": so_far}, "reading": round(2 * this["share_up"] - 100),
            "first_year": int(moves.index.year.min()), "last_year": int(moves.index.year.max())}


def link(a, b, days: int = LINK_DAYS) -> dict | None:
    """30-day correlation of daily moves (-1 to +1) and its 6-month history, every two weeks; reading ×100."""
    import pandas as pd

    if a is None or b is None:
        return None
    x = a.copy(); y = b.copy()
    for s in (x, y):
        s.index = pd.to_datetime(s.index).normalize()
        if getattr(s.index, "tz", None) is not None:
            s.index = s.index.tz_localize(None)
    joint = pd.concat([x.pct_change(), y.pct_change()], axis=1, join="inner").dropna()
    if len(joint) < days + 10:
        return None
    roll = joint.iloc[:, 0].rolling(days).corr(joint.iloc[:, 1]).dropna()
    if not len(roll):
        return None
    now = float(roll.iloc[-1])
    past = roll.iloc[-130:].iloc[::10]
    usual = float(roll.iloc[-260:].median()) if len(roll) > 60 else None
    return {"value": round(now, 2), "reading": round(100 * now), "usual": None if usual is None else round(usual, 2),
            "history": [{"date": d.date().isoformat(), "value": round(float(v), 2)} for d, v in past.items()]}


def link_words(v: float | None) -> tuple[str, str]:
    if v is None:
        return "", "flat"
    if v >= 0.5:
        return t("Strong"), "up"
    if v >= 0.25:
        return t("Some"), "up"
    if v <= -0.5:
        return t("Opposite"), "down"
    if v <= -0.25:
        return t("Somewhat opposite"), "down"
    return t("Weak"), "flat"


def currents_for(cf: dict) -> list[tuple[str, int]]:
    ticker, group, market = cf["ticker"], cf["group"], cf["market"]
    if ticker in CURRENTS:
        return CURRENTS[ticker]
    if market == "commodity":
        return CURRENTS.get(group, [("dollar", -1)])
    sym = cf.get("symbol", "")
    out = []
    if sym.startswith("USD/"):
        out += CURRENTS["usd_base"]
    elif sym.endswith("/USD"):
        out += CURRENTS["usd_quote"]
    if sym.endswith("/JPY"):
        out += CURRENTS["yen_quote"]
    return out


def tides_cards(snapshot: dict | None, cf: dict) -> list[dict]:
    """The Tides currents that matter for this asset: how each is moving and whether that helps (tailwind) or weighs
    (headwind), by its usual pull on the asset."""
    out = []
    cur = (snapshot or {}).get("currents") or {}
    for key, pull in currents_for(cf):
        c = cur.get(key) or {}
        if c.get("status") != "ok":
            continue
        d = c.get("direction")
        moving = 1 if d == "rising" else -1 if d == "falling" else 0
        effect = moving * pull
        out.append({"key": key, "name": t(c.get("name") or key), "direction": d, "change_7": c.get("change_7"),
                    "change_30": c.get("change_30"), "unit": c.get("unit"),
                    "verdict": t("Tailwind") if effect > 0 else t("Headwind") if effect < 0 else t("Neutral"),
                    "tone": "up" if effect > 0 else "down" if effect < 0 else "flat"})
    return out


def next_events(cf: dict, now: datetime) -> list[dict]:
    import macro_calendar

    kinds = EVENTS.get(cf["market"], ())
    out = [{"name": e["name"], "at": e["at"].isoformat(), "kind": e["kind"]}
           for e in macro_calendar.upcoming(now, days=21) if e["kind"] in kinds and e["at"] >= now][:3]
    return out


# -------------------------------------------------------------------------------------------------------- page

def drivers(db, asset_id: str, lang: str = "en", now: datetime | None = None) -> dict:
    import cf_markets
    import i18n
    import tides

    now = now or datetime.now(timezone.utc)
    cf = cf_markets.assets().get(str(asset_id or "").upper())
    if not cf:
        return {"available": False}
    with i18n.using(lang):
        f = (_file(db).get("assets") or {}).get(cf["ticker"]) or {}
        cards = {}
        if f.get("positioning"):
            p = f["positioning"]
            w, tone = verdict(p["reading"], t("Crowded long"), t("Crowded short"), t("Middle of its range"), edge=60)
            cards["positioning"] = {**p, "verdict": w, "tone": tone}
        if f.get("rates"):
            r = f["rates"]
            w, tone = verdict(r["reading"], t("Widening"), t("Narrowing"), t("Steady"))
            cards["rates"] = {**r, "verdict": w, "tone": tone}
        if f.get("stocks"):
            s = f["stocks"]
            w, tone = verdict(s["reading"], t("Below normal"), t("Above normal"), t("About normal"), edge=20)
            cards["stocks"] = {**s, "verdict": w, "tone": tone}
        mine = _closes("equity", cf["ticker"])
        if cf["market"] == "commodity":
            sz = seasonality(mine, now)
            if sz:
                w, tone = verdict(sz["reading"], t("Leans up"), t("Leans down"), t("No clear pattern"), edge=20)
                cards["seasonality"] = {**sz, "verdict": w, "tone": tone}
        links = {}
        for key, (kind, aid, name) in {"bitcoin": ("crypto", "bitcoin", "Bitcoin"), "sp500": ("equity", "SPY", "S&P 500"),
                                       "dollar": ("equity", "DX-Y.NYB", t("US dollar"))}.items():
            if aid == cf["ticker"]:
                continue
            lk = link(mine, _closes(kind, aid))
            if lk:
                w, tone = link_words(lk["value"])
                links[key] = {**lk, "name": name, "verdict": w, "tone": tone}
        if links:
            cards["links"] = links
        try:
            snap = tides.latest(db)
        except Exception:
            snap = None
        tc = tides_cards(snap, cf)
        if tc:
            cards["tides"] = tc
        events = next_events(cf, now)
        return {"available": bool(cards), "asset": {"ticker": cf["ticker"], "name": cf["name"], "market": cf["market"]},
                "cards": cards, "events": events, "summary": summary(cf, cards), "made_at": (_file(db) or {}).get("made_at")}


def summary(cf: dict, cards: dict) -> str:
    """Two plain sentences: how many drivers lean which way, then the one most worth knowing."""
    tones = []
    for k in ("positioning", "rates", "stocks", "seasonality"):
        if k in cards:
            tones.append(cards[k]["tone"] if k != "positioning" else "flat")    # crowding is a caution, not a lean
    tones += [c["tone"] for c in cards.get("tides", [])]
    up, down = tones.count("up"), tones.count("down")
    n = len(tones)
    if not n:
        return ""
    if up > down:
        lead = t("{up} of {n} drivers lean up for {name}.", up=up, n=n, name=cf["name"])
    elif down > up:
        lead = t("{down} of {n} drivers lean down for {name}.", down=down, n=n, name=cf["name"])
    else:
        lead = t("{name}'s drivers are mixed.", name=cf["name"])
    p = cards.get("positioning")
    extra = ""
    if p and p["percentile"] >= 80:
        extra = t("Speculators are already heavily long, which has often come before pauses.")
    elif p and p["percentile"] <= 20:
        extra = t("Speculators are already heavily short, which has often come before rebounds.")
    elif (cards.get("links") or {}).get("bitcoin", {}).get("value", 0) >= 0.5:
        extra = t("It has been moving with Bitcoin this month.")
    return (lead + " " + extra).strip()
