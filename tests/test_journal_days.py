"""The Journal's day logic (web/src/lib/days.js, 29 Nov 2026): days in the member's own time zone, months and weeks,
how a day went against its plan, and the run of check-ins. Run with Node; skipped when Node is not installed."""

import json
import os
import shutil
import subprocess
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = shutil.which("node")

CHECKS = r"""
import * as d from "DAYS";
const out = {
  bangkok: d.dayIn("2026-11-28T19:30:00Z", "Asia/Bangkok"),     // 02:30 on the 29th in Bangkok
  utc: d.dayIn("2026-11-28T19:30:00Z", "UTC"),
  ny: d.dayIn("2026-11-29T03:00:00Z", "America/New_York"),       // still the 28th in New York
  badZone: d.dayIn("2026-11-28T12:00:00Z", "Not/AZone"),
  shift: [d.shiftDay("2026-02-28", 1), d.shiftDay("2026-03-01", -1), d.shiftDay("2026-12-31", 1)],
  monday: [d.mondayOf("2026-11-29"), d.mondayOf("2026-11-23"), d.weekdayOf("2026-11-29")],
  feb: d.monthDays("2026-02-14").length, nov: d.monthDays("2026-11-29").length, first: d.monthDays("2026-11-29")[0],
  isDay: [d.isDay("2026-11-29"), d.isDay("2026-13-01x"), d.isDay("")],
  states: [d.dayState(null), d.dayState({ plan: [{ t: "a", s: null }] }), d.dayState({ plan: [], mood: 3 }),
           d.dayState({ plan: [{ t: "a", s: "k" }, { t: "b", s: "k" }] }), d.dayState({ plan: [{ t: "a", s: "n" }] }),
           d.dayState({ plan: [{ t: "a", s: "k" }, { t: "b", s: "n" }] }), d.dayState({ plan: [{ t: "a", s: "p" }, { t: "b", s: null }], checked_in_at: "x" })],
  runToday: d.streak({ "2026-11-29": { mood: 4 }, "2026-11-28": { checked_in_at: "x" }, "2026-11-27": { mood: 1 }, "2026-11-25": { mood: 2 } }, "2026-11-29"),
  runOpen: d.streak({ "2026-11-28": { mood: 4 }, "2026-11-27": { mood: 4 } }, "2026-11-29"),
  runNone: d.streak({ "2026-11-29": { plan: [{ t: "a" }] } }, "2026-11-29"),
};
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(NODE is None, reason="Node is not installed")
def test_journal_days():
    days = os.path.join(ROOT, "web", "src", "lib", "days.js")
    with tempfile.TemporaryDirectory() as folder:
        shutil.copy(days, os.path.join(folder, "days.mjs"))
        script = os.path.join(folder, "check.mjs")
        open(script, "w").write(CHECKS.replace("DAYS", "./days.mjs"))
        got = json.loads(subprocess.run([NODE, script], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert got["bangkok"] == "2026-11-29" and got["utc"] == "2026-11-28" and got["ny"] == "2026-11-28"
    assert got["badZone"]                                   # an unknown zone falls back to the device's, never breaks
    assert got["shift"] == ["2026-03-01", "2026-02-28", "2027-01-01"]
    assert got["monday"] == ["2026-11-23", "2026-11-23", 6]
    assert (got["feb"], got["nov"], got["first"]) == (28, 30, "2026-11-01")
    assert got["isDay"] == [True, False, False]
    assert got["states"] == ["", "", "c", "k", "n", "p", "p"]
    assert got["runToday"] == 3 and got["runOpen"] == 2 and got["runNone"] == 0
