"""The data service for the new app (service/app.py), with the database and the AI replaced by stand-ins."""
import math

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

import service.app as svc  # noqa: E402


class _Q:
    def __init__(self, rows):
        self.rows = rows

    def __getattr__(self, name):
        return lambda *a, **k: self

    @property
    def not_(self):
        return self

    def execute(self):
        class R:
            pass
        r = R()
        r.data = self.rows
        return r


class _DB:
    def __init__(self, tables):
        self.tables = tables

    def table(self, name):
        return _Q(self.tables.get(name, []))


def _client(tables=None):
    db = _DB(tables or {})
    svc.app.dependency_overrides[svc.member] = lambda: svc.Member("u1", db, "tok")
    return TestClient(svc.app)


def teardown_function(_):
    svc.app.dependency_overrides.clear()
    svc._news.update(at=0.0, items=[])
    svc._asked.clear()


def test_health_needs_no_sign_in():
    assert TestClient(svc.app).get("/health").json()["ok"] is True


def test_every_other_call_needs_a_sign_in():
    c = TestClient(svc.app)
    assert c.get("/asset/sets?key=Crypto|bitcoin").status_code == 401
    assert c.get("/search?q=inflation").status_code == 401


def test_sonar_follows_the_candles():
    n = 200
    close = [100 + 10 * math.sin(i / 8) for i in range(n)]
    body = {"time": [1700000000 + 86400 * i for i in range(n)], "open": close, "high": [x + 1 for x in close],
            "low": [x - 1 for x in close], "close": close, "volume": [1000.0] * n}
    got = _client().post("/sonar", json=body).json()
    assert len(got["wt1"]) == n and len(got["buy"]) == n
    assert any(got["cross"]) and all(v in (-1, 0, 1) for v in got["cross"])


def test_sonar_refuses_too_few_candles():
    body = {"time": [1, 2], "open": [1, 1], "high": [1, 1], "low": [1, 1], "close": [1, 1], "volume": [1, 1]}
    assert _client().post("/sonar", json=body).status_code == 400


def test_search_finds_headlines_assets_and_logbook():
    rep = {"headlines": [{"id": "a", "title": "Inflation cools, Bitcoin rises", "score": 70, "published_at": "2026-11-26T10:00:00+00:00"},
                         {"id": "b", "title": "Something else", "score": 40, "published_at": "2026-11-26T11:00:00+00:00"}]}
    c = _client({"asset_market": [{"asset_key": "Crypto|bitcoin", "sentiment_report": rep}],
                 "market_mood": [{"market_key": "crypto", "sentiment_report": {"headlines": [
                     {"id": "c", "title": "US inflation data due", "score": 50, "published_at": "2026-11-27T01:00:00+00:00"}]}}],
                 "navigator_logbook": [{"day": "2026-11-26", "kind": "passage_plan", "body": "Watch inflation this week."}]})
    got = c.get("/search?q=inflation").json()
    assert [n["id"] for n in got["news"]] == ["c", "a"]
    assert got["assets"] == [{"key": "Crypto|bitcoin", "articles": 1}]
    assert got["mood"] == 60.0 and got["logbook"][0]["day"] == "2026-11-26"


def test_sets_are_checked_on_the_asset(monkeypatch):
    import prism

    saved = [{"id": "s1", "kind": "set", "owner_id": "u1", "name": "My breakout", "versions": [{"body": {"name": "My breakout"}}]},
             {"id": "s2", "kind": "set", "owner_id": "someone-else", "name": "Not mine", "versions": [{"body": {}}]}]
    monkeypatch.setattr(svc, "saved_configs", lambda db: saved)
    monkeypatch.setattr(prism, "run_now", lambda doc, assets, **k: [{"answer": "yes", "reason": "Every line holds.", "how_sure": "Sure", "lines": {}}])
    got = _client().get("/asset/sets?key=Crypto|ripple").json()
    assert [(s["name"], s["answer"]) for s in got["sets"]] == [("My breakout", "yes")]


def test_sets_refuse_an_unknown_asset():
    assert _client().get("/asset/sets?key=Nonsense").status_code == 400


