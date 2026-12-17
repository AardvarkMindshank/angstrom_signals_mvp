"""📢 The breaking-news special (30 Nov 2026): a short video for a published bulletin, presented by one double act.

How it runs (about 45 to 60 seconds, 16:9 and 9:16):
1. a cover card (BREAKING NEWS, the headline, the pair's faces);
2. one of the pair's pre-recorded openings, in a framed box (the crew library: only the speaker's mouth moves);
3. the story over graphics drawn from it: the headline, the outlets' own headlines scrolling, the price around the
   moment the news broke, and MarketNavi's readings now. One of the pair narrates and the other chips in with a short
   question or comment; only their voices are heard here, with a round picture of whoever is speaking and their words;
4. one of the pair's pre-recorded endings, then the closing card (logo and the beta line), over the specials' music.

Only the two characters of the pair are seen or heard, from start to finish (Angus, 30 Nov 2026). The narrator
alternates between them. The words in the middle are written by the low-cost AI from the bulletin alone: what
happened, who reported it, the move and the readings; described, never advice, and every number must be one the
bulletin gives (as the daily video's script). When the AI is unavailable or its words fail a check, a plain script
from the bulletin is used.

    python special_video.py --library lib --music music/breaking_news.mp3 --out out/special --sample
    python special_video.py ... --bulletin <id>

Prints counts and timings only.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import breaking_news

HERE = Path(__file__).resolve().parent
PAGE = HERE / "video" / "special" / "special.html"
RENDER = HERE / "video" / "daily" / "render.js"
FPS = 30
LAYOUTS = {"land": {"size": (1920, 1080), "box": (264, 140, 1392, 752)},
           "port": {"size": (1080, 1920), "box": (30, 560, 1020, 551)}}
COVER = 1.4                      # the cover card, before the opening
LINE_GAP = 0.35                  # between lines in the middle
SCENE_GAP = 0.3                  # extra, when the picture changes
OUTRO_HOLD = 1.2                 # the closing card stays this long after Emma's last word
CTA = "Join the beta at marketnavi.ai"
# Emma closes over the last card (Angus, 30 Nov 2026): the voice of the app's briefings and the daily video's close.
CLOSE_LINE = ("That was breaking news, brought to you by the crew at Market Navi: AI-powered market navigation. "
              "Join the beta at Market Navi dot A-I.")
SPOKEN_NAME = "Market Navi"

# The double acts. Each has a library of openings and endings (avatar lab, video/special/build_pair_library.py):
# <pair>/<clip>.mp4, <pair>/face_<who>.png and <pair>/clips.json with each clip's lines and timings.
CREW = {
    "cap": {"name": "The Captain", "voice": "bm_george", "speed": 1.1, "gain": 1.0,
            "is": "the ship's captain: warm, steady and clear, proud of his ship and his crew, explains things simply "
                  "with the odd sailing word, and is endlessly (fondly) exasperated by his crew"},
    "cat": {"name": "The Ship's Cat", "voice": "af_nicole", "speed": 1.25, "gain": 1.10,     # 10% louder (Angus, 30 Nov)
            "is": "the ship's cat (she): dry, deadpan and sceptical, a little vain, quietly convinced she really runs "
                  "the ship; obsessed with naps, biscuits and sunny spots on deck; loves teasing the captain"},
    "nav": {"name": "The Navigator", "voice": "af_sarah", "speed": 1.08,
            "is": "the navigator (she): cool, precise and quietly superior about charts and data; never flustered; "
                  "lets the facts speak and enjoys being proved right"},
    "deck": {"name": "The Deckhand", "voice": "bm_lewis", "speed": 1.08,
             "is": "the young deckhand: eager, quick and cheerful, a bit cheeky, always on the go"},
    "cook": {"name": "The Ship's Cook", "voice": "im_nicola", "speed": 1.05, "pitch": -3,
             "is": "the ship's cook: a grumpy, theatrical Italian who never leaves his galley; judges everything by "
                   "food, his sauce and his lasagne; secretly soft-hearted"},
}
# The double acts and who tells the story (Angus, 30 Nov 2026: a pair picked at random for each special). In the
# galley the Deckhand always tells it; the Cook only grumbles from the stove.
PAIRS = {"bridge": ("cap", "cat"), "chartroom": ("cap", "nav"), "galley": ("deck", "cook")}
NARRATORS = {"bridge": ("cap", "cat"), "chartroom": ("cap", "nav"), "galley": ("deck",)}
READY = {"bridge", "chartroom", "galley"}      # pairs in the random draw


def pick_pair(library: Path, seed: str, forced: str | None = None, narrator: str | None = None) -> tuple[str, str]:
    """(pair, narrator): a forced pair, or one at random among those whose clips are in the library; the narrator
    at random among the pair's storytellers (or the one asked for, when they're in the pair)."""
    have = [p for p in PAIRS if p in READY and (library / p / "clips.json").exists()] or ["bridge"]
    rng = random.Random(hashlib.sha256(seed.encode()).hexdigest())
    pair = forced if forced in have else rng.choice(have)
    tellers = NARRATORS[pair]
    return pair, (narrator if narrator in PAIRS[pair] else rng.choice(tellers))

SCRIPT = """You write the middle of a short breaking-news video for MarketNavi, an app that reads crypto and US stock
markets. Two characters present it as a double act: {narrator_is} tells the story; {other_is} interjects.
- The narrator tells the news in a few solid passages of two or three sentences each (not one-liners).
- The other interjects at most {max_jokes} times, between passages, never first. Each interjection is ONE sharp line:
  dry wit, understatement, a clever twist or a quick comeback, the kind a sharp comedy writer would keep. No forced
  puns, no cute or silly lines, no sailing cliches ("smooth sailing", "steady as she goes"), and never a joke that
  just repeats a number. The narrator may answer back once, briefly.
