"""📚 The order-book heatmap's recorder (5 Dec 2026, from Drew's CoinGlass screens): Bitcoin and Ethereum futures on
Binance (USD-M), the waiting buy and sell orders at each price, kept minute by minute for the last day.

How: a local copy of each order book, kept up to date from Binance's public depth stream (every 500 ms), started from
a REST snapshot and refreshed from one every half hour. The stream only reports prices whose orders change, so the
copy also learns the far-away walls as they move. Once a minute each book is summed into price bands (BAND_SHARE of
the price wide) within RANGE of the price, in US dollars; bands under MIN_USD are left out.

The minutes are kept in memory (the last KEEP_HOURS) and, when the service has SUPABASE_SERVICE_ROLE_KEY, also in
the orderbook_heat table (sql/2027-01-06_orderbook_heat.sql), so a restart picks up where it left off.
Logs print counts only."""
from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from collections import deque

SYMBOLS = {"BTCUSDT": "Crypto|bitcoin", "ETHUSDT": "Crypto|ethereum"}
REST = "https://fapi.binance.com/fapi/v1/depth?symbol={s}&limit=1000"
STREAM = "wss://fstream.binance.com/stream?streams=" + "/".join(f"{s.lower()}@depth@500ms" for s in SYMBOLS)
BAND_SHARE = 0.001          # a band is 0.1% of the price wide
RANGE = 0.15                # within 15% of the price
MIN_USD = 25_000            # smaller bands are left out
KEEP_HOURS = 24
RESYNC_SECONDS = 30 * 60

_books: dict[str, dict[str, dict[float, float]]] = {s: {"b": {}, "a": {}} for s in SYMBOLS}
_minutes: dict[str, deque] = {s: deque(maxlen=KEEP_HOURS * 60 + 5) for s in SYMBOLS}
_lock = threading.Lock()
_started = False
_status = {"stream": "off", "since": None}


def _db():
    from supabase import create_client

    url, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    return create_client(url, key) if url and key else None


def _snapshot(symbol: str) -> None:
    import requests

    r = requests.get(REST.format(s=symbol), timeout=15)
    r.raise_for_status()
    data = r.json()
    with _lock:
        book = _books[symbol]
        lo_b = min((float(p) for p, _ in data.get("bids", [])), default=None)
        hi_a = max((float(p) for p, _ in data.get("asks", [])), default=None)
        # inside the snapshot's range it is the truth; further out, keep what the stream has taught us
        if lo_b is not None:
            book["b"] = {p: q for p, q in book["b"].items() if p < lo_b}
        if hi_a is not None:
            book["a"] = {p: q for p, q in book["a"].items() if p > hi_a}
        for p, q in data.get("bids", []):
            if float(q) > 0:
                book["b"][float(p)] = float(q)
        for p, q in data.get("asks", []):
            if float(q) > 0:
                book["a"][float(p)] = float(q)


def _apply(symbol: str, bids, asks) -> None:
    with _lock:
        book = _books[symbol]
        for side, rows in (("b", bids), ("a", asks)):
            for p, q in rows:
                p, q = float(p), float(q)
                if q == 0:
                    book[side].pop(p, None)
                else:
                    book[side][p] = q


