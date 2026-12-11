"""Crypto's day is the last 24 hours to the latest price (11 Dec 2026)."""
import numpy as np
import pandas as pd

import data_fetchers
import market_store
import signals_view
from scoring import calculate_indicators


def _frame():
    idx = pd.date_range("2026-10-01", periods=72, freq="D")
    c = np.linspace(100, 110, 72)
    return pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 1e6}, index=idx)


def test_latest_price_and_24h_change_reach_the_shown_figures():
    f = _frame()
    tick = {"last": 103.4, "open": 110.0, "at": pd.Timestamp("2026-12-11 04:30", tz="UTC")}
    g = data_fetchers.with_day_ticker(f, tick)
    assert g["close"].iloc[-1] == 103.4 and g["p24"].iloc[-1] == 110.0
    back = market_store.frame_from_records(market_store.records_from_frame(g))      # saved and read back
    assert back["p24"].iloc[-1] == 110.0
    out = signals_view.row_fields(calculate_indicators(back), "crypto")
    assert out["change_1d"] == -6.0 and out["change_1d_span"] == "24h"


def test_an_old_last_bar_is_left_alone():
    f = _frame()
    tick = {"last": 50.0, "open": 60.0, "at": pd.Timestamp("2026-12-11 04:30", tz="UTC")}
    f = f.iloc[:-5]
    assert data_fetchers.with_day_ticker(f, tick) is f


def test_line_charts_are_kept_five_minutes_and_fall_back_quietly():
    from service import snapshot
    snapshot._lines.clear()
    calls = []

    def fetch(kind, aid):
        calls.append(aid)
        return {"closes": [1.0, 2.0, 3.0], "span": "24h", "at": "2026-12-11T04:00:00+00:00"}
    assert snapshot.recent_line("crypto", "bitcoin", fetch)["span"] == "24h"
    snapshot.recent_line("crypto", "bitcoin", fetch)
    assert calls == ["bitcoin"]

    def broken(kind, aid):
        raise RuntimeError("down")
    assert snapshot.recent_line("equity", "SPY", broken) == {}
