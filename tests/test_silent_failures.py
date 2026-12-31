"""24 Dec 2026: a NaN in one row made the share-list save fail while the job passed (fixes register R4)."""
import math

import equity_universe as eu


class _T:
    def __init__(self, log): self.log = log
    def upsert(self, rows):
        for r in rows:
            for v in r.values():
                assert not (isinstance(v, float) and not math.isfinite(v)), "NaN reached the database"
        self.log.append(len(rows)); return self
    def delete(self): return self
    def lt(self, *a): return self
    def execute(self): return self


class _DB:
    def __init__(self): self.log = []
    def table(self, name): return _T(self.log)


def test_blank_numbers_are_saved_as_none():
    u = {"built_at": "2026-12-24T00:00:00Z",
         "included": [{"ticker": "AAA", "name": "A", "rank": 1, "volume_usd": float("nan"), "price": 10.0}],
         "excluded": [{"ticker": "BBB", "name": "B", "reason": "thin"}]}
    db = _DB()
    assert eu.save(db, u) == 2
    assert eu.clean_row({"x": float("inf"), "y": 1.5}) == {"x": None, "y": 1.5}


def test_failed_candle_load_is_not_evaluated_and_not_stored():
    """Fixes register R2: a failed load is 'Not evaluated', so shared_evaluate never stores it."""
    import funnel_runner as fr
    rows = [{"id": "AAA", "answer": "unknown", "reason": "x could not be decided"}, {"id": "BBB", "answer": "yes"}]
    class C: pass
    c = C()
    out = fr.not_evaluated(rows, {"AAA": "1D: Yahoo Finance returned no candles"}, c)
    assert out[0]["reason"].startswith("Not evaluated") and out[1]["answer"] == "yes" and c.failed_loads == 1

    class Store:
        saved = []
        def get_answers(self, *a): return {}
        def put_answers(self, keep): self.saved.extend(keep)
    st = Store()
    ev = lambda doc, assets, cutoff: fr.not_evaluated([{"id": a[1], "answer": "unknown", "reason": "u"} for a in assets],
                                                     {"AAA": "1D: no"})
    import pandas as pd
    fr.shared_evaluate(st, ev, {"name": "t", "groups": [], "decision": {"version": 1, "rule": {}}},
                       [("equity", "AAA", "A"), ("equity", "BBB", "B")], pd.Timestamp("2026-12-23", tz="UTC"))
    assert [k["asset_key"] for k in st.saved] == ["equity:BBB"]


def test_rates_fall_back_and_problems_are_recorded(monkeypatch):
    """Fixes register R3: a stale or failing rate series falls back to the next; none left is a recorded problem."""
    import cf_drivers as cd
    from datetime import date

    def fred(sid, key, start, get=None):
        if sid == "IRSTCI01GBM156N":
            return [("2026-11-01", 4.0), ("2026-12-01", 3.75)]
        if sid.startswith("IR3TIB01GB"):
            return [("2026-01-01", 4.5)]
        if sid in ("WCESTUS1", "WGTSTUS1", "NW2_EPG0_SWO_R48_BCF"):
            return []
        return [("2026-12-01", 4.0)]
    monkeypatch.setattr(cd, "fetch_fred", fred)
    monkeypatch.setattr(cd, "fetch_eia", lambda sid, start: (_ for _ in ()).throw(RuntimeError("403")))
    monkeypatch.setattr(cd, "fetch_cot", lambda codes, since: {})
    out = cd.build("k", today=date(2026, 12, 24), log=lambda *_: None)
    assert out["sources"]["rates:GBP"] == "IRSTCI01GBM156N"
    assert any(p.startswith("Stocks: WCESTUS1") for p in out["problems"])


def test_eia_api_reads_weekly_values():
    import cf_drivers as cd

    class R:
        def raise_for_status(self): pass
        def json(self): return {"response": {"data": [{"period": "2026-12-12", "value": 421000},
                                                      {"period": "2026-12-05", "value": "420500"}, {"period": "2019-01-04", "value": 1}]}}
    seen = {}
    def get(url, timeout, params):
        seen.update(url=url, params=params); return R()
    out = cd.fetch_eia_api("WCESTUS1", "2020-01-01", key="k", get=get)
    assert out == [("2026-12-05", 420500.0), ("2026-12-12", 421000.0)]
    assert seen["url"].endswith("/PET.WCESTUS1.W") and seen["params"]["api_key"] == "k"


def test_replay_drivers_count_only_values_first_seen_by_then():
    """Fixes register R11: in a funnel replay the driver signals read the drivers history cut at the replay's time."""
    import pandas as pd
    from signal_library.replay import cut_driver_history

    h = {"assets": {"X": {"newest": 1}}, "history": {"assets": {"EURUSD=X": {"rates": [
        {"as_of": "2026-11-01", "reading": 10, "first_seen_at": "2026-11-05T00:00:00+00:00"},
        {"as_of": "2026-12-01", "reading": 20, "first_seen_at": "2026-12-05T00:00:00+00:00"}]}}}}
    got = cut_driver_history(h, pd.Timestamp("2026-12-01", tz="UTC"))
    assert got["assets"] == {}
    assert [e["reading"] for e in got["history"]["assets"]["EURUSD=X"]["rates"]] == [10]


