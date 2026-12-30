"""
🎬 The daily video (the Morning Outlook) (20 Nov 2026): about 90 seconds for social media, made from the same facts as the
Morning Outlook (briefing.general_facts), in two shapes: 16:9 (YouTube) and 9:16 (Shorts, TikTok, Reels).

Running order (each captain line is a pre-made clip from the 3D captain's library, picked by the day's weather and
at random between two versions; everything else is made fresh each day with the free voice):

    🎭 welcome · date and headline · 🎭 the weather · 🎭 signpost · the Tide and currents · 🎭 signpost · equities ·
    🎭 signpost · crypto · 🎭 signpost · on the horizon · 🎭 sign-off · closing line

The captain and the narrator share one voice (George), so the cuts between them are seamless. Graphics are drawn
by video/daily/forecast.html (render(t), as the teaser), the captain clips are laid over them with ffmpeg, the
music is the morning's weather track, dipping under the voice. No brand name appears unless brand.SHOW_IN_VIDEO.

    python daily_video.py --library <folder of captain clips> --music <folder of weather tracks> --out <folder>
"""

from __future__ import annotations

import json
import os
import random
import re
import subprocess
import sys
import time
import wave
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import brand
import briefing
import conditions
import score_colours
import weather_fx

HERE = Path(__file__).resolve().parent
PAGE = HERE / "video" / "daily" / "forecast.html"
RENDER = HERE / "video" / "daily" / "render.js"
VOICE, SPEED = "bm_george", 1.1
# ⚓ The crew (21 Nov 2026): who presents is a daily weighted draw (CHANCES below); the presenter also narrates, so the voice matches.
# Clip names in the library: <prefix>_<line>_<1|2>_1.mp4 (avatar lab). A presenter whose clips are missing falls
# back to the captain.
PRESENTERS = {
    "cap": {"title": "The Captain", "voice": "bm_george", "speed": 1.1},
    "mate": {"title": "The First Mate", "voice": "af_bella", "speed": 1.08},
    "nav": {"title": "The Navigator", "voice": "af_sarah", "speed": 1.08},
    "deck": {"title": "The Deckhand", "voice": "bm_lewis", "speed": 1.08},
}
PRESENTERS["cat"] = {"title": "The Ship's Cat", "voice": "af_nicole", "speed": 1.25, "gain": 1.10}   # 10% louder (Angus, 30 Nov)
# The new crew (23 Nov 2026): the Cook (Italian, a little lower; his galley sways with the ship), the Admiral (rare, and
# more likely on CPI and jobs-report days) and the Rat (raised voice, flickering candle; only on days the cat isn't on).
PRESENTERS["cook"] = {"title": "The Ship's Cook", "voice": "im_nicola", "speed": 1.05, "pitch": -3, "effect": "sway"}
PRESENTERS["admiral"] = {"title": "The Admiral", "voice": "bm_fable", "speed": 1.0}
PRESENTERS["rat"] = {"title": "The Ship's Rat", "voice": "am_echo", "speed": 1.2, "pitch": 7, "effect": "flicker"}
# Who presents is a surprise each day (Angus, 23 Nov 2026), a weighted draw seeded by the date, so a video re-made
# the same day keeps its presenter. No clips are tied to a weekday. Presenters whose clip set isn't in the library
# yet are left out of the draw; the captain is always in it.
CHANCES = {"cap": 0.34, "mate": 0.20, "nav": 0.12, "deck": 0.12, "cook": 0.08, "cat": 0.06, "rat": 0.05,
           "admiral": 0.03}
BIG_DAY_WORDS = ("CPI", "inflation", "jobs report", "Employment", "payrolls")   # the Admiral's inspection days
RAT_TAG_CHANCE = 0.5            # on the Rat's days, his candlelit midnight-snack tag after the sign-off
# 🎬 Bloopers (23 Nov 2026): short comic clips. The Cook's rear reveal closes one in four of the videos he presents;
# the others drop in between two sections in about one video in ten (never inside a section, so never over a number).
COOK_REVEAL = "blooper_cook_back_1.mp4"
COOK_REVEAL_CHANCE = 0.25                                            # one in four of his own videos (Angus, 23 Nov)
ROUGH = ("rough", "stormy")
BLOOPERS = {      # not_with: presenters it never plays beside (the Rat keeps out of the cat's videos); weather: only then
    "blooper_rat_pocket_1.mp4": {"caption": ["Outtake", "Meanwhile, in the galley"], "not_with": ("cat",)},
    "blooper_admiral_cheese_1.mp4": {"caption": ["Outtake", "Who's been at the cheese?"], "not_with": ("cat",)},
    "blooper_cat_chase_1.mp4": {"caption": ["Outtake", "Meanwhile, on the chart table"], "not_with": ()},
    "blooper_rat_wave_1.mp4": {"caption": ["Outtake", "Rough seas below decks"], "not_with": ("cat",),
                               "weather": ROUGH},
    "blooper_cook_wave_1.mp4": {"caption": ["Outtake", "Rough seas in the galley"], "not_with": (), "weather": ROUGH},
}
BLOOPER_CHANCE = 0.10              # rare on purpose (Angus, 23 Nov 2026)
BLOOPER_AFTER = ("story", "tides", "equities", "crypto")             # it plays after one of these sections


def blooper_for(day: datetime, who: str, library: Path | None, sections, weather: str | None = None) -> dict | None:
    """The day's blooper, if any: {file, after}, drawn from the date so a re-run gives the same video."""
    rng = random.Random(f"blooper-{day.date().isoformat()}")
    if rng.random() >= BLOOPER_CHANCE:
        return None
    pool = sorted(f for f, b in BLOOPERS.items() if who not in b["not_with"]
                  and (weather in b.get("weather", (weather,)))
                  and (library is None or (library / f).exists()))
    slots = [k for k in BLOOPER_AFTER if k in sections]
    if not pool or not slots:
        return None
    return {"file": rng.choice(pool), "after": rng.choice(slots)}
# 🎁 Guests on special days: a cameo (their own welcome and sign-off; the day's presenter does the rest).
GUESTS = {"santa": "Father Christmas", "ghost": "The Ghost Captain", "bunny": "The Easter Bunny",
          "neptune": "King Neptune"}
GUEST_GAIN = 1.15   # guests 15% louder than the presenters: they need impact (Angus, 9 Dec 2026, after Neptune's first day)
FIXED_DAYS = {(12, 24): "santa", (12, 25): "santa", (10, 31): "ghost"}
SET_LINES = ("welcome", "welcome_weekend", "weather_sunny", "weather_fair", "weather_changeable", "weather_rough",
             "weather_stormy", "sign_story", "sign_tides", "sign_equities", "sign_crypto", "sign_horizon", "signoff")


def easter(year: int) -> tuple[int, int]:
    """(month, day) of Easter Sunday (the Gregorian computus)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    return month, (h + l_ - 7 * m + 114) % 31 + 1


def has_set(library: Path, who: str) -> bool:
    """Whether the library holds a presenter's whole clip set (first versions at least)."""
    return all((library / f"{who}_{line}_1_1.mp4").exists() for line in SET_LINES)


def guest_for(day: datetime, facts: dict | None, library: Path | None) -> str | None:
    """The day's guest, if any and if their cameo clips are in the library: Father Christmas on the 24th and 25th of
    December, the ghost captain at Halloween, the Easter Bunny on Easter Sunday, King Neptune on Fed decision days."""
    guest = FIXED_DAYS.get((day.month, day.day))
    if guest is None and (day.month, day.day) == easter(day.year):
        guest = "bunny"
    if guest is None:
        when = day.strftime("%d %B")
        for e in (facts or {}).get("events") or []:
            text = f"{e.get('what', '')} {e.get('when_utc', '')}"
            if ("Fed" in text or "FOMC" in text) and when.lstrip("0") in text.replace(" 0", " "):
                guest = "neptune"
    if guest and library is not None and not all((library / f"{guest}_{k}_1_1.mp4").exists()
                                                 for k in ("welcome", "signoff")):
        return None
    return guest
GAP = 0.25                       # seconds between segments
# 🖼️ The cover (30 Nov 2026): the video opens on a title card (the presenter, the date and the day's headline) held this
# long, so every platform's default thumbnail is a picture worth tapping, not the blank blue opening.
COVER_SECONDS = 1.2
FPS = 30
# Fair weather (25 Dec 2026): YouTube blocked a Short for "2-Springtime" (a Content ID claim), so this one is our own,
# "Fair Wind" (video/music/compose/fair_wind.py). Each weather has its own music, never another's.
MUSIC = {"sunny": "1-Sunshine.mp3", "fair": "2-Fair.mp3", "changeable": "3-Changeable.mp3",
         "rough": "4-Rainy.mp3", "stormy": "5-Stormy.mp3"}
WEATHER_WORDS = conditions.WORDS
DOLLAR_CURRENTS = ("Gold", "Oil")                # prices in dollars: shown with a $
INVERSE_WORDS = ("fear", "vix", "volatility")    # metrics where up is bad: their rises show red, falls green
SPARK = {"SPY": ("equity", briefing.INDEX_OF["SPY"]), "QQQ": ("equity", briefing.INDEX_OF["QQQ"]), "Bitcoin": ("crypto", "bitcoin"),
         "Ether": ("crypto", "ethereum"), "Solana": ("crypto", "solana"), "XRP": ("crypto", "ripple"),
         "BNB": ("crypto", "binancecoin")}
# 🧭 The Morning Outlook (24 Nov 2026, agreed with Angus from the mock-up): every section comes from what the app
# shows. The Tide first (the weeks-long backdrop), then the story of the day (the bigger of the two Market sentiment
# cards' stories), then each market in the same order: its sentiment card (score, words, strip, summary), then its
# numbers. Nothing is worked out for the video alone: the cards are read as stored, the numbers are the daily
# briefing's facts, and every number the script says is checked against them before anything is made.
# Word counts for a little over two minutes (the first test ran 154 s; at fewer words it ran 127 s but read clipped,
# so Angus asked for it to flow: 24 Nov 2026).
SECTIONS = {"tides": 24, "story": 28, "stock_mood": 25, "equities": 20, "crypto_mood": 25, "crypto": 22, "horizon": 14}
WEEKEND_SECTIONS = {"tides": 26, "story": 30, "crypto_mood": 28, "crypto": 26, "horizon": 14}
MOOD_KINDS = {"stock_mood": "stock", "crypto_mood": "crypto"}      # section -> the app's Market sentiment card


HORIZON_SHOWN = 3                 # the events "On the horizon" shows, at most
HORIZON_WORDS = 14                # words for each one (1 Dec 2026: two were shown but one was named, in 5 seconds)


# 🧾 "Since yesterday": briefing.recent_events (the Morning Outlook tells them too), SINCE_LEN words for each.
SINCE_LEN = 22


def sections_for(day: datetime, events: int = 1) -> dict:
    """Each section's words. "On the horizon" gets HORIZON_WORDS for every event it shows, so each is named and
    stays on screen long enough to read."""
    plan = dict(WEEKEND_SECTIONS if day.weekday() >= 5 else SECTIONS)
    plan["horizon"] = HORIZON_WORDS * max(1, min(events, HORIZON_SHOWN))
    return plan


def _ordinal(n: int) -> str:
    words = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth",
             9: "ninth", 10: "tenth", 11: "eleventh", 12: "twelfth", 13: "thirteenth", 14: "fourteenth",
             15: "fifteenth", 16: "sixteenth", 17: "seventeenth", 18: "eighteenth", 19: "nineteenth",
             20: "twentieth", 21: "twenty-first", 22: "twenty-second", 23: "twenty-third", 24: "twenty-fourth",
             25: "twenty-fifth", 26: "twenty-sixth", 27: "twenty-seventh", 28: "twenty-eighth",
             29: "twenty-ninth", 30: "thirtieth", 31: "thirty-first"}
    return words[n]


# ------------------------------------------------------------------------------------------------ the app's cards

def refresh_tide(supabase, now: datetime | None = None) -> None:
    """A new Tides snapshot when the newest is from before the latest US close, so the video counts yesterday's close
    in "held for N trading days", as the Tides panel does (25 Nov 2026)."""
    try:
        import tides

        print("Tides: refreshed after the close." if tides.refresh_since_close(supabase, now)
              else "Tides: already up to date.")
    except Exception as exc:
        print(f"Tides refresh skipped: {type(exc).__name__}")


