"""✨ AI Navigator on Tides (navigator.py): what it is told, and Today's AI Passage Plan."""

import json
import sys
from datetime import datetime, timezone

sys.path.insert(0, "tests")

import advisor
import navigator as nv
import tides as td
from test_tides import _raw


def _snap():
    return json.loads(json.dumps(td.snapshot(_raw(), btc_dominance=57.0, fear_greed=30)))


def test_tides_context_carries_every_current_the_winds_and_the_calendar():
    text = nv.tides_context(_snap(), datetime(2026, 11, 12, tzinfo=timezone.utc))
    for c in td.CURRENTS:
        assert c[1] in text
    assert "Wind for Crypto longs" in text and "Sea state" in text and "Producer prices" in text
    assert "shown, does not vote" in text and "Fear & Greed" in text
    assert nv.tides_context(None) == "Tides readings: not available right now."


def test_every_entry_point_gets_the_same_knowledge():
    """Wherever the Navigator is opened (top bar, Lattice, Tides, the passage plan), it is told the same things: only
    the line about what to expect first differs."""
    market = nv.market_context(_snap())
    briefs = {start: advisor.system_parts([], "u1", start, extra="watchlist: Bitcoin", market=market)
              for start in advisor.START}
    shared = {b[0] for b in briefs.values()}
    assert len(shared) == 1                                   # one cached part for every entry point
    (one,) = shared
    assert "Tides (the macro layer)" in one and "never bring in outside news" in one and "Tide:" in one
    for start, (_s, mine) in briefs.items():
        assert advisor.ANY_QUESTION in mine and "watchlist: Bitcoin" in mine and advisor.START[start] in mine


class _Q:
    def __init__(self, db, op=None, row=None):
        self.db, self.op, self.row = db, op, row

    def select(self, *a):
        self.op = "select"
        return self

    def insert(self, row):
        return _Q(self.db, "insert", row)

    def eq(self, *a):
        return self

    def order(self, *a, **k):
        return self

    def limit(self, *a):
        return self

    def execute(self):
        if self.op == "insert":
            self.db.rows.append(self.row)
        data = [self.db.rows[-1]] if self.op == "select" and self.db.rows else []
        return type("R", (), {"data": data})()


class _DB:
    def __init__(self):
        self.rows = []

    def table(self, name):
        assert name == "navigator_logbook"
        return _Q(self)


class _St:
    session_state = {}


def test_passage_plan_is_written_once_a_day_and_kept(monkeypatch):
    calls = []
    monkeypatch.setattr(advisor, "ask", lambda history, q, system, **k: calls.append((q, system)) or "PLAN.")
    monkeypatch.setattr(nv, "portfolio_context", lambda *a: "This person's watchlist: Bitcoin")
    import signal_groups_inspector as gi

    monkeypatch.setattr(gi, "saved_configs", lambda supabase: ([], None))
    db = _DB()
    snap = _snap()
    assert nv.passage_plan(_St, db, "u1", {}, snap) == "PLAN."
    assert nv.passage_plan(_St, db, "u1", {}, snap) == "PLAN." and len(calls) == 1     # the second read is the logbook
    q, system = calls[0]
    assert "⚓ Conditions" in q and "Expectation" in q and "No buy or sell" in q
    assert "Tides readings" in system[1] and "Bitcoin" in system[1]
    row = db.rows[0]
    assert row["kind"] == "passage_plan" and row["readings"]["tide"] == snap["tide"]["label"]


def test_an_answer_that_runs_out_of_room_is_continued(monkeypatch):
    replies = [{"content": [{"type": "text", "text": "the tide changes to slack only if the score stays above"}],
                "stop_reason": "max_tokens"},
               {"content": [{"type": "text", "text": " -0.20 for 5 closes."}], "stop_reason": "end_turn"}]
    sent = []

    class R:
        status_code = 200

        def __init__(self, body):
            self.body = body

        def json(self):
            return self.body

    def post(url, timeout, headers, data):
        sent.append(json.loads(data))
        return R(replies[len(sent) - 1])

    monkeypatch.setattr(advisor, "api_key", lambda: "k")
    out = advisor.ask([], "plan", ("a", "b"), post=post, max_tokens=50)
    assert out == "the tide changes to slack only if the score stays above -0.20 for 5 closes."
    # newer Claude models refuse a conversation that ends with their own turn: it is asked, in words, to carry on
    assert [m["role"] for m in sent[1]["messages"][-2:]] == ["assistant", "user"]
    assert sent[0]["max_tokens"] > 50                              # room for its thinking, which counts too


def test_a_plan_cut_mid_sentence_is_written_again():
    assert nv.complete("**🔭 Things to watch**\n- Expectation: the tide holds for 5 closes.")
    assert not nv.complete("- **Expectation:** the tide changes to slack only if the score stays above")


def test_a_streamed_answer_is_passed_on_word_by_word_and_put_back_together():
    import json

    import advisor

    events = [
        {"type": "message_start", "message": {"usage": {"input_tokens": 10, "cache_read_input_tokens": 900}}},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Let me "}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "look."}},
        {"type": "content_block_start", "index": 1, "content_block": {"type": "thinking", "thinking": "", "signature": ""}},
        {"type": "content_block_delta", "index": 1, "delta": {"type": "thinking_delta", "thinking": "hm"}},
        {"type": "content_block_delta", "index": 1, "delta": {"type": "signature_delta", "signature": "sig"}},
        {"type": "content_block_start", "index": 1, "content_block": {"type": "tool_use", "id": "t1", "name": "asset_readings", "input": {}}},
        {"type": "content_block_delta", "index": 1, "delta": {"type": "input_json_delta", "partial_json": "{\"asset\": "}},
        {"type": "content_block_delta", "index": 1, "delta": {"type": "input_json_delta", "partial_json": "\"BTC\"}"}},
        {"type": "message_delta", "delta": {"stop_reason": "tool_use"}, "usage": {"output_tokens": 20}},
    ]

    class Resp:
        def iter_lines(self, decode_unicode=True):
            for e in events:
                yield "event: x"
                yield "data: " + json.dumps(e)

    seen = []
    data = advisor._read_stream(Resp(), seen.append)
    assert [e["d"] for e in seen] == ["Let me ", "look."]
    assert data["stop_reason"] == "tool_use" and data["usage"]["output_tokens"] == 20
    assert data["content"][0]["text"] == "Let me look."
    assert data["content"][1] == {"type": "thinking", "thinking": "hm", "signature": "sig"}      # sent back unchanged
    assert data["content"][2]["input"] == {"asset": "BTC"} and "_json" not in data["content"][2]


def test_a_reply_with_no_words_is_a_failure_not_a_blank_answer(monkeypatch):
    import pytest

    class R:
        status_code = 200

        def __init__(self, stop):
            self.stop = stop

        def json(self):
            return {"content": [{"type": "thinking", "thinking": "", "signature": "s"}], "stop_reason": self.stop}

    monkeypatch.setattr(advisor, "api_key", lambda: "k")
    for stop in ("end_turn", "max_tokens"):
        with pytest.raises(RuntimeError):
            advisor.ask([], "q", ("a", "b"), post=lambda *a, **k: R(stop))
