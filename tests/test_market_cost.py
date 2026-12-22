"""market_cost and spread_history (Set tests; quant review 21 Dec 2026): point in time, floors, capped scaling."""
import numpy as np
import pandas as pd
import pytest

import market_cost as mc
import spread_history as sph


def _frame(days=120, spike_day=None):
    idx = pd.date_range("2019-01-01", periods=days, freq="D", tz="UTC")
    f = pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "volume": 1e6}, index=idx)
    if spike_day is not None:
        f.iloc[spike_day, f.columns.get_loc("high")] = 150.0
    return f


def test_previous_month_only_and_missing_month():
    s = pd.Series(range(90), index=pd.date_range("2019-01-01", periods=90, freq="D", tz="UTC"), dtype=float)
    prev = mc.previous_month(s, "median")
    assert np.isnan(prev.iloc[0])                                  # January has no previous month
    assert prev.loc["2019-02-10"] == s.loc["2019-01-01":"2019-01-31"].median()
    gap = s.drop(s.loc["2019-02-01":"2019-02-28"].index)          # February missing: March gets NaN, not January
    assert np.isnan(mc.previous_month(gap, "median").loc["2019-03-05"])


def test_floors_and_scaling_cap():
    f = _frame(120, spike_day=70)
    c = mc.daily_cost(f, "SOL", "crypto")
    assert c.min() >= mc.FLOOR_COIN - 1e-12
    day_after = f.index[71]
    assert c.loc[day_after] == pytest.approx(mc.FLOOR_COIN * mc.SCALE_CAP)   # spike capped at 5x, next day only
    assert c.loc[f.index[70]] == pytest.approx(mc.FLOOR_COIN)                 # the spike day itself doesn't see itself
    assert mc.daily_cost(f, "AAPL", "shares").min() == pytest.approx(mc.FLOOR_SHARES)


def test_day_spread():
    t0 = 1_550_000_000_000
    rows = []
    for m in range(40):
        rows.append([1, 100.1, 1.0, 0, 0, t0 + m * 60_000, False])      # buyer-initiated at the ask
        rows.append([2, 99.9, 1.0, 0, 0, t0 + m * 60_000 + 1, True])    # seller-initiated at the bid
    raw = pd.DataFrame(rows, columns=["id", "price", "qty", "first", "last", "time", "buyer_maker"])
    r = sph.day_spread(raw)
    assert r["half_spread"] == pytest.approx(0.001)
    assert r["minutes"] == 40


def test_frozen_fit_values():
    """The quant's frozen numbers (22 Dec 2026): 1.25 x fit, floors 0.01% / 0.02%, missing volume as $250k."""
    idx = pd.date_range("2019-01-01", periods=70, freq="D", tz="UTC")
    for usd, want in ((300_000, 0.00064), (1e6, 0.00053), (1e7, 0.00031), (1e9, 0.0002)):
        f = pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": usd}, index=idx)
        assert mc.half_spread(f, "SOL", "crypto").iloc[-1] == pytest.approx(want, abs=0.00002)
    f = pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1e9}, index=idx)
    assert mc.half_spread(f, "BTC", "crypto").iloc[-1] == pytest.approx(0.0001, abs=1e-9)        # BTC floor
    assert mc.half_spread(f, "SOL", "crypto").iloc[0] == pytest.approx(1.25 * (0.001474 - 0.000175 * 5.39794), abs=2e-6)
