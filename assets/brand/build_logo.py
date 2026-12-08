"""MarketNavi logo set, option B2 (approved 8 Dec 2026): gold sails on teal and gold waves, a rising teal price line
with an arrow sweeping across them, and three solid candles (up, down, up) behind the line. The favicon and the
small "simple" mark keep only the sail and the arrow, so they stay crisp at 16 px.

The gaps around the line and the candles are cut out (an SVG mask), not painted navy, so every mark works on any
background. Run from this folder:

    python build_logo.py

It rewrites the SVGs and PNGs here and copies the right files into the app (web/public, static/icons), the website,
the company site and assets/. Needs Playwright (to turn SVG into PNG), fontTools and Pillow.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
NAVY, IVORY, RED, WHITE = "#061A32", "#F8F7F2", "#E34B55", "#FFFFFF"
DARK = {"gold": "#E8BD54", "teal": "#00CDBB", "ink": IVORY, "ai": "#00CDBB"}       # artwork for a dark surface
LIGHT = {"gold": "#C69420", "teal": "#007F73", "ink": NAVY, "ai": "#007F73"}       # artwork for a light surface

SAIL = ("M228 90 C230 190 175 320 77 405 C139 387 185 378 204 365 C232 280 251 180 228 90 Z "
        "M248 67 C339 150 395 255 409 350 C344 331 291 344 245 370 C285 280 291 173 248 67 Z")
WAVE_GOLD = "M36 414 C152 433 286 335 452 370 C325 356 182 462 36 414 Z"
WAVE_TEAL = "M45 438 C153 463 295 353 449 408 C318 377 169 485 45 438 Z"
LINE = "76,308 174,236 234,272 324,158 378,196 452,98"             # the price line, in the sails' units
ARROW = "M484 56 L416 82 L468 134 Z"
# candles (x, wick top, wick bottom, body top, body bottom, colour key), already moved down-left as approved
CANDLES = [(318, 200, 354, 228, 324, "teal"), (388, 152, 324, 174, 286, "red"), (458, 120, 292, 148, 248, "teal")]
CW, WICK, GAP = 44, 10, 7          # candle body width, wick width, cut-out around a candle
LINE_W, LINE_GAP = 28, 11           # line width, cut-out each side of the line
BOX = F_BOX = None                 # bounding boxes (x, y, w, h), measured by main() before anything is drawn

# the simple mark (favicon): bolder shapes on a 512 grid
F_SAIL = "M220 40 C340 150 390 290 400 400 L100 400 C210 290 250 170 220 40 Z"
F_LINE = "50,360 190,250 270,300 430,120"
F_ARROW = "M490 50 L350 90 L450 190 Z"
F_WAVE = "M40 440 C170 480 320 410 480 440 L480 490 C320 460 170 530 40 490 Z"


def _knock_line(points: str, width: float, arrow: str, arrow_edge: float) -> str:
    """Black (cut) shapes for a mask: the line, `width` wide, and the arrow with an edge round it."""
    return (f'<polyline points="{points}" fill="none" stroke="#000" stroke-width="{width}" stroke-linejoin="round" '
            f'stroke-linecap="round"/><path d="{arrow}" fill="#000" stroke="#000" stroke-width="{arrow_edge}" '
            'stroke-linejoin="round"/>')


def mark_body(c: dict, uid: str) -> str:
    """The full B2 mark (512 units), with cut-outs instead of painted outlines."""
    cut_candles = "".join(f'<rect x="{x - CW / 2 - GAP}" y="{bt - GAP}" width="{CW + 2 * GAP}" height="{bb - bt + 2 * GAP}" '
                          f'rx="8" fill="#000"/>' for x, _, _, bt, bb, _ in CANDLES)
    line_cut = _knock_line(LINE, LINE_W + 2 * LINE_GAP, ARROW, 2 * LINE_GAP)
    candles = "".join(f'<rect x="{x - WICK / 2}" y="{t}" width="{WICK}" height="{b - t}" rx="3" fill="{RED if k == "red" else c["teal"]}"/>'
                      f'<rect x="{x - CW / 2}" y="{bt}" width="{CW}" height="{bb - bt}" rx="5" fill="{RED if k == "red" else c["teal"]}"/>'
                      for x, t, b, bt, bb, k in CANDLES)
    return (f'<defs><mask id="s{uid}" maskUnits="userSpaceOnUse" x="-50" y="-50" width="612" height="612">'
            f'<rect x="-50" y="-50" width="612" height="612" fill="#fff"/>{cut_candles}{line_cut}</mask>'
            f'<mask id="c{uid}" maskUnits="userSpaceOnUse" x="-50" y="-50" width="612" height="612">'
            f'<rect x="-50" y="-50" width="612" height="612" fill="#fff"/>{line_cut}</mask></defs>'
            f'<g mask="url(#s{uid})"><path fill="{c["gold"]}" d="{SAIL}"/><path fill="{c["gold"]}" d="{WAVE_GOLD}"/>'
            f'<path fill="{c["teal"]}" d="{WAVE_TEAL}"/></g>'
            f'<g mask="url(#c{uid})">{candles}</g>'
            f'<polyline points="{LINE}" fill="none" stroke="{c["teal"]}" stroke-width="{LINE_W}" stroke-linejoin="round" '
            f'stroke-linecap="round"/><path d="{ARROW}" fill="{c["teal"]}"/>')


def simple_body(c: dict, uid: str) -> str:
    """Sail, wave and arrow only (favicon, notification badge)."""
    cut = _knock_line(F_LINE, 110, F_ARROW, 24)
    return (f'<defs><mask id="f{uid}" maskUnits="userSpaceOnUse" x="-50" y="-50" width="612" height="612">'
            f'<rect x="-50" y="-50" width="612" height="612" fill="#fff"/>{cut}</mask></defs>'
            f'<path fill="{c["gold"]}" d="{F_SAIL}" mask="url(#f{uid})"/>'
            f'<polyline points="{F_LINE}" fill="none" stroke="{c["teal"]}" stroke-width="64" stroke-linejoin="round" '
            f'stroke-linecap="round"/><path d="{F_ARROW}" fill="{c["teal"]}"/>'
            f'<path fill="{c["teal"]}" d="{F_WAVE}" mask="url(#f{uid})"/>')


def placed(body: str, box, cx: float, cy: float, size: float) -> str:
    """`body` scaled so its longer side is `size`, centred on (cx, cy)."""
    x, y, w, h = box
    k = size / max(w, h)
    return f'<g transform="translate({cx - (x + w / 2) * k:.2f} {cy - (y + h / 2) * k:.2f}) scale({k:.4f})">{body}</g>'


def svg(w, h, inner, label="MarketNavi.ai") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{label}"><title>{label}</title>{inner}</svg>')


# ---- lettering (Montserrat Bold, outlined) -------------------------------------------------------------------
F = TTFont(str(HERE / "Montserrat-Bold.ttf"))
GS, CM, UPM = F.getGlyphSet(), F.getBestCmap(), F["head"].unitsPerEm


def text(s: str, size: float, spacing: float = 0.0):
    k, x, out = size / UPM, 0.0, []
    for ch in s:
        n = CM[ord(ch)]
        pen = SVGPathPen(GS)
        GS[n].draw(TransformPen(pen, (k, 0, 0, -k, x, 0)))
        out.append(pen.getCommands())
        x += GS[n].width * k + spacing * size
    return " ".join(out), x


def wordmark(c: dict, size: float, x: float, y: float, centre: bool = False) -> tuple[str, float]:
    a, wa = text("MarketNavi", size)
    b, wb = text(".ai", size)
    x0 = x - (wa + wb) / 2 if centre else x
    return (f'<g transform="translate({x0:.1f} {y:.1f})"><path fill="{c["ink"]}" d="{a}"/>'
            f'<path fill="{c["ai"]}" transform="translate({wa:.1f} 0)" d="{b}"/></g>'), wa + wb


def tagline(c: dict, size: float, x: float, y: float, centre: bool = False) -> tuple[str, float]:
    t, w = text("AI-POWERED MARKET NAVIGATION", size, spacing=0.02)
    x0 = x - w / 2 if centre else x
    return f'<g transform="translate({x0:.1f} {y:.1f})"><path fill="{c["ink"]}" d="{t}"/></g>', w


# ---- the set -------------------------------------------------------------------------------------------------
def mark(c, uid, size=512):
    return svg(size, size, placed(mark_body(c, uid), BOX, size / 2, size / 2, size * 0.96))


def simple(c, uid, size=512):
    return svg(size, size, placed(simple_body(c, uid), F_BOX, size / 2, size / 2, size * 0.96))


def tile(c, uid, size, rx, bg, inner=0.78, body="mark"):
    art = mark_body(c, uid) if body == "mark" else simple_body(c, uid)
    box = BOX if body == "mark" else F_BOX
    return svg(size, size, f'<rect width="{size}" height="{size}" rx="{rx}" fill="{bg}"/>'
               + placed(art, box, size / 2, size / 2, size * inner))


def full(c, uid):
    w, h = 1200, 900
    wm, _ = wordmark(c, 150, w / 2, 735, centre=True)
    tg, _ = tagline(c, 46, w / 2, 818, centre=True)
    return svg(w, h, placed(mark_body(c, uid), BOX, w / 2, 300, 560) + wm + tg)


def horizontal(c, uid):
    wm, ww = wordmark(c, 40, 58, 36)
    w = round(58 + ww + 4)
    return svg(w, 48, placed(mark_body(c, uid), BOX, 24, 24, 48) + wm)


def side(c, uid):
    wm, ww = wordmark(c, 200, 560, 258)
    tg, tw = tagline(c, 61, 566, 352)
    w = round(560 + max(ww, tw) + 20)
    return svg(w, 460, placed(mark_body(c, uid), BOX, 230, 230, 440) + wm + tg)


def build() -> dict[str, str]:
    """{file name in this folder: SVG text} for every vector file."""
    out = {}
    for theme, c in (("dark", DARK), ("light", LIGHT)):
        out[f"mark-{theme}.svg"] = mark(c, "m" + theme)
        out[f"sail-waves-{theme}.svg"] = simple(c, "s" + theme)
        out[f"favicon-{theme}.svg"] = simple(c, "v" + theme, 32)
        out[f"full-{theme}.svg"] = full(c, "f" + theme)
        out[f"horizontal-{theme}.svg"] = horizontal(c, "h" + theme)
        out[f"side-{theme}.svg"] = side(c, "d" + theme)
        out[f"app-icon-{theme}.svg"] = tile(c, "a" + theme, 1024, 216, NAVY if theme == "dark" else WHITE)
    out["favicon.svg"] = tile(DARK, "fav", 32, 6, NAVY, inner=0.86, body="simple")
    return out


# ---- PNGs ----------------------------------------------------------------------------------------------------
def render(jobs: list[tuple[str, Path, int, int]]) -> None:
    """[(svg text, png path, width, height)] → PNGs with transparent backgrounds."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        for s, path, w, h in jobs:
            pg.set_viewport_size({"width": w, "height": h})
            body = s.replace(f'width="{s.split(chr(34))[3]}" height="{s.split(chr(34))[5]}"', f'width="{w}" height="{h}"', 1)
            pg.set_content(f'<html><body style="margin:0;background:transparent">{body}</body></html>')
            path.parent.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(path), omit_background=True, clip={"x": 0, "y": 0, "width": w, "height": h})
        b.close()


