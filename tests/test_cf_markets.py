"""Commodities and Forex (9 Dec 2026): the 32-asset list, their own watchlist split, and plain-name news searches."""
import json
from pathlib import Path

import cf_markets
import sentiment
from service import signals as sig


def test_the_list():
    a = cf_markets.assets()
    assert len(a) == 32 and len(cf_markets.listed("commodity")) == 16 and len(cf_markets.listed("forex")) == 16
    assert cf_markets.market_of("gc=f") == "commodity" and cf_markets.market_of("EURUSD=X") == "forex"
    assert cf_markets.market_of("AAPL") == "equity"
    raw = json.loads((Path(cf_markets.ROOT) / "web/src/data/cf_assets.json").read_text())
    assert all(x["icon"] and x["group"] for x in raw["assets"])


def test_each_market_takes_its_own_from_the_stock_watchlist():
    p = {"crypto": {"bitcoin": "Bitcoin (BTC)"}, "stock": {"AAPL": "Apple", "GC=F": "Gold", "EURUSD=X": "EUR/USD"}}
    assert sig.own_for(p, "equity") == {"AAPL": "Apple"}
    assert sig.own_for(p, "commodity") == {"GC=F": "Gold"}
    assert sig.own_for(p, "forex") == {"EURUSD=X": "EUR/USD"}
    assert sig.own_for(p, "crypto") == {"bitcoin": "Bitcoin (BTC)"}
    assert set(sig.KEYS) == {"crypto", "equity", "commodity", "forex"}


def test_news_searches_use_plain_names():
    assert sentiment.sentiment_query("Stock", "Gold", "GC=F") == "Gold price"
    assert sentiment.sentiment_query("Stock", "EUR/USD", "EURUSD=X") == "EUR/USD exchange rate"
    assert sentiment.sentiment_query("Stock", "Apple Inc.", "AAPL") == "Apple Inc. AAPL stock"