def test_navigator_answers_and_counts(monkeypatch):
    import advisor
    import ai_providers

    monkeypatch.setattr(ai_providers, "available", lambda p: True)
    monkeypatch.setattr(svc, "saved_configs", lambda db: [])
    seen = {}

    def ask(history, question, system, **k):
        seen["q"], seen["tools"] = question, k.get("tools")
        return "Here is how."
    monkeypatch.setattr(advisor, "ask", ask)
    c = _client({"user_plans": [{"plan": "free"}]})
    got = c.post("/navigator", json={"question": "What is Stretch?", "language": "th"}).json()
    assert got["answer"] == "Here is how." and got["used"] == 1 and got["limit"] == 5
    assert seen["q"] == "What is Stretch?" and seen["tools"] is not None
    for _ in range(4):
        c.post("/navigator", json={"question": "again"})
    assert c.post("/navigator", json={"question": "one more"}).status_code == 429


# ---- the Pro chart ------------------------------------------------------------------------------------------------

def _fake_candles(monkeypatch, error=None):
    import numpy as np
    import pandas as pd

    from service import pro_chart

    def load(kind, aid, interval, range_key, now=None, fetch=None):
        if error:
            return {"candles": None, "start": None, "session": None, "source": "", "error": error}
        idx = pd.date_range(end=pd.Timestamp("2026-11-27", tz="UTC"), periods=300, freq="1D")
        rng = np.random.default_rng(3)
        close = 100 + rng.normal(0, 1, len(idx)).cumsum()
        c = pd.DataFrame({"open": np.r_[close[0], close[:-1]], "close": close, "volume": rng.integers(1000, 5000, len(idx)).astype(float)}, index=idx)
        c["high"] = c[["open", "close"]].max(axis=1) + 0.5
        c["low"] = c[["open", "close"]].min(axis=1) - 0.5
        c["forming"] = [False] * (len(idx) - 1) + [True]
        return {"candles": c, "start": idx[-90], "session": None, "source": "Test candles", "error": None}

    monkeypatch.setattr(pro_chart.chart_candles, "load_candles", load)
    monkeypatch.setattr(pro_chart, "_events", lambda *a, **k: [])
    pro_chart._frames.clear()


def test_chart_needs_a_sign_in():
    c = TestClient(svc.app)
    assert c.post("/chart", json={"key": "Crypto|bitcoin"}).status_code == 401
    assert c.get("/chart/options?key=Crypto|bitcoin").status_code == 401


def test_chart_builds_the_classic_payload(monkeypatch):
    _fake_candles(monkeypatch)
    out = _client().post("/chart", json={"key": "Crypto|bitcoin", "interval": "1D", "range": "3M",
                                          "indicators": ["cipher", "sonar_marks", "rsi", "macd", "fvg"]}).json()
    p = out["payload"]
    assert len(p["times"]) == 300 and p["forming"] is True
    titles = [x["title"] for x in p["panes"]]
    assert titles[1] == "Sonar" and "Volume" in titles and "RSI (14)" in titles and "MACD" in titles
    assert any(s["id"] == "mc_wt1" for s in p["series"]) and p["fvg"] is True
    assert "lib" not in p                         # the new app bundles the chart library itself


def test_chart_says_when_a_range_does_not_fit_the_candle_size(monkeypatch):
    _fake_candles(monkeypatch)
    out = _client().post("/chart", json={"key": "Crypto|bitcoin", "interval": "15m", "range": "All"}).json()
    assert out["error"] and out["nearest"] in ("7D", "1M")


def test_chart_passes_on_a_candle_error(monkeypatch):
    _fake_candles(monkeypatch, error="No candles for this coin.")
    out = _client().post("/chart", json={"key": "Stock|ZZZZ", "interval": "1h", "range": "1M"}).json()
    assert out == {"error": "No candles for this coin."}


def test_chart_rejects_unknown_assets():
    assert _client().post("/chart", json={"key": "Bonds|x"}).status_code == 400


