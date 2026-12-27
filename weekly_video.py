"""🏮 "Shore Leave": the weekly commodities and currencies video, on Sundays (agreed with Angus 23-24 Dec 2026).

The daily video's layout and type (video/daily/forecast.html, so the two can't drift apart) in mahogany and brass, with the
crew's quayside clips. Every sentence with a figure is written here, by code, from the same closes the screen shows; the
headlines are quoted as published, never rewritten. No AI writes any of it (27 Dec 2026).

What the figures mean (trader review, 27 Dec 2026):
- One date for everything: the last day all ten markets have a final close. The week runs from the last close of the week
  before (Friday to Friday; a holiday week is said to be one). The month runs from the same day a month earlier.
- A commodity is ONE futures contract throughout (named on screen), never Yahoo's continuous front month: when that switches
  to the next contract, the price jumps without anyone having gained or lost it.
- A commodity's close is the exchange's settlement, the figure the news quotes. Yahoo's last daily bar for oil and gas is only
  the last trade until the next session opens (24 Dec 2026: US oil "down 0.1%" on the week, settled up 0.3%), so the last day
  comes from its settlement field (futures_recorder.last_settlement).
- A currency's close is its price at 17:00 in New York, from the hourly prices. Yahoo's daily bar for a currency ends as its
  day begins, so "24 December" is the evening of the 23rd (measured 27 Dec 2026, fixes register V8).
- What is told is kept with the video (shore-<day>.json): each market's ticker, dates and closes. recheck() loads those same
  dates again before anything is posted; a figure that is missing, unread or different stops it.

    python weekly_video.py --library <clips> --out out/shore [--presenter cook] [--now 2026-12-27T06:00]
"""
from __future__ import annotations

import json
import os
import random
import re
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import daily_video as dv

HERE = Path(__file__).resolve().parent
SHORE = HERE / "video" / "shore"
MUSIC = HERE / "video" / "music" / "video_tracks" / "shore-leave.mp3"
FREEZE = SHORE / "design" / "freeze.json"
ZONE = "Asia/Bangkok"

# key, name on screen, name in speech, unit on screen, unit in speech, decimals, days a contract's delivery month must be away
COMMODITIES = [
    ("GC=F", "Gold", "gold", "an ounce", "an ounce", 0, 25), ("SI=F", "Silver", "silver", "an ounce", "an ounce", 2, 25),
    ("BZ=F", "Brent oil", "Brent oil", "a barrel", "a barrel", 2, 45),
    ("NG=F", "Natural gas", "US natural gas", "a million BTU", "", 3, 25),
    ("HG=F", "Copper", "copper", "a pound", "a pound", 2, 25)]
# key, name on screen, the line under it, decimals
CURRENCIES = [("DX-Y.NYB", "Dollar index", "against six currencies", 2), ("EURUSD=X", "Euro", "in US dollars", 4),
              ("GBPUSD=X", "Pound", "in US dollars", 4), ("USDJPY=X", "US dollar", "in Japanese yen", 2),
              ("AUDUSD=X", "Aussie dollar", "in US dollars", 4)]
CHECK_TOLERANCE = 0.005          # a close may differ this much (0.5%) between the price load and our own daily record
MIN_CLOSES = 15                  # fewer in the month: the market is not told, and the video stops


class NotReady(RuntimeError):
    """Something the video needs is missing or wrong: the job fails and says what."""


# ---------------------------------------------------------------------------------------------------------- the figures

def _closes(ticker: str, load, now: datetime) -> tuple[dict[str, float], float]:
    """({day: close}, volume of the last five) of finished days, Monday to Friday, before today in New York."""
    import chart_data

    if ticker.endswith("=X"):
        return _currency_closes(ticker, load, now), 0.0
    got = load("equity", ticker, "1D", "3M")
    if got.get("error"):
        raise NotReady(f"{ticker}: {got['error']}")
    c = chart_data.confirmed(got["candles"]).dropna(subset=["close"])
    out = {}
    for at, value in c["close"].items():
        day = at.date()
        if day.weekday() < 5 and day <= last_friday(now):
            out[day.isoformat()] = float(value)
    volume = float(c["volume"].tail(5).fillna(0).sum()) if "volume" in c else 0.0
    return out, volume


def _currency_closes(ticker: str, load, now: datetime) -> dict[str, float]:
    """{day: the price at 17:00 in New York}, the currency market's own end of day, from the hourly prices."""
    import chart_data

    got = load("equity", ticker, "1h", "3M")
    if got.get("error"):
        raise NotReady(f"{ticker}: {got['error']}")
    c = chart_data.confirmed(got["candles"]).dropna(subset=["close"])
    out = {}
    for at, value in zip(c.index.tz_convert("America/New_York"), c["close"]):
        if 13 <= at.hour < 17 and at.weekday() < 5 and at.date() <= last_friday(now):     # the last hour that ended by 17:00
            out[at.date().isoformat()] = float(value)
    return out


def settle(ticker: str, closes: dict[str, float], settlement=None) -> dict[str, float]:
    """The closes with the last day's official settlement in place of the last trade."""
    import futures_recorder

    days = sorted(closes)
    got = (settlement or futures_recorder.last_settlement)(ticker)
    if len(days) < 2 or not got or abs(got / closes[days[-1]] - 1) > 0.02:
        raise NotReady(f"{ticker}: no settlement for {days[-1] if days else 'any day'}")
    if abs(got / closes[days[-2]] - 1) < 1e-6 and abs(closes[days[-1]] / closes[days[-2]] - 1) > 1e-6:
        raise NotReady(f"{ticker}: Yahoo still shows the settlement of {days[-2]}")
    return {**closes, days[-1]: float(got)}


