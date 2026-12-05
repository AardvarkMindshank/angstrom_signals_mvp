"""🔻 The funnel view (service/funnel_shape.py): bands top to bottom and one band's charts."""
import pandas as pd

import funnel_view as fv
import set_history
from service import funnel_shape as fs

F = {"id": 7, "name": "Trend longs", "direction": "long", "stages": [
    {"label": "Daily trend", "timeframe": "1D", "set_body": {"name": "d"}},
    {"label": "4-hour", "timeframe": "4h", "set_body": {"name": "h4"}},
    {"label": "1-hour entry", "timeframe": "1h", "set_body": {"name": "h1"}}]}
UNI = {c: {"coin_id": c, "symbol": c[:3], "name": c.title(), "rank": r, "included": True}
       for r, c in enumerate(["bitcoin", "ethereum", "solana", "chainlink", "sui"], 1)}
DEPTH = {"ethereum": 1, "solana": 2, "chainlink": 3, "sui": 1}


def _state(depth):
    import funnel as fn
    st = fn.CoinState.new(3)
    for i, s in enumerate(st.stages[:depth]):
        s.held, s.answer, s.held_since = True, "yes", f"2026-12-0{i + 1}T00:00:00+00:00"
    return st


def _fake(monkeypatch):
    monkeypatch.setattr(fs, "_load", lambda db, uid, market, pick: (F, [F], UNI, {c: _state(d) for c, d in DEPTH.items()}))
    def coins_for(stage, states):
        if stage == "candidate":
            return [c for c in states if DEPTH[c] == 3]
        return [c for c in states if DEPTH[c] > int(stage.split(":")[1])]
    monkeypatch.setattr(fv, "coins_for", coins_for)
    monkeypatch.setattr(fv, "chart_view", lambda f, st: ("1D", "1Y"))


def test_bands_run_from_the_pool_to_candidates(monkeypatch):
    _fake(monkeypatch)
    out = fs.bands(None, "me", "crypto", None)
    assert [b["key"] for b in out["bands"]] == ["pool", "stage:0", "stage:1", "candidate"]
    assert [b["count"] for b in out["bands"]] == [5, 4, 2, 1]
    assert out["bands"][1]["assets"][0] == {"key": "Crypto|ethereum", "id": "ethereum", "symbol": "ETH", "name": "Ethereum"}
    assert out["bands"][3]["label"] == "1-hour entry" and out["entry"] == "1-hour entry"


def test_charts_use_the_daily_stage_for_the_bands(monkeypatch):
    _fake(monkeypatch)
    idx = pd.date_range("2026-06-01", periods=200, freq="D", tz="UTC")
    frame = pd.DataFrame({"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5}, index=idx)
    asked = []
    monkeypatch.setattr(set_history, "prefetch", lambda frames, pairs: None)
    monkeypatch.setattr(fs, "_stored_frame", lambda db, k, c: frame)
    monkeypatch.setattr(set_history, "recent_spans", lambda db, doc, k, c, start, frames=None: asked.append(doc["name"]) or
                        [["2026-12-01", "2026-12-17", "yes"]])
    out = fs.charts(None, "me", "crypto", None, "stage:1")
    assert [r["symbol"] for r in out["rows"]] == ["SOL", "CHA"]
    assert len(out["rows"][0]["candles"]) == fs.CHART_DAYS
    assert out["rows"][0]["spans"] == [["2026-12-01", "2026-12-17", "yes"]]      # only spans inside the chart
    assert set(asked) == {"d"} and out["bands_from"] == "Daily trend"             # the 4-hour stage reads the daily Set
    assert out["rows"][1]["since"] == "2026-12-03T00:00:00+00:00" and out["rows"][1]["status"] == "candidate"
    assert out["rows"][0]["since"] == "2026-12-02T00:00:00+00:00" and out["rows"][0]["status"] == "flagged"
    assert fs._daily_stage(F, "pool") == 0 and fs._daily_stage(F, "candidate") == 0
