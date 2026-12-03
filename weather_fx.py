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
    "rough": (0.55, 0.74, (90, 105, 125), 0.25, 220, 70, False),
    "stormy": (0.38, 0.52, (40, 50, 70), 0.36, 520, 105, True),
}
ROOM_DIM = {"changeable": 0.25, "rough": 0.45, "stormy": 0.65}       # indoors with windows: less light comes in
INDOOR_DIM = {"changeable": 0.0, "rough": 0.2, "stormy": 0.35}       # no windows
SKY_DARKER = {"rough": 0.18, "stormy": 0.32}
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


PERSON_MODEL = Path(os.getenv("WX_PERSON_MODEL") or HERE / "out" / "video" / "person_model" / "u2net_human_seg.onnx")
PERSON_KEEPS = 0.4                  # how much of their own light the presenter keeps outdoors (was 0.55: 3 Dec
                                    # 2026, a smaller difference makes any slip of the outline hard to see)
SMOOTH = 0.5                        # each frame's outline half its own, half the frames' before it
MATTE_EVERY = 2                     # the presenter's outline worked out every 2nd frame, the one between blended


def masks(mask_png: Path, size: tuple[int, int]):
    """The picture's sky (windows) as a soft 0..1 array at the clip's size. Only a window scene uses it: the camera
    doesn't move there. The presenter's outline comes from every frame instead (Angus, 3 Dec 2026: with a fixed
    outline the moving head and the swaying rigging showed its edge)."""
    import numpy as np
    from PIL import Image, ImageFilter

    r = Image.open(mask_png).convert("RGB").split()[0]
    return np.asarray(r.resize(size, Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255


@lru_cache(maxsize=1)
def _person_session():
    """The person-outline model (U2-Net human segmentation, run on the CPU), or None when it isn't there."""
    if not PERSON_MODEL.exists():
        print("Weather effect: no person-outline model, the grade covers the whole picture")
        return None
    import onnxruntime as ort

    so = ort.SessionOptions()
    so.intra_op_num_threads = max(1, os.cpu_count() or 1)
    so.log_severity_level = 3
    return ort.InferenceSession(str(PERSON_MODEL), so, providers=["CPUExecutionProvider"])


def person(a, size: tuple[int, int]):
    """How much of each pixel is the presenter (0..1) in this frame; None without the model."""
    import numpy as np
    from PIL import Image, ImageFilter

    sess = _person_session()
    if sess is None:
        return None
    x = np.asarray(Image.fromarray(a).resize((320, 320), Image.BILINEAR), np.float32) / 255
    x = ((x - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)).transpose(2, 0, 1)[None].astype(np.float32)
    y = sess.run(None, {sess.get_inputs()[0].name: x})[0][0, 0]
    y = (y - y.min()) / (y.max() - y.min() + 1e-6)
    m = Image.fromarray((y * 255).astype(np.uint8)).resize(size, Image.BILINEAR).filter(ImageFilter.GaussianBlur(2))
    return np.clip((np.asarray(m, dtype=np.float32) / 255 - 0.2) / 0.6, 0, 1)


def sky_through(a, pm):
    """The outline with the sky seen through the hair taken out, judged by each pixel's own colour so it holds
    steady from frame to frame (3 Dec 2026: the gaps in the Deckhand's hair flickered between sky and hair). Sky is
    light and bluer than it is red; blond hair and skin are redder; a navy shirt is blue but dark. Only at the
    outline's edge, so the eyes and the shirt inside it are never touched."""
    import numpy as np
    from PIL import Image, ImageFilter

    f = a.astype(np.float32)
    sky = np.clip((f[..., 2] - f[..., 0] - 12) / 20, 0, 1) * np.clip((f.mean(-1) - 100) / 40, 0, 1)
    r = max(6, a.shape[1] // 24)            # about 30 px at 720 wide: a loop of hair, not the eyes
    inner = np.asarray(Image.fromarray((pm * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)),
                       dtype=np.float32) / 255
    edge = np.clip((0.995 - inner) / 0.08, 0, 1)
    return pm * (1 - sky * edge)


def frames(still_size, level: str, kind: str, sky, fps: float, flashes=(), seed: int = 3):
    """A function frame(rgb, t, pm) -> rgb for this scene: the grade, the rain and the lightning. pm is this frame's
    presenter outline (None: no outline, everything graded alike)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    sat, bright, tint, amt, drops, ralpha, _ = LEVELS[level]
    W, H = still_size
    top = np.clip(1 - np.linspace(0, 1, H, dtype=np.float32) / 0.6, 0, 1)[:, None] * np.ones((1, W), np.float32)
    tint_v = np.array(tint, dtype=np.float32) * amt
    rng = random.Random(seed)
    n = int(drops * W / 540) if kind in ("out", "win") else 0
    parts = [[rng.uniform(-80, W), rng.uniform(-H, H), rng.uniform(26, 48) * W / 540, rng.uniform(0.6, 1)]
             for _ in range(n)]
    speed = 26 * (30 / fps) * W / 540
    white = np.array([235, 240, 255], dtype=np.float32)
    zero = np.zeros((H, W), np.float32)

    def frame(a, t, pm=None):
        pm = zero if pm is None else pm
        bg = 1 - pm
        if kind == "out":       # the whole scene, the sky (the top) darkest; the presenter keeps more of their light
            w = 1 - pm * PERSON_KEEPS
            darker = 1 - top * (1 - pm * PERSON_KEEPS) * SKY_DARKER.get(level, 0.0)
            rain_mask = 1 - 0.6 * pm
        elif kind == "win":     # the windows fully, the room darker as the weather worsens
            sk = sky * bg
            w = np.clip(sk + ROOM_DIM[level] * (1 - sk), 0, 1)
            darker = 1 - sk * SKY_DARKER.get(level, 0.0)
            rain_mask = sk
        else:
            w, darker, rain_mask = np.full((H, W), INDOOR_DIM[level], np.float32), 1.0, None
        w3 = w[..., None]
        a = a.astype(np.float32)
        grey = a.mean(-1, keepdims=True)
        gr = (grey + (a - grey) * sat) * bright * (1 - amt) + tint_v
        f = (a * (1 - w3) + gr * w3) * (darker[..., None] if isinstance(darker, np.ndarray) else darker)
        if parts and rain_mask is not None:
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
            r = (np.asarray(lay.filter(ImageFilter.GaussianBlur(0.5)), dtype=np.float32) / 255 * rain_mask)[..., None]
            f = f * (1 - r) + 225 * r
        for ft in flashes:      # a strike, a flicker, a second strike and a fading glow
            dt = t - ft
            if 0 <= dt < 0.45:
                k = 1.0 if dt < 0.05 else 0.35 if dt < 0.10 else 0.85 if dt < 0.16 else max(0.0, 0.6 - (dt - 0.16) * 2.2)
                if kind == "win":
                    glow, room = sky * bg * k * 0.9, 0.30 * k
                elif kind == "out":
                    glow, room = (0.25 + 0.45 * top) * (1 - 0.5 * pm) * k, 0.20 * k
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
    sky = masks(mask_png, (W, H)) if kind == "win" else None
    frame = frames((W, H), level, kind, sky, fps, flashes)
    outline = kind in ("out", "win")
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

    def read():
        buf = reader.stdout.read(size)
        return np.frombuffer(buf, np.uint8).reshape(H, W, 3) if len(buf) == size else None

    try:
        # Frames come in pairs: the outline worked out on each pair's first frame and the next pair's, the frame
        # between them given the blend of the two.
        cur, smooth = read(), None
        m_cur = person(cur, (W, H)) if (outline and cur is not None) else None
        while cur is not None:
            group = [cur] + [g for g in (read() for _ in range(MATTE_EVERY - 1)) if g is not None]
            nxt = read() if len(group) == MATTE_EVERY else None
            m_nxt = person(nxt, (W, H)) if (outline and nxt is not None) else None
            for j, a in enumerate(group):
                if m_cur is None:
                    pm = None
                else:
                    u = j / MATTE_EVERY if m_nxt is not None else 0.0
                    pm = m_cur * (1 - u) + m_nxt * u if u else m_cur
                    smooth = pm if smooth is None else smooth * SMOOTH + pm * (1 - SMOOTH)   # no flicker at the edge
                    pm = sky_through(a, smooth)
                try:
                    writer.stdin.write(frame(a, i / fps, pm).tobytes())
                except (BrokenPipeError, OSError):
                    nxt = None
                    break
                i += 1
            cur, m_cur = nxt, m_nxt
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
