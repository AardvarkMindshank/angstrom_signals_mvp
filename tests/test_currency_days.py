"""💱 A currency's daily close is that day's, not the evening before's (27 Dec 2026, fixes register V8)."""
import numpy as np
import pandas as pd
import pytest

import data_fetchers as df


@pytest.fixture(autouse=True)
def nothing_saved(monkeypatch):
    import currency_closes

    monkeypatch.setattr(currency_closes, "real_fridays", currency_closes.fridays, raising=False)
    monkeypatch.setattr(currency_closes, "fridays", lambda symbol: {})
    monkeypatch.setattr(currency_closes, "day_end", lambda symbol, day, zone: None)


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


def test_a_later_days_quote_is_never_an_earlier_days_close(monkeypatch):
    """The next day's row blank while its price moves: Tuesday must not become Wednesday's live price (code review)."""
    import currency_closes

    h = hourly_market(24)                                                          # ends Wednesday 24 June
    raw = yahoo_rows(h)
    raw.iloc[-1, :4] = float("nan")
    tuesday = raw.index[-2]
    end = float(h[h.index.normalize() == tuesday].iloc[-1])
    live = {**quote(h), "regularMarketPrice": 9.9}
    monkeypatch.setattr(currency_closes, "day_end", lambda s, day, zone: end if day == tuesday.date() else None)
    got = df.fill_late_session("EURUSD=X", raw, live)
    assert got.index[-1] == tuesday and got["Close"].iloc[-1] == end
    monkeypatch.setattr(currency_closes, "day_end", lambda *a: None)
    assert df.fill_late_session("EURUSD=X", raw, live).index[-1] < tuesday          # unknown: left out, never 9.9


def test_a_saved_friday_close_stays_when_monday_opens(monkeypatch):
    import currency_closes

    h = hourly_market(30)
    raw = yahoo_rows(h)
    friday = [d for d in raw.index if d.dayofweek == 4][-1]
    monkeypatch.setattr(currency_closes, "fridays", lambda s: {friday.date().isoformat(): 1.0987})
    assert df.fill_late_session("EURUSD=X", raw, quote(h))["Close"][friday] == 1.0987
    assert df.fill_late_session("EURUSD=X", raw[raw.index <= friday], {})["Close"].iloc[-1] == 1.0987     # the weekend: the same


def test_fridays_are_saved_once_and_only_when_over():
    import currency_closes as cc

    ix = pd.to_datetime(["2026-12-18 20:00", "2026-12-18 21:00", "2026-12-18 22:00", "2026-12-21 21:00"], utc=True)
    bars = pd.DataFrame({"Close": [1.0, 2.0, 3.0, 4.0]}, index=ix)
    assert cc.fridays_of(bars, pd.Timestamp("2026-12-19", tz="UTC")) == {"2026-12-18": 2.0}       # 17:00 New York, not after
    assert cc.fridays_of(bars, pd.Timestamp("2026-12-18 21:30", tz="UTC")) == {}

    class Store:
        data = None
        def get_bucket(self, b): return type("B", (), {"public": False})()
        def from_(self, b): return self
        def download(self, p):
            if self.data is None:
                raise RuntimeError("Object not found")
            return self.data
        def upload(self, p, data, o): self.data = data
    db = type("D", (), {"storage": Store()})()
    now = pd.Timestamp("2026-12-19", tz="UTC").to_pydatetime()
    assert cc.save(db, now, lambda t, period: bars)["missed"] == []
    changed = bars.assign(Close=[9.0] * 4)
    cc.save(db, now, lambda t, period: changed)
    import json
    assert json.loads(db.storage.data)["closes"]["EURUSD=X"] == {"2026-12-18": 2.0}                # the first saved stays


def test_the_daily_check_catches_closes_on_the_wrong_day():
    import currency_closes as cc

    rng = np.random.default_rng(3)
    days = [d.date().isoformat() for d in pd.bdate_range("2026-09-01", periods=70)]
    true = dict(zip(days, 1.1 * np.exp(np.cumsum(rng.normal(0, 0.004, 70)))))
    fed = lambda series, start: [(d, v * (1 + rng.normal(0, 0.0008))) for d, v in true.items()]     # noqa: E731
    late = dict(zip(days[1:], list(true.values())))
    assert all(cc.check(lambda t: true, "", fed).values()) and not any(cc.check(lambda t: late, "", fed).values())


def test_no_alert_fires_from_an_older_candle():
    """A weekend row had been checked; without it Friday looked like a new day (code review)."""
    import price_alerts as pa

    alert = {"symbol": "EUR/USD", "kind": "level", "level": 1.18, "direction": "up", "bar_day": "2026-12-27", "bar_high": 1.179, "bar_low": 1.17}
    bar = {"day": "2026-12-25", "open": 1.17, "high": 1.185, "low": 1.17, "close": 1.179, "prev_close": 1.17, "atr": 0.01}
    assert pa.evaluate(alert, bar, False) == ({}, None)


def test_old_currency_readings_are_worked_out_again_and_shares_are_not():
    import price_basis as pb

    before, after = "2026-12-27T07:00:00+00:00", (pb.CURRENCY_SINCE + pd.Timedelta(minutes=1)).isoformat()
    assert pb.old("Stock|EURUSD=X", before) and pb.old("equity:USDJPY=X", before) and not pb.old("Stock|EURUSD=X", after)
    assert not pb.old("Stock|AAPL", before) and not pb.old("Stock|GC=F", pb.COMMODITY_SINCE.isoformat()) and not pb.old("Stock|DX-Y.NYB", before)


def test_a_visit_saved_on_late_closes_raises_no_crossing():
    from service import snapshot as sn

    row = {"type": "Stock", "key": "EURUSD=X", "symbol": "EUR/USD", "trend": 60.0, "trend_parts": {}}
    base = sn.visit_snapshot([row])
    assert base["Stock:EURUSD=X"]["basis"] == "own-day"
    old = {"Stock:EURUSD=X": {**base["Stock:EURUSD=X"], "trend": -60.0}}
    old["Stock:EURUSD=X"].pop("basis")
    assert sn.what_changed([row], old, {})["crossings"] == [] and sn.what_changed([row], old, {})["moves"] == []


def test_charts_loading_at_the_same_moment_all_get_the_saved_fridays(monkeypatch):
    import time
    from concurrent.futures import ThreadPoolExecutor

    import requests

    import currency_closes as cc

    asked = []

    def slow(url, **k):
        asked.append(url)
        time.sleep(0.2)
        return type("R", (), {"raise_for_status": lambda self: None, "json": lambda self: {"closes": {"EURUSD=X": {"2026-12-18": 1.07}}}})()
    monkeypatch.setattr(requests, "get", slow)
    monkeypatch.setattr(cc, "_HELD", {"at": 0.0, "closes": {}})
    monkeypatch.setenv("SUPABASE_URL", "https://x.test")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test")
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(cc.real_fridays, ["EURUSD=X"] * 4))
    assert got == [{"2026-12-18": 1.07}] * 4 and len(asked) == 1
