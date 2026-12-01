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
  // trading days: P = a course, C = checked in; traded = days with trades of their own
  ...(() => {
    const P = [{ t: "a", s: "k" }], C = "x", from = "2026-11-01";
    const on = (set) => (day) => set.includes(day);
    return {
      trading: [d.tradingDay(null, false), d.tradingDay(null, true), d.tradingDay({ plan: P }, false), d.tradingDay({ mood: 3 }, false),
                d.tradingDay({ traded: true }, false), d.tradingDay({ traded: false, plan: P }, true)],
      journaled: [d.journaled({ plan: P }), d.journaled({ plan: P, mood: 2 }), d.journaled({ checked_in_at: C })],
      // days off between trading days never break the run
      runGaps: d.streak({ "2026-11-29": { plan: P, checked_in_at: C }, "2026-11-26": { plan: P, mood: 3 }, "2026-11-20": { plan: P, mood: 3 } },
        on([]), "2026-11-29", from),
      // today open; the last trading day before it waits for this morning's check-in; the one before that counts
      runMorning: d.streak({ "2026-11-29": { plan: P }, "2026-11-27": { plan: P }, "2026-11-26": { plan: P, mood: 4 } }, on([]), "2026-11-29", from),
      // two trading days without a check-in: the run stops at the older one
      runBroken: d.streak({ "2026-11-28": { plan: P }, "2026-11-27": { plan: P }, "2026-11-26": { plan: P, mood: 4 } }, on([]), "2026-11-29", from),
      // trades with no course charted: checked in, but not journaled, so the run stops there
      runNoCourse: d.streak({ "2026-11-28": { plan: P, mood: 3 }, "2026-11-27": { mood: 3 } }, on(["2026-11-27"]), "2026-11-29", from),
      // a day marked "didn't trade" is skipped even with trades
      runMarked: d.streak({ "2026-11-28": { plan: P, mood: 3 }, "2026-11-27": { traded: false }, "2026-11-26": { plan: P, mood: 3 } }, on(["2026-11-27"]), "2026-11-29", from),
      last: [d.lastTradingDay({ "2026-11-27": { plan: P } }, on(["2026-11-25"]), "2026-11-29", from),
             d.lastTradingDay({}, on(["2026-11-25"]), "2026-11-29", from), d.lastTradingDay({}, on([]), "2026-11-29", from)],
    };
  })(),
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
    assert got["trading"] == [False, True, True, False, True, False]
    assert got["journaled"] == [False, True, False]
    assert (got["runGaps"], got["runMorning"], got["runBroken"], got["runNoCourse"], got["runMarked"]) == (3, 1, 0, 1, 2)
    assert got["last"] == ["2026-11-27", "2026-11-25", None]
