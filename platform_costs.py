"""
What a round trip costs on each platform members can connect (Set test plan, docs/research/set_tests_plan_2026-12-21.md,
section 5; quant, trader, compliance and security reviews, 21 Dec 2026).

The Set tests measure each Set's edge after the market's own cost (spread and slippage, market_cost.py). The
platform's own cost is kept out of the test and applied trade by trade from this table, so a fee change or a new
platform needs arithmetic, not a re-test. Base tier (highest fee, no volume discount), taker orders.

Each row: platform, product, market, side, fee each way (% of the position, or fixed dollars), the venue's extra half
spread over Binance (crypto; measured, see EXTRA_SPREAD), holding cost and how it is charged, the source and the day
it was read. "confirm" marks a figure taken from a secondary source or an example, to be checked on the platform's own
page before the table is frozen. Who may use each row (country access) is added with the residence setting; until
then no verdict is shown to members.

Every change after the table is first frozen is logged in CHANGES with its date and source.
"""

from __future__ import annotations

READ = "2026-12-21"

# Holding-cost kinds:
#   none        nothing while held
#   daily_pct   a yearly rate / 365, charged every night (crypto CFDs: every day; shares CFDs: triple on Fridays)
#   rollover    a % of the position every 4 hours (margin), plus an opening fee of the same size
#   funding     perpetual futures funding on the actual dates held (needs the certified funding history)
#   borrow      shares CFD shorts: zero on easy-to-borrow stocks, the borrow cost / 365 a night otherwise

ROWS = [
    # ---- eToro
    {"platform": "eToro", "product": "Crypto (real, unleveraged)", "market": "crypto", "side": "long",
     "fee_pct": 1.0, "holding": {"kind": "none"},
     "source": "https://www.etoro.com/en-us/trading/fees/", "read": READ,
     "note": "1% to buy and 1% to sell, shown separately since mid-July 2025"},
    {"platform": "eToro", "product": "Crypto CFD (short or leveraged)", "market": "crypto", "side": "short",
     "fee_pct": 1.0, "holding": {"kind": "daily_pct", "yearly_pct": None, "every_day": True},
     "source": "https://www.etoro.com/trading/fees/cfd-overnight-fees/", "read": READ,
     "confirm": "the crypto overnight rate per coin is not published on the page; eToro's example uses 20% a year",
     "note": "not offered to UK retail (no crypto CFDs) or on eToro US (no CFDs)"},
    {"platform": "eToro", "product": "Shares (real, unleveraged), US entity", "market": "shares", "side": "long",
     "fee_pct": 0.0, "holding": {"kind": "none"},
     "source": "https://www.etoro.com/en-us/trading/fees/", "read": READ},
    {"platform": "eToro", "product": "Shares (real, unleveraged), outside the US", "market": "shares", "side": "long",
     "fee_usd": 1.0, "holding": {"kind": "none"},
     "source": "https://www.etoro.com/help/deposits-and-withdrawals/which-fees-and-commissions-does-etoro-have/",
     "read": READ, "note": "$1 or $2 a trade by country and exchange ($2 in Australia and New Zealand)",
     "by_country_usd": {"AU": 2.0, "NZ": 2.0}},
    {"platform": "eToro", "product": "Shares CFD (short), outside the US", "market": "shares", "side": "short",
     "fee_pct": 0.15, "holding": {"kind": "borrow", "easy_to_borrow_pct": 0.0, "hard_from_yearly_pct": 10.0},
     "source": "https://www.etoro.com/trading/fees/cfd-overnight-fees/", "read": READ,
     "note": "0.15% each way (US shares at $3 or less: 2 cents a share); overnight zero on easy-to-borrow stocks, the "
             "borrow cost / 365 a night above 10% a year; charged triple on Fridays"},
    # ---- Binance (Binance.com)
    {"platform": "Binance", "product": "Spot", "market": "crypto", "side": "long",
     "fee_pct": 0.10, "holding": {"kind": "none"},
     "source": "https://www.binance.com/en/support/faq/detail/e85d6e703b874674840122196b89780a", "read": READ,
     "note": "0.075% when paying with BNB (not the default)"},
    {"platform": "Binance", "product": "USDⓈ-M perpetual", "market": "crypto", "side": "short",
     "fee_pct": 0.05, "holding": {"kind": "funding"},
     "source": "https://www.binance.com/support/faq/360033544231", "read": READ,
     "note": "0.02% maker, 0.05% taker; derivatives not offered to US or UK residents"},
    {"platform": "Binance", "product": "Margin (borrowing)", "market": "crypto", "side": "short",
     "fee_pct": 0.10, "holding": {"kind": "daily_pct", "yearly_pct": None, "every_day": True},
     "source": "https://www.binance.com/en/support/faq/detail/e85d6e703b874674840122196b89780a", "read": READ,
     "confirm": "daily borrow rate varies by coin and day; no history before the hold-out is stored yet"},
    # ---- Kraken
    {"platform": "Kraken", "product": "Kraken Pro spot", "market": "crypto", "side": "long",
     "fee_pct": 0.80, "holding": {"kind": "none"},
     "source": "https://www.kraken.com/pro/fees", "read": READ, "note": "Tier 1: 0.40% maker, 0.80% taker"},
    {"platform": "Kraken", "product": "Kraken Pro margin", "market": "crypto", "side": "short",
     "fee_pct": 0.80, "holding": {"kind": "rollover", "per_4h_pct": {"BTC": 0.01, "default": 0.02}},
     "source": "https://www.kraken.com/pro/fees", "read": READ,
     "note": "opening fee and a rollover every 4 hours of the same size (BTC 0.01%, most others 0.02%, a few 0.04%); "
             "geographic limits apply"},
    {"platform": "Kraken", "product": "Kraken Futures", "market": "crypto", "side": "short",
     "fee_pct": 0.05, "holding": {"kind": "funding"},
     "source": "https://www.kraken.com/pro/fees", "read": READ, "note": "Tier 1: 0.02% maker, 0.05% taker",
     "confirm": "who may use it (UK retail and US limits)"},
    {"platform": "Kraken", "product": "Stocks and ETFs", "market": "shares", "side": "long",
     "fee_pct": 0.0, "holding": {"kind": "none"},
     "source": "https://www.kraken.com/pro/fees", "read": READ,
     "note": "$0 commission; the fee page marks Stocks & ETFs US only (plan v2 said US and EEA: confirm on the stocks page)",
     "confirm": "regions and the stocks fee page"},
    # ---- Coinbase
    {"platform": "Coinbase", "product": "Coinbase Advanced spot", "market": "crypto", "side": "long",
     "fee_pct": 0.90, "holding": {"kind": "none"},
     "source": "https://help.coinbase.com/en/coinbase/trading-and-funding/advanced-trade/advanced-trade-fees",
     "read": READ,
     "confirm": "the official table needs sign-in; secondary sources disagree (0.40% maker / 0.60% taker, verified 19 "
                "Oct 2026; or 0.50% / 0.90% from 16 Sep 2026). The higher figure is used until Angus reads his tier"},
    {"platform": "Coinbase", "product": "Perpetuals (US, International, EU)", "market": "crypto", "side": "short",
     "fee_pct": None, "holding": {"kind": "funding"}, "source": None, "read": READ,
     "confirm": "not yet costed: three products by region"},
]

