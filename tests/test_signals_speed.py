"""The Watchlists table's speed-ups (8 Dec 2026): reads side by side, the funnel overview kept briefly and forgotten
when the member saves or deletes a funnel."""
import time

from service import signals as sig


def test_both_runs_side_by_side_and_falls_back():
    started = time.time()
    a, b, c = sig._both((lambda: (time.sleep(0.3), 1)[1], 0), (lambda: (time.sleep(0.3), 2)[1], 0), (lambda: 1 / 0, "fallback"))
    assert (a, b, c) == (1, 2, "fallback")
    assert time.time() - started < 0.55          # together, not one after another


def _fake(monkeypatch, calls):
    import funnel_rows
    import funnel_runner
    import funnel_view as fv
    import snapshot_view as sv
    f = {"id": "f1", "name": "Mine", "direction": "long", "stages": [{}, {}], "market": "crypto"}
    monkeypatch.setattr(fv, "load_funnels", lambda db, uid: (calls.append("funnels"), [f])[1])
    monkeypatch.setattr(fv, "load_universe", lambda db, m: {"bitcoin": {"included": True, "name": "Bitcoin", "rank": 1}})
    monkeypatch.setattr(fv, "load_coins", lambda db, fid: (calls.append("coins"), {})[1])
    monkeypatch.setattr(fv, "last_runs", lambda db, fid, n: [])
    monkeypatch.setattr(fv, "states", lambda f, coins: {"bitcoin": {}})
    monkeypatch.setattr(fv, "coins_for", lambda stage, states: ["bitcoin"])
    monkeypatch.setattr(fv, "counts_line", lambda *a, **k: "")
    monkeypatch.setattr(fv, "picks", lambda f, states, pool: [("candidate", "Candidates")])
    monkeypatch.setattr(fv, "health", lambda *a, **k: {})
    monkeypatch.setattr(fv.fn, "place", lambda st: {"depth": 1})
    monkeypatch.setattr(sv, "candidate_changes", lambda before, now: ([], []))
    monkeypatch.setattr(funnel_rows, "status", lambda f, runs: "")
    monkeypatch.setattr(funnel_rows, "chips", lambda *a: [])
    monkeypatch.setattr(funnel_rows, "order", lambda rows: rows)
    monkeypatch.setattr(funnel_rows, "default_pick", lambda rows: (rows[0]["id"], "candidate"))
    monkeypatch.setattr(funnel_runner, "hover", lambda f: "")


def test_funnel_overview_is_reused_then_forgotten(monkeypatch):
    calls = []
    _fake(monkeypatch, calls)
    sig._funnels_seen.clear()
    first = sig.funnel_view(None, "u1", "crypto", {}, None, None)
    again = sig.funnel_view(None, "u1", "crypto", {}, "f1", "candidate")       # another stage: no reload
    assert first["picked"] == again["picked"] == "f1" and calls.count("funnels") == 1
    sig.forget("u1")
    sig.funnel_view(None, "u1", "crypto", {}, None, None)
    assert calls.count("funnels") == 2
