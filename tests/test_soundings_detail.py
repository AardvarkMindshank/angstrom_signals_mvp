"""The chart's hover detail (soundings.move_detail) decides each close exactly as moves() does."""
import numpy as np
import pandas as pd

import soundings as so


def _frame(n=120, seed=3):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.03, n)))
    high = close * (1 + rng.uniform(0, 0.03, n))
    low = close * (1 - rng.uniform(0, 0.03, n))
    idx = pd.date_range("2022-01-01", periods=n, freq="D")
    return pd.DataFrame({"open": close, "high": high, "low": low, "close": close, "volume": 1.0}, index=idx)


def test_detail_matches_moves():
    for seed in range(5):
        f = _frame(seed=seed)
        m, d = so.moves(f), so.move_detail(f)
        known = m["rise"].notna()
        assert ((m.loc[known, "rise"] == 1) == (d.loc[known, "up_why"] == "1")).all()
        assert ((m.loc[known, "fall"] == 1) == (d.loc[known, "dn_why"] == "1")).all()
        assert (d.loc[~known, "up_why"] == "").all()
        assert d.loc[known, "up_why"].isin(["1", "s", "t"]).all()


def test_time_ran_out_reports_the_best_high():
    f = _frame(seed=1)
    d = so.move_detail(f)
    i = next(k for k, w in enumerate(d["up_why"]) if w == "t")
    window = f["high"].iloc[i + 1:i + 1 + so.WINDOW]
    assert abs(d["up_best"].iloc[i] - window.max()) < 1e-9
    assert d["up_best"].iloc[i] < f["close"].iloc[i] + so.UP_ATR * d["atr"].iloc[i]
