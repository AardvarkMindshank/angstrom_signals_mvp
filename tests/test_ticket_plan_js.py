"""🎫 web/src/lib/ticket.js plan(): the size, with what is already held (30 Dec 2026). Runs the module in Node."""
import json
import os
import shutil
import subprocess
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="Node is not installed")


def size(holding=(), side="long", capital=10_000, typed=None, unread=False):
    ctx = {"ok": True, "kind": "equity", "price": 100, "atr": 1, "atr_week": 2, "regime": "trending_up", "styles": {"trending": {"first": .3, "deepest": .9, "weights": "rising"}, "consolidating": {"first": .15, "deepest": .6, "weights": "equal"}},
           "stop_beyond": .4, "fib_sets": {}, "fib_stop_beyond": .2, "swings": {}, "exit_swings": {}, "events": [], "risk_levels": {"cautious": .5, "balanced": 1, "bold": 2}, "limits": {"total_risk": 5, "cluster_risk": 3, "position_value": 20},
           "settings": {}, "account": {"capital": capital, "cash": capital, "risk_usd": {"total": 0, "crypto": 0}, "holding": list(holding)}, "platforms": [{"code": "x", "name": "X", "connected": True, "cash": 1e6, "min_stop_pct": 0, "fee_pct": 0, "fees_known": True, "orders": None}]}
    ch = {"side": side, "style": "long", "market": "trending", "orders": 1, "place": "single", "deepest": None, "prices": [], "stop": None, "tp1": None, "risk": "bold", "smaller": False, "capital": typed, "platform": "x"}
    ctx["account"]["unread"] = unread
    src = open(os.path.join(ROOT, "web", "src", "lib", "ticket.js"), encoding="utf-8").read()
    head = 'import { planByMoves, planOnFib, safetyExit } from "../pages/asset/pro/Ladder.jsx";\n'
    assert head in src
    src = src.replace(head, "const planByMoves = null, planOnFib = null, safetyExit = null;\n")       # one long-term order uses none of them
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "t.mjs"), "w").write(src + f"\nconst p = plan({json.dumps(ctx)}, {json.dumps(ch)}); console.log(JSON.stringify([p.total, p.capped, p.unknownHeld]));")
        out = subprocess.run([NODE, os.path.join(d, "t.mjs")], capture_output=True, text=True)
        assert out.returncode == 0, out.stderr[:600]
        return json.loads(out.stdout)


def held(value, invested=None, leverage=1, direction="long", pnl=0):
    return {"direction": direction, "value": value, "invested": invested, "leverage": leverage, "pnl": pnl}


def test_the_20_percent_limit_is_for_the_whole_holding():
    assert size() == [2000, True, False]
    assert size([held(1500)])[0] == 500 and size([held(2500)])[0] == 0
    assert size([held(1000, 1000, 5)])[0] == 0                          # it controls 5,000
    assert size([held(None, 800)])[0] == 1200                           # the money put in stands in for a missing value
    assert size([held(None)]) == [None, False, True]                    # neither known: no size
    assert size([held(2500)], side="short")[0] == 2000                  # the other side isn't an add
    assert size(capital=None)[0] is None


def test_typed_capital_counts_only_without_a_connected_account():
    assert size(capital=None, typed=5_000)[0] == 1000                       # 20% of what was typed
    assert size(capital=2_000, typed=10_000)[0] == 400                      # the account's own money, never the typed figure
    assert size(capital=None, typed=10_000, unread=True)[0] is None         # an account we couldn't read is not "no platform"