def tight(src: Path, dst: Path, w: int = 1003, h: int = 800) -> None:
    """The full logo cropped to its artwork and centred on a w×h canvas (the app's sign-in and video cards)."""
    im = Image.open(src).convert("RGBA")
    im = im.crop(im.getbbox())
    k = min((w - 40) / im.width, (h - 40) / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.alpha_composite(im, ((w - im.width) // 2, (h - im.height) // 2))
    out.save(dst)


def white(src: Path, dst: Path) -> None:
    """A white silhouette (Android notification badge)."""
    im = Image.open(src).convert("RGBA")
    a = im.getchannel("A")
    w = Image.new("RGBA", im.size, (255, 255, 255, 255))
    w.putalpha(a)
    w.save(dst)


def measure() -> None:
    """The artwork's real bounding boxes, so every placement centres it exactly."""
    global BOX, F_BOX
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        boxes = []
        for body in (mark_body(DARK, "x"), simple_body(DARK, "y")):
            pg.set_content(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><g id="g">{body}</g></svg>')
            boxes.append(tuple(round(v, 1) for v in pg.evaluate(
                "() => { const r = document.getElementById('g').getBBox(); return [r.x, r.y, r.width, r.height]; }")))
        b.close()
    BOX, F_BOX = boxes


def main() -> None:
    measure()
    vec = build()
    for name, s in vec.items():
        (HERE / name).write_text(s)
    jobs = []
    for theme, c in (("dark", DARK), ("light", LIGHT)):
        jobs += [(vec[f"mark-{theme}.svg"], HERE / f"mark-{theme}.png", 512, 512),
                 (vec[f"sail-waves-{theme}.svg"], HERE / f"sail-waves-{theme}.png", 512, 512),
                 (vec[f"full-{theme}.svg"], HERE / f"full-{theme}.png", 1200, 900),
                 (vec[f"app-icon-{theme}.svg"], HERE / f"app-icon-{theme}.png", 1024, 1024),
                 (vec[f"favicon-{theme}.svg"], HERE / f"favicon-{theme}.png", 32, 32),
                 (vec[f"favicon-{theme}.svg"], HERE / f"favicon-{theme}-16.png", 16, 16),
                 (vec[f"favicon-{theme}.svg"], HERE / f"favicon-{theme}-48.png", 48, 48)]
        hw = int(vec[f"horizontal-{theme}.svg"].split('"')[3])
        jobs += [(vec[f"horizontal-{theme}.svg"], HERE / f"horizontal-{theme}.png", round(hw * 40 / 48), 40),
                 (vec[f"horizontal-{theme}.svg"], HERE / f"horizontal-{theme}@2x.png", round(hw * 80 / 48), 80)]
    for n in (16, 32, 48):
        jobs.append((vec["favicon.svg"], HERE / f"favicon-{n}.png", n, n))
    rounded = tile(DARK, "r", 512, 108, NAVY)
    square = tile(DARK, "q", 512, 0, NAVY, inner=0.74)         # iPhone rounds the corners itself; no see-through
    maskable = tile(DARK, "k", 512, 0, NAVY, inner=0.58)       # Android crops to a circle or squircle: keep inside 80%
    profile = tile(DARK, "p", 1024, 0, NAVY, inner=0.66)       # social profile pictures (most crop to a circle)
    jobs += [(rounded, HERE / "app-icon-192.png", 192, 192), (rounded, HERE / "app-icon-512.png", 512, 512),
             (square, HERE / "apple-touch-icon.png", 180, 180),
             (maskable, HERE / "icon-maskable-512.png", 512, 512),
             (vec["sail-waves-dark.svg"], HERE / "badge-src.png", 96, 96),
             (profile, HERE / "social" / "profile-1024.png", 1024, 1024)]
    render(jobs)
    white(HERE / "badge-src.png", HERE / "badge-96.png")
    (HERE / "badge-src.png").unlink()
    for theme in ("dark", "light"):
        tight(HERE / f"full-{theme}.png", HERE / f"full-{theme}-tight.png")
    Image.open(HERE / "favicon-48.png").save(HERE / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])

    copies = {
        # the app (web/public) and the old app (static/icons)
        "web/public/favicon.ico": "favicon.ico", "web/public/favicon.png": "favicon-32.png",
        "web/public/logo.png": "mark-light.png",
        "web/public/brand/full-dark.png": "full-dark-tight.png", "web/public/brand/full-light.png": "full-light-tight.png",
        "web/public/icons/apple-touch-icon.png": "apple-touch-icon.png", "web/public/icons/icon-192.png": "app-icon-192.png",
        "web/public/icons/icon-512.png": "app-icon-512.png", "web/public/icons/icon-maskable-512.png": "icon-maskable-512.png",
        "web/public/icons/badge-96.png": "badge-96.png",
        "static/icons/apple-touch-icon.png": "apple-touch-icon.png", "static/icons/icon-192.png": "app-icon-192.png",
        "static/icons/icon-512.png": "app-icon-512.png", "static/icons/icon-maskable-512.png": "icon-maskable-512.png",
        "static/icons/badge-96.png": "badge-96.png",
        "assets/logo-dark.png": "mark-dark.png", "assets/logo-light.png": "mark-light.png",
        # the website and emails
        "website/favicon.ico": "favicon.ico", "website/favicon.png": "favicon-32.png",
        "website/apple-touch-icon.png": "apple-touch-icon.png", "website/logo.png": "mark-light.png",
        "website/email-logo.png": "mark-light.png", "website/marketnavi-logo.svg": "side-light.svg",
        # the company site's picture of the product (its own favicon is Angstrom's and stays)
        "company_site/logo.png": "mark-light.png", "company_site/img/marketnavi-full-light.svg": "full-light.svg",
    }
    for dst, src in copies.items():
        shutil.copy(HERE / src, ROOT / dst)
    print(f"{len(vec)} SVGs, {len(jobs) + 3} PNGs, {len(copies)} copies")


if __name__ == "__main__":
    main()
