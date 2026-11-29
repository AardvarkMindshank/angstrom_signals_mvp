import data_fetchers as df


def test_period_for_days_grows_with_the_request():
    assert df.period_for_days(60) == "3mo"
    assert df.period_for_days(365) == "1y"
    assert df.period_for_days(730) == "2y"
    assert df.period_for_days(1825) == "5y"
    assert df.period_for_days(3650) == "max"


def _bars(start, n, tz=None, price=100.0):
    import pandas as pd
    idx = pd.date_range(start, periods=n, freq="D", tz=tz)
    return pd.DataFrame({"open": price, "high": price, "low": price, "close": price, "volume": 1.0}, index=idx)


def test_crypto_prefers_binance_days(monkeypatch):
    import binance_data as bn
    import data_fetchers as df
    monkeypatch.setattr(bn, "pair_for", lambda *a, **k: "BTCUSDT")
    monkeypatch.setattr(bn, "klines", lambda *a, **k: _bars("2025-01-01", 700, tz="UTC", price=1.0))
    monkeypatch.setattr(df, "_history_from_yahoo", lambda *a, **k: (_ for _ in ()).throw(AssertionError("Yahoo not needed")))
    got, err = df.fetch_crypto_data("bitcoin", 600)
    assert err is None and len(got) == 700 and got.index.tz is None


def test_yahoo_missing_day_is_filled_from_binance(monkeypatch):
    import pandas as pd
    import binance_data as bn
    import data_fetchers as df
    yahoo = _bars("2024-01-01", 700, tz="UTC", price=2.0)
    yahoo = yahoo.drop(yahoo.index[-2])                       # a recent day lost
    monkeypatch.setattr(bn, "pair_for", lambda *a, **k: "NEWUSDT")
    monkeypatch.setattr(bn, "klines", lambda *a, **k: _bars(str((yahoo.index[-1] - pd.Timedelta(days=59)).date()), 60, tz="UTC", price=3.0))
    monkeypatch.setattr(df, "_history_from_yahoo", lambda *a, **k: yahoo)
    got, err = df.fetch_crypto_data("bitcoin", 700)
    days = pd.DatetimeIndex(got.index)
    assert err is None and len(pd.date_range(days[-10], days[-1], freq="D")) == 10
    assert got["close"].iloc[-1] == 3.0 and got["close"].iloc[0] == 2.0
