"""The watchlist table carries the recent price line (24 hours for crypto), beside the 30-day line (11 Dec 2026)."""
import numpy as np
import pandas as pd

import market_store as ms
import service.signals as sig
import service.snapshot as snap


def _frame(n=40):
    idx = pd.date_range("2026-10-01", periods=n, freq="D", tz="UTC")
    c = np.linspace(100, 120, n)
    return pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": np.full(n, 1e6)}, index=idx)


def _stub(monkeypatch, calls):
    monkeypatch.setattr(ms, "load_shared_market", lambda db, keys: {k: {"x": 1} for k in keys})
    monkeypatch.setattr(ms, "holder_counts", lambda db: {})
    monkeypatch.setattr(ms, "sentiment_crowd", lambda db, keys: {})
    monkeypatch.setattr(ms, "sentiment_comment_lists", lambda db, keys: {})
    monkeypatch.setattr(ms, "frame_from_row", lambda row: _frame())
    monkeypatch.setattr(sig, "_subject", lambda db: None)

    def line(kind, aid, fetch=None):
        calls.append((kind, aid))
        return {"closes": [1.0, 2.0, 3.0], "span": "24h" if kind == "crypto" else "session", "at": "2026-12-11T12:00:00Z"}
    monkeypatch.setattr(snap, "recent_line", line)


def test_watchlist_rows_carry_the_24h_line(monkeypatch):
    calls = []
    _stub(monkeypatch, calls)
    rows = sig.rows_for(None, "Crypto", {"bitcoin": "BTC"}, [], None, {})
    assert calls == [("crypto", "bitcoin")]
    assert rows[0]["line"] == [1.0, 2.0, 3.0] and rows[0]["line_span"] == "24h"
    assert len(rows[0]["closes"]) >= 15                     # the 30-day line is still there


def test_big_lists_skip_the_line(monkeypatch):
    calls = []
    _stub(monkeypatch, calls)
    watch = {f"c{i}": f"C{i}" for i in range(sig.LINE_ROWS + 1)}
    rows = sig.rows_for(None, "Crypto", watch, [], None, {})
    assert calls == [] and not any("line" in r for r in rows)
