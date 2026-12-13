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
    assert early.value["score"] == 10 and early.available_at.startswith("2026-12-06T00:05")
    late = _insight(rows, "2026-12-06T23:30:00Z")
    assert late.value["score"] == 64                        # the signal turns the stored row round (group 3)


def test_rebuilt_and_old_rows_count_from_the_end_of_their_day():
    rows = [{"day": "2026-12-04", "crowding": 5, "rebuilt": True, "updated_at": "2026-12-20T00:00:00+00:00"},
            {"day": "2026-12-05", "crowding": 7}]               # written before the times were kept
    r = _insight(rows, "2026-12-05T20:00:00Z")
    assert r.value["score"] == -5 and r.backfilled and r.available_at.startswith("2026-12-05T00:05")
    assert _insight(rows, "2026-12-06T00:01:00Z").value["score"] == -5        # the last hour isn't in yet
    assert _insight(rows, "2026-12-06T00:06:00Z").value["score"] == -7
    stock = [{"day": "2026-12-04", "squeeze": 30, "rebuilt": True}]
    assert _insight(stock, "2026-12-05T04:00:00Z", "insights.squeeze", "equity", "AAPL").status == "missing_data"
    assert _insight(stock, "2026-12-05T05:00:00Z", "insights.squeeze", "equity", "AAPL").value["score"] == 30


def test_recorded_only_leaves_out_rebuilt_days():
    rows = [{"day": "2026-12-04", "crowding": 5, "rebuilt": True},
            {"day": "2026-12-05", "crowding": 7, "updated_at": "2026-12-05T10:00:00+00:00"}]
    si.LOADER = lambda key: {"rows": rows}
    sl.engine.clear_cache()
    try:
        ctx = sl.DataContext("crypto", "bitcoin", candle_loader=lambda *a: {"error": "none"}, now="2026-12-05T09:00:00Z")
        d = sl.REGISTRY.get("insights.crowding", 1)
        r = list(sl.evaluate([SignalRef.make(d, "1D", recorded_only=True)], ctx).values())[0]
    finally:
        si.LOADER = si.default_loader
    assert r.status == "missing_data"


def test_insider_buys_count_from_the_filing_deadline_plus_a_day():
    assert ai.filed_by("2026-12-03") == "2026-12-08"          # Thursday -> Tuesday (2 business days + 1)
    assert ai.filed_by("2026-11-25") == "2026-12-01"          # Thanksgiving (26 Nov) doesn't count
    assert ai.filed_by("2026-12-23") == "2026-12-29"          # Christmas doesn't count
    d = {"insiders": [{"date": "2026-12-03", "kind": "buy", "name": "A", "value": 2e5}]}
    rows = {r["day"]: r for r in ai.backfill_rows(d, date(2026, 12, 12), days=10)}
    assert rows["2026-12-07"]["insider_buying"] == 0 and rows["2026-12-08"]["insider_buying"] > 0


def test_earnings_count_once_the_move_is_known():
    rep = {"at": "2026-12-03T21:00:00", "actual": 1.2, "surprise": 5.0, "move": 3.0, "move_on": "2026-12-04"}
    rows = {r["day"]: r for r in ai.backfill_rows({"earnings": [rep]}, date(2026, 12, 10), days=8)}
    assert "2026-12-03" not in rows and rows["2026-12-04"]["earnings_drift"] > 0
    old = {k: v for k, v in rep.items() if k != "move_on"}     # saved before move_on: not used for a rebuild
    assert not ai.backfill_rows({"earnings": [old]}, date(2026, 12, 10), days=8)
    closes = [("2026-12-03", 100.0), ("2026-12-04", 103.0)]
    after = ai.earnings_reactions([{"at": "2026-12-03T16:30:00-05:00", "actual": 1.0}], closes)
    assert after[0]["move_on"] == "2026-12-04"                 # after the close: the next day's close
    before = ai.earnings_reactions([{"at": "2026-12-04T08:00:00-05:00", "actual": 1.0}], closes)
    assert before[0]["move_on"] == "2026-12-04"                # before the open: that day's close


def test_a_rebuild_never_overwrites_a_recorded_day():
    rows = [{"day": "2026-07-01", "rebuilt": None}, {"day": "2026-08-01", "rebuilt": True},
            {"day": "2026-08-02", "rebuilt": False}]
    assert ai.recorded_days(rows) == {"2026-07-01", "2026-08-02"}


