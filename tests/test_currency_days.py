"""💱 A currency's daily close is that day's, not the evening before's (27 Dec 2026, fixes register V8)."""
import numpy as np
import pandas as pd
import pytest

import data_fetchers as df


def hourly_market(days, seed=1):
    """A made-up pair, every hour, and Yahoo's daily rows made from it the way Yahoo makes them."""
    rng = np.random.default_rng(seed)
    index = pd.date_range("2026-06-01", periods=24 * days, freq="h", tz="Europe/London")
    index = index[index.dayofweek < 5]
    return pd.Series(1.1 * np.exp(np.cumsum(rng.normal(0, 0.0012, len(index)))), index=index)


def yahoo_rows(h, late=True):
    day = h.index.normalize()
    first, last = h.groupby(day).first(), h.groupby(day).last()
    return pd.DataFrame({"Open": first, "High": h.groupby(day).max(), "Low": h.groupby(day).min(),
                         "Close": first if late else last, "Adj Close": first, "Volume": 0})


def quote(h, at=None):
    return {"regularMarketTime": int((at or h.index[-1]).timestamp()), "regularMarketPrice": float(h.iloc[-1])}


def test_each_day_gets_its_own_close():
    h = hourly_market(120)
    raw = yahoo_rows(h)
    got = df.fill_late_session("EURUSD=X", raw, quote(h))
    true = h.groupby(h.index.normalize()).last()
    assert (raw["Close"] / true - 1).abs().median() > 0.002                          # as Yahoo gives it: a day out
    midweek = got.index.dayofweek < 4
    assert (got["Close"] / true - 1).abs()[midweek].median() < 0.0015                # within an hour's move
    assert got["Close"].iloc[-1] == pytest.approx(true.iloc[-1])                     # the newest day: Yahoo's quote
    assert (got["Close"] <= got["High"]).all() and (got["Close"] >= got["Low"]).all()
    assert list(got["Open"]) == list(raw["Open"]) and len(got) == len(raw)


def test_rows_that_are_right_are_left_alone():
    """Before about 2010, and if Yahoo corrects it one day."""
    h = hourly_market(120)
    right = yahoo_rows(h, late=False)
    pd.testing.assert_series_equal(df.fill_late_session("EURUSD=X", right, quote(h))["Close"], right["Close"])
    half = pd.concat([right.iloc[:45], yahoo_rows(h).iloc[45:]])
    got = df.fill_late_session("EURUSD=X", half, quote(h))
    assert (got["Close"].iloc[:20] == right["Close"].iloc[:20]).all() and (got["Close"].iloc[-20:-1] != half["Close"].iloc[-20:-1]).any()


def test_weekend_rows_give_fridays_close_and_go():
    h = hourly_market(26)                                                           # ends on Friday 26 June
    raw = yahoo_rows(h)
    sunday = raw.index[-1] + pd.Timedelta(days=2)
    raw.loc[sunday] = [1.2345, 1.2345, 1.2345, 1.2345, 1.2345, 0]
    raw.loc[raw.index[-2], ["High", "Low"]] = [1.3, 1.0]
    got = df.fill_late_session("USDCAD=X", raw, {})
    assert got.index[-1].dayofweek == 4 and got["Close"].iloc[-1] == 1.2345


def test_a_day_still_trading_shows_the_live_price():
    h = hourly_market(24)
    raw = yahoo_rows(h)
    got = df.fill_late_session("USDJPY=X", raw, {**quote(h), "regularMarketPrice": float(raw["High"].iloc[-1]) * 1.001})
    assert got["Close"].iloc[-1] == got["High"].iloc[-1] > raw["High"].iloc[-1]


def test_a_day_with_no_known_close_is_left_out_not_shown_wrong(capsys):
    h = hourly_market(24)
    raw = yahoo_rows(h)
    assert len(df.fill_late_session("USDJPY=X", raw, {})) == len(raw) - 1
    assert "left out" in capsys.readouterr().out


def test_the_dollar_index_and_futures_are_not_touched():
    h = hourly_market(60)
    raw = yahoo_rows(h)
    for name in ("GC=F", "BTC-USD"):
        pd.testing.assert_frame_equal(df.fill_late_session(name, raw, quote(h)), raw)
    raw.index = raw.index.tz_convert("America/New_York").normalize()
    assert (df.fill_late_session("DX-Y.NYB", raw, quote(h))["Close"].reindex(raw.index) == raw["Close"]).all()


def test_charts_and_stored_prices_both_use_it(monkeypatch):
    import chart_data

    h = hourly_market(120)
    raw, meta = yahoo_rows(h), quote(h)
    ticker = type("T", (), {"history": lambda self, **k: raw.copy(), "history_metadata": meta})()
    monkeypatch.setattr(df, "_yahoo", lambda: type("Y", (), {"Ticker": staticmethod(lambda s: ticker)}))
    chart, _m = chart_data._yahoo_fetch("EURUSD=X", "1d", None, "1y")
    stored = df._history_from_yahoo("EURUSD=X", "1y")
    want = df.currency_days("EURUSD=X", raw, meta)["Close"]
    assert list(chart["close"]) == list(stored["close"]) == list(want)


def test_the_yuans_one_price_days_are_put_right_too():
    h = hourly_market(120)
    raw = yahoo_rows(h)
    for c in ("High", "Low", "Close"):
        raw[c] = raw["Open"]
    got = df.fill_late_session("USDCNY=X", raw, quote(h))
    assert list(got["Close"].iloc[:-1]) == list(raw["Open"].iloc[1:])
    assert (got["High"] >= got[["Open", "Close"]].max(axis=1)).all() and (got["Low"] <= got[["Open", "Close"]].min(axis=1)).all()
