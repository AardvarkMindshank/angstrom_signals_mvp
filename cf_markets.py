"""🛢️💱 Commodities and Forex (9 Dec 2026, Angus: "a decent set of assets so it is a serious tool"): the two markets added
beside crypto and equities, listed once in web/src/data/cf_assets.json for the data service and the app: 16 commodities,
15 currencies. USD/THB was dropped on 27 Dec 2026 (Angus: no source for Thailand's interest rate); it stays in the file as
"retired", so an old trade or link in it is still read as a currency, but no list, funnel or price update includes it.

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
    """ticker -> the asset's entry, in the list's order, retired ones too (for recognising an asset; to list, listed())."""
    data = json.loads((ROOT / "web" / "src" / "data" / "cf_assets.json").read_text())
    return {a["ticker"].upper(): a for a in data["assets"]}


def market_of(ticker) -> str:
    """'commodity', 'forex' or 'equity' for a Yahoo-priced asset id."""
    a = assets().get(str(ticker or "").upper())
    return a["market"] if a else "equity"


def in_market(ticker, market: str) -> bool:
    return market_of(ticker) == market


def listed(market: str) -> dict[str, dict]:
    return {t: a for t, a in assets().items() if a["market"] == market and not a.get("retired")}


def display_name(ticker) -> str:
    a = assets().get(str(ticker or "").upper())
    return a["name"] if a else str(ticker or "")


def engine(market: str | None) -> str:
    """The data engine a market's assets are read with: Commodities and Forex are Yahoo tickers, so 'equity' (their
    candles are UTC blocks: chart_data.round_the_clock); crypto and equity are themselves."""
    return "equity" if market in MARKETS else (market or "crypto")


def universe(market: str) -> dict[str, dict]:
    """A funnel's universe for Commodities or Forex: the whole list, ranked in its order (no volume figures: currency
    volume is not reported, and a futures contract's volume isn't comparable across contracts)."""
    return {t: {"ticker": t, "symbol": a["symbol"], "name": a["name"], "rank": n + 1, "included": True,
                "group": a["group"]}
            for n, (t, a) in enumerate(listed(market).items())}


def shut(at) -> bool:
    """Commodities and Forex are shut from Friday 22:00 to Sunday 22:00 UTC (at: a UTC pandas Timestamp or datetime)."""
    h = at.hour + at.minute / 60
    return at.weekday() == 5 or (at.weekday() == 4 and h >= 22) or (at.weekday() == 6 and h < 22)


# 💼 Journal (eToro trades): eToro's own symbols for the commodities (its CFDs follow the same futures), with words
# from its display names as a fallback. Currencies are matched by the pair itself (EURUSD, EUR/USD); eToro's offshore
# yuan (USDCNH) is read as USD/CNY, the pair this list follows.
ETORO_COMMODITIES = {
    "GC=F": ("GOLD", "XAUUSD"), "SI=F": ("SILVER", "XAGUSD"), "PL=F": ("PLATINUM", "XPTUSD"),
    "PA=F": ("PALLADIUM", "XPDUSD"), "HG=F": ("COPPER",), "CL=F": ("OIL", "USOIL", "WTI", "CRUDEOIL"),
    "BZ=F": ("OIL.BRENT", "BRENT", "UKOIL", "BRENTOIL"), "NG=F": ("NATGAS", "NATURALGAS", "NGAS"),
    "RB=F": ("GASOLINE", "RBOB"), "ZW=F": ("WHEAT",), "ZC=F": ("CORN",), "ZS=F": ("SOYBEANS", "SOYBEAN", "SOY"),
    "KC=F": ("COFFEE",), "SB=F": ("SUGAR",), "CC=F": ("COCOA",), "CT=F": ("COTTON",),
}
_WORDS = (("brent", "BZ=F"), ("natural gas", "NG=F"), ("gasoline", "RB=F"), ("crude", "CL=F"), ("oil", "CL=F"),
          ("gold", "GC=F"), ("silver", "SI=F"), ("platinum", "PL=F"), ("palladium", "PA=F"), ("copper", "HG=F"),
          ("wheat", "ZW=F"), ("corn", "ZC=F"), ("soybean", "ZS=F"), ("coffee", "KC=F"), ("sugar", "SB=F"),
          ("cocoa", "CC=F"), ("cotton", "CT=F"))


def etoro_ticker(asset_class: str, symbol: str, display_name: str = "") -> str | None:
    """The list's ticker for an eToro commodity or currency instrument, or None when it isn't on the list."""
    sym = "".join(ch for ch in str(symbol or "").upper() if ch.isalnum() or ch == ".")
    if asset_class == "commodities":
        for ticker, names in ETORO_COMMODITIES.items():
            if sym in names:
                return ticker
        name = str(display_name or "").lower()
        return next((ticker for word, ticker in _WORDS if word in name), None)
    if asset_class == "currencies":
        pair = sym.replace(".", "")
        pair = {"USDCNH": "USDCNY"}.get(pair, pair)
        ticker = f"{pair}=X"
        return ticker if len(pair) == 6 and market_of(ticker) == "forex" else None
    return None