def refresh_moods(supabase) -> None:
    """The two Market sentiment cards, fresh for the video: rewritten unless the Morning Outlook just did it (under
    two hours old), so the video and the Outlook tell the same news (shared_refresh.refresh_market_moods). The video
    job carries every data key the background job has (24 Nov 2026: without them a refresh scored only the readings
    it could fetch)."""
    try:
        import shared_refresh

        shared_refresh.refresh_market_moods(supabase, max_age_hours=2)
    except Exception as exc:
        print(f"Sentiment refresh skipped: {str(exc)[:160]}")


def app_moods(supabase) -> dict:
    """{"stock": report, "crypto": report}: the two Market sentiment cards exactly as the app stores them."""
    try:
        import market_store

        rows = market_store.load_market_moods(supabase) or {}
    except Exception:
        rows = {}
    out = {}
    for key in ("stock", "crypto"):
        report = (rows.get(key) or {}).get("sentiment_report")
        if isinstance(report, str):
            try:
                report = json.loads(report)
            except ValueError:
                report = None
        out[key] = report if isinstance(report, dict) and report.get("ok") else None
    return out


def _first_sentence(text: str) -> str:
    text = " ".join(str(text or "").split())
    cut = re.search(r"(?<=[.!?])\s", text)
    return text[:cut.start()] if cut else text


def mood_view(report: dict | None) -> dict | None:
    """One card as the video uses it: the score and words as the app shows them, the card's colour, the first
    sentence of its summary, its story of the day, its readings and its headlines."""
    if not report or report.get("score") is None:
        return None
    mood = briefing.news_mood(report["score"]) or {}
    tone = score_colours.sentiment_tone(report["score"])
    readings = [{"name": i.get("name"), "value": i.get("value"), "detail": i.get("detail")}
                for g in report.get("gauges") or [] if isinstance(g, dict) for i in g.get("items") or []
                if isinstance(i, dict) and i.get("score") is not None and not i.get("stale")]
    heads = [{"title": h.get("title"), "source": h.get("source"),
              "mood": (briefing.news_mood(h["score"]) or {}).get("news_mood")}
             for h in report.get("headlines") or [] if isinstance(h, dict) and h.get("score") is not None]
    lead = report.get("lead") if isinstance(report.get("lead"), dict) else None
    return {"score": mood.get("news_mood"), "words": mood.get("news_mood_words"), "colour": tone[0],
            "bg": tone[1], "arrow": tone[2], "summary": _first_sentence(report.get("summary")), "lead": lead,
            "readings": readings, "headlines": heads}


def _lead_size(lead: dict | None) -> float:
    """How big a card's story of the day is: the largest move it explains. A quiet day is 0."""
    if not lead or lead.get("quiet") or not lead.get("title"):
        return 0.0
    moves = [abs(float(m["change_1d"])) for m in lead.get("moves") or [] if m.get("change_1d") is not None]
    return max(moves, default=0.0) or 0.01


def top_story(views: dict, weekend: bool = False) -> dict | None:
    """The story of the day for the whole video: the bigger of the two cards' stories (stocks are shut at weekends,
    so then crypto's). None when neither card has one."""
    keys = ("crypto",) if weekend else ("stock", "crypto")
    best = max(keys, key=lambda k: _lead_size((views.get(k) or {}).get("lead")))
    lead = (views.get(best) or {}).get("lead")
    if not _lead_size(lead):
        return None
    # Some feeds number their titles ("1. Crypto Market Today, …"): the number isn't part of the headline (10 Dec 2026).
    return {"market": best, **lead, "title": re.sub(r"^\s*\d{1,2}[.)]\s+", "", str(lead.get("title") or ""))}


QUIET_WHY = "No single headline explains the latest moves."


def views_at_the_videos_moves(views: dict, facts: dict) -> dict:
    """The cards' story sentences were written on slightly earlier moves (27 Dec 2026: "modest declines in Bitcoin and
    Ether" beside Ether +0.3%). A quiet day is said without a direction. A story whose market has since turned the other
    way is dropped, headline and all (28 Dec 2026: "Crypto Rebound" opened a video in which all five coins fell)."""
    now = {**{c["name"]: c.get("change_1d") for c in facts.get("cryptos") or []},
           **{str(k["name"]).split(" (")[0]: k.get("change_1d") for k in facts.get("key_markets") or []}}
    out = {}
    for key, v in (views or {}).items():
        lead = (v or {}).get("lead")
        if lead and lead.get("quiet"):
            v = {**v, "lead": {**lead, "why": QUIET_WHY}}
        elif lead and any(now.get(m.get("name")) is not None and m.get("change_1d") is not None
                          and float(m["change_1d"]) * float(now[m["name"]]) < 0
                          and abs(float(now[m["name"]])) >= 0.1 for m in lead.get("moves") or []):
            v = {**v, "lead": {"quiet": True, "title": "", "why": QUIET_WHY, "moves": lead.get("moves")}}
        out[key] = v
    return out


_COIN_UP = r"rose|risen|rises?|gain(?:s|ed)?|climb(?:s|ed)?|added|advanced?|rall(?:y|ies|ied)|jump(?:s|ed)|up|higher|lift(?:s|ed)|edged up"
_COIN_DOWN = r"fell|fallen|falls?|declin(?:e|es|ed)|drop(?:s|ped)?|slip(?:s|ped)|slid|lost|eased|down|lower|losses|retreat(?:s|ed)?"


def _went(x: float) -> str:
    return "was flat" if abs(x) < 0.05 else f"{'rose' if x > 0 else 'fell'} {abs(x):.1f} percent"


def _joined(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def _about(price: float) -> str:
    """A price to three figures, for the ear: 49268 -> "49,300"."""
    from math import floor, log10

    p = float(price)
    return f"{round(p, 2 - floor(log10(abs(p)))):,.0f}" if abs(p) >= 100 else f"{p:,.2f}"


TIDE_SAID = {"in": "The Tide is coming in, the risk-on side", "out": "The Tide is going out, the defensive side",
             "slack": "The Tide is slack, leaning neither way"}


def tide_words(facts: dict) -> str:
    """The Tide's section from the readings on screen: which way, for how long, and the week's moves in the dollar,
    gold, oil and the VIX. Written by this code (27 Dec 2026: the AI said the dollar rose in a week it fell)."""
    cond = facts.get("conditions") or {}
    if cond.get("tide") not in TIDE_SAID:
        return ""
    days = re.search(r"for (\d+) trading days", " ".join(facts.get("tide") or [])[:400])
    out = [TIDE_SAID[cond["tide"]] + (f", and has been for {days[1]} trading days." if days else ".")]
    if cond.get("pending") and cond["pending"] != cond["tide"]:
        out.append(f"The latest readings point to a change, to {({'slack': 'slack', 'in': 'a tide coming in', 'out': 'a tide going out'})[cond['pending']]}.")
    moves = []
    for m in facts.get("key_markets") or []:
        if "session_day" in m or m.get("change_7d") is None:
            continue
        x, points = float(m["change_7d"]), m.get("unit_of_changes") == "points"
        name = next((said for key, said in (("dollar", "the dollar"), ("gold", "gold"), ("oil", "oil"), ("fear", "the VIX"), ("vix", "the VIX")) if key in str(m.get("name")).lower()), None)
        if name:
            moves.append(f"{name} {'was flat' if abs(x) < 0.05 else ('rose ' if x > 0 else 'fell ') + f'{abs(x):.1f} ' + ('points' if points else 'percent')}")
    if moves:
        out.append("Over the week, " + _joined(moves) + ".")
    return " ".join(out)


def horizon_words(events: list[dict], cond: dict | None = None) -> str:
    """The days ahead: the scheduled events, then what options price and the Tide when it may change (conditions.py)."""
    ev = (events or [])[:HORIZON_SHOWN]
    said = " ".join(f"{'Next up' if i == 0 else 'Then'}: {e['what']}, {e['when_utc']}." for i, e in enumerate(ev))
    return " ".join(x for x in (said, conditions.outlook_words(cond) if (cond or {}).get("said") else "") if x)


def written_by_code(facts: dict, sections: dict, story: dict | None, weekend: bool) -> dict:
    """Every section made of figures or dates, straight from the facts. The AI writes only about the news: the headline and
    story when there is one, what the headlines are about, and events that have just happened."""
    own = {"tides": tide_words(facts), "equities": equity_words(facts.get("key_markets")), "crypto": crypto_words(facts.get("cryptos")),
           "horizon": horizon_words(facts.get("events"), facts.get("conditions"))}
    out = {k: v for k, v in own.items() if k in sections and v}
    btc = next((c for c in facts.get("cryptos") or [] if c.get("name") == "Bitcoin"), {})
    if not story:                                       # a quiet day: said plainly, from the figures
        plain = _template({**facts, "key_markets": [] if weekend else facts.get("key_markets")}, sections)["story"]
        if plain["asset"]:
            out["story"] = {**plain, "text": f"{QUIET_WHY} {plain['text']}"}
        if btc.get("latest_price"):
            out["headline"] = f"Bitcoin Near {_about(btc['latest_price'])} Dollars"
    return out


def crypto_words(coins: list[dict]) -> str:
    """The coins' section, written by this code from the figures on screen, never by the AI (27 Dec 2026: it told XRP as up
    on a day it fell, and put one coin's words on another). "" when Bitcoin's move couldn't be read."""
    have = [c for c in coins or [] if c.get("change_1d") is not None]
    if not have or have[0].get("name") != "Bitcoin":
        return ""
    btc, out = have[0], []
    price = f", to about {_about(btc['latest_price'])} dollars" if btc.get("latest_price") else ""
    out.append(f"Bitcoin {_went(btc['change_1d'])} {briefing.move_span(btc)}{price}.")
    if btc.get("change_7d") is not None:
        out.append(f"Over the week it {_went(btc['change_7d'])}.")
    rest = have[1:]
    if rest and rest[0]["name"] == "Ether" and rest[0].get("change_7d") is not None:
        eth, rest = rest[0], rest[1:]
        out.append(f"Ether {_went(eth['change_1d'])} on the day, and over the week it {_went(eth['change_7d'])}.")
    if rest:
        out.append("On the day, " + _joined([f"{c['name']} {_went(c['change_1d'])}" for c in rest]) + ".")
    return " ".join(out)


def equity_words(markets: list[dict]) -> str:
    """The share indices' section, written by this code from the figures on screen, for the same reason."""
    out = []
    for m in markets or []:
        if "session_day" not in m or m.get("change_1d") is None:
            continue
        name = str(m["name"]).split(" (")[0]
        out.append(f"The {name} {_went(m['change_1d'])} {briefing.move_span(m)}"
                   + (f", and over the week it {_went(m['change_7d'])}" if m.get("change_7d") is not None else "") + ".")
    return " ".join(out)


def contradictions(out: dict, facts: dict) -> dict[str, list[str]]:
    """{section: what it gets wrong} for coins and share indices, against the video's own figures (27 Dec 2026): a move
    told with another market's number or the wrong way round, or a sentence that says one moved the way it didn't."""
    marks = {**{c["name"]: c for c in facts.get("cryptos") or []},
             **{n: k for k in facts.get("key_markets") or [] for n in [str(k["name"]).split(" (")[0]] if "session_day" in k}}
    bad: dict[str, list[str]] = {}
    for key, value in out.items():
        text = " ".join(str(value.get(k) or "") for k in ("title", "text")) if isinstance(value, dict) else str(value)
        # clause by clause, so "Solana slipped while XRP edged higher" is checked for each
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])|\s*[,;]\s+|\s+(?:while|but|whereas|as)\s+", text):
            for name, m in marks.items():
                if not re.search(rf"\b{re.escape(name)}\b", sentence):
                    continue
                moves = [x for x in (m.get("change_1d"), m.get("change_7d")) if x is not None]
                hit = re.search(rf"\b{re.escape(name)}(?: and [A-Z&\w ]{{2,12}})?(?: was| is)? (?:\w+ )?({_COIN_UP}|{_COIN_DOWN})(?: by)? (?:about |nearly )?(\d+(?:\.\d+)?) (?:percent|%)", sentence)
                if hit and moves:
                    sign = 1 if re.fullmatch(_COIN_UP, hit[1]) else -1
                    if not any(abs(sign * float(hit[2]) - float(x)) <= (0.06 if "." in hit[2] else 0.55) for x in moves):
                        bad.setdefault(key, []).append(f"{name} {hit[0][len(name):].strip()} (its moves: {', '.join(f'{x:+.1f}%' for x in moves)})")
                    continue
                day = m.get("change_1d")
                up, down = re.search(rf"\b(?:{_COIN_UP})\b", sentence, re.I), re.search(rf"\b(?:{_COIN_DOWN})\b", sentence, re.I)
                if day is None or bool(up) == bool(down) or re.search(r"\d+(?:\.\d+)? (?:percent|%)|\bweek", sentence):
                    continue
                if (up and day <= -0.1) or (down and day >= 0.1):
                    bad.setdefault(key, []).append(f'"{sentence}" but {name} moved {day:+.1f}%')
    return bad


