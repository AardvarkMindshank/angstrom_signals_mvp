"""🎛️ George's settings: the agreed board's numbers, made safe on the server (service/george_settings.py), and what they do (web/src/lib/george.js)."""
import json
import os
import shutil
import subprocess

import pytest

import provided
from service import george_settings as gs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = shutil.which("node")


def test_nothing_saved_is_the_boards_default():
    for raw in (None, {}, "x", {"risk": 3, "platforms": [], "ladder": {"steps": True, "shape": "odd"}}, {"risk": {"level": []}, "mix": {"level": {}}, "releases": [], "ladder": {"steps": [2], "place": {}}}):
        s = gs.clean(raw)
        assert s["numbers"] == provided.GEORGE["risk"]["balanced"] and s["shares"] == {"day": 10, "swing": 45, "long": 30, "cash": 15}
        assert s["releases"] == "pause" and s["ladder"] == {"shape": "auto", "place": "auto", "steps": "auto", "tp": True, "trail": True}
    assert gs.limits(gs.clean({"risk": {"level": "cautious"}})) == {"total_risk": 3, "crypto_risk": 1.5}


def test_no_number_passes_its_end():
    s = gs.clean({"risk": {"level": "custom", "own": {"per": 9, "total": 50, "open": 0, "brake": float("nan"), "high": -3}}})
    assert s["numbers"] == {"per": 2, "total": 10, "med": 35, "high": 0, "open": 1, "day": 2, "market": 50, "brake": 8}
    assert gs.clean({"risk": {"level": "custom", "own": {"per": 2, "total": 1}}})["numbers"]["total"] == 2
    for big in (1e308, 10**400, float("inf"), "2", True):
        assert gs.clean({"risk": {"level": "custom", "own": {"per": big}}})["numbers"]["per"] == 1
    assert gs.clean({"risk": {"level": "custom"}})["risk"]["level"] == "balanced"
    assert gs.clean({"mix": {"level": "custom", "own": {"day": 50, "swing": 40, "long": 40}}})["mix"]["level"] == "balanced"
    assert gs.clean({"markets": {"equity": False, "crypto": False}})["markets"] == {"equity": True, "crypto": True}


def test_a_cleaned_setting_reads_the_same_again():
    s = gs.clean({"risk": {"level": "custom", "own": {"per": 0.75, "total": 4}}, "platforms": {"on": {"etoro": {"crypto": False}}, "first": {"crypto": "binance"}}, "releases": "half"})
    assert gs.clean(s) == s


