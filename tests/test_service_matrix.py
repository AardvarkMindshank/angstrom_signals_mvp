"""▦ The last 30 days (service/matrix.py): rows, dates and leads from a made-up price history."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import set_history
from scoring import calculate_indicators
from service import matrix as mx


def _frame(days=420):
    idx = pd.date_range("2025-10-01", periods=days, freq="D", tz="UTC")
    rng = np.random.default_rng(3)
    close = 100 * np.exp(np.cumsum(rng.normal(0.001, 0.02, days)))
    raw = pd.DataFrame({"open": close * 0.995, "high": close * 1.01, "low": close * 0.99, "close": close,
                        "volume": rng.uniform(1e6, 2e6, days)}, index=idx)
    return calculate_indicators(raw)


def test_build_gives_every_row_on_the_same_30_days(monkeypatch):
    frame = _frame()
    trend = json.loads(Path("signal_groups/starters/trend.json").read_text())
    configs = [
        {"id": "g1", "kind": "group", "name": "My trend", "owner_id": "me", "versions": [{"body": trend}]},
        {"id": "s1", "kind": "set", "name": "My set", "owner_id": "me", "versions": [{"body": {"name": "x"}}]},
        {"id": "s2", "kind": "set", "name": "Someone else's", "owner_id": "you", "versions": [{"body": {}}]},
    ]
    days = [d.strftime("%Y-%m-%d") for d in frame.index[-30:]]
    spans = [[days[0], days[9], "yes"], [days[10], days[-1], "no"]]
    monkeypatch.setattr(set_history, "full_daily", lambda k, i: frame)
    monkeypatch.setattr(set_history, "recent_spans", lambda db, doc, k, i, start: spans)
    monkeypatch.setattr(mx, "_own", lambda db, uid, kind: [c for c in configs if c["kind"] == kind and c["owner_id"] == uid])
    monkeypatch.setattr(mx, "_sentiment_points", lambda db, keys, since: {"crypto": [(days[3], 70.0)], "Crypto|btc": [(days[5], 30.0)]})

    out = mx.build(None, "me", "crypto", "btc")
    assert out["status"] == "ok"
    assert len(out["dates"]) == 30 and len(out["closes"]) == 30
    ids = [r["id"] for r in out["rows"]]
    assert ids == ["trend", "stretch", "flow", "market", "asset", "group:g1", "set:s1"]
    for r in out["rows"]:
        assert len(r["values"]) == 30
        assert set(r["leads"]) == {"1", "3", "7"}
    by = {r["id"]: r for r in out["rows"]}
    assert all(v is None or -100 <= v <= 100 for v in by["trend"]["values"])
    assert by["market"]["values"][:3] == [None, None, None] and by["market"]["values"][3] == 40.0   # 70 → +40
    assert by["asset"]["values"][5] == -40.0                                        # Crypto|btc, as sentiment_history keys it
    assert by["set:s1"]["answers"][:10] == ["yes"] * 10 and by["set:s1"]["answers"][10:] == ["no"] * 20
    assert sum(v is not None for v in by["group:g1"]["values"]) >= 25
    assert by["trend"]["leads"]["1"]["effective"] > by["trend"]["leads"]["7"]["effective"]


def test_build_without_prices(monkeypatch):
    monkeypatch.setattr(set_history, "full_daily", lambda k, i: None)
    assert mx.build(None, "me", "crypto", "btc") == {"status": "no_prices"}


def test_recent_spans_work_out_only_the_days_asked_when_nothing_is_saved(monkeypatch):
    idx = pd.date_range("2025-01-01", periods=600, freq="D", tz="UTC")
    frame = pd.DataFrame({"close": 1.0}, index=idx)
    seen = {}
    monkeypatch.setattr(set_history, "load", lambda db, h, k: {})
    monkeypatch.setattr(set_history, "save", lambda *a: seen.setdefault("saved", True))
    def answers(doc, fr, kind, aid, start=None, subjects=None, **kw):
        seen["start"] = start
        return [(d.strftime("%Y-%m-%d"), "yes") for d in fr.index[fr.index >= start]]
    monkeypatch.setattr(set_history, "daily_answers", answers)
    out = set_history.recent_spans(None, {"name": "x"}, "crypto", "btc", "2026-07-25", frames=lambda k, i: frame)
    assert seen["start"] == pd.Timestamp("2026-07-25", tz="UTC") and "saved" not in seen
    assert out == [["2026-07-25", frame.index[-1].strftime("%Y-%m-%d"), "yes"]]
