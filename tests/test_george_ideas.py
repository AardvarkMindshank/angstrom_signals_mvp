"""🧭 George's new ideas: the ranking, the breakout and what removes one (strength.py, george_ideas.py)."""
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import george_ideas as gi
import strength

DAY = pd.Timestamp("2026-12-29")


def frame(n=500, seed=1, drift=0.0, freq="D", tail=()):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(drift, 0.02, n)))
    if len(tail):
        c[-len(tail):] = tail
    idx = pd.date_range(end=DAY, periods=n, freq=freq)
    return pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1e6}, index=idx)


def flat_then(*tail, n=500):
    """A quiet year at 100 (highs 101), then the closes given."""
    f = frame(n)
    f[["open", "close"]], f["high"], f["low"] = 100.0, 101.0, 99.0
    for i, c in enumerate(tail):
        k = f.index[-len(tail) + i]
        f.loc[k, ["open", "high", "low", "close"]] = [c, c + 0.5, c - 0.5, c]
    return f


def test_ranking_reads_every_asset_at_the_same_close():
    frames = {f"a{i}": frame(seed=i, drift=i / 5000) for i in range(20)}
    frames["late"] = frame(seed=99).iloc[:-1]
    got = strength.ranking(frames, "crypto", DAY)
    assert got["of"] == 20 and got["missing"] == 1 and got["cut"] == 4 and "late" not in got["rows"]
    best = max(got["rows"], key=lambda a: got["rows"][a]["value"])
    assert got["rows"][best]["rank"] == 1


def test_equal_strength_shares_a_rank():
    frames = {k: frame(seed=3) for k in ("x", "y")} | {"z": frame(seed=4, drift=-0.01)}
    got = strength.ranking(frames, "crypto", DAY)["rows"]
    assert got["x"]["rank"] == got["y"]["rank"] and got["x"]["rank"] in (1, 2)


def test_strength_is_the_signals_own_number():
    import signal_library as sl
    from signal_library import engine

    f = frame(600, seed=7, freq="B")
    full = f.assign(forming=False)
    ctx = sl.DataContext("equity", "AAPL", candle_loader=lambda *a: {"frame": full, "session": None}, now=DAY + pd.Timedelta(days=1))
    said = engine.evaluate_one(sl.SignalRef.make(sl.core.REGISTRY.get("momentum.twelve_month"), "1D"), ctx)
    assert said.status == "ok" and round(strength.value(f["close"], "equity"), 2) == said.value["return_pct"]


def test_a_breakout_is_the_first_close_above_the_old_high():
    f = flat_then(103, 104, 103.5)
    got, why = gi.live_break(f, "crypto")
    assert why == "" or why == "ran_on"
    b = gi.fresh_breaks(f)
    assert list(b.index[b["broke"]]) == [f.index[-3]] and b["level"].iloc[-3] == 101.0 and b["kind"].iloc[-3] == "52w"


def test_what_ends_an_idea():
    assert gi.live_break(flat_then(102, 101.5), "crypto")[0]["closes_ago"] == 1
    assert gi.live_break(flat_then(102, 100.5), "crypto") == (None, "fell_back")
    assert gi.live_break(flat_then(102, 130), "crypto") == (None, "ran_on")
    assert gi.live_break(flat_then(102, 102, 102, 102), "crypto")[0]["closes_ago"] == 3
    assert gi.live_break(flat_then(102, 102, 102, 102, 102), "crypto") == (None, "none")
    assert gi.live_break(flat_then(*[102] * 11), "equity")[0]["closes_ago"] == 10


