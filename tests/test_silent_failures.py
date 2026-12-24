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
