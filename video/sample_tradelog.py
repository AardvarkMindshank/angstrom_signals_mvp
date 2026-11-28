"""A made-up Trade Log for the website's screenshots (29 Nov 2026): no member's trades, only a sample account.

Three years of believable trades on a sample eToro account (crypto, stocks, ETFs and gold; own and copied; longs and a
few shorts), the readings at entry and exit, a daily account return with Bitcoin and the S&P 500 beside it, monthly
allocation and a few open positions. The Trade Log documents are worked out by the real tradelog_insights.build, so
the pictures show exactly what a member would see. video/app_shots.js serves this in place of the account's own.

    python video/sample_tradelog.py            # writes video/sample_tradelog.json
"""

from __future__ import annotations

import json
import math
import os
import random
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tradelog_insights as ti  # noqa: E402

TODAY = date(2026, 11, 28)
CONN = {"id": "sample-etoro", "platform": "etoro", "label": "", "status": "ok", "last_sync_at": "2026-11-28T08:00:00Z",
        "created_at": "2023-10-01", "portfolio_at": "2026-11-28T08:00:00Z", "cash_usd": 2140.0}
# name, symbol, class, asset_key, price around now, daily volatility
ASSETS = [
    ("Bitcoin", "BTC", "crypto", "Crypto|bitcoin", 91000, 0.03),
    ("Ethereum", "ETH", "crypto", "Crypto|ethereum", 3100, 0.038),
    ("Solana", "SOL", "crypto", "Crypto|solana", 140, 0.05),
    ("XRP", "XRP", "crypto", "Crypto|ripple", 2.1, 0.05),
    ("NVIDIA", "NVDA", "stocks", "Equity|NVDA", 180, 0.028),
    ("Apple", "AAPL", "stocks", "Equity|AAPL", 275, 0.016),
    ("Microsoft", "MSFT", "stocks", "Equity|MSFT", 480, 0.015),
    ("Tesla", "TSLA", "stocks", "Equity|TSLA", 400, 0.035),
    ("SPDR S&P 500 ETF", "SPY", "etfs", "Equity|SPY", 660, 0.01),
    ("Gold", "GOLD", "commodities", None, 4100, 0.011),
]
EXITS = ["take_profit", "stop_loss", "manual", "manual", "manual"]


def _iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).isoformat()


