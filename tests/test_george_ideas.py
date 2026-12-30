"""🧭 George's new ideas come from the provided funnels, run by the funnels' engine (george_ideas.py)."""
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pandas as pd
import pytest

import george_ideas as gi
import provided


def test_george_reads_the_provided_breakout_funnels_as_they_are():
    got = {f["title"]: ([s["set_source"]["provided"] for s in f["stages"]], f["style"]) for m in gi.MARKETS for f in gi.funnels(m)}
    assert got == {"Crypto breakout": (["pv:C2", "pv:E3"], "swing"), "Equity breakout": (["pv:B5", "pv:C2", "pv:E1"], "long")}
    for name, (keys, _style) in got.items():
        assert keys == [k for k, _ch in provided.funnel_stages(name, "long")]


def test_each_stage_only_checks_what_the_one_before_let_through(monkeypatch):
    import funnel_runner as fr

    asked = []

    def shared(store, ev, doc, items, cutoff):
        asked.append((doc["name"], [i[1] for i in items]))
        yes = {"Outperforming its market": "abc", "Fresh breakout": "ab", "No earnings due": "a"}[doc["name"]]
        return [{"id": a, "answer": "yes" if a in yes else "unknown" if a == "c" else "no"} for _k, a, _n in items]
    monkeypatch.setattr(fr, "shared_evaluate", shared)
    monkeypatch.setattr(fr, "close_to_check", lambda *a: pd.Timestamp("2026-12-29T21:00Z"))
    f = gi.funnels("equity")[0]
    got = gi.run_funnel(None, None, f, {a: {"name": a} for a in "abcd"}, pd.Timestamp("2026-12-29T23:00Z"))
    assert got["candidates"] == ["a"] and [(s["checked"], s["passed"], s["unknown"]) for s in got["stages"]] == [(4, 3, 0), (3, 2, 1), (2, 1, 0)]
    assert [a for _n, a in asked] == [list("abcd"), list("abc"), list("ab")]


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
    st.files["ideas.json"] = json.dumps({"v": 1, "markets": {"equity": {"as_of": "2020-01-02T21:00:00+00:00", "status": "ok", "ideas": [{"key": "Stock|A"}], "counts": {}}}}).encode()
    monkeypatch.setenv("SUPABASE_URL", "x")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "x")
    monkeypatch.setattr(supabase, "create_client", lambda *a: SimpleNamespace(storage=st))
    monkeypatch.setattr(fr, "default_evaluate", lambda db: None)
    monkeypatch.setattr(fr, "SupabaseStore", lambda db: None)
    monkeypatch.setattr("tides_store.configure", lambda db: None)
    monkeypatch.setattr(gi, "newest", lambda m, ev, now: "2026-12-29T00:00:00+00:00")
    monkeypatch.setattr(gi, "COINS_FROM", (0, 0))
    runs = []

    def run(db, store, ev, market, now):
        runs.append(market)
        if market == "equity":
            raise ValueError("no")
        return {"market": market, "status": "ok", "as_of": "2026-12-29T00:00:00+00:00", "counts": {}, "funnels": [], "ideas": [{"id": "x", "pictures": {"price": 1}}]}
    monkeypatch.setattr(gi, "run_market", run)
    assert gi.main([]) == 1
    doc = json.loads(st.files["ideas.json"])["markets"]
    assert doc["equity"]["status"] == "failed" and doc["equity"]["ideas"] and doc["equity"]["as_of"].startswith("2020")
    kept = json.loads(st.files["history/crypto/2026-12-29_0000.json"])
    assert doc["crypto"]["status"] == "ok" and kept["ideas"] == [{"id": "x"}]
    gi.main([])
    assert runs == ["crypto", "equity", "equity"]                       # a close already read isn't read again

    # a run that couldn't read everything is shown, tried again, and kept in the history once: complete, or at the last try
    monkeypatch.setattr(gi, "newest", lambda m, ev, now: "2026-12-30T00:00:00+00:00")
    monkeypatch.setattr(gi, "run_market", lambda db, store, ev, market, now: {"market": market, "status": "partial", "as_of": "2026-12-30T00:00:00+00:00", "counts": {}, "funnels": [], "ideas": []})
    for n in range(1, gi.TRIES + 1):
        gi.main([])
        now = json.loads(st.files["ideas.json"])["markets"]["crypto"]
        assert (now["tries"], now["status"]) == (n, "ok" if n == gi.TRIES else "partial") and ("history/crypto/2026-12-30_0000.json" in st.files) == (n == gi.TRIES)

    assert "history/crypto/2026-12-30_0000-part1.json" in st.files

    # before the day's coin list, crypto waits
    monkeypatch.setattr(gi, "COINS_FROM", (25, 0))
    monkeypatch.setattr(gi, "newest", lambda m, ev, now: "2026-12-31T00:00:00+00:00")
    gi.main([])
    assert json.loads(st.files["ideas.json"])["markets"]["crypto"]["as_of"].startswith("2026-12-30")


def test_the_page_says_which_close_it_shows_and_when_a_newer_one_is_due():
    from service import george

    st = Store()
    st.files["ideas.json"] = json.dumps({"v": 1, "markets": {"crypto": {"as_of": "2026-12-30T00:00:00+00:00", "status": "ok", "ideas": [], "counts": {}}}}).encode()
    got = george.ideas(SimpleNamespace(storage=st), datetime(2026, 12, 30, 9, tzinfo=timezone.utc))["markets"]
    assert (got["crypto"]["day"], got["crypto"]["late"]) == ("2026-12-29", False) and got["equity"]["late"] is True and got["equity"]["status"] == "never"
