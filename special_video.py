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
                  "with the odd sailing word, and is endlessly (fondly) exasperated by the cat"},
    "cat": {"name": "The Ship's Cat", "voice": "af_nicole", "speed": 1.25, "gain": 1.05,     # 5% louder (Angus, 30 Nov)
            "is": "the ship's cat (she): dry, deadpan and sceptical, a little vain, quietly convinced she really runs "
                  "the ship; obsessed with naps, biscuits and sunny spots on deck; loves teasing the captain"},
}
PAIRS = {"bridge": ("cap", "cat")}

SCRIPT = """You write the middle of a short breaking-news video for MarketNavi, an app that reads crypto and US stock
markets. Two characters present it as a fun double act with plenty of banter: {narrator_is} tells the story;
{other_is} keeps chipping in. They tease each other, interrupt, react with mock alarm or deadpan asides, and the
narrator answers back, like two old friends on a lively morning show. Make it genuinely funny and warm.
Write {n_lines} short spoken lines in all (about 140 to 190 words): the narrator has the news; the other has four or
five short lines (quips, questions, teasing) between them, never the first line. Keep every line short and punchy.
- Line 1 (the narrator): the headline news in plain words.
- Then: who reported it and when; then the move in prices, if given; then what MarketNavi's readings show now, if given.
- Use only the facts given. Every number must be one of the numbers given (rounding is fine). No other numbers.
- Describe; never say or hint what anyone should buy, sell or do, and never predict prices.
- Plain, everyday words. The jokes are about the two of them and life on the ship, never about people hurt by the news.
  Say "Market Navi" for MarketNavi.
- Each line also names the picture shown while it is spoken: "headline", "sources", "chart" or "readings"{no_chart}{no_readings}.
Reply with JSON only: {{"lines": [{{"who": "{narrator}"|"{other}", "text": "...", "scene": "headline"|"sources"|"chart"|"readings"}}]}}"""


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
    outlets = []
    for s in bulletin.get("sources") or []:
        name = str(s.get("source") or "").strip()
        if name and name.lower() not in {o.lower() for o in outlets}:
            outlets.append(name)
    when = (broke or datetime.now(timezone.utc)).strftime("%-d %b %Y · %H:%M UTC")
    return {
        "title": bulletin["title"], "summary": bulletin.get("summary") or "", "readings": bulletin.get("readings") or "",
        "move": (bulletin.get("move") or "") if market != "stock" else "",    # Bitcoin's move: not on a stocks story
        "market": market,
        "market_words": {"crypto": "Crypto markets", "stock": "US stock markets"}.get(market, "Crypto and stock markets"),
        "when": when, "outlets": outlets,
        "sources": [{"source": s.get("source"), "title": s.get("title")} for s in (bulletin.get("sources") or [])[:6]],
        "charts": charts, "moods": moods(db) if db is not None else [],
    }


# --------------------------------------------------------------------------------------------------------- the words

def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").replace("MarketNavi", SPOKEN_NAME)).strip()


