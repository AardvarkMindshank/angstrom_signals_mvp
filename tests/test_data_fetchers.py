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
    monkeypatch.setattr(bn, "checked_pair", lambda *a, **k: "NEWUSDT")
    monkeypatch.setattr(bn, "klines", lambda *a, **k: _bars(str((yahoo.index[-1] - pd.Timedelta(days=59)).date()), 60, tz="UTC", price=2.1))
    monkeypatch.setattr(df, "_history_from_yahoo", lambda *a, **k: yahoo)
    got, err = df.fetch_crypto_data("bitcoin", 700)
    days = pd.DatetimeIndex(got.index)
    assert err is None and len(pd.date_range(days[-10], days[-1], freq="D")) == 10
    assert got["close"].iloc[-1] == 2.1 and got["close"].iloc[0] == 2.0


class _Resp:
    def __init__(self, data):
        self.status_code, self._data = 200, data

    def json(self):
        return self._data


def test_a_day_no_exchange_has_is_filled_from_coingecko(monkeypatch):
    import pandas as pd
    import binance_data as bn
    import data_fetchers as df
    now = pd.Timestamp("2026-11-29 04:00", tz="UTC")
    yahoo = _bars("2025-01-01", 697, tz="UTC", price=2.0)     # through 28 Nov 2026, in UTC as Yahoo gives it
    lost = pd.Timestamp("2026-11-28")
    yahoo = yahoo.drop(lost.tz_localize("UTC"))
    monkeypatch.setattr(bn, "pair_for", lambda *a, **k: None)  # not on Binance
    monkeypatch.setattr(df, "_history_from_yahoo", lambda *a, **k: yahoo)
    ms = lambda t: int(pd.Timestamp(t).value // 1_000_000)
    candles = [[ms(lost + pd.Timedelta(hours=4 * i)), 10 + i, 20 + i, 5, 11 + i] for i in range(1, 7)]  # stamped at close
    candles += [[ms("2026-11-27 04:00"), 99, 99, 99, 99]]     # an incomplete day, and a day already held: both unused
    vols = [[ms("2026-11-29 00:00"), 1234.0]]

    def get(url, **k):
        return _Resp(candles if url.endswith("/ohlc") else {"total_volumes": vols})

    monkeypatch.setattr(df.requests, "get", get)
    monkeypatch.setattr(df, "_coingecko_symbol", lambda *a: "XMR")
    monkeypatch.setattr(pd.Timestamp, "now", classmethod(lambda cls, tz=None: now))
    got, err = df.fetch_crypto_data("monero", 700)
    assert err is None
    row = got.loc[lost]
    assert (row["open"], row["high"], row["low"], row["close"], row["volume"]) == (11, 26, 5, 17, 1234.0)
    assert got.loc[pd.Timestamp("2026-11-27"), "close"] == 2.0           # a held day is never changed
    assert got.index.is_monotonic_increasing and len(got) == 697


def test_nothing_fetched_when_no_day_is_missing(monkeypatch):
    import pandas as pd
    import data_fetchers as df
    full = _bars("2026-10-01", 59)                            # through 28 Nov
    monkeypatch.setattr(df.requests, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("not needed")))
    out = df._fill_from_coingecko(full, "monero", pd.Timestamp("2026-11-29 04:00", tz="UTC"))
    assert out is full


def test_a_failing_filler_never_breaks_a_fetch(monkeypatch):
    import binance_data as bn
    import data_fetchers as df
    import pandas as pd
    yahoo = _bars(str((pd.Timestamp.now() - pd.Timedelta(days=599)).date()), 600, tz="UTC").iloc[:-3]
    monkeypatch.setattr(bn, "pair_for", lambda *a, **k: None)
    monkeypatch.setattr(df, "_history_from_yahoo", lambda *a, **k: yahoo)
    monkeypatch.setattr(df, "_coingecko_symbol", lambda *a: "XMR")
    monkeypatch.setattr(df, "_fill_from_coingecko", lambda *a, **k: 1 / 0)
    got, err = df.fetch_crypto_data("monero", 600)
    assert err is None and len(got) == len(yahoo)


