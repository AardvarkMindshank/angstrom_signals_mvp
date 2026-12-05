"""Turn a new-app recording (app_record.js) into <dir>/video.mp4 (6 Dec 2026): 1920 x 1080, 30 frames a second.

- The page fills the frame. Captions sit over the bottom of it in a soft, semi-transparent rounded box (Angus, 5 Dec:
  the old solid band hid too much), at most two lines, following the voice part by part (a "|" in the script is a
  pause and a new caption). They are also written to captions.srt, for players and YouTube.
- The zooms recorded by h.zoom() ease in and out over ZOOM_EASE seconds.
- The opening card (the narrator says the title) and the closing card (Emma's standard close, as in the daily
  videos) with the theme music under them.

    python video/app_build.py out/video/g1-welcome
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

d = Path(sys.argv[1] if len(sys.argv) > 1 else "out/video")
timeline = json.loads((d / "timeline.json").read_text())
durations = json.loads((d / "durations.json").read_text())
frames = json.loads((d / "frames.json").read_text())
W, H = 1920, 1080
FPS = 30
ZOOM_EASE = 0.8
PAUSE = 0.35                  # narrate.py's silence between parts
MAX_CHARS = 110               # two lines of caption at most
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 40)
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "1"]
steps, end = timeline["steps"], float(timeline["end"])


# --- Captions -------------------------------------------------------------------------------------------------------
def shown(text: str) -> str:
    """The caption's spelling of what the voice says (the voice needs "Market Navi dot A-I")."""
    return text.replace("Market Navi dot A-I", "MarketNavi.ai").replace("Market Navi", "MarketNavi")


def pieces(text: str) -> list[str]:
    """A part of a line, cut at sentence ends (or commas) into pieces of at most about MAX_CHARS."""
    words = " ".join(shown(text).split())
    if len(words) <= MAX_CHARS:
        return [words]
    for mark in (". ", "? ", ": ", "; ", ", "):
        cut = words.split(mark)
        if len(cut) > 1:
            out, cur = [], ""
            for n, c in enumerate(cut):
                c = c + (mark.strip() if n < len(cut) - 1 else "")
                if cur and len(cur) + 1 + len(c) > MAX_CHARS:
                    out.append(cur)
                    cur = c
                else:
                    cur = f"{cur} {c}".strip()
            out.append(cur)
            if len(out) > 1:
                return [p for o in out for p in pieces(o)]
    half = len(words.split()) // 2
    return [" ".join(words.split()[:half]), " ".join(words.split()[half:])]


cues = []                     # (start, end, text)
for step in steps:
    parts = [p.strip() for p in step["say"].split("|") if p.strip()]
    lengths = durations.get(f"{step['id']}#parts") or [durations[step["id"]]]
    if len(lengths) != len(parts):
        lengths = [durations[step["id"]] * len(p) / sum(map(len, parts)) for p in parts]
    t = step["start"]
    for part, length in zip(parts, lengths):
        bits = pieces(part)
        total = sum(map(len, bits))
        for k, bit in enumerate(bits):
            span = length * len(bit) / total
            cues.append((t, t + span + (PAUSE - 0.05 if k == len(bits) - 1 else -0.02), bit))
            t += span
        t += PAUSE


def stamp(sec: float) -> str:
    h, rem = divmod(max(0.0, sec), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}".replace(".", ",")


(d / "captions.srt").write_text("\n".join(f"{n}\n{stamp(a)} --> {stamp(b)}\n{text}\n" for n, (a, b, text) in enumerate(cues, 1)))


def wrap(text: str, width: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and FONT.getlength(trial) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur]


_caption_cache: dict[str, tuple[Image.Image, tuple[int, int]]] = {}


