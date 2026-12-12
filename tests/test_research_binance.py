"""research_binance (12 Dec 2026): the frozen Binance set never holds a hold-out candle."""

import pandas as pd

import research_binance as rb


def _fake(rows_from):
    def get(path, params):
        assert params["endTime"] == rb.END_MS                       # every request is capped before the hold-out
        start = params["startTime"]
        step = 86_400_000
        out = []
        t = start
        while t <= params["endTime"] and len(out) < 1000:
            out.append([t, "1", "2", "0.5", "1.5", "10", t + step - 1, "15"])
            t += step
        return out
    return get


def test_klines_stop_before_the_holdout():
    frame = rb.klines_until_holdout("BTCUSDT", "1D", get=_fake(None))
    assert frame.index.max() == pd.Timestamp("2024-10-29", tz="UTC")
    assert frame.index.min() == rb.START


def test_the_reader_drops_holdout_rows(tmp_path):
    m = rb.fetch_frozen({"bitcoin": "BTCUSDT"}, tmp_path, log=lambda *_: None, get=_fake(None))
    assert m["coins"] == {"bitcoin": "BTCUSDT"}
    c = rb.FrozenBinanceCandles(tmp_path)
    h = c("crypto", "bitcoin", "1D")
    assert h.raw.index.max() < pd.Timestamp("2024-10-30", tz="UTC")
    assert c("equity", "AAPL", "1D")["error"]