def with_the_videos_moves(lead: dict | None, facts: dict) -> dict | None:
    """The story's moves are the video's own figures for the same markets, with their period (27 Dec 2026): the card's can
    be up to two hours older, and two "24-hour" figures for one coin can't both be shown."""
    if not lead:
        return lead
    ours = {**{c["name"]: c for c in facts.get("cryptos") or []},
            **{str(k["name"]).split(" (")[0]: k for k in facts.get("key_markets") or []}}
    out = []
    for m in lead.get("moves") or []:
        c = ours.get(m.get("name")) or {}
        if c.get("change_1d") is None:
            continue
        label = "24h" if c.get("as_of") else briefing.session_word(c.get("session_day")) if c.get("session_day") else "last full day"
        out.append({"name": m["name"], "change_1d": c["change_1d"], "covers": c.get("one_day_change_covers"), "label": label})
    return {**lead, "moves": out}


def strip_svg(report: dict | None, width: int) -> str:
    """The app's sentiment strip (sentiment_spread), coloured for the video's dark sea."""
    from sentiment_spread import spread_html

    html_ = spread_html(report, (report or {}).get("score"), width=width) if report else ""
    return (html_.replace("var(--ang-track,#e5e7eb)", "rgba(255,255,255,.32)")
            .replace("var(--ang-muted,#9ca3af)", "rgba(255,255,255,.6)")
            .replace("var(--ang-text,#111827)", "#ffffff").replace("var(--ang-muted,#6b7280)", "rgba(255,255,255,.75)"))


# ------------------------------------------------------------------------------------------------ the script

ASK = {
    "tides": "\"tides\": about %d words on the Tide over recent weeks: risk-on or defensive and for how long, the sea "
             "state and the strongest currents (dollar, gold, oil, the VIX), each by its change_7d, the 1-week move shown on "
             "screen (never its 1-day move). These are weeks-long readings: say "
             "\"over the past month\" or \"this week\", never \"today\". If the Tide's readings point to a change, the "
             "Tide's label is waiting to change: say it has been going out (or coming in) but the latest readings "
             "point to the new reading, never that it is still firmly going out",
    "story": "\"story\": {\"title\": at most 6 words, \"text\": about %d words, \"asset\": \"\" or a market name} for "
             "the story of the day. When story_of_the_day is given, tell it: what happened (from its headline and "
             "why) and the moves given with it, naming their day (or, when a move has \"covers\", that period); asset \"\". When story_of_the_day is null, the single standout mover in the facts, with asset its name "
             "exactly as given",
    "stock_mood": "\"stock_mood\": about %d words on stock_market_sentiment: its score and words exactly as given "
                  "(\"plus 22, bullish\"), what most of its headlines are about, and one or two of its readings by "
                  "name and value (never a Fear and Greed index: it is added for you with its scale). If its story is the story of the day, mention it in a few words only",
    "equities": "\"equities\": about %d words on the S&P 500 and Nasdaq 100 moves, the day's and the week's",
    "crypto_mood": "\"crypto_mood\": about %d words on crypto_market_sentiment the same way. If its story differs "
                   "from the story of the day and is not a quiet day, open with it",
    "crypto": "\"crypto\": about %d words on Bitcoin, Ether and the other top coins, the day's and the week's moves",
    "since": "\"since\": about %d words on recent_events, the scheduled events that have just happened: name each and "
             "its day, then say what the result was, only from its headlines (the decision, the figure, or how it was "
             "taken), in plain words; never guess a result the headlines don't give",
    "horizon": "\"horizon\": about %d words on the next scheduled events: name every one of the first three in the "
               "facts' events (they are all on screen), in that order, each with its day",
}


def system_prompt(sections: dict, weekend: bool) -> str:
    parts = ", ".join(ASK[k] % n for k, n in sections.items())
    return (
        "You write the narration for a two-minute daily market video, the Morning Outlook, in the style of the "
        "shipping forecast: calm, clear, a light nautical flavour that never hides a fact. A crew member introduces "
        "each section; you write only what is said inside each section. Write for the ear: short sentences, plain "
        "words, no lists, no brand or app names. The sea, the weather and the Tide are told elsewhere: never use "
        "words such as sea, waters, waves, storm, calm, rough, choppy, headwind or tide in your parts. Write numbers as digits and round them for the ear: percentages to "
        "one decimal place (\"4.7 percent\", never \"4.71\"), prices to about three figures (\"60,100 dollars\"), "
        "scores as whole numbers (\"plus 19\"). The screen shows the facts' numbers while you speak, so any number "
        "rounded further than that must say so with a word like \"nearly\", \"almost\" or \"about\" (\"about "
        "60,100 dollars\", \"almost 1 percent\"); otherwise say it as given. A check compares every number you write "
        "with the facts, so use only numbers in the facts and never work new ones out. Keep each section to its word count, but write it as flowing "
        "spoken sentences that join naturally, like a presenter talking, never clipped notes (\"The Tide has been going "
        "out for 25 trading days\", not \"Tide out, 25 days\"). Use only the facts given; never invent "
        "prices, news or events. Describe; never tell anyone to buy, sell or hold. Each 1-day change covers exactly "
        "the period in its one_day_change_covers: name that period (\"on Monday\", \"over the last 24 hours\") and "
        "never call it today's move unless it says today. "
        + ("It is the weekend: stock markets are shut, so do not talk about today's stock moves. " if weekend else "")
        + "Reply with JSON only: {\"headline\": a punchy headline of at most 7 words about the story of the day "
        "(it opens the video and the story section follows it up), " + parts + "}."
    )


def _template(facts: dict, sections: dict = SECTIONS, views: dict | None = None, story: dict | None = None) -> dict:
    """The sections without AI, from the facts and the cards alone."""
    views = views or {}
    km = {a["name"]: a for a in facts.get("key_markets") or []}
    coins = facts.get("cryptos") or []
    tide = (facts.get("tide") or ["The Tide is steady."])[0]
    spy = km.get("S&P 500 (the SPY fund)", {})
    eq = equity_words(facts.get("key_markets")) or (f"The S&P 500 moved {spy['change_1d']:+.1f} percent {briefing.move_span(spy)}." if spy.get("change_1d") is not None
          else "The S&P 500's move couldn't be read this morning.")
    btc = coins[0] if coins else {}
    cr = crypto_words(coins) or (f"Bitcoin moved {btc['change_1d']:+.1f} percent {briefing.move_span(btc)}." if btc.get("change_1d") is not None
          else "Bitcoin's move couldn't be read this morning.")
    ev = facts.get("events") or []
    hz = (" ".join(f"{'Next up' if i == 0 else 'Then'}: {e['what']}, {e['when_utc']}." for i, e in enumerate(ev[:HORIZON_SHOWN]))
          if ev else "A quiet week on the calendar.")
    if story:
        story_out = {"title": "The story of the day", "asset": "", "text": f"{story['title']}. {story.get('why') or ''}".strip()}
    else:
        movers = [a for a in (facts.get("key_markets") or []) + coins if a.get("change_1d") is not None]
        big = max(movers, key=lambda a: abs(a["change_1d"]), default=None)
        story_out = ({"title": f"{str(big['name']).split(' (')[0]} on the move", "asset": big["name"],
                      "text": f"The biggest mover was {str(big['name']).split(' (')[0]}, which {_went(big['change_1d'])} {briefing.move_span(big)}."} if big
                     else {"title": "A steady day", "asset": "", "text": "No single market stood out."})

    def mood_line(key, label):
        v = views.get(key)
        if not v or v.get("score") is None:
            return f"No {label} sentiment reading today."
        return f"{label.capitalize()} news reads {v['words']}, {v['score']:+d}. {v['summary']}"

    since = " ".join(f"{e['what']}, {e['when_utc']} UTC: {e['headlines'][0]}." for e in facts.get("recent_events") or [])
    out = {"headline": "Your Morning Outlook", "story": story_out, "tides": tide, "equities": eq, "crypto": cr,
           "horizon": hz, "since": since, "stock_mood": mood_line("stock", "stock-market"), "crypto_mood": mood_line("crypto", "crypto")}
    return {k: out[k] for k in ("headline", *sections)}


def today_words(out: dict) -> list[str]:
    """The sections that describe a market move as today's: the figures are the last finished session or day, so
    "today" is wrong in them (the headline, the Tide's levels and the horizon may use it)."""
    texts = {k: out.get(k) for k in ("equities", "crypto")} | {"story": (out.get("story") or {}).get("text")}
    return [k for k, v in texts.items() if isinstance(v, str) and re.search(r"\btoday\b|\bthis morning\b", v, re.I)]


# ↕️ The Tide section talks about weeks, and the screen shows each current's 1-week change (10 Dec 2026: "gold and oil
# both falling" was spoken over gold +4.8% on the week). A current named in a sentence that says it fell when its week
# was up, or rose when its week was down, is sent back.
_UP = re.compile(r"\b(ris\w*|rose|up|higher|climb\w*|gain\w*|firm\w*|rall\w*|jump\w*|surg\w*|strengthen\w*)\b", re.I)
_DOWN = re.compile(r"\b(fall\w*|fell|down|lower|drop\w*|slid\w*|slip\w*|declin\w*|weak\w*|sank|sink\w*|eas\w*|retreat\w*|los\w*)\b", re.I)
_CURRENT_WORDS = {"gold": ("gold",), "oil": ("oil", "crude"), "dollar": ("dollar",), "fear": ("fear", "vix", "volatility")}


def direction_problems(text: str, key_markets: list[dict]) -> list[str]:
    """Currents the text moves the wrong way for their 1-week change, e.g. ["gold: said falling, +4.8% on the week"]."""
    weeks = {}
    for a in key_markets or []:
        if a.get("value") is None or a.get("change_7d") is None:
            continue
        name = a["name"].lower()
        for key, words in _CURRENT_WORDS.items():
            if any(w in name for w in words):
                weeks[key] = (a["change_7d"], words)
    out = []
    for sentence in re.split(r"(?<=[.!?;])\s+", text or ""):
        low = sentence.lower()
        for key, (week, words) in weeks.items():
            if not any(re.search(rf"\b{w}\b", low) for w in words) or abs(week) < 0.3:
                continue
            up, down = bool(_UP.search(sentence)), bool(_DOWN.search(sentence))
            if week > 0 and down and not up:
                out.append(f"{key}: said falling, {week:+.1f}% on the week")
            elif week < 0 and up and not down:
                out.append(f"{key}: said rising, {week:+.1f}% on the week")
    return out


# 🔢 Every number in the script must be one of the app's (24 Nov 2026): the facts and the two cards, as given or
# rounded. Dates, years, times and ordinals are not checked.
_NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
_MONTHS = r"(january|february|march|april|may|june|july|august|september|october|november|december)"


def known_numbers(*sources) -> list[float]:
    """Every number in the sources (nested dicts, lists and strings), as positive values."""
    out = []

    def walk(x):
        if isinstance(x, bool) or x is None:
            return
        if isinstance(x, (int, float)):
            out.append(abs(float(x)))
        elif isinstance(x, str):
            out.extend(float(m.replace(",", "")) for m in _NUM.findall(x.replace("−", "-")))
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)

    for s in sources:
        walk(s)
    return out


