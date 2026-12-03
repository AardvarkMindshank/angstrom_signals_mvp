"""🌧️ The day's weather on the presenter clips (Angus, 2–3 Dec 2026): the clips were all filmed on sunny days, so on
changeable, rough and stormy mornings the scene is graded greyer and darker, rain falls where there is sky, and on
stormy mornings lightning flashes in the weather line, with one clap of thunder a second later and a much quieter
echo after the second flash.

Each presenter picture has a mask in video/weather_masks/<picture>.png (red: sky and windows, green: the presenter)
and a kind in scenes.json: "out" (on deck: the whole scene), "win" (indoors with windows: the windows fully, the room
dimmer) or "in" (no windows: a little dimmer, no rain). A clip with no mask is left as it is.

  scene_for("cook_weather_rough_1_1.mp4") -> ("cookF", {"kind": "in", ...}) or None
  apply(src, dst, level, kind, mask_png, flashes=()) -> dst
  flashes_for(seconds) -> [1.4, 4.1] (or fewer in a short clip)
"""
from __future__ import annotations

import json
import random
import re
import subprocess
import threading
import time
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
MASKS = HERE / "video" / "weather_masks"
LIBRARIES = HERE / "video" / "avatar_lab"
THUNDER = HERE / "video" / "music" / "thunder.mp3"

# saturation, brightness, tint colour, tint amount, rain drops (per 540 px width), rain alpha, lightning
LEVELS = {
    "changeable": (0.72, 0.90, (150, 165, 185), 0.20, 0, 0, False),
    "rough": (0.55, 0.74, (90, 105, 125), 0.25, 220, 70, False),
    "stormy": (0.38, 0.52, (40, 50, 70), 0.36, 520, 105, True),
}
ROOM_DIM = {"changeable": 0.25, "rough": 0.45, "stormy": 0.65}       # indoors with windows: less light comes in
INDOOR_DIM = {"changeable": 0.0, "rough": 0.2, "stormy": 0.35}       # no windows
SKY_DARKER = {"rough": 0.25, "stormy": 0.42}
FLASH_GAP = 2.7                     # seconds between the two strikes
THUNDER_AFTER = 1.0                 # the clap a second after the flash (Angus: "a second or so afterwards")
THUNDER_VOLUME, ECHO_VOLUME = 0.85, 0.22
MAX_WIDTH = 720                     # the video's presenter box is at most 720 px wide: no need to work bigger
BUDGET_SECONDS = 15 * 60            # past this, the remaining clips stay as they are (the run has a time limit)


# A rough or stormy morning whose story is good news is told as a bright spell in heavy weather (daily_video's
# script asks for it): then the scenes are a step lighter and there is no lightning (Angus, 3 Dec 2026: "not super
# rough weather for that video").
BRIGHT_SPELL = re.compile(r"bright spell|sunny (spell|break)|break in the (clouds|storm|weather)|sunshine (through|breaks)"
                          r"|ray of sun|patch of blue|silver lining|clear(ing)? skies", re.I)
STEP_DOWN = {"stormy": "rough", "rough": "changeable"}


def wants(level: str | None) -> bool:
    return level in LEVELS


def visual_level(weather: str | None, words: str = "") -> str | None:
    """The weather the scenes show: the day's, a step lighter when the script calls it a bright spell."""
    return STEP_DOWN.get(weather, weather) if words and BRIGHT_SPELL.search(words) else weather


@lru_cache(maxsize=1)
def _pictures() -> dict:
    """{job id: picture stem} from the clip libraries (each clip was made from one picture)."""
    out = {}
    for f in LIBRARIES.glob("*_library.json"):
        try:
            jobs = json.loads(f.read_text()).get("jobs") or []
        except Exception:
            continue
        for j in jobs:
            url = (j.get("input") or {}).get("image_url")
            if url:
                out[j["id"]] = url.split("/")[-1].split(":")[-1].rsplit(".", 1)[0]
    return out


@lru_cache(maxsize=1)
def _scenes() -> dict:
    try:
        return json.loads((MASKS / "scenes.json").read_text())
    except Exception:
        return {}


def scene_for(clip: str) -> tuple[str, dict] | None:
    """The picture a clip was made from and its scene, when it has a mask."""
    job = re.sub(r"_\d+\.mp4$", "", Path(clip).name)
    stem = _pictures().get(job)
    scene = _scenes().get(stem or "")
    if not scene or not (MASKS / f"{stem}.png").exists():
        return None
    return stem, scene


def flashes_for(seconds: float) -> list[float]:
    """When the lightning strikes in a clip this long: one early on, a second FLASH_GAP later if it fits."""
    first = min(1.4, max(0.4, seconds * 0.25))
    out = [round(first, 2)]
    if first + FLASH_GAP + 0.5 < seconds:
        out.append(round(first + FLASH_GAP, 2))
    return out


