"""MarketNavi signal and Group tiles (9 Dec 2026): 26 pictures in one style (27 since 13 Dec 2026: the commodity and currency drivers; 28: the time of year; 29-31 since 14 Dec 2026: long-term momentum, breakouts, relative strength; 32 since 16 Dec 2026: rate decisions), after Gemini's set, with ideas from
ChatGPT (moving averages, money flow, analysts, the Stretch Group) and Grok (Sonar, the Trend Group).

The style lives here once: line weight, fill strength, rounding and the family colours, so every tile matches and a
change reaches every tile. Canvas 200 x 104; the top-left corner (x < 44, y < 28) stays clear for a timeframe badge;
Groups carry the gauge mark bottom right; no words.

    python3 build_tiles.py <out folder>
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

W, H = 200, 104
LINE = 6            # the subject's line
THIN = 4            # secondary lines (never thinner)
FILL = 0.22         # soft areas
SOLID = 0.40        # filled shapes with an outline
FAM = {"trend": "#2f6fb0", "momentum": "#6b4fbf", "volume": "#0f7f7f", "structure": "#a86a12",
       "regime": "#b23c6f", "positioning": "#c0521b", "company": "#3d7a4a"}
GREY = "#8a94a6"


def pts(p):
    return " ".join(f"{x:g},{y:g}" for x, y in p)


def line(p, c, w=LINE, op=1, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    o = f' stroke-opacity="{op}"' if op != 1 else ""
    return (f'<polyline points="{pts(p)}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" '
            f'stroke-linejoin="round"{o}{d}/>')


def path(d, c, w=LINE, op=1, fill="none", fop=None, dash=None):
    f = f' fill="{fill}"' + (f' fill-opacity="{fop}"' if fop is not None else "")
    s = f' stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"' if w else ' stroke="none"'
    o = f' stroke-opacity="{op}"' if op != 1 else ""
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="{d}"{f}{s}{o}{da}/>'


def area(p, c, base=100, op=FILL):
    d = f"M{p[0][0]:g},{base} " + " ".join(f"L{x:g},{y:g}" for x, y in p) + f" L{p[-1][0]:g},{base} Z"
    return path(d, c, w=0, fill=c, fop=op)


def arrow(p, c, size=13, w=LINE):
    """An arrowhead at the end of the polyline p."""
    (x1, y1), (x2, y2) = p[-2], p[-1]
    a = math.atan2(y2 - y1, x2 - x1)
    l = (x2 - size * math.cos(a - 0.55), y2 - size * math.sin(a - 0.55))
    r = (x2 - size * math.cos(a + 0.55), y2 - size * math.sin(a + 0.55))
    return line([l, (x2, y2), r], c, w)


def rect(x, y, w, h, c, rx=3, fop=SOLID, stroke=True, sw=THIN):
    s = f' stroke="{c}" stroke-width="{sw}" stroke-linejoin="round"' if stroke else ""
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx}" fill="{c}" fill-opacity="{fop}"{s}/>'


def dot(x, y, c, r=6, ring=False):
    if ring:
        return f'<circle cx="{x:g}" cy="{y:g}" r="{r}" fill="#fff" stroke="{c}" stroke-width="{THIN}"/>'
    return f'<circle cx="{x:g}" cy="{y:g}" r="{r}" fill="{c}"/>'


def gauge(c, cx=172, cy=94, r=17):
    """The Group mark: a half dial, mostly filled, its needle up and right."""
    def arc(a0, a1):
        x0, y0 = cx + r * math.cos(a0), cy - r * math.sin(a0)
        x1, y1 = cx + r * math.cos(a1), cy - r * math.sin(a1)
        return f"M{x0:.1f},{y0:.1f} A{r},{r} 0 0 1 {x1:.1f},{y1:.1f}"
    nx, ny = cx + (r - 3) * math.cos(math.radians(50)), cy - (r - 3) * math.sin(math.radians(50))
    return (path(arc(math.pi, 0), c, w=8, op=0.25) + path(arc(math.pi, math.radians(50)), c, w=8)
            + line([(cx, cy), (nx, ny)], c, THIN) + dot(cx, cy, c, 4))


def svg(body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">{body}</svg>\n'


def wave(x0, x1, y, amp, n, steps=60, phase=0.0):
    return [(x0 + (x1 - x0) * i / steps, y - amp * math.sin(phase + 2 * math.pi * n * i / steps)) for i in range(steps + 1)]


# ---------------------------------------------------------------------------------------------------- the tiles
def t01():
    c = FAM["trend"]; p = [(22, 86), (58, 64), (82, 76), (118, 50), (142, 58), (180, 24)]
    return area(p, c) + line(p, c) + arrow(p, c)


def t02():
    c = FAM["trend"]
    slow = [(x, 66 - 22 * math.sin((x - 20) / 160 * math.pi)) for x in range(20, 182, 4)]
    fast = [(x, 90 - 66 * ((x - 20) / 160) ** 1.6) for x in range(20, 182, 4)]
    i = min(range(len(slow)), key=lambda k: abs(slow[k][1] - fast[k][1]) + (0 if k > 5 else 99))
    return line(slow, c, THIN + 1, op=0.6) + line(fast, c) + dot(*slow[i], c, 8) + dot(*slow[i], "#fff", 3)


def t03():
    c = FAM["momentum"]
    track = rect(26, 46, 150, 22, c, rx=11, fop=0.14, stroke=False)
    low = rect(26, 46, 34, 22, c, rx=11, fop=0.30, stroke=False)
    high = rect(142, 46, 34, 22, c, rx=11, fop=0.42, stroke=False)
    price = line([(40, 80), (70, 74), (100, 66), (130, 60), (156, 57)], c, THIN, op=0.6)
    marker = (path("M150,30 L168,30 L159,42 Z", c, w=0, fill=c) + rect(156.5, 42, 5, 30, c, rx=2.5, fop=1, stroke=False))
    return track + low + high + price + marker


def t04():
    c = FAM["momentum"]; out = line([(22, 62), (182, 62)], GREY, THIN, op=0.6)
    for i, x in enumerate(range(32, 180, 15)):
        h = 30 * math.sin((i - 3.0) / 7.0 * math.pi)
        y, hh = (62 - h, h) if h > 0 else (62, -h)
        out += rect(x - 5, y, 10, max(hh, 2), c, rx=2, fop=0.5 if h > 0 else 0.25, stroke=False)
    a = [(x, 62 - 30 * math.sin((x - 70) / 105 * math.pi)) for x in range(24, 182, 5)]
    return out + line(a, c)


def t05():
    c = FAM["momentum"]; out = ""
    for x, top, bot, wt, wb, f in [(50, 62, 76, 54, 84, 0.3), (82, 56, 70, 48, 78, 0.3), (114, 48, 66, 40, 74, 0.3),
                                   (150, 26, 78, 18, 88, 1.0)]:
        out += line([(x, wt), (x, wb)], c, THIN) + rect(x - 9, top, 18, bot - top, c, rx=3, fop=f)
    return out


def t06():
    c = FAM["momentum"]
    top = [(48, 52), (74, 38), (96, 50), (132, 30), (156, 46)]
    bot = [(48, 90), (74, 66), (96, 84), (132, 76), (156, 90)]
    return (area(top, c, base=56, op=0.16) + line(top, c, THIN + 1) + line([(74, 30), (132, 22)], GREY, THIN, dash="6 6")
            + area(bot, c, base=94, op=0.16) + line(bot, c, THIN + 1) + line([(74, 58), (132, 68)], GREY, THIN, dash="6 6")
            + dot(74, 38, c, 5) + dot(132, 30, c, 5) + dot(74, 66, c, 5) + dot(132, 76, c, 5))


def t07():
    c = FAM["momentum"]
    band = rect(22, 44, 160, 20, c, rx=10, fop=0.15, stroke=False)
    w = [(x, 54 - 32 * math.cos((x - 22) / 160 * 2 * math.pi)) for x in range(22, 184, 4)]
    return band + line(w, c) + dot(102, 86, c, 9) + dot(102, 86, "#fff", 3.5)


def t08():
    c = FAM["volume"]; out = ""
    for i, h in enumerate([14, 20, 12, 18, 16, 64, 22, 14]):
        x = 30 + i * 19
        out += rect(x, 92 - h, 12, h, c, rx=3, fop=1 if h > 60 else 0.35, stroke=False)
    return out + line([(24, 68), (180, 68)], GREY, THIN, dash="7 6") + line([(24, 94), (180, 94)], GREY, THIN, op=0.5)


def t09():
    c = FAM["volume"]; p = [(24, 82), (60, 70), (84, 74), (120, 54), (146, 46), (178, 28)]
    bars = ""
    for i, h in enumerate([8, 12, 14, 18, 24, 30, 38]):
        x = 34 + i * 21
        bars += rect(x, 94 - h, 12, h, c, rx=3, fop=0.4, stroke=False)
    return area(p, c, op=0.14) + bars + line(p, c) + arrow(p, c)


def t10():
    c = FAM["structure"]
    sup = rect(24, 74, 156, 10, c, rx=5, fop=0.25, stroke=False) + line([(24, 79), (180, 79)], c, THIN)
    p = [(50, 38), (74, 76), (100, 50), (126, 76), (156, 46), (178, 30)]
    return sup + area(p, c, base=79, op=0.12) + line(p, c) + dot(74, 76, c, 5) + dot(126, 76, c, 5)


def t11():
    c = FAM["structure"]; p = [(26, 88), (52, 64), (70, 76), (100, 48), (118, 60), (150, 32), (178, 22)]
    return area(p, c, op=0.14) + line(p, c) + "".join(dot(x, y, c, 6) for x, y in p[1:-1])


def t12():
    c = FAM["structure"]; p = [(22, 82), (50, 56), (72, 82), (100, 28), (128, 82), (150, 56), (178, 82)]
    return area(p, c, base=82, op=0.25) + line(p, c) + line([(18, 82), (186, 82)], c, THIN, op=0.7)


def t13():
    c = FAM["structure"]; out = ""
    for y, l in [(36, 30), (46, 44), (56, 62), (66, 88), (76, 50), (86, 34)]:
        out += rect(20, y - 4, l, 8, c, rx=3, fop=1 if l == 88 else 0.3, stroke=False)
    lvl = line([(108, 66), (182, 66)], c, THIN, dash="7 6")
    p = [(120, 34), (146, 64), (166, 44), (182, 36)]
    return out + lvl + line(p, c) + dot(146, 64, c, 6)


def t14():
    c = FAM["regime"]
    page = path("M60,26 H150 V86 H64 A8,8 0 0 1 56,78 V38", c, w=THIN + 1, fill=c, fop=0.16)
    fold = path("M56,38 H46 V78 A8,8 0 0 0 54,86", c, w=THIN, fill=c, fop=0.3)
    head = rect(72, 36, 66, 8, c, rx=3, fop=1, stroke=False)
    pic = rect(72, 52, 26, 24, c, rx=3, fop=0.45, stroke=False)
    txt = "".join(line([(106, y), (138, y)], c, THIN, op=0.7) for y in (56, 66, 76))
    tick = line([(160, 74), (172, 62), (180, 66), (186, 50)], c, THIN + 1) + arrow([(180, 66), (186, 50)], c, 9, THIN + 1)
    return page + fold + head + pic + txt + tick


def t15():
    c = FAM["regime"]
    calm = wave(24, 92, 56, 7, 2)
    wild = [(104, 56), (114, 28), (124, 84), (134, 36), (146, 90), (158, 22), (170, 78), (180, 50)]
    return line(calm, c, LINE) + line([(98, 24), (98, 92)], GREY, THIN - 1, op=0.5, dash="4 6") + line(wild, c, LINE)


def t16():
    c = FAM["regime"]
    back = wave(0, 200, 50, 12, 1.1, phase=0.6)
    front = wave(0, 200, 70, 8, 2.2, phase=1.2)
    return (area(back, c, base=104, op=0.18) + line(back, c, THIN, op=0.5) + area(front, c, base=104, op=0.30)
            + line(front, c, LINE))


def t17():
    c = FAM["positioning"]
    full = path("M100,62 L114,88 L86,88 Z", c, w=THIN, fill=c, fop=SOLID)
    plank = line([(34, 74), (166, 50)], c, LINE)
    left = "".join(rect(44, 66 - 10 * k - 9, 34, 9, c, rx=4, fop=0.5) for k in range(4))
    right = "".join(rect(126, 48 - 10 * k - 9, 30, 9, c, rx=4, fop=0.5) for k in range(1))
    return full + plank + left + right


def t18():
    c = FAM["positioning"]; out = ""
    for col in range(9):
        x = 28 + col * 10; n = 9 - col
        for k in range(n):
            y = 60 + (k - (n - 1) / 2) * 8
            out += dot(x, y, c, 2.8 if col < 7 else 3)
    spike = [(116, 60), (140, 60), (152, 22), (162, 80), (172, 60), (184, 60)]
    return out + line(spike, c)


def t19():
    c = FAM["company"]; p = [(24, 88), (52, 78), (76, 82), (104, 66), (130, 60), (152, 50)]
    target = line([(60, 32), (170, 32)], c, THIN, dash="7 6")
    flag = line([(176, 52), (176, 18)], c, THIN) + path("M176,18 L192,23 L176,29 Z", c, w=0, fill=c)
    gap = line([(158, 46), (158, 38)], GREY, THIN - 1, dash="3 4")
    return area(p, c, op=0.16) + line(p, c) + target + flag + gap


def t20():
    c = FAM["company"]
    b = rect(66, 34, 48, 58, c, rx=4, fop=0.2, sw=LINE - 1)
    win = "".join(rect(74 + 15 * i, 44 + 14 * j, 9, 8, c, rx=2, fop=0.7, stroke=False) for i in range(3) for j in range(3))
    door = rect(84, 80, 12, 12, c, rx=2, fop=0.7, stroke=False)
    roof = line([(62, 34), (90, 20), (118, 34)], c, LINE - 1)
    a = [(170, 82), (150, 76), (126, 60)]
    return b + win + door + roof + line(a, c) + arrow(a, c, 12)


def t21():
    c = FAM["company"]; p = [(22, 80), (60, 74), (92, 78), (92, 56), (124, 46), (150, 40), (180, 28)]
    cal = rect(80, 18, 24, 20, c, rx=3, fop=0.35) + line([(80, 25), (104, 25)], c, THIN)
    mark = line([(92, 38), (92, 92)], c, THIN, op=0.55, dash="5 5")
    return area(p[3:], c, op=0.2) + mark + cal + line(p, c) + arrow(p, c)


def t22():
    c = FAM["trend"]
    out = ""
    for y0 in (48, 66, 84):
        out += path(f"M24,{y0} C70,{y0} 90,60 120,52", c, w=THIN, op=0.6)
    main = [(120, 52), (146, 40), (168, 26)]
    return out + line(main, c, LINE + 1) + arrow(main, c, 14, LINE + 1) + gauge(c)


def t23():
    c = FAM["momentum"]
    band = rect(22, 34, 130, 42, c, rx=6, fop=0.12, stroke=False) + line([(22, 34), (152, 34)], c, THIN) + line([(22, 76), (152, 76)], c, THIN, op=0.5)
    p = [(26, 70), (56, 60), (80, 50), (104, 40), (124, 36), (146, 34)]
    return band + line(p, c) + dot(146, 34, c, 7) + gauge(c)


def t24():
    c = FAM["volume"]; out = ""
    for i, h in enumerate([10, 16, 22, 30, 40]):
        out += rect(30 + i * 22, 94 - h, 14, h, c, rx=3, fop=0.45, stroke=False)
    p = [(26, 70), (60, 60), (86, 62), (112, 44), (140, 32)]
    return out + line(p, c) + arrow(p, c) + gauge(c)


def t25():
    c = FAM["trend"]; out = ""
    for x0 in (30, 76):
        p = [(x0, 88), (x0 + 50, 38)]
        out += line(p, c, LINE + 2) + arrow(p, c, 16, LINE + 2)
    return out + gauge(c)


def t26():
    c = FAM["momentum"]
    lvl = line([(30, 30), (150, 30)], GREY, THIN, dash="7 6")
    p = [(22, 86), (50, 62), (76, 44), (100, 36), (120, 40), (136, 54), (148, 70)]
    return lvl + area(p, c, op=0.14) + line(p, c) + arrow(p, c) + gauge(c)


def t27():
    """Commodity and currency drivers (10 Dec 2026 signal; picture 13 Dec 2026): a gear, the outside force, turning a
    price line upward."""
    c = FAM["positioning"]; cx, cy, r = 58, 62, 20
    teeth = ""
    for k in range(8):
        a = 2 * math.pi * k / 8
        teeth += f'<line x1="{cx + r * math.cos(a):.1f}" y1="{cy + r * math.sin(a):.1f}" ' \
                 f'x2="{cx + (r + 7) * math.cos(a):.1f}" y2="{cy + (r + 7) * math.sin(a):.1f}" stroke="{c}" ' \
                 f'stroke-width="11" stroke-linecap="butt"/>'
    gear = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c}" fill-opacity="{SOLID}" stroke="{c}" stroke-width="{THIN}"/>'
    hub = dot(cx, cy, c, 6, ring=True)
    p = [(92, 84), (116, 76), (134, 80), (156, 58), (182, 40)]
    return teeth + gear + hub + area(p, c, op=0.16) + line(p, c) + arrow(p, c)


def t28():
    """Time of year (Seasonal tendency, moved to the Regime family 13 Dec 2026): a calendar page beside a wave that
    rises and falls through the year."""
    c = FAM["regime"]
    page = rect(28, 38, 54, 52, c, rx=5, fop=0.14) + rect(28, 38, 54, 14, c, rx=5, fop=SOLID, stroke=False)
    rings = line([(42, 32), (42, 44)], c, THIN) + line([(68, 32), (68, 44)], c, THIN)
    days = "".join(dot(38 + 12 * i, 64 + 13 * j, c, 3) for i in range(4) for j in range(2))
    wave = [(94 + 6 * k, 64 - 20 * math.sin(2 * math.pi * k / 15)) for k in range(16)]
    return page + rings + days + line(wave, c) + dot(wave[4][0], wave[4][1], c, 7)


def t29():
    """12-month momentum (phase 5): a ruler of twelve months along the bottom, the price a year ago as a solid level,
    the path since then with the move shaded, and a bracket measuring how far it has come."""
    c = FAM["trend"]
    ruler = line([(28, 94), (160, 94)], GREY, THIN, op=0.5) + "".join(
        line([(28 + 12 * i, 88), (28 + 12 * i, 94)], GREY, THIN, op=0.5) for i in range(12))
    start = line([(28, 72), (172, 72)], GREY, THIN, op=0.6)
    price = [(28, 72), (52, 78), (76, 62), (100, 66), (124, 48), (148, 40), (160, 30)]
    bracket = (line([(176, 72), (176, 30)], c, THIN) + line([(171, 72), (181, 72)], c, THIN)
               + line([(171, 30), (181, 30)], c, THIN))
    return (ruler + area(price, c, base=72) + start + line(price, c) + dot(28, 72, c, 6, ring=True)
            + dot(160, 30, c, 7) + bracket)


def t30():
    """Breakouts (phase 5): price swinging inside a channel made of its own highs and lows (two dashed edges it
    touches), then closing through the top edge."""
    c = FAM["trend"]
    edges = (line([(24, 40), (150, 40)], GREY, THIN, dash="7 6") + line([(24, 82), (150, 82)], GREY, THIN, dash="7 6"))
    p = [(26, 62), (44, 42), (64, 80), (84, 42), (104, 80), (126, 50), (146, 34), (176, 22)]
    return edges + line(p, c) + arrow(p, c) + dot(138.5, 40, c, 7)


def t31():
    """Relative strength (phase 5): two lines from one start, this asset (blue) pulling ahead of its market (grey),
    the lead between them shaded."""
    c = FAM["trend"]
    bench = [(26, 86), (70, 72), (110, 74), (150, 64), (176, 62)]
    mine = [(26, 86), (70, 66), (110, 52), (150, 36), (176, 26)]
    lead = path("M26,86 L70,66 L110,52 L150,36 L176,26 L176,62 L150,64 L110,74 L70,72 Z", c, w=0, fill=c, fop=FILL)
    return lead + line(bench, GREY, THIN + 1) + line(mine, c) + arrow(mine, c)


def t32():
    """Rate decisions (phase 5, C1, 16 Dec 2026): a central bank (pediment and columns) beside a row of calendar days,
    one of them marked with the dashed line the charts use for a scheduled decision."""
    c = FAM["regime"]
    roof = path("M24,50 L56,30 L88,50 Z", c, w=THIN, fill=c, fop=SOLID)
    cols = "".join(rect(30 + 14 * i, 54, 7, 28, c, rx=2, fop=0.5) for i in range(4))
    base = rect(24, 84, 64, 8, c, rx=3, fop=SOLID)
    days = "".join(rect(102 + 19 * i, 66, 14, 14, GREY, rx=3, fop=0.35, stroke=False) for i in range(5))
    marked = rect(159, 66, 14, 14, c, rx=3, fop=0.9, stroke=False)
    dash = line([(166, 24), (166, 60)], c, THIN, dash="6 6")
    return roof + cols + base + days + marked + dash + dot(166, 20, c, 5)


def t33():
    """Session levels (18 Dec 2026): yesterday's range as a grey band on the left, today's opening range as a shaded
    box, and price breaking up through the top of the opening range, the break marked."""
    c = FAM["structure"]
    prior = rect(20, 30, 50, 58, GREY, rx=4, fop=0.2, stroke=False) + \
        line([(20, 30), (70, 30)], GREY, THIN) + line([(20, 88), (70, 88)], GREY, THIN)
    box = rect(82, 48, 44, 34, c, rx=4, fop=0.22, stroke=False)
    top = line([(82, 48), (184, 48)], c, THIN, dash="7 6") + line([(82, 82), (126, 82)], c, THIN, dash="7 6")
    p = [(84, 70), (96, 54), (108, 76), (122, 60), (140, 62), (156, 40), (180, 22)]
    return prior + box + top + line(p, c) + arrow(p, c) + dot(150.5, 48, c, 7)


TILES = {
    "01-trend-direction": t01, "02-moving-averages": t02, "03-overbought-oversold": t03, "04-macd": t04,
    "05-price-action": t05, "06-divergence": t06, "07-sonar": t07, "08-volume": t08, "09-money-flow": t09,
    "10-support-resistance": t10, "11-market-structure": t11, "12-chart-shapes": t12, "13-levels-by-trading": t13,
    "14-headline-sentiment": t14, "15-regime-volatility": t15, "16-tides": t16, "17-positioning-flows": t17,
    "18-squeeze-crowding": t18, "19-analysts": t19, "20-insiders": t20, "21-after-earnings": t21,
    "22-group-trend": t22, "23-group-stretch": t23, "24-group-flow": t24, "25-group-trend-agreement": t25,
    "26-group-reversal-evidence": t26, "27-commodity-drivers": t27, "28-time-of-year": t28,
    "29-long-term-momentum": t29, "30-breakouts": t30, "31-relative-strength": t31,
    "32-rate-decisions": t32, "33-session-levels": t33,
}

if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "tiles")
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in TILES.items():
        (out / f"{name}.svg").write_text(svg(fn()))
    print(f"{len(TILES)} tiles written to {out}")
