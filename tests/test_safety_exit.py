"""🛟 The swing trade's safety exit (agreed with Angus, 19 and 29 Dec 2026; docs/design/whole_trade.md)."""
import json
import random
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import ladder_helper as L

ROOT = Path(__file__).resolve().parent.parent


def _rows(*prices):
    return [{"price": p, "share": 1 / len(prices)} for p in prices]


def test_two_daily_moves_from_the_average_entry():
    rows = _rows(503.86, 502.16, 500.46)
    assert L.safety_exit(rows, 7.58) == pytest.approx(487.00, abs=0.01)
    assert L.safety_exit(_rows(506.14, 507.84, 509.54), 7.58, "short") == pytest.approx(523.00, abs=0.01)


def test_the_swing_point_counts_only_between_one_and_a_half_and_two_moves():
    rows = _rows(100)
    assert L.safety_exit(rows, 10, "long", 85) == 82.5             # 1.75 moves away: just past the swing low
    assert L.safety_exit(rows, 10, "long", 90) == 80               # 1.25 away: too near, so 2 moves
    assert L.safety_exit(rows, 10, "long", 70) == 80               # 3.25 away: too far, so 2 moves
    assert L.safety_exit(rows, 10, "short", 115) == 117.5


def test_never_nearer_and_always_half_a_move_past_every_order():
    r = random.Random(7)
    for _ in range(3000):
        side, atr = r.choice(["long", "short"]), r.uniform(0.5, 8)
        sign = 1 if side == "long" else -1
        rows = _rows(*[100 - sign * r.uniform(0, 3) * atr for _ in range(r.randint(1, 5))])
        avg = 1 / sum(x["share"] / x["price"] for x in rows)
        stop = L.safety_exit(rows, atr, side, 100 - sign * r.uniform(-1, 5) * atr)
        assert sign * (avg - stop) >= 1.5 * atr - 1e-9
        assert all(sign * (x["price"] - stop) >= 0.5 * atr - 1e-9 for x in rows)


def test_the_app_and_python_give_the_same_exit():
    """The ticket and the Pro chart use the JavaScript rule: it must match this one on every case."""
    if not shutil.which("node"):
        pytest.skip("node isn't installed here")
    src = (ROOT / "web/src/pages/asset/pro/Ladder.jsx").read_text(encoding="utf-8")
    rule = re.search(r"export const EXIT = .*?\n}\n", src, re.S).group(0).replace("export ", "")
    r, cases = random.Random(3), []
    for _ in range(400):
        side, atr = r.choice(["long", "short"]), r.uniform(0.5, 8)
        sign = 1 if side == "long" else -1
        cases.append([_rows(*[100 - sign * r.uniform(0, 3) * atr for _ in range(r.randint(1, 5))]), atr, side,
                      r.choice([None, 100 - sign * r.uniform(-1, 5) * atr])])
    code = rule + "\nconsole.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0)).map((c) => safetyExit(...c).stop)))"
    out = subprocess.run(["node", "-e", code], input=json.dumps(cases), capture_output=True, text=True, timeout=60, check=True)
    assert json.loads(out.stdout) == pytest.approx([L.safety_exit(*c) for c in cases])