def js(body: str):
    out = subprocess.run([NODE, "--input-type=module", "-e", f"import * as G from {json.dumps('file://' + os.path.join(ROOT, 'web/src/lib/george.js'))}; const B = {json.dumps(provided.GEORGE)}, S = {json.dumps(gs.clean(None))}; {body}"], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[:800]
    return json.loads(out.stdout)


pytestmark = pytest.mark.skipif(not NODE, reason="Node is not installed")


def test_the_head_traders_examples():
    """$50,000 on Balanced: his own figures, 30 Dec 2026."""
    got = js("""
      const base = { s: S, B, total: 50000, cash: 40000, trades: [], open: 0, today: 0, month: 0, sea: { sea: "calm", tide: "in" } }, plat = [{ id: "e", cash: 40000 }], risk = { now: 0, limit: 3000, crypto: 0, cryptoLimit: 1500 };
      const coin = (k) => ({ key: k, conn: "e", total: 5000, loss: 500, crypto: true, market: "crypto", rate: "med", style: "swing", state: null }), run = (g, ideas) => { const b = G.book({ platforms: plat, sales: [], ideas, risk, gates: G.rooms({ ...base, ...g }) }); return ideas.map((i) => (b.why[i.key] || {}).code || (b.on[i.key] ? "on" : "off")); };
      const four = ["a", "b", "c", "d"].map(coin), wide = { s: { ...S, risk: { level: "custom", own: { ...B.risk.balanced, day: 5 } } } };
      console.log(JSON.stringify({ day: run({}, four), coins: run(wide, four), market: run({ trades: [{ market: "crypto", style: "hold", rate: null, size: 23000, worth: 23000 }] }, [coin("a")]), brake: run({ month: G.monthOf({ closed: -3000 }, -1500, 50000) }, [coin("a")]), pct: G.monthOf({ closed: -3000 }, -1500, 50000),
        full: run({ open: 5 }, [coin("a")]), storm: G.bandsOf(S, B, { sea: "storm", tide: "in" }), calm: G.bandsOf(S, B, { sea: "calm", tide: "slack" }), unknown: G.bandsOf(S, B, { sea: null, tide: null }).off, still: G.bandsOf({ ...S, mix: { ...S.mix, moves: false } }, B, { sea: "storm", tide: "out" }).off }))""")
    assert got["day"] == ["on", "on", "day", "day"] and got["coins"] == ["on", "on", "on", "crypto"]
    assert got["market"] == ["market"] and got["brake"] == ["brake"] and round(got["pct"], 1) == -8.3 and got["full"] == ["open"]
    assert got["storm"]["swing"][1] == 45 and got["storm"]["cash"][0] == 17.5 and got["calm"]["swing"][1] == 50 and got["unknown"] == 0 and got["still"] == 0


def test_a_full_style_no_spare_cash_and_an_ideas_risk():
    got = js("""
      const run = (g, x) => { const b = G.book({ platforms: [{ id: "e", cash: 50000 }], sales: g.sales || [], ideas: [{ key: "a", conn: "e", total: 5000, loss: 100, market: "equity", rate: "low", style: "long", state: null, ...x }], risk: { now: 0, limit: 9e9, crypto: 0, cryptoLimit: 9e9 }, gates: G.rooms({ s: S, B, total: 100000, cash: 50000, trades: [], open: 0, today: 0, month: 0, sea: null, ...g }) }); return (b.why.a || {}).code || "on"; };
      const long = { market: "equity", style: "long", rate: "low", size: 37000, worth: 37000 };
      console.log(JSON.stringify([run({}, {}), run({ trades: [long] }, {}), run({ trades: [long], sales: [{ id: "s", conn: "e", usd: 10000, risk: 0, on: true, state: null, market: "equity", rate: "low", style: "long" }] }, {}), run({ cash: 18000 }, {}), run({}, { release: { at: "x" } }), run({ s: { ...S, risk: { level: "cautious" } } }, { rate: "high" }), run({ trades: [{ ...long, style: "hold" }] }, {}),
        G.rateOf(1.5, "equity", B), G.rateOf(1.5, "crypto", B), G.rateOf(2, "equity", B), G.rateOf(6, "equity", B), G.rateOf(null, "equity", B)]))""")
    assert got == ["on", "style", "on", "spare", "release", "high", "on", "low", "med", "med", "high", "high"]


def test_what_cant_be_read_and_borrowed_money():
    got = js("""
      const x = { key: "a", conn: "e", total: 500, loss: 10, market: "equity", rate: "med", style: "swing", state: null }, base = { s: S, B, total: 10000, cash: 5000, trades: [], open: 0, today: 0, month: 0, sea: null };
      const run = (g, more, sales = [], i = x) => { const b = G.book({ platforms: [{ id: "e", cash: 5000 }], sales, ideas: [i], risk: { now: 0, limit: 9e9, crypto: 0, cryptoLimit: 9e9 }, gates: { ...G.rooms({ ...base, ...g }), ...more } }); return (b.why.a || {}).code || "on"; };
      const levered = { market: "equity", style: "swing", rate: "med", size: 5000, worth: 1000 };
      console.log(JSON.stringify([run({}, { unread: true }), run({}, { reading: true }), run({}, { reading: true }, [], { ...x, rate: "low" }), run({ trades: [levered] }), run({ trades: [levered] }, {}, [{ id: "s", conn: "e", usd: 1000, size: 5000, risk: 0, on: true, state: null, market: "equity", rate: "med", style: "swing" }]), G.rooms({ ...base, trades: [{ market: "equity", size: 5000, worth: 1000, copied: true }] }).most.swing]))""")
    assert got == ["unread", "reading", "on", "market", "on", 4500]


def test_releases_platforms_and_ladders():
    got = js("""
      const cpi = [{ at: "2027-01-13T13:30:00+00:00", name: "CPI" }], at = (t) => !!G.releaseNear(cpi, B, Date.parse(t)), rows = [{ platform: "etoro", trades: ["crypto", "equity"] }, { platform: "binance", trades: ["crypto"] }];
      const on = G.ticksOf(S, rows, { binance: { crypto: true } }), l = (x, r) => G.startOf({ ...S, ladder: { ...S.ladder, ...x } }, r);
      console.log(JSON.stringify({ near: [at("2027-01-12T13:29:00Z"), at("2027-01-12T13:30:00Z"), at("2027-01-13T14:29:00Z"), at("2027-01-13T14:30:00Z")], on, both: G.ticksOf(S, rows, {}), pick: [G.placeOf({ platforms: { first: { crypto: "binance" } } }, { crypto: ["etoro", "binance"] }, "crypto", "etoro"), G.placeOf(S, { crypto: ["etoro", "binance"] }, "crypto", "binance"), G.placeOf(S, { crypto: [] }, "crypto", "etoro")],
        auto: l({}, "ranging"), three: l({ steps: 4 }, "trending_up"), fib: l({ place: "fib", shape: "equal" }, "trending_up") }))""")
    assert got["near"] == [False, True, True, False]
    assert got["on"] == {"equity": ["etoro"], "crypto": ["binance"]} and got["both"]["crypto"] == ["etoro", "binance"] and got["pick"] == ["binance", "binance", None]
    assert got["auto"] == {"place": "single", "orders": 1, "market": "trending"} and got["three"] == {"place": "moves", "orders": 4, "market": "trending"} and got["fib"] == {"place": "fib", "orders": 3, "market": "consolidating"}
