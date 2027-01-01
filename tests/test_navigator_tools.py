"""The AI Navigator's tools (navigator_tools.py) and the look-up loop in advisor._ask."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import advisor  # noqa: E402
import navigator_tools as nt  # noqa: E402


class _St:
    session_state: dict = {}


class _Table:
    def __init__(self, db):
        self.db = db

    def upsert(self, row, **k):
        self.db.rows.append(row)
        return self

    def execute(self):
        return self


class _Db:
    def __init__(self):
        self.rows = []

    def table(self, name):
        assert name == "editor_drafts"
        return _Table(self)


def _box(db=None):
    return nt.ToolBox(_St(), db or _Db(), "me", [], {"crypto": {"ripple": "XRP"}, "stock": {"AAPL": "Apple"}})


def test_tool_definitions_are_well_formed():
    names = [t["name"] for t in nt.TOOLS]
    assert len(names) == len(set(names)) == 5
    for t in nt.TOOLS:
        assert t["input_schema"]["type"] == "object" and t["description"]
    json.dumps(nt.TOOLS)


def test_assets_resolve_from_the_watchlist_first():
    box = _box()
    assert box._resolve("xrp") == ("crypto", "ripple", "XRP")
    assert box._resolve("AAPL") == ("equity", "AAPL", "Apple")


def test_draft_set_checks_a_new_set_and_hands_it_back():
    box = nt.ToolBox(None, _Db(), "me", [], {"crypto": {}, "stock": {}})      # no old-app session, as in the service (it failed there, found 1 Jan 2027)
    out = box.run("draft_set", {
        "name": "Dip entry", "purpose": "Stoch RSI up from oversold with a yellow cross gone",
        "lines": [{"signal": "osc.stoch_rsi", "field": "turned_up_from_oversold_ago", "op": "within", "value": 3},
                  {"signal": "sonar.markers", "field": "yellow_cross_ago", "op": "not_within", "value": 3}],
        "any_of": [[{"signal": "osc.wavetrend", "field": "zone", "op": "is", "value": "oversold"},
                    {"signal": "osc.wavetrend", "field": "turned_up_from_oversold_ago", "op": "within", "value": 3}]]})
    got = json.loads(out)
    assert got["built"] is True, got
    assert box.draft["name"] == "Dip entry" and len(box.draft["standalone"]) == 3
    assert any("any" in line for line in box.draft["lines"])
    assert box.failed == [] and box.notes == []


def test_draft_set_refuses_unknown_signals_and_bad_values():
    box = _box()
    assert "unknown signal" in box.run("draft_set", {"name": "x", "lines": [
        {"signal": "made.up", "field": "", "op": "is", "value": "up"}]})
    bad = json.loads(box.run("draft_set", {"name": "x", "lines": [
        {"signal": "rsi.level", "field": "", "op": "gte", "value": 250}]}))
    assert bad["built"] is False and bad["problems"]


def test_soundings_results_and_tool_errors_are_plain_text():
    box = _box()
    got = json.loads(box.run("soundings_results", {"market": "crypto", "move": "rise"}))
    assert got["results"] and {"condition", "verdict", "later_lift"} <= set(got["results"][0])
    assert box.run("nope", {}).startswith("Unknown tool")
    assert "wrong inputs" in box.run("soundings_results", {"bogus": 1})


def test_the_navigator_loop_runs_tools_then_answers():
    calls = []

    class Reply:
        status_code = 200

        def __init__(self, data):
            self._data = data

        def json(self):
            return self._data

    def post(url, timeout, headers, data):
        body = json.loads(data)
        calls.append(body)
        if len(calls) == 1:
            return Reply({"stop_reason": "tool_use", "content": [
                {"type": "text", "text": "Let me look."},
                {"type": "tool_use", "id": "t1", "name": "soundings_results",
                 "input": {"market": "crypto", "move": "fall"}}]})
        return Reply({"stop_reason": "end_turn", "content": [{"type": "text", "text": "Here is what I found."}]})

    advisor.os.environ["ANTHROPIC_API_KEY"] = "test"
    try:
        answer = advisor.ask([], "what came before falls?", ("shared", "mine"), post=post, tools=_box())
    finally:
        del advisor.os.environ["ANTHROPIC_API_KEY"]
    assert answer == "Here is what I found."
    assert calls[0]["tools"] and "tool_choice" not in calls[0]
    second = calls[1]["messages"]
    assert second[-1]["content"][0]["type"] == "tool_result" and second[-1]["content"][0]["tool_use_id"] == "t1"
    assert second[-2]["role"] == "assistant"


def test_ai_usage_meter_reads_tokens():
    import ai_providers

    got = []
    ai_providers.set_meter(lambda p, m, u: got.append((p, m, u)))
    try:
        ai_providers.meter("claude", "claude-sonnet-5-5", {"usage": {"input_tokens": 10, "output_tokens": 5,
                                                                      "cache_read_input_tokens": 100}})
        ai_providers.meter("gemini", "g", {"usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 3}})
    finally:
        ai_providers.set_meter(None)
    assert got[0][2] == {"input": 10, "output": 5, "cache_read": 100, "cache_write": 0}
    assert got[1][2]["input"] == 7 and got[1][2]["output"] == 3
    ai_providers.meter("claude", "x", {"usage": {}})         # no meter: nothing happens


class _Q:
    """A tiny stand-in for the database: table(name).select(...).eq(col, val)...execute().data"""
    def __init__(self, tables, name):
        self.tables, self.name, self.where = tables, name, {}

    def select(self, *a, **k):
        return self

    def eq(self, col, val):
        self.where[col] = val
        return self

    def order(self, *a, **k):
        return self

    def limit(self, *a):
        return self

    def execute(self):
        rows = [r for r in self.tables.get(self.name, []) if all(r.get(c) == v for c, v in self.where.items())]
        return type("R", (), {"data": rows})()


class _Store:
    def __init__(self, tables):
        self.tables = tables

    def table(self, name):
        return _Q(self.tables, name)


def _bars(n, end="2026-11-28"):
    import pandas as pd
    days = pd.date_range(end=end, periods=n, freq="D")
    return [{"t": d.strftime("%Y-%m-%d"), "o": 100 + i, "h": 101 + i, "l": 99 + i, "c": 100.5 + i, "v": 10.0} for i, d in enumerate(days)]


def test_look_ups_read_the_apps_own_daily_prices_first():
    from signal_library import loaders

    store = _Store({"asset_market": [{"asset_key": "Crypto|bitcoin", "prices": _bars(120)}]})
    live = []
    load = loaders.stored_candle_loader(store, fallback=lambda k, a, tf: live.append((a, tf)) or {"error": "live"})
    got = load("crypto", "bitcoin", "1D")
    assert got["source"] == "stored" and len(got["frame"]) in (119, 120) and not got["frame"]["forming"].any()
    assert "rsi" in [c.lower() for c in got["frame"].columns] or len(got["frame"].columns) > 6   # the standard indicators
    assert live == []
    load("crypto", "dogecoin", "1D")            # not stored: the live loader
    load("crypto", "bitcoin", "4h")             # another candle size: the live loader
    assert live == [("dogecoin", "1D"), ("bitcoin", "4h")]


def test_an_app_key_or_a_listed_symbol_is_found_without_a_web_search(monkeypatch):
    store = _Store({"crypto_universe": [{"coin_id": "solana", "name": "Solana", "symbol": "SOL", "rank": 5}],
                    "equity_universe": [{"ticker": "NVDA", "name": "NVIDIA"}]})
    box = nt.ToolBox(_St(), store, "me", [], {"crypto": {}, "stock": {}})
    monkeypatch.setattr(box, "find_asset", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no web search")))
    assert box._resolve("Crypto|solana") == ("crypto", "solana", "Solana (SOL)")
    assert box._resolve("SOL") == ("crypto", "solana", "Solana (SOL)")
    assert box._resolve("Stock|nvda") == ("equity", "NVDA", "NVIDIA (NVDA)")