def caption(text: str):
    """The caption as a transparent picture and where it goes: a soft rounded box, white text."""
    if text not in _caption_cache:
        lines = wrap(text, 1440)
        if len(lines) > 1:                                  # two even lines: no single word left on its own
            width = int(FONT.getlength(text) / 2) + 20
            while len(wrap(text, width)) > 2:
                width += 20
            lines = wrap(text, width)
        lh, padx, pady = 52, 30, 16
        tw = int(max(FONT.getlength(x) for x in lines))
        bw, bh = tw + padx * 2, lh * len(lines) + pady * 2 - 6
        im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        dr.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=16, fill=(8, 12, 20, 128))
        for n, line in enumerate(lines):
            x = (bw - FONT.getlength(line)) / 2
            dr.text((x, pady + n * lh), line, font=FONT, fill=(255, 255, 255, 255))
        _caption_cache[text] = (im, ((W - bw) // 2, H - 46 - bh))
    return _caption_cache[text]


# --- Zoom -----------------------------------------------------------------------------------------------------------
FULL = (0.0, 0.0, float(W), float(H))
# A zoom is recorded as (x, y, width, height); PIL crops by (left, top, right, bottom).
keys = [(float(z["t"]), (z["box"][0], z["box"][1], z["box"][0] + z["box"][2], z["box"][1] + z["box"][3]) if z["box"] else FULL)
        for z in timeline.get("zooms") or []]


def ease(k: float) -> float:
    k = min(1.0, max(0.0, k))
    return k * k * (3 - 2 * k)


def box_at(t: float):
    cur = FULL
    for when, target in keys:
        if t < when:
            break
        k = ease((t - when) / ZOOM_EASE)
        cur = tuple(a + (b - a) * k for a, b in zip(cur, target)) if k < 1 else target
    return cur


# --- Frames ---------------------------------------------------------------------------------------------------------
times = [float(f[0]) for f in frames]
_img: dict[str, Image.Image] = {}


def picture(name: str) -> Image.Image:
    if name not in _img:
        _img.clear()                                         # one decoded frame kept: memory stays small
        im = Image.open(d / "frames" / name).convert("RGB")
        _img[name] = im if im.size == (W, H) else im.resize((W, H), Image.LANCZOS)
    return _img[name]


main = d / "main.mp4"
inputs, filters = [], []
for n, step in enumerate(steps):
    inputs += ["-i", str(d / "voice" / f"{step['id']}.wav")]
    ms = int(step["start"] * 1000)
    filters.append(f"[{n + 1}:a]adelay={ms}|{ms},apad[a{n}]")
mix = "".join(f"[a{n}]" for n in range(len(steps))) + f"amix=inputs={len(steps)}:normalize=0:duration=longest[voice]"
enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                        "-r", str(FPS), "-i", "-", *inputs, "-filter_complex", ";".join(filters + [mix]),
                        "-map", "0:v", "-map", "[voice]", "-t", f"{end:.2f}", *ENC, str(main)], stdin=subprocess.PIPE)
idx, last_key, last_bytes = 0, None, b""
for i in range(int(end * FPS) + 1):
    t = i / FPS
    while idx + 1 < len(times) and times[idx + 1] <= t:
        idx += 1
    name = frames[idx][1]
    box = tuple(round(v, 1) for v in box_at(t))
    cue = next((c[2] for c in cues if c[0] <= t < c[1]), None)
    key = (name, box, cue)
    if key != last_key:
        im = picture(name)
        if box != FULL:
            im = im.resize((W, H), Image.LANCZOS, box=box)
        if cue:
            im = im.copy()
            cap, at = caption(cue)
            im.paste(cap, at, cap)
        last_key, last_bytes = key, im.tobytes()
    enc.stdin.write(last_bytes)
enc.stdin.close()
if enc.wait() != 0:
    raise SystemExit("the main part did not encode")

# --- Opening scene, cards and music ---------------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
script = json.loads(Path(__import__("os").environ["SCRIPT"]).read_text()) if __import__("os").environ.get("SCRIPT") else {}
# The music: the script's own, else its series' track (video/training/series.json), else the theme. Loud over the opening and the cards, right
# down under the tour (Angus, 5 Dec 2026), back up for the close.
_series = json.loads((ROOT / "video" / "training" / "series.json").read_text())["series"]
_series_music = next((s.get("music") for s in _series if s["name"] == script.get("series")), None) or "-"
MUSIC = next((m for m in (ROOT / script.get("music", "-"), ROOT / _series_music, ROOT / "video" / "music" / "training_1.mp3",
                          ROOT / "video" / "music" / "theme.mp3") if m.is_file()), None)
LEVEL = {"opening": 0.30, "intro": 0.55, "main": 0.045, "outro": 0.40}


