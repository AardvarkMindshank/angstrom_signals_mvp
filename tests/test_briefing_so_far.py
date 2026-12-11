"""Crypto's 1-day move late in the UTC day covers today so far, so it matches the latest US session (11 Dec 2026)."""
from datetime import datetime, timezone

import pandas as pd

import briefing


def _load(closes, forming_close):
    idx = pd.date_range("2026-11-30", periods=len(closes) + 1, freq="D")
    c = pd.DataFrame({"close": list(closes) + [forming_close], "forming": [False] * len(closes) + [True]}, index=idx)
    return lambda kind, asset_id, interval, period: {"candles": c}


def test_late_utc_day_counts_forming_candle():
    load = _load([100.0] * 10, 94.0)                       # last full day flat, today down 6% so far
    m = briefing._candle_moves("crypto", "bitcoin", load, datetime(2026, 12, 10, 21, 37, tzinfo=timezone.utc))
    assert m["change_1d"] == -6.0 and m["so_far"] == "21:37"
    words = briefing.one_day_covers("crypto", m["last_day"], datetime(2026, 12, 10, 21, 37, tzinfo=timezone.utc), m["so_far"])
    assert "so far" in words and "04:37 Bangkok" in words
    assert briefing.move_span({"kind": "crypto", "so_far": True}) == "so far today"


def test_early_utc_day_uses_last_full_day():
    load = _load([100.0] * 9 + [97.0], 90.0)
    m = briefing._candle_moves("crypto", "bitcoin", load, datetime(2026, 12, 10, 8, 11, tzinfo=timezone.utc))
    assert m["change_1d"] == -3.0 and m["so_far"] is None
