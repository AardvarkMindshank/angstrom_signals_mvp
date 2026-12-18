"""🖼️ Canvas pictures (10 Dec 2026, the agreed "Today's layout, new pictures" boards): one tile for each of the 21
signals in the families list, drawn by tools/build_tiles.py in one style, plus the helpers every Canvas page uses.

- A signal shows its tile (on its family's tint), with its timeframe in the corner where it has one.
- A Group or a Set shows its signals' tiles: one alone, two side by side, three or four as a 2 x 2 mosaic, "+n" for more.
- The family filter is a row of seven small family tiles under the list's title (the family's name on hover or a long
  press): MACD stands for Momentum, Money flow for Volume, Insiders for Company; the rest use their first tile.

Python works out which tiles belong to what (tile_of, tiles_of_set, ...); JS (the JS string) draws them, and is
included once by each Canvas board component.
"""
from __future__ import annotations

import json
import os
import sys
from functools import lru_cache

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import build_tiles as bt  # noqa: E402
import signal_families as sf  # noqa: E402

FAMILY_COLOUR = dict(bt.FAM)
# each family's own colour at 13% on white, so every tile of a family sits on the same clear tint
FAMILY_TINT = {"trend": "#e4ecf5", "momentum": "#ece8f7", "volume": "#e0eeee", "structure": "#f4ece0",
               "regime": "#f5e6ec", "positioning": "#f7e9e1", "company": "#e6eee7"}
FAMILY_ICON = {"trend": "01", "momentum": "04", "volume": "09", "structure": "10", "regime": "14", "positioning": "17",
               "company": "20"}
# the perspective a Set's contents look from (perspectives.py) -> the family whose tile stands for it in the filter
PERSPECTIVE_FAMILY = {"trend": "trend", "stretch": "momentum", "volume": "volume", "structure": "structure",
                      "volatility": "regime", "sentiment": "regime", "other": "regime", "positioning": "positioning",
                      "company": "company"}


# Each families-list signal's picture, by the permanent ID of a library signal in it (13 Dec 2026). Pictures used to be
# handed out by position in signal_families.FAMILIES, so adding a signal on 10 Dec shifted the last four pictures by
# one. A display name can change freely; these IDs never do (saved Groups, Sets and funnels point at them).
# tests/test_canvas_tiles.py fails the build if a signal has no picture, two signals share one, or an ID is unknown.
SIGNAL_PICTURE = {
    "trend.direction": "01-trend-direction", "ma.pair": "02-moving-averages", "rsi.level": "03-overbought-oversold",
    "macd.level": "04-macd", "candle.shape": "05-price-action", "ta.divergence": "06-divergence",
    "osc.wavetrend": "07-sonar", "volume.relative": "08-volume", "obv.balance": "09-money-flow",
    "levels.zones": "10-support-resistance", "structure.swings": "11-market-structure", "shape.classic": "12-chart-shapes",
    "level.fvg": "13-levels-by-trading", "sentiment.asset": "14-headline-sentiment", "regime.state": "15-regime-volatility",
    "tides.tide": "16-tides", "options.max_pain": "17-positioning-flows", "insights.squeeze": "18-squeeze-crowding",
    "drivers.positioning": "27-commodity-drivers", "drivers.seasonal": "28-time-of-year", "insights.analyst_momentum": "19-analysts",
    "insights.insider_buying": "20-insiders", "dates.earnings": "21-after-earnings",   # the Earnings signal (16 Dec 2026: was "After earnings", tile kept)
    "momentum.twelve_month": "29-long-term-momentum", "breakout.channel": "30-breakouts",
    "strength.relative": "31-relative-strength", "dates.rate_decision": "32-rate-decisions",
    "levels.session": "33-session-levels",                   # 18 Dec 2026
}


def _code(picture: str) -> str:
    return picture.split("-", 1)[0]


