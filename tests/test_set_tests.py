"""The Set test harness (set_tests.py): its building blocks on made-up prices and answers."""

import numpy as np
import pandas as pd
import pytest

import set_tests as T


def _asset(n=60, start="2020-01-01", name="X", end_alive=True):
    idx = pd.date_range(start, periods=n, freq="D", tz="UTC")
    close = pd.Series(np.linspace(100, 160, n), index=idx)
    f = pd.DataFrame({"open": close.shift(1).fillna(100), "high": close * 1.01, "low": close * 0.99,
                      "close": close, "volume": 1e9}, index=idx)
    a = T.Asset(name, "crypto", f)
    if not end_alive:
        a.dead = True
    return a


def test_episodes_need_five_no_closes_and_ignore_unknown():
    idx = pd.date_range("2020-01-01", periods=14, freq="D", tz="UTC")
    s = pd.Series(list("yyunnnnnyuuuuy"), index=idx)
    eps = T.episodes(s)
    assert eps == [idx[0], idx[8]]          # the Yes after 5 No closes is fresh; Unknown days don't count as No


def test_decisions_share_one_calendar():
    a = pd.Series(["y"] * 100, index=pd.date_range("2020-01-03", periods=100, freq="D", tz="UTC"))
    b = pd.Series(["n"] * 100, index=pd.date_range("2020-01-07", periods=100, freq="D", tz="UTC"))
    da, db = [t for t, _ in T.decisions(a, 21)], [t for t, _ in T.decisions(b, 21)]
    assert set(da[1:]) & set(db)            # both assets decide on the same grid dates


def test_trade_enters_next_open_and_stays_inside_the_window():
    a = _asset()
    t = a.f.index[10]
    r, atr, exit_t = a.trade(t, 5, 1)
    expect = a.close[15] / a.open[11] - 1 - a.cost[11] - a.exit_cost[15]
    assert r == pytest.approx(expect) and exit_t == a.f.index[15]
    assert a.trade(t, 5, 1, end=a.f.index[14]) is None          # the exit would read prices after the window


def test_dead_asset_exits_at_its_last_close():
    a = _asset(n=30, end_alive=False)
    got = a.trade(a.f.index[25], 10, 1)
    assert got is not None and got[2] == a.f.index[-1]
    alive = _asset(n=30)
    alive.dead = False
    assert alive.trade(alive.f.index[25], 10, 1) is None        # only the data's own end drops a trade


def test_roll_keeps_spells_and_counts():
    rec = {"days": list("abcdef"), "k|long|1D": "yynnny"}
    out = T._roll(rec, 2)
    assert sorted(out["k|long|1D"]) == sorted(rec["k|long|1D"]) and out["days"] == rec["days"]
    assert out["k|long|1D"] == "nyyynn"


def test_bootstrap_detects_a_clear_edge_and_not_noise():
    rng = np.random.default_rng(1)
    dates = pd.date_range("2018-01-01", periods=600, freq="D", tz="UTC").to_numpy()
    edge = T.test(rng.normal(0.02, 0.05, 600), np.ones(600), dates, 7, 1.0)
    noise = T.test(rng.normal(0.0, 0.05, 600), np.ones(600), dates, 7, 1.0)
    assert edge["p"] < 0.01 and noise["p"] > 0.01
    assert edge["blocks"] >= 8


def test_tail_test_sees_smaller_losses():
    rng = np.random.default_rng(2)
    n = 4000
    t = pd.date_range("2016-01-01", periods=n, freq="D", tz="UTC").to_numpy()
    is_set = rng.random(n) < 0.3
    x = np.where(is_set, rng.normal(0, 0.03, n), rng.normal(0, 0.06, n))     # same mean, the Set's losses smaller
    got = T.tail_test(t, x, is_set, 7, 1.0)
    assert got["estimate"] > 0 and got["p"] < 0.01
    same = T.tail_test(t, rng.normal(0, 0.05, n), is_set, 7, 1.0)
    assert same["p"] > 0.01
