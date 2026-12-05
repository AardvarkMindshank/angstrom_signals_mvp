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
import os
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


# PREVIEW=1 (a quick low-resolution test of the sequence): MAIN_FROM=<a finished tour part> stands in for the
# recording, and the result is a small, fast video.mp4.
PREVIEW = os.environ.get("PREVIEW") == "1"
MAIN_FROM = os.environ.get("MAIN_FROM")
main = Path(MAIN_FROM) if MAIN_FROM else d / "main.mp4"
inputs, filters = [], []
if not MAIN_FROM:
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
LEVEL = {"opening": 0.38, "intro": 0.6, "main": 0.075, "outro": 0.45}
# The order (Angus, 6 Dec 2026): the title card with the logo and the music first (the voice says the title once the
# music has started), crossfading into the opening scene (the banner, then the people at the screen), crossfading into
# the tour, then the close. XFADE: the seconds each join takes.
# Slow, unhurried joins (Angus, 6 Dec: "take time, no rush, pause during the transitions").
OPEN_LEAD = 2.9               # the opening scene's voice starts after the crossfade into it
INTRO_VOICE_AT = 1.8          # the title card's line is said once the music has had a moment
INTRO_HOLD = 2.2              # and the card holds a while after it
XFADE = {"opening": 2.5, "main": 1.4, "outro": 0.8}
FILM_FADE = 2.2               # the banner crossfading into the filmed clip
FILM_GAP = 1.6                # the voice pauses there while it does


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
    film = script.get("opening_clip") or {}
    k_film = int(film.get("from_part", 1)) if film.get("video") and (ROOT / film["video"]).is_file() else None
    lens = durations.get("_opening#parts") or []
    if k_film is not None and k_film >= len(lens):
        k_film = None
    gap = FILM_GAP if k_film else 0.0
    length = durations["_opening"] + gap + OPEN_LEAD + 2.0
    src = Image.open(ROOT / image).convert("RGB")
    scale = max(W * 1.18 / src.width, H * 1.18 / src.height)
    big = src.resize((round(src.width * scale), round(src.height * scale)), Image.LANCZOS)
    span_x, span_y = big.width - W, big.height - H
    cs = spoken_cues("opening", OPEN_LEAD)
    # the voice's own start of each part (narrate.py: PAUSE between parts), and where the pause for the film goes
    starts, t_ = [], 0.0
    for ln in lens:
        starts.append(t_)
        t_ += ln + PAUSE
    cut = starts[k_film] - PAUSE / 2 if k_film else None
    if cut is not None:
        n_before = sum(1 for c in cs if c[0] < OPEN_LEAD + cut)
        cs = cs[:n_before] + [(a + gap, b + gap, x) for a, b, x in cs[n_before:]]
    clip = d / "opening.mp4"
    enc_ = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                             "-i", "-", "-i", str(d / "voice" / "_opening.wav"), "-filter_complex",
                             (f"[0:v]null[v];[1:a]asplit[u][w];[u]atrim=0:{cut:.3f}[u1];[w]atrim={cut:.3f},asetpts=PTS-STARTPTS,"
                              f"adelay={int(gap * 1000)}|{int(gap * 1000)}[w1];[u1][w1]concat=n=2:v=0:a=1,"
                              f"adelay={int(OPEN_LEAD * 1000)}|{int(OPEN_LEAD * 1000)},apad,aresample=48000[a]") if cut is not None else
                             f"[0:v]null[v];[1:a]adelay={int(OPEN_LEAD * 1000)}|{int(OPEN_LEAD * 1000)},apad,aresample=48000[a]",
                             "-map", "[v]", "-map", "[a]", "-t", f"{length:.2f}", *ENC, str(clip)], stdin=subprocess.PIPE)
    # Optionally a filmed clip takes over from a part of the line (e.g. the people at the screen, from "MarketNavi is
    # AI-powered market navigation"), crossfading from the picture; slowed a little to fill its time, or held at its end.
    # the crossfade into the film runs through the pause and ends as the voice comes back
    switch = OPEN_LEAD + cut + FILM_FADE if cut is not None else None
    reader = None
    if switch is not None:
        clip_len = seconds(ROOT / film["video"])
        stretch = min(1.4, max(1.0, (length - switch + FILM_FADE) / clip_len))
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
        if reader is not None and t_now >= switch - FILM_FADE:
            raw = reader.stdout.read(W * H * 3)
            if len(raw) == W * H * 3:
                film_frame = Image.frombytes("RGB", (W, H), raw)
            if film_frame is not None:
                k_mix = min(1.0, (t_now - (switch - FILM_FADE)) / FILM_FADE)
                mix = k_mix * k_mix * (3 - 2 * k_mix)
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


def card_clip(name: str, minimum: float, voice_at: float = 0.4, fade_in: bool = False, fade_out: bool = False) -> Path | None:
    """A still card with its spoken line, captioned (the music goes on later, over everything). The joins to the
    parts beside it are crossfades; fade_in / fade_out go from and to black at the very start and end."""
    image, voice = d / f"{name}.png", d / "voice" / f"_{name}.wav"
    if not image.exists():
        return None
    length = max(minimum, durations.get(f"_{name}", 0) + voice_at + (INTRO_HOLD if name == "intro" else 1.2))
    fades = ",".join(([] if not fade_in else ["fade=in:st=0:d=0.6"]) + ([] if not fade_out else [f"fade=out:st={length - 0.8:.2f}:d=0.8"])) or "null"
    ms = int(voice_at * 1000)
    base = Image.open(image).convert("RGB").resize((W, H), Image.LANCZOS)
    cs = spoken_cues(name, voice_at) if name in ("intro", "outro") else []
    clip = d / f"{name}.mp4"
    audio = ["-i", str(voice)] if voice.exists() else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono"]
    enc_ = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                             "-i", "-", *audio, "-filter_complex",
                             f"[0:v]{fades}[v];[1:a]adelay={ms}|{ms},apad,aresample=48000[a]",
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


