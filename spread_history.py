"""
Effective spreads in the development years (2018-2020) from Binance's own trade archive, for the market cost model
(market_cost.py; quant review of 21 Dec 2026, fix 7).

For each month of 2018-2020, 20 coins of that month's research list (two from each tenth of the list by volume, the
same draw every run: seed fixed), on the 5th and the 20th (and on 12 and 13 March 2020, the crash), the day's
aggregated trades (data/spot/daily/aggTrades). In each minute with both buyer- and seller-initiated trades, the
effective half spread is (buy VWAP - sell VWAP) / 2 / their mean; the day's figure is the median over its minutes.
The coin's dollar volume that day is kept too. Development years only: nothing from 2021 on is read.

Run in GitHub Actions:  python spread_history.py COIN_LIST_JSON OUT_CSV
"""

from __future__ import annotations

import io
import json
import random
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

import research_coin_list as rcl

FIRST, LAST = "2018-01", "2020-12"
DAYS = (5, 20)
EXTRA = ("2020-03-12", "2020-03-13")
PER_MONTH = 20
SEED = 2018


def pair_on(coin: dict, day: pd.Timestamp) -> str | None:
    pair = None
    for s in coin["segments"]:
        if pd.Timestamp(s["from"], tz="UTC") <= day:
            pair = s["pair"]
    return pair


def day_spread(raw: pd.DataFrame) -> dict | None:
    """Median effective half spread over minutes with trades on both sides, and the day's dollar volume."""
    if raw.empty:
        return None
    p, q = raw["price"].astype(float), raw["qty"].astype(float)
    minute = pd.to_datetime(raw["time"], unit=raw.attrs.get("unit", "ms"), utc=True).dt.floor("min")
    seller = raw["buyer_maker"].astype(str).str.lower().isin(("true", "1"))
    df = pd.DataFrame({"m": minute, "pq": p * q, "q": q, "sell": seller})
    g = df.groupby(["m", "sell"]).agg(pq=("pq", "sum"), q=("q", "sum"))
    vwap = (g["pq"] / g["q"]).unstack("sell")
    if True not in vwap.columns or False not in vwap.columns:
        return None
    both = vwap.dropna()
    if len(both) < 30:
        return None
    buy, sell = both[False], both[True]
    half = (buy - sell) / 2.0 / ((buy + sell) / 2.0)        # negative minutes kept: dropping them biases it up
    return {"half_spread": float(half.median()), "minutes": int(len(both)), "dollar_volume": float(df["pq"].sum())}


def fetch(pair: str, day: str) -> pd.DataFrame:
    url = f"{rcl.FILES}/data/spot/daily/aggTrades/{pair}/{pair}-aggTrades-{day}.zip"
    r = rcl._session().get(url, timeout=120)
    if r.status_code != 200:
        return pd.DataFrame()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        raw = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=range(7))
    if not str(raw.iloc[0, 0]).isdigit():
        raw = raw.iloc[1:]
    raw.columns = ["id", "price", "qty", "first", "last", "time", "buyer_maker"]
    raw["time"] = pd.to_numeric(raw["time"])
    raw.attrs["unit"] = "us" if raw["time"].max() > 10 ** 14 else "ms"
    return raw


def jobs(cl: dict) -> list[tuple[str, str, str, int]]:
    rnd, out = random.Random(SEED), []
    for m in cl["months"]:
        if not (FIRST <= m["month"] <= LAST):
            continue
        coins = [c["coin"] for c in sorted(m["coins"], key=lambda c: -c.get("median_volume", 0))]
        tenths = [coins[i * len(coins) // 10:(i + 1) * len(coins) // 10] for i in range(10)]
        picked = []
        for t in tenths:
            picked += rnd.sample(t, min(2, len(t)))
        if len(coins) <= PER_MONTH:
            picked = coins
        days = [f"{m['month']}-{d:02d}" for d in DAYS] + [d for d in EXTRA if d.startswith(m["month"])]
        rank = {c: i for i, c in enumerate(coins)}
        out += [(c, d, m["month"], rank[c]) for c in picked for d in days]
    return out


def main(list_path: str, out_csv: str) -> int:
    cl = json.load(open(list_path))
    todo = jobs(cl)

    def one(job):
        coin, day, month, rank = job
        pair = pair_on(cl["coins"][coin], pd.Timestamp(day, tz="UTC"))
        if not pair:
            return None
        res = day_spread(fetch(pair, day))
        return res and {"coin": coin, "pair": pair, "day": day, "month": month, "rank": rank, **res}

    with ThreadPoolExecutor(8) as pool:
        rows = [r for r in pool.map(one, todo) if r]
    pd.DataFrame(rows).to_csv(out_csv, index=False)
    print(f"{len(todo)} coin-days asked, {len(rows)} measured")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
