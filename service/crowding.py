"""👥 Futures crowd positioning (6 Dec 2026, the "New asset insights" mock-ups): how one-sided Binance futures traders are,
recorded every hour by the data service (Binance refuses these figures to GitHub's US servers; this service runs in
Singapore). Per coin: the share of all accounts long, of the top 20% of accounts long, and of the top accounts' money
long; aggressive buying and selling (taker volume); the funding rate. Binance keeps 30 days of these, so the first
start fills in what it can and each hour adds the latest. Stored in crowding_hourly (sql/2027-01-09_asset_insights.sql)
with the Crowding reading, and the day's reading in insight_readings. Logs print counts only."""
from __future__ import annotations

import os
import threading
import time
from datetime import datetime, timedelta, timezone

FAPI = "https://fapi.binance.com"
COINS = {"bitcoin": "BTCUSDT", "ethereum": "ETHUSDT", "solana": "SOLUSDT", "ripple": "XRPUSDT", "dogecoin": "DOGEUSDT",
         "binancecoin": "BNBUSDT", "cardano": "ADAUSDT", "chainlink": "LINKUSDT", "sui": "SUIUSDT", "avalanche-2": "AVAXUSDT",
         "polkadot": "DOTUSDT", "litecoin": "LTCUSDT"}
_started = False
RESTING_FUNDING = 0.0001          # Binance's resting funding rate per 8-hour period (the interest part)


def _db():
    from supabase import create_client

    url, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    return create_client(url, key) if url and key else None


def score(all_long, top_pos_long, taker_buy, taker_sell, funding) -> int | None:
    """Crowding, −100 to +100: negative when longs are crowded (many small accounts long, the biggest money less so,
    funding paid by longs), positive when shorts are. The insights.crowding signal, the Derivatives card and the alert
    show it turned round (+ = longs crowded, 13 Dec 2026); the stored value stays as it is."""
    if all_long is None:
        return None
    crowd = (all_long - 0.5) * 2                                     # −1 all short … +1 all long
    smart = ((top_pos_long if top_pos_long is not None else all_long) - 0.5) * 2
    gap = max(-1.0, min(1.0, crowd - smart))                         # the crowd more long than the big money
    # funding beyond Binance's resting rate (0.01% a period is the normal interest part, not crowding; 11 Dec 2026)
    fund = 0.0 if funding is None else max(-1.0, min(1.0, (funding - RESTING_FUNDING) / 0.0003))   # 0.03% beyond = strong
    flow = 0.0
    if taker_buy and taker_sell:
        flow = (taker_buy - taker_sell) / (taker_buy + taker_sell)    # buyers pressing (+) or sellers (−)
    raw = 0.5 * crowd + 0.25 * gap + 0.2 * fund - 0.05 * flow
    return int(round(max(-100, min(100, -raw * 100))))


def _series(session, path: str, symbol: str, limit: int) -> dict:
    r = session.get(f"{FAPI}/futures/data/{path}", params={"symbol": symbol, "period": "1h", "limit": limit}, timeout=20)
    r.raise_for_status()
    return {int(x["timestamp"]) // 1000: x for x in r.json()}


def collect(session, symbol: str, limit: int) -> list[dict]:
    glob = _series(session, "globalLongShortAccountRatio", symbol, limit)
    acct = _series(session, "topLongShortAccountRatio", symbol, limit)
    pos = _series(session, "topLongShortPositionRatio", symbol, limit)
    taker = _series(session, "takerlongshortRatio", symbol, limit)
    try:
        funding = float(session.get(f"{FAPI}/fapi/v1/premiumIndex", params={"symbol": symbol}, timeout=20).json()["lastFundingRate"])
    except Exception:
        funding = None
    rows = []
    for ts in sorted(glob):
        f = lambda d, k: float(d[ts][k]) if ts in d and d[ts].get(k) not in (None, "") else None  # noqa: E731
        a, ta, tp = f(glob, "longAccount"), f(acct, "longAccount"), f(pos, "longAccount")
        buy, sell = f(taker, "buyVol"), f(taker, "sellVol")
        fund = funding if ts == max(glob) else None
        rows.append({"symbol": symbol, "at": datetime.fromtimestamp(ts, timezone.utc).isoformat(), "all_long": a,
                     "top_accounts_long": ta, "top_position_long": tp, "taker_buy": buy, "taker_sell": sell,
                     "funding": fund, "crowding": score(a, tp, buy, sell, fund)})
    return rows


def record_once(limit: int = 3) -> int:
    import requests

    db = _db()
    if db is None:
        return 0
    session = requests.Session()
    n = 0
    for coin_id, symbol in COINS.items():
        try:
            rows = collect(session, symbol, limit)
            if rows:
                db.table("crowding_hourly").upsert(rows, on_conflict="symbol,at").execute()
                days = {}                                   # each day's latest hour: today, and on the first fill the last 30 days
                for r in rows:
                    if r.get("crowding") is not None:
                        days[r["at"][:10]] = r["crowding"]
                yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
                for day, v in days.items():
                    # Today's and yesterday's last hour are recorded. An earlier day (the start-up fill of Binance's
                    # 30 days) is only added when missing, marked rebuilt: a recorded day is never overwritten. The
                    # table stamps the time (sql/2027-01-28_insight_reading_times.sql).
                    old = day < yesterday
                    db.table("insight_readings").upsert({"asset_key": f"Crypto|{coin_id}", "day": day, "crowding": v,
                                                         "rebuilt": old},
                                                        on_conflict="asset_key,day", ignore_duplicates=old).execute()
                n += len(rows)
        except Exception as exc:
            print(f"crowding: one coin skipped ({type(exc).__name__})", flush=True)
        time.sleep(0.5)
    return n


def _loop() -> None:
    time.sleep(60)
    try:
        print(f"crowding: {record_once(limit=500)} hours filled in", flush=True)     # Binance keeps about 30 days
    except Exception as exc:
        print(f"crowding: first fill failed ({type(exc).__name__})", flush=True)
    while True:
        now = time.time()
        time.sleep(3600 - now % 3600 + 90)                                          # 90 s past each hour
        try:
            record_once(limit=3)
        except Exception as exc:
            print(f"crowding: hour skipped ({type(exc).__name__})", flush=True)


def start() -> None:
    global _started
    if _started or not os.environ.get("SUPABASE_SERVICE_ROLE_KEY"):
        return
    _started = True
    threading.Thread(target=_loop, daemon=True).start()


def latest(db, coin_id: str, hours: int = 24) -> dict:
    symbol = COINS.get(coin_id)
    if not symbol:
        return {"available": False}
    rows = (db.table("crowding_hourly").select("*").eq("symbol", symbol).order("at", desc=True).limit(hours).execute().data or [])
    rows = list(reversed(rows))
    return {"available": bool(rows), "symbol": symbol, "hours": rows}