def spoken_cues(key: str, offset: float) -> list[tuple[float, float, str]]:
    """Captions for a spoken card or scene (its parts, as the steps' captions)."""
    text = durations.get(f"_{key}#text") or ""
    parts = [p.strip() for p in text.split("|") if p.strip()]
    lengths = durations.get(f"_{key}#parts") or []
    out, t = [], offset
    for part, length in zip(parts, lengths):
        bits = pieces(part)
        total = sum(map(len, bits))
        for k, bit in enumerate(bits):
            span = length * len(bit) / total
            out.append((t, t + span + (PAUSE - 0.05 if k == len(bits) - 1 else -0.02), bit))
            t += span
        t += PAUSE
    return out


def seconds(path: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                capture_output=True, text=True, check=True).stdout.strip())


def opening_clip() -> Path | None:
    """The opening scene: a slow pan across the picture (the YouTube banner), the voice setting the scene, captioned."""
    image = script.get("opening_image")
    if not image or not (ROOT / image).is_file() or not (d / "voice" / "_opening.wav").exists():
        return None
    length = durations["_opening"] + 2.0
    src = Image.open(ROOT / image).convert("RGB")
    scale = max(W * 1.18 / src.width, H * 1.18 / src.height)
    big = src.resize((round(src.width * scale), round(src.height * scale)), Image.LANCZOS)
    span_x, span_y = big.width - W, big.height - H
    cs = spoken_cues("opening", 0.6)
    clip = d / "opening.mp4"
    enc_ = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                             "-i", "-", "-i", str(d / "voice" / "_opening.wav"), "-filter_complex",
                             f"[0:v]fade=in:st=0:d=0.8,fade=out:st={length - 0.6:.2f}:d=0.6[v];[1:a]adelay=600|600,apad,aresample=48000[a]",
                             "-map", "[v]", "-map", "[a]", "-t", f"{length:.2f}", *ENC, str(clip)], stdin=subprocess.PIPE)
    # Optionally a filmed clip takes over from a part of the line (e.g. the people at the screen, from "MarketNavi is
    # AI-powered market navigation"), crossfading from the picture; slowed a little to fill its time, or held at its end.
    film = script.get("opening_clip") or {}
    switch = None
    if film.get("video") and (ROOT / film["video"]).is_file():
        starts, t_ = [], 0.6
        for ln in durations.get("_opening#parts") or []:
            starts.append(t_)
            t_ += ln + PAUSE
        k_ = int(film.get("from_part", 1))
        switch = starts[k_] - 0.3 if k_ < len(starts) else None
    reader = None
    if switch is not None:
        clip_len = seconds(ROOT / film["video"])
        stretch = min(1.4, max(1.0, (length - switch + 0.6) / clip_len))
        reader = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(ROOT / film["video"]), "-vf",
                                   f"setpts={stretch:.3f}*PTS,fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    n = int(length * FPS)
    film_frame = None
    for i in range(n):
        t_now = i / FPS
        k = ease(i / max(1, n - 1))
        x, y = round(span_x * k), round(span_y * 0.5)
        im = big.crop((x, y, x + W, y + H))
        if reader is not None and t_now >= switch - 0.6:
            raw = reader.stdout.read(W * H * 3)
            if len(raw) == W * H * 3:
                film_frame = Image.frombytes("RGB", (W, H), raw)
            if film_frame is not None:
                mix = min(1.0, (t_now - (switch - 0.6)) / 0.6)
                im = Image.blend(im, film_frame, mix) if mix < 1 else film_frame.copy()
        cue = next((c[2] for c in cs if c[0] <= t_now < c[1]), None)
        if cue:
            cap, at = caption(cue)
            im.paste(cap, at, cap)
        enc_.stdin.write(im.tobytes())
    if reader is not None:
        reader.kill()
    enc_.stdin.close()
    if enc_.wait() != 0:
        raise SystemExit("the opening scene did not encode")
    return clip