def last_friday(now: datetime) -> date:
    """The Friday the video's week ends on: the latest one already over in New York."""
    from zoneinfo import ZoneInfo

    d = now.astimezone(ZoneInfo("America/New_York")).date() - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - 4) % 7)


def contract_for(key: str, away: int, load, now: datetime, settlement=None) -> tuple[str, date, dict, dict]:
    """(contract ticker, delivery month, its closes, the same before the settlement took the last trade's place): the most traded contract that doesn't expire for a while."""
    import futures_recorder

    end = last_friday(now)
    choices = [(t, m) for t, m in futures_recorder.contracts(key, end) if (m - end).days >= away][:3]
    found = []
    for t, month in choices:
        try:
            closes, volume = _closes(t, load, now)
        except NotReady:
            continue
        if closes:
            found.append((volume, -len(found), t, month, closes))
    if not found:
        raise NotReady(f"{key}: no futures contract with prices")
    _v, _i, t, month, closes = max(found, key=lambda x: x[:2])
    return t, month, settle(t, closes, settlement), closes


def _month_back(d: date) -> date:
    y, m = (d.year, d.month - 1) if d.month > 1 else (d.year - 1, 12)
    for day in range(d.day, d.day - 4, -1):
        try:
            return date(y, m, day)
        except ValueError:
            continue
    raise ValueError(d)


def _pct(a: float, b: float) -> float:
    return round((a / b - 1) * 100, 1) + 0.0            # + 0.0: never "-0.0"


def figures(load=None, now: datetime | None = None, settlement=None) -> dict:
    """Every price and change the video tells, with the tickers, dates and closes they come from."""
    now = now or datetime.now(timezone.utc)
    if load is None:
        import chart_data

        chart_data.retry(chart_data.BATCH_WAITS, 180)
        load = chart_data.load_candles
    rows = []
    for key, name, spoken, unit, unit_said, decimals, away in COMMODITIES:
        ticker, month, closes, traded = contract_for(key, away, load, now, settlement)
        rows.append({"key": key, "ticker": ticker, "group": "cargo", "name": name, "spoken": spoken, "decimals": decimals,
                     "unit_said": unit_said, "sub": f"{month:%b %Y}, $ {unit}", "contract": f"{month:%B %Y}", "all": closes, "traded": traded})
    for key, name, sub, decimals in CURRENCIES:
        rows.append({"key": key, "ticker": key, "group": "money", "name": name, "spoken": name.lower(), "decimals": decimals,
                     "sub": sub, "all": _closes(key, load, now)[0]})
    common = sorted(set.intersection(*(set(r["all"]) for r in rows)))
    if not common:
        raise NotReady("No day on which all ten markets have a close")
    end = date.fromisoformat(common[-1])
    if (last_friday(now) - end).days > 3:
        raise NotReady(f"The newest day all ten markets have is {end}")
    monday = end - timedelta(days=end.weekday())
    before = [d for d in common if d < monday.isoformat()]
    earlier = [d for d in common if d <= _month_back(end).isoformat()]
    if not before or not earlier or (monday - date.fromisoformat(before[-1])).days > 5 \
            or (_month_back(end) - date.fromisoformat(earlier[-1])).days > 5:
        raise NotReady("The week's or the month's starting close is missing")
    week_from, month_from = before[-1], earlier[-1]
    days = [d for d in common if d >= month_from]
    if len(days) < MIN_CLOSES:
        raise NotReady(f"Only {len(days)} days with every market's close in the month")
    for r in rows:
        closes = r.pop("all")
        r["close"], r["close_week"], r["close_month"] = closes[end.isoformat()], closes[week_from], closes[month_from]
        r["week"], r["month"] = _pct(r["close"], r["close_week"]), _pct(r["close"], r["close_month"])
        if "traded" in r:
            r["traded"] = r["traded"].get(end.isoformat())
        r["price"] = price_words(r)
        r["spark"] = [round(closes[d], 6) for d in days]
    return {"end": end.isoformat(), "week_from": week_from, "month_from": month_from,
            "days_in_week": len([d for d in common if d >= monday.isoformat()]), "rows": rows}


def price_words(r: dict) -> str:
    return ("$" if r["group"] == "cargo" else "") + f"{r['close']:,.{r['decimals']}f}"


def against_our_record(db, fig: dict) -> list[str]:
    """Where a futures close differs from the one our own recorder saved that evening (public.futures_contracts), and how many
    could be compared: it catches a wrong contract or day (both come from Yahoo, so not a wrong price). The recorder started in mid-December 2026, so the month's first close is compared from mid-January.
    The last day is compared by its last trade, which is what the recorder keeps: the settlement told in the video can rightly be
    further from it (architecture review, 27 Dec 2026)."""
    out, compared = [], 0
    for r in fig["rows"]:
        if r["group"] != "cargo":
            continue
        got = db.table("futures_contracts").select("trade_date,close").eq("contract", r["ticker"]).in_(
            "trade_date", [fig["end"], fig["week_from"], fig["month_from"]]).execute().data or []
        ours = {str(x["trade_date"])[:10]: float(x["close"]) for x in got}
        for day, told in ((fig["end"], r.get("traded") or r["close"]), (fig["week_from"], r["close_week"]), (fig["month_from"], r["close_month"])):
            if day in ours:
                compared += 1
                if abs(told / ours[day] - 1) > CHECK_TOLERANCE:
                    out.append(f"{r['name']} on {day}: {told:g} loaded, {ours[day]:g} in our daily record")
    print(f"Futures closes compared with our own daily record: {compared}, different: {len(out)}", flush=True)
    return out