def test_an_old_history_is_not_patched_with_recent_days(monkeypatch):
    import pandas as pd
    import data_fetchers as df
    old = _bars("2024-01-01", 300)                            # ends in October 2024
    monkeypatch.setattr(df.requests, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("not needed")))
    assert df._missing_recent_days(old, pd.Timestamp("2026-11-29 04:00", tz="UTC")) == []


class _LogoResp:
    def __init__(self, status=200, body=None, kind="image/png", content=b"x" * 2000):
        self.status_code, self._body, self.headers, self.content = status, body, {"content-type": kind}, content

    def json(self):
        return self._body


def test_stock_logo_falls_back_to_parqet_for_european_shares(monkeypatch):
    import data_fetchers as df
    df._LOGO_MISS.clear()
    asked = []

    def get(url, **kw):
        asked.append(url)
        if "finnhub" in url:
            return _LogoResp(body={})                      # the free plan knows no European share
        return _LogoResp()
    monkeypatch.setattr(df, "finnhub_api_key", lambda: "k")
    monkeypatch.setattr(df.requests, "get", get)
    assert df.stock_logo_url("sie.de") == "https://assets.parqet.com/logos/symbol/SIE.DE?format=png"
    assert any("parqet" in u for u in asked)


def test_stock_logo_keeps_finnhub_and_rejects_non_pictures(monkeypatch):
    import data_fetchers as df
    df._LOGO_MISS.clear()
    monkeypatch.setattr(df, "finnhub_api_key", lambda: "k")
    monkeypatch.setattr(df.requests, "get", lambda url, **kw: _LogoResp(body={"logo": "https://static.finnhub.io/a.png"}))
    assert df.stock_logo_url("AAPL") == "https://static.finnhub.io/a.png"
    monkeypatch.setattr(df.requests, "get", lambda url, **kw: _LogoResp(body={}) if "finnhub" in url else _LogoResp(404, kind="text/html"))
    assert df.stock_logo_url("ZZZZ.XX") == ""
    assert "ZZZZ.XX" in df._LOGO_MISS
    df._LOGO_MISS.clear()


def test_a_coingecko_refusal_leaves_a_listed_coin_priced_and_never_trusts_a_label(monkeypatch):
    # 11 Dec 2026: CoinGecko's 429 left Stacks and Midnight unpriced on every pass. The coin list now supplies the pair it
    # matched by price, for a coin it left out as too new or thin as well. A label alone is not believed (W9, 25 Dec 2026).
    import binance_data as bn
    import crypto_universe as cu
    import data_fetchers as df
    monkeypatch.setattr(bn, "coingecko_coin", lambda coin_id: None)
    monkeypatch.setattr(df, "_coingecko_ohlc", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("429")))
    monkeypatch.setattr(df, "_history_from_yahoo", lambda *a, **k: _bars("2025-01-01", 700, tz="UTC", price=1.0))
    monkeypatch.setattr(bn, "KNOWN_PAIRS", {})
    monkeypatch.setattr(bn, "_VERDICTS", {})
    monkeypatch.setattr(bn, "trading_pairs", lambda *a: {"STX": "STXUSDT"})
    monkeypatch.setattr(bn, "last_price", lambda pair: 1.0)
    asked = []
    monkeypatch.setattr(bn, "klines", lambda pair, *a, **k: asked.append(pair) or _bars("2025-01-01", 700, tz="UTC", price=1.0))
    monkeypatch.setattr(bn, "day_ticker", lambda pair: None)
    got, err = df.fetch_crypto_data("blockstack-test", 600, "STX")
    assert err and got.empty and not asked
    cu.register([{"coin_id": "blockstack-test", "symbol": "STX", "included": False, "pair": "STXUSDT", "reason": "thin"}])
    got, err = df.fetch_crypto_data("blockstack-test", 600, "STX")
    assert err is None and len(got) == 700 and asked == ["STXUSDT"]


