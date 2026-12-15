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
import os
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
    "rough": (0.55, 0.88, (90, 105, 125), 0.22, 190, 66, False),     # less rain than stormy (Angus, 3 Dec); lighter
    "stormy": (0.38, 0.80, (40, 50, 70), 0.25, 520, 105, True),     # lighter (Angus, 3 Dec: "too dark"; again 14 Dec:
}                                                                   # "days and days of very dark videos")
ROOM_DIM = {"changeable": 0.25, "rough": 0.45, "stormy": 0.65}       # indoors with windows: less light comes in
INDOOR_DIM = {"changeable": 0.0, "rough": 0.2, "stormy": 0.35}       # no windows
SKY_DARKER = {"rough": 0.18, "stormy": 0.30}         # was 0.25 / 0.42 (lightened, Angus, 14 Dec 2026)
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
    # Every clip list, not only the *_library.json ones: later packs (the weekend welcome and the story signpost,
    # outlook_captain_weekend.json, pack2_story_weekend_crew.json) are listed in files of their own, and their clips
    # went out without the weather (Angus, 5 Dec 2026). The main libraries are read last, so they win any clash.
    out = {}
    files = sorted(LIBRARIES.glob("*.json"), key=lambda f: (f.name.endswith("_library.json"), f.name))
    for f in files:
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
ROOM_GRADE = {"changeable": 0.05, "rough": 0.1, "stormy": 0.15}     # indoors: a very, very slight grey (Angus)
WINDOW_RAIN = 1.8                   # by a window: more rain than outdoors, it carries the weather there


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
    glass = np.asarray(r.resize(size, Image.BILINEAR), dtype=np.float32) / 255
    clear = glass * (1 - np.asarray(berth, dtype=np.float32) / 255)
    return sky, glass, clear


PERSON_MODEL = Path(os.getenv("WX_PERSON_MODEL") or HERE / "out" / "video" / "person_model" / "u2net_human_seg.onnx")
MATTE_EVERY = 2                     # the people's outline worked out every 2nd frame, the one between held


@lru_cache(maxsize=1)
def _person_session():
    """The person-outline model (U2-Net human segmentation, on the CPU), or None when it isn't there."""
    if not PERSON_MODEL.exists():
        print("Weather effect: no person-outline model, the window rain keeps a fixed berth round the presenter")
        return None
    import onnxruntime as ort

    so = ort.SessionOptions()
    so.intra_op_num_threads = max(1, os.cpu_count() or 1)
    so.log_severity_level = 3
    return ort.InferenceSession(str(PERSON_MODEL), so, providers=["CPUExecutionProvider"])


def person(a, size: tuple[int, int]):
    """Where the people are in this frame (0..1), a little wider than they are, so the window's rain stops just
    short of them; None without the model. Only the rain uses it: no shade changes at its edge."""
    import numpy as np
    from PIL import Image, ImageFilter

    sess = _person_session()
    if sess is None:
        return None
    x = np.asarray(Image.fromarray(a).resize((320, 320), Image.BILINEAR), np.float32) / 255
    x = ((x - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)).transpose(2, 0, 1)[None].astype(np.float32)
    y = sess.run(None, {sess.get_inputs()[0].name: x})[0][0, 0]
    y = (y - y.min()) / (y.max() - y.min() + 1e-6)
    m = Image.fromarray((np.clip((y - 0.2) / 0.6, 0, 1) * 255).astype(np.uint8))
    m = m.filter(ImageFilter.MaxFilter(5)).resize(size, Image.BILINEAR).filter(ImageFilter.GaussianBlur(4))
    return np.asarray(m, dtype=np.float32) / 255


def frames(still_size, level: str, kind: str, sky, clear, fps: float, flashes=(), seed: int = 3, glass=None):
    """A function frame(rgb, t) -> rgb for this scene: one grey grade over the whole picture, the rain in front
    (outdoors everywhere, by a window on the glass) and the lightning."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    sat, bright, tint, amt, drops, ralpha, _ = LEVELS[level]
    W, H = still_size
    top = np.clip(1 - np.linspace(0, 1, H, dtype=np.float32) / 0.6, 0, 1)[:, None] * np.ones((1, W), np.float32)
    if kind == "out":
        w, darker, rain_mask = OUT_GRADE, (1 - top * SKY_DARKER.get(level, 0.0) * OUT_GRADE)[..., None], None
    elif kind == "win":         # indoors the very slightest grey, the same all over (3 Dec 2026: a change in shade
        w, darker, rain_mask = ROOM_GRADE[level], 1.0, clear        # shows); slightly dark rain on the window glass
    else:
        w, darker, rain_mask = ROOM_GRADE[level], 1.0, None
    rain_on = kind in ("out", "win")
    tint_v = np.array(tint, dtype=np.float32) * amt
    rng = random.Random(seed)
    n = int(drops * (WINDOW_RAIN if kind == "win" else 1) * (W + 0.23 * H) / 540) if rain_on else 0
    reach = 0.23 * H + 60           # the rain slants left as it falls: start it this far right so it reaches the right edge
    parts = [[rng.uniform(-80, W + reach), rng.uniform(-H, H), rng.uniform(26, 48) * W / 540, rng.uniform(0.6, 1)]
             for _ in range(n)]
    speed = 26 * (30 / fps) * W / 540
    strong = 1.8 if kind == "win" else 1.0      # the window's rain bolder: hardly anything else carries the weather
    white = np.array([235, 240, 255], dtype=np.float32)

    def frame(a, t, pm=None):     # pm: where the people are this frame (a window scene's rain steers round them)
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
                    p[0] = rng.uniform(-40, W + reach)
                ln = p[2] * p[3]
                d.line([(p[0], p[1]), (p[0] - ln * 0.22, p[1] + ln)], fill=min(255, int(ralpha * strong * p[3])),
                       width=max(1, W // 600) + (kind == "win"))
            r = np.asarray(lay.filter(ImageFilter.GaussianBlur(0.5)), dtype=np.float32) / 255
            if kind == "win" and pm is not None and glass is not None:
                r = r * glass * (1 - pm)
            elif rain_mask is not None:
                r = r * rain_mask
            r = r[..., None]
            if kind == "win":       # darker than a bright sky, lighter than a grey sea: seen all over the glass
                lum = f.mean(-1, keepdims=True)
                tone = np.where(lum > 150, f * 0.62, np.minimum(f + 75, 255))
                f = f * (1 - r) + tone * r
            else:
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
    sky, glass, clear = masks(mask_png, (W, H))
    frame = frames((W, H), level, kind, sky, clear, fps, flashes, glass=glass)
    tracked = kind == "win" and LEVELS[level][4] > 0 and _person_session() is not None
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
    limit = max(240.0, 30 * _seconds(src))
    watchdog = threading.Timer(limit, lambda: [p.kill() for p in (reader, writer) if p.poll() is None])
    watchdog.start()

    pm = None
    try:
        while True:
            buf = reader.stdout.read(size)
            if len(buf) < size:
                break
            a = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            if tracked and i % MATTE_EVERY == 0:        # the people tracked; between, the last outline held
                now = person(a, (W, H))
                pm = now if pm is None else np.maximum(now, pm * 0.6)       # never lets rain flick onto a head
            try:
                writer.stdin.write(frame(a, i / fps, pm).tobytes())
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
