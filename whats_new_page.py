"""The website's What's new page (marketnavi.ai/whats-new.html), made from releases/releases.json (8 Dec 2026).

The release notes are written once, in releases.json; this writes them as a page in the website's own style (header and
footer copied from features.html), in English. Admin-only notes ('internal') are never written.

    python3 whats_new_page.py                 # writes website/whats-new.html
    python3 whats_new_page.py --out some.html # writes elsewhere (to look at it first)
"""

from __future__ import annotations

import argparse
import html
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SECTIONS = (("new", "New"), ("improved", "Improved"), ("fixed", "Fixed"))
TONE = {"up": "#2fbf8f", "down": "#e5604d", "gold": "#e0b04a", "ind": "#6f8cff"}


def _en(value) -> str:
    if isinstance(value, dict):
        return str(value.get("en") or "")
    return str(value or "")


def _day(iso: str) -> str:
    try:
        d = date.fromisoformat(iso)
        return f"{d.day} {d.strftime('%B %Y')}"
    except ValueError:
        return iso


def release_html(rel: dict, open_: bool = False) -> str:
    """One release as a collapsible: the newest open, the rest closed (Angus, 8 Dec 2026), so the page stays short."""
    e = html.escape
    summary = f'<span class="relsum">{e(_en(rel["summary"]))}</span>' if rel.get("summary") else ""
    out = [f'<details class="rel" id="v{e(rel["version"])}"{" open" if open_ else ""}>',
           f'  <summary><h2>MarketNavi {e(rel["version"])} <span class="reldate">{e(_day(rel.get("date", "")))}</span></h2>{summary}</summary>']
    if rel.get("highlights"):
        out.append('  <div class="relhls">')
        for h in rel["highlights"]:
            out.append(f'    <div class="relhl" style="--tone:{TONE.get(h.get("tone"), TONE["gold"])}"><b>{e(_en(h.get("title")))}</b>'
                       f'<span>{e(_en(h.get("text")))}</span></div>')
        out.append("  </div>")
    for key, name in SECTIONS:
        items = [_en(x) for x in rel.get(key) or [] if _en(x)]
        if items:
            out.append(f"  <h3>{name}</h3>\n  <ul>" + "".join(f"<li>{e(x)}</li>" for x in items) + "</ul>")
    if rel.get("readings"):
        out.append(f'  <p class="relcall"><strong>Changes to readings and signals.</strong> {e(_en(rel["readings"]))}</p>')
    out.append("</details>")
    return "\n".join(out)


def earlier_html(item: dict) -> str:
    e = html.escape
    return (f'<details class="rel"><summary><h2>{e(_en(item.get("title")))} <span class="reldate">{e(_en(item.get("when")))}</span></h2></summary>'
            f'<p>{e(_en(item.get("text")))}</p></details>')


STYLE = """<style>
.rel{border-bottom:1px solid rgba(127,127,127,.2);padding:4px 0}
.rel[open]{padding-bottom:24px}
.rel>summary{list-style:none;cursor:pointer;position:relative;padding:14px 36px 14px 0}
.rel>summary::-webkit-details-marker{display:none}
.rel>summary::after{content:"";position:absolute;right:8px;top:24px;width:10px;height:10px;border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:rotate(45deg);opacity:.6;transition:transform .2s}
.rel[open]>summary::after{transform:rotate(-135deg);top:30px}
.rel>summary h2{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 12px;margin:0}
.relsum{display:block;margin-top:6px;opacity:.85}
.reldate{font-size:.9rem;font-weight:500;opacity:.7}
.relhls{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin:16px 0}
.relhl{border:1px solid rgba(127,127,127,.25);border-left:4px solid var(--tone);border-radius:10px;padding:12px 14px;display:flex;flex-direction:column;gap:4px}
.relhl span{opacity:.85;font-size:.95rem}
.relcall{border-radius:10px;padding:12px 14px;background:rgba(127,127,127,.08)}
</style>"""


def page(data: dict) -> str:
    shell = (ROOT / "website" / "features.html").read_text()
    head, rest = shell.split("<main>", 1)
    footer = rest[rest.index("</main>"):]
    head = head.replace("<title>Features | MarketNavi</title>", "<title>What's new | MarketNavi</title>")
    head = re.sub(r'<meta name="description" content="[^"]*">',
                  '<meta name="description" content="Release notes for MarketNavi: what is new, improved and fixed in each version.">', head)
    head = head.replace('</head>', STYLE + "\n</head>")
    head = head.replace(' aria-current="page"', "")
    body = ["<main>", '<div class="page-head"><div class="wrap">', "  <h1>What's new</h1>",
            "  <p>Every MarketNavi release, newest first. Beta testers see these in the app too, the moment a new version is ready.</p>",
            "</div></div>", '<div class="prose"><div class="narrow">']
    body += [release_html(r, open_=(i == 0)) for i, r in enumerate(data.get("releases", []))]
    earlier = data.get("earlier") or []
    body += [earlier_html(x) for x in (earlier if isinstance(earlier, list) else [earlier])]
    body += ['<p style="margin-top:28px"><a class="btn" href="beta.html">Request beta access</a></p>', "</div></div>"]
    if "whats-new.html" not in footer:
        footer = footer.replace('<li><a href="evidence.html">Evidence</a></li>',
                                '<li><a href="evidence.html">Evidence</a></li>\n        <li><a href="whats-new.html">What\'s new</a></li>', 1)
    return head + "\n".join(body) + "\n" + footer


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "website" / "whats-new.html"))
    args = ap.parse_args()
    data = json.loads((ROOT / "releases" / "releases.json").read_text())
    Path(args.out).write_text(page(data))
    print(f"Wrote {args.out}: {len(data.get('releases', []))} releases")


if __name__ == "__main__":
    main()
