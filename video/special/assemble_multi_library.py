"""📢 Puts a double act's openings and endings into the specials' library (1 Dec 2026), from the two-person talking
model's clips (WaveSpeed InfiniteTalk Multi: both characters animated together, a voice each).

For each clip: finds where each line is spoken (by the pauses in its sound), so the words on screen match, trims the
silence at the end, and makes the Cat 10% louder. Writes <out>/<pair>/<clip>.mp4 and <out>/<pair>/clips.json.

    python video/special/assemble_multi_library.py <clips dir> <out dir> <pair> [<voice run on the reports branch>]
    (with the voice run, a clip where both speak is timed from the two lines' own lengths, as the model plays them
    one after the other; pauses inside a line can't then be mistaken for the change of speaker)
    (<clips dir> has <pair>_<clip>_1.mp4 or ws_<clip>_1.mp4 for the bridge's first two)
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
GAIN = {"cat": 1.10}
TAIL = 0.6


def spec_lines(pair: str) -> dict:
    """{clip: [(who, text)]} in speaking order, from the pair's recording plan."""
    out = {}
    spec = json.loads((HERE / "avatar_lab" / f"special_{pair}_library.json").read_text())
    for j in spec["jobs"]:
        if "speak" in j:
            clip, who = j["id"][4:].rsplit("_", 1)
            out.setdefault(clip, []).append((who, j["speak"]))
    return out


def speech(path: Path) -> list[tuple[float, float]]:
    """The spoken stretches: [(start, end)] seconds."""
    err = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-af", "silencedetect=n=-38dB:d=0.25", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    total = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]))
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    out, t = [], 0.0
    for s, e in zip(starts, ends + [total] * (len(starts) - len(ends))):
        if s > t + 0.05:
            out.append((t, s))
        t = e
    if t < total - 0.05:
        out.append((t, total))
    return out or [(0.0, total)]


def split(parts: list[tuple[float, float]], n: int) -> list[tuple[float, float]]:
    """Group the spoken stretches into n lines, cutting at the n-1 longest pauses."""
    if n <= 1:
        return [(parts[0][0], parts[-1][1])]
    if len(parts) < n:                     # no clear pause: share the time out evenly
        a, b = parts[0][0], parts[-1][1]
        step = (b - a) / n
        return [(a + i * step, a + (i + 1) * step) for i in range(n)]
    gaps = sorted(range(1, len(parts)), key=lambda i: parts[i][0] - parts[i - 1][1], reverse=True)[:n - 1]
    cuts, out, a = sorted(gaps), [], 0
    for c in cuts + [len(parts)]:
        out.append((parts[a][0], parts[c - 1][1]))
        a = c
    return out


def wav_seconds(run: str, clip: str, who: str) -> float | None:
    import tempfile
    try:
        data = subprocess.run(["git", "show", f"origin/reports:avatar_lab/{run}/avatar_lab/say_{clip}_{who}.wav"],
                              capture_output=True, check=True).stdout
    except subprocess.CalledProcessError:
        return None
    tmp = Path(tempfile.mkdtemp()) / "a.wav"
    tmp.write_bytes(data)
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(tmp)]))


def main(src: Path, dst: Path, pair: str, run: str | None = None) -> None:
    lines = spec_lines(pair)
    (dst / pair).mkdir(parents=True, exist_ok=True)
    timings = {}
    for clip, said in lines.items():
        f = src / f"{pair}_{clip}_1.mp4"
        if not f.exists():
            f = src / f"ws_{clip}_1.mp4"
        if not f.exists():
            print(f"Missing: {pair} {clip}")
            continue
        spans = split(speech(f), len(said))
        if run and len(said) > 1:
            secs = [wav_seconds(run, clip, w) for w, _ in said]
            if all(secs):
                t, spans = spans[0][0], []
                for d in secs:
                    spans.append((t, t + d))
                    t += d
        end = round(spans[-1][1] + TAIL, 2)
        gain = max(GAIN.get(w, 1.0) for w, _ in said)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-t", str(end), "-af", f"volume={gain}",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        str(dst / pair / f"{clip}.mp4")], check=True)
        timings[clip] = {"lines": [{"who": w, "text": t, "start": round(a, 2), "end": round(b, 2)}
                                   for (w, t), (a, b) in zip(said, spans)]}
        print(pair, clip, end, [(round(a, 1), round(b, 1)) for a, b in spans])
    (dst / pair / "clips.json").write_text(json.dumps(timings, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
