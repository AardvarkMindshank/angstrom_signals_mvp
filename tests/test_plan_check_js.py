"""🎫 web/src/lib/planCheck.js: a ticket plan against what happened (21 Dec 2026). Runs the module in Node with a
stub translator. Skipped when Node is not installed."""
import json
import os
import shutil
import subprocess
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = shutil.which("node")

PLAN = {"id": 1, "account": "demo", "side": "long", "status": "done", "tp1_at": "2026-12-09T11:20:00Z",
        "plan": {"orders": [{"price": 140, "stop": 129.5}, {"price": 136.5, "stop": 129.5}], "tp1": 152, "purpose": {"kind": "dip"}},
        "events": [
            {"t": "2026-12-02T07:05:00Z", "k": "sent", "n": 3},
            {"t": "2026-12-09T11:25:00Z", "k": "remind", "what": "tp1", "view": "orders"},
            {"t": "2026-12-10T01:10:00Z", "k": "cancel", "order": "3", "left": 0},
            {"t": "2026-12-15T00:05:00Z", "k": "remind", "what": "trail", "view": "trail-146.5", "parts": ["20"]},
            {"t": "2026-12-16T13:14:00Z", "k": "move", "pid": "20", "from": 141, "to": 146.5},
            {"t": "2026-12-17T20:40:00Z", "k": "close", "how": "stop", "pid": "20", "price": 146.31}]}
TRIPS = [{"invested_usd": 1000, "entry_price": 140, "opened_at": "2026-12-03T02:12:00Z", "closed_at": "2026-12-17T20:40:00Z", "net_result_usd": 40},
         {"invested_usd": 1000, "entry_price": 136.5, "opened_at": "2026-12-04T15:47:00Z", "closed_at": "2026-12-17T20:40:00Z", "net_result_usd": 70}]


def _run(script: str):
    src = open(os.path.join(ROOT, "web", "src", "lib", "planCheck.js"), encoding="utf-8").read()
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "i18n.js"), "w").write(
            "export const T = (s, v = {}) => s.replace(/\\{(\\w+)\\}/g, (_, k) => (k in v ? v[k] : '{' + k + '}'));\n")
        open(os.path.join(d, "planCheck.mjs"), "w").write(src.replace('"./i18n.js"', '"./i18n.js"'))
        open(os.path.join(d, "run.mjs"), "w").write(script)
        out = subprocess.run([NODE, os.path.join(d, "run.mjs")], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(not NODE, reason="Node is not installed")
def test_steps_judge_only_the_members_own_actions():
    got = _run(f"""import {{ steps, outcome, keptVsNot }} from "./planCheck.mjs";
const plan = {json.dumps(PLAN)}, trips = {json.dumps(TRIPS)};
console.log(JSON.stringify({{ s: steps(plan, trips, Date.parse("2026-12-20T00:00:00Z")), o: outcome(plan, trips),
  v: keptVsNot([1,2,3,4,5].map(() => ({{kept: 3, of: 3, r: 1}})).concat([1,2,3,4,5].map(() => ({{kept: 1, of: 3, r: -0.5}})))) }}));""")
    tones = {x["key"]: x["tone"] for x in got["s"]["items"]}
    assert tones == {"wider": "good", "cancel": "good", "trail": "warn", "held": "good"}   # the 13h cancel is on time; the move a day late
    assert got["s"]["kept"] == 3 and got["s"]["of"] == 4 and got["s"]["late"] == 1 and got["s"]["seen"]
    o = got["o"]
    assert o["net"] == 110 and o["all"] and abs(o["risk"] - (1000 * 10.5 / 140 + 1000 * 7 / 136.5)) < 1e-6
    assert not got["v"]["ready"] and got["v"]["yesR"] == 1 and got["v"]["noR"] == -0.5      # 5 a side: too few to show


@pytest.mark.skipif(not NODE, reason="Node is not installed")
def test_a_real_platform_plan_says_steps_cant_be_seen():
    plan = {**PLAN, "account": "real", "events": [], "tp1_at": None, "plan": {**PLAN["plan"], "purpose": {"kind": "dip", "out_days": 5}}}
    got = _run(f"""import {{ steps }} from "./planCheck.mjs";
console.log(JSON.stringify(steps({json.dumps(plan)}, {json.dumps(TRIPS)})));""")
    assert not got["seen"] and got["items"] == [] and got["of"] == 0       # "Out by" is an expectation, not a step


@pytest.mark.skipif(not NODE, reason="Node is not installed")
def test_widening_the_safety_exit_is_caught():
    plan = {**PLAN, "events": PLAN["events"] + [{"t": "2026-12-16T14:00:00Z", "k": "move", "pid": "20", "from": 146.5, "to": 140}]}
    got = _run(f"""import {{ steps }} from "./planCheck.mjs";
console.log(JSON.stringify(steps({json.dumps(plan)}, {json.dumps(TRIPS)})));""")
    assert {x["key"]: x["tone"] for x in got["items"]}["wider"] == "bad"


@pytest.mark.skipif(not NODE, reason="Node is not installed")
def test_the_plans_own_exits_and_a_removed_safety_exit():
    # closed by hand after the earnings reminder: the plan's own exit; the safety exit taken off: caught
    ev = [e for e in PLAN["events"] if e["k"] != "close"] + [
        {"t": "2026-12-16T15:00:00Z", "k": "move", "pid": "20", "from": 146.5, "to": None, "removed": True},
        {"t": "2026-12-17T00:00:00Z", "k": "remind", "what": "earn", "view": ""},
        {"t": "2026-12-17T03:00:00Z", "k": "close", "how": "closed", "pid": "20", "price": 150}]
    lev = [{**t, "leverage": 5} for t in TRIPS]
    got = _run(f"""import {{ steps, outcome }} from "./planCheck.mjs";
console.log(JSON.stringify({{ s: steps({json.dumps({**PLAN, "events": ev})}, {json.dumps(TRIPS)}), o: outcome({json.dumps(PLAN)}, {json.dumps(lev)}) }}));""")
    tones = {x["key"]: (x["tone"], x["text"]) for x in got["s"]["items"]}
    assert tones["held"][0] == "good" and tones["wider"] == ("bad", "Safety exit taken off")
    assert abs(got["o"]["risk"] - 5 * (1000 * 10.5 / 140 + 1000 * 7 / 136.5)) < 1e-6           # leverage counts