def _probe(src: Path) -> tuple[int, int, float, bool]:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate",
                        "-of", "json", str(src)], capture_output=True, text=True, check=True)
    streams = json.loads(r.stdout).get("streams") or []
    v = next(s for s in streams if s.get("codec_type") == "video")
    num, den = (v.get("r_frame_rate") or "30/1").split("/")
    return int(v["width"]), int(v["height"]), float(num) / float(den or 1), any(
        s.get("codec_type") == "audio" for s in streams)


def _seconds(src: Path) -> float:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                           capture_output=True, text=True, timeout=30)
        return float(r.stdout.strip() or 0)
    except Exception:
        return 30.0


OUT_GRADE = 0.9                     # outdoors: how fully the whole picture takes the day's grey
ROOM_GRADE = {"changeable": 0.3, "rough": 0.5, "stormy": 0.7}       # by a window: the whole room, a little less


def masks(mask_png: Path, size: tuple[int, int]):
    """(sky, clear) as soft 0..1 arrays at the clip's size, both from the picture the clip was made from: the sky,
    for the lightning's glow (a flash is too quick for a moving head to show against it), and where rain may fall
    on a window: the window less a wide berth around the presenter, so a moving head never meets the rain's edge.
    The grade itself covers the whole picture alike (Angus, 3 Dec 2026: an outline, fixed or per frame, flickered
    at the hair)."""
    import numpy as np
    from PIL import Image, ImageFilter

    r, g, _ = Image.open(mask_png).convert("RGB").split()
    r = r.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.MinFilter(21))       # the glass whole: no cloud gaps
    sky = np.asarray(r.resize(size, Image.BILINEAR).filter(ImageFilter.GaussianBlur(12)), dtype=np.float32) / 255
    berth = g.filter(ImageFilter.MaxFilter(25)).resize(size, Image.BILINEAR).filter(ImageFilter.GaussianBlur(10))
    clear = np.asarray(r.resize(size, Image.BILINEAR), dtype=np.float32) / 255 * (
        1 - np.asarray(berth, dtype=np.float32) / 255)
    return sky, clear


def frames(still_size, level: str, kind: str, sky, clear, fps: float, flashes=(), seed: int = 3):
    """A function frame(rgb, t) -> rgb for this scene: one grey grade over the whole picture, the rain in front
    (outdoors everywhere, by a window on the glass) and the lightning."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    sat, bright, tint, amt, drops, ralpha, _ = LEVELS[level]
    W, H = still_size
    top = np.clip(1 - np.linspace(0, 1, H, dtype=np.float32) / 0.6, 0, 1)[:, None] * np.ones((1, W), np.float32)
    if kind == "out":
        w, darker, rain_mask = OUT_GRADE, (1 - top * SKY_DARKER.get(level, 0.0) * OUT_GRADE)[..., None], None
    elif kind == "win":         # the room a little grey; the glass (a mask: windows don't move) fully stormy
        w = (ROOM_GRADE[level] + (1 - ROOM_GRADE[level]) * clear)[..., None]
        darker, rain_mask = (1 - clear * SKY_DARKER.get(level, 0.0))[..., None], clear
    else:
        w, darker, rain_mask = INDOOR_DIM[level], 1.0, None
    rain_on = kind in ("out", "win")
    tint_v = np.array(tint, dtype=np.float32) * amt
    rng = random.Random(seed)
    n = int(drops * W / 540) if rain_on else 0
    parts = [[rng.uniform(-80, W), rng.uniform(-H, H), rng.uniform(26, 48) * W / 540, rng.uniform(0.6, 1)]
             for _ in range(n)]
    speed = 26 * (30 / fps) * W / 540
    white = np.array([235, 240, 255], dtype=np.float32)

    def frame(a, t):
        a = a.astype(np.float32)
        grey = a.mean(-1, keepdims=True)
        gr = (grey + (a - grey) * sat) * bright * (1 - amt) + tint_v
        f = (a * (1 - w) + gr * w) * darker
        if parts:
            lay = Image.new("L", (W, H), 0)
            d = ImageDraw.Draw(lay)
            for p in parts:
                p[1] += speed * p[3]
                p[0] -= speed * 0.23 * p[3]
                if p[1] > H:
                    p[1] -= H + 60
                    p[0] = rng.uniform(-40, W + 40)
                ln = p[2] * p[3]
                d.line([(p[0], p[1]), (p[0] - ln * 0.22, p[1] + ln)], fill=int(ralpha * p[3]), width=max(1, W // 600))
            r = np.asarray(lay.filter(ImageFilter.GaussianBlur(0.5)), dtype=np.float32) / 255
            if rain_mask is not None:
                r = r * rain_mask
            r = r[..., None]
            f = f * (1 - r) + 225 * r
        for ft in flashes:      # a strike, a flicker, a second strike and a fading glow
            dt = t - ft
            if 0 <= dt < 0.45:
                k = 1.0 if dt < 0.05 else 0.35 if dt < 0.10 else 0.85 if dt < 0.16 else max(0.0, 0.6 - (dt - 0.16) * 2.2)
                if kind == "win":
                    glow, room = sky * k * 0.9, 0.30 * k
                elif kind == "out":
                    glow, room = (0.08 + 0.5 * sky) * k, 0.15 * k
                else:
                    glow, room = None, 0.10 * k
                if glow is not None:
                    f = f + (white - f) * glow[..., None]
                f = f * (1 + room)
        return np.clip(f, 0, 255).astype(np.uint8)

    return frame


def apply(src: Path, dst: Path, level: str, kind: str, mask_png: Path, flashes=()) -> Path:
    """The clip with the day's weather; its sound copied as it is."""
    import numpy as np

    W0, H0, fps, has_audio = _probe(src)
    W, H = (W0, H0) if W0 <= MAX_WIDTH else (MAX_WIDTH, round(H0 * MAX_WIDTH / W0 / 2) * 2)
    sky, clear = masks(mask_png, (W, H))
    frame = frames((W, H), level, kind, sky, clear, fps, flashes)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.stem + ".tmp.mp4")
    reader = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-i", str(src), "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                              stdout=subprocess.PIPE)
    writer = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                               "-r", f"{fps:g}", "-i", "-", "-i", str(src), "-map", "0:v",
                               *(["-map", "1:a", "-c:a", "copy"] if has_audio else []),
                               "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                               str(tmp)], stdin=subprocess.PIPE)
    # No -shortest: a clip whose sound ends before its picture (a sign-off) once made the writer stop early and the
    # reader wait forever on a full pipe (3 Dec 2026). The watchdog stops both if a clip ever stalls again.
    size, i, started = W * H * 3, 0, time.time()
    limit = max(120.0, 8 * _seconds(src))
    watchdog = threading.Timer(limit, lambda: [p.kill() for p in (reader, writer) if p.poll() is None])
    watchdog.start()

    try:
        while True:
            buf = reader.stdout.read(size)
            if len(buf) < size:
                break
            try:
                writer.stdin.write(frame(np.frombuffer(buf, np.uint8).reshape(H, W, 3), i / fps).tobytes())
            except (BrokenPipeError, OSError):
                break
            i += 1
    finally:
        watchdog.cancel()
        for close in (writer.stdin.close, reader.stdout.close):
            try:
                close()
            except OSError:
                pass
        if reader.poll() is None:
            reader.kill()
        reader.wait()
        try:
            code = writer.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            writer.kill()
            code = -1
    if time.time() - started >= limit:
        raise RuntimeError(f"weather effect stalled on {src.name}")
    if code != 0 or i == 0:
        raise RuntimeError(f"weather effect failed on {src.name}")
    tmp.rename(dst)
    return dst


