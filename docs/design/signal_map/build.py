"""Builds the signal-to-funnel map (Angus, 18 Dec 2026): signals on the left, then the provided Groups, Sets and funnels,
with every link, from the code itself.   python docs/design/signal_map/build.py OUT.html"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from signal_map import data  # noqa: E402


if __name__ == "__main__":
    import re
    import lattice_component as lc
    mkt = re.search(r"const MKT = (\[.*?\]\]\]);", lc.FAMILY_JS, re.S).group(1)
    mkt = re.sub(r"var\(--[a-z-]+,(#[0-9a-f]+)\)", r"\1", mkt)
    page = (Path(__file__).parent / "template.html").read_text()
    page = page.replace("__MKT__", mkt)
    Path(sys.argv[1]).write_text(page.replace("__DATA__", json.dumps(data(), separators=(",", ":"))))
    print("wrote", sys.argv[1])