def recheck(told: dict, load=None, now: datetime | None = None, settlement=None) -> list[str]:
    """The figures told, loaded again for the same tickers and days. Anything missing, unread or different is a problem: an
    empty list is the only answer that lets the video be posted."""
    now = now or datetime.now(timezone.utc)
    if load is None:
        import chart_data

        chart_data.retry(chart_data.BATCH_WAITS, 120)
        load = chart_data.load_candles
    out = []
    rows = told.get("rows") or []
    if len(rows) != len(COMMODITIES) + len(CURRENCIES):
        return [f"{len(rows)} markets told, not {len(COMMODITIES) + len(CURRENCIES)}"]
    for r in rows:
        try:
            closes, _v = _closes(r["ticker"], load, now)
            if r["group"] == "cargo" and max(closes) == told["end"]:
                closes = settle(r["ticker"], closes, settlement)
            end, week, month = (closes[told[k]] for k in ("end", "week_from", "month_from"))
        except Exception as exc:  # noqa: BLE001  an unread price must stop the post, never pass
            out.append(f"{r['name']}: not read ({type(exc).__name__})")
            continue
        for label, was, is_now in (("week", r["week"], _pct(end, week)), ("month", r["month"], _pct(end, month))):
            if abs(was - is_now) > 0.15:
                out.append(f"{r['name']}: {label} told {was:+.1f}%, now {is_now:+.1f}%")
        if abs(end / r["close"] - 1) > 0.002:
            out.append(f"{r['name']}: price told {r['close']:g}, now {end:g}")
    return out


# --------------------------------------------------------------------------------------------------------- the sentences

def _day(iso: str, year: bool = False) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B}" + (f" {d.year}" if year else "")


