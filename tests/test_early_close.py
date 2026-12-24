"""W8: on an early New York close, and in a week whose Friday is a holiday, candles end when the market did, and a check at
that close can read them (24 Dec 2026: every share's daily stage came back Unknown)."""
import numpy as np
import pandas as pd
import pytest

import chart_data as cd

NY = ("America/New_York", 570, 960)


@pytest.mark.parametrize("start, tf, end", [
    ("2026-12-24", "1D", "2026-12-24 18:00"), ("2026-12-23", "1D", "2026-12-23 21:00"),
    ("2026-12-21", "1W", "2026-12-24 18:00"), ("2026-12-28", "1W", "2026-12-31 21:00"),
    ("2026-12-14", "1W", "2026-12-18 21:00"),
    ("2026-12-24 17:30", "1h", "2026-12-24 18:00"), ("2026-12-23 17:30", "1h", "2026-12-23 18:30")])
def test_new_york_candles_end_with_the_session(start, tf, end):
    assert cd.candle_end(pd.Timestamp(start, tz="UTC"), tf, "equity", NY) == pd.Timestamp(end, tz="UTC")


def test_other_markets_are_unchanged():
    day = pd.Timestamp("2026-12-24", tz="UTC")
    assert cd.candle_end(day, "1D", "equity", ("America/New_York", 0, 1020)) == pd.Timestamp("2026-12-24 22:00", tz="UTC")
    assert cd.candle_end(day, "1D", "equity", ("Europe/London", 480, 990)) == pd.Timestamp("2026-12-24 16:30", tz="UTC")
    assert cd.candle_end(day, "1D", "crypto") == pd.Timestamp("2026-12-25", tz="UTC")


def test_a_daily_reading_at_an_early_close_is_given():
    """The whole path of a funnel's daily share stage: cut at 13:00 New York, and the reading's own times allowed."""
    import signal_library  # noqa: F401  (registers the signals)
    from signal_library.core import REGISTRY, SignalRef
    from signal_library.engine import evaluate_one
    from signal_library.replay import CERTIFICATION, CandleHistory, ReplayRun

    days = pd.bdate_range(end="2026-12-24", periods=400, tz="UTC")
    close = 100 * np.exp(np.cumsum(np.full(400, 0.001)))
    raw = pd.DataFrame({"open": close, "high": close * 1.01, "low": close * .99, "close": close, "volume": 1e6}, index=days)
    history = CandleHistory(raw, "1D", "equity", NY, {"provider": "made up"})
    run = ReplayRun(CERTIFICATION, lambda *a: history)
    ctx = run.context("equity", "TEST", pd.Timestamp("2026-12-24 18:00", tz="UTC"))
    result = evaluate_one(SignalRef.make(REGISTRY.get("trend.direction"), "1D"), ctx)
    assert result.status == "ok", result.notes
    assert result.available_at.startswith("2026-12-24T18:00")
