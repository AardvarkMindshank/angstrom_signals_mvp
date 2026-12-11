"""Bitcoin and Ether in the Markets cards are told over the last 24 hours from Binance's ticker (11 Dec 2026: the
card said -0.0% since midnight while the sector tiles below it said Bitcoin -2.1% over 24 hours)."""
import market_overview as mo


def test_crypto_cards_use_the_24h_ticker(monkeypatch):
    import binance_data
    ticks = {"BTCUSDT": {"last": 46870.0, "open": 47876.0}, "ETHUSDT": {"last": 1462.0, "open": 1500.0}}
    monkeypatch.setattr(binance_data, "day_ticker", lambda pair, get=None: ticks.get(pair))
    monkeypatch.setattr(mo, "_yahoo_closes", lambda errors=None: {"BTC-USD": [47000.0, 46860.0], "ETH-USD": [1450.0, 1449.0]})
    monkeypatch.setattr(mo, "_crypto_global", lambda: {})
    monkeypatch.setattr(mo, "_fear_greed", lambda: [])
    out = mo.fetch_overview()["items"]
    assert round(out["btc"]["change"], 2) == round((46870 / 47876 - 1) * 100, 2)
    assert out["btc"]["value"] == 46870.0 and out["btc"]["span"] == "24h"
    assert out["btc"]["spark"][-1] == 46870.0
    assert out["eth"]["span"] == "24h"


def test_no_ticker_keeps_the_daily_close(monkeypatch):
    import binance_data
    monkeypatch.setattr(binance_data, "day_ticker", lambda pair, get=None: None)
    monkeypatch.setattr(mo, "_yahoo_closes", lambda errors=None: {"BTC-USD": [100.0, 110.0]})
    monkeypatch.setattr(mo, "_crypto_global", lambda: {})
    monkeypatch.setattr(mo, "_fear_greed", lambda: [])
    out = mo.fetch_overview()["items"]
    assert round(out["btc"]["change"], 1) == 10.0 and "span" not in out["btc"]
