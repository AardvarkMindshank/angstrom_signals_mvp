"""🛢️💱 Commodities and Forex (9 Dec 2026, Angus: "a decent set of assets so it is a serious tool"): the two markets added
beside crypto and equities, 16 assets each, listed once in web/src/data/cf_assets.json for the data service and the app.

Their prices are Yahoo tickers (gold GC=F, EUR/USD EURUSD=X), so they are stored and read exactly like equities: asset
key "Stock|GC=F", kept in the member's stock watchlist, priced and alerted by the same worker. This module says which
market a ticker belongs to, so the Equities tab, search and labels can tell them apart.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MARKETS = ("commodity", "forex")


@lru_cache(maxsize=1)
def assets() -> dict[str, dict]:
    """ticker -> the asset's entry, in the list's order."""
    data = json.loads((ROOT / "web" / "src" / "data" / "cf_assets.json").read_text())
    return {a["ticker"].upper(): a for a in data["assets"]}


def market_of(ticker) -> str:
    """'commodity', 'forex' or 'equity' for a Yahoo-priced asset id."""
    a = assets().get(str(ticker or "").upper())
    return a["market"] if a else "equity"


def in_market(ticker, market: str) -> bool:
    return market_of(ticker) == market


def listed(market: str) -> dict[str, dict]:
    return {t: a for t, a in assets().items() if a["market"] == market}


def display_name(ticker) -> str:
    a = assets().get(str(ticker or "").upper())
    return a["name"] if a else str(ticker or "")