def test_yahoo_history_of_another_coin_with_the_same_symbol_is_not_used(monkeypatch):
    # 12 Dec 2026: OpenEden (EDEN) has been on Binance since Sept 2025 only, so a 500-day history fell back to Yahoo's
    # EDEN-USD, which is Eden Network (about $0.001, against OpenEden's $0.10), and that was stored as OpenEden's prices.
    import binance_data as bn
    import data_fetchers as df
    monkeypatch.setattr(df, "_coingecko_symbol", lambda coin_id: "EDEN")
    monkeypatch.setattr(df, "_coingecko_ohlc", lambda *a, **k: (_ for _ in ()).throw(AssertionError("not needed")))
    monkeypatch.setattr(df, "_fill_from_coingecko", lambda frame, *a, **k: frame)
    monkeypatch.setattr(bn, "checked_pair", lambda *a, **k: "EDENUSDT")
    monkeypatch.setattr(bn, "klines", lambda *a, **k: _bars("2025-09-30", 439, tz="UTC", price=0.1))
    monkeypatch.setattr(bn, "day_ticker", lambda pair: None)
    monkeypatch.setattr(df, "_history_from_yahoo", lambda *a, **k: _bars("2024-12-13", 731, tz="UTC", price=0.0013))
    got, err = df.fetch_crypto_data("openeden-test", 500, "EDEN")
    assert err is None and len(got) == 439 and (got["close"] == 0.1).all()


def test_yahoo_that_agrees_with_binance_still_gives_the_longer_history(monkeypatch):
    import binance_data as bn
    import data_fetchers as df
    monkeypatch.setattr(df, "_coingecko_symbol", lambda coin_id: "NEW")
    monkeypatch.setattr(df, "_fill_from_coingecko", lambda frame, *a, **k: frame)
    monkeypatch.setattr(bn, "checked_pair", lambda *a, **k: "NEWUSDT")
    monkeypatch.setattr(bn, "klines", lambda *a, **k: _bars("2025-09-30", 439, tz="UTC", price=0.1))
    monkeypatch.setattr(bn, "day_ticker", lambda pair: None)
    monkeypatch.setattr(df, "_history_from_yahoo", lambda *a, **k: _bars("2024-12-13", 731, tz="UTC", price=0.104))
    got, err = df.fetch_crypto_data("newcoin-test", 500, "NEW")
    assert err is None and len(got) == 731


def test_same_coin_check():
    import pandas as pd
    assert df._same_coin(_bars("2025-01-01", 30, tz="UTC", price=1.05), _bars("2025-01-10", 30, tz="UTC", price=1.0))
    assert not df._same_coin(_bars("2025-01-01", 30, tz="UTC", price=0.001), _bars("2025-01-10", 30, tz="UTC", price=0.1))
    assert df._same_coin(_bars("2025-01-01", 30, price=0.001), None)                       # nothing to compare
    assert not df._same_coin(_bars("2025-01-01", 5, price=0.001), _bars("2025-03-01", 5, price=0.1))   # no shared day


def test_a_dead_coins_history_is_not_taken_for_a_new_one(monkeypatch):
    """25 Dec 2026: Yahoo's ticker belonged to a coin that ended in 2024; with no shared day it was believed."""
    import binance_data as bn
    import pandas as pd
    import data_fetchers as df
    monkeypatch.setattr(df, "_coingecko_symbol", lambda coin_id: "NEW")
    monkeypatch.setattr(df, "_coingecko_ohlc", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("none")))
    monkeypatch.setattr(df, "_fill_from_coingecko", lambda frame, *a, **k: frame)
    monkeypatch.setattr(bn, "day_ticker", lambda pair: None)
    today = pd.Timestamp.now().normalize()
    monkeypatch.setattr(bn, "klines", lambda *a, **k: _bars(str((today - pd.Timedelta(days=39)).date()), 40, tz="UTC", price=0.1))
    monkeypatch.setattr(df, "_history_from_yahoo", lambda *a, **k: _bars("2022-11-01", 500, tz="UTC", price=0.1))
    monkeypatch.setattr(bn, "checked_pair", lambda *a, **k: "NEWUSDT")
    got, err = df.fetch_crypto_data("newcoin-test", 500, "NEW")
    assert err is None and len(got) == 40
    monkeypatch.setattr(bn, "checked_pair", lambda *a, **k: None)
    monkeypatch.setattr(bn, "same_coin", lambda *a: True)
    got, err = df.fetch_crypto_data("newcoin-test", 500, "NEW")
    assert got.empty and err
