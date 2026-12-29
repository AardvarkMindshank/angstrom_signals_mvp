"""
⛵ Current conditions and the outlook, decided once (approved by Angus, 29 Dec 2026; docs/design/conditions.md).

Everything that shows or says the sea, the Tide, the crew's weather line or the days ahead reads `now()` and uses the words
here; nothing chooses its own. `clashes()` compares finished words with the result: a second sea stops a video.
"""

from __future__ import annotations

import math
import re
from datetime import date

import sea_size

SAID = {"calm": "calm", "moderate": "moderate", "rough": "rough", "storm": "stormy"}      # the sea, as shown and said
NAMES = {"shares": "shares", "crypto": "crypto"}
FOLLOWING = 0.25                 # "sun's out": both markets up over the week by at least this much of a normal week's move
AGAINST = 1.0                    # "wind against the tide": the market that set the sea moved a normal week's move against it
OUTLOOK_DAYS = 9
GALE_LEVEL, GALE_RISE = 27.1, 25.0        # VIX9D: its 90th percentile before 30 Oct 2024, and up this % in five sessions
WORDS = {"sunny": ("☀️", "Clear skies"), "fair": ("🌤️", "Fair weather"), "changeable": ("⛅", "Changeable weather"),
         "rough": ("🌧️", "Rough seas"), "stormy": ("⛈️", "Stormy seas")}


def now(snap: dict | None) -> dict | None:
    """The one result from a Tides snapshot: the sea and why, the Tide, the crew's weather and which of its two recorded
    lines fits, and the outlook. None when the sea or the Tide couldn't be read."""
    snap = snap or {}
    sea, tide = snap.get("sea") or {}, snap.get("tide") or {}
    if sea.get("status") != "ok" or not sea.get("markets") or tide.get("status") != "ok":
        return None
    state, markets, flow = sea["state"], sea["markets"], tide["label"]
    pending = tide.get("raw_label") if tide.get("pending") else None
    lead = markets[sea["set_by"][0]]
    lines, whole = (1, 2), True
    if state == "storm":
        weather, lines = "stormy", (1,)                # the second stormy line is about what's ahead: the outlook's
        whole = len(markets) == 2 and all(m["state"] in ("rough", "storm") for m in markets.values())
    elif state == "rough":
        weather = "rough"
        against = (flow == "in" and lead["week"] <= -AGAINST) or (flow == "out" and lead["week"] >= AGAINST)
        lines = (2,) if against else (1,)
    elif pending:
        weather = "changeable"
    elif state == "calm" and len(markets) == 2:
        weather = "sunny"
        lines = (2,) if flow != "out" and all(m["week"] >= FOLLOWING for m in markets.values()) else (1,)
    else:
        weather = "fair"
    ahead = snap.get("outlook") or {}
    shares = ahead.get("shares") or {}
    gales = state != "storm" and (shares.get("reading") or 0) >= GALE_LEVEL and (shares.get("rise_5") or 0) >= GALE_RISE
    return {"sea": state, "said": SAID[state], "set_by": list(sea["set_by"]), "markets": {k: SAID[m["state"]] for k, m in markets.items()},
            "shares_day": (markets.get("shares") or {}).get("as_of"), "tide": flow, "pending": pending, "weather": weather, "lines": list(lines), "whole": whole, "gales": gales,
            "swings": {k: v["move"] for k, v in ahead.items() if (v or {}).get("move")}}


def move(reading: float, days: int = OUTLOOK_DAYS) -> float:
    """A yearly volatility reading as a move over `days` days, in percent."""
    return round(float(reading) * math.sqrt(days / 365), 1)


def screen_words(c: dict) -> str:
    """What every screen shows: the crew's condition and the sea together ("Changeable weather · Moderate seas")."""
    sea = f"{c['said'].capitalize()} seas"
    word = WORDS[c["weather"]][1]
    return sea if word == sea else f"{word} · {sea}"


def sea_words(c: dict, weekend: bool = False) -> str:
    """The sea in words, always naming both markets: said straight after the crew's line."""
    m, said = c["markets"], c["said"]
    try:                                                # shares keep their last session while shut: say which (1 January is a Friday)
        closed = f" at {date.fromisoformat(str(c.get('shares_day'))):%A}'s close" if weekend else ""
    except ValueError:
        closed = " at the last close"
    if len(m) < 2:
        only = next(iter(m))
        return f"The sea is {said}, from {NAMES[only]}{closed if only == 'shares' else ''} alone: {'crypto' if only == 'shares' else 'shares'} couldn't be read."
    if m["shares"] == m["crypto"]:
        out = f"The sea is {said}, in shares{closed} and in crypto alike."
    else:
        other = "crypto" if c["set_by"][0] == "shares" else "shares"
        verb = "were" if other == "shares" and weekend else "are" if other == "shares" else "is"
        out = f"The sea is {said} because of {NAMES[c['set_by'][0]]}{closed if other == 'crypto' else ''}. {NAMES[other].capitalize()} {verb} {m[other]}{closed if other == 'shares' else ''}."
    if c["weather"] == "changeable":
        out += " And the Tide may be changing."
    elif c["weather"] == "rough" and c["lines"] == [2]:
        out += f" {NAMES[c['set_by'][0]].capitalize()} {'have' if c['set_by'][0] == 'shares' else 'has'} been moving against the Tide, which is {'coming in' if c['tide'] == 'in' else 'going out'}."
    elif said == "calm":
        out += " Calm means small daily moves for each market, not a direction."
    return out