class _DB:
    """Records calls to the table, enough for _backfill and the crowding writer."""
    def __init__(self, have=None, fail=False):
        self.have, self.fail, self.calls = have or [], fail, []

    def table(self, name):
        db = self

        class Q:
            def __init__(self):
                self.op = None

            def __getattr__(self, attr):
                def f(*a, **k):
                    if attr in ("select", "upsert", "delete"):
                        self.op = (attr, a, k)
                        db.calls.append((attr, a, k))
                    elif self.op:
                        db.calls[-1] = (*db.calls[-1], (attr, a))
                    return self
                return f

            def execute(self):
                if db.fail:
                    raise RuntimeError("down")
                return type("R", (), {"data": db.have if self.op and self.op[0] == "select" else []})()
        return Q()


def test_a_redo_replaces_rebuilt_days_removes_stale_ones_and_raises_on_failure():
    d = {"insiders": [{"date": "2026-12-03", "kind": "buy", "name": "A", "value": 2e5}]}
    have = [{"day": "2026-12-09", "rebuilt": False}, {"day": "2026-06-14", "rebuilt": True}]   # 06-14: no longer made
    db = _DB(have)
    ai._backfill(db, "Stock|X", d, date(2026, 12, 12), redo=True)
    ups = [c for c in db.calls if c[0] == "upsert"]
    days = {r["day"] for c in ups for r in c[1][0]}
    assert "2026-12-09" not in days and "2026-12-08" in days            # the recorded day is kept
    gone = [c for c in db.calls if c[0] == "delete"]
    assert gone and any(x == ("in_", ("day", ["2026-06-14"])) for x in gone[0][3:])
    try:
        ai._backfill(_DB(fail=True), "Stock|X", d, date(2026, 12, 12), redo=True)
        raised = False
    except RuntimeError:
        raised = True
    assert raised
    ai._backfill(_DB(fail=True), "Stock|X", d, date(2026, 12, 12), redo=False)     # a first fill just logs


def test_crowding_never_overwrites_a_recorded_day(monkeypatch):
    import service.crowding as cr
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    old_day = (now - timedelta(days=5)).replace(hour=23, minute=0, second=0, microsecond=0)
    rows = [{"at": old_day.isoformat(), "crowding": 10}, {"at": now.replace(minute=0, second=0, microsecond=0).isoformat(), "crowding": 20}]
    db = _DB()
    monkeypatch.setattr(cr, "_db", lambda: db)
    monkeypatch.setattr(cr, "COINS", {"bitcoin": "BTCUSDT"})
    monkeypatch.setattr(cr, "collect", lambda *a: rows)
    monkeypatch.setattr(cr.time, "sleep", lambda s: None)
    cr.record_once(limit=500)
    ins = [c for c in db.calls if c[0] == "upsert" and isinstance(c[1][0], dict)]
    by_day = {c[1][0]["day"]: c for c in ins}
    old = by_day[old_day.date().isoformat()]
    new = by_day[now.date().isoformat()]
    assert old[1][0]["rebuilt"] is True and old[2].get("ignore_duplicates") is True
    assert new[1][0]["rebuilt"] is False and not new[2].get("ignore_duplicates")


def test_the_drivers_history_is_never_replaced_after_a_failed_download():
    assert cf_drivers.load_history(lambda: (_ for _ in ()).throw(RuntimeError("Object not found"))) == {}
    try:
        cf_drivers.load_history(lambda: (_ for _ in ()).throw(RuntimeError("503 Service Unavailable")))
        stopped = False
    except RuntimeError:
        stopped = True
    assert stopped
    assert cf_drivers.load_history(lambda: b'{"assets": {}}') == {"assets": {}}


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


def test_a_driver_missing_from_todays_file_still_reads_its_history():
    hist = {"assets": {"GC=F": {"positioning": [{"as_of": "2026-12-09", "reading": 40,
                                                  "first_seen_at": "2026-12-12T06:00:00+00:00"}]}}}
    data = {"made_at": "2026-12-20T06:00:00+00:00", "assets": {}, "history": hist}
    sd.LOADER = lambda: data
    sl.engine.clear_cache()
    try:
        ctx = sl.DataContext("equity", "GC=F", candle_loader=lambda *a: {"error": "none"}, now="2026-12-15T00:00:00Z")
        r = list(sl.evaluate([SignalRef.make(sl.REGISTRY.get("drivers.positioning", 1), "1D")], ctx).values())[0]
    finally:
        sd.LOADER = sd.default_loader
    assert r.value["score"] == 40


