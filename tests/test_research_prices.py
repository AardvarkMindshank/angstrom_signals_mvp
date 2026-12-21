"""research_prices: segments joined with their ratios, hourly floor, nothing from the hold-out (Set test plan, 21 Dec 2026)."""
import pandas as pd

import research_prices as rp


def _fake(pair, interval, months):
    freq = "D" if interval == "1d" else "h"
    idx = pd.date_range("2018-01-01", "2024-11-30", freq=freq, tz="UTC")
    idx = idx[idx.strftime("%Y-%m").isin(months)]
    px = 100.0 if pair == "OLDUSDT" else 1.0
    return pd.DataFrame({"open": px, "high": px * 1.1, "low": px * 0.9, "close": px, "volume": 10.0,
                         "quote_volume": 1000.0, "trades": 5.0}, index=idx)


COIN = {"last_day": "2024-10-29", "segments": [{"from": "2018-03-01", "pair": "OLDUSDT", "ratio": 0.01},
                                               {"from": "2019-06-10", "pair": "NEWUSDT", "ratio": 1.0}]}


def test_join_and_ratio():
    d = rp.history(COIN, "1d", fetch=_fake)
    assert d.index[0] == pd.Timestamp("2018-03-01", tz="UTC")
    assert (d["close"] == 1.0).all()                          # 100 x 0.01 before the switch, 1 after
    assert d["volume"].iloc[0] == 1000.0    # base volume / ratio
    assert (d["quote_volume"] == 1000.0).all()
    assert not d.index.duplicated().any()


def test_never_past_holdout():
    d = rp.history(COIN, "1d", fetch=_fake)
    assert d.index.max() < pd.Timestamp("2024-10-30", tz="UTC")
    assert "2024-11" not in rp.months_between(pd.Timestamp("2024-09-01", tz="UTC"), pd.Timestamp("2024-12-31", tz="UTC"))


def test_hourly_floor():
    h = rp.history(COIN, "1h", fetch=_fake, start_floor=rp.HOURLY_FROM)
    assert h.index.min() == pd.Timestamp("2021-01-01", tz="UTC")


def test_empty_history_writes_nothing(tmp_path):
    empty = rp.history({"last_day": "2019-05-01", "segments": [{"from": "2018-03-01", "pair": "OLDUSDT", "ratio": 1.0}]},
                       "1h", fetch=_fake, start_floor=rp.HOURLY_FROM)
    assert empty.empty
    assert rp.write(empty, tmp_path / "x.csv.gz", "%Y") == {"rows": 0}
