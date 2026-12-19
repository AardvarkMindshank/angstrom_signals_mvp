"""funnel_runner.newest_close (12 Dec 2026): an answer is recorded at the close of the candle actually read."""

import numpy as np
import pandas as pd

import funnel_runner as fr


class _H:
    def __init__(self, ends):
        self.ends = np.array([pd.Timestamp(e, tz="UTC").value for e in ends], dtype="int64")


import funnel_templates as ft


def test_newest_close_is_the_cutoff_when_a_candle_closed_there(monkeypatch):
    fr._NEWEST.clear()
    monkeypatch.setattr(fr, "short_candles", lambda *a: _H(["2026-12-12 10:00", "2026-12-12 11:00"]))
    cut = pd.Timestamp("2026-12-12 11:00", tz="UTC")
    assert fr.newest_close("equity", "ZW=F", "1h", cut) == cut


def test_newest_close_is_the_older_candle_when_none_closed_at_the_cutoff(monkeypatch):
    fr._NEWEST.clear()
    # grains between sessions: the 11:00 close has no candle, so the 09:00 candle is read again and recorded at 09:00
    monkeypatch.setattr(fr, "short_candles", lambda *a: _H(["2026-12-12 08:00", "2026-12-12 09:00"]))
    cut = pd.Timestamp("2026-12-12 11:00", tz="UTC")
    assert fr.newest_close("equity", "ZW=F", "1h", cut) == pd.Timestamp("2026-12-12 09:00", tz="UTC")


def test_newest_close_falls_back_to_the_cutoff_when_candles_cannot_be_read(monkeypatch):
    fr._NEWEST.clear()
    monkeypatch.setattr(fr, "short_candles", lambda *a: {"error": "no candles"})
    cut = pd.Timestamp("2026-12-12 11:00", tz="UTC")
    assert fr.newest_close("crypto", "bitcoin", "1h", cut) == cut


def test_the_live_evaluate_carries_newest_close():
    ev = fr.default_evaluate(None)
    assert ev.newest is fr.newest_close


def test_the_forex_trend_entry_has_no_volume_line():
    for d in ("long", "short"):
        entry = ft.trend_funnel(d, "forex")["stages"][-1]
        assert "volume" not in [m["key"] for m in entry["set_body"]["standalone"]]
        assert entry["set_source"]["provided"] == f"demo:entry_{d}_1h_novol"
        assert ft.library()[entry["set_source"]["provided"]] == entry["set_body"]
        crypto = ft.trend_funnel(d, "crypto")["stages"][-1]
        assert "volume" in [m["key"] for m in crypto["set_body"]["standalone"]]


def test_the_equity_top_funnel_reads_equity_timeframes():
    for d in ("long", "short"):
        st = ft.top_funnel(d, "equity")["stages"][1]
        tfs = lambda s: [m["ref"]["timeframe"] for m in s["set_body"]["groups"][0]["snapshot"]["members"]]  # noqa
        # 18 Dec 2026: one merged WaveTrend Group for every market; shares skip its 12-hour member (no weekly: it
        # needs 18 months of history)
        assert tfs(st) == ["1D", "12h", "4h", "1h"]
        assert ft.library()[st["set_source"]["provided"]] == st["set_body"]
        assert ft.legacy_kind_of(ft.top_funnel(d, "equity")["stages"]) == "top"
        assert tfs(ft.top_funnel(d, "crypto")["stages"][1]) == ["1D", "12h", "4h", "1h"]