def _bands(symbol: str) -> dict | None:
    """The minute's picture: {at, mid, step, bids {band price: usd}, asks {...}}."""
    with _lock:
        book = _books[symbol]
        if not book["b"] or not book["a"]:
            return None
        best_b, best_a = max(book["b"]), min(book["a"])
        mid = (best_b + best_a) / 2
        # the crossed or stale far side of a book after a gap, and anything far beyond the range: drop it
        book["b"] = {p: q for p, q in book["b"].items() if mid * 0.6 <= p <= best_a}
        book["a"] = {p: q for p, q in book["a"].items() if best_b <= p <= mid * 1.4}
        bids, asks = dict(book["b"]), dict(book["a"])
    step = mid * BAND_SHARE
    lo, hi = mid * (1 - RANGE), mid * (1 + RANGE)

    def summed(rows: dict) -> dict:
        out: dict[float, float] = {}
        for p, q in rows.items():
            if lo <= p <= hi:
                band = round(round(p / step) * step, 2)
                out[band] = out.get(band, 0.0) + p * q
        return {str(k): round(v) for k, v in out.items() if v >= MIN_USD}
    return {"at": int(time.time() // 60 * 60), "mid": round(mid, 2), "step": round(step, 4),
            "bids": summed(bids), "asks": summed(asks)}


async def _stream() -> None:
    import websockets

    while True:
        try:
            for s in SYMBOLS:
                await asyncio.to_thread(_snapshot, s)
            synced = time.time()
            async with websockets.connect(STREAM, ping_interval=60, max_size=2**22) as ws:
                _status.update({"stream": "on", "since": int(time.time())})
                async for msg in ws:
                    data = json.loads(msg).get("data") or {}
                    s = str(data.get("s") or "").upper()
                    if s in SYMBOLS:
                        _apply(s, data.get("b") or [], data.get("a") or [])
                    if time.time() - synced > RESYNC_SECONDS:
                        for sym in SYMBOLS:
                            await asyncio.to_thread(_snapshot, sym)
                        synced = time.time()
        except Exception as exc:
            _status.update({"stream": f"retrying ({type(exc).__name__})"})
            print(f"orderbook stream: {type(exc).__name__}, retrying in 20 s", flush=True)
            await asyncio.sleep(20)


def saved_minute(at: int) -> bool:
    return (int(at) // 60) % 10 == 0


def _minutely() -> None:
    db = _db()
    last_prune = 0.0
    while True:
        time.sleep(60 - time.time() % 60 + 1)
        rows = []
        for s in SYMBOLS:
            pic = _bands(s)
            if pic:
                _minutes[s].append(pic)
                rows.append({"symbol": s, "at": pic["at"], "mid": pic["mid"], "step": pic["step"],
                             "bids": pic["bids"], "asks": pic["asks"]})
        # saved every 10 minutes, the pictures the page's heatmap shows (heat, every=10); the minutes between are kept in
        # memory only (24 Dec 2026, data review step 4: every minute was saved, 2,880 writes a day, to show 288)
        if db and rows and saved_minute(rows[0]["at"]):
            try:
                db.table("orderbook_heat").upsert(rows, on_conflict="symbol,at").execute()
                if time.time() - last_prune > 3600:
                    db.table("orderbook_heat").delete().lt("at", int(time.time()) - (KEEP_HOURS + 2) * 3600).execute()
                    last_prune = time.time()
            except Exception as exc:
                print(f"orderbook: not saved ({type(exc).__name__})", flush=True)


def _load_saved() -> None:
    db = _db()
    if not db:
        return
    since = int(time.time()) - KEEP_HOURS * 3600
    for s in SYMBOLS:
        try:
            rows = (db.table("orderbook_heat").select("at, mid, step, bids, asks").eq("symbol", s).gte("at", since)
                    .order("at", desc=True).limit(1000).execute().data or [])     # newest first: 1,000 rows at most come back
        except Exception as exc:
            print(f"orderbook: saved minutes not read ({type(exc).__name__})", flush=True)
            return
        for r in reversed(rows):
            _minutes[s].append(r)
        print(f"orderbook: {len(rows)} saved minutes for one symbol", flush=True)


def start() -> None:
    """Start the recorder once (the data service's start-up). ORDERBOOK=off leaves it off."""
    global _started
    if _started or os.environ.get("ORDERBOOK", "on") == "off":
        return
    _started = True
    threading.Thread(target=_load_saved, daemon=True).start()
    threading.Thread(target=lambda: asyncio.run(_stream()), daemon=True).start()
    threading.Thread(target=_minutely, daemon=True).start()


def unbroken_minutes(times: list) -> int:
    """How long the recording has run without a break of more than 30 minutes (after a restart only every tenth minute
    is there, so counting pictures would say too little)."""
    if not times:
        return 0
    first = times[-1]
    for at in reversed(times):
        if first - at > 1800:
            break
        first = at
    return int((times[-1] - first) // 60) + 1


SHOW_RANGE = 0.08            # the page shows bands within 8% of the price


def heat(asset_key: str, hours: int = 24, every: int = 10) -> dict:
    """The page's heatmap: one picture every `every` minutes over the last `hours`, each as [time, mid, step,
    [[band, thousand dollars], ...]] with the band counted in steps from the mid (bids below 0, asks above), the
    latest minute's walls nearest the price (the key levels), and the recorder's state."""
    symbol = next((s for s, k in SYMBOLS.items() if k == asset_key), None)
    if not symbol:
        return {"available": False}
    since = time.time() - hours * 3600
    pics = [m for m in list(_minutes[symbol]) if m["at"] >= since]
    shown = [m for m in pics if (m["at"] // 60) % every == 0] or pics[-1:]
    if pics and shown[-1] is not pics[-1]:
        shown.append(pics[-1])

    def packed(m: dict) -> list:
        mid, step = float(m["mid"]), float(m["step"]) or 1.0
        bands = []
        for book in (m["bids"], m["asks"]):
            for k, v in book.items():
                price = float(k)
                if abs(price / mid - 1) <= SHOW_RANGE:
                    bands.append([round((price - mid) / step), round(v / 1000)])
        return [int(m["at"]), mid, step, bands]
    out = {"available": True, "symbol": symbol, "status": _status.get("stream"),
           "minutes": unbroken_minutes([m["at"] for m in pics]),
           "pictures": [packed(m) for m in shown], "walls": None}
    if pics:
        last = pics[-1]
        mid = float(last["mid"])

        def nearest(book: dict, below: bool):
            near = {float(k): v for k, v in book.items() if abs(float(k) / mid - 1) <= 0.03}
            if not near:
                return None
            big = sorted(near.values())[len(near) // 2] * 4          # a wall: four times the typical band nearby
            cands = [(k, v) for k, v in near.items() if v >= big and ((k < mid) if below else (k > mid))]
            if not cands:
                return None
            k, v = (max if below else min)(cands, key=lambda kv: kv[0])
            return {"price": k, "usd": v, "gap": round((k / mid - 1) * 100, 2)}
        out["walls"] = {"below": nearest(last["bids"], True), "above": nearest(last["asks"], False), "mid": mid,
                        "at": int(last["at"])}
    return out
