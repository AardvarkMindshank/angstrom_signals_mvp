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
def pieces(text: str) -> list[str]:
    """A part of a line, cut at sentence ends (or commas) into pieces of at most about MAX_CHARS."""
    words = " ".join(text.split())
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

# --- Cards ----------------------------------------------------------------------------------------------------------
MUSIC = Path(__file__).resolve().parent / "music" / "theme.mp3"
MUSIC_VOLUME = 0.45


def card_clip(name: str, minimum: float) -> Path | None:
    image, voice = d / f"{name}.png", d / "voice" / f"_{name}.wav"
    if not image.exists():
        return None
    length = max(minimum, durations.get(f"_{name}", 0) + 1.4)
    audio = ["-i", str(voice)] if voice.exists() else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono"]
    clip = d / f"{name}.mp4"
    fade = f"[0:v]scale={W}:{H},fps={FPS},format=yuv420p,fade=in:st=0:d=0.5,fade=out:st={length - 0.5:.2f}:d=0.5[v];"
    speech = "[1:a]adelay=400|400,apad,aresample=48000"
    if MUSIC.exists():
        audio += ["-i", str(MUSIC)] if name == "intro" else ["-sseof", f"-{length:.2f}", "-i", str(MUSIC)]
        mix_ = (f"{speech}[s];[2:a]aresample=48000,aformat=channel_layouts=mono,volume={MUSIC_VOLUME},"
                f"afade=t=in:st=0:d=0.15,afade=t=out:st={length - 0.9:.2f}:d=0.9,apad[m];"
                f"[s][m]amix=inputs=2:normalize=0:duration=first[a]")
    else:
        mix_ = f"{speech}[a]"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-t", f"{length:.2f}", "-i", str(image), *audio,
                    "-filter_complex", fade + mix_, "-map", "[v]", "-map", "[a]", "-t", f"{length:.2f}", *ENC, str(clip)],
                   check=True)
    return clip


parts = [p for p in (card_clip("intro", 3.5), main, card_clip("outro", 5.0)) if p]
streams = "".join(f"[{n}:v][{n}:a]" for n in range(len(parts)))
subprocess.run(["ffmpeg", "-y", "-v", "error"] + [x for p in parts for x in ("-i", str(p))] + [
    "-filter_complex", f"{streams}concat=n={len(parts)}:v=1:a=1[v][a]", "-map", "[v]", "-map", "[a]", *ENC,
    "-movflags", "+faststart", str(d / "video.mp4")], check=True)
# Chapters (each step's start, after the opening card), for the player and YouTube descriptions.
intro = (durations.get("_intro", 0) + 1.4) if (d / "intro.png").exists() else 0
intro = max(3.5, intro) if intro else 0
(d / "chapters.json").write_text(json.dumps([{"id": s["id"], "start": round(intro + s["start"], 1)} for s in steps], indent=1))
print("wrote", d / "video.mp4")