@lru_cache(maxsize=1)
def bodies() -> dict:
    """picture code ("01".."31") -> the SVG body (viewBox 0 0 200 104), for every signal picture in use."""
    return {_code(name): bt.TILES[name]() for name in sorted(set(SIGNAL_PICTURE.values()))}


@lru_cache(maxsize=1)
def _by_signal() -> dict:
    """library signal id -> (picture code, family): the picture of the families-list signal it belongs to, found by
    the ID of one of its signals in SIGNAL_PICTURE (never by its place in the list)."""
    out = {}
    for key, _t, _q, sigs in sf.FAMILIES:
        for _name, _what, ids in sigs:
            pics = [SIGNAL_PICTURE[i] for i in ids if i in SIGNAL_PICTURE]
            if not pics:
                continue                       # the test fails on this; the app shows no picture rather than a wrong one
            for i in ids:
                out[i] = (_code(pics[0]), key)
    return out


def tile_of(signal_id: str | None) -> str | None:
    hit = _by_signal().get(str(signal_id or ""))
    return hit[0] if hit else None


def family_of(signal_id: str | None) -> str | None:
    hit = _by_signal().get(str(signal_id or ""))
    return hit[1] if hit else None


def tiles_of_ids(ids) -> list[str]:
    """The distinct tiles of some library signals, in their order."""
    out = []
    for i in ids or []:
        t = tile_of(i)
        if t and t not in out:
            out.append(t)
    return out


def _signal_ids(obj) -> list[str]:
    """Every library signal id named anywhere inside a Group or Set document (members, standalone signals, lines)."""
    found = []

    def walk(x):
        if isinstance(x, dict):
            for k in ("signal", "signal_id", "library_id", "id"):
                v = x.get(k)
                if isinstance(v, str) and v in _by_signal() and v not in found:
                    found.append(v)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(obj)
    return found


def tiles_of_doc(doc) -> list[str]:
    """The tiles of a saved or provided Group or Set document."""
    return tiles_of_ids(_signal_ids(doc))


JS = r"""
  // ---- Canvas pictures (canvas_tiles.py): signal tiles, Group / Set mosaics and the family filter ------------
  const CT = __CANVAS_TILES__;
  // Our own fixed SVG markup (never text from a person), parsed as XML rather than written into the page as HTML.
  function ctParse(markup) {
    const doc = new DOMParser().parseFromString(markup, "image/svg+xml");
    return document.importNode(doc.documentElement, true);
  }
  function ctSvg(tile) {
    const s = ctParse('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 104" aria-hidden="true">' + (CT.body[tile] || "") + "</svg>");
    s.style.width = "100%"; s.style.height = "100%"; s.style.display = "block";
    return s;
  }
  // One signal's picture on its family's tint; badge = a timeframe in the top-left corner.
  function ctPic(tile, w, badge, cls) {
    const fam = CT.fam[tile] || "trend";
    const p = document.createElement("span");
    p.className = "ctpic" + (cls ? " " + cls : "");
    const pad = Math.max(2, Math.round(w / 40));
    p.style.width = w + "px"; p.style.height = Math.round(w * 0.52) + 2 * pad + "px"; p.style.padding = pad + "px";
    p.style.background = CT.tint[fam];
    p.appendChild(ctSvg(tile));
    if (badge) { const b = document.createElement("span"); b.className = "ctbadge"; b.textContent = badge; p.appendChild(b); }
    return p;
  }
  // A Group's or Set's pictures: one tile alone, two side by side, three or four as a 2 x 2 mosaic; "+n" for more.
  function ctTiles(tiles, w, h) {
    const t = (tiles || []).filter((x) => CT.body[x]);
    const box = document.createElement("span");
    box.className = "cttiles";
    box.style.width = w + "px"; box.style.height = h + "px";
    if (!t.length) return box;
    const shown = t.slice(0, 4);
    const grid = shown.length >= 3;
    box.classList.add(grid ? "grid" : "row");
    shown.forEach((x) => {
      const c = document.createElement("span");
      c.className = "ctcell"; c.style.background = CT.tint[CT.fam[x] || "trend"];
      c.appendChild(ctSvg(x));
      box.appendChild(c);
    });
    if (t.length > 4) { const m = document.createElement("span"); m.className = "ctmore"; m.textContent = "+" + (t.length - 4); box.appendChild(m); }
    return box;
  }
  // The family filter: seven small family tiles on one line; tap one to show only that family, tap again for all.
  function ctFamilyFilter(active, onPick, names) {
    const row = document.createElement("div");
    row.className = "ctfilter"; row.setAttribute("role", "group"); row.setAttribute("aria-label", T("Show one family"));
    CT.families.forEach((f) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "ctf" + (active === f ? " sel" : "");
      const nm = (names && names[f]) || CT.names[f] || f;
      b.title = nm; b.setAttribute("aria-label", nm); b.setAttribute("aria-pressed", active === f ? "true" : "false");
      b.style.background = CT.tint[f];
      b.appendChild(ctSvg(CT.icon[f]));
      b.addEventListener("click", (e) => { e.stopPropagation(); onPick(active === f ? "" : f); });
      row.appendChild(b);
    });
    return row;
  }
"""