segments = [(k, p) for k, p in (("intro", card_clip("intro", 5.0, voice_at=INTRO_VOICE_AT, fade_in=True)),
                                ("opening", opening_clip()), ("main", main),
                                ("outro", card_clip("outro", 5.0, fade_out=True))) if p]
# Each part starts XFADE seconds before the one before it ends; the pictures crossfade there and the sound of both
# plays (each part keeps a little quiet at its ends, so voices never overlap).
spans, t0 = [], 0.0
for n, (kind, path) in enumerate(segments):
    length = seconds(path)
    if n:
        t0 -= XFADE.get(kind, 0.6)
    spans.append((kind, t0, t0 + length))
    t0 += length
total = t0
joined = d / "_joined.mp4"
# One crossfade at a time, each in its own short clip (xfade over whole parts holds every waiting frame in memory):
# the parts, cut short where a crossfade overlaps them, joined with those clips in between.
fit = f"scale={W}:{H},fps={FPS},settb=AVTB,format=yuv420p"
xs = [XFADE.get(segments[n][0], 0.6) if n else 0.0 for n in range(len(segments))]
pieces_ = []
for n, (kind, path) in enumerate(segments):
    if n:
        trans = d / f"_x{n}.mp4"
        prev, dur = segments[n - 1][1], xs[n]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{seconds(prev) - dur:.3f}", "-i", str(prev), "-t", f"{dur:.3f}", "-i", str(path),
                        "-filter_complex", f"[0:v]{fit}[a];[1:v]{fit},trim=0:{dur:.3f}[b];[a][b]xfade=transition=fade:duration={dur:.3f}:offset=0[v]",
                        "-map", "[v]", "-an", "-t", f"{dur:.3f}", *ENC[:8], str(trans)], check=True)
        pieces_.append((trans, 0.0, dur))
    out_ = xs[n + 1] if n + 1 < len(segments) else 0.0
    pieces_.append((path, xs[n], seconds(path) - out_))
vf = "".join(f"[{i}:v]{fit},trim={a_:.3f}:{b_:.3f},setpts=PTS-STARTPTS[q{i}];" for i, (_, a_, b_) in enumerate(pieces_))
vf += "".join(f"[q{i}]" for i in range(len(pieces_))) + f"concat=n={len(pieces_)}:v=1:a=0[v]"
picture_only = d / "_pictures.mp4"
subprocess.run(["ffmpeg", "-y", "-v", "error"] + [x for p_, _, _ in pieces_ for x in ("-i", str(p_))] + [
    "-filter_complex", vf, "-map", "[v]", "-an", *ENC[:8], str(picture_only)], check=True)
# The sound: every part's own sound at its place (each keeps a little quiet at its ends, so voices never overlap).
sound = "".join(f"[{n}:a]aresample=48000,adelay={int(spans[n][1] * 1000)}|{int(spans[n][1] * 1000)}[s{n}];" for n in range(len(segments)))
sound += "".join(f"[s{n}]" for n in range(len(segments))) + f"amix=inputs={len(segments)}:normalize=0:duration=longest[a]"
voice_only = d / "_sound.wav"
subprocess.run(["ffmpeg", "-y", "-v", "error"] + [x for _, p in segments for x in ("-vn", "-i", str(p))] + [
    "-filter_complex", sound, "-map", "[a]", "-t", f"{total:.2f}", str(voice_only)], check=True)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(picture_only), "-i", str(voice_only), "-map", "0:v", "-map", "1:a",
                "-c:v", "copy", *ENC[8:], "-t", f"{total:.2f}", str(joined)], check=True)
for f_ in [picture_only, voice_only, *[p_ for p_, _, _ in pieces_ if p_.name.startswith("_x")]]:
    f_.unlink(missing_ok=True)
if MUSIC:
    # The music's level over time: each part's level, eased over 1.5 s into the next, and out over the last 2 s.
    expr = f"{LEVEL[spans[0][0]]}"
    for (kind, start, _end), (prev, *_rest) in zip(spans[1:], spans):
        start += XFADE.get(kind, 0.6) / 2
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
                    "-map", "0:v", "-map", "[a]", *(["-vf", "scale=640:360", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30"]
                                                     if PREVIEW else ["-c:v", "copy"]),
                    "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "1",
                    "-t", f"{total:.2f}", "-movflags", "+faststart", str(d / "video.mp4")], check=True)
else:
    joined.rename(d / "video.mp4")
joined.unlink(missing_ok=True)
start_main = next(s for k, s, _ in spans if k == "main")
titles = {s["id"]: s.get("title", "") for s in script.get("steps", [])}
(d / "chapters.json").write_text(json.dumps([{"id": s["id"], "title": titles.get(s["id"], ""), "start": round(start_main + s["start"], 1)}
                                             for s in steps], indent=1))
print("wrote", d / "video.mp4", f"({total:.1f} s)")