def main() -> None:
    rnd = random.Random(29)
    trips, snaps, opened = [], [], []
    start = datetime(2023, 11, 15, 14, 0, tzinfo=timezone.utc)
    tid = 0
    for n in range(190):
        name, sym, cls, key, px, vol = rnd.choices(ASSETS, weights=[6, 4, 3, 2, 4, 3, 2, 3, 2, 1])[0]
        opened_at = start + timedelta(days=rnd.uniform(0, 1090), hours=rnd.uniform(0, 8))
        held = timedelta(hours=rnd.choice([3, 20, 50, 120, 240, 500, 900]) * rnd.uniform(0.6, 1.4))
        closed_at = opened_at + held
        if closed_at.date() >= TODAY:
            continue
        tid += 1
        copied = rnd.random() < 0.22
        short = rnd.random() < (0.08 if copied else 0.14)
        lev = rnd.choices([1, 2, 5], weights=[7, 2, 1])[0] if cls != "crypto" else rnd.choices([1, 2], weights=[9, 1])[0]
        # A slight edge: trend-following longs in an up market do better, shorts and Friday trades worse.
        regime = rnd.choices(["trending_up", "ranging", "trending_down"], weights=[4, 3, 3])[0]
        drift = 0.022 if (regime == "trending_up" and not short) or (regime == "trending_down" and short) else -0.006
        if opened_at.weekday() == 4:
            drift -= 0.01
        days = max(held.total_seconds() / 86400, 0.1)
        move = rnd.gauss(drift * math.sqrt(days), vol * math.sqrt(days))
        kind = rnd.choice(EXITS)
        stop, take = -vol * 2.2, vol * 3.5
        if kind == "stop_loss":
            move = min(move, stop)
        elif kind == "take_profit":
            move = max(move, take)
        pct = (move if not short else -move) * lev
        invested = round(rnd.choice([150, 200, 250, 300, 400, 500, 750]) * (0.5 if copied else 1), 2)
        entry = round(px * math.exp(rnd.gauss(0, 0.25)), 4 if px < 10 else 2)
        exit_ = round(entry * (1 + move), 4 if px < 10 else 2)
        fees = round(-invested * 0.001 * (1 + days / 30 * (lev > 1)), 2)
        net = round(invested * pct + fees, 2)
        trips.append({
            "id": tid, "user_id": "sample", "connection_id": CONN["id"], "position_id": f"sample:{tid}",
            "asset_key": key or f"Other|{sym}", "asset_class": cls, "name": name, "symbol": sym,
            "opened_at": _iso(opened_at), "closed_at": _iso(closed_at), "direction": "short" if short else "long",
            "net_result_usd": net, "result_pct": round(net / invested * 100, 2),
            "risk_r": round(net / (invested * vol * 2.2 * lev), 2) if kind != "manual" or rnd.random() < 0.6 else None,
            "exit_kind": kind, "kept_pct": round(min(100, max(5, 60 + rnd.gauss(0, 22)))) if net > 0 else None,
            "after20_pct": round(rnd.gauss(0.5, vol * 100 * 2), 1), "copied": copied, "leverage": lev,
            "entry_price": entry, "exit_price": exit_, "invested_usd": invested, "fees_usd": fees,
            "stop_loss": round(entry * (1 + (stop if not short else -stop)), 4 if px < 10 else 2),
            "take_profit": round(entry * (1 + (take if not short else -take)), 4 if px < 10 else 2) if rnd.random() < 0.6 else None,
            "parts": 1, "reward": False,
        })
        fear = {"name": "Crypto F&G" if cls == "crypto" else "VIX", "value": round(rnd.uniform(20, 75)) if cls == "crypto" else round(rnd.uniform(13, 28), 1)}
        for moment, reg in (("entry", regime), ("exit", rnd.choice([regime, regime, "ranging"]))):
            t = round(rnd.gauss(45 if reg == "trending_up" else -45 if reg == "trending_down" else 0, 20))
            snaps.append({"round_trip_id": tid, "moment": moment, "source": "recorded",
                          "readings": {"regime": reg, "trend": max(-100, min(100, t)), "stretch": round(rnd.gauss(0, 35)),
                                       "flow": round(rnd.gauss(0, 30)), "fear": fear}})
    # Open positions now.
    for name, sym, cls, key, px, vol in ASSETS[:7]:
        if rnd.random() < 0.25:
            continue
        inv = rnd.choice([300, 500, 800, 1200])
        val = round(inv * (1 + rnd.gauss(0.04, 0.12)), 2)
        opened.append({"connection_id": CONN["id"], "name": name, "symbol": sym, "asset_key": key, "invested_usd": inv,
                       "value_usd": val, "direction": "long", "copied": False, "current_price": px,
                       "stop_loss": round(px * 0.88, 4) if rnd.random() < 0.7 else None, "overnight_fees_usd": 0})
    # Daily account return, and weekly benchmark closes.
    gain, d, btc, spx, bench = [], date(2023, 11, 3), 35000.0, 4400.0, {"btc": [], "spx": []}
    while d <= TODAY:
        if d >= date(2023, 11, 15):
            gain.append([d.isoformat(), rnd.gauss(0.0004, 0.008)])
        btc *= 1 + rnd.gauss(0.0009, 0.022)
        spx *= 1 + rnd.gauss(0.0005, 0.006)
        if d.weekday() == 4:
            bench["btc"].append([d.isoformat(), round(btc, 2)])
            bench["spx"].append([d.isoformat(), round(spx, 2)])
        d += timedelta(days=1)
    alloc, m = [], date(2023, 11, 1)
    while m <= TODAY:
        w = [rnd.uniform(0.5, 1.5) for _ in range(6)]
        s = sum(w) / 0.82
        alloc.append({"month": m.isoformat()[:7], "cash": 0.18,
                      "assets": {a[0]: x / s for a, x in zip(ASSETS[:6], w)}})
        m = (m.replace(day=28) + timedelta(days=4)).replace(day=1)
    series = {"daily_gain": gain, "benchmarks": bench, "allocation": alloc}
    snapd = {(s["round_trip_id"], s["moment"]): s["readings"] for s in snaps}
    regimes = {"Crypto|bitcoin": {"regime": "trending_up", "trend": 42}, "Crypto|ethereum": {"regime": "ranging", "trend": 5},
               "Equity|NVDA": {"regime": "trending_up", "trend": 55}, "Equity|AAPL": {"regime": "ranging", "trend": 10}}
    docs = {f"{w}|{p}": ti.build(trips, snapd, opened, [CONN], series, regimes, w, p, TODAY)
            for w in ti.WHOSE for p in ti.PERIODS}
    out = {"note": "Made-up sample account for the website's screenshots. Not a member's data.",
           "conns": [CONN], "docs": docs, "trips": trips, "snaps": snaps, "computed_at": "2026-11-28T08:05:00Z"}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_tradelog.json")
    with open(path, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"{len(trips)} sample trades, {len(opened)} open positions → {path}")


if __name__ == "__main__":
    main()
