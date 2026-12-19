"""
Writes the browser harness for Canvas's map strip (checked by canvas_map_check.js): the real MapStrip bundled with
the real map data from signal_map.py, on a stand-in Canvas page.

    python canvas_map_check.py --out out/canvas_map && NODE_PATH=$(npm root -g) node canvas_map_check.js out/canvas_map
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import signal_map

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/canvas_map")
    out = Path(ap.parse_args().out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(["node", "scripts/mapcheck/build.mjs", str(out)], cwd=WEB, check=True)
    data = json.dumps(signal_map.translated("en"))
    (out / "index.html").write_text(
        "<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<link rel='stylesheet' href='entry.css'></head><body><div id='root'></div>"
        f"<script>window.__MAP = {data};</script><script src='entry.js'></script></body></html>")
    print("wrote", out / "index.html")


if __name__ == "__main__":
    main()