_HEDGE = re.compile(r"\b(nearly|almost|about|around|roughly|close to|just over|just under|more than|less than|over|"
                    r"under|some|approximately|near)\s+(minus\s+|plus\s+|-)?\$?$")


def unknown_numbers(text: str, known: list[float], exact: bool = False) -> list[str]:
    """The numbers in the text that are not in `known`, as given or rounded (to a whole number or 1 decimal place),
    or in thousands, millions or billions. exact (11 Dec 2026, Angus): a number said must be the one on screen, unless a
    word like "nearly" or "about" says it is rounded ("almost 1 percent" for 0.8 is fine; 22 said for 21 shown is not)."""
    bad = []
    for m in _NUM.finditer(text):
        token = m.group(0).rstrip(",")
        after, before = text[m.end():m.end() + 14].lower(), text[max(0, m.start() - 14):m.start()].lower()
        value = float(token.replace(",", ""))
        if re.match(r"(st|nd|rd|th)\b|:\d", after) or re.search(r"\d:$", before):
            continue                                          # ordinals and times
        if re.fullmatch(r"(?:[01]?\d|2[0-3])\.[0-5]\d", token) and re.match(r"\s*(utc|gmt|am|pm|et|uk time)\b", after):
            continue                                          # times with a dot: "13.30 UTC"
        if re.search(r"(s&p|nasdaq|dow|russell|ftse|dax|nikkei|coindesk|top)\s*$", before):
            continue                                          # names: the S&P 500, the Nasdaq 100, the top 5
        if re.match(r"\s*hours?\b", after):
            continue                                          # periods: "over the last 24 hours"
        if 1990 <= value <= 2100 and "," not in token and "." not in token:
            continue                                          # years
        if value <= 31 and (re.match(r"\s*" + _MONTHS, after) or re.search(_MONTHS + r"\s*$", before)):
            continue                                          # dates
        ok = False
        loose = not exact or bool(_HEDGE.search(text[max(0, m.start() - 24):m.start()].lower()))
        for scale in (1, 1e3, 1e6, 1e9):
            x = value * scale
            for k in known:
                near = 0.051 * scale if not loose else max(0.051 * scale, 0.006 * k)
                if abs(x - k) <= near or (loose and scale == 1 and abs(x - k) < 0.5 and x == round(x)):
                    ok = True
                    break
            if ok:
                break
        if not ok:
            bad.append(token)
    return bad


_UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                    "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
_SCALES = {"hundred": 100, "thousand": 1000, "million": 10 ** 6, "billion": 10 ** 9}
_WORD = r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|" \
        r"seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|" \
        r"million|billion)"
_WORDS_RUN = re.compile(r"\b" + _WORD + r"(?:[\s-]+(?:and[\s-]+)?" + _WORD + r")*(?:\s+point(?:\s+" + _WORD + r")+)?\b",
                        re.I)


def _words_value(words: str) -> str:
    """"four point seven" -> "4.7", "sixty thousand four hundred" -> "60400", "twenty-five" -> "25"."""
    whole, _, frac = words.lower().replace("-", " ").partition(" point ")
    total = current = 0
    for w in whole.split():
        if w == "and":
            continue
        if w in _UNITS:
            current += _UNITS[w]
        elif w in _TENS:
            current += _TENS[w]
        elif w == "hundred":
            current = max(current, 1) * 100
        elif w in _SCALES:
            total += max(current, 1) * _SCALES[w]
            current = 0
    value = str(total + current)
    digits = "".join(str(_UNITS[w]) for w in frac.split() if w in _UNITS and _UNITS[w] < 10)
    return value + ("." + digits if digits else "")


_DIGIT_SCALE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s+(thousand|million|billion)\b", re.I)


def digits_for_words(text: str) -> str:
    """The text with spelled-out numbers as digits, so the check sees them too (24 Nov 2026: the script said "four
    point seven percent" in words, which a digits-only check would never look at). "One" alone is left as a word.
    Digits followed by a scale word ("4.7 billion") stay as they are: the check already allows thousands, millions
    and billions of a known number (26 Nov 2026: "billion" alone was read as a second number, 1,000,000,000)."""
    text = _DIGIT_SCALE.sub(lambda m: m.group(1), text)

    def swap(m):
        words = m.group(0)
        if re.match(r"[\s-]+(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth)\b", m.string[m.end():], re.I):
            return words                                   # a date: "the twenty-fourth"
        return words if words.lower() in ("one", "zero") else _words_value(words)
    return _WORDS_RUN.sub(swap, text)


def script_numbers_problems(out: dict, known: list[float]) -> dict:
    """{section: [numbers not in the app's data]} for a written script, in digits or in words."""
    problems = {}
    for k, v in out.items():
        text = v.get("text") if isinstance(v, dict) else v
        if isinstance(text, str):
            bad = unknown_numbers(digits_for_words(text), known, exact=True)
            if bad:
                problems[k] = bad
    return problems


def write_sections(supabase, facts: dict, chat=None, sections: dict = SECTIONS, weekend: bool = False,
                   views: dict | None = None, story: dict | None = None) -> tuple[dict, str]:
    """({headline, tides, story {title, text, asset}, stock_mood?, equities?, crypto_mood, crypto, horizon}, who wrote
    it). Falls back to the template when the AI doesn't answer, or still uses a number not in the app's data."""
    import ai_providers

    views = views or {}
    provider = ai_providers.pick("briefing", ai_providers.app_choice(supabase, "briefing"))
    if not ai_providers.available(provider):
        print(f"Video script: the AI for briefings ({provider}) is not available; using the template.", flush=True)
    if ai_providers.available(provider):
        data = {k: briefing.for_ai(facts).get(k) for k in ("tide", "key_markets", "cryptos", "events", "recent_events")}
        data["story_of_the_day"] = ({k: story.get(k) for k in ("market", "title", "source", "why", "moves")}
                                    if story else None)
        for kind, key in MOOD_KINDS.items():
            if kind in sections:
                v = views.get(key) or {}
                lead = v.get("lead") or {}
                data[f"{'stock' if key == 'stock' else 'crypto'}_market_sentiment"] = {
                    "score": v.get("score"), "words": v.get("words"), "summary": v.get("summary"),
                    "its_story": ({"title": lead.get("title"), "why": lead.get("why")} if lead and not lead.get("quiet")
                                  else {"quiet_day": lead.get("why")} if lead else None),
                    "readings": [r for r in v.get("readings") or [] if not _FEAR_GREED.search(str(r.get("name")))], "headlines": v.get("headlines")}
        known = known_numbers(data)
        messages = [{"role": "user", "content": json.dumps(data, ensure_ascii=False, default=str)}]
        for _attempt in range(3):
            try:
                reply = (chat or ai_providers.chat)(provider, system_prompt(sections, weekend), messages, max_tokens=1500)
                if isinstance(reply, (tuple, list)):
                    reply = reply[0]
                text = reply.get("text") if isinstance(reply, dict) else str(reply)
                got = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
            except Exception as exc:
                print(f"Video script by AI failed: {str(exc)[:160]}")
                break
            story_got = got.get("story") if isinstance(got.get("story"), dict) else None
            plain = [k for k in ("headline", *sections) if k != "story"]
            if not (story_got and str(story_got.get("text") or "").strip() and all(
                    isinstance(got.get(k), str) and got[k].strip() for k in plain)):
                missing = [k for k in plain if not (isinstance(got.get(k), str) and got[k].strip())]
                print(f"Video script by AI left out parts ({', '.join(missing + ([] if story_got else ['story']))}); "
                      "using the template.", flush=True)
                break
            out = {k: briefing.clean(got[k]) for k in plain}
            out["story"] = {"title": briefing.clean(str(story_got.get("title") or "")) or "The story of the day",
                            "text": briefing.clean(str(story_got["text"])), "asset": str(story_got.get("asset") or "")}
            own = written_by_code(facts, sections, story, weekend)
            out = {k: v for k, v in out.items() if k not in own}          # only the AI's own words need checking
            wrong = today_words(out)
            numbers = script_numbers_problems(out, known)
            turned = direction_problems(out.get("tides") or "", data.get("key_markets") or [])
            against = contradictions(out, facts)
            sea_said = {k: w for k, v in out.items() if (w := conditions.own_sea_words(" ".join(v[x] for x in ("title", "text")) if isinstance(v, dict) else v))}
            if not wrong and not numbers and not turned and not against and not sea_said:
                return {**out, **own}, provider
            ask = []
            if sea_said:
                ask.append("These parts use words for the sea, the weather or the Tide, which are told elsewhere: "
                           + "; ".join(f"{k}: {', '.join(v)}" for k, v in sea_said.items()) + ". Say it in plain words.")
                print(f"Video script: conditions words of its own, asking again: {json.dumps(sea_said)}", flush=True)
            if against:
                ask.append("These don't match the facts: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in against.items())
                           + ". Tell each market's own move, the way it went.")
                print(f"Video script: contradicts its own figures, asking again: {json.dumps(against)}", flush=True)
            if turned:
                ask.append("In tides, these currents move the wrong way for their 1-week change, which is what the "
                           "screen shows: " + "; ".join(turned) + ". Describe each current by its change_7d.")
                print(f"Video script: Tide currents the wrong way round, asking again: {json.dumps(turned)}")
            if wrong:
                # A move called "today" when it is Friday's session or the last 24 hours (feedback 23 Nov 2026).
                ask.append("These parts call a move today's, but every change covers the period in its "
                           "one_day_change_covers: " + ", ".join(wrong) + ".")
            if numbers:
                ask.append("These numbers are not in the facts: " + "; ".join(f"{k}: {', '.join(v)}"
                                                                               for k, v in numbers.items())
                           + ". Use only the facts' numbers: as given, or rounded with a word like nearly or about.")
                print(f"Video script: numbers not in the app's data, asking again: {json.dumps(numbers)}")
            messages = messages + [{"role": "assistant", "content": text},
                                   {"role": "user", "content": " ".join(ask) + " Write it again, JSON only."}]
            last = (out, numbers, list(wrong) + (["tides"] if turned else []) + list(against) + list(sea_said))
        if "last" in locals():
            # Three tries and still a stray number or "today" somewhere: keep every section that passed and use the
            # plain template only for the ones that didn't (26 Nov 2026: one number in the story section had thrown
            # the whole script away, headline included, and the video opened with just "Your Morning Outlook").
            out, numbers, wrong = last
            plain = _template(facts, sections, views, story)
            for k in set(numbers) | set(wrong):
                out[k] = plain[k] if k != "headline" else story_headline(story)
            print(f"Video script by AI, with the template for: {sorted(set(numbers) | set(wrong))}")
            return {**out, **own}, f"{provider} (partly template)"
    out = {**_template(facts, sections, views, story), "headline": story_headline(story), **written_by_code(facts, sections, story, weekend)}
    return out, "template"


GENERIC_HEADLINE = "Your Morning Outlook"


def in_our_words(sections: dict, facts: dict, plan: dict, views: dict, cond: dict) -> dict:
    """A news title or summary with seas or weather of its own ("Bitcoin faces rough seas") gives way to plain words, whoever
    wrote the script, so the news can neither contradict the day's conditions nor stop the video (29 Dec 2026)."""
    out = dict(sections)
    if not conditions.fits(cond, out.get("headline")):
        out["headline"] = GENERIC_HEADLINE
    st = out.get("story")
    if isinstance(st, dict) and not conditions.fits(cond, f"{st.get('title')}. {st.get('text')}"):
        out["story"] = _template(facts, plan)["story"]
    for kind, key in MOOD_KINDS.items():
        v = views.get(key) or {}
        if kind in out and not conditions.fits(cond, out[kind]):
            out[kind] = f"{'Stock-market' if key == 'stock' else 'Crypto'} news reads {v.get('words')}, {v.get('score') or 0:+d}."
    if "since" in out and not conditions.fits(cond, out["since"]):
        out["since"] = " ".join(f"{e['what']}, {e['when_utc']} UTC." for e in facts.get("recent_events") or [])
    return out


# 😱 Fear & Greed is said by this code with its scale (Angus, 30 Dec 2026: "12 extreme fear" sounds wrong when you don't know that
# low means fearful), and the VIX is called the VIX: it runs the other way, so two "fear" numbers were easy to mix up.
_FEAR_GREED = re.compile(r"\bfear\s*(?:&|and)\s*greed\b|\bextreme (?:fear|greed)\b", re.I)
_FEAR_NAME = {"stock": "The stock market's Fear and Greed index", "crypto": "Crypto Fear and Greed"}