# The venue's extra half spread over Binance's book, per coin size, measured from live order books (to do: sampled
# hourly for a week from each venue's public API before the table is frozen). None until measured.
EXTRA_SPREAD = {"Binance": 0.0, "Kraken": None, "Coinbase": None, "eToro": None}   # eToro: its crypto price vs Binance, to measure

# Fixed-dollar fees are shown on cards at this position size; the trade ticket uses the member's own size.
REFERENCE_POSITION_USD = 1000.0

# One-off costs shown to members but kept out of the verdicts (trader review, 21 Dec 2026)
ONE_OFF = [{"platform": "eToro", "what": "Deposit or withdrawal converted to USD (EUR, GBP, AUD)", "pips": 150,
            "about_pct": 1.4, "source": "https://www.etoro.com/trading/fees/conversion/", "read": READ,
            "confirm": "whether GBP or EUR account balances are converted on every trade in USD assets (0.75% each "
                       "way between the local currency account and USD): if so, it is a per-trade cost"}]

CHANGES: list[dict] = []     # {"day", "row", "was", "now", "source"} once the table is frozen


def rows(market: str | None = None, side: str | None = None) -> list[dict]:
    return [r for r in ROWS if (market is None or r["market"] == market) and (side is None or r["side"] == side)]


def fee_each_way_pct(row: dict, position_usd: float = REFERENCE_POSITION_USD, country: str | None = None) -> float:
    """One side's fee as a % of the position (fixed-dollar fees at the given position size)."""
    if "fee_usd" in row:
        usd = (row.get("by_country_usd") or {}).get(country or "", row["fee_usd"])
        return 100.0 * usd / position_usd
    return float(row.get("fee_pct") or 0.0)


def unconfirmed() -> list[str]:
    """Rows still marked to confirm (the table can't be frozen while any remain)."""
    return [f"{r['platform']} · {r['product']}" for r in ROWS if r.get("confirm")]