def test_chart_options_list_what_the_chart_can_show(monkeypatch):
    from service import pro_chart

    monkeypatch.setattr(pro_chart, "set_options", lambda db, uid: {"p1": ("Oversold bounce (provided)", {})})
    crypto = _client().get("/chart/options?key=Crypto|bitcoin").json()
    stock = _client().get("/chart/options?key=Stock|AAPL").json()
    assert "5m" in crypto["intervals"] and "1Mo" in crypto["intervals"]
    assert any(k == "liq" for k, _ in crypto["indicators"]) and not any(k == "liq" for k, _ in stock["indicators"])
    assert crypto["sets"] == [{"key": "p1", "name": "Oversold bounce (provided)"}]
    assert crypto["sonar_default"] and len(crypto["sonar_marks"]) == 9


# ---- 📸 Snapshot ----------------------------------------------------------------------------------------------

def _row(kind, key, trend, parts=None, **extra):
    return {"type": kind, "key": key, "symbol": key.upper(), "logo": "", "trend": trend, "trend_parts": parts or {},
            "price": 10.0, "change_1d": 1.0, "closes": [1, 2, 3], "mood": None, "next_earnings": "", **extra}


def test_snapshot_what_changed_finds_crossings_and_moves():
    from service import snapshot as snap
    import group_readings

    rows = [_row("Crypto", "xrp", -43.0, {"Price vs 50-day average": -20.0}), _row("Stock", "AAPL", 18.0),
            _row("Crypto", "btc", 12.0)]
    base = {"Crypto:xrp": {"trend": -12.0, "factors": {"Price vs 50-day average": -1.8}},
            "Stock:AAPL": {"trend": 10.0, "factors": {}, "signals_version": group_readings.VERSION}, "Crypto:btc": {"trend": 11.0, "factors": {}}}
    out = snap.what_changed(rows, base, {})
    assert out["seen"] and [c["pick"] for c in out["crossings"]] == ["Crypto|xrp"]
    assert "moved it most" in out["crossings"][0]["detail"]
    assert [m["pick"] for m in out["moves"]] == ["Stock|AAPL"]          # BTC moved 1 point: too small to list
    assert snap.what_changed(rows, {}, {}) == {"seen": False, "crossings": [], "moves": []}


def test_snapshot_extremes_and_visit_record():
    from service import snapshot as snap

    rows = [_row("Crypto", "a", 30.0), _row("Crypto", "b", -5.0), _row("Stock", "X", 2.0), _row("Stock", "Y", None)]
    x = snap.extremes(rows)
    assert x["crypto"]["top"]["pick"] == "Crypto|a" and x["crypto"]["bottom"]["pick"] == "Crypto|b"
    assert x["equity"]["bottom"] is None
    v = snap.visit_snapshot(rows)
    assert set(v) == {"Crypto:a", "Crypto:b", "Stock:X"} and v["Crypto:a"]["trend"] == 30.0


def test_snapshot_endpoint_keeps_going_when_a_part_fails(monkeypatch):
    from service import snapshot as snap

    monkeypatch.setattr(snap, "_asset_rows", lambda db, s, c, k: [_row("Crypto", "a", 30.0)])
    monkeypatch.setattr(snap, "tides_card", lambda db: (_ for _ in ()).throw(RuntimeError("down")))
    monkeypatch.setattr(snap, "moods", lambda db, s: [])
    monkeypatch.setattr(snap, "funnel_tiles", lambda db, uid, s: ([], {}))
    monkeypatch.setattr(snap, "markets", lambda db, s: {"groups": [], "cards": []})
    saved = {}
    monkeypatch.setattr(snap, "_save_settings", lambda db, uid, u: saved.update(u))
    out = _client({"user_preferences": [{"settings": {}, "crypto_watchlist": {"a": "A"}, "stock_watchlist": {}}]}) \
        .get("/snapshot?save=true").json()
    assert out["tides"] is None and out["errors"] == ["tides"]
    assert out["extremes"]["crypto"]["top"]["pick"] == "Crypto|a"
    assert "Crypto:a" in saved["score_visit"]


# ---- ₿ 📈 Signals tables ---------------------------------------------------------------------------------------------