def _said(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"the {dv._ordinal(d.day)} of {d:%B}"


def _went(x: float) -> str:
    return "was little changed" if x == 0 else f"{'rose' if x > 0 else 'fell'} {abs(x):.1f} percent"


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def biggest(fig: dict) -> list[dict]:
    """The commodities, largest move of the week first."""
    return sorted((r for r in fig["rows"] if r["group"] == "cargo"), key=lambda r: -abs(r["week"]))


def date_words(fig: dict, day: datetime) -> str:
    end = date.fromisoformat(fig["end"])
    out = f"{day:%A}, {_said(day.date().isoformat())}. Prices are from {end:%A}'s close, {_said(fig['end'])}."
    return out + (" It was a short holiday week." if fig["days_in_week"] < 5 else "")


def headline(fig: dict) -> str:
    top = biggest(fig)[0]
    if top["week"] == 0:
        return "A quiet week for our five commodities"
    # "of our five": others we don't follow can move more (24 Dec 2026: platinum +4.4%, heating oil -5.2%)
    return f"{top['name']} {'up' if top['week'] > 0 else 'down'} {abs(top['week']):.1f}%, the biggest mover of our five commodities"


def cargo_words(fig: dict) -> str:
    out = []
    for i, r in enumerate(biggest(fig)):
        price = f"{r['close']:,.{r['decimals']}f} dollars" + (f" {r['unit_said']}" if r["unit_said"] else "")
        if i == 0:
            move = f"{_cap(r['spoken'])} {_went(r['week'])} over the week, " + ("at " if r["week"] == 0 else "to ") + price + "."
            since = "it is little changed" if r["month"] == 0 else f"it is {'up' if r['month'] > 0 else 'down'} {abs(r['month']):.1f} percent"
            out.append(f"{move} Since {_said(fig['month_from'])}, {since}.")
            if r["key"] == "NG=F" and r["week"]:
                out.append("Natural gas often swings more than the others.")
        else:
            out.append(f"{_cap(r['spoken'])} {_went(r['week'])}, {'at' if r['week'] == 0 else 'to'} {price}.")
    return " ".join(out)


def money_words(fig: dict) -> str:
    by = {r["key"]: r for r in fig["rows"]}
    to = lambda k: "at" if by[k]["week"] == 0 else "to"                          # noqa: E731
    dollars = lambda k: (f"{by[k]['close'] * 100:.0f} US cents" if by[k]["close"] < 1 else f"{by[k]['close']:.2f} US dollars")     # noqa: E731
    yen = by["USDJPY=X"]
    return (f"The dollar index, which measures the dollar against six major currencies, {_went(by['DX-Y.NYB']['week'])} over the week. "
            f"The euro {_went(by['EURUSD=X']['week'])}, {to('EURUSD=X')} {dollars('EURUSD=X')}. "
            f"The pound {_went(by['GBPUSD=X']['week'])}, {to('GBPUSD=X')} {dollars('GBPUSD=X')}. "
            f"The Australian dollar {_went(by['AUDUSD=X']['week'])}, {to('AUDUSD=X')} {dollars('AUDUSD=X')}. "
            f"Against the yen, the US dollar {_went(yen['week'])}. One dollar buys about {yen['close']:.0f} yen.")


# ---- below deck: at most three dated facts from the daily drivers file. Where they stood, never what comes next.
POSITIONS = {"GC=F": "gold", "SI=F": "silver", "CL=F": "US crude oil", "NG=F": "US natural gas", "HG=F": "copper",
             "EURUSD=X": "euro", "GBPUSD=X": "pound", "USDJPY=X": "Japanese yen", "AUDUSD=X": "Australian dollar"}
FLIPPED = {"USDJPY=X"}            # the file turns yen futures round to read as USD/JPY: turned back here


def drivers(data: dict, now: datetime) -> list[dict]:
    """[{title, text, note}], at most three: US gas and oil in storage when 5% or more from the usual for the time of year,
    then the two most stretched positions of large speculators."""
    made = datetime.fromisoformat(str(data.get("made_at")).replace("Z", "+00:00"))
    if not data.get("assets") or now - made > timedelta(hours=36):
        raise NotReady("The daily drivers file is missing or old")
    fresh = lambda d: (now.date() - date.fromisoformat(d["as_of"])).days <= 14     # noqa: E731
    out = []
    for key, what in (("NG=F", "natural gas"), ("CL=F", "crude oil")):
        s = (data["assets"].get(key) or {}).get("stocks")
        if s and fresh(s) and abs(round(s["vs_normal_pct"])) >= 5:
            side = "above" if s["vs_normal_pct"] > 0 else "below"
            out.append({"title": f"US {what} in storage: about {abs(s['vs_normal_pct']):.0f}% {side} usual",
                        "text": f"US {what} in storage was about {abs(s['vs_normal_pct']):.0f} percent {side} its five-year average "
                                f"for the time of year, in the week to {_said(s['as_of'])}.",
                        "note": f"Against the five-year average for the time of year. Week to {_day(s['as_of'])}. Source: US EIA"})
    held = []
    for key, what in POSITIONS.items():
        p = (data["assets"].get(key) or {}).get("positioning")
        if not p or not fresh(p):
            continue
        net, pct = (-p["net"], 100 - p["percentile"]) if key in FLIPPED else (p["net"], p["percentile"])
        if min(pct, 100 - pct) <= 10 and net:
            held.append((min(pct, 100 - pct), what, net, pct, p["as_of"]))
    held = sorted(held)[:2]
    if len(held) == 2 and (held[0][2] > 0) == (held[1][2] > 0) and (held[0][3] <= 10) == (held[1][3] <= 10) and held[0][4] == held[1][4]:
        held = [(held[0][0], f"{held[0][1]} and {held[1][1]}", *held[0][2:])]              # the same thing twice is said once
    for _far, what, net, pct, as_of in held:
        side, other = ("rises", "falls") if net > 0 else ("falls", "rises")
        less = (net > 0) == (pct <= 10)                        # closer to even than usual, or further from it
        out.append({"title": f"{_cap(what)}: unusually {'few' if less else 'many'} net bets on {side}",
                    "text": f"On {_said(as_of)}, large speculators in {what} futures held more bets on {side} than on {other}, "
                            f"{'but by less' if less else 'and by more'} than in about nine of every ten weeks over three years.",
                    "note": f"Large speculators in futures, {_day(as_of)}: more bets on {side} than on {other}, {'but by less' if less else 'and by more'} "
                            "than in about nine of every ten weeks over three years. Source: CFTC"})
    return out[:3]


def drivers_words(facts: list[dict]) -> str:
    words = " ".join(f["text"] for f in facts)
    return words + (" That is where things stood, not where prices go next." if facts else "")


# ---- the talk of the harbour: real headlines, quoted as published
NAMES = {"GC=F": r"\bgold\b", "SI=F": r"\bsilver\b", "BZ=F": r"\b(oil|brent|crude)\b", "NG=F": r"\bnat(ural)?[- ]gas\b",
         "HG=F": r"\bcopper\b", "DX-Y.NYB": r"\bdollar\b", "USDJPY=X": r"\byen\b", "EURUSD=X": r"\beuro\b",
         "GBPUSD=X": r"\b(pound|sterling)\b", "AUDUSD=X": r"\b(aussie|australian dollar)\b"}
ALSO = {"BZ=F": ["CL=F"]}
KNOWN = ("reuters", "bloomberg", "cnbc", "financial times", "wall street journal", "wsj", "marketwatch", "associated press",
         "barron", "nasdaq", "yahoo", "anadolu", "kitco", "nikkei", "the guardian", "bbc", "economic times", "investing.com",
         "fxstreet", "fxempire", "business insider", "forbes", "cnn", "south china morning post", "oilprice")
NOT_NEWS = re.compile(r"\?|\d|\b(forecast|outlook|predict\w*|could|may|might|will|expect\w*|should|analysis|today|convert|vs|"
                      r"trade to watch|what|why|how|best|stocks?|shares?|etfs?|price to|chart|next year|ahead)\b", re.I)
AGAINST = {"USDJPY=X"}            # a rise in this pair is a fall for the yen the headline names


def headlines(reports: dict, fig: dict, want: int = 2) -> list[dict]:
    """[{title, source, about}]: from the commodities, biggest move first, then the currencies. Only a headline from a known
    publisher, from this week, that names the market, has one direction and it is the week's, and holds no figure or forecast."""
    out = []
    money = sorted((r for r in fig["rows"] if r["group"] == "money"), key=lambda r: -abs(r["week"]))
    for group in (biggest(fig), money):
        for r in group:
            move = -r["week"] if r["key"] in AGAINST else r["week"]
            picks = []
            for key in [r["key"], *ALSO.get(r["key"], [])]:
                for h in (reports.get(key) or {}).get("headlines") or []:
                    title = re.sub(r"\s+", " ", str(h.get("title") or "")).strip()
                    source, at = str(h.get("source") or ""), _when(h)
                    rank = next((i for i, k in enumerate(KNOWN) if k in source.lower()), None)
                    if rank is None or not move or at is None or at.date().isoformat() <= fig["week_from"]:
                        continue
                    up, down = bool(dv._UP.search(title)), bool(dv._DOWN.search(title))
                    if not re.search(NAMES[r["key"]], title, re.I) or NOT_NEWS.search(title) or len(title) > 95 or up == down or up != (move > 0):
                        continue
                    picks.append((0 if re.search(r"\bweek", title, re.I) else 1, rank, title, source))
            if picks:
                _w, _r, title, source = min(picks)
                out.append({"title": title, "source": source, "about": r["name"], "week": r["week"]})
                break
    return out[:want]


def _when(h: dict) -> datetime | None:
    from email.utils import parsedate_to_datetime

    for k in ("published", "published_at", "date", "time"):
        if h.get(k):
            for read in (parsedate_to_datetime, lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))):
                try:
                    return read(str(h[k]))
                except (TypeError, ValueError):
                    continue
    return None