def card_clip(name: str, minimum: float) -> Path | None:
    """A still card with its spoken line, captioned, faded in and out (the music goes on later, over everything)."""
    image, voice = d / f"{name}.png", d / "voice" / f"_{name}.wav"
    if not image.exists():
        return None
    length = max(minimum, durations.get(f"_{name}", 0) + 1.6)
    base = Image.open(image).convert("RGB").resize((W, H), Image.LANCZOS)
    cs = spoken_cues(name, 0.4) if name == "outro" else []
    clip = d / f"{name}.mp4"
    audio = ["-i", str(voice)] if voice.exists() else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono"]
    enc_ = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                             "-i", "-", *audio, "-filter_complex",
                             f"[0:v]fade=in:st=0:d=0.5,fade=out:st={length - 0.5:.2f}:d=0.5[v];[1:a]adelay=400|400,apad,aresample=48000[a]",
                             "-map", "[v]", "-map", "[a]", "-t", f"{length:.2f}", *ENC, str(clip)], stdin=subprocess.PIPE)
    last, data = None, b""
    for i in range(int(length * FPS)):
        cue = next((c[2] for c in cs if c[0] <= i / FPS < c[1]), None)
        if cue != last or not data:
            im = base.copy()
            if cue:
                cap, at = caption(cue)
                im.paste(cap, at, cap)
            last, data = cue, im.tobytes()
        enc_.stdin.write(data)
    enc_.stdin.close()
    if enc_.wait() != 0:
        raise SystemExit(f"the {name} card did not encode")
    return clip


segments = [(k, p) for k, p in (("opening", opening_clip()), ("intro", card_clip("intro", 3.5)), ("main", main),
                                ("outro", card_clip("outro", 5.0))) if p]
spans, t0 = [], 0.0
for kind, path in segments:
    length = seconds(path)
    spans.append((kind, t0, t0 + length))
    t0 += length
total = t0
joined = d / "_joined.mp4"
streams = "".join(f"[{n}:v][{n}:a]" for n in range(len(segments)))
subprocess.run(["ffmpeg", "-y", "-v", "error"] + [x for _, p in segments for x in ("-i", str(p))] + [
    "-filter_complex", f"{streams}concat=n={len(segments)}:v=1:a=1[v][a]", "-map", "[v]", "-map", "[a]", *ENC, str(joined)], check=True)
if MUSIC:
    # The music's level over time: each part's level, eased over 1.5 s into the next, and out over the last 2 s.
    expr = f"{LEVEL[spans[0][0]]}"
    for (kind, start, _end), (prev, *_rest) in zip(spans[1:], spans):
        a, b = LEVEL[prev], LEVEL[kind]
        expr = f"if(lt(t,{start - 0.75:.2f}),{expr},if(lt(t,{start + 0.75:.2f}),{a}+({b}-{a})*(t-{start - 0.75:.2f})/1.5,{b}))"
    expr = f"({expr})*if(gt(t,{total - 2:.2f}),max(0,({total:.2f}-t)/2),1)"
    # The track from its start under the opening (looped if the film is longer), and its own ending under the close.
    end_len = (spans[-1][2] - spans[-1][1]) + 2.0 if spans[-1][0] == "outro" else 0
    music_len = seconds(MUSIC)
    if end_len and end_len < music_len:
        head_len = total - end_len + 1.0
        bed = (f"[1:a]atrim=0:{head_len:.2f},asetpts=PTS-STARTPTS[h];[2:a]asetpts=PTS-STARTPTS[e];"
               f"[h][e]acrossfade=d=1.0:c1=tri:c2=tri,")
        inputs_ = ["-stream_loop", "-1", "-i", str(MUSIC), "-sseof", f"-{end_len:.2f}", "-i", str(MUSIC)]
    else:
        bed, inputs_ = "[1:a]", ["-stream_loop", "-1", "-i", str(MUSIC)]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(joined), *inputs_, "-filter_complex",
                    f"{bed}aresample=48000,aformat=channel_layouts=mono,volume='{expr}':eval=frame,afade=t=in:st=0:d=0.3[m];"
                    f"[0:a][m]amix=inputs=2:normalize=0:duration=first[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "1",
                    "-t", f"{total:.2f}", "-movflags", "+faststart", str(d / "video.mp4")], check=True)
else:
    joined.rename(d / "video.mp4")
joined.unlink(missing_ok=True)
start_main = next(s for k, s, _ in spans if k == "main")
titles = {s["id"]: s.get("title", "") for s in script.get("steps", [])}
(d / "chapters.json").write_text(json.dumps([{"id": s["id"], "title": titles.get(s["id"], ""), "start": round(start_main + s["start"], 1)}
                                             for s in steps], indent=1))
print("wrote", d / "video.mp4", f"({total:.1f} s)")
