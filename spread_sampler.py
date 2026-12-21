"""
Live spread samples for the Set tests' cost model (Set test plan, docs/research/set_tests_plan_2026-12-21.md, sections
3 and 5): for each coin of the research list's last month (Oct 2024), the order book on Binance, Kraken and Coinbase
right now, against USD or USDT.

Per venue and coin: the quoted half spread at the top of the book, and the cost of a $1,000 market buy and sell
walked through the book (average fill against the mid price), with the venue's 24-hour dollar volume. Run every 3
hours for a week, the samples give (a) how a coin's half spread depends on its dollar volume on Binance, used to
check the market cost model, and (b) each other venue's extra spread over Binance, for the platform table.

This reads today's order books only, never prices from the hold-out or any test window.
Usage: python spread_sampler.py COIN_LIST_JSON OUT_JSON
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone

import requests

SIZE_USD = 1000.0
UA = {"User-Agent": "marketnavi-research"}
RENAMES = {"1000SATS": "1000SATS", "BEAMX": "BEAMX", "LUNA": "LUNA"}   # Binance symbols as listed
KRAKEN_NAMES = {"BTC": "XBT", "DOGE": "XDG"}


def _get(url, params=None):
    try:
        r = requests.get(url, params=params, headers=UA, timeout=20)
        if r.status_code == 200:
            return r.json()
    except requests.RequestException:
        pass
    return None


def book_costs(bids: list, asks: list) -> dict | None:
    """Half spread and the cost of a $1,000 buy and sell, each as a fraction of the mid price."""
    try:
        bids = [(float(p), float(q)) for p, q, *_ in bids]
        asks = [(float(p), float(q)) for p, q, *_ in asks]
    except (TypeError, ValueError):
        return None
    if not bids or not asks:
        return None
    bid, ask = bids[0][0], asks[0][0]
    if bid <= 0 or ask <= bid:
        return None
    mid = (bid + ask) / 2.0

    def walk(levels, buy):
        left, cost_units, spent = SIZE_USD, 0.0, 0.0
        for p, q in levels:
            take = min(q, left / p)
            cost_units += take
            spent += take * p
            left -= take * p
            if left <= 1e-9:
                break
        if left > 1e-6 or cost_units == 0:
            return None                                    # the book shown was too thin for $1,000
        avg = spent / cost_units
        return (avg - mid) / mid if buy else (mid - avg) / mid

    return {"half_spread": (ask - bid) / 2.0 / mid, "buy_1k": walk(asks, True), "sell_1k": walk(bids, False)}


def binance(coins):
    tick = {t["symbol"]: t for t in (_get("https://data-api.binance.vision/api/v3/ticker/24hr") or [])}
    out = {}
    for c in coins:
        sym = f"{RENAMES.get(c, c)}USDT"
        if sym not in tick:
            continue
        b = _get("https://data-api.binance.vision/api/v3/depth", {"symbol": sym, "limit": 100})
        res = b and book_costs(b.get("bids"), b.get("asks"))
        if res:
            res["volume_usd"] = float(tick[sym].get("quoteVolume") or 0)
            out[c] = res
        time.sleep(0.05)
    return out


def kraken(coins):
    pairs = (_get("https://api.kraken.com/0/public/AssetPairs") or {}).get("result") or {}
    by_ws = {v.get("wsname"): k for k, v in pairs.items() if v.get("wsname")}
    out = {}
    for c in coins:
        key = by_ws.get(f"{KRAKEN_NAMES.get(c, c)}/USD") or by_ws.get(f"{c}/USD")
        if not key:
            continue
        d = (_get("https://api.kraken.com/0/public/Depth", {"pair": key, "count": 100}) or {}).get("result") or {}
        t = (_get("https://api.kraken.com/0/public/Ticker", {"pair": key}) or {}).get("result") or {}
        book = next(iter(d.values()), None)
        res = book and book_costs(book.get("bids"), book.get("asks"))
        if res:
            tk = next(iter(t.values()), {})
            try:
                res["volume_usd"] = float(tk["v"][1]) * float(tk["p"][1])
            except (KeyError, TypeError, ValueError, IndexError):
                res["volume_usd"] = None
            out[c] = res
        time.sleep(1.0)                                    # Kraken's public limit
    return out


def coinbase(coins):
    out = {}
    for c in coins:
        pid = f"{c}-USD"
        b = _get(f"https://api.exchange.coinbase.com/products/{pid}/book", {"level": 2})
        if not b:
            continue
        res = book_costs(b.get("bids"), b.get("asks"))
        if res:
            s = _get(f"https://api.exchange.coinbase.com/products/{pid}/stats") or {}
            try:
                res["volume_usd"] = float(s["volume"]) * float(s["last"])
            except (KeyError, TypeError, ValueError):
                res["volume_usd"] = None
            out[c] = res
        time.sleep(0.15)
    return out


def main(list_path: str, out_path: str) -> int:
    months = json.load(open(list_path))["months"]
    coins = [c["coin"] for c in months[-1]["coins"]]
    sample = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "size_usd": SIZE_USD,
              "venues": {"Binance": binance(coins), "Kraken": kraken(coins), "Coinbase": coinbase(coins)}}
    json.dump(sample, open(out_path, "w"))
    print(", ".join(f"{v}: {len(x)} coins" for v, x in sample["venues"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