def dress(segs: list[dict], library: Path, level: str | None, work: Path) -> list[float]:
    """Give each presenter segment the day's weather (seg["src"]: the processed clip). Returns when the thunder claps
    (seconds into the video), the first loud and the second its quiet echo; empty unless stormy."""
    if not wants(level):
        return []
    import time

    thunder, done, t0 = [], {}, time.time()
    print(f"Stage: {level} weather on the presenter clips…", flush=True)
    for s in segs:
        if s.get("who") != "cap" or not s.get("clip"):
            continue
        found = scene_for(s["clip"])
        if not found:
            continue
        stem, scene = found
        strikes = LEVELS[level][6] and s.get("kind") == "weather"
        key = (s["clip"], strikes)
        if key not in done and time.time() - t0 > BUDGET_SECONDS:
            print(f"Weather effect: out of time, {Path(s['clip']).name} left as it is")
            done[key] = (None, [])
        if key not in done:
            src = library / s["clip"]
            flashes = flashes_for(s["end"] - s["start"]) if strikes else []
            out = work / "wx" / (("strike_" if strikes else "") + Path(s["clip"]).name)
            try:
                t1 = time.time()
                apply(src, out, level, scene["kind"], MASKS / f"{stem}.png", flashes)
                done[key] = (out, flashes)
                print(f"Weather effect on {Path(s['clip']).name}: {time.time() - t1:.0f} s", flush=True)
            except Exception as exc:
                print(f"Weather effect skipped on {Path(s['clip']).name}: {str(exc)[:120]}")
                done[key] = (None, [])
        out, flashes = done[key]
        if out:
            s["src"] = str(out)
            thunder += [round(s["start"] + ft + THUNDER_AFTER, 2) for ft in flashes]
    if len(thunder) == 1:          # one strike: its clap still rolls on as a quieter echo (Angus, 2 Dec 2026)
        thunder.append(round(thunder[0] + FLASH_GAP, 2))
    return thunder[:2]


def thunder_filters(first_input: int, times: list[float]) -> tuple[list[str], list[str]]:
    """ffmpeg filters for the thunder (input `first_input` and the next are the thunder file): one clap at full
    volume, then a quieter, duller echo. Returns (filters, labels to mix in)."""
    f, labels = [], []
    for i, t in enumerate(times[:2]):
        tone = f"volume={THUNDER_VOLUME}" if i == 0 else f"lowpass=f=700,volume={ECHO_VOLUME}"
        f.append(f"[{first_input + i}:a]aresample=48000,aformat=channel_layouts=stereo,{tone},"
                 f"adelay={int(t * 1000)}:all=1[th{i}]")
        labels.append(f"[th{i}]")
    return f, labels