SWING_NAMES = {"shares": "the S&P 500", "crypto": "Bitcoin"}


def outlook_words(c: dict) -> str:
    """The expected swings, and the Tide when its readings point to a change."""
    out, s = [], c["swings"]
    if s:
        parts = [f"{SWING_NAMES[k]} could move about {s[k]:.1f} percent" for k in ("shares", "crypto") if k in s]
        out.append("Options prices imply " + " and ".join(parts) + f", up or down, over the next {'nine' if OUTLOOK_DAYS == 9 else OUTLOOK_DAYS} days. "
                   "Roughly one time in three, a move goes further.")
    if c["gales"]:
        out.append("For US shares, those are much bigger swings than usual.")
    if c["pending"]:
        out.append("And watch the Tide: its readings point to a change.")
    return " ".join(out)


# ---- the check
_PLACE = re.compile(r"\b(?:Red|Black|North|South China|East China|Baltic|Caspian|Mediterranean) Sea\b")
# Words for conditions only the result may use. Not "storm" as a verb of news ("stormed"), nor a company's name.
_SEA = re.compile(r"\b(seas?|waters?|swells?|waves?|chop(?:py|piness)?|storm(?:s|y)?|gales?|squalls?|calm(?:er|est)?|rough(?:er|est)?|weather|"
                  r"sunny|sunshine|bright spell|headwinds?|tailwinds?|tides?)\b", re.I)


def own_sea_words(text: str) -> list[str]:
    """Words for the sea, the weather or the Tide in a part that isn't about them (the AI's, or the news): none allowed."""
    return sorted({m.group(0).lower() for m in _SEA.finditer(_PLACE.sub("", str(text or "")))})


_STATED = re.compile(r"\b(calm|moderate|rough|stormy|choppy|lively|storm)(?: \w+)? seas?\b|\bseas?(?: state)?(?: (?:is|are|remains?|stays?|looks?))? (?:\w+ )?(calm|moderate|rough|stormy|choppy|lively|storm)\b", re.I)


def other_sea(c: dict, text: str) -> list[str]:
    """Every state of the sea in the text that isn't the result's."""
    got = [(a or b).lower() for a, b in _STATED.findall(_PLACE.sub("", str(text or "")))]
    return [{"storm": "stormy"}.get(g, g) for g in got if {"storm": "stormy"}.get(g, g) != c["said"]]


_WEATHER = re.compile(r"\b(?:rough|heavy|stormy|fair|fine|foul|calm|changeable) weather\b", re.I)


def fits(c: dict, text: str) -> bool:
    """Whether words from outside (a news title, a stored summary) say nothing against the one result."""
    return not other_sea(c, text) and not _WEATHER.search(str(text or ""))


def clashes(c: dict, said: dict[str, str], shown: list[str], clips: list[str]) -> list[str]:
    """What disagrees with the result, in plain words; empty when all agrees. said: {part: words spoken}, "sea" being the
    sentence about the sea; shown: every screen's words about the sea; clips: the crew clips' names."""
    bad = []
    right = c["said"]
    for text in [*shown, said.get("sea") or ""]:
        for got in other_sea(c, text):
            bad.append(f'"{text}" says the sea is {got}; it is {right}')
    if right not in (said.get("sea") or ""):
        bad.append(f"the narrator never says the sea is {right}")
    if not any(right in str(x).lower() for x in shown):
        bad.append(f"no screen shows the sea as {right}")
    for part, text in said.items():
        if part in ("sea", "tides", "horizon"):
            if part != "sea" and re.search(r"\bsea (?:is|state)\b", text, re.I):
                bad.append(f"{part} describes the sea a second time")
            continue
        for got in other_sea(c, text):
            bad.append(f"{part} says the sea is {got}; it is {right}")
        if _WEATHER.search(text):
            bad.append(f"{part} gives the weather a second time")
    for clip in clips:
        hit = re.search(r"_weather_([a-z]+)_([12])_", clip)
        if not hit:
            continue
        ok = (hit[1] == c["weather"] and int(hit[2]) in c["lines"]) or (hit[1] == "stormy" and hit[2] == "2" and c["gales"])
        # the Cook's second rough line has no tide in it, so it fits any rough sea
        ok = ok or (hit[1] == "rough" and c["weather"] == "rough" and clip.startswith("cook_"))
        if not ok:
            bad.append(f"the crew clip {clip} doesn't fit: {screen_words(c)}")
    return bad