def news_words(picks: list[dict]) -> str:
    said = [f"{_source(p['source'])}: {p['title'].rstrip('.')}." for p in picks]
    return "In the headlines. From " + " And from ".join(said) if said else ""


def _source(s: str) -> str:
    return re.sub(r"\.com$", " dot com", s.strip())


# ---- next week
BANKS = ("ECB", "BoE", "BoJ", "RBA")


def coming(now: datetime) -> list[dict]:
    """[{when, what, why, said}]: the scheduled events of the next eight days (the macro calendar, and the other central banks'
    decisions). When there is at most one, the next big one after it, with its date."""
    import central_banks
    import macro_calendar

    def item(day: date, what: str, why: str, later: bool = False) -> dict:
        return {"when": f"{day:%A} {day.day} {day:%B}", "what": what, "why": why, "later": later, "day": day.isoformat(),
                "said": f"on {day:%A} {_said(day.isoformat())}"}
    soon, after = [], []
    for e in macro_calendar.upcoming(now, 21):
        day = e["at"].date()
        what = e["name"] if e["kind"] == "holiday" else f"US {e['name'][0].lower() + e['name'][1:]}" if not e["name"].startswith(("US", "Fed", "FOMC")) else e["name"]
        why = "US shares don't trade that day." if e["kind"] == "holiday" else e["why"]
        (soon if (day - now.date()).days <= 8 else after).append(item(day, what, why))
    for decided in central_banks.fed_dates():                 # the Fed publishes its minutes three weeks after each decision
        day = decided + timedelta(days=21)
        if 0 <= (day - now.date()).days <= 8:
            soon.append(item(day, f"Minutes of the Fed's {decided:%B} meeting", "What the Fed's rate-setters said when they last met."))
    for bank in BANKS:
        try:
            got = central_banks.next_decision(bank, now.date())
            day = got.get("date") or got.get("day")
            day = date.fromisoformat(day) if isinstance(day, str) else day
            if day and 0 <= (day - now.date()).days <= 8:
                soon.append(item(day, f"{central_banks.name(bank)} interest-rate decision", ""))
        except Exception as exc:  # noqa: BLE001  one bank's calendar: said in the log, the others still count
            print(f"Next decision not read for {bank}: {type(exc).__name__}")
    soon.sort(key=lambda e: e["day"])
    if len(soon) <= 1 and after:
        soon.append({**after[0], "later": True})
    return soon[:3]


def week_words(events: list[dict]) -> str:
    if not events:
        return "No big scheduled events next week."
    out = []
    for e in events:
        what = re.sub(r"\s*\((.*?)\)", r" for \1", e["what"])
        out.append(f"The next big date after that is the {what}, {e['said']}." if e["later"] and out else
                   f"The next big date is the {what}, {e['said']}." if e["later"] else f"{_cap(e['said'])}: {'the ' + what[0].lower() + what[1:] if what.startswith('Minutes') else what}.")
    return " ".join(out)


# -------------------------------------------------------------------------------------------------------- page and clips

BRASS = [("--teal:#2dd4bf", "--teal:#e0b04f"), ("--soft:#a5b4cc", "--soft:#c9b49a"), ("background:#04102a;", "background:#170c07;"),
         ("width:100%; height:380px; }", "width:100%; height:150px; opacity:.8; }"), ("#dbe4f3", "#f1e6d8"),
         ("rgba(45,212,191", "rgba(224,176,79"), ("background:#0b1f45", "background:#2a160c"), ("#c7f9f1", "#f6e3b4"),
         ("#2dd4bf", "#e0b04f"), ("rgba(8,20,48,.78)", "rgba(30,16,10,.78)"), ("#60a5fa", "#e0b04f"), ("#0b2d72", "#402311"),
         ("rgba(37,99,235,.3)", "rgba(224,176,79,.3)"), ("#a5b4cc", "#c9b49a"), ("color:#04102a", "color:#170c07"),
         ('["#040d24", "#0a1c3d", "rgba(239,68,68,.18)"]', '["#140a06", "#25140a", "rgba(239,68,68,.18)"]')]


def page(folder: Path) -> Path:
    """The daily video's page in mahogany and brass, with the quay behind and this video's screens (video/shore/shore.js).
    Built from the daily page each time; a colour that is no longer there stops the job instead of leaving a blue patch."""
    html = dv.PAGE.read_text(encoding="utf-8")
    for old, new in BRASS:
        if old not in html:
            raise NotReady(f"The daily page changed: {old!r} is gone")
        html = html.replace(old, new)
    html = html.replace('<svg id="waves"', (SHORE / "quay.svg").read_text(encoding="utf-8") + '<svg id="waves"', 1)
    html = html.replace("</body>", f"<script>\n{(SHORE / 'shore.js').read_text(encoding='utf-8')}\n</script></body>", 1)
    out = folder / "shore.html"
    out.write_text(html, encoding="utf-8")
    return out


LEAD, TAIL = 0.3, 0.5              # the presenter's calm face is held this long before and after the words