def test_signals_table_for_the_watchlist(monkeypatch):
    from service import signals as sig

    seen = {}

    def rows(db, kind, watch, specs, fview, own):
        seen.update(kind=kind, watch=dict(watch), fview=fview)
        return [{"key": f"{kind}|{k}", "clusters": {}, "cells": {}} for k in watch]
    monkeypatch.setattr(sig, "rows_for", rows)
    out = _client({"user_preferences": [{"settings": {}, "crypto_watchlist": {"bitcoin": "Bitcoin"}, "stock_watchlist": {"AAPL": "Apple"}}]}) \
        .get("/signals?market=equity").json()
    assert out["mode"] == "watchlist" and seen["kind"] == "Stock" and seen["watch"] == {"AAPL": "Apple"}
    assert [c["cluster"] for c in out["columns"]] == ["trend", "stretch", "flow"]
    assert out["flags"] == {"period": True, "extra": True} and "funnel" not in out


def test_signals_funnel_view_uses_the_funnel_assets(monkeypatch):
    from service import signals as sig

    monkeypatch.setattr(sig, "funnel_view", lambda db, uid, m, s, p, st: {"funnels": [{"id": "f1"}], "picked": "f1", "stage": "candidate",
                                                                         "choices": [], "assets": {"ripple": "XRP"}, "states": {}, "f": None,
                                                                         "line": "", "health": None, "count": 1, "more": 0})
    monkeypatch.setattr(sig, "rows_for", lambda db, kind, watch, specs, fview, own: [{"key": f"{kind}|{k}"} for k in watch])
    out = _client({"user_preferences": [{"settings": {"crypto_table": "funnel"}, "crypto_watchlist": {}, "stock_watchlist": {}}]}) \
        .get("/signals?market=crypto&fresh=true").json()
    assert out["mode"] == "funnel" and out["rows"] == [{"key": "Crypto|ripple"}] and out["funnel"]["picked"] == "f1"


def test_signals_rejects_an_unknown_market():
    assert _client().get("/signals?market=bonds").status_code == 422


# ---- 🌊 Tides ----------------------------------------------------------------------------------------------------------

def test_tides_page_from_a_snapshot(monkeypatch):
    import sys
    sys.path.insert(0, "tests")
    import tides as td
    from test_tides import _raw

    snap = td.snapshot(_raw(), btc_dominance=57.3, fear_greed=32)
    monkeypatch.setattr(td, "latest", lambda db: snap)
    svc._tides_cache.data.clear()
    out = _client().get("/tides?range=6M").json()
    assert out["ready"] and out["range"] == "6M" and out["hero"]["src"].startswith("data:image/svg+xml;base64,")
    assert out["waves"].startswith("data:image/svg+xml") and [f["icon"] for f in out["families"]] == ["🏦", "🛡️", "🏗️", "🔄"]
    assert out["note"] and out["since"]


def test_tides_page_without_a_snapshot(monkeypatch):
    import tides as td

    monkeypatch.setattr(td, "latest", lambda db: None)
    svc._tides_cache.data.clear()
    assert _client().get("/tides").json() == {"ready": False}


class _RPC:
    def __init__(self, log, name, args):
        self.log, self.name, self.args = log, name, args

    def execute(self):
        self.log.append((self.name, self.args))

        class R:
            pass
        r = R()
        r.data = "cfg-new" if self.name == "analysis_create_config" else 2
        return r


class _LatDB(_DB):
    def __init__(self, tables):
        super().__init__(tables)
        self.calls = []

    def rpc(self, name, args):
        return _RPC(self.calls, name, args)


def _lat_client(tables=None):
    db = _LatDB(tables or {})
    svc.app.dependency_overrides[svc.member] = lambda: svc.Member("u1", db, "tok")
    return TestClient(svc.app), db