def test_replay_driver_signal_reads_value_known_then_and_says_when_history_missing():
    """End to end (fixes register R11): a display replay at T gives the value first seen by T, not the newer one;
    a failed history download is an explicit error, not 'no reading'."""
    import pandas as pd
    from signal_library import engine, signals_drivers  # noqa: F401
    from signal_library.core import REGISTRY, SignalRef
    from signal_library.replay import DISPLAY, ReplayRun

    hist = {"assets": {"EURUSD=X": {"rates": [
        {"as_of": "2026-11-01", "reading": 10, "gap": 1.2, "change_3m": 0.1, "first_seen_at": "2026-11-05T00:00:00Z"},
        {"as_of": "2026-12-01", "reading": 20, "gap": 1.5, "change_3m": 0.3, "first_seen_at": "2026-12-05T00:00:00Z"}]}}}
    newest = {"EURUSD=X": {"rates": {"as_of": "2026-12-01", "reading": 20, "gap": 1.5}}}
    ref = SignalRef.make(REGISTRY.get("drivers.rate_gap", 1), "1D")
    t = pd.Timestamp("2026-12-02", tz="UTC")
    run = ReplayRun(DISPLAY, lambda *a: {"error": "none"}, drivers=lambda: {"assets": newest, "history": hist},
                    check_certification=False)
    got = engine.evaluate([ref], run.context("equity", "EURUSD=X", t))[ref.instance_key]
    assert got.value["gap"] == 1.2
    bad = ReplayRun(DISPLAY, lambda *a: {"error": "none"}, check_certification=False,
                    drivers=lambda: {"assets": newest, "history": {}, "history_error": "The drivers history could not be loaded (HTTP 500)."})
    got = engine.evaluate([ref], bad.context("equity", "EURUSD=X", t))[ref.instance_key]
    assert any("history could not be loaded" in n for n in got.notes)


def test_eia_timeouts_are_asked_again_and_a_wrong_key_is_not(monkeypatch):
    """31 Dec 2026: the EIA's data service timed out on one or more stocks series three runs in a row, each series
    loading on another run, and the stocks were left out of the drivers file. A timeout is now asked again."""
    import pytest
    import requests

    import cf_drivers as cd

    calls = []
    def slow_then_fine(sid, start):
        calls.append(sid)
        if len(calls) < 3:
            raise requests.ReadTimeout("slow")
        return [("2026-12-25", 428269.0)]
    assert cd.fetch_eia_api_retrying("WCESTUS1", "2020-01-01", fetch=slow_then_fine, wait=0) == [("2026-12-25", 428269.0)]
    assert len(calls) == 3

    calls.clear()
    def no_key(sid, start):
        calls.append(sid)
        raise RuntimeError("no EIA_API_KEY")
    with pytest.raises(RuntimeError):
        cd.fetch_eia_api_retrying("WCESTUS1", "2020-01-01", fetch=no_key, wait=0)
    assert len(calls) == 1

    # every try timing out: recorded in the file's problems list, which the daily check reads
    monkeypatch.setattr(cd, "EIA_WAIT", 0)
    monkeypatch.setattr(cd, "fetch_eia_api", lambda sid, start: (_ for _ in ()).throw(requests.ReadTimeout("slow")))
    monkeypatch.setattr(cd, "fetch_eia", lambda sid, start: (_ for _ in ()).throw(RuntimeError("403")))
    monkeypatch.setattr(cd, "fetch_fred", lambda sid, key, start, get=None: [("2026-12-01", 4.0)])
    monkeypatch.setattr(cd, "fetch_cot", lambda codes, since: {})
    from datetime import date
    out = cd.build("k", today=date(2026, 12, 31), log=lambda *_: None)
    assert any(p.startswith("Stocks: WCESTUS1") and "3 tries" in p and "ReadTimeout" in p for p in out["problems"])


def test_the_daily_drivers_line_is_not_ok_with_a_part_missing():
    from datetime import datetime, timezone

    import admin_watch

    now = datetime(2026, 12, 31, 7, tzinfo=timezone.utc)
    d = {"made_at": "2026-12-31T03:44:00+00:00", "assets": {"CL=F": {}}, "problems": ["Stocks: WCESTUS1 could not be loaded"]}
    lines = admin_watch.drivers_lines(d, now)
    assert "PROBLEMS" in lines[0] and lines[1].strip().startswith("Stocks: WCESTUS1")
    assert ": ok," in admin_watch.drivers_lines({**d, "problems": []}, now)[0]
    assert "STALE" in admin_watch.drivers_lines({**d, "made_at": "2026-12-29T03:44:00+00:00"}, now)[0]
