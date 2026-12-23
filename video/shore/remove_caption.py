# Remove made-up caption text from the bottom of a clip: where a pixel turns white and grey (text) and differs from the
# clean first frame, put back the first frame's pixel (the sacks and floor behind it don't move).
import subprocess, sys, numpy as np, json
from scipy import ndimage
src, dst = sys.argv[1], sys.argv[2]
info = json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v","-show_entries","stream=width,height,r_frame_rate","-of","json",src]))["streams"][0]
W, H = info["width"], info["height"]; num, den = map(int, info["r_frame_rate"].split("/"))
inp = subprocess.Popen(["ffmpeg","-v","error","-i",src,"-f","rawvideo","-pix_fmt","rgb24","-"], stdout=subprocess.PIPE)
out = subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",f"{num}/{den}","-i","-","-i",src,
    "-map","0:v","-map","1:a?","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p","-c:a","copy",dst], stdin=subprocess.PIPE)
size = W * H * 3; clean = None; y0 = int(H * 0.6); n = 0
while True:
    buf = inp.stdout.read(size)
    if len(buf) < size: break
    f = np.frombuffer(buf, np.uint8).reshape(H, W, 3).copy()
    if clean is None: clean = f.copy()
    b = f[y0:].astype(int)
    text = (b.min(axis=2) > 150) & ((b.max(axis=2) - b.min(axis=2)) < 60) & (np.abs(b - clean[y0:].astype(int)).mean(axis=2) > 30)
    # the whole caption band, not just the letters (letters alone leave a ghost): rows where text shows, widened
    rows = np.where(text.sum(axis=1) > 3)[0]
    band = np.zeros(text.shape, np.float32)
    if len(rows):
        band[max(0, rows.min() - 10):rows.max() + 11] = 1
    soft = ndimage.gaussian_filter1d(band, 5, axis=0)[..., None]
    f[y0:] = (b * (1 - soft) + clean[y0:] * soft).astype(np.uint8)
    out.stdin.write(f.tobytes()); n += 1
inp.stdout.close(); inp.wait(); out.stdin.close(); out.wait(); print("frames", n)
