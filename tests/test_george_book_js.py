"""💸 web/src/lib/george.js: which ideas fit the money, and the picture of how it moves (30 Dec 2026). Runs the module in Node."""
import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="Node is not installed")
P = [{"id": "e", "cash": 5000}, {"id": "b", "cash": 1000}]


def idea(key, total=3000, conn="e", loss=100, **k):
    return {"key": key, "name": key, "conn": conn, "total": total, "loss": loss, "crypto": False, "style": "long", "state": None, **k}


def sale(i="s", usd=4000, conn="b", risk=0, on=True, state=None, name="Solana", **k):
    return {"id": i, "conn": conn, "usd": usd, "risk": risk, "on": on, "state": state, "name": name, "short": False, "style": "swing", **k}


def run(ideas, sales=(), ticks=None, risk=None):
    a = {"platforms": P, "ideas": ideas, "sales": list(sales), "ticks": ticks or {}, "risk": risk or {"now": 0, "limit": 2500, "crypto": 0, "cryptoLimit": 1500}}
    js = f"import {{ book, flow }} from {json.dumps('file://' + os.path.join(ROOT, 'web/src/lib/george.js'))}; const a = {json.dumps(a)}; const b = book(a); console.log(JSON.stringify([b, flow({{ ...a, on: b.on }})]));"
    out = subprocess.run([NODE, "--input-type=module", "-e", js], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[:600]
    return json.loads(out.stdout)


def test_the_best_ideas_that_fit_the_cash_start_ticked():
    b, f = run([idea("A"), idea("B"), idea("C", 1500)])
    assert set(b["on"]) == {"A", "C"} and b["why"]["B"] == {"code": "money", "need": 2500} and b["blocked"]["B"]
    assert f["buying"] == 4500 and f["left"] == 500 + 1000 and [n["usd"] for n in f["src"]] == [5000, 1000]


def test_the_members_own_ticks_win_when_they_fit():
    assert set(run([idea("A"), idea("B")], ticks={"A": False})[0]["on"]) == {"B"}
    assert set(run([idea("A"), idea("B")], ticks={"B": True})[0]["on"]) == {"B"}          # chosen before the ones that start ticked
    assert run([idea("A", 9000)], ticks={"A": True})[0]["on"] == {}                       # a tick can't spend money that isn't there


def test_a_buy_that_needs_a_sale_says_which_and_leaves_with_it():
    x = [idea("A", 4500, "b")]
    b, f = run(x, [sale(), sale("t", 500, name="Avalanche")])
    assert b["on"] == {"A": True} and b["why"]["A"] == {"code": "sell", "first": ["Solana"], "any": False, "short": False, "free": 1000} and f["selling"] == 4500
    b, _ = run(x, [sale(on=False)])
    assert b["on"] == {} and b["why"]["A"]["code"] == "money"
    assert run(x, [sale(usd=2000), sale("t", 1900, name="Avalanche")])[0]["why"]["A"]["first"] == ["Solana", "Avalanche"]


def test_the_risk_limits_count_sales_and_raised_exits_first():
    r = {"now": 2450, "limit": 2500, "crypto": 1450, "cryptoLimit": 1500}
    assert run([idea("A")], risk=r)[0]["why"]["A"]["code"] == "risk"
    b, _ = run([idea("A")], [sale(usd=0, risk=300)], risk=r)
    assert b["on"] == {"A": True} and b["risk"] == 2450 - 300 + 100
    assert run([idea("A", 500, "b", crypto=True)], [sale(usd=0, risk=300)], risk=r)[0]["why"]["A"]["code"] == "crypto"


def test_planned_done_and_dismissed():
    b, f = run([idea("A", state="waiting"), idea("B", state="out"), idea("C", 2000, state="done")], [sale(state="done", usd=600)])
    assert b["on"] == {"A": True} and "B" not in b["why"]
    assert f["bought"] == 2000 and f["sold"] == 600 and f["src"][0]["usd"] == 5000 + 2000        # its cash already went down by what was bought
    assert next(n for n in f["src"] if n["at"] == "b" and n.get("cash"))["usd"] == 400
    assert run([idea("A", conn=None)])[0]["why"]["A"]["code"] == "cash"


def test_a_part_with_a_closer_exit_is_left_alone():
    rows = [{"stop": 54}, {"stop": 60}, {"stop": None}]
    js = f"import {{ moves }} from {json.dumps('file://' + os.path.join(ROOT, 'web/src/lib/george.js'))}; const r = {json.dumps(rows)}; console.log(JSON.stringify([moves(r, 'long', 57, 0), moves(r, 'long', 57, 1), moves(r, 'short', 57, 0), moves(r, 'long', null, 0), moves(r, 'long', 54.001, 0)].map((l) => l.map((p) => p.stop))));"
    out = subprocess.run([NODE, "--input-type=module", "-e", js], capture_output=True, text=True)
    assert json.loads(out.stdout) == [[54, None], [None], [60, None], [], [None]]


def test_a_saved_plan_counts_even_when_the_cash_isnt_known():
    b, _ = run([idea("w", conn="x", loss=2450, state="waiting"), idea("a", total=500, loss=100)])
    assert b["why"]["a"]["code"] == "risk"
