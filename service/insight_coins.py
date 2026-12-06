"""🔎 Coin insights and the crypto sectors, looked up by the data service (6 Dec 2026). CoinGecko's free service
turned the background worker away (HTTP 429) on almost every run: GitHub's shared servers ask it too often. This
service has its own address in Singapore, so it does the CoinGecko part of asset_insights.py: every 15 minutes, the
crypto sectors when they are 30 minutes old, then up to 10 followed coins whose facts are a day old, a few seconds
apart, stopping for the pass at the first "too many requests". Logs print counts only."""
from __future__ import annotations

import os
import threading
import time

_started = False
PER_PASS = 10
GAP = 3.0


def pass_once() -> str:
    import requests

    import asset_insights as ai
    from market_store import asset_market_key
    from service.crowding import _db

    db = _db()
    if db is None:
        return "no database"
    coins = sorted({str(r["asset_id"]).lower() for r in
                    (db.table("asset_market").select("asset_id").eq("kind", "Crypto").limit(2000).execute().data or [])})
    keys = [asset_market_key("Crypto", c) for c in coins] + ["market:crypto"]
    seen, _old = ai._checked(db, keys)
    session = requests.Session()
    done = {"coins": 0, "market": 0, "skipped": 0}
    if ai._age(seen.get("market:crypto")) >= ai.MARKET_SECONDS:
        try:
            before = (db.table("asset_insights").select("data").eq("asset_key", "market:crypto").limit(1).execute().data or [{}])[0].get("data")
            d = ai.market(session, before)
            if d:
                ai._save(db, "market:crypto", "market", d)
                done["market"] = 1
        except Exception as exc:
            print(f"Coin insights: the market skipped ({type(exc).__name__}: {str(exc)[:40]})", flush=True)
        time.sleep(GAP)
    due = sorted((c for c in coins if ai._age(seen.get(asset_market_key("Crypto", c))) >= ai.COIN_SECONDS),
                 key=lambda c: -ai._age(seen.get(asset_market_key("Crypto", c))))[:PER_PASS]
    for c in due:
        try:
            d = ai.coin(session, c)
            if d:
                ai._save(db, asset_market_key("Crypto", c), "coin", d)
                done["coins"] += 1
        except Exception as exc:
            done["skipped"] += 1
            if "429" in str(exc):
                break
        time.sleep(GAP)
    return f"{done['coins']} coins, market {'yes' if done['market'] else 'no'}, {done['skipped']} skipped, {len(due)} were due"


def _loop() -> None:
    time.sleep(120)
    while True:
        try:
            print(f"Coin insights: {pass_once()}", flush=True)
        except Exception as exc:
            print(f"Coin insights: pass failed ({type(exc).__name__})", flush=True)
        time.sleep(15 * 60)


def start() -> None:
    global _started
    if _started or not os.environ.get("SUPABASE_SERVICE_ROLE_KEY"):
        return
    _started = True
    threading.Thread(target=_loop, daemon=True).start()