def calm(clip: Path, out: Path) -> float:
    """The clip from its calm frame before the words to the one after them (freeze.json), each held a moment, so nobody's face
    jumps as it fades in or out. Returns its length. "shut": the eyes are closed until the words start, so that face isn't held."""
    f = json.loads(FREEZE.read_text())[clip.name]
    lead = 0.0 if f.get("shut") else LEAD
    length = f["b"] - f["a"] + lead + TAIL
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(clip), "-filter_complex",
                    f"[0:v]trim={f['a']}:{f['b']},setpts=PTS-STARTPTS,fps={dv.FPS},tpad=start_mode=clone:start_duration={lead}:"
                    f"stop_mode=clone:stop_duration={TAIL}[v];"
                    f"[0:a]atrim={f['a']}:{f['b']},asetpts=PTS-STARTPTS,adelay={int(lead * 1000)}:all=1,apad=whole_dur={length:.3f}[a]",
                    "-map", "[v]", "-map", "[a]", "-t", f"{length:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", str(out)], check=True)
    return length


JOIN_SPOKEN = "To join the beta, visit Market Navi dot A-I."       # the daily's line promises a full version to read: there is none
COINS = {"cargo": ["📦", "$"], "money": ["💱", "£"], "news": ["📰", "$"], "drivers": ["🛢️", "$"], "week": ["🧭", "$"]}
COIN_SECONDS = 1.0


def presenter(day: datetime, chances: dict, override: str | None = None) -> str:
    if override in dv.PRESENTERS:
        return override
    pool = {k: w for k, w in chances.items() if w > 0} or {"cap": 1}
    return random.Random(f"shore-{day.date().isoformat()}").choices(list(pool), list(pool.values()))[0]


ORDER = [("cap", "welcome"), ("narr", "date"), ("cap", "sign_cargo"), ("narr", "cargo"), ("cap", "sign_money"), ("narr", "money"),
         ("cap", "sign_news"), ("narr", "news"), ("cap", "sign_drivers"), ("narr", "drivers"), ("cap", "sign_week"), ("narr", "week"),
         ("cap", "signoff"), ("narr", "close")]


def build(db, library: Path, out: Path, models: Path, now: datetime | None = None, who: str | None = None, load=None,
          fig: dict | None = None, reports: dict | None = None, driver_file: dict | None = None) -> dict:
    from zoneinfo import ZoneInfo

    now = now or datetime.now(timezone.utc)
    t0 = time.time()
    out.mkdir(parents=True, exist_ok=True)
    work = out / "work"
    work.mkdir(exist_ok=True)
    day = now.astimezone(ZoneInfo(ZONE))
    if not MUSIC.exists():
        raise NotReady("The music is missing")
    if fig is None:
        fig = figures(load, now)
        wrong = against_our_record(db, fig)
        if wrong:
            raise NotReady("; ".join(wrong))
    if driver_file is None:
        import briefing

        driver_file = json.loads(db.storage.from_(briefing.BUCKET).download("drivers/cf_drivers.json"))
    if reports is None:
        reports = news(db, now)
    facts, picks, events = drivers(driver_file, now), headlines(reports, fig), coming(now)
    crew = dv.PRESENTERS[who := presenter(day, dv.crew_chances(db) if db else dict(dv.CHANCES), who)]
    said = f"{day:%A} {_said(day.date().isoformat())}"
    texts = {"intro": f"{dv.SPOKEN_NAME}. AI-powered market navigation.", "date": date_words(fig, day), "cargo": cargo_words(fig),
             "money": money_words(fig), "news": news_words(picks), "drivers": drivers_words(facts), "week": week_words(events),
             "close": f"That was Shore Leave for {said}, brought to you by {dv.SPOKEN_NAME}. {JOIN_SPOKEN}"}
    texts = {k: v for k, v in texts.items() if v}
    for k, v in texts.items():
        print(f"[{k}] {v}", flush=True)
    narr = {}
    for kind, text in texts.items():
        voice = (dv.CLOSE_VOICE, dv.CLOSE_SPEED, 0, 1.0) if kind == "close" else \
            (crew["voice"], crew["speed"], crew.get("pitch", 0), crew.get("gain", 1.0))
        path = work / f"narr_{kind}.wav"
        narr[kind] = {"file": str(path), "seconds": dv.speak(text, path, models, *voice)}
    rng, caps = random.Random(day.date().isoformat()), {}
    for side, kind in ORDER:
        if side == "cap" and (not kind.startswith("sign_") or kind[5:] in narr):
            clip = library / f"shore{who}_{kind}_{rng.choice((1, 2))}_1.mp4"
            if not clip.exists():
                raise NotReady(f"The clip {clip.name} is missing")
            ready = work / clip.name
            caps[kind] = {"file": clip.name, "src": str(ready), "seconds": calm(clip, ready), "gain": crew.get("gain", 1.0)}
    segs = [{**s, "start": round(s["start"] + dv.COVER_SECONDS, 3), "end": round(s["end"] + dv.COVER_SECONDS, 3)}
            for s in dv.timeline(caps, narr, order=ORDER)]
    rows = lambda group: [{k: r[k] for k in ("name", "sub", "price", "week", "month", "spark")} for r in fig["rows"] if r["group"] == group]   # noqa: E731
    end = date.fromisoformat(fig["end"])
    spec = {"date": f"{day:%A} {day.day} {day:%B} {day.year}", "weather": "stormy", "weather_icon": "🏮", "weather_word": "Evening in port",
            "headline": headline(fig), "presenter": {"key": who, "title": crew["title"]}, "cargo": rows("cargo"), "money": rows("money"),
            "news": picks, "facts": facts, "events": events, "end": f"{end:%A} {_day(fig['end'])}",
            "since_week": f"Since {date.fromisoformat(fig['week_from']):%a} {_short(fig['week_from'])}",
            "since_month": f"Since {_short(fig['month_from'])}",
            "brand": {"show": True, "logo": dv._logo_uri(), "domain": "marketnavi.ai", "company": "MarketNavi", "year": day.year, "cta": dv.CTA_WORDS}}
    spec["cover"] = dv.cover_spec(library, caps, spec, work, caps["welcome"]["src"])
    if not json.loads(FREEZE.read_text())[caps["welcome"]["file"]].get("shut"):      # her calm open-eyed frame, not a half blink
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "0.1", "-i", caps["welcome"]["src"], "-frames:v", "1", "-q:v", "2",
                        str(work / "cover_face.jpg")], check=True)
        spec["cover"]["face"] = (work / "cover_face.jpg").resolve().as_uri()
    if not spec["cover"].get("face"):
        raise NotReady("No picture of the presenter for the cover")
    html, made = page(work), {}
    for layout in dv.LAYOUTS:
        plain = dv.render_layout(layout, {"data": spec}, segs, library, MUSIC, work, work / f"plain_{layout}.mp4", page=html, fade=0.25)
        done = with_coins(plain, coin_frames(segs, layout, work), out / f"shore_{day.date().isoformat()}_{layout}.mp4")
        wrong = faults(done, segs, layout)
        if wrong:
            raise NotReady(f"{layout}: " + "; ".join(wrong))
        made[layout] = str(done)
        print(f"Stage: {layout} rendered, {time.time() - t0:.0f} s from the start", flush=True)
    told = {"day": day.date().isoformat(), "made_at": now.isoformat(), "seconds": round(segs[-1]["end"], 1), "presenter": crew["title"],
            "headline": spec["headline"], "figures": {**fig, "rows": [{k: v for k, v in r.items() if k != "spark"} for r in fig["rows"]]},
            "texts": texts, "facts": facts, "news": picks, "events": events}
    (out / "shore.json").write_text(json.dumps(told, ensure_ascii=False, indent=1))
    print(f"Shore Leave made: {told['seconds']:.0f} s, presented by {crew['title']}", flush=True)
    return {**told, "files": made}


