"""Data review step 7 (25 Dec 2026): one FRED loader, one Fear & Greed loader, and Tides that say what they lack."""
import pandas as pd
import pytest

import fear_greed
import fred
import tides as td

SECRET = "sekrit-key"


class R:
    def __init__(self, status=200, body=None, text=""):
        self.status_code, self._body, self.text = status, body or {}, text

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code != 200:
            raise RuntimeError(self.status_code)


OBS = {"observations": [{"date": "2026-12-22", "value": "4.1"}, {"date": "2026-12-23", "value": "."},
                        {"date": "2026-12-21", "value": "4.0"}]}
TEXT = "observation_date,DGS2\n2026-12-21,4.0\n2026-12-22,4.1\n2026-12-23,.\n"


def test_both_routes_give_the_same_answer():
    ask = lambda service: lambda url, timeout, params: service if url == fred.SERVICE else R(text=TEXT)
    want = [("2026-12-21", 4.0), ("2026-12-22", 4.1)]
    assert fred.series("DGS2", key=SECRET, get=ask(R(body=OBS))) == want and fred.ROUTES["DGS2"] == "service"
    assert fred.series("DGS2", key=SECRET, get=ask(R(status=500))) == want and fred.ROUTES["DGS2"] == "csv"
    assert fred.series("DGS2", key="", get=ask(R(status=500))) == want
    assert fred.series("DGS2", "2026-12-22", key="", get=ask(None)) == want[1:]
    assert fred.series("DGS2", key="", get=ask(None), newest=1) == want[1:]


def test_an_error_never_carries_the_key():
    def get(url, timeout, params):
        raise RuntimeError(f"failed: {url}?api_key={params.get('api_key')}")
    with pytest.raises(fred.FredError) as e:
        fred.series("DGS2", key=SECRET, get=get)
    assert SECRET not in str(e.value) and "DGS2" in str(e.value)
    assert e.value.__suppress_context__

    import tides_history as th
    import requests
    mp = pytest.MonkeyPatch()
    mp.setattr(requests, "get", get)
    with pytest.raises(fred.FredError) as e:
        th.fetch_first_releases("CPIAUCNS", SECRET)
    mp.undo()
    assert SECRET not in str(e.value)


def test_an_error_page_is_not_a_series():
    with pytest.raises(fred.FredError):
        fred.series("X", key="", get=lambda *a, **k: R(text="<html>\n<p>Sorry, 1</p>\n"))


def test_fear_greed_newest_first_and_never_empty():
    body = {"data": [{"value": "30", "value_classification": "Fear", "timestamp": "1766534400"},
                     {"value": "40", "value_classification": "Neutral", "timestamp": "1766620800"}, {"value": "x"}]}
    got = fear_greed.read(2, get=lambda *a, **k: R(body=body))
    assert [g["value"] for g in got] == [40, 30] and got[0]["label"] == "Neutral" and got[0]["day"] > got[1]["day"]
    with pytest.raises(RuntimeError):
        fear_greed.read(2, get=lambda *a, **k: R(body={"data": []}))




def test_tides_keep_the_real_day_name_what_is_missing_and_drop_a_dead_source():
    today = pd.Timestamp.now().normalize()
    s = lambda last: pd.Series(range(1, 601), index=pd.bdate_range(end=last, periods=600), dtype=float)
    held = td.series_for("fear", {"^VIX": s(today - pd.Timedelta(days=4))})
    got = td.read_current("fear", held)
    assert got["status"] == "ok" and pd.Timestamp(got["as_of"]) <= today - pd.Timedelta(days=4)
    dead = td.series_for("fear", {"^VIX": s(today - pd.Timedelta(days=40))})
    assert td.read_current("fear", dead)["status"] == "missing"
    lost = td.missing_inputs({"^VIX": s(today), "GC=F": pd.Series(dtype=float)})
    assert "^VIX" not in lost and "GC=F" in lost and "fred:DGS2" in lost


def test_a_trade_waits_when_its_reading_cannot_be_read(monkeypatch):
    import tradelog_sync as ts

    class Down:
        def get(self, *a, **k):
            raise RuntimeError("down")

    class Db:
        def table(self, *_):
            raise RuntimeError("down")
    inputs = ts.Inputs(Db(), Down())
    assert inputs.fear_greed() is None and inputs.vix() is None
    trips = [{"id": 1, "asset_class": "crypto", "asset_key": None, "opened_at": "2026-12-01T00:00:00+00:00",
              "closed_at": "2026-12-02T00:00:00+00:00"}]
    pages = iter([trips, []])
    monkeypatch.setattr(ts, "_pages", lambda q: next(pages))
    monkeypatch.setattr(inputs, "sentiment", lambda *a: [])
    assert ts.fill_snapshots(Db(), {"id": 1, "user_id": "u"}, inputs, float("inf")) == 0
    inputs._vix = []
    assert inputs.vix() == []                      # no record yet is an answer, not a failure


def test_the_daily_check_names_what_tides_lack():
    from datetime import datetime, timezone

    import admin_watch as aw

    class Q:
        def __init__(self, rows): self.rows = rows
        def __getattr__(self, _): return self
        def __call__(self, *a, **k): return self
        def execute(self): return type("R", (), {"data": self.rows})()

    class Db:
        def table(self, name):
            return Q({"tides_snapshots": [{"computed_at": "2026-12-25T00:00:00+00:00", "missing": ["fred:DGS2"],
                                           "currents": {"gold": {"status": "ok"}, "oil": {"status": "missing"}}}],
                      "options_pain": [{"recorded_at": "2026-12-01T00:00:00+00:00"}],
                      "capital_flow_observations": [{"fetched_at": "2026-12-24T00:00:00+00:00"}], "asset_market": []}[name])
    said = "\n".join(aw.feed_lines(Db(), datetime(2026, 12, 25, 1, tzinfo=timezone.utc)))
    assert "TIDES" in said and "PROBLEM" in said and "fred:DGS2" in said and "oil" in said
    assert "OPTIONS: STALE" in said and "CAPITAL FLOWS: ok" in said and "DERIVATIVES: PROBLEM" in said
