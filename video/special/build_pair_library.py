"""📢 Builds a double act's opening and ending clips for the breaking-news specials (30 Nov 2026), from an avatar-lab run
of video/avatar_lab/special_<pair>_library.json: each speaker's line was animated on a close crop of them alone, and is
pasted here into the silent two-shot through a cut-out of the character (head and chest only), so only the speaker's
mouth moves and the background all comes from the one silent clip. Writes <pair>_<clip>.mp4 and clips.json (each
clip's lines and timings, for the words on screen).

    python video/special/build_pair_library.py <dir> [pair]    # pair: bridge (default), chartroom or galley
    <dir> needs idle_<pair>_1.mp4 (idle_bridge_1.mp4), seg_<pair>_<who>.png (rembg cut-outs of the crops; the bridge's
    are seg_cap.png and seg_cat.png), clip_<line>_1.mp4 and say_<line>.wav for each line.
"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

# Where each speaker's crop sits in the 1392 x 752 two-shot (its top-left; every crop is 480 x 640), how far down the
# cut-out reaches (head and chest; the model sometimes writes made-up captions lower down), and who, if anyone, has
# their mouth open in the still (the silent clip closes it in its first half second).
PAIRS = {
    "bridge": {"box": {"cap": (260, 0), "cat": (640, 40)}, "cut": {"cap": 430, "cat": 410}, "open_mouth": "cap"},
    "chartroom": {"box": {"cap": (230, 0), "nav": (700, 40)}, "cut": {"cap": 440, "nav": 420}, "open_mouth": None},
    "galley": {"box": {"deck": (340, 0), "cook": (750, 20)}, "cut": {"deck": 420, "cook": 430}, "open_mouth": None},
}
GAIN = {"cat": 1.10}             # the Cat 10% louder (Angus, 30 Nov 2026)
# How far the cut-out reaches past the character's outline: the Cook sways a lot in the silent clip, and a tight
# cut-out let his silent self show beside the speaking one (30 Nov 2026).
GROW = {"cook": 101}

d = Path(sys.argv[1])
pair = sys.argv[2] if len(sys.argv) > 2 else "bridge"
P = PAIRS[pair]
idle = d / f"idle_{pair}_1.mp4"


def seg(who):
    p = d / f"seg_{pair}_{who}.png"
    return p if p.exists() else d / f"seg_{who}.png"


for who in P["box"]:
    m = Image.open(seg(who)).convert("L").resize((480, 640))
    m = m.point(lambda v: 255 if v > 60 else 0).filter(ImageFilter.MaxFilter(GROW.get(who, 31))).filter(ImageFilter.GaussianBlur(9))
    cut = Image.new("L", (480, 640), 0)
    ImageDraw.Draw(cut).rectangle((0, 0, 480, P["cut"][who]), fill=255)
    m = ImageChops.multiply(m, cut.filter(ImageFilter.GaussianBlur(18)))
    m.save(d / f"mask2_{pair}_{who}.png")

TIMES = {}
TEXTS = {}
spec = Path(__file__).resolve().parents[1] / "avatar_lab" / f"special_{pair}_library.json"
for j in json.loads(spec.read_text())["jobs"] if spec.exists() else []:
    if "speak" in j:
        TEXTS[j["id"][4:]] = j["speak"]
LINES = {}
for line in TEXTS:
    clip = line.rsplit("_", 1)[0]
    LINES.setdefault(clip, []).append(line)


def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]))


def build(name, parts):
    """parts: [line ids in order]; 0.35 s between, 0.6 s tail. A speaker whose mouth is open in the still starts on
    the very first frame (their clip starts from the same face); otherwise the silent clip is joined after its first
    0.7 s, once everyone's mouth has settled closed."""
    first_open = parts[0].rsplit("_", 1)[1] == P["open_mouth"]
    start, t = (0.0, 0.0) if first_open else (0.7, 0.4)
    ins, filt, aud = ["-ss", str(start), "-i", str(idle)], [], []
    filt.append("[0:v]scale=1392:752,setsar=1[bg0]")
    last = "bg0"
    for k, line in enumerate(parts):
        who = line.rsplit("_", 1)[1]
        n = 1 + 3 * k
        ins += ["-i", str(d / f"clip_{line}_1.mp4"), "-loop", "1", "-i", str(d / f"mask2_{pair}_{who}.png"),
                "-i", str(d / f"say_{line}.wav")]
        L = dur(d / f"say_{line}.wav")
        filt.append(f"[{n}:v]scale=480:640,setsar=1,format=rgba,setpts=PTS-STARTPTS+{t}/TB[c{k}]")
        filt.append(f"[{n+1}:v]format=gray,setpts=PTS-STARTPTS+{t}/TB[m{k}]")
        filt.append(f"[c{k}][m{k}]alphamerge[a{k}]")
        x, y = P["box"][who]
        filt.append(f"[{last}][a{k}]overlay={x}:{y}:eof_action=pass:enable='between(t,{t},{t+L-0.04})'[bg{k+1}]")
        last = f"bg{k+1}"
        filt.append(f"[{n+2}:a]volume={GAIN.get(who, 1.0)},adelay={int(t*1000)}|{int(t*1000)}[s{k}]")
        aud.append(f"[s{k}]")
        TIMES.setdefault(name, {"lines": []})["lines"].append(
            {"who": who, "text": TEXTS.get(line, ""), "start": round(t, 3), "end": round(t + L, 3)})
        t += L + 0.35
    end = round(t - 0.35 + 0.6, 2)
    filt.append(f"{''.join(aud)}amix=inputs={len(aud)}:duration=longest:normalize=0,apad[a]")
    out = d / f"{pair}_{name}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(filt), "-map", f"[{last}]", "-map", "[a]",
                    "-t", str(end), "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(out)], check=True)
    print(out.name, end)


for name in sorted(LINES, key=lambda c: (not c.startswith("open"), c)):
    order = [ln for ln in TEXTS if ln.rsplit("_", 1)[0] == name]          # the spec's own order
    build(name, order)
(d / f"clips_{pair}.json").write_text(json.dumps(TIMES, indent=1))
print(f"clips_{pair}.json", len(TIMES))