def facts_text(f: dict) -> str:
    bits = [f"Headline: {f['title']}", f"What happened: {f['summary']}",
            f"Reported by: {', '.join(f['outlets'][:6]) or 'several outlets'} ({len(f['outlets'])} outlets)",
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
             "cap": ("Who's reporting it?", "And what do our readings show?", "Steady as she goes, then.")}[other]
    lines = [{"who": narrator, "text": f"Here's the news. {f['title'].rstrip('.')}.", "scene": "headline"}]
    lines += [{"who": narrator, "text": x, "scene": "headline"}
              for x in re.split(r"(?<=[.!?])\s+", f["summary"].strip()) if x][:3]
    lines += [
             {"who": other, "text": quips[0], "scene": "sources"},
             {"who": narrator, "text": f"It was reported by {', '.join(f['outlets'][:3])}"
                                       + (f" and {len(f['outlets']) - 3} more." if len(f["outlets"]) > 3 else "."),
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
    if not isinstance(lines, list) or not 5 <= len(lines) <= 15:
        return "wrong number of lines"
    if any(not isinstance(x, dict) or x.get("who") not in (narrator, other) or not str(x.get("text") or "").strip()
           for x in lines):
        return "a line without a speaker or words"
    if lines[0]["who"] != narrator:
        return "the narrator doesn't start"
    words = sum(len(str(x["text"]).split()) for x in lines)
    if not 70 <= words <= 240:
        return f"{words} words"
    text = " ".join(str(x["text"]) for x in lines)
    if breaking_news.ADVICE.search(text):
        return "advice wording"
    known = daily_video.known_numbers(f["title"], f["summary"], f["readings"], f["move"],
                                      [c.get("change") for c in f["charts"]], [m["value"] for m in f["moods"]],
                                      len(f["outlets"]), max(len(f["outlets"]) - 1, 0), max(len(f["outlets"]) - 3, 0), 100, 500)
    bad = daily_video.unknown_numbers(daily_video.digits_for_words(text), known)
    return f"numbers not in the facts: {bad[:4]}" if bad else None


REJECTED: list = []           # the AI's unusable tries, kept in script.json for review (news words only)


def write_lines(f: dict, narrator: str, other: str, chat=None) -> tuple[list[dict], str]:
    """[{who, text, scene}] and where they came from ("ai" or why the plain script was used)."""
    import breaking_news
    chat = chat or breaking_news.default_chat()
    why = "no AI available"
    if chat is not None:
        system = SCRIPT.format(narrator_is=f'"{narrator}" ({CREW[narrator]["is"]})',
                               other_is=f'"{other}" ({CREW[other]["is"]})', n_lines="10 to 13",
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
    return daily_video.speak(text, path, models, voice=c["voice"], speed=c["speed"], gain=c.get("gain", 1.0))


def pick_clips(pair: str, library: Path, key: str) -> tuple[str, str]:
    info = json.loads((library / pair / "clips.json").read_text())
    rng = random.Random(hashlib.sha256(key.encode()).hexdigest())
    opens = sorted(k for k in info if k.startswith("open"))
    ends = sorted(k for k in info if k.startswith("end"))
    return rng.choice(opens), rng.choice(ends)


def on_screen(text: str) -> str:
    """The words as shown: numbers the AI spelt out for the voice back in digits ("minus 16", "4.7 percent")."""
    import daily_video
    t = daily_video.digits_for_words(text)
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
    print(f"Story facts: {len(f['outlets'])} outlets, {len(f['charts'])} chart(s), {len(f['moods'])} reading(s)")
    lines, source = write_lines(f, narrator, other, chat)
    fix_scenes(lines, f)
    print(f"Script: {len(lines)} lines, {sum(len(x['text'].split()) for x in lines)} words ({source})")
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
    chat = chat or bn.default_chat()
    stories = bn.fresh_stories(datetime.now(timezone.utc).timestamp())
    if not stories or chat is None:
        return None
    rated = sorted(bn.rate(stories, chat), key=lambda r: -r[1])
    for i, score, market in rated[:3]:
        row = bn.draft(db, stories[i], score, market, bn.bitcoin_move(), chat)
        if row:
            print(f"Sample story: rated {score:g}, {stories[i]['outlets']} outlets")
            return row
    return None


def main() -> int:
    a = sys.argv
    get = lambda flag, default=None: a[a.index(flag) + 1] if flag in a else default     # noqa: E731
    import run_briefings
    db, _url = run_briefings._client()
    if "--sample" in a:
        bulletin = sample_bulletin(db, hours=int(get("--sample-hours", "24")))
    else:
        rows = db.table("bulletins").select("*").eq("id", int(get("--bulletin"))).execute().data or []
        bulletin = rows[0] if rows else None
    if not bulletin:
        print("No story to make a special from")
        return 1
    narrator = get("--narrator") or None
    if narrator is None:
        try:
            done = len(db.table("bulletins").select("id").eq("status", "published").execute().data or [])
        except Exception:
            done = 0
        narrator = PAIRS["bridge"][done % 2]
    made = build(bulletin, Path(get("--library", "lib")), Path(get("--music", "music/breaking_news.mp3")),
                 Path(get("--out", "out/special")), Path(get("--models", "out/video/voice_model")), db, narrator)
    print(f"Done: {made['seconds']:.1f} s, script from {made['source']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