def test_a_year_the_holiday_list_does_not_cover_gets_another_day():
    assert ai.filed_by("2030-06-04") == "2030-06-10"           # Tuesday + 4 business days


def test_a_redo_without_the_insider_feed_is_tried_again_up_to_three_times(monkeypatch):
    monkeypatch.setattr(ai, "_backfill", lambda *a, **k: None)
    db = _DB()
    for n in (1, 2, 3):
        monkeypatch.setitem(ai.REDO_TRIES, "Stock|X", n - 1)        # as _checked reads the saved count
        data = {"insiders": None, "readings": {}}
        ai._save(db, "Stock|X", "stock", data, redo=True)
        assert data["v"] == ai.DATA_VERSION - 1 and data["redo_tries"] == n
    monkeypatch.setitem(ai.REDO_TRIES, "Stock|X", 3)
    data = {"insiders": None, "readings": {}}
    ai._save(db, "Stock|X", "stock", data, redo=True)
    assert data["v"] == ai.DATA_VERSION                             # after 3 tries it is saved as it is
    data = {"insiders": [], "readings": {}}
    monkeypatch.setitem(ai.REDO_TRIES, "Stock|X", 0)
    ai._save(db, "Stock|X", "stock", data, redo=True)
    assert data["v"] == ai.DATA_VERSION


def test_todays_reading_is_saved_even_when_the_redo_fails(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(ai, "_backfill", boom)
    db = _DB()
    try:
        ai._save(db, "Stock|X", "stock", {"insiders": [], "readings": {"squeeze": 10}}, redo=True)
    except RuntimeError:
        pass
    ups = [c for c in db.calls if c[0] == "upsert"]
    assert ups and ups[0][1][0]["squeeze"] == 10 and len(ups) == 1        # the reading, not the facts


class _MemDB:
    """A fake table that remembers what was written, for the new-stock path."""
    def __init__(self):
        self.rows = {}

    def table(self, name):
        db = self

        class Q:
            def __init__(self):
                self.op, self.payload, self.filters, self.kw = None, None, [], {}

            def select(self, *a):
                self.op = "select"
                return self

            def upsert(self, payload, **kw):
                self.op, self.payload, self.kw = "upsert", payload, kw
                return self

            def delete(self):
                self.op = "delete"
                return self

            def __getattr__(self, attr):
                def f(*a, **k):
                    self.filters.append((attr, a))
                    return self
                return f

            def execute(self):
                if name != "insight_readings":
                    return type("R", (), {"data": []})()
                if self.op == "upsert":
                    for r in (self.payload if isinstance(self.payload, list) else [self.payload]):
                        k = (r["asset_key"], r["day"])
                        if k in db.rows and self.kw.get("ignore_duplicates"):
                            continue
                        db.rows[k] = {**db.rows.get(k, {}), **r}
                    return type("R", (), {"data": []})()
                rows = list(db.rows.values())
                for attr, a in self.filters:
                    if attr == "eq":
                        rows = [r for r in rows if r.get(a[0]) == a[1]]
                    elif attr == "gte":
                        rows = [r for r in rows if str(r.get(a[0])) >= a[1]]
                    elif attr == "lt":
                        rows = [r for r in rows if str(r.get(a[0])) < a[1]]
                return type("R", (), {"data": rows})()
        return Q()


def test_a_new_stock_gets_its_rebuilt_days():
    db = _MemDB()
    data = {"insiders": [{"date": "2026-11-03", "kind": "buy", "name": "A", "value": 2e5}], "readings": {"squeeze": 10}}
    ai._save(db, "Stock|NEW", "stock", data, redo=False)
    rebuilt = [r for r in db.rows.values() if r.get("rebuilt") is True]
    today = [r for r in db.rows.values() if r.get("rebuilt") is False]
    assert len(today) == 1 and len(rebuilt) >= 170


def test_study_only_settings_never_reach_the_editors():
    import lattice_editor as le
    cat = {s["id"]: s for s in le.catalogue()}
    for sid in ("insights.squeeze", "insights.crowding", "flows.btc_etf"):
        if sid in cat:
            assert "recorded_only" not in cat[sid]["params"] and "point_in_time" not in cat[sid]["params"]


def test_study_only_settings_are_dropped_by_the_set_editor_too():
    import lattice_sets as ls
    assert ls._clean_params({"recorded_only": "0", "length": 20}) == {"length": 20}