def fear_greed_words(key: str, view: dict | None) -> str:
    """"Crypto Fear and Greed is 12 out of 100, which is extreme fear. Zero is the most fearful." "" when it wasn't read."""
    item = next((r for r in (view or {}).get("readings") or [] if "fear & greed" in str(r.get("name")).lower()), None)
    got = re.fullmatch(r"\s*(\d{1,3})(?:\s*·\s*([A-Za-z ]+))?\s*", str((item or {}).get("value") or ""))
    if not got:
        return ""
    word = f", which is {got[2].strip().lower()}" if got[2] else ""
    return f"{_FEAR_NAME[key]} is {int(got[1])} out of 100{word}." + (" Zero is the most fearful." if key == "crypto" or int(got[1]) < 25 else "")


def with_fear_greed(sections: dict, views: dict) -> dict:
    """The two mood sections with the index said in our words, whoever wrote the rest; a sentence that gave it another way goes."""
    out = dict(sections)
    for kind, key in MOOD_KINDS.items():
        if not isinstance(out.get(kind), str):
            continue
        v = views.get(key) or {}
        kept = " ".join(s for s in re.split(r"(?<=[.!?])\s+", out[kind]) if not _FEAR_GREED.search(s))
        if not kept and v.get("score") is not None:
            kept = f"{'Stock-market' if key == 'stock' else 'Crypto'} news reads {v.get('words')}, {v['score']:+d}."
        kept = re.sub(r"\bfear index\b", "VIX", kept, flags=re.I)
        out[kind] = " ".join(x for x in (kept, fear_greed_words(key, v)) if x)
    return out


def story_headline(story: dict | None) -> str:
    """A short headline from the story of the day's own title, for when the AI's can't be used: the part after a
    "Crypto Market Today, Nov. 24:" style lead-in, cut to about ten words. The generic headline when there's no story."""
    title = str((story or {}).get("title") or "").strip().strip('"\u201c\u201d')
    if not title:
        return GENERIC_HEADLINE
    if ":" in title and len(title.split(":", 1)[1].split()) >= 4:
        title = title.split(":", 1)[1].strip()
    words = title.split()
    if len(words) > 8:                       # a long title: its first clause ("Bitcoin Falls Below $60,000")
        for cut in (" as ", " after ", " amid ", " while ", ", "):
            head = title.split(cut, 1)[0] if cut in title else ""
            if 3 <= len(head.split()) <= 10:
                return head.rstrip(",")
    return " ".join(words[:12])


# ------------------------------------------------------------------------------------------------ the graphics' data

def _spark(load, kind: str, asset_id: str) -> list[float]:
    """The week's daily closes, the very closes its 1-day and 1-week changes are worked out from (briefing's
    _candle_moves), so the line always agrees with the numbers beside it (24 Nov 2026: an hourly line ended in
    Friday's fall beside Monday's +4.7%). Shares: the last 6 sessions; coins: the last 8 days."""
    try:
        return briefing._candle_moves(kind, asset_id, load).get("week_closes") or []
    except Exception:
        return []


def _spark_days(load, kind: str, asset_id: str) -> list[str]:
    """The weekday of each of those closes ("Mon"), for the main markets' chart."""
    try:
        days = briefing._candle_moves(kind, asset_id, load).get("week_days") or []
        return [datetime.fromisoformat(d).strftime("%a") if d else "" for d in days]
    except Exception:
        return []


def graphics_data(facts: dict, sections: dict, day: datetime, load=None, views: dict | None = None,
                  story_lead: dict | None = None, reports: dict | None = None) -> dict:
    """Everything the page draws, as plain numbers and words."""
    views, reports = views or {}, reports or {}
    if load is None:
        import chart_data

        load = chart_data.load_candles
    cond = facts.get("conditions") or {}
    w = briefing.weather(facts)
    icon, word = WEATHER_WORDS[w]
    tide_line = " ".join(facts.get("tide") or [])
    days = re.search(r"for (\d+) trading days", tide_line)
    km = facts.get("key_markets") or []
    currents = [{"name": a["name"], "value": a.get("value"), "change": a.get("change_7d"),
                 "pts": a.get("unit_of_changes") == "points", "dollars": a["name"] in DOLLAR_CURRENTS,
                 # Colour by what the move means, not its sign: a rising fear index is bad news, so it shows red.
                 "inverse": any(w in a["name"].lower() for w in INVERSE_WORDS)}
                for a in km if a.get("value") is not None]
    stocks = [{"name": "S&P 500" if "S&P" in a["name"] else "Nasdaq 100", "change_1d": a.get("change_1d"),
               "day_label": briefing.session_word(a.get("session_day")),
               "change_7d": a.get("change_7d"), "spark": _spark(load, *SPARK["SPY" if "S&P" in a["name"] else "QQQ"]),
               "days": _spark_days(load, *SPARK["SPY" if "S&P" in a["name"] else "QQQ"])}
              for a in km if a.get("value") is None]
    coins = [{"name": c["name"], "price": c.get("latest_price"), "change_1d": c.get("change_1d"), "day_label": "24h",
              "change_7d": c.get("change_7d"), "spark": _spark(load, *SPARK[c["name"]]) if c["name"] in SPARK else []}
             for c in facts.get("cryptos") or []]
    # The mood gauges show the news mood as the app does: -100..+100 and its words (feedback 23 Nov 2026).
    moods = {m["market"]: ({"value": m["news_mood"], "words": m["news_mood_words"]}
                           if m.get("news_mood") is not None else None) for m in facts.get("markets") or []}
    story = sections.get("story") or {}
    pool = {s_["name"]: s_ for s_ in stocks} | {c["name"]: c for c in coins}
    alias = {"S&P 500 (the SPY fund)": "S&P 500", "Nasdaq 100 (the QQQ fund)": "Nasdaq 100"}
    hit = pool.get(alias.get(story.get("asset", ""), story.get("asset", "")))
    if hit is None:                                    # a current (gold, oil, the fear index): no chart, its number
        cur = next((c for c in currents if c["name"] == story.get("asset")), None)
        hit = {"name": cur["name"], "value": cur["value"], "change_7d": cur["change"], "inverse": cur["inverse"],
               "pts": cur["pts"], "dollars": cur["dollars"]} if cur else None
    events = []
    for e in (facts.get("events") or [])[:HORIZON_SHOWN]:
        events.append({"what": e.get("what"), "when": e.get("when_utc"), "why": e.get("why")})
    return {
        "date": day.strftime("%A %d %B %Y").replace(" 0", " "), "weather": w, "weather_icon": icon,
        "weather_word": conditions.screen_words(cond) if cond.get("said") else word, "crew_word": word, "headline": sections["headline"],
        # Every screen's words for the conditions come from the one result (conditions.py, 29 Dec 2026)
        "tide": {"state": cond.get("tide") or "", "pending": cond.get("pending") or "", "sea": cond.get("said") or "",
                 "sea_shown": f"{cond['said'].capitalize()} seas" if cond.get("said") else "", "markets": cond.get("markets") or {},
                 "set_by": cond.get("set_by") or [], "days": int(days.group(1)) if days else None},
        "swings": [{"name": "S&P 500" if k == "shares" else "Bitcoin", "move": v} for k, v in (cond.get("swings") or {}).items()],
        "swing_days": conditions.OUTLOOK_DAYS, "gales": bool(cond.get("gales")),
        "currents": currents, "stocks": stocks, "stock_mood": moods.get("stock market"),
        "coins": coins, "crypto_mood": moods.get("crypto"), "events": events,
        "since": [{"what": e["what"], "when": e["when_utc"], "headline": e["headlines"][0] if not cond.get("said") or conditions.fits(cond, e["headlines"][0]) else ""} for e in facts.get("recent_events") or []],
        "story": {"title": story.get("title", ""), "asset": None if story_lead else hit},
        "lead": ({k: story_lead.get(k) for k in ("market", "title", "source", "why", "moves")} if story_lead else None),
        # Each Market sentiment card as the app shows it: score, words, colour, its strip and its summary.
        "cards": {key: ({"score": v["score"], "words": v["words"], "colour": v["colour"], "bg": v["bg"],
                         "arrow": v["arrow"],
                         "summary": v["summary"] if not cond.get("said") or conditions.fits(cond, v["summary"]) else "",
                         # Drawn at the app's scale and enlarged on the page (zoom), so the dots and the
                         # agree/mixed/split word stay in proportion.
                         "strip": strip_svg(reports.get(key), 300),
                         "strip_port": strip_svg(reports.get(key), 210),
                         "lead": ({k: v["lead"].get(k) for k in ("title", "source", "why", "quiet")}
                                  if v.get("lead") and (not cond.get("said") or conditions.fits(cond, f"{v['lead'].get('title')}. {v['lead'].get('why')}"))
                                  else None)} if v else None)
                  for key, v in views.items()},
        "weekend": day.weekday() >= 5,
        "brand": {"show": bool(brand.SHOW_IN_VIDEO), "name": brand.NAME, "domain": brand.DOMAIN,
                  "company": brand.COMPANY, "year": datetime.now(timezone.utc).year, "logo": _logo_uri(),
                  "cta": CTA_WORDS},
    }


# ------------------------------------------------------------------------------------------------ voice and timeline

def speak(text: str, path: Path, models: Path, voice: str = VOICE, speed: float = SPEED, pitch: float = 0,
          gain: float = 1.0) -> float:
    from kokoro_onnx import Kokoro

    kokoro = Kokoro(str(models / "kokoro-v1.0.onnx"), str(models / "voices-v1.0.bin"))
    samples, rate = kokoro.create(briefing._say_numbers(text), voice=voice, speed=speed,
                                  lang="en-gb" if voice.startswith("b") else "en-us")
    pcm = (np.clip(np.asarray(samples, dtype=np.float32) * gain, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())
    if pitch:
        pitch_shift(path, pitch)
    return len(pcm) / rate


def pitch_shift(path: Path, semitones: float) -> None:
    """Raise (+) or lower (-) a voice by semitones, keeping its speed, in place (the same as the avatar lab)."""
    with wave.open(str(path)) as wf:
        rate = wf.getframerate()
    f = 2 ** (semitones / 12)
    tmp = path.with_suffix(".shift.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-af",
                    f"asetrate={rate}*{f},aresample={rate},atempo={1 / f}", str(tmp)], check=True)
    tmp.replace(path)


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


SPEECH_TAIL = 0.35              # the presenter holds still this long after the last word, then the shot ends


def speech_seconds(path: Path) -> float:
    """How long a presenter clip runs until the last word (plus a short tail). The talking-avatar tool sometimes pads
    a clip with a second or two of mouth movement after the voice ends (23 Nov 2026: the Admiral's sign-off), so the
    shot is cut where the clip's own sound goes quiet for good. The whole clip when it has no quiet tail."""
    whole = duration(path)
    out = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-vn", "-af", "silencedetect=n=-38dB:d=0.25",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", out)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", out)]
    runs_out = starts and (len(ends) < len(starts) or ends[-1] >= whole - 0.1)   # ffmpeg closes it at the end
    end = whole
    if runs_out and 0.5 < starts[-1] < whole:                                  # a silence that runs to the end
        end = min(whole, starts[-1] + SPEECH_TAIL)
    # The tail can also be a faint hum, not silence (24 Nov 2026: the Deckhand's lips moved on after his sign-off).
    # So the voice's end is also found from loudness: the last moment within 24 dB of the clip's loudest.
    last = last_voiced(path)
    if last and 0.5 < last < end:
        end = min(end, last + SPEECH_TAIL)
    return round(end, 3)