def _short(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%b}"


def coin_frames(segs: list[dict], layout: str, work: Path) -> list[dict]:
    """[{frames, start}]: the spinning coin that rolls across between a crew clip and its screen (Angus liked it, 23 Dec)."""
    W, H = dv.LAYOUTS[layout]["size"]
    want = [(s["kind"], a["end"]) for a, s in zip(segs, segs[1:]) if s["kind"] in COINS]
    folder = work / f"coins_{layout}"
    subprocess.run(["node", str(SHORE / "coins.js"), str(folder), str(W), str(H), str(int(COIN_SECONDS * dv.FPS)),
                    json.dumps({k: COINS[k] for k, _ in want}, ensure_ascii=False)], check=True)
    return [{"frames": str(folder / k / "f%03d.png"), "start": round(at + dv.GAP / 2 - COIN_SECONDS / 2, 3), "seconds": COIN_SECONDS}
            for k, at in want]


SEARCHES = {"GC=F": "gold price", "SI=F": "silver price", "BZ=F": "oil prices", "NG=F": "natural gas prices", "HG=F": "copper price",
            "DX-Y.NYB": "US dollar", "EURUSD=X": "euro dollar", "GBPUSD=X": "sterling", "USDJPY=X": "yen", "AUDUSD=X": "Australian dollar"}


def news(db, now: datetime) -> dict:
    """{key: {"headlines": [...]}}: the app's stored headlines for each market, and the week's from the same news search the app
    uses (sentiment._fetch_raw): the stored ones are only the eight newest. A search that fails leaves the stored ones."""
    import sentiment

    out = stored_reports(db, now)
    for key, query in SEARCHES.items():
        for wait in (1, 20, 60):                                # refused when asked quickly (27 Dec 2026)
            time.sleep(wait)
            try:
                out[key] = {"headlines": [*((out.get(key) or {}).get("headlines") or []), *sentiment._fetch_raw(query)]}
                break
            except Exception as exc:  # noqa: BLE001  the news section is quotes: fewer to choose from, said in the log
                print(f"No news search for {key}: {type(exc).__name__}", flush=True)
    return out


