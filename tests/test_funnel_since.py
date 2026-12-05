"""🔻 When a funnel stage began holding (5 Dec 2026): kept from now on, and worked out from stored answers before."""
import pandas as pd

import funnel as fn
import funnel_runner as fr


def _closes(*answers, start="2026-12-01T14:30:00+00:00"):
    t0 = pd.Timestamp(start)
    return [((t0 + pd.Timedelta(hours=i)).isoformat(), a) for i, a in enumerate(answers)]


def test_record_keeps_when_a_stage_began_holding():
    st = fn.CoinState.new(2)
    fn.record(st, 0, fn.YES, "2026-12-01T00:00:00+00:00")
    fn.record(st, 0, fn.YES, "2026-12-02T00:00:00+00:00")
    assert st.stages[0].held_since == "2026-12-01T00:00:00+00:00"      # the first Yes, not the latest
    fn.record(st, 1, fn.YES, "2026-12-02T04:00:00+00:00")
    fn.record(st, 0, fn.NO, "2026-12-03T00:00:00+00:00")
    fn.record(st, 0, fn.NO, "2026-12-04T00:00:00+00:00")                # two Nos: it stops holding
    assert st.stages[0].held_since is None and st.stages[1].held_since is None
    fn.record(st, 0, fn.YES, "2026-12-05T00:00:00+00:00")
    assert st.stages[0].held_since == "2026-12-05T00:00:00+00:00"


def test_old_saved_states_still_load():
    old = {"stages": [{"held": True, "answer": "yes", "no_run": 0, "unknown_run": 0, "checked_at": "x", "line": None}]}
    st = fn.CoinState.from_dict(old, 1)
    assert st.stages[0].held and st.stages[0].held_since is None


def test_since_from_answers_follows_the_flicker_rule():
    rows = _closes("yes", "no", "no", "yes", "no", "yes", "yes")
    when, floor = fn.since_from_answers(rows)
    assert when == rows[3][0] and not floor                    # one No in a row doesn't break the run; two do
    when, floor = fn.since_from_answers(rows, flicker=False)
    assert when == rows[5][0] and not floor
    when, floor = fn.since_from_answers(_closes("yes", "yes"))
    assert when == _closes("yes")[0][0] and floor              # answers run out: "at least since"
    rows = _closes("yes", "unknown", "unknown", "unknown", "yes")
    assert fn.since_from_answers(rows)[0] == rows[4][0]
    rows = _closes("no", "no", "yes", "yes")
    assert fn.since_from_answers(rows, not_before=rows[3][0]) == (rows[3][0], True)   # ran out at the stage before


class _Store:
    def __init__(self, hist):
        self.hist = hist
    def answer_history(self, lh, keys, since):
        return {k: v for k, v in self.hist.items() if k in keys}


def test_backfill_fills_held_stages_and_clamps_to_the_stage_before(monkeypatch):
    monkeypatch.setattr("what_followed.logic_hash", lambda doc: doc["name"])
    f = {"stages": [{"timeframe": "1D", "set_body": {"name": "d"}}, {"timeframe": "1h", "set_body": {"name": "h"}}]}
    st = fn.CoinState.new(2)
    for s in st.stages:
        s.held, s.answer = True, "yes"
    daily = _closes("no", "no", "yes", "yes", start="2026-11-28T00:00:00+00:00")
    hourly = _closes("yes", "yes", "yes", start="2026-11-28T00:00:00+00:00")      # its first Yes is before the daily began
    calls = {}
    class S(_Store):
        def answer_history(self, lh, keys, since):
            calls[lh] = keys
            return {"equity:URI": daily if lh == "d" else hourly}
    changed = fr.backfill_since(S({}), f, {"URI": st}, "equity", pd.Timestamp("2026-12-05", tz="UTC"))
    assert changed == {"URI"}
    assert st.stages[0].held_since == daily[2][0] and not st.stages[0].since_floor
    assert st.stages[1].held_since == hourly[2][0] == daily[2][0]      # not before the daily stage began holding
    assert not st.stages[1].since_floor                                 # exact: it began when the daily stage did
    assert calls["d"] == ["equity:URI"]