def last_voiced(path: Path, below_peak: float = 24.0) -> float | None:
    """The time of the last 50 ms of the clip's sound within `below_peak` dB of its loudest, or None."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-af",
                          "aresample=8000,asetnsamples=400,astats=metadata=1:reset=1,"
                          "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-", "-f", "null", "-"],
                         capture_output=True, text=True).stdout
    times = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", out)]
    levels = [float(x) if x not in ("-inf", "inf", "nan") else -200.0
              for x in re.findall(r"RMS_level=(-?inf|nan|-?[0-9.]+)", out)]
    pairs = list(zip(times, levels))
    if not pairs:
        return None
    peak = max(level for _, level in pairs)
    loud = [t for t, level in pairs if level > peak - below_peak]
    return (loud[-1] + 0.05) if loud else None


def big_day(day: datetime, facts: dict | None) -> bool:
    """A CPI or jobs-report day (the week's events in the facts name it with today's date)."""
    when = day.strftime("%d %B").lstrip("0")
    for e in (facts or {}).get("events") or []:
        text = f"{e.get('what', '')} {e.get('when_utc', '')}"
        if any(w.lower() in text.lower() for w in BIG_DAY_WORDS) and when in text.replace(" 0", " "):
            return True
    return False


def crew_chances(supabase) -> dict:
    """The presenter chances the admin set (Admin › Crew, app_settings "crew_chances", 23 Dec 2026), else CHANCES.
    Only known presenters with a weight of zero or more count; nothing usable falls back to the defaults."""
    try:
        rows = supabase.table("app_settings").select("value").eq("key", "crew_chances").limit(1).execute().data or []
        got = ((rows[0].get("value") or {}).get("weights") or {}) if rows else {}
        w = {k: float(v) for k, v in got.items() if k in PRESENTERS and isinstance(v, (int, float)) and v >= 0}
        if sum(w.values()) > 0:
            return {k: w.get(k, 0.0) for k in CHANCES} | {k: v for k, v in w.items() if k not in CHANCES}
    except Exception as exc:  # noqa: BLE001  the table missing or unreachable: the defaults
        print(f"Presenter chances: defaults ({type(exc).__name__})")
    return dict(CHANCES)


def presenter_for(day: datetime, library: Path | None = None, override: str | None = None,
                  facts: dict | None = None, chances: dict | None = None) -> str:
    """Who presents: the override, else a weighted draw for the day (CHANCES) among presenters whose clips are in the
    library; the captain when nobody else's are. On CPI and jobs-report days the Admiral comes aboard 4 times in 10."""
    if override in PRESENTERS:
        return override if library is None or override == "cap" or has_set(library, override) else "cap"
    pool = {who: w for who, w in (chances or CHANCES).items() if w > 0 and (who == "cap" or library is None or has_set(library, who))}
    if not pool:
        return "cap"
    if "admiral" in pool and big_day(day, facts):
        pool["admiral"] = (sum(pool.values()) - pool["admiral"]) * 2 / 3
    roll = random.Random(f"presenter-{day.date().isoformat()}").random() * sum(pool.values())
    for who, weight in pool.items():
        roll -= weight
        if roll < 0:
            return who
    return "cap"


def captain_clips(weather: str, rng: random.Random, weekend: bool = False, who: str = "cap", cond: dict | None = None) -> list[tuple[str, str]]:
    """[(segment kind, clip name)] in running order, for the day's presenter (the captain by default). Which of the two
    weather lines plays is the conditions' choice (conditions.now): each was recorded for something (Angus, 29 Dec 2026)."""
    pick = lambda base, of=(1, 2): f"{who}_{base}_{rng.choice(tuple(of))}_1.mp4"     # noqa: E731  (avatar lab names: <id>_1.mp4)
    # The story now comes after the Tide, so the crew's "First, the story of the day" (their first story line) no
    # longer fits: they use their second (the Captain's two both fit).
    story = pick("sign_story") if who == "cap" else f"{who}_sign_story_2_1.mp4"
    lines = (cond or {}).get("lines") or (1, 2)
    if who == "cook" and weather == "rough":           # both of the Cook's rough lines are about the sea alone
        lines = (1, 2)
    out = [("welcome", pick("welcome_weekend" if weekend else "welcome")), ("weather", pick(f"weather_{weather}", lines)),
           ("sign_tides", pick("sign_tides")), ("sign_story", story)]
    if not weekend:
        out.append(("sign_equities", pick("sign_equities")))
    out += [("sign_crypto", pick("sign_crypto")), ("sign_horizon", pick("sign_horizon"))]
    if (cond or {}).get("gales"):                       # "Gales on the horizon, and the barometer falling fast"
        out.append(("gales", f"{who}_weather_stormy_2_1.mp4"))
    return out + [("signoff", pick("signoff"))]


def first_sentence_seconds(path: Path) -> float | None:
    """Where the first pause after a clip's opening sentence begins (plus a short hold), or None."""
    out = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-vn", "-af", "silencedetect=n=-32dB:d=0.18", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", out)]
    first = next((t for t in starts if t > 0.9), None)
    return round(first + 0.15, 3) if first and first < duration(path) - 0.8 else None


def _logo_uri() -> str:
    """The whole MarketNavi logo for dark backgrounds, for the opening and closing cards."""
    import base64
    path = Path(__file__).resolve().parent / "assets" / "brand" / "full-dark-tight.png"
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode() if path.exists() else ""


# Opening and closing (21 Nov 2026): the whole logo, large, with the name spoken over the music at the start; at the
# end, after the presenter's "Fair winds and following seas", a pause, then the logo again with the closing line.
SPOKEN_NAME = "Market Navi"                 # how the voice says MarketNavi
# 📣 The call to action at the very end (24 Nov 2026): on the closing card and said once, after the sign-off.
CTA_WORDS = "Join the beta at marketnavi.ai"
# Spelt for the voice (24 Nov 2026): "A I" and "ay eye" both came out "aye aye" (ɐ aɪ / aɪ aɪ); the voice's own
# phonemes for "A-I" are eɪ aɪ, the two letters.
CTA_SPOKEN = "To listen to or read the full version, and to join the beta, visit Market Navi dot A-I."
CLOSE_VOICE, CLOSE_SPEED = "bf_emma", 1.0
INTRO_HOLD = 1.6                            # the logo stays this long after the opening words
OUTRO_PAUSE = 1.0                           # music only, between the sign-off and the closing line


def pick_look(library: Path | None, clip: str, rng: random.Random) -> str:
    """A second look of the same line, when the library has one: <id>_2.mp4 beside <id>_1.mp4 (for example King
    Neptune with his trident, kept where it did not glitch). Picks one at random to keep the days fresh."""
    if library is None or not clip.endswith("_1.mp4"):
        return clip
    other = clip[: -len("_1.mp4")] + "_2.mp4"
    return rng.choice((clip, other)) if (library / other).exists() else clip


def timeline(caps: dict, narr: dict, order: list | None = None) -> list[dict]:
    """Segments [{kind, start, end, clip?, audio?}] from the clip and voice lengths (seconds). `order`: another video's own
    running order (weekly_video.py)."""
    # The Morning Outlook's order (24 Nov 2026): the Tide, the story of the day, then each market's sentiment card
    # and its numbers.
    order = order or [("cap", "welcome"), ("narr", "date"), ("narr", "since"), ("cap", "weather"), ("narr", "sea"), ("cap", "sign_tides"), ("narr", "tides"),
             ("cap", "sign_story"), ("narr", "story"), ("cap", "sign_equities"), ("narr", "stock_mood"),
             ("narr", "equities"), ("cap", "sign_crypto"), ("narr", "crypto_mood"), ("narr", "crypto"),
             ("cap", "sign_horizon"), ("cap", "gales"), ("narr", "horizon"),
             ("cap", "signoff"), ("cap", "tag"), ("cap", "reveal"), ("narr", "close")]
    order = [(who, kind) for who, kind in order if kind in (caps if who == "cap" else narr)]   # weekends: no equities
    if "blooper" in caps and ("narr", caps["blooper"]["after"]) in order:
        order.insert(order.index(("narr", caps["blooper"]["after"])) + 1, ("cap", "blooper"))
    if "intro" in narr:
        order = [("narr", "intro")] + order
    t, out = (0.3 if "intro" in narr else 0.6), []     # a breath of music first
    for who, kind in order:
        src = caps[kind] if who == "cap" else narr[kind]
        length = src["seconds"] + (0.35 if who == "narr" else 0.0)
        if kind == "intro":
            length += INTRO_HOLD
        if kind == "close":
            length += 3.0                               # the end card holds while the music fades
            if "intro" in narr:
                t += OUTRO_PAUSE
        seg = {"kind": kind, "who": who, "start": round(t, 3), "end": round(t + length, 3)}
        if who == "cap" and src.get("title"):
            seg["title"] = src["title"]                 # a guest's cameo: their own name on the badge
        if who == "cap" and src.get("caption"):
            seg["caption"] = src["caption"]             # a blooper's own words beside it
        seg["clip" if who == "cap" else "audio"] = src["file"]
        if who == "cap":
            seg.update({k: src[k] for k in ("src", "gain") if k in src})
        out.append(seg)
        t += length + GAP
    return out


# ------------------------------------------------------------------------------------------------ rendering

LAYOUTS = {"land": {"size": (1920, 1080), "box": (120, 150, 600, 812)},
           "port": {"size": (1080, 1920), "box": (180, 210, 720, 974)}}


def rounded_mask(path: Path, w: int, h: int, radius: int = 36) -> None:
    from PIL import Image, ImageDraw

    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    m.save(path)


EFFECTS = {"cook": "sway", "rat": "flicker", "ratd": "flicker", "nav": "zoom"}
SWAY = 0.03                      # the Cook's galley rolls about 1.7 degrees each way (was 0.7; 23 Nov 2026)
ZOOM = 0.72                      # the Navigator's clips: framed above the ship's wheel, which doesn't turn with her hands


def clip_effect(clip: str, bw: int, bh: int) -> str:
    """The ffmpeg filters that fit a presenter clip into its box, with the presenter's movement (23 Nov 2026): the
    Cook's galley sways gently with the roll of the ship; the Rat's candle flickers over him."""
    fit = f"scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},"
    effect = EFFECTS.get(clip.split("_")[0])
    if effect == "sway":
        big_w, big_h = int(bw * 1.1) // 2 * 2, int(bh * 1.1) // 2 * 2
        return (f"scale={big_w}:{big_h}:force_original_aspect_ratio=increase,crop={big_w}:{big_h},"
                f"rotate=a='{SWAY}*sin(2*PI*t/4.5)':c=black,crop={bw}:{bh},")
    if effect == "zoom":
        return f"crop=iw*{ZOOM}:ih*{ZOOM}:(iw-ow)/2:0," + fit
    if effect == "flicker":
        return fit + "eq=brightness='0.035*sin(2*PI*t*1.7)+0.02*sin(2*PI*t*4.3)':eval=frame,"
    return fit


def cover_spec(library: Path, caps: dict, spec: dict, work: Path, src: str | None = None) -> dict:
    """The cover card's presenter picture: a still from the presenter's (or the guest's) welcome clip; `src` is that
    clip with the day's weather on it, so the cover shows the same weather as the video (Angus, 3 Dec 2026)."""
    out = {"end": COVER_SECONDS, "face": None,
           "who": (spec.get("guest") or {}).get("title") or (spec.get("presenter") or {}).get("title") or ""}
    clip = (caps.get("welcome") or {}).get("file")
    if not clip:
        return out
    face = work / "cover_face.jpg"
    try:
        typical_frame(Path(src) if src else library / clip, face, work / "cover_frames")
        out["face"] = face.resolve().as_uri()
    except Exception as exc:
        print(f"Cover: no presenter picture ({str(exc)[:120]})")
    return out