CSS = """
.ctpic{position:relative;display:inline-block;flex:none;box-sizing:border-box;border-radius:8px;overflow:hidden;vertical-align:middle}
.ctbadge{position:absolute;left:4px;top:4px;font:700 10px/1.3 system-ui,sans-serif;background:#0d1b2a;color:#fff;border-radius:5px;padding:1px 5px}
.cttiles{display:inline-flex;flex:none;position:relative;box-sizing:border-box;border-radius:8px;background:#fff;border:1px solid rgba(127,127,127,.25);
  padding:3px;gap:2px;vertical-align:middle}
.cttiles.row{flex-direction:row}.cttiles.row .ctcell{flex:1;height:100%}
.cttiles.grid{display:inline-grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr}
.ctcell{display:block;border-radius:4px;padding:1px;box-sizing:border-box;min-width:0;min-height:0;overflow:hidden}
.ctmore{position:absolute;right:3px;top:3px;font:700 10px/1.4 system-ui,sans-serif;background:#fff;border:1px solid rgba(127,127,127,.35);
  border-radius:999px;padding:0 5px;color:#111827}
.ctfilter{display:flex;flex-wrap:nowrap;gap:4px;align-items:center;margin:2px 0 6px}
.ctfilter .ctf{position:relative;width:28px !important;height:20px !important;min-width:0 !important;min-height:0 !important;flex:none;box-sizing:border-box;border:1px solid rgba(127,127,127,.3);border-radius:5px;padding:2px 1px !important;margin:0;
  cursor:pointer;display:inline-flex;align-items:center;justify-content:center}
.ctfilter .ctf::after{content:"";position:absolute;inset:-8px -2px}
.ctfilter .ctf.sel{outline:2px solid #0d1b2a;outline-offset:1px}
"""


def family_names() -> dict:
    """{family key: its name in the reader's language}, for the family filter's hover words."""
    from i18n import t

    return {k: t(title) for k, title, _q, _s in sf.FAMILIES}


def js_data() -> str:
    """The JSON the JS above reads: tile bodies, each tile's family, the family tints, icons and names."""
    names = {key: title for key, title, _q, _s in sf.FAMILIES}
    fam_of = {code: fam for code, fam in _by_signal().values()}
    return json.dumps({"body": bodies(), "fam": fam_of, "tint": FAMILY_TINT, "icon": FAMILY_ICON,
                       "families": [k for k, *_ in sf.FAMILIES], "names": names,
                       "perspective": PERSPECTIVE_FAMILY})


def js() -> str:
    return JS.replace("__CANVAS_TILES__", js_data())
