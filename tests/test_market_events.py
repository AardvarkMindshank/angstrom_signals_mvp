"""Crash vs bear market detection (market_events.py) on stand-in prices."""
import numpy as np
import pandas as pd

import market_events as me


def _series(path):
    idx = pd.bdate_range("2000-01-03", periods=len(path))
    return pd.Series(path, idx)


def test_fast_fall_that_recovers_is_a_crash_not_a_bear():
    up = np.linspace(100, 120, 300)
    fall = np.linspace(120, 84, 20)               # -30% in 20 days
    back = np.linspace(84, 125, 80)
    s = _series(np.r_[up, fall, back])
    cr, be = me.crashes(s), me.bears(s)
    assert len(cr) == 1 and not cr[0]["went_lower"] and cr[0]["days"] <= 25
    assert be == []


def test_slow_fall_is_a_bear_not_a_crash():
    up = np.linspace(100, 120, 300)
    slow = 120 * np.exp(np.linspace(0, np.log(0.6), 400))   # -40% over 400 days
    s = _series(np.r_[up, slow, np.linspace(72, 130, 300)])
    assert me.crashes(s) == []
    assert len(me.bears(s)) == 1


def test_crash_that_keeps_falling_is_a_trap():
    up = np.linspace(100, 120, 300)
    fall = np.linspace(120, 96, 15)                # -20% fast
    bounce = np.linspace(96, 104, 20)
    grind = np.linspace(104, 60, 200)              # then much lower, slowly
    s = _series(np.r_[up, fall, bounce, grind, np.linspace(60, 130, 300)])
    cr = me.crashes(s)
    assert cr and cr[0]["went_lower"]


def test_the_holdout_is_never_read():
    """Angus, 12 Dec 2026: nothing from 30 Oct 2024 on is read by a study or a must-pass check."""
    import pandas as pd
    import research_guard as g

    s = pd.Series(1.0, index=pd.bdate_range("2024-10-25", "2024-11-05"))
    assert g.cut(s).index.max() < g.HOLDOUT_FROM
    names = [n for n, _ in __import__("market_events").must_pass_sp500(
        pd.Series(range(1, 9000), index=pd.bdate_range("1990-01-01", periods=8999), dtype=float))]
    assert not any("2025" in n or "2026" in n for n in names)