def test_lattice_group_editor_opens_checks_and_saves():
    c, db = _lat_client()
    static = c.get("/lattice/group/static?lang=en").json()
    assert static["catalogue"] and static["families"] and static["role_hints"]
    sources = c.get("/lattice/group/sources").json()["sources"]
    assert sources[0][0] == "new" and any(k.startswith("starter:") for k, _ in sources)
    starter = next(k for k, _ in sources if k.startswith("starter:"))
    opened = c.post("/lattice/group/open", json={"start": starter}).json()
    assert opened["model"]["name"].endswith("(my copy)") and opened["source"] is None
    screen = c.post("/lattice/group/screen", json={"model": opened["model"]}).json()
    assert screen["can_save"] and screen["description"]
    saved = c.post("/lattice/group/save", json={"model": opened["model"]}).json()
    assert saved["ok"] and saved["id"] == "cfg-new" and db.calls[0][0] == "analysis_create_config"
    empty = c.post("/lattice/group/save", json={"model": c.post("/lattice/group/open", json={"start": "new"}).json()["model"]}).json()
    assert not empty["ok"] and len(db.calls) == 1          # an empty Group is refused before the database


def test_lattice_refuses_a_second_group_with_the_same_name():
    cfg = {"id": "g1", "kind": "group", "name": "Mine", "owner_id": "u1", "current_version": 1, "archived": False}
    versions = [{"config_id": "g1", "version": 1, "body": {"name": "Mine"}}]
    c, db = _lat_client({"analysis_configs": [cfg], "analysis_config_versions": versions})
    sources = c.get("/lattice/group/sources").json()["sources"]
    opened = c.post("/lattice/group/open", json={"start": next(k for k, _ in sources if k.startswith("starter:"))}).json()
    model = dict(opened["model"], name="mine")
    out = c.post("/lattice/group/save", json={"model": model}).json()
    assert not out["ok"] and "already have" in out["message"] and not db.calls


def test_lattice_set_sources_and_unknown_actions():
    c, _ = _lat_client()
    starts = c.get("/lattice/set/sources").json()["sources"]
    assert starts[0][0] == "new" and len(starts) > 1
    opened = c.post("/lattice/set/open", json={"start": starts[1][0]}).json()
    assert opened["model"] and c.post("/lattice/set/screen", json={"model": opened["model"]}).json()["description"]
    assert c.post("/lattice/set/nothing", json={}).status_code == 404
    assert c.get("/lattice/other/sources").status_code == 404


def test_prism_board_and_its_actions():
    prefs = [{"crypto_watchlist": {"bitcoin": "Bitcoin (BTC)"}, "stock_watchlist": {}, "settings": {}}]
    c, db = _lat_client({"user_preferences": prefs, "prism_scans": []})
    got = c.post("/prism/board", json={}).json()
    assert got["ready"] and got["has_assets"] and got["board"]["library"]["sets"] and got["board"]["scans"] == []
    key = got["board"]["library"]["sets"][0]["key"]
    made = c.post("/prism/action", json={"action": {"op": "create", "set": key}}).json()
    assert made["status"] == "ok" and made["open_new"] and db.calls[-1][0] == "prism_put_scan"
    assert c.post("/prism/action", json={"action": {"op": "create", "set": "nope"}}).json()["status"] == "error"
    assert c.post("/prism/action", json={"action": {"op": "pause", "scan": "missing"}}).json()["status"] == "error"
    look = c.post("/prism/action", json={"action": {"op": "open_set", "set": key}}).json()
    assert look["goto"].startswith("#canvas/sets/")


def test_prism_history_needs_a_scan_and_says_so():
    c, _ = _lat_client({"user_preferences": [{"crypto_watchlist": {"bitcoin": "Bitcoin"}, "stock_watchlist": {}, "settings": {}}], "prism_scans": []})
    assert c.post("/prism/history/start", json={"scan": "missing"}).json()["status"] == "error"
    assert c.post("/prism/history/chart", json={"scan": "missing"}).json()["status"] == "error"
    assert c.post("/prism/history/other", json={"scan": "x"}).status_code == 404


