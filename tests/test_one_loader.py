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




def _days(last, n=600):
    return pd.Series(range(1, n + 1), index=pd.bdate_range(end=last, periods=n), dtype=float)


def _clock(monkeypatch, day):
    real = pd.Timestamp

    class At(real):
        @classmethod
        def now(cls, tz=None):
            return real(day, tz=tz)
    monkeypatch.setattr(td.pd, "Timestamp", At)


def test_a_reading_shows_the_day_of_its_value(monkeypatch):
    held = td.series_for("fear", {"^VIX": _days(pd.Timestamp.now().normalize() - pd.Timedelta(days=4))})
    got = td.read_current("fear", held)
    assert got["status"] == "ok" and pd.Timestamp(got["as_of"]) <= pd.Timestamp.now() - pd.Timedelta(days=4)
    _clock(monkeypatch, "2026-12-20 12:00")                  # a Sunday: coins have a Sunday price, the value is Friday's
    daily = pd.Series(range(1, 901), index=pd.date_range(end="2026-12-20", periods=900), dtype=float)
    assert td.read_current("crypto_rotation", td.series_for("crypto_rotation", {"ETH-USD": daily, "BTC-USD": daily * 0 + 2}))["as_of"] == "2026-12-18"
    cpi = pd.Series([100 * 1.002 ** n for n in range(120)], index=pd.date_range(end="2026-11-01", periods=120, freq="MS"))
    assert td.read_current("inflation", td.series_for("inflation", {"fred:CPIAUCSL": cpi}))["as_of"] == "2026-11-30"


@pytest.mark.parametrize("key, age, old", [("fear", 10, False), ("fear", 11, True), ("inflation", 75, False), ("inflation", 76, True)])
def test_a_source_that_stopped_no_longer_counts(key, age, old):
    s = _days(pd.Timestamp.now().normalize())
    s.attrs["real_day"] = (pd.Timestamp.now().normalize() - pd.Timedelta(days=age)).date().isoformat()
    assert (td.read_current(key, s)["status"] == "missing") is old


def test_what_was_asked_for_and_not_received_is_named():
    lost = td.missing_inputs({"^VIX": _days(pd.Timestamp.now()), "GC=F": pd.Series(dtype=float)})
    assert "^VIX" not in lost and "GC=F" in lost and "fred:DGS2" in lost


class Q:
    def __init__(self, rows, saved=None, count=0): self.rows, self.saved, self.count = rows, saved, count
    def __getattr__(self, _): return self
    def __call__(self, *a, **k): return self
    def upsert(self, row, **k): self.saved.append(row); return self
    def execute(self):
        if isinstance(self.rows, Exception):
            raise self.rows
        return type("R", (), {"data": self.rows, "count": self.count})()


class Db:
    def __init__(self, **tables): self.tables, self.saved = tables, []
    def table(self, name): return Q(self.tables.get(name, []), self.saved, int(name == "trade_round_trips"))


def _trade(kind, days_ago=0.1):
    at = (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days_ago)).isoformat()
    return {"id": 1, "asset_class": kind, "asset_key": None, "opened_at": "2026-12-01T00:00:00+00:00",
            "closed_at": "2026-12-02T00:00:00+00:00", "imported_at": at}


def _fill(monkeypatch, trade, db, session):
    import tradelog_sync as ts

    pages = iter([[trade], []])
    monkeypatch.setattr(ts, "_pages", lambda q: next(pages))
    ts.fill_snapshots(db, {"id": 1, "user_id": "u"}, ts.Inputs(db, session), float("inf"))
    return [r["readings"]["fear"]["value"] for r in db.saved]


class Session:
    def __init__(self, ok): self.ok = ok
    def get(self, *a, **k):
        if not self.ok:
            raise RuntimeError("down")
        return R(body={"data": [{"value": "30", "timestamp": str(int(pd.Timestamp("2026-11-30").timestamp()))}]})


def test_a_crypto_trade_waits_for_fear_greed_then_gets_it_and_not_for_ever(monkeypatch):
    assert _fill(monkeypatch, _trade("crypto"), Db(), Session(False)) == []
    assert _fill(monkeypatch, _trade("crypto"), Db(), Session(True)) == [30, 30]
    assert _fill(monkeypatch, _trade("crypto", 3.1), Db(), Session(False)) == [None, None]


def test_a_share_trade_waits_when_the_newest_tides_lack_the_vix(monkeypatch):
    wave = [["2026-11-30", 17.0]]
    down = Session(False)
    assert _fill(monkeypatch, _trade("stocks"), Db(tides_snapshots=[{"wave": None}]), down) == []
    assert _fill(monkeypatch, _trade("stocks"), Db(tides_snapshots=RuntimeError("down")), down) == []
    assert _fill(monkeypatch, _trade("stocks"), Db(tides_snapshots=[{"wave": None}, {"wave": wave}]), down) == [17, 17]
    assert _fill(monkeypatch, _trade("stocks"), Db(), down) == [None, None]            # no Tides record yet


def test_the_daily_check_names_what_is_missing_or_old():
    from datetime import datetime, timezone

    import admin_watch as aw

    now = datetime(2026, 12, 25, 1, tzinfo=timezone.utc)
    db = Db(tides_snapshots=[{"computed_at": "2026-12-25T00:00:00+00:00", "missing": ["fred:DGS2"], "backup": ["T10Y2Y"],
                              "currents": {"gold": {"status": "ok"}, "oil": {"status": "missing"}}}],
            tides_daily=[{"day": "2026-12-23", "body": {"a": 1}}, {"day": "2026-12-22", "body": {"a": 1, "b": 2}}],
            options_pain=[{"recorded_at": "2026-12-01T00:00:00+00:00"}],
            capital_flow_observations=[{"fetched_at": "2026-12-24T00:00:00+00:00"}], trade_round_trips=[{"id": 5}])
    said = "\n".join(aw.feed_lines(db, now))
    assert "PROBLEM, without fred:DGS2, oil" in said and "T10Y2Y" in said
    assert "TIDES DAILY: PROBLEM, newest day 2026-12-23, without b" in said
    assert "OPTIONS shares: STALE" in said and "DERIVATIVES: PROBLEM" in said and "CAPITAL FLOWS" in said
    assert "JOURNAL READINGS: PROBLEM, 1 trades" in said
    db.tables["tides_daily"] = [{"day": "2026-12-22", "body": {}}]
    assert "TIDES DAILY: STALE" in "\n".join(aw.feed_lines(db, now))


def test_gauges_and_strip_read_the_shared_loaders(monkeypatch):
    import market_gauges as mg
    import market_overview as mo

    fear = {"data": [{"value": "30", "value_classification": "Fear", "timestamp": "1798070400"},
                     {"value": "40", "value_classification": "Neutral", "timestamp": "1797984000"}]}

    class S:
        def get(self, url, timeout=None, params=None):
            return R(body=OBS if url == fred.SERVICE else fear)
    monkeypatch.setattr(mg, "_session", lambda: S())
    monkeypatch.setattr(mg, "_fred_api_key", lambda: "k")
    assert mg._fred_tail("DGS2") == (("2026-12-22", 4.1), ("2026-12-21", 4.0))
    assert mo._fear_greed() == [40, 30]                       # oldest first
    assert "30" in str(mg._fear_item(mg._fear_greed())) and "Fear" in str(mg._fear_item(mg._fear_greed()))
