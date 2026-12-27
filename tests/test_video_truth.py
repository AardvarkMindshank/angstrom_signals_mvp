"""27 Dec 2026 (Angus: "stormy again despite all cryptos up"): the daily video told coins' last full day as their last 24
hours, since 11 Dec, and a wrong market-cap change was scored as news (fixes register V1, V2)."""
import json
from datetime import datetime, timezone

import pandas as pd

import admin_watch
import binance_data as bn
import briefing
import freshness
import market_gauges as mg


def _no_coin_list(monkeypatch):
    monkeypatch.setattr(bn, "KNOWN_PAIRS", {})                    # as in the video's job: the coin list is never loaded
    monkeypatch.setattr(bn, "trading_pairs", lambda *a, **k: {b: b + "USDT" for b in ("BTC", "ETH", "SOL", "XRP", "BNB")})


def test_every_video_coin_finds_its_24_hours_without_the_coin_list(monkeypatch):
    _no_coin_list(monkeypatch)
    at = pd.Timestamp("2026-12-26 21:40", tz="UTC")
    monkeypatch.setattr(bn, "day_ticker", lambda pair, get=None: {"last": 100.1, "open": 100.0, "at": at} if pair else None)
    for coin in briefing.TOP_COINS:
        assert briefing._day_ticker(coin), coin
    candles = pd.DataFrame({"close": [90.0] * 8 + [98.7, 100.0], "forming": False},
                           index=pd.date_range(end="2026-12-25", periods=10, tz="UTC"))
    m = briefing._candle_moves("crypto", "bitcoin", lambda *a: {"candles": candles})
    assert m["change_1d"] == 0.1 and m["as_of"]                   # not Friday's +1.3%


def test_a_day_old_move_is_never_called_the_last_24_hours():
    now = datetime(2026, 12, 26, 21, 40, tzinfo=timezone.utc)
    coin = {"name": "Bitcoin", "change_1d": 1.41, "one_day_change_covers": briefing.one_day_covers("crypto", "2026-12-25", now)}
    assert briefing.move_span(coin) == "over the last full day"
    assert freshness.day_old_coins({"cryptos": [coin]}) == ["Bitcoin: the last full day is told, not the last 24 hours"]
    assert freshness.day_old_coins({"cryptos": [{**coin, "as_of": "2026-12-26T21:40:00+00:00"}]}) == []


SHARES = {"btc": 55.3, "eth": 10.6, "bnb": 3.6, "sol": 2.0, "xrp": 2.7, "usdt": 10.0, "usdc": 4.0}


def test_a_market_cap_change_the_big_coins_dont_bear_out_is_left_out():
    calm = {"bitcoin": 0.09, "ethereum": 0.4, "binancecoin": 0.47, "solana": -0.98, "ripple": -0.75}.get
    said = lambda x: {"market_cap_change_percentage_24h_usd": x, "market_cap_percentage": SHARES}      # noqa: E731
    assert mg.market_cap_change(said(-4.6), calm) is None
    assert mg.market_cap_change(said(-0.3), calm) == -0.3
    assert mg.market_cap_change(said(-6.0), lambda c: -7.0) == -6.0                 # a real fall is kept
    assert mg.market_cap_change(said(-0.3), lambda c: None) is None                 # can't be checked
    assert mg.market_cap_change({}, calm) is None


class _DB:
    def __init__(self, meta):
        self.meta, self.storage = meta, self

    def from_(self, _):
        return self

    def download(self, _):
        return json.dumps(self.meta).encode()


def test_the_daily_check_holds_the_video_against_the_market():
    now = datetime(2026, 12, 27, 6, 0, tzinfo=timezone.utc)
    def line(told, first=100.0, last=100.1):
        return admin_watch.video_line(_DB({"2026-12-27": {"made_at": "2026-12-26T22:00:00+00:00", "crypto_24h": told}}), now,
                                      lambda name, at: (first, last))
    at = "2026-12-26T21:40:00+00:00"
    assert line({"Bitcoin": [0.1, at]}).startswith("DAILY VIDEO: ok")
    assert "PROBLEM, Bitcoin told +1.4%, was +0.1%" in line({"Bitcoin": [1.41, at]})
    assert "not the last 24 hours" in line({"Bitcoin": [1.41, None]})
    assert "PROBLEM" in line({})
