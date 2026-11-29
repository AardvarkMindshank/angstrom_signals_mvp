"""The currents' small charts show the same 30 days as the change beside them, with enough precision for a small ratio."""
import numpy as np
import pandas as pd

import tides


def test_spark_is_the_change_window_and_keeps_small_ratios():
    idx = pd.bdate_range("2021-01-01", periods=1400)
    s = pd.Series(0.0012 + 0.0002 * np.sin(np.arange(1400) / 9), index=idx)
    c = tides.read_current("copper_gold", s)
    assert len(c["spark"]) == 22
    assert c["spark"][0] == float(f"{s.iloc[-22]:.6g}") and c["spark"][-1] == float(f"{s.iloc[-1]:.6g}")
    assert len(set(c["spark"])) > 10                      # not flattened into two or three steps
    first, last = c["spark"][0], c["spark"][-1]
    assert abs((last / first - 1) * 100 - c["change_30"]) < 0.01