def eyes_open(path: Path) -> bool | None:
    """Both eyes seen open in this still (OpenCV's face and eye detectors: a shut eye isn't found). None: can't tell
    (no OpenCV, or no face found)."""
    try:
        import cv2

        cv2.CascadeClassifier       # OpenCV 5 moved the face detectors out (3 Dec 2026): 4.x is installed
    except (ImportError, AttributeError):
        return None
    g = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2GRAY)
    face = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    eye = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml")
    if face.empty() or eye.empty():
        return None
    faces = face.detectMultiScale(g, 1.1, 5, minSize=(60, 60))
    if len(faces) == 0:
        return None
    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    found = eye.detectMultiScale(g[y:y + h * 5 // 8, x:x + w], 1.05, 6, minSize=(max(8, w // 10),) * 2)
    return len(found) >= 2


def typical_frame(clip: Path, out: Path, folder: Path, start: float = 0.4, step: float = 0.2, count: int = 30) -> Path:
    """The clip's most typical frame, for a still: the one closest to the middle look of a run of frames. A blink or
    a mouth wide open mid-word is brief, so it is far from that middle look and never chosen (1 Dec 2026: the cover
    caught the Ship's Cat with her eyes shut)."""
    import numpy as np
    from PIL import Image

    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("f*.jpg"):
        old.unlink()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-i", str(clip), "-vf", f"fps={1 / step:g}",
                    "-frames:v", str(count), "-q:v", "3", str(folder / "f%02d.jpg")], check=True, timeout=120)
    frames = sorted(folder.glob("f*.jpg"))
    if not frames:
        raise RuntimeError("no frames")
    # Only frames with the eyes open (3 Dec 2026: the Deckhand's welcome starts with his eyes shut for a second)
    try:
        seen = [(f, eyes_open(f)) for f in frames]
    except Exception as exc:        # the check is a nicety: never lose the cover over it
        print(f"Cover: eyes not checked ({type(exc).__name__})")
        seen = []
    if any(ok for _, ok in seen):
        frames = [f for f, ok in seen if ok]
    small = np.stack([np.asarray(Image.open(f).convert("L").resize((96, 96)), dtype=np.float32) for f in frames])
    middle = np.median(small, axis=0)
    best = frames[int(np.argmin([np.abs(x - middle).mean() for x in small]))]
    out.write_bytes(best.read_bytes())
    return out


def render_layout(layout: str, spec: dict, segs: list[dict], library: Path, music: Path, work: Path, out: Path,
                  page: Path = PAGE, fade: float = 0) -> Path:
    """One size of the video. page and fade (the presenter's clips fade in and out over this many seconds) are the weekly
    video's (weekly_video.py)."""
    W, H = LAYOUTS[layout]["size"]
    bx, by, bw, bh = LAYOUTS[layout]["box"]
    total = segs[-1]["end"] + 0.2
    graphics = work / f"graphics_{layout}.mp4"
    page_spec = work / f"spec_{layout}.json"
    page_spec.write_text(json.dumps({**spec, "layout": layout, "segments": segs, "box": [bx, by, bw, bh],
                                     "total": total}, ensure_ascii=False))
    subprocess.run(["node", str(RENDER), str(page), str(page_spec), str(graphics), str(W), str(H), str(total), str(FPS)],
                   check=True)
    mask = work / f"mask_{layout}.png"
    rounded_mask(mask, bw, bh)
    caps = [s for s in segs if s["who"] == "cap"]
    narr = [s for s in segs if s["who"] == "narr"]
    args = ["ffmpeg", "-y", "-v", "error", "-i", str(graphics), "-loop", "1", "-i", str(mask)]
    for s in caps:
        args += ["-i", str(s.get("src") or library / s["clip"])]      # src: the clip with the day's weather on it
    for s in narr:
        args += ["-i", str(s["audio"])]
    args += ["-stream_loop", "-1", "-i", str(music)]
    thunder = (spec.get("data") or {}).get("thunder") or []
    if thunder and weather_fx.THUNDER.exists():
        for _ in thunder[:2]:
            args += ["-i", str(weather_fx.THUNDER)]
    else:
        thunder = []
    f, n_caps = [], len(caps)
    f.append(f"[1:v]format=gray,split={n_caps}" + "".join(f"[m{i}]" for i in range(n_caps)))
    last = "[0:v]"
    for i, s in enumerate(caps):
        k = 2 + i
        long = s["end"] - s["start"]
        fades = f"fade=t=in:st=0:d={fade}:alpha=1,fade=t=out:st={long - fade:.3f}:d={fade}:alpha=1," if fade else ""
        f.append(f"[{k}:v]{clip_effect(Path(s['clip']).name, bw, bh)}fps={FPS},format=rgba,setpts=PTS-STARTPTS[c{i}]")
        f.append(f"[m{i}]fps={FPS},trim=duration={s['end'] - s['start']:.3f},setpts=PTS-STARTPTS[mm{i}];"
                 f"[c{i}][mm{i}]alphamerge,{fades}setpts=PTS-STARTPTS+{s['start']}/TB[ca{i}]")
        f.append(f"{last}[ca{i}]overlay={bx}:{by}:enable='between(t,{s['start']},{s['end']})':eof_action=pass[v{i}]")
        last = f"[v{i}]"
    voices = []
    for i, s in enumerate(caps):
        who = Path(s["clip"]).name.split("_")[0]
        gain = s["gain"] if "gain" in s else GUEST_GAIN if who in GUESTS else PRESENTERS.get(who, {}).get("gain", 1.0)   # the Cat's clips: 10% louder
        f.append(f"[{2 + i}:a]atrim=0:{s['end'] - s['start']:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,volume={gain},"
                 f"adelay={int(s['start'] * 1000)}:all=1[ac{i}]")
        voices.append(f"[ac{i}]")
    base = 2 + n_caps
    for j, s in enumerate(narr):
        f.append(f"[{base + j}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={int(s['start'] * 1000)}:all=1[an{j}]")
        voices.append(f"[an{j}]")
    f.append("".join(voices) + f"amix=inputs={len(voices)}:normalize=0,volume=1.6,apad=whole_dur={total}[vo]")
    f.append("[vo]asplit[vk][vm]")
    mi = base + len(narr)
    f.append(f"[{mi}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total},asetpts=PTS-STARTPTS,volume=0.55,"
             f"afade=t=in:st=0:d=0.5,afade=t=out:st={max(total - 3.0, 0)}:d=3[mu]")
    f.append("[mu][vk]sidechaincompress=threshold=0.02:ratio=6:attack=30:release=500[md]")
    th_f, th_labels = weather_fx.thunder_filters(mi + 1, thunder)
    f += th_f
    f.append(f"[md][vm]{''.join(th_labels)}amix=inputs={2 + len(th_labels)}:normalize=0,alimiter=limit=0.95[a]")
    tmp = out.with_suffix(".tmp.mp4")
    args += ["-filter_complex", ";".join(f), "-map", last, "-map", "[a]", "-t", f"{total:.2f}", "-c:v", "libx264",
             "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
             "-movflags", "+faststart", str(tmp)]
    subprocess.run(args, check=True)
    tmp.rename(out)
    return out


SCREENS = HERE / "video" / "daily" / "screens"
# A screen the live capture (video/daily_screens.js) couldn't take, and that has no stored copy yet, falls back to the
# nearest of the first fixed pictures (21 Nov 2026).
SCREEN_FALLBACK = {"dashboard": "snapshot", "stock_card": "table", "crypto_card": "table", "btc_chart": "chart",
                   "calendar": "tides"}


def ensure_screens(folder: Path = SCREENS) -> list[str]:
    """Make sure every screen the page uses exists; returns the ones filled from a fallback."""
    filled = []
    for name, spare in SCREEN_FALLBACK.items():
        target, source = folder / f"{name}.jpg", folder / f"{spare}.jpg"
        if not target.exists() and source.exists():
            target.write_bytes(source.read_bytes())
            filled.append(name)
    return filled


