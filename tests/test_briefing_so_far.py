"""Crypto's 1-day move in the Outlook and the video is the last 24 hours to the latest price, as the app shows it
(11 Dec 2026)."""
from datetime import datetime, timezone

import pandas as pd

import briefing
import pytest


@pytest.fixture(autouse=True)
def _no_live_prices(monkeypatch):
    """These tests give their own candles: never ask the exchange (27 Dec 2026: on GitHub they got the real Bitcoin price)."""
    monkeypatch.setattr(briefing, "_day_ticker", lambda asset_id: None)



def _load(closes):
    idx = pd.date_range("2026-11-30", periods=len(closes) + 1, freq="D", tz="UTC")
    c = pd.DataFrame({"close": list(closes) + [99.0], "forming": [False] * len(closes) + [True]}, index=idx)
    return lambda kind, asset_id, interval, period: {"candles": c}


def test_crypto_uses_the_latest_price_and_24h_change():
    at = pd.Timestamp("2026-12-11 04:30", tz="UTC")
    tick = lambda asset_id: {"last": 94.0, "open": 100.0, "at": at}  # noqa: E731
    now = datetime(2026, 12, 11, 4, 31, tzinfo=timezone.utc)
    m = briefing._candle_moves("crypto", "bitcoin", _load([100.0] * 10), now, ticker=tick)
    assert m["change_1d"] == -6.0 and m["latest_price"] == 94.0
    words = briefing.one_day_covers("crypto", m["last_day"], now, m["as_of"])
    assert "last 24 hours" in words and "11:30 Bangkok" in words


def test_without_the_ticker_the_last_full_day_is_told():
    m = briefing._candle_moves("crypto", "bitcoin", _load([100.0] * 9 + [97.0]),
                               datetime(2026, 12, 10, 8, 11, tzinfo=timezone.utc), ticker=lambda a: None)
    assert m["change_1d"] == -3.0 and m["as_of"] is None
