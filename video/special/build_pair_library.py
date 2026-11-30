"""📢 Builds a double act's opening and ending clips for the breaking-news specials (30 Nov 2026), from an avatar-lab run
of video/avatar_lab/special_<pair>_library.json: each speaker's line was animated on a close crop of them alone, and is
pasted here into the silent two-shot through a cut-out of the character (head and chest only), so only the speaker's
mouth moves and the sea and sky all come from the one background clip. Writes <pair>_<clip>.mp4 and clips.json (each
clip's lines and timings, for the words on screen).

    python video/special/build_pair_library.py <dir>   # needs idle_bridge_1.mp4, seg_cap.png, seg_cat.png (rembg cut-outs
    of the two crops), clip_<line>_1.mp4 and say_<line>.wav for each line
"""
import json, subprocess, sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter

d = Path(sys.argv[1])
BOX = {"cap": (260, 0), "cat": (640, 40)}
for who in BOX:
    m = Image.open(d / f"seg_{who}.png").convert("L").resize((480, 640))
    m = m.point(lambda v: 255 if v > 60 else 0).filter(ImageFilter.MaxFilter(31)).filter(ImageFilter.GaussianBlur(9))
    # The model sometimes writes made-up captions near the bottom: only take the head and chest (the rest stays still).
    cut = Image.new("L", (480, 640), 0); ImageDraw.Draw(cut).rectangle((0, 0, 480, {"cap": 430, "cat": 410}[who]), fill=255)
    cut = cut.filter(ImageFilter.GaussianBlur(18))
    m = ImageChops.multiply(m, cut)
    m.save(d / f"mask2_{who}.png")

TIMES = {}
TEXTS = {}
spec = Path(__file__).resolve().parents[1] / "avatar_lab" / "special_bridge_library.json"
for j in json.loads(spec.read_text())["jobs"] if spec.exists() else []:
    if "speak" in j:
        TEXTS[j["id"][4:]] = j["speak"]

def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]))

def build(name, parts):
    """parts: [line ids in order]; gap 0.35 s between and 0.6 s tail.
    The still has the Captain grinning with his mouth open, and the silent clip closes it in its first half second. So
    when the Captain speaks first, his talking clip starts on the very first frame (it starts from the same grin); when
    the Cat speaks first, the silent clip is joined after the Captain has closed his mouth."""
    cap_first = parts[0].endswith("_cap")
    start, t = (0.0, 0.0) if cap_first else (0.7, 0.4)
    ins, filt, aud = ["-ss", str(start), "-i", str(d / "idle_bridge_1.mp4")], [], []
    filt.append("[0:v]scale=1392:752,setsar=1[bg0]")
    last = "bg0"
    for k, line in enumerate(parts):
        who = line.rsplit("_", 1)[1]
        n = 1 + 3 * k
        ins += ["-i", str(d / f"clip_{line}_1.mp4"), "-loop", "1", "-i", str(d / f"mask2_{who}.png"), "-i", str(d / f"say_{line}.wav")]
        L = dur(d / f"say_{line}.wav")
        filt.append(f"[{n}:v]scale=480:640,setsar=1,format=rgba,setpts=PTS-STARTPTS+{t}/TB[c{k}]")
        filt.append(f"[{n+1}:v]format=gray,setpts=PTS-STARTPTS+{t}/TB[m{k}]")
        filt.append(f"[c{k}][m{k}]alphamerge[a{k}]")
        x, y = BOX[who]
        filt.append(f"[{last}][a{k}]overlay={x}:{y}:eof_action=pass:enable='between(t,{t},{t+L-0.04})'[bg{k+1}]")
        last = f"bg{k+1}"
        gain = 1.10 if who == "cat" else 1.0             # the Cat 10% louder (Angus, 30 Nov 2026)
        filt.append(f"[{n+2}:a]volume={gain},adelay={int(t*1000)}|{int(t*1000)}[s{k}]")
        aud.append(f"[s{k}]")
        TIMES.setdefault(name, {"lines": []})["lines"].append({"who": who, "text": TEXTS.get(line, ""), "start": round(t, 3), "end": round(t + L, 3)})
        t += L + 0.35
    end = round(t - 0.35 + 0.6, 2)
    filt.append(f"{''.join(aud)}amix=inputs={len(aud)}:duration=longest:normalize=0,apad[a]")
    out = d / f"bridge_{name}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(filt), "-map", f"[{last}]", "-map", "[a]",
                    "-t", str(end), "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(out)], check=True)
    print(out.name, end)

for name, parts in {"open1": ["open1_cap"], "open2": ["open2_cat"], "open3": ["open3_cap"], "open4": ["open4_cap", "open4_cat"],
                    "end1": ["end1_cap"], "end2": ["end2_cat"], "end3": ["end3_cap"], "end4": ["end4_cat"]}.items():
    build(name, parts)

(d / "clips.json").write_text(json.dumps(TIMES, indent=1))
print("clips.json", len(TIMES))
