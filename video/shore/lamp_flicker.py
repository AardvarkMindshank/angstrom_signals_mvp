# Candle flicker for the lamps: find the pixels that stay bright and warm in nearly every frame (lamps don't move;
# eyes, teeth and the presenter do), grow each lamp into a soft glow, and give each its own gentle random flicker.
import subprocess, sys, numpy as np, json
from scipy import ndimage
src, dst = sys.argv[1], sys.argv[2]
info = json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v","-show_entries","stream=width,height,r_frame_rate","-of","json",src]))["streams"][0]
W, H = info["width"], info["height"]; num, den = map(int, info["r_frame_rate"].split("/")); fps = num / den
# first pass on every 4th frame only (memory): which pixels stay bright and warm
n = int(subprocess.check_output(["ffprobe","-v","error","-count_frames","-select_streams","v","-show_entries","stream=nb_read_frames","-of","csv=p=0",src]).decode().strip())
raw = subprocess.run(["ffmpeg","-v","error","-i",src,"-vf","select=not(mod(n\\,4))","-vsync","0","-f","rawvideo","-pix_fmt","rgb24","-"],capture_output=True).stdout
sub = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
hot = np.zeros((H, W), np.float32)
for fr1 in sub:
    f1 = fr1.astype(np.float32)
    hot += ((f1.mean(axis=2) > 200) & ((f1[..., 0] - f1[..., 2]) > 25))
hot = (hot / len(sub)) > 0.95
del sub, raw
hot = ndimage.binary_opening(hot, iterations=1)
lab, k = ndimage.label(hot)
sizes = ndimage.sum(hot, lab, range(1, k + 1))
rng = np.random.default_rng(7)
t = np.arange(n) / fps
glow = np.zeros((k, H, W), np.float32); keep = []
for j in range(k):
    if sizes[j] < 6: continue
    m = (lab == j + 1).astype(np.float32)
    g = ndimage.gaussian_filter(ndimage.binary_dilation(m, iterations=int(max(8, np.sqrt(sizes[j]) * 3))).astype(np.float32), sigma=max(8, np.sqrt(sizes[j]) * 2.5))
    glow[len(keep)] = g / max(g.max(), 1e-6); keep.append(j)
glow = glow[:len(keep)]
def wobble():                                  # smooth noise plus the odd quick dip, like a candle
    x = rng.normal(0, 1, n + 30); x = ndimage.gaussian_filter1d(x, 2.2)[15:15 + n]; x /= max(np.abs(x).max(), 1e-6)
    dip = np.zeros(n); 
    for c in rng.choice(n, max(1, n // 45), replace=False): dip += -0.6 * np.exp(-((np.arange(n) - c) / 1.5) ** 2)
    return 0.28 * x + 0.22 * dip
waves = np.array([wobble() for _ in keep])     # one per lamp
out = subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",f"{num}/{den}","-i","-","-i",src,
    "-map","0:v","-map","1:a?","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p","-c:a","copy",dst], stdin=subprocess.PIPE)
inp = subprocess.Popen(["ffmpeg","-v","error","-i",src,"-f","rawvideo","-pix_fmt","rgb24","-"], stdout=subprocess.PIPE)
size = W * H * 3
for i in range(n):
    buf = inp.stdout.read(size)
    if len(buf) < size: break
    fi = np.frombuffer(buf, np.uint8).reshape(H, W, 3).astype(np.float32)
    if len(keep):
        fi *= (1 + np.tensordot(waves[:, i], glow, axes=1))[..., None]
    out.stdin.write(np.clip(fi, 0, 255).astype(np.uint8).tobytes())
inp.stdout.close(); inp.wait(); out.stdin.close(); out.wait()
print("lamps", len(keep), "frames", n)