def test_funnel_editor_steps():
    c, db = _lat_client({"funnels": [], "user_preferences": [{"settings": {}}]})
    lst = c.get("/funnels/list").json()
    assert lst["own"] == [] and lst["provided"][0]["key"] == "new:crypto-trend-follower"
    prov = c.post("/funnels/provided", json={"kind": "crypto-trend-follower", "market": "crypto", "direction": "long"}).json()
    f = prov["funnel"]
    assert prov["board"]["readonly"] and len(f["stages"]) >= 3
    sc = c.post("/funnels/screen", json={"funnel": f, "saved": None, "scope": "x"}).json()
    assert sc["reviewed"] and not sc["blocks"] and sc["changes"]
    flipped = c.post("/funnels/apply", json={"funnel": f, "action": {"op": "direction", "direction": "short"}}).json()["funnel"]
    assert flipped["direction"] == "short"
    gone = c.post("/funnels/apply", json={"funnel": f, "action": {"op": "remove", "stage": 0}}).json()
    assert gone["problem"] is None or "at least" in gone["problem"]
    saved = c.post("/funnels/save", json={"funnel": f}).json()
    assert saved["status"] == "ok" and db.calls[-1][0] == "funnel_save"
    assert c.post("/funnels/screen", json={}).status_code == 400
    assert c.post("/funnels/other", json={"funnel": f}).status_code == 404


def test_soundings_report_chart_and_open_as_set(monkeypatch):
    import soundings_view
    from tests.test_soundings import made_grid                   # the real grid holds closing prices: private (25 Dec 2026)

    grids = {str(f[1]): made_grid(m) for m, f in soundings_view.FILES.items()}
    monkeypatch.setattr(soundings_view, "load_grid", lambda path=soundings_view.GRID: grids[str(path)])
    c, _ = _lat_client()
    rep = c.get("/soundings/report?market=crypto").json()
    if not rep["ready"]:
        return                                                   # no checked run in this checkout
    assert rep["coins"] and rep["targets"]["rise"]["caption"]
    ch = c.get(f"/soundings/chart?market=crypto&coin={rep['first_coin']}&period=12m&target=rise").json()
    assert ch["ready"] and (ch["payload"] is None or ch["payload"]["times"])
    card = next(g["cards"][0] for g in rep["targets"]["rise"]["groups"] if g["cards"])
    got = c.post("/soundings/set", json={"condition": card["condition"], "target": "rise", "lift": 1.5, "later": 1.2}).json()
    assert got["ok"] and got["model"]["name"].startswith("Soundings:")


def test_ladder_answers_even_without_prices(monkeypatch):
    from service import pro_chart

    monkeypatch.setattr(pro_chart, "candles_with_indicators", lambda *a, **k: {"error": "offline"})
    c, _ = _lat_client()
    assert c.get("/ladder?key=Crypto|bitcoin").json() == {"ok": False}


def test_the_navigator_stream_is_not_held_back_by_compression():
    import asyncio

    from service.app import _GZipButNotStreams

    seen = []

    async def inner(scope, receive, send):
        seen.append(scope["path"])

    mw = _GZipButNotStreams(inner, minimum_size=1)
    asyncio.run(mw({"type": "http", "path": "/navigator/stream", "headers": [(b"accept-encoding", b"gzip")]}, None, None))
    assert seen == ["/navigator/stream"]


def test_expired_answers_are_let_go(monkeypatch):
    """10 Dec 2026: expired answers stayed in memory until the cache was full; the service ran out of memory."""
    import service.app as svc

    clock = [1000.0]
    monkeypatch.setattr(svc.time, "time", lambda: clock[0])
    c = svc.Cache(45, 2000)
    for i in range(50):
        c.put(("snap", i), "x" * 100)
    assert len(c.data) == 50
    clock[0] += 60                                  # all expired
    assert c.get(("snap", 0)) is None and ("snap", 0) not in c.data
    c.put(("snap", "new"), "y")
    assert list(c.data) == [("snap", "new")]        # the other 49 let go
    assert c.get(("snap", "new")) == "y"
    clock[0] += 10
    c.put(("snap", "new"), "z")                     # replaced, still one entry
    assert len(c.data) == 1 and c.get(("snap", "new")) == "z"