def test_the_funnel_counts_every_stage_and_a_set_that_differs_drops_the_idea():
    frames = {f"a{i}": frame(seed=i) for i in range(9)} | {"up": flat_then(100, 101.8)}
    for a in list(frames):
        if a != "up":
            frames[a]["close"] = np.linspace(200, 50, 500)                # all falling: "up" is the strongest
    members = {a: {"name": a, "rank": 1} for a in frames}
    got = gi.find("crypto", members, frames, DAY, lambda key, ids: {a: "yes" for a in ids})
    assert [x["id"] for x in got["ideas"]] == ["up"] and got["ideas"][0]["rank"] == 1 and got["counts"]["set_differs"] == 0
    got = gi.find("crypto", members, frames, DAY, lambda key, ids: {a: "no" for a in ids})
    assert got["ideas"] == [] and got["counts"]["set_differs"] == 1


def test_an_unknown_report_date_is_counted_not_shown():
    frames = {f"a{i}": frame(seed=i, freq="B") for i in range(19)}
    for a in frames:
        frames[a]["close"] = np.linspace(200, 50, 500)
    f = flat_then(100, 101.8)
    f.index = pd.bdate_range(end=DAY, periods=500)
    frames["up"] = f
    said = {"pv:C2": "yes", "pv:E1": "unknown"}
    got = gi.find("equity", {a: {"rank": 1} for a in frames}, frames, DAY, lambda key, ids: {a: said[key] for a in ids})
    assert got["ideas"] == [] and got["counts"]["report_unknown"] == 1


class Store:
    def __init__(self, public=False): self.files, self.public = {}, public
    def get_bucket(self, n): return SimpleNamespace(public=self.public)
    def from_(self, n): return self
    def upload(self, path, body, opts):
        if opts["upsert"] == "false" and path in self.files:
            raise RuntimeError("409 Duplicate: already exists")
        self.files[path] = body
    def download(self, path):
        if path not in self.files:
            raise RuntimeError("Object not found")
        return self.files[path]


def test_a_public_bucket_is_refused():
    with pytest.raises(RuntimeError):
        gi.bucket(SimpleNamespace(storage=Store(public=True)))


def test_one_market_failing_keeps_its_old_ideas_and_the_other_still_publishes(monkeypatch):
    import funnel_runner as fr
    import supabase

    st = Store()
    st.files["ideas.json"] = json.dumps({"v": 1, "markets": {"equity": {"as_of": "2020-01-02", "status": "ok", "ideas": [{"key": "Stock|A"}], "counts": {}}}}).encode()
    monkeypatch.setenv("SUPABASE_URL", "x")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "x")
    monkeypatch.setattr(supabase, "create_client", lambda *a: SimpleNamespace(storage=st))
    monkeypatch.setattr(fr, "default_evaluate", lambda db: None)
    monkeypatch.setattr(fr, "SupabaseStore", lambda db: None)
    monkeypatch.setattr("tides_store.configure", lambda db: None)

    def run(db, store, ev, market, now):
        if market == "equity":
            raise ValueError("no")
        return {"market": market, "status": "ok", "as_of": "2026-12-28", "counts": {}, "ideas": [], "ranking": {"rows": {}}}
    monkeypatch.setattr(gi, "run_market", run)
    assert gi.main([]) == 1
    doc = json.loads(st.files["ideas.json"])["markets"]
    assert doc["equity"]["status"] == "failed" and doc["equity"]["ideas"] and doc["equity"]["as_of"] == "2020-01-02"
    assert doc["crypto"]["status"] == "ok" and "history/crypto/2026-12-28.json" in st.files and "strength/crypto/2026-12-28.json" in st.files


def test_the_page_says_when_a_newer_close_is_due():
    from service import george

    st = Store()
    st.files["ideas.json"] = json.dumps({"v": 1, "markets": {"crypto": {"as_of": "2026-12-29", "status": "ok", "ideas": [], "counts": {}}}}).encode()
    got = george.ideas(SimpleNamespace(storage=st), datetime(2026, 12, 30, 9, tzinfo=timezone.utc))["markets"]
    assert got["crypto"]["late"] is False and got["equity"]["late"] is True and got["equity"]["status"] == "never"