def with_coins(plain: Path, coins: list[dict], out: Path) -> Path:
    """The coins over the finished picture, the sound copied as it is. On their own, never in the main pass: there they held up
    the other inputs, and the sound stopped at 1:39 and the last presenter clip was missing (27 Dec 2026)."""
    args, f, last = ["ffmpeg", "-y", "-v", "error", "-i", str(plain)], [], "[0:v]"
    for i, c in enumerate(coins):
        args += ["-framerate", str(dv.FPS), "-itsoffset", str(c["start"]), "-i", c["frames"]]
        f.append(f"{last}[{i + 1}:v]overlay=0:0:enable='between(t,{c['start']},{c['start'] + c['seconds']})':eof_action=pass[v{i}]")
        last = f"[v{i}]"
    if not coins:
        return plain.rename(out)
    subprocess.run([*args, "-filter_complex", ";".join(f), "-map", last, "-map", "0:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(out)], check=True)
    return out


def faults(video: Path, segs: list[dict], layout: str) -> list[str]:
    """What is wrong with the finished file itself: a silent stretch, or a presenter who isn't in their frame."""
    import numpy as np

    out = []
    said = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vn", "-af", "silencedetect=n=-45dB:d=1.2", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    out += [f"no sound from {float(s):.0f} s" for s in re.findall(r"silence_start: (-?[\d.]+)", said) if float(s) < segs[-1]["end"] - 3]
    x, y, w, h = dv.LAYOUTS[layout]["box"]
    for s in (s for s in segs if s["who"] == "cap"):
        for at in (s["start"] + 0.8, s["end"] - 0.9):
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1", "-vf",
                                  f"crop={w}:{h}:{x}:{y},scale=60:80,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
            if not raw or np.frombuffer(raw, np.uint8).std() < 12:           # an empty frame is one flat colour
                out.append(f"no presenter at {at:.0f} s ({s['kind']})")
    return out


def stored_reports(db, now: datetime) -> dict:
    """{key: the app's stored news reading}, only those read in the last 36 hours."""
    keys = [k for k in [*NAMES, "CL=F"]]
    out = {}
    for row in db.table("asset_market").select("asset_key,sentiment_report,sentiment_updated_at").in_(
            "asset_key", [f"Stock|{k}" for k in keys]).execute().data or []:
        at = row.get("sentiment_updated_at")
        if at and now - datetime.fromisoformat(at.replace("Z", "+00:00")) < timedelta(hours=36):
            out[row["asset_key"].split("|", 1)[1]] = row.get("sentiment_report") or {}
    return out


def already_out(day: str, end: str) -> str:
    """Why this week's video must not be put out again; "" when it hasn't been. A run started late or by hand on another day
    must not send the same week twice, or swap the files behind one already posted."""
    import social_post as sp

    marker, index = sp._get(f"video/shore-{day}.posted").status_code, sp._get("video/shore.json")
    if marker not in (400, 404) or index.status_code not in (200, 400, 404):
        return f"shore-{day} is already posted, or it can't be told (HTTP {marker}, {index.status_code})"
    out = index.json() if index.status_code == 200 else {}
    same = [d for d, told in out.items() if told.get("end") == end]
    return f"the week to {end} went out as shore-{same[0]}" if same else ""


def publish(db, folder: Path, new: bool = False) -> str:
    """A finished video, put where the posts are made from (briefings bucket, video/shore-<day>…). Never in videos.json: the
    daily video doesn't know it. The app and the website get it once it is on YouTube (social_post.record_shore)."""
    import run_briefings

    told = json.loads((folder / "shore.json").read_text())
    wrong = recheck(told["figures"])
    if wrong:
        raise NotReady("; ".join(wrong))
    why = already_out(told["day"], told["figures"]["end"]) if new else ""
    if why:
        raise NotReady(why)
    name = f"shore-{told['day']}"
    for layout in dv.LAYOUTS:
        small = dv.compress(folder / f"shore_{told['day']}_{layout}.mp4", folder / f"{name}_{layout}.mp4", layout)
        run_briefings._upload(db, f"{dv.VIDEO_FOLDER}/{small.name}", small.read_bytes(), "video/mp4")
        run_briefings._upload(db, f"{dv.VIDEO_FOLDER}/{small.stem}.jpg", small.with_suffix(".jpg").read_bytes(), "image/jpeg")
    run_briefings._upload(db, f"{dv.VIDEO_FOLDER}/{name}.json", json.dumps(told, ensure_ascii=False).encode(), "application/json")
    print(f"Ready to post: {name}")
    try:
        tidy(db, date.fromisoformat(told["day"]))
    except Exception as exc:
        print(f"Old Shore Leave files not removed: {type(exc).__name__}")
    return name


def tidy(db, today: date, weeks: int = 8) -> list[str]:
    """Remove the videos, pictures and words of Shore Leaves more than `weeks` weeks old that the app no longer lists.
    The small "posted" markers stay, so an old one can never be posted again."""
    import briefing

    store, old = db.storage.from_(briefing.BUCKET), []
    listed = json.loads(store.download(f"{dv.VIDEO_FOLDER}/shore.json"))
    for f in store.list(dv.VIDEO_FOLDER, {"limit": 1000, "search": "shore-"}):
        m = re.fullmatch(r"shore-(\d{4}-\d\d-\d\d)(?:_[a-z]+\.(?:mp4|jpg)|\.json)", f["name"])
        if m and m[1] not in listed and date.fromisoformat(m[1]) < today - timedelta(weeks=weeks):
            old.append(f"{dv.VIDEO_FOLDER}/{f['name']}")
    if old:
        store.remove(old)
        print(f"Removed {len(old)} files of old Shore Leaves")
    return old


def main() -> int:
    a = sys.argv
    get = lambda flag, default=None: a[a.index(flag) + 1] if flag in a else default     # noqa: E731
    import run_briefings

    db, _url = run_briefings._client()
    if "--publish" in a:
        publish(db, Path(get("--publish")), new="--new" in a)
        return 0
    if "--figures" in a:                               # the figures and words only, a minute's work
        now = datetime.now(timezone.utc)
        fig = figures(now=now)
        print("\n".join(against_our_record(db, fig)) or "Futures agree with our own record")
        for r in fig["rows"]:
            print(f"{r['name']:14} {r['ticker']:10} {r['price']:>10}  week {r['week']:+.1f}%  month {r['month']:+.1f}%")
        print(fig["end"], fig["week_from"], fig["month_from"], fig["days_in_week"])
        import briefing
        data = json.loads(db.storage.from_(briefing.BUCKET).download("drivers/cf_drivers.json"))
        for words in (headline(fig), cargo_words(fig), money_words(fig), news_words(headlines(news(db, now), fig)),
                      drivers_words(drivers(data, now)), week_words(coming(now))):
            print("-", words)
        return 0
    build(db, Path(get("--library")), Path(get("--out", "out/shore")), Path(get("--models", "out/video/voice_model")),
          who=get("--presenter") or None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