def test_members_share_connections_but_never_a_sign_in(monkeypatch):
    """10 Dec 2026: one HTTP/1.1 pool for all requests; each request still carries only its own member's token."""
    import threading
    from collections import Counter

    import httpx
    import service.app as svc

    seen = []

    def handler(req):
        seen.append(req.headers.get("authorization"))
        return httpx.Response(200, json=[])

    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "anon")
    monkeypatch.setattr(svc, "_http", httpx.Client(transport=httpx.MockTransport(handler)))
    a, b = svc._client("TOKEN_A"), svc._client("TOKEN_B")
    assert a.postgrest.session is b.postgrest.session is svc._http
    work = [threading.Thread(target=lambda d=d: [d.table("t").select("*").execute() for _ in range(25)]) for d in (a, b)]
    [t.start() for t in work]
    [t.join() for t in work]
    assert Counter(seen) == {"Bearer TOKEN_A": 25, "Bearer TOKEN_B": 25}
    assert "authorization" not in svc._http.headers


def test_memory_watch_reads_memory_and_names_only_route_patterns(capsys, monkeypatch):
    """14 Dec 2026: the memory lines hold only names and numbers, and a jump names the route pattern, never a value."""
    import sys as _sys

    from fastapi.testclient import TestClient

    import service.app as svc
    if _sys.platform.startswith("linux"):
        now, peak = svc._memory_mb()
        assert now > 0 and peak >= now
    monkeypatch.setattr(svc, "_signals_cache", svc.Cache(300))
    svc._signals_cache.put(("member-id-123", "crypto"), {"rows": []})
    line = svc._memory_line("start")
    assert "member-id-123" not in line and "signals_cache 1" in line and "running: none" in line
    readings = iter([(100, 100), (150, 150)])
    monkeypatch.setattr(svc, "_memory_mb", lambda: next(readings, (150, 150)))
    TestClient(svc.app).get("/health")
    assert "memory: +50 MB during GET /health (now 150 MB)" in capsys.readouterr().out
    assert not svc._in_flight


def test_signals_positions_mode_counts_and_position_columns(monkeypatch):
    """💼 My positions (20 Dec 2026): the held assets of this market only, each with its side, profit or loss, what
    the stops would cost the account and the stop's distance in daily ranges; every view's count."""
    from service import signals as sig

    monkeypatch.setattr(sig, "rows_for", lambda db, kind, watch, specs, fview, own:
                        [{"key": f"{kind}|{k}", "id": k, "atr_pct": 2.0, "clusters": {}, "cells": {}} for k in watch])
    opened = [
        {"user_id": "u1", "asset_key": "Crypto|bitcoin", "name": "Bitcoin", "direction": "long", "entry_price": 90000,
         "current_price": 88000, "units": 0.1, "invested_usd": 9000, "value_usd": 8800, "leverage": 1, "stop_loss": 84480,
         "platform": "etoro"},
        {"user_id": "u1", "asset_key": "Stock|NVDA", "name": "NVIDIA", "direction": "short", "current_price": 180,
         "units": 10, "invested_usd": 1800, "value_usd": 1800, "leverage": 1, "platform": "etoro"},
        {"user_id": "u1", "asset_key": None, "name": "Unknown", "direction": "long", "platform": "etoro"},
    ]
    out = _client({"user_preferences": [{"settings": {}, "crypto_watchlist": {"bitcoin": "Bitcoin", "ripple": "XRP"},
                                          "stock_watchlist": {}}],
                   "trade_open_positions": opened, "trade_connections": [{"user_id": "u1", "cash_usd": 7600}]}) \
        .get("/signals?market=crypto&mode=positions&fresh=true").json()
    assert out["mode"] == "positions" and [r["key"] for r in out["rows"]] == ["Crypto|bitcoin"]
    p = out["rows"][0]["pos"]
    assert p["side"] == "long" and p["pnl_pct"] == -2.22
    assert p["risk_pct"] == 1.93          # 0.1 × (88000 − 84480) = 352, of an 8800 + 1800 + 7600 = 18200 account
    assert p["stop_pct"] == 4.0 and p["stop_atr"] == 2.0 and p["no_stop"] == 0 and p["past"] == 0 and not p["locks"]
    assert out["rows"][0]["held"] == "eToro"
    assert out["counts"]["watchlist"] == 2 and out["counts"]["positions"] == 1