def test_a_floor_on_an_early_stage_does_not_blur_a_later_exact_one(monkeypatch):
    monkeypatch.setattr("what_followed.logic_hash", lambda doc: doc["name"])
    f = {"stages": [{"timeframe": "1W", "set_body": {"name": "w"}}, {"timeframe": "1h", "set_body": {"name": "h"}}]}
    st = fn.CoinState.new(2)
    for s in st.stages:
        s.held, s.answer = True, "yes"
    weekly = _closes("yes", "yes", start="2026-11-20T21:00:00+00:00")          # runs out: only "at least"
    hourly = _closes("yes", "no", "no", "yes", start="2026-12-04T15:30:00+00:00")  # a break: exact
    class S(_Store):
        def answer_history(self, lh, keys, since):
            return {"equity:URI": weekly if lh == "w" else hourly}
    fr.backfill_since(S({}), f, {"URI": st}, "equity", pd.Timestamp("2026-12-05", tz="UTC"))
    assert st.stages[0].since_floor and not st.stages[1].since_floor
    assert st.stages[1].held_since == hourly[3][0]


def test_record_keeps_each_stages_track():
    st = fn.CoinState.new(2)
    fn.record(st, 0, fn.YES, "2026-12-01T00:00:00+00:00")
    fn.record(st, 1, fn.YES, "2026-12-01T04:00:00+00:00")
    fn.record(st, 0, fn.NO, "2026-12-02T00:00:00+00:00")
    fn.record(st, 0, fn.NO, "2026-12-03T00:00:00+00:00")       # stage 1 stops holding, and stage 2 with it
    fn.record(st, 0, fn.YES, "2026-12-04T00:00:00+00:00")
    assert st.stages[0].track == [["2026-12-01T00:00:00+00:00", "2026-12-03T00:00:00+00:00"],
                                  ["2026-12-04T00:00:00+00:00", None]]
    assert st.stages[1].track == [["2026-12-01T04:00:00+00:00", "2026-12-03T00:00:00+00:00"]]


def test_track_from_answers_steps_back_and_requalifies():
    daily = _closes("yes", "yes", "no", "no", "yes", start="2026-12-01T00:00:00+00:00")
    hourly = _closes("yes", "yes", "yes", "no", "yes", start="2026-12-01T00:30:00+00:00")
    d, h = fn.track_from_answers([daily, hourly])
    assert d == [[daily[0][0], daily[3][0]], [daily[4][0], None]]
    assert h == [[hourly[0][0], daily[3][0]], [hourly[4][0], None]]    # cut where the daily stopped; back at its own Yes


def test_backfill_tracks_only_for_assets_holding_a_stage(monkeypatch):
    monkeypatch.setattr("what_followed.logic_hash", lambda doc: doc["name"])
    f = {"stages": [{"timeframe": "1D", "set_body": {"name": "d"}}, {"timeframe": "1h", "set_body": {"name": "h"}}]}
    held = fn.CoinState.from_dict({"stages": [{"held": True, "answer": "yes", "held_since": "2026-12-04T00:00:00+00:00"}, {}]}, 2)
    pool = fn.CoinState.from_dict({"stages": [{}, {}]}, 2)
    class S(_Store):
        def answer_history(self, lh, keys, since):
            return {"crypto:a": _closes("yes", start="2026-12-04T00:00:00+00:00")} if lh == "d" else {}
    changed = fr.backfill_tracks(S({}), f, {"a": held, "b": pool}, "crypto", pd.Timestamp("2026-12-05", tz="UTC"))
    assert changed == {"a"} and held.tracked and not pool.tracked
    assert held.stages[0].track == [["2026-12-04T00:00:00+00:00", None]] and held.stages[1].track == []
