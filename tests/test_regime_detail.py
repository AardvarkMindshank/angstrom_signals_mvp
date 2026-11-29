"""A trending market whose averages haven't lined up yet says which way it leans, without changing its label."""
import pandas as pd

import regime


def _frame(close, s50, s200, adx=40):
    n = 40
    return pd.DataFrame({"close": [close] * n, "sma_50": [s50] * n, "sma_200": [s200] * n, "adx": [adx] * n})


def test_down_not_yet_confirmed():
    r = regime.latest_regime(_frame(80, 100, 95))
    assert r["label"] == "trending_mixed" and r["detail"] == "down_unconfirmed"


def test_up_not_yet_confirmed_and_between():
    assert regime.latest_regime(_frame(120, 100, 105))["detail"] == "up_unconfirmed"
    assert regime.latest_regime(_frame(100, 110, 90))["detail"] == "between"
    assert "detail" not in regime.latest_regime(_frame(80, 90, 100))       # a confirmed downtrend
