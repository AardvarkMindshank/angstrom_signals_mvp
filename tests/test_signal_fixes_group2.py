"""Signal fixes group 2 (approved by Angus, 13 Dec 2026): a value counts only from when it was known."""

from datetime import date

import pandas as pd

import asset_insights as ai
import cf_drivers
import signal_library as sl
from signal_library import signals_drivers as sd
from signal_library import signals_insights as si
from signal_library.core import SignalRef


def _insight(rows, now, sig="insights.crowding", kind="crypto", aid="bitcoin"):
    si.LOADER = lambda key: {"rows": rows}
    sl.engine.clear_cache()
    try:
        ctx = sl.DataContext(kind, aid, candle_loader=lambda *a: {"error": "none"}, now=now)
        return list(sl.evaluate([SignalRef.make(sl.REGISTRY.get(sig, 1), "1D")], ctx).values())[0]
    finally:
        si.LOADER = si.default_loader


def test_a_row_counts_from_when_its_values_were_last_written():
    rows = [{"day": "2026-12-05", "crowding": -10, "updated_at": "2026-12-06T00:05:00+00:00"},
            {"day": "2026-12-06", "crowding": -64, "updated_at": "2026-12-06T23:00:00+00:00"}]
    early = _insight(rows, "2026-12-06T09:00:00Z")          # the 23:00 value isn't known at 09:00
    assert early.value["score"] == -10 and early.available_at.startswith("2026-12-06T00:05")
    late = _insight(rows, "2026-12-06T23:30:00Z")
    assert late.value["score"] == -64


def test_rebuilt_and_old_rows_count_from_the_end_of_their_day():
    rows = [{"day": "2026-12-04", "crowding": 5, "rebuilt": True, "updated_at": "2026-12-20T00:00:00+00:00"},
            {"day": "2026-12-05", "crowding": 7}]               # written before the times were kept
    r = _insight(rows, "2026-12-05T20:00:00Z")
    assert r.value["score"] == 5 and r.backfilled and r.available_at.startswith("2026-12-05T00:00")
    assert _insight(rows, "2026-12-06T00:01:00Z").value["score"] == 7


def test_insider_buys_count_from_the_filing_deadline():
    assert ai.filed_by("2026-12-03") == "2026-12-07"          # Thursday -> Monday
    d = {"insiders": [{"date": "2026-12-03", "kind": "buy", "name": "A", "value": 2e5}]}
    rows = {r["day"]: r for r in ai.backfill_rows(d, date(2026, 12, 10), days=8)}
    assert rows["2026-12-04"]["insider_buying"] == 0 and rows["2026-12-07"]["insider_buying"] > 0


def test_earnings_count_once_the_move_is_known():
    rep = {"at": "2026-12-03T21:00:00", "actual": 1.2, "surprise": 5.0, "move": 3.0, "move_on": "2026-12-04"}
    rows = {r["day"]: r for r in ai.backfill_rows({"earnings": [rep]}, date(2026, 12, 10), days=8)}
    assert "2026-12-03" not in rows and rows["2026-12-04"]["earnings_drift"] > 0
    old = {k: v for k, v in rep.items() if k != "move_on"}     # saved before move_on: not used for a rebuild
    assert not ai.backfill_rows({"earnings": [old]}, date(2026, 12, 10), days=8)
    closes = [("2026-12-03", 100.0), ("2026-12-04", 103.0)]
    after = ai.earnings_reactions([{"at": "2026-12-03T16:30:00-05:00", "actual": 1.0}], closes)
    assert after[0]["move_on"] in (None, "2026-12-04")


def test_a_rebuild_never_overwrites_a_recorded_day():
    rows = [{"day": "2026-06-01", "rebuilt": None, "target_room": None, "squeeze": None},   # the first rebuild
            {"day": "2026-07-01", "rebuilt": None, "target_room": 12, "squeeze": None},    # recording began
            {"day": "2026-07-02", "rebuilt": None, "target_room": None, "squeeze": None},
            {"day": "2026-08-01", "rebuilt": True}, {"day": "2026-08-02", "rebuilt": False}]
    assert ai.recorded_days(rows) == {"2026-07-01", "2026-07-02", "2026-08-02"}


def test_drivers_count_from_when_first_seen():
    hist = {}
    run1 = {"made_at": "2026-12-12T06:00:00+00:00",
            "assets": {"GC=F": {"positioning": {"as_of": "2026-12-09", "reading": 40, "weeks": [1, 2]}}}}
    cf_drivers.merge_history(hist, run1)
    run2 = {"made_at": "2026-12-13T06:00:00+00:00",
            "assets": {"GC=F": {"positioning": {"as_of": "2026-12-09", "reading": 40}}}}
    cf_drivers.merge_history(hist, run2)
    assert run2["assets"]["GC=F"]["positioning"]["first_seen_at"] == "2026-12-12T06:00:00+00:00"
    run3 = {"made_at": "2026-12-20T06:00:00+00:00",
            "assets": {"GC=F": {"positioning": {"as_of": "2026-12-16", "reading": 55}}}}
    cf_drivers.merge_history(hist, run3)
    assert len(hist["assets"]["GC=F"]["positioning"]) == 2 and "weeks" not in hist["assets"]["GC=F"]["positioning"][0]
    data = {**run3, "history": hist}

    def read(now):
        sd.LOADER = lambda: data
        sl.engine.clear_cache()
        try:
            ctx = sl.DataContext("equity", "GC=F", candle_loader=lambda *a: {"error": "none"}, now=now)
            return list(sl.evaluate([SignalRef.make(sl.REGISTRY.get("drivers.positioning", 1), "1D")], ctx).values())[0]
        finally:
            sd.LOADER = sd.default_loader
    assert read("2026-12-11T00:00:00Z").status == "missing_data"          # nothing seen yet
    mid = read("2026-12-18T00:00:00Z")                                     # the 16 Dec value isn't out yet
    assert mid.value["score"] == 40 and mid.available_at.startswith("2026-12-12T06:00")
    assert read("2026-12-20T07:00:00Z").value["score"] == 55
