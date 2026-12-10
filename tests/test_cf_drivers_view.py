"""The Drivers tab's pieces worked out from prices (cf_drivers_view.py)."""
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import cf_drivers_view as dv


def _prices(days=6000, seed=1, december_down=True):
    idx = pd.date_range("2010-01-01", periods=days, freq="D")
    rng = np.random.default_rng(seed)
    r = rng.normal(0.0004, 0.01, days)
    if december_down:
        r[idx.month == 12] -= 0.004
    return pd.Series(100 * np.exp(np.cumsum(r)), index=idx)


def test_seasonality_finds_a_month_that_usually_falls():
    s = _prices()
    now = datetime(2026, 6, 15, tzinfo=timezone.utc)
    z = dv.seasonality(s[s.index < "2026-06-15"], datetime(2026, 12, 10, tzinfo=timezone.utc))
    dec = next(m for m in z["months"] if m["month"] == 12)
    assert dec["share_up"] <= 25 and z["now"]["month"] == 12 and z["reading"] <= -50
    assert dv.seasonality(s[:200], now) is None


def test_links_read_moving_together_and_opposite():
    a = _prices(400, seed=2, december_down=False)
    noise = _prices(400, seed=3, december_down=False)
    same = dv.link(a, a * 1.0 + 0.0)
    assert same["value"] > 0.99 and same["reading"] == 100 and dv.link_words(same["value"])[1] == "up"
    opposite = dv.link(a, 10000 / a)
    assert opposite["value"] < -0.9 and dv.link_words(opposite["value"])[1] == "down"
    assert abs(dv.link(a, noise)["value"]) < 0.5


def test_tides_currents_turn_into_tailwinds_and_headwinds_by_their_usual_pull():
    snap = {"currents": {"dollar": {"status": "ok", "name": "US dollar", "direction": "falling", "change_7": -0.2},
                         "long_rates": {"status": "ok", "name": "Long rates", "direction": "rising", "change_7": 0.1},
                         "fear": {"status": "ok", "name": "Fear (VIX)", "direction": "flat"}}}
    gold = {"ticker": "GC=F", "group": "metals_precious", "market": "commodity", "symbol": "XAU"}
    got = {c["key"]: c["verdict"] for c in dv.tides_cards(snap, gold)}
    assert got == {"dollar": "Tailwind", "long_rates": "Headwind", "fear": "Neutral"}
    usdjpy = {"ticker": "USDJPY=X", "group": "majors", "market": "forex", "symbol": "USD/JPY"}
    assert [k for k, _ in dv.currents_for(usdjpy)] == ["dollar", "short_rates", "fear"]


def test_summary_counts_the_leaning_drivers_and_warns_of_crowding():
    cards = {"positioning": {"percentile": 90, "tone": "up"}, "seasonality": {"tone": "up"},
             "tides": [{"tone": "up"}, {"tone": "down"}, {"tone": "up"}]}
    s = dv.summary({"name": "Gold"}, cards)
    assert s.startswith("3 of 5 drivers lean up for Gold.") and "heavily long" in s


def test_the_tab_for_gold_and_a_currency_pair(monkeypatch):
    import tides

    f = {"assets": {"GC=F": {"positioning": {"reading": 76, "percentile": 88, "net": 1, "long_pct": 78, "weeks": [], "as_of": "2026-12-08"}},
                    "USDJPY=X": {"rates": {"reading": -42, "gap": 3.0, "base": "USD", "quote": "JPY"}}}}
    monkeypatch.setattr(dv, "_file", lambda db: f)
    monkeypatch.setattr(dv, "_closes", lambda kind, aid: _prices(6000, seed=len(aid)))
    monkeypatch.setattr(tides, "latest", lambda db: None)
    now = datetime(2026, 12, 10, 2, tzinfo=timezone.utc)
    gold = dv.drivers(None, "GC=F", now=now)
    assert gold["available"] and set(gold["cards"]) == {"positioning", "seasonality", "links"}
    assert gold["cards"]["positioning"]["verdict"] == "Crowded long" and "heavily long" in gold["summary"]
    assert set(gold["cards"]["links"]) == {"bitcoin", "sp500", "dollar"}
    fx = dv.drivers(None, "USDJPY=X", now=now)
    assert set(fx["cards"]) == {"rates", "links"} and fx["cards"]["rates"]["verdict"] == "Narrowing"
    assert dv.drivers(None, "AAPL", now=now) == {"available": False}
