"""Instagram carousel for a release (8 Dec 2026): 1080 x 1350 slides made from releases/releases.json and phone
stills of the app (video/release_stills.js, the release-stills workflow).

Slide 1 is the logo and the release's summary, then one slide per highlight (its title, its words and the matching
phone still), then the beta invitation. Which still goes with which highlight is the release's
social.carousel list (a still's name per highlight, e.g. "mentions", or "picture" for the release's own picture); a highlight without one gets words only.

    python3 video/carousel.py --version 2026.12.2 --stills <folder of phone stills> --out <folder>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
BRAND = ROOT / "assets" / "brand"
W, H = 1080, 1350
NAVY, NAVY2, IVORY = (6, 26, 50), (12, 44, 80), (248, 247, 242)
GOLD, TEAL = (232, 189, 84), (0, 205, 187)
PAD = 84


def font(weight: int, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(BRAND / f"Manrope-{weight}.woff"), size)


def _day(iso: str) -> str:
    from datetime import date
    try:
        d = date.fromisoformat(iso)
        return f"{d.day} {d.strftime('%B %Y')}"
    except ValueError:
        return iso


def _en(v) -> str:
    return str(v.get("en") or "") if isinstance(v, dict) else str(v or "")


def background() -> Image.Image:
    """Navy, a little lighter at the top, with a soft teal glow low on the right."""
    im = Image.new("RGB", (W, H), NAVY)
    top = Image.new("RGB", (W, H), NAVY2)
    mask = Image.linear_gradient("L").resize((W, H)).point(lambda v: 255 - v)
    im = Image.composite(top, im, mask)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse((W * 0.45, H * 0.55, W * 1.35, H * 1.25), fill=70)
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    return Image.composite(Image.new("RGB", (W, H), (0, 90, 96)), im, glow)


def wrap(draw: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=f) <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    return lines + ([line] if line else [])


def text_block(draw, xy, text, f, width, fill, gap=1.25) -> int:
    """Draws wrapped text; returns the y below it."""
    x, y = xy
    step = int(f.size * gap)
    for line in wrap(draw, text, f, width):
        draw.text((x, y), line, font=f, fill=fill)
        y += step
    return y


def mark(im: Image.Image, size: int = 72) -> None:
    icon = Image.open(BRAND / "app-icon-dark.png").convert("RGBA").resize((size, size), Image.LANCZOS)
    im.paste(icon, (W - PAD - size, PAD - 10), icon)


def kicker(draw, text: str) -> None:
    draw.text((PAD, PAD), text.upper(), font=font(700, 26), fill=GOLD)


def phone(still: Path, top: int, focus: str = "top") -> Image.Image:
    """The still in a rounded phone frame bleeding off the slide's bottom edge; a band of it ("370-800") is shown
    zoomed in, as wide as the slide allows, so its words can be read."""
    shot = Image.open(still).convert("RGB")
    if focus.startswith("picture"):                # the release's own picture, whole or a "x0,y0,x1,y1" part of it,
        box = focus.partition("@")[2]               # as a card (20 Dec 2026)
        if box:
            shot = shot.crop(tuple(int(v) for v in box.split(",")))
        focus = "0-0"
    width = W - 2 * PAD - 28 if "-" in focus else 600
    scale = width / shot.width
    shot = shot.resize((width, int(shot.height * scale)), Image.LANCZOS)  # noqa: the still is 3x, so a zoom stays sharp
    visible = H - top + 40
    if "-" in focus and focus != "0-0":                # "370-800": that band of the phone screen (in its 844 points)
        a, b = (int(v) for v in focus.split("-"))
        k = shot.height / 844
        shot = shot.crop((0, int(a * k), width, min(shot.height, int(b * k))))
    elif focus == "center" and shot.height > visible:
        y0 = max(0, min(shot.height - visible, shot.height // 2 - visible // 2))
        shot = shot.crop((0, y0, width, y0 + visible))
    border = 14
    frame = Image.new("RGBA", (width + 2 * border, shot.height + 2 * border), (0, 0, 0, 0))
    m = Image.new("L", frame.size, 0)
    radius = 40 if "-" in focus else 64
    ImageDraw.Draw(m).rounded_rectangle((0, 0, frame.width - 1, frame.height - 1), radius=radius, fill=255)
    frame.paste(Image.new("RGBA", frame.size, (20, 24, 32, 255)), (0, 0), m)
    inner = Image.new("L", shot.size, 0)
    ImageDraw.Draw(inner).rounded_rectangle((0, 0, shot.width - 1, shot.height - 1), radius=radius - 12, fill=255)
    frame.paste(shot, (border, border), inner)
    return frame


def drop(im: Image.Image, frame: Image.Image, x: int, y: int) -> None:
    shadow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sm = Image.new("L", im.size, 0)
    ImageDraw.Draw(sm).rounded_rectangle((x + 10, y + 30, x + frame.width - 10, y + frame.height + 30), radius=64, fill=150)
    sm = sm.filter(ImageFilter.GaussianBlur(36))
    im.paste((0, 0, 0), (0, 0), sm)
    im.paste(frame, (x, y), frame)


def cover(rel: dict) -> Image.Image:
    im = background()
    d = ImageDraw.Draw(im)
    logo = Image.open(BRAND / "full-dark-tight.png").convert("RGBA")
    lw = 620
    logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)
    im.paste(logo, ((W - lw) // 2, 150), logo)
    y = 150 + logo.height + 90
    f = font(800, 80)
    for line in ("What's new", f"in {rel['version']}"):
        d.text(((W - d.textlength(line, font=f)) // 2, y), line, font=f, fill=IVORY if line == "What's new" else GOLD)
        y += 98
    y += 40
    for line in wrap(d, _en(rel.get("summary")), font(500, 38), W - 2 * PAD - 60):
        fb = font(500, 38)
        d.text(((W - d.textlength(line, font=fb)) // 2, y), line, font=fb, fill=(*IVORY, ))
        y += 52
    f = font(700, 30)
    tw = d.textlength("Swipe", font=f)
    x0 = (W - tw - 44) // 2
    d.text((x0, H - 130), "Swipe", font=f, fill=TEAL)
    ax, ay = x0 + tw + 14, H - 130 + 21          # an arrow drawn, not typed: the font has no arrow
    d.line((ax, ay, ax + 28, ay), fill=TEAL, width=4)
    d.line((ax + 18, ay - 10, ax + 29, ay, ax + 18, ay + 10), fill=TEAL, width=4, joint="curve")
    return im


def feature(rel: dict, n: int, total: int, h: dict, pics: list[tuple[Path, str]]) -> Image.Image:
    im = background()
    d = ImageDraw.Draw(im)
    kicker(d, f"What's new · {rel['version']}")   # no "2/5": Instagram's dots count the cover and the end too
    mark(im)
    y = text_block(d, (PAD, PAD + 70), _en(h.get("title")).replace("'", "’"), font(800, 62), W - 2 * PAD, IVORY, 1.15)
    text = _en(h.get("text")).replace("ⓘ", "The (i) button").replace("'", "’")
    items = [x.strip().rstrip(".") for x in text.split(";")]
    if not pics and len(items) > 2:                  # a list with no picture (e.g. new signals): one line each, larger
        items[-1] = items[-1].removeprefix("and ").strip()
        lead, _, first = items[0].partition(": ") if ": " in items[0] else ("", "", items[0])
        if lead:
            y = text_block(d, (PAD, y + 22), lead + ":", font(500, 34), W - 2 * PAD, (214, 220, 230), 1.4)
        y += 40
        for item in [first] + items[1:]:
            d.ellipse((PAD, y + 22, PAD + 16, y + 38), fill=GOLD)
            y = text_block(d, (PAD + 44, y), item[0].upper() + item[1:], font(700, 42), W - 2 * PAD - 44, IVORY, 1.25) + 30
        return im
    y = text_block(d, (PAD, y + 22), text, font(500, 34), W - 2 * PAD, (214, 220, 230), 1.4)
    if pics and rel.get("date") and pics[0][0].name != "logo.png":   # live numbers on a public post carry their date
        y = text_block(d, (PAD, y + 6), f"The app on {_day(rel['date'])}", font(500, 26), W - 2 * PAD, (150, 162, 180), 1.3)
    still = pics[0][0] if pics else None
    if still and still.name == "logo.png":           # the brand itself is the picture
        logo = Image.open(BRAND / "full-dark-tight.png").convert("RGBA")
        lw = 640
        logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)
        im.paste(logo, ((W - lw) // 2, max(y + 80, 600)), logo)
    else:
        top = max(y + 50, 520)
        frames = [phone(p, top, f) for p, f in pics if p.is_file()]
        total = sum(fr.height for fr in frames) + 34 * (len(frames) - 1)
        room = H - 70 - top
        if frames and total < room and all("-" in f or f.startswith("picture") for _, f in pics):   # short cards sit in the middle of the space
            top += (room - total) // 2
        for fr in frames:                            # one card each, stacked
            if top >= H - 60:
                break
            drop(im, fr, (W - fr.width) // 2, top)
            top += fr.height + 34
    return im


def closing(rel: dict) -> Image.Image:
    im = background()
    d = ImageDraw.Draw(im)
    icon = Image.open(BRAND / "app-icon-dark.png").convert("RGBA").resize((220, 220), Image.LANCZOS)
    im.paste(icon, ((W - 220) // 2, 230), icon)
    y = 530
    for text, f, fill in (("Free during the beta", font(800, 68), IVORY), ("30 founding seats", font(800, 68), GOLD)):
        d.text(((W - d.textlength(text, font=f)) // 2, y), text, font=f, fill=fill)
        y += 92
    y += 30
    for line in wrap(d, "Founding testers get 50% off their first year if they stay on after the beta.", font(500, 36), W - 2 * PAD - 80):
        f = font(500, 36)
        d.text(((W - d.textlength(line, font=f)) // 2, y), line, font=f, fill=(214, 220, 230))
        y += 50
    y += 50
    label, f = "Apply: link in bio", font(800, 40)
    bw = int(d.textlength(label, font=f)) + 100
    d.rounded_rectangle(((W - bw) // 2, y, (W + bw) // 2, y + 96), radius=48, fill=TEAL)
    d.text(((W - d.textlength(label, font=f)) // 2, y + 22), label, font=f, fill=NAVY)
    note = "For information only. Not financial advice."   # as the posts say it
    fn = font(500, 26)
    d.text(((W - d.textlength(note, font=fn)) // 2, H - 110), note, font=fn, fill=(150, 162, 180))
    return im


def build(version: str, stills: Path, out: Path) -> list[Path]:
    data = json.loads((ROOT / "releases" / "releases.json").read_text())
    rel = next(r for r in data["releases"] if r["version"] == version)
    plan = (rel.get("social") or {}).get("carousel") or []
    hl = rel.get("highlights") or []
    out.mkdir(parents=True, exist_ok=True)
    slides = [cover(rel)]
    for i, h in enumerate(hl):
        pics = []
        for part in (plan[i] if i < len(plan) else "").split("+"):   # "snapshot:0-56+chat:320-480": cards stacked
            name, _, focus = part.partition(":")
            if name == "picture" and rel.get("image"):  # the release's own picture, e.g. the map (20 Dec 2026)
                pics.append((ROOT / rel["image"], "picture" + (f"@{focus}" if focus else "")))
            elif name:
                pics.append((stills / f"{name}.png", focus or "top"))
        gone = [p.name for p, _f in pics if not p.is_file() and p.name != "logo.png"]
        if gone:                                     # a failed still must stop the run, not post a slide without it
            raise SystemExit(f"Carousel: missing still(s) for highlight {i + 1}: {', '.join(gone)}")
        slides.append(feature(rel, i + 1, len(hl), h, pics))
    slides.append(closing(rel))
    paths = []
    for i, s in enumerate(slides, 1):
        p = out / f"MarketNavi-{version}-{i}.jpg"
        s.convert("RGB").save(p, quality=92)
        paths.append(p)
    return paths


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--stills", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for p in build(a.version, Path(a.stills), Path(a.out)):
        print(p)