- In all about 130 to 180 words.
- Cover: the news in plain words; who reported it and when; the move in prices, if given; what MarketNavi's readings
  show now, if given.
- Use only the facts given. Every number must be one of the numbers given. The viewer sees them on screen while you
  speak, so say each as given, or rounded with a word that says so ("almost 1 percent" for 0.8), never a different
  number on its own.
- Numbers in the headline and "What happened" were true when the reports came out: say them that way ("when the
  reports came out, the S&P 500 was down 2.5 percent"), so they aren't mistaken for the move on the chart now.
- Describe; never say or hint what anyone should buy, sell or do, and never predict prices.
- The jokes are about the two of them and life on the ship, never about people hurt by the news.
  Say "Market Navi" for MarketNavi.
- Each line names the picture shown while it is spoken: "headline", "sources", "chart" or "readings"{no_chart}{no_readings}.
Reply with JSON only: {{"lines": [{{"who": "{narrator}"|"{other}", "text": "...", "scene": "headline"|"sources"|"chart"|"readings"}}]}}"""
MAX_JOKES = 4                    # the other's interjections, at most (Angus, 30 Nov 2026: fewer, sharper)


def _run(args, **kw):
    return subprocess.run(args, check=True, **kw)


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


# --------------------------------------------------------------------------------------------------------- the facts

def _when(text) -> datetime | None:
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        try:
            from email.utils import parsedate_to_datetime
            return parsedate_to_datetime(str(text))
        except (TypeError, ValueError):
            return None


def broke_at(bulletin: dict) -> datetime | None:
    """When the news broke: the earliest of its sources' times."""
    times = [t for t in (_when(s.get("published")) for s in bulletin.get("sources") or []) if t]
    return min(times).astimezone(timezone.utc) if times else None


def hourly_btc(get=None) -> list[tuple[float, float]]:
    """Bitcoin's hourly closes (Coinbase), [(unix time, price)] oldest first, about the last 2 days."""
    import requests
    get = get or requests.get
    try:
        rows = get("https://api.exchange.coinbase.com/products/BTC-USD/candles", params={"granularity": 3600},
                   timeout=20, headers={"User-Agent": "MarketNavi"}).json()
        return [(float(r[0]), float(r[4])) for r in sorted(rows, key=lambda r: r[0])][-48:]
    except Exception:
        return []


def hourly_spy(get=None) -> list[tuple[float, float]]:
    """The S&P 500 fund's (SPY) hourly closes over the last 5 trading days, [(unix time, price)]."""
    import requests
    get = get or requests.get
    try:
        r = get("https://query1.finance.yahoo.com/v8/finance/chart/SPY", params={"range": "5d", "interval": "60m"},
                timeout=20, headers={"User-Agent": "Mozilla/5.0"}).json()["chart"]["result"][0]
        return [(float(t), float(c)) for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c]
    except Exception:
        return []


def chart_for(label: str, rows: list[tuple[float, float]], broke: datetime | None) -> dict | None:
    """A chart panel: the prices, where the news broke, and the change since then (or over the span)."""
    if len(rows) < 6:
        return None
    times, prices = [r[0] for r in rows], [r[1] for r in rows]
    idx = None
    if broke and times[0] <= broke.timestamp() <= times[-1] + 3600:
        idx = min(range(len(times)), key=lambda i: abs(times[i] - broke.timestamp()))
    base = prices[idx] if idx is not None else prices[0]
    change = round((prices[-1] / base - 1) * 100, 1) if base else None
    hours = round((times[-1] - times[0]) / 3600)
    span = ("Since the news broke" if idx is not None else f"Over the last {hours} hours") + ", hourly"
    return {"label": label, "points": [round(p, 2) for p in prices], "news_index": idx, "change": change, "span": span}


def moods(db) -> list[dict]:
    import sentiment_series
    out = []
    try:
        rows = db.table("market_mood").select("market_key,sentiment_score").in_("market_key", ["crypto", "stock"]).execute().data or []
    except Exception:
        rows = []
    for key, label in (("crypto", "Crypto market news sentiment"), ("stock", "Stock market news sentiment")):
        r = next((x for x in rows if x.get("market_key") == key), None)
        v = sentiment_series.shown((r or {}).get("sentiment_score"))
        if v is not None:
            out.append({"key": key, "label": label, "value": round(v), "words": "From −100 to +100"})
    return out


def story_facts(bulletin: dict, db=None, get=None) -> dict:
    broke = broke_at(bulletin)
    market = bulletin.get("market") or "both"
    charts = []
    if market in ("crypto", "both"):
        charts.append(chart_for("Bitcoin", hourly_btc(get), broke))
    if market in ("stock", "both"):
        charts.append(chart_for("S&P 500 (SPY)", hourly_spy(get), broke))
    charts = [c for c in charts if c]
    mood_list = moods(db) if db is not None else []
    outlets = []
    for s in sorted(bulletin.get("sources") or [], key=lambda s: breaking_news.outlet_rank(s.get("source"))):
        name = str(s.get("source") or "").strip()
        if name and name.lower() not in {o.lower() for o in outlets}:
            outlets.append(name)
    when = (broke or datetime.now(timezone.utc)).strftime("%-d %b %Y · %H:%M UTC")
    return {
        "title": bulletin["title"], "summary": bulletin.get("summary") or "",
        # One source for each number, the one on screen (11 Dec 2026, Angus: what's said differed from what's shown,
        # crypto sentiment -22 on screen and -21 in the bulletin's words, written 15 minutes earlier). The readings
        # and the move written with the bulletin are used only when there is nothing fresher to show.
        "readings": "" if mood_list else (bulletin.get("readings") or ""),
        "move": "" if (charts or market == "stock") else (bulletin.get("move") or ""),
        "market": market,
        "market_words": {"crypto": "Crypto markets", "stock": "US stock markets"}.get(market, "Crypto and stock markets"),
        "when": when, "outlets": outlets,
        # How many carried it in all: the story's count when the bulletin has it, else the outlets listed. One number
        # for the screen and the words (11 Dec 2026: "and 3 more" on screen, "and 22 other sources" said).
        "outlets_total": max(len(outlets), int(((bulletin.get("sources") or [{}])[0] or {}).get("outlets") or 0)),
        "majors": [o for o in outlets if breaking_news.is_major(o)],
        "sources": [{"source": s.get("source"), "title": s.get("title")} for s in (bulletin.get("sources") or [])[:6]],
        "charts": charts, "moods": mood_list,
    }


# --------------------------------------------------------------------------------------------------------- the words

def _clean(text: str) -> str:
    text = re.sub(r"\b(news)?papers\b", "outlets", str(text or ""), flags=re.IGNORECASE)   # Angus: "outlets", never "papers"
    return re.sub(r"\s+", " ", text.replace("MarketNavi", SPOKEN_NAME)).strip()


def facts_text(f: dict) -> str:
    bits = [f"Headline: {f['title']}", f"What happened: {f['summary']}",
            f"Reported by: {', '.join(f['outlets'][:3]) or 'several outlets'} and {max(f['outlets_total'] - 3, 0)} more, "
            f"{f['outlets_total']} outlets in all (say it this way: the first three by name and how many more"
            + (f"; {', '.join(f['majors'])} {'is a' if len(f['majors']) == 1 else 'are'} major outlet{'s' if len(f['majors']) > 1 else ''}, "
               "the rest mostly regional outlets: lead with the major ones; call them outlets, never papers" if f["majors"] else "") + ")",
            f"When: {f['when']}"]
    for c in f["charts"]:
        if c.get("change") is not None:
            bits.append(f"{c['label']}: {c['change']:+.1f}% {c['span'].split(',')[0].lower()}")
    if f["move"]:
        bits.append(f"Bitcoin's move: {f['move']}")
    for m in f["moods"]:
        bits.append(f"{m['label']} now: {m['value']:+d} (on a scale of -100 to +100)")
    if f["readings"]:
        bits.append(f"MarketNavi's readings: {f['readings']}")
    return "\n".join(bits)


def template_lines(f: dict, narrator: str, other: str) -> list[dict]:
    """A plain script from the bulletin, when the AI is unavailable or its words fail a check."""
    quips = {"cat": ("And who says so?", "And our readings?", "Noted. I'll keep one eye open."),
             "cap": ("Who's reporting it?", "And what do our readings show?", "Noted. We'll keep watch."),
             "nav": ("Sources, please.", "And the readings?", "Logged. I'll keep an eye on the chart."),
             "cook": ("Who says so?", "And your fancy readings?", "Fine. Now, who wants pasta?")}[other]
    lines = [{"who": narrator, "text": f"Here's the news. {f['title'].rstrip('.')}.", "scene": "headline"}]
    lines += [{"who": narrator, "text": x, "scene": "headline"}
              for x in re.split(r"(?<=[.!?])\s+", f["summary"].strip()) if x][:3]
    lines += [
             {"who": other, "text": quips[0], "scene": "sources"},
             {"who": narrator, "text": f"It was reported by {', '.join(f['outlets'][:3])}"
                                       + (f" and {f['outlets_total'] - 3} more." if f["outlets_total"] > 3 else "."),
              "scene": "sources"}]
    c = next((c for c in f["charts"] if c.get("change") is not None), None)
    if c:
        lines.append({"who": narrator, "text": f"{c['label'].split(' (')[0]} is {'up' if c['change'] >= 0 else 'down'} "
                                               f"{abs(c['change']):.1f} percent {c['span'].split(',')[0].lower()}.",
                      "scene": "chart"})
    if f["moods"] or f["readings"]:
        lines.append({"who": other, "text": quips[1], "scene": "readings"})
        lines.append({"who": narrator, "text": f["readings"] or "; ".join(
            f"{m['label']} is {m['value']:+d}" for m in f["moods"]) + ".", "scene": "readings"})
    lines.append({"who": other, "text": quips[2], "scene": lines[-1]["scene"]})
    return lines


def check_lines(lines, f: dict, narrator: str, other: str) -> str | None:
    """Why the AI's lines can't be used, or None."""
    import breaking_news
    import daily_video
    if not isinstance(lines, list) or not 4 <= len(lines) <= 14:
        return "wrong number of lines"
    if any(not isinstance(x, dict) or x.get("who") not in (narrator, other) or not str(x.get("text") or "").strip()
           for x in lines):
        return "a line without a speaker or words"
    if lines[0]["who"] != narrator:
        return "the narrator doesn't start"
    if sum(1 for x in lines if x["who"] == other) > MAX_JOKES:
        return f"more than {MAX_JOKES} interjections"
    words = sum(len(str(x["text"]).split()) for x in lines)
    if not 70 <= words <= 240:
        return f"{words} words"
    text = " ".join(str(x["text"]) for x in lines)
    known = daily_video.known_numbers(f["title"], f["summary"], f["readings"], f["move"],
                                      [c.get("change") for c in f["charts"]], [m["value"] for m in f["moods"]],
                                      f["outlets_total"], max(f["outlets_total"] - 3, 0), 100, 500)
    bad = daily_video.unknown_numbers(daily_video.digits_for_words(text), known, exact=True)
    return f"numbers not in the facts: {bad[:4]}" if bad else None


REJECTED: list = []           # the AI's unusable tries, kept in script.json for review (news words only)


def write_lines(f: dict, narrator: str, other: str, chat=None) -> tuple[list[dict], str]:
    """[{who, text, scene}] and where they came from ("ai" or why the plain script was used)."""
    import breaking_news
    chat = chat or breaking_news.default_chat()
    why = "no AI available"
    if chat is not None:
        system = SCRIPT.format(narrator_is=f'"{narrator}" ({CREW[narrator]["is"]})',
                               other_is=f'"{other}" ({CREW[other]["is"]})', max_jokes=MAX_JOKES,
                               narrator=narrator, other=other,
                               no_chart="" if f["charts"] else ' (no "chart": there is no price chart)',
                               no_readings="" if (f["moods"] or f["readings"]) else ' (no "readings": none are given)')
        ask = facts_text(f)
        for attempt in range(2):
            try:
                out = breaking_news._json(chat(system, ask, 1500)) or {}
                lines = out.get("lines") if isinstance(out, dict) else None
                why = check_lines(lines, f, narrator, other)
                if why is not None:
                    REJECTED.append({"why": why, "lines": lines})
                if why is None:
                    return [{"who": x["who"], "text": _clean(x["text"]), "scene": x.get("scene")} for x in lines], "ai"
                ask = facts_text(f) + f"\n\n(The last try couldn't be used: {why}. Please fix that.)"
            except Exception as exc:
                why = f"AI failed ({type(exc).__name__})"
    return [{**x, "text": _clean(x["text"])} for x in template_lines(f, narrator, other)], why


def fix_scenes(lines: list[dict], f: dict) -> None:
    """Each line's picture: one that exists, the headline first."""
    have = {"headline", "sources"} | ({"chart"} if f["charts"] else set()) | ({"readings"} if (f["moods"] or f["readings"]) else set())
    for i, x in enumerate(lines):
        s = x.get("scene")
        x["scene"] = "headline" if i == 0 else (s if s in have else ("sources" if i < len(lines) / 2 else
                                                                     ("readings" if "readings" in have else "sources")))


# ------------------------------------------------------------------------------------------------------ the making

def speak(text: str, path: Path, models: Path, who: str) -> float:
    import daily_video
    c = CREW[who]
    return daily_video.speak(text, path, models, voice=c["voice"], speed=c["speed"], pitch=c.get("pitch", 0),
                             gain=c.get("gain", 1.0))


def pick_clips(pair: str, library: Path, key: str) -> tuple[str, str]:
    info = json.loads((library / pair / "clips.json").read_text())
    rng = random.Random(hashlib.sha256(key.encode()).hexdigest())
    opens = sorted(k for k in info if k.startswith("open"))
    ends = sorted(k for k in info if k.startswith("end"))
    return rng.choice(opens), rng.choice(ends)


def pieces(lines: list[dict]) -> list[dict]:
    """Each passage spoken a sentence or two at a time, so the words on screen stay short; "cont" marks a piece that
    carries on the same speaker's passage (a shorter pause before it)."""
    out = []
    for x in lines:
        parts, cur = [], ""
        for sent in re.split(r"(?<=[.!?])\s+", x["text"].strip()):
            if cur and len(cur) + len(sent) > 120:
                parts.append(cur)
                cur = sent
            else:
                cur = f"{cur} {sent}".strip()
        if cur:
            parts.append(cur)
        out += [{**x, "text": p, "cont": k > 0} for k, p in enumerate(parts)]
    return out


def on_screen(text: str) -> str:
    """The words as shown: numbers the AI spelt out for the voice back in digits ("minus 16", "4.7 percent")."""
    import daily_video
    # The check's word-to-digit swap drops "billion" after digits (30 Nov 2026: "350 billion dollars" showed as "350
    # dollars"), so scales are kept aside first, and big numbers written out in words are shown with their scale.
    kept = []
    text = re.sub(r"(\d[\d,]*(?:\.\d+)?)\s+(thousand|million|billion|trillion)\b",
                  lambda m: kept.append(m.group(0)) or f"@@{len(kept) - 1}@@", text, flags=re.I)
    t = daily_video.digits_for_words(text)

    def scaled(m):
        v = float(m.group(0))
        for size, word in ((1e12, "trillion"), (1e9, "billion"), (1e6, "million")):
            if v >= size:
                return f"{v / size:g} {word}"
        return m.group(0)
    t = re.sub(r"(?<![\d.,])\d{7,}(?![\d.,])", scaled, t)
    t = re.sub(r"@@(\d+)@@", lambda m: kept[int(m.group(1))], t)
    t = re.sub(r"\b(\d[\d,]*(?:\.\d+)?(?: (?:thousand|million|billion|trillion))?) (?:US )?dollars\b", r"$\1", t)
    t = re.sub(r"\bminus (\d)", r"−\1", t)
    t = re.sub(r"\bplus (\d)", r"+\1", t)
    t = t.replace("Market Navi", "MarketNavi").replace("S and P", "S&P")      # spelt for the voice, not the eye
    return re.sub(r"(\d) percent\b", r"\1%", t)


def timeline(f: dict, lines: list[dict], voices: list[Path], pair: str, library: Path, opening: str, ending: str,
             close_audio: Path | None = None) -> dict:
    import daily_video
    info = json.loads((library / pair / "clips.json").read_text())
    t = COVER
    clips, caps, scenes, spoken = [], [], [], []
    o = duration(library / pair / f"{opening}.mp4")
    clips.append({"clip": opening, "start": t, "end": t + o})
    caps += [{"who": x["who"], "text": x["text"], "start": t + x["start"], "end": t + x["end"]} for x in info[opening]["lines"]]
    t += o + 0.5
    last_scene = None
    for x, v in zip(lines, voices):
        if last_scene and x["scene"] != last_scene:
            t += SCENE_GAP
        if x.get("cont"):
            t -= LINE_GAP - 0.15                  # the same passage carries on
        d = daily_video.speech_seconds(v)
        spoken.append({"who": x["who"], "text": on_screen(x["text"]), "start": round(t, 3), "end": round(t + d, 3),
                       "audio": str(v)})
        if scenes and scenes[-1]["kind"] == x["scene"]:
            scenes[-1]["end"] = t + d + 0.3
        else:
            if scenes:
                scenes[-1]["end"] = max(scenes[-1]["end"], t)
            scenes.append({"kind": x["scene"], "start": t - 0.15, "end": t + d + 0.3})
        last_scene = x["scene"]
        t += d + LINE_GAP
    t += 0.4
    e = duration(library / pair / f"{ending}.mp4")
    clips.append({"clip": ending, "start": t, "end": t + e})
    caps += [{"who": x["who"], "text": x["text"], "start": t + x["start"], "end": t + x["end"]} for x in info[ending]["lines"]]
    t += e
    close = {"who": "emma", "text": "", "start": round(t + 0.6, 3), "audio": str(close_audio)} if close_audio else None
    hold = (duration(close_audio) + 0.6 + OUTRO_HOLD) if close_audio else 2.8
    return {"close": close, "clips": clips, "lines": sorted(caps + spoken, key=lambda x: x["start"]), "voices": spoken,
            "scenes": scenes, "outro": round(t + 0.2, 3), "total": round(t + 0.2 + hold, 3)}


def rounded_mask(path: Path, w: int, h: int, radius: int = 30) -> None:
    from PIL import Image, ImageDraw
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    m.save(path)


def render_layout(layout: str, spec: dict, tl: dict, pair: str, library: Path, music: Path, work: Path, out: Path) -> Path:
    W, H = LAYOUTS[layout]["size"]
    bx, by, bw, bh = LAYOUTS[layout]["box"]
    total = tl["total"]
    page_spec = work / f"spec_{layout}.json"
    page_spec.write_text(json.dumps({**spec, "size": [W, H], "box": [bx, by, bw, bh]}, ensure_ascii=False))
    graphics = work / f"graphics_{layout}.mp4"
    _run(["node", str(RENDER), str(PAGE), str(page_spec), str(graphics), str(W), str(H), str(total), str(FPS)])
    mask = work / f"mask_{layout}.png"
    rounded_mask(mask, bw, bh)
    args = ["ffmpeg", "-y", "-v", "error", "-i", str(graphics), "-loop", "1", "-i", str(mask)]
    for c in tl["clips"]:
        args += ["-i", str(library / pair / f"{c['clip']}.mp4")]
    spoken = tl["voices"] + ([tl["close"]] if tl.get("close") else [])
    for v in spoken:
        args += ["-i", v["audio"]]
    args += ["-stream_loop", "-1", "-i", str(music)]
    f, nc, last = [], len(tl["clips"]), "[0:v]"
    f.append(f"[1:v]format=gray,split={nc}" + "".join(f"[m{i}]" for i in range(nc)))
    for i, c in enumerate(tl["clips"]):
        k, d = 2 + i, c["end"] - c["start"]
        f.append(f"[{k}:v]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},fps={FPS},format=rgba,"
                 f"trim=duration={d:.3f},setpts=PTS-STARTPTS[c{i}]")
        f.append(f"[m{i}]fps={FPS},trim=duration={d:.3f},setpts=PTS-STARTPTS[mm{i}];"
                 f"[c{i}][mm{i}]alphamerge,fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={max(d - 0.25, 0):.3f}:d=0.25:alpha=1,"
                 f"setpts=PTS-STARTPTS+{c['start']}/TB[ca{i}]")
        f.append(f"{last}[ca{i}]overlay={bx}:{by}:enable='between(t,{c['start']},{c['end']})':eof_action=pass[v{i}]")
        last = f"[v{i}]"
    voices = []
    for i, c in enumerate(tl["clips"]):
        f.append(f"[{2 + i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={int(c['start'] * 1000)}:all=1[ac{i}]")
        voices.append(f"[ac{i}]")
    base = 2 + nc
    for j, v in enumerate(spoken):
        f.append(f"[{base + j}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={int(v['start'] * 1000)}:all=1[an{j}]")
        voices.append(f"[an{j}]")
    f.append("".join(voices) + f"amix=inputs={len(voices)}:normalize=0,volume=1.6,apad=whole_dur={total}[vo]")
    f.append("[vo]asplit[vk][vm]")
    mi = base + len(spoken)
    f.append(f"[{mi}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total},asetpts=PTS-STARTPTS,volume=0.5,"
             f"afade=t=in:st=0:d=0.3,afade=t=out:st={max(total - 2.5, 0)}:d=2.5[mu]")
    f.append("[mu][vk]sidechaincompress=threshold=0.02:ratio=6:attack=30:release=500[md]")
    f.append("[md][vm]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]")
    tmp = out.with_suffix(".tmp.mp4")
    args += ["-filter_complex", ";".join(f), "-map", last, "-map", "[a]", "-t", f"{total:.2f}", "-c:v", "libx264",
             "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
             "-movflags", "+faststart", str(tmp)]
    _run(args)
    tmp.rename(out)
    _run(["ffmpeg", "-v", "error", "-y", "-ss", str(COVER * 0.5), "-i", str(out), "-frames:v", "1", "-q:v", "3",
          str(out.with_suffix(".jpg"))])
    return out


def build(bulletin: dict, library: Path, music: Path, out_dir: Path, models: Path, db=None, narrator: str | None = None,
          pair: str = "bridge", chat=None, get=None) -> dict:
    import daily_video
    out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / "work"
    work.mkdir(exist_ok=True)
    members = PAIRS[pair]
    narrator = narrator if narrator in members else members[0]
    other = next(m for m in members if m != narrator)
    f = story_facts(bulletin, db, get)
    print(f"Story facts: {f['outlets_total']} outlets, {len(f['charts'])} chart(s), {len(f['moods'])} reading(s)")
    lines, source = write_lines(f, narrator, other, chat)
    fix_scenes(lines, f)
    print(f"Script: {len(lines)} lines, {sum(len(x['text'].split()) for x in lines)} words ({source})")
    lines = pieces(lines)
    voices = []
    for i, x in enumerate(lines):
        p = work / f"line_{i:02d}.wav"
        speak(x["text"], p, models, x["who"])
        voices.append(p)
    opening, ending = pick_clips(pair, library, str(bulletin.get("story_key") or bulletin["title"]))
    import daily_video as dv
    close_audio = work / "close.wav"
    dv.speak(CLOSE_LINE, close_audio, models, voice=dv.CLOSE_VOICE, speed=dv.CLOSE_SPEED)
    tl = timeline(f, lines, voices, pair, library, opening, ending, close_audio)
    print(f"Timeline: {tl['total']:.1f} s ({opening}, {ending})")
    spec = {"story": f, "lines": tl["lines"], "scenes": tl["scenes"], "clips": [[c["start"], c["end"]] for c in tl["clips"]],
            "cover": COVER, "outro": tl["outro"], "cta": CTA, "logo": daily_video._logo_uri(),
            "pair": [{"key": m, "name": CREW[m]["name"], "face": (library / pair / f"face_{m}.png").resolve().as_uri()}
                     for m in members]}
    files = {}
    for layout in LAYOUTS:
        files[layout] = str(render_layout(layout, spec, tl, pair, library, music, work, out_dir / f"special_{layout}.mp4"))
        print(f"Made {layout}")
    (out_dir / "script.json").write_text(json.dumps({"title": f["title"], "pair": pair, "narrator": narrator,
                                                     "source": source, "lines": lines, "opening": opening,
                                                     "ending": ending, "seconds": tl["total"],
                                                     "rejected": REJECTED}, indent=1))
    return {"files": files, "seconds": tl["total"], "source": source}


def sample_bulletin(db, chat=None, hours: int = 24) -> dict | None:
    """For a test: the most important widely reported story of the last `hours`, written as a bulletin (not saved)."""
    import breaking_news as bn
    bn.FRESH_HOURS = hours
    chat = chat or bn.default_chat(db)
    stories = bn.candidates(db, datetime.now(timezone.utc))       # Ripples' widely carried stories
    if not stories or chat is None:
        return None
    rated = sorted(bn.rate(stories, chat), key=lambda r: -r[1])
    for i, score, market, _why in rated[:3]:
        row = bn.draft(db, stories[i], score, market, bn.bitcoin_move(), chat)
        if row:
            print(f"Sample story: rated {score:g}, {stories[i]['outlets']} outlets")
            return row
    return None


# ------------------------------------------------------------------------------------- automatic: make, check, post

VIDEO_FOLDER = "video"
MAKE_WITHIN_HOURS = 12           # a draft older than this gets no video


def key(bulletin_id) -> str:
    """The special's name in storage, next to the daily videos: video/special-<id>_land.mp4 and so on."""
    return f"special-{int(bulletin_id)}"


def due(db, now: datetime | None = None) -> int:
    """A draft bulletin that needs its video made (new, or its words edited and a new one asked for), or 0."""
    from datetime import timedelta
    now = now or datetime.now(timezone.utc)
    try:
        rows = db.table("bulletins").select("id,created_at,video_status,status").eq("status", "draft").gte(
            "created_at", (now - timedelta(hours=MAKE_WITHIN_HOURS)).isoformat()).order("created_at", desc=True).limit(5).execute().data or []
    except Exception:
        return 0
    for r in rows:
        if r.get("video_status") in (None, "", "remake"):
            return int(r["id"])
    return 0


def post_due(db, now: datetime | None = None, posted=None) -> int:
    """A bulletin published in the last day whose video is ready and not posted yet, or 0."""
    from datetime import timedelta
    import social_post
    now = now or datetime.now(timezone.utc)
    posted = posted or (lambda name: social_post._get(f"{VIDEO_FOLDER}/{name}.posted").status_code == 200)
    try:
        rows = db.table("bulletins").select("id,video_status,decided_at").eq("status", "published").eq(
            "video_status", "ready").gte("decided_at", (now - timedelta(hours=24)).isoformat()).limit(5).execute().data or []
    except Exception:
        return 0
    for r in rows:
        if not posted(key(r["id"])):
            return int(r["id"])
    return 0


def _set(db, bulletin_id: int, **cols) -> None:
    try:
        db.table("bulletins").update(cols).eq("id", bulletin_id).execute()
    except Exception as exc:
        print(f"Bulletin not updated ({type(exc).__name__})")


def publish_files(db, bulletin: dict, made: dict, out_dir: Path) -> dict:
    """The phone-sized copies, their posters and the details uploaded next to the daily videos; their addresses."""
    import briefing
    import daily_video
    import run_briefings
    name, links = key(bulletin["id"]), {}
    for layout, path in made["files"].items():
        small = daily_video.compress(Path(path), out_dir / f"{name}_{layout}.mp4", layout)
        run_briefings._upload(db, f"{VIDEO_FOLDER}/{name}_{layout}.mp4", small.read_bytes(), "video/mp4")
        run_briefings._upload(db, f"{VIDEO_FOLDER}/{name}_{layout}.jpg", small.with_suffix(".jpg").read_bytes(), "image/jpeg")
        links[layout] = briefing.public_url(_base_url(), f"{VIDEO_FOLDER}/{name}_{layout}.mp4")
        print(f"Published {layout}: {small.stat().st_size / 1e6:.1f} MB")
    info = {"id": bulletin["id"], "title": bulletin["title"], "summary": bulletin.get("summary") or "",
            "market": bulletin.get("market") or "both", "made_at": datetime.now(timezone.utc).isoformat(),
            "seconds": made["seconds"], "narrator": made.get("narrator")}
    run_briefings._upload(db, f"{VIDEO_FOLDER}/{name}.json", json.dumps(info).encode(), "application/json")
    links["made_at"] = info["made_at"]       # the version the posting pack's links carry (breaking_news.tell_admin)
    return links


def _base_url() -> str:
    import os
    return (os.getenv("SUPABASE_URL") or "").strip()


def main() -> int:
    a = sys.argv
    get = lambda flag, default=None: a[a.index(flag) + 1] if flag in a else default     # noqa: E731
    import run_briefings
    db, _url = run_briefings._client()
    if "--due" in a:
        print(due(db))
        return 0
    if "--post-due" in a:
        print(post_due(db))
        return 0
    if "--sample" in a:
        bulletin = sample_bulletin(db, hours=int(get("--sample-hours", "24")))
    else:
        rows = db.table("bulletins").select("*").eq("id", int(get("--bulletin"))).execute().data or []
        bulletin = rows[0] if rows else None
    if not bulletin:
        print("No story to make a special from")
        return 1
    library = Path(get("--library", "lib"))
    pair, narrator = pick_pair(library, f"{bulletin.get('story_key') or bulletin['title']}|{datetime.now(timezone.utc):%Y%m%d%H}",
                               get("--pair"), get("--narrator"))
    print(f"Pair: {pair}, told by {narrator}")
    publish = "--publish" in a and bulletin.get("id")
    if publish:
        _set(db, bulletin["id"], video_status="making")
    out = Path(get("--out", "out/special"))
    try:
        made = build(bulletin, library, Path(get("--music", "music/breaking_news.mp3")),
                     out, Path(get("--models", "out/video/voice_model")), db, narrator, pair)
        made["narrator"] = narrator
        print(f"Done: {made['seconds']:.1f} s, script from {made['source']}")
        if publish:
            links = publish_files(db, bulletin, made, out)
            _set(db, bulletin["id"], video_status="ready", video_at=datetime.now(timezone.utc).isoformat(),
                 video_seconds=round(made["seconds"], 1))
            import breaking_news
            said = breaking_news.publish(db, bulletin, links)      # publishes itself (8 Dec 2026)
            if said == "already decided":     # published on its own before the video was ready: send its pack now
                now_ = db.table("bulletins").select("status").eq("id", bulletin["id"]).limit(1).execute().data or []
                if now_ and now_[0].get("status") == "published":      # never for a withdrawn one
                    said += f"; pack email {breaking_news.tell_admin(bulletin, video=links)}"
            print(f"Bulletin: {said}")
    except Exception as exc:
        if publish:
            _set(db, bulletin["id"], video_status="failed")
            import breaking_news
            print(f"Bulletin: {breaking_news.publish(db, bulletin, None)}")
        print(f"Special failed ({type(exc).__name__}: {str(exc)[:200]})")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