def build(supabase, library: Path, music_dir: Path, out_dir: Path, models: Path, now: datetime | None = None,
          edition: str = "east", presenter: str | None = None, weather: str | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / "work"
    work.mkdir(exist_ok=True)
    # The video carries the date it is made on, in its edition's zone (Angus, 24 Nov 2026: a test made on Tuesday
    # afternoon was branded Wednesday). The daily run comes after the Asia & Europe edition, early morning there.
    day = briefing.local_now(briefing.EDITIONS[edition]["zone"], now)
    refresh_tide(supabase, now)
    refresh_moods(supabase)
    facts = briefing.general_facts(supabase, now)
    cond = facts.get("conditions") or {}
    if not cond.get("said"):
        raise SystemExit("No video: the sea or the Tide couldn't be read, so its words can't be checked.")
    notes = gate_notes(supabase, facts, edition, now)
    reports = app_moods(supabase)
    views = {key: mood_view(report) for key, report in reports.items()}
    views = views_at_the_videos_moves(views, facts)
    weekend = day.weekday() >= 5
    plan = sections_for(day, len(facts.get("events") or []))
    facts.setdefault("recent_events", [])
    if facts["recent_events"]:
        plan = {"since": SINCE_LEN * len(facts["recent_events"]), **plan}
    print(f"Since yesterday: {len(facts['recent_events'])} event(s) with headlines", flush=True)
    lead = with_the_videos_moves(top_story(views, weekend), facts)
    if lead and not conditions.fits(cond, f"{lead.get('title')}. {lead.get('why')}"):
        print("The story of the day's own title has seas or weather in it: told without it.")
        lead = None
    t0 = time.time()
    sections, writer = write_sections(supabase, facts, sections=plan, weekend=weekend, views=views, story=lead)
    sections = with_fear_greed(in_our_words(sections, facts, plan, views, cond), views)
    print(f"Stage: script written by {writer} in {time.time() - t0:.0f} s", flush=True)
    spec = graphics_data(facts, sections, day, views=views, story_lead=lead, reports=reports)
    spec["told_24h"] = told_24h(facts)
    if weather in WEATHER_WORDS:                       # a test at another weather (the effects, the music, the lines)
        spec["weather"] = weather
        spec["weather_icon"], spec["weather_word"] = WEATHER_WORDS[weather]
        cond = facts["conditions"] = {**cond, "weather": weather, "lines": [1, 2] if weather != "stormy" else [1]}
    who = presenter_for(day, library, presenter, facts, crew_chances(supabase))
    crew = PRESENTERS[who]
    spec["presenter"] = {"key": who, "title": crew["title"]}
    # The headline is the story of the day's, told after the Tide: so the date line says so (Angus, 24 Nov 2026).
    # Only a story's headline is promised for later: never the generic "Your Morning Outlook" (26 Nov 2026).
    date_line = f"{day.strftime('%A')}, the {_ordinal(day.day)} of {day.strftime('%B')}."
    if sections["headline"] and sections["headline"] != GENERIC_HEADLINE:
        date_line += f" {sections['headline'].rstrip('.…')}. More on that after the conditions."
    edition_name = "Weekend Outlook" if weekend else "Morning Outlook"
    close_line = f"That was your {edition_name} for {day.strftime('%A')} the {_ordinal(day.day)} of {day.strftime('%B')}."
    if brand.SHOW_IN_VIDEO:
        close_line = close_line[:-1] + f", brought to you by {SPOKEN_NAME}. {CTA_SPOKEN}"
    texts = {"date": date_line, "sea": conditions.sea_words(cond, weekend), **{k: (sections[k]["text"] if isinstance(sections[k], dict) else sections[k]) for k in plan},
             "close": close_line,
             **({"intro": f"{SPOKEN_NAME}. AI-powered market navigation."} if brand.SHOW_IN_VIDEO else {})}
    narr = {}
    for kind, text in texts.items():
        path = work / f"narr_{kind}.wav"
        # The closing lines are Emma's, the voice of the app's daily briefing and the training videos (24 Nov 2026).
        voice, speed, pitch, gain = ((CLOSE_VOICE, CLOSE_SPEED, 0, 1.0) if kind == "close"
                                     else (crew["voice"], crew["speed"], crew.get("pitch", 0), crew.get("gain", 1.0)))
        narr[kind] = {"file": str(path), "seconds": speak(text, path, models, voice, speed, pitch, gain), "text": text}
    print(f"Stage: narration spoken in {time.time() - t0:.0f} s from the start", flush=True)
    rng = random.Random(day.date().isoformat())
    caps = {}
    for kind, clip in captain_clips(spec["weather"], rng, weekend, who, cond):
        clip = pick_look(library, clip, rng)
        caps[kind] = {"file": clip, "seconds": speech_seconds(library / clip)}
        # "Heavy weather across the markets" is only true of both: with one market stormy the line stops after "Storm warning"
        if "_weather_stormy_1_" in clip and not cond.get("whole", True) and who in ("cap", "mate", "nav", "deck"):
            caps[kind]["seconds"] = first_sentence_seconds(library / clip) or caps[kind]["seconds"]
    tag = f"ratd_tag_{rng.choice((1, 2))}_1.mp4"
    if who == "rat" and rng.random() < RAT_TAG_CHANCE and (library / tag).exists():
        caps["tag"] = {"file": tag, "seconds": speech_seconds(library / tag)}
    reveal_roll = random.Random(f"reveal-{day.date().isoformat()}").random()
    if who == "cook" and reveal_roll < COOK_REVEAL_CHANCE and (library / COOK_REVEAL).exists():
        caps["reveal"] = {"file": COOK_REVEAL, "seconds": duration(library / COOK_REVEAL)}
    blooper = blooper_for(day, who, library, narr, spec["weather"])
    if blooper:
        caps["blooper"] = {"file": blooper["file"], "seconds": duration(library / blooper["file"]),
                           "after": blooper["after"], "title": "Blooper",
                           "caption": BLOOPERS[blooper["file"]]["caption"]}
    guest = guest_for(day, facts, library)
    if guest:
        for kind, line in (("welcome", "welcome"), ("signoff", "signoff")):
            clip = pick_look(library, f"{guest}_{line}_1_1.mp4", rng)
            caps[kind] = {"file": clip, "seconds": speech_seconds(library / clip), "title": GUESTS[guest]}
        spec["guest"] = {"key": guest, "title": GUESTS[guest]}
    if weather not in WEATHER_WORDS:                    # the check (29 Dec 2026): a second sea, or a clip that doesn't fit, stops it
        shown = [spec["weather_word"], spec["tide"]["sea_shown"]]
        off = conditions.clashes(cond, {**{k: v for k, v in texts.items() if k not in ("close", "intro")},
                                        "headline": sections["headline"]}, shown, [c["file"] for c in caps.values()])
        if off:
            raise SystemExit("No video: its words disagree with the app's conditions. " + "; ".join(off))
        print("Conditions check: every spoken word, screen and crew clip agrees: " + conditions.screen_words(cond), flush=True)
    segs = timeline(caps, narr)
    for seg in segs:                                    # everything starts after the cover card
        seg["start"] = round(seg["start"] + COVER_SECONDS, 3)
        seg["end"] = round(seg["end"] + COVER_SECONDS, 3)
    filled = ensure_screens()
    if filled:
        print(f"App screens from the first fixed pictures: {', '.join(filled)}")
    music = music_dir / MUSIC.get(spec["weather"], "3-Changeable.mp3")
    t1 = time.time()
    look = spec["weather"]                              # the scenes show the weather the words say, never a step lighter
    spec["thunder"] = weather_fx.dress(segs, library, look, work)
    welcome = next((s for s in segs if s.get("who") == "cap" and s.get("kind") == "welcome"), {})
    spec["cover"] = cover_spec(library, caps, spec, work, welcome.get("src"))
    if weather_fx.wants(look):
        print(f"Stage: {look} weather on the clips in "
              f"{time.time() - t1:.0f} s", flush=True)
    made = {}
    for layout in LAYOUTS:
        made[layout] = str(render_layout(layout, {"data": spec}, segs, library, music, work,
                                         out_dir / f"forecast_{day.date().isoformat()}_{layout}.mp4"))
        print(f"Stage: {layout} rendered, {time.time() - t0:.0f} s from the start", flush=True)
    (out_dir / "script.json").write_text(json.dumps({"writer": writer, "texts": texts, "segments": segs, "spec": spec},
                                                    ensure_ascii=False, indent=1, default=str))
    print(f"Daily video made: {segs[-1]['end']:.0f} s, presented by {crew['title']}, script by {writer}, "
          f"weather {spec['weather']}")
    return {"files": made, "day": day.date().isoformat(), "seconds": round(segs[-1]["end"], 1),
            "presenter": (spec.get("guest") or {}).get("title") or crew["title"], "weather": spec["weather"],
            "notes": notes, "crypto_24h": told_24h(facts)}


def told_24h(facts: dict) -> dict:
    """What the video told of each coin's last 24 hours, and to when: {name: [change %, time or None]}. Kept with
    the video so the daily check can hold it against the market (admin_watch.video_line; 27 Dec 2026)."""
    return {c["name"]: [c.get("change_1d"), c.get("as_of")] for c in facts.get("cryptos") or []}


def gate_notes(db, facts: dict, edition: str, now: datetime) -> list[str]:
    """🚦 The freshness gate for the video (freshness.py): what isn't this morning's, and any market mood that differs
    from what this edition's Morning Outlook told (they should match: the video reuses the Outlook's sentiment)."""
    import freshness
    import run_briefings

    notes = freshness.problems(db, facts, now)
    try:
        _at, eid = briefing.edition_slot(edition, now)
        told = (run_briefings._meta(db, briefing.GENERAL).get(eid) or {}).get("scores") or {}
        for m in facts.get("markets") or []:
            # Keyed by market (10 Dec 2026: both were keyed by a missing "name", so the note said "None sentiment" and
            # compared each market with whichever was stored last).
            market = str(m.get("market") or m.get("name"))
            was, now_ = told.get(market), m.get("score_0_to_100")
            if was is not None and now_ is not None and abs(float(was) - float(now_)) >= 3:
                notes.append(f"{market.capitalize()} sentiment differs from the Outlook's ({now_:.0f} against {was:.0f} of 100)")
    except Exception as exc:
        notes.append(f"Couldn't compare with the Outlook ({type(exc).__name__})")
    if notes:
        print("Freshness gate (video): " + "; ".join(notes))
    return notes


def ready_to_post(db, made: dict) -> None:
    """📧 The morning check (backend audit, 2 Dec 2026): tell the owner the video is ready and posts at the posting
    hour unless held (Admin → Bulletins → Today's video), with anything the freshness gate found."""
    import freshness
    import social_post

    day, notes = made["day"], made.get("notes") or []
    lines = [f"Today's video ({made.get('presenter')}, {made.get('weather')} weather, {made.get('seconds'):.0f} s) "
             f"is in the app and posts to the social channels at {social_post.POST_AT_HOUR:02d}:00 Bangkok time.",
             "Watch it, and press Hold if anything looks wrong."]
    if notes:
        lines += ["The freshness check found this after refreshing:", *[f"• {n}" for n in notes]]
    freshness.tell(("Check today's video: " if notes else "Today's video is ready: ") + day, lines,
                   button=("Watch it, or hold the post", "https://app.marketnavi.ai/#admin/bulletins"),
                   tone="down" if notes else "info")
    try:
        ids = [r["user_id"] for r in (db.table("profiles").select("user_id").eq("role", "admin").execute().data or [])]
        for uid in ids:
            db.table("user_notifications").insert({"user_id": uid, "alert_type": "bulletin", "asset_name": "", "asset_symbol": "bulletin",
                                                   "message": f"Today's video is ready and posts at "
                                                              f"{social_post.POST_AT_HOUR:02d}:00. Watch it, or hold the post."}).execute()
    except Exception as exc:
        print(f"Admin notice not written: {type(exc).__name__}")


# ---------------------------------------------------------------------------------------------- in the app
# 🎬 Published to the public "briefings" bucket (21 Nov 2026): video/<day>_<land|port>.mp4, a poster picture each, and
# video/videos.json {day: {made_at, seconds, presenter, weather}}. A week is kept, like the briefings. The app plays
# the newest once a day when a member opens it (Settings can switch that off), and keeps a box to watch it again.
VIDEO_FOLDER = "video"
KEEP_VIDEOS = 7


def videos_meta(db) -> dict:
    try:
        return json.loads(db.storage.from_(briefing.BUCKET).download(f"{VIDEO_FOLDER}/videos.json"))
    except Exception:
        return {}


def video_due(db, now: datetime | None = None) -> str:
    """The day of today's video when it should be made now ("" when not): the Asia & Europe edition of the Morning
    forecast is made for that day and its video isn't yet."""
    import run_briefings
    now = now or datetime.now(timezone.utc)
    _at, eid = briefing.edition_slot("east", now)
    if eid not in run_briefings._meta(db, briefing.GENERAL):
        return ""
    return "" if eid[:10] in videos_meta(db) else eid[:10]


def compress(src: Path, dst: Path, layout: str) -> Path:
    """A phone-friendly copy (720p, about 5 to 8 MB for 90 seconds) and its poster picture."""
    size = "1280:720" if layout == "land" else "720:1280"
    tmp = dst.with_name(dst.stem + ".part.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", f"scale={size}", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "27", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k",
                    "-movflags", "+faststart", str(tmp)], check=True)
    tmp.rename(dst)
    # The poster is the cover card (the app's video box, the pack page's "Save the cover", every platform's thumbnail).
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(COVER_SECONDS * 0.4), "-i", str(src), "-frames:v", "1",
                    "-vf", f"scale={size}", "-q:v", "3", str(dst.with_suffix(".jpg"))], check=True)
    return dst


def publish(db, made: dict, work: Path) -> None:
    import run_briefings
    day = made["day"]
    out = os.getenv("GITHUB_OUTPUT")                  # the social step posts exactly this day (not a cached "newest")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"day={day}\n")
    for layout, path in made["files"].items():
        small = compress(Path(path), work / f"{day}_{layout}.mp4", layout)
        run_briefings._upload(db, f"{VIDEO_FOLDER}/{day}_{layout}.mp4", small.read_bytes(), "video/mp4")
        run_briefings._upload(db, f"{VIDEO_FOLDER}/{day}_{layout}.jpg", small.with_suffix(".jpg").read_bytes(),
                              "image/jpeg")
        print(f"Published {layout}: {small.stat().st_size / 1e6:.1f} MB")
    script = work / "script.json"
    if script.exists():                                  # "Read it" in the app: what the presenter and narrator say
        texts = json.loads(script.read_text()).get("texts") or {}
        run_briefings._upload(db, f"{VIDEO_FOLDER}/{day}.txt",
                              "\n\n".join(str(v) for v in texts.values() if v).encode(), "text/plain")
    meta = videos_meta(db)
    meta[day] = {"made_at": datetime.now(timezone.utc).isoformat(), "seconds": made["seconds"],
                 "presenter": made["presenter"], "weather": made["weather"], "crypto_24h": made.get("crypto_24h") or {}}
    keep = sorted(meta, reverse=True)[:KEEP_VIDEOS]
    old = [d for d in meta if d not in keep]
    meta = {d: meta[d] for d in keep}
    run_briefings._upload(db, f"{VIDEO_FOLDER}/videos.json", json.dumps(meta).encode(), "application/json")
    if old:
        try:
            db.storage.from_(briefing.BUCKET).remove([f"{VIDEO_FOLDER}/{d}_{lay}.{x}" for d in old
                                                     for lay in LAYOUTS for x in ("mp4", "jpg")]
                                                    + [f"{VIDEO_FOLDER}/{d}.txt" for d in old])
        except Exception as exc:
            print(f"Old videos not removed: {type(exc).__name__}")


def main() -> int:
    import run_briefings

    a = sys.argv
    get = lambda flag, default=None: a[a.index(flag) + 1] if flag in a else default     # noqa: E731
    db, _url = run_briefings._client()
    if "--check" in a:                              # alerts.yml: start the video job when today's is due
        print(video_due(db) or "0")
        return 0
    if "--tide-only" in a:                          # before the app screens, so they show the same Tide (25 Nov 2026)
        refresh_tide(db)
        return 0
    if "--publish-from" in a:                       # publish a reviewed test exactly as it is (24 Nov 2026)
        src = Path(get("--publish-from"))
        script = json.loads((src / "script.json").read_text())
        files = {layout: str(next(src.glob(f"forecast_*_{layout}.mp4"))) for layout in LAYOUTS}
        day = Path(files["land"]).name.split("_")[1]
        spec = script.get("spec") or {}
        made = {"files": files, "day": day, "seconds": round(script["segments"][-1]["end"], 1),
                "presenter": ((spec.get("guest") or {}).get("title") or (spec.get("presenter") or {}).get("title")
                              or "The Captain"), "weather": spec.get("weather"), "crypto_24h": spec.get("told_24h") or {}}
        publish(db, made, src)
        return 0
    out = Path(get("--out", "out/daily_video"))
    made = build(db, Path(get("--library")), Path(get("--music")), out,
                 Path(get("--models", "out/video/voice_model")), edition=get("--edition", "east"),
                 presenter=get("--presenter") or None, weather=get("--weather") or None)
    if "--publish" in a:
        publish(db, made, out)
        ready_to_post(db, made)
    return 0


if __name__ == "__main__":
    sys.exit(main())
