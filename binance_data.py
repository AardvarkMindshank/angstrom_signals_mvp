"""
Crypto candles from Binance's public market data (spot, against USDT), decided 10 Nov 2026: Binance for crypto
candles, Yahoo Finance for equities, for studies (history before 2017) and as the fallback for coins Binance does not
list.

* data-api.binance.vision is Binance's public market-data mirror: no account or key, reachable from our servers (GitHub
  runs in the US, where api.binance.com answers 451; the mirror answers 200, checked by .github/workflows/data-probe.yml).
* Every interval is Binance's own (15m, 30m, 1h, 4h, 12h, 1d, 1w), aligned to UTC like our crypto candles: 4h and 12h
  blocks start at 00:00 UTC, weeks on Monday.
* Volume is the quote volume (USDT traded), so it reads like Yahoo's dollar volume.
* A coin is matched to its Binance pair through its Yahoo ticker (BTC-USD -> BTCUSDT) or, for other coins, its CoinGecko
  symbol; a pair is used only if Binance lists it as trading, and (for symbol matches) only if its price agrees with
  CoinGecko's within PRICE_TOLERANCE, so a coin never borrows another coin's ticker.
"""

from __future__ import annotations

import threading
import time

import pandas as pd
import requests

BASE = "https://data-api.binance.vision"
INTERVAL = {"5m": "5m", "15m": "15m", "30m": "30m", "1h": "1h", "4h": "4h", "12h": "12h", "1D": "1d", "1W": "1w"}
STEP_MS = {"5m": 5 * 60_000, "15m": 15 * 60_000, "30m": 30 * 60_000, "1h": 3_600_000, "4h": 4 * 3_600_000, "12h": 12 * 3_600_000,
           "1D": 86_400_000, "1W": 7 * 86_400_000}
LIMIT = 1000                        # candles per request (Binance's maximum)
MAX_REQUESTS = 12                   # per load: 12,000 candles is far more than any chart range needs
FIRST_DAY = pd.Timestamp("2017-07-01", tz="UTC")   # Binance opened in July 2017
PRICE_TOLERANCE = 0.05
QUOTE = "USDT"
_HEADERS = {"User-Agent": "AngstromSignals/1.0 (market research dashboard)"}


class _Timed:
    """A value kept for `ttl` seconds."""

    def __init__(self, ttl: float):
        self.ttl, self.at, self.value, self.lock = ttl, 0.0, None, threading.Lock()

    def get(self, make):
        with self.lock:
            if self.value is None or time.time() - self.at > self.ttl:
                fresh = make()
                if fresh is not None:
                    self.value, self.at = fresh, time.time()
            return self.value


def _get(path: str, params: dict | None = None, timeout: float = 15):
    r = requests.get(BASE + path, params=params or {}, headers=_HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.json()


# ----------------------------------------------------------------------------------------------- the last 24 hours
# Crypto's day is the last 24 hours to the latest price, as Binance, CoinGecko and eToro show it (Angus, 11 Dec 2026:
# the app and the videos must agree, and a day that resets at midnight UTC, 07:00 Bangkok, is no day for a market that
# never closes). One request gives every pair's figures; they are kept a minute.

_DAY: dict = {"rows": {}, "retry": 0.0}            # rows: pair -> (when read, its figures or None)
_DAY_LOCK = threading.Lock()
_UNKNOWN_PAIRS: dict[str, float] = {}               # pairs Binance says it doesn't know, and when each may be asked again
DAY_KEEP, DAY_LAST_GOOD, DAY_RETRY, DAY_UNKNOWN = 60, 300, 15, 3600    # seconds


def _bad_symbol(exc) -> bool:
    """Did Binance answer "Invalid symbol" (its code -1121)? Any other refusal says nothing about the pairs."""
    r = getattr(exc, "response", None)
    if getattr(r, "status_code", None) != 400:
        return False
    try:
        return (r.json() or {}).get("code") == -1121
    except Exception:
        return False


def day_tickers(pairs, get=_get) -> dict[str, dict] | None:
    """{pair: {"last": price now, "open": price 24 hours earlier, "at": when "last" was (UTC)}} for these pairs only
    (24 Dec 2026, data review step 1: it used to ask for every pair on Binance, about 0.8 MB, to use about 16). None when
    Binance couldn't be asked. One pair it doesn't know refuses the whole request, so the list is halved until that
    pair is alone."""
    import json

    names = sorted({str(p) for p in pairs if p and _UNKNOWN_PAIRS.get(p, 0) <= time.time()})
    if not names:
        return {}
    try:
        rows = get("/api/v3/ticker/24hr", {"type": "MINI", "symbols": json.dumps(names, separators=(",", ":"))}, timeout=20)
    except Exception as exc:
        if not _bad_symbol(exc):
            return None
        if len(names) == 1:
            _UNKNOWN_PAIRS[names[0]] = time.time() + DAY_UNKNOWN
            return {}
        half = len(names) // 2
        first, second = day_tickers(names[:half], get), day_tickers(names[half:], get)
        return None if first is None or second is None else {**first, **second}
    out = {}
    for r in rows if isinstance(rows, list) else []:
        try:
            last, opn = float(r["lastPrice"]), float(r["openPrice"])
        except (KeyError, TypeError, ValueError):
            continue
        if last > 0 and opn > 0:
            out[r.get("symbol")] = {"last": last, "open": opn, "at": pd.Timestamp(int(r.get("closeTime") or 0), unit="ms", tz="UTC")}
    return out


def day_ticker(pair: str | None, get=_get) -> dict | None:
    """One pair's last 24 hours, kept a minute. A look that finds it missing asks for every pair this process uses, in
    one request. When Binance can't be asked, the last figures stand for up to 5 minutes and it is tried again in 15 s."""
    if not pair or _UNKNOWN_PAIRS.get(pair, 0) > time.time():
        return None
    with _DAY_LOCK:
        now = time.time()
        at, row = _DAY["rows"].get(pair, (0.0, None))
        if now - at > DAY_KEEP and now >= _DAY["retry"]:
            want = {p for p in KNOWN_PAIRS.values() if p} | {pair}
            got = day_tickers(want, get)
            if got is None:
                _DAY["retry"] = time.time() + DAY_RETRY
            else:
                _DAY["rows"].update({p: (now, got.get(p)) for p in want})
                at, row = now, got.get(pair)
        return row if now - at <= DAY_LAST_GOOD else None


# ----------------------------------------------------------------------------------------------- pairs

_PAIRS = _Timed(6 * 3600)


def trading_pairs(get=_get) -> dict[str, str]:
    """{base asset: pair} for every spot pair against USDT that is trading now (e.g. {"BTC": "BTCUSDT"})."""
    def make():
        try:
            info = get("/api/v3/exchangeInfo", {"permissions": "SPOT"})
        except Exception:
            return None
        return {s["baseAsset"]: s["symbol"] for s in info.get("symbols") or []
                if s.get("quoteAsset") == QUOTE and s.get("status") == "TRADING"}
    return _PAIRS.get(make) or {}


KNOWN_PAIRS: dict[str, str | None] = {}     # coin id -> pair, or None (not on Binance), from the crypto universe
# CoinGecko's ticker -> Binance's ticker for the same coin, where they differ (29 Dec 2026). Still price-checked like any
# other match. BitTorrent's new token (BTT on CoinGecko since the 1:1000 swap of Feb 2022) trades on Binance as BTTC;
# without this it was priced from Yahoo, which rounds its price (about 0.0000004) to 0 or 0.000001 on some days.
BINANCE_TICKERS = {"BTT": "BTTC"}


def register(pairs_by_id: dict[str, str | None]) -> None:
    """Remember the crypto universe's checked pairs (crypto_universe.register), so no lookup is needed for them."""
    KNOWN_PAIRS.update(pairs_by_id)


def pair_for(kind: str, asset_id: str, yahoo_symbol: str | None = None, coingecko: dict | None = None,
             pairs: dict | None = None, price_of=None) -> str | None:
    """The Binance pair for a coin, or None. `coingecko` (optional): {"symbol", "current_price"} for coins without a
    Yahoo ticker; then the pair must agree on price."""
    if kind != "crypto":
        return None
    if asset_id in KNOWN_PAIRS:
        return KNOWN_PAIRS[asset_id]
    pairs = trading_pairs() if pairs is None else pairs
    if yahoo_symbol and yahoo_symbol.upper().endswith("-USD"):
        base = yahoo_symbol.upper()[:-4]
        if base in pairs:
            return pairs[base]
    if coingecko and coingecko.get("symbol"):
        base = str(coingecko["symbol"]).upper()
        pair = pairs.get(base) or pairs.get(BINANCE_TICKERS.get(base, base))
        if pair and price_of is not None:
            theirs, ours = price_of(pair), coingecko.get("current_price")
            if theirs and ours and abs(theirs / ours - 1) <= PRICE_TOLERANCE:
                return pair
    return None


# ----------------------------------------------------------------------------------------------- candles

def klines(pair: str, interval: str, start: pd.Timestamp | None, get=_get) -> pd.DataFrame:
    """Candles from `start` (or Binance's first) to now: open, high, low, close, volume (quote, USDT); index = candle
    start (UTC). The newest candle may still be forming (chart_data.mark_forming marks it)."""
    step = STEP_MS[interval]
    begin = max(pd.Timestamp(start) if start is not None else FIRST_DAY, FIRST_DAY)
    reach = pd.Timestamp.now(tz="UTC") - pd.Timedelta(milliseconds=step * (LIMIT * MAX_REQUESTS - 1))
    begin = max(begin, reach)               # paging runs forward, so start late enough to reach the newest candle
    since = int(begin.timestamp() * 1000)
    rows: list = []
    for _ in range(MAX_REQUESTS):
        part = get("/api/v3/klines", {"symbol": pair, "interval": INTERVAL[interval], "startTime": since,
                                      "limit": LIMIT})
        if not part:
            break
        rows.extend(part)
        if len(part) < LIMIT:
            break
        since = int(part[-1][0]) + step
    if not rows:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"],
                            index=pd.DatetimeIndex([], tz="UTC"))
    frame = pd.DataFrame({
        "open": [float(r[1]) for r in rows], "high": [float(r[2]) for r in rows],
        "low": [float(r[3]) for r in rows], "close": [float(r[4]) for r in rows],
        "volume": [float(r[7]) for r in rows],
    }, index=pd.to_datetime([int(r[0]) for r in rows], unit="ms", utc=True))
    return frame[~frame.index.duplicated(keep="last")].sort_index()


_COINS: dict = {}                       # coin id -> (when it runs out, CoinGecko's answer or None)
NOT_ON_BINANCE: set = set()             # coin ids the coin list looked up and found no pair for: not asked again
_VERDICTS: dict = {}                    # what a price check decided -> (when, answer); an answer stands for a day
COIN_KEEP, COIN_NONE, COIN_FAILED, VERDICT_KEEP = 300, 86_400, 600, 86_400       # seconds
SAME_COIN = 0.15                        # a daily close against a price now may differ this much and be the same coin


def coingecko_coin(asset_id: str) -> dict | None:
    """{"symbol", "current_price"} from CoinGecko for one coin id. The price is kept 5 minutes (it is compared with
    another price now), "no such coin" a day, and a refusal 10 minutes: it used to stand a day as "no such coin"."""
    hit = _COINS.get(asset_id)
    if hit and time.time() < hit[0]:
        return hit[1]
    found, keep = None, COIN_FAILED
    try:
        r = requests.get("https://api.coingecko.com/api/v3/coins/markets", headers=_HEADERS, timeout=10,
                         params={"vs_currency": "usd", "ids": asset_id, "per_page": 1, "page": 1})
        if r.status_code == 200:
            rows = r.json()
            found = {"symbol": rows[0].get("symbol"), "current_price": rows[0].get("current_price")} if rows else None
            keep = COIN_KEEP if found else COIN_NONE
    except Exception:
        pass
    _COINS[asset_id] = (time.time() + keep, found)
    return found


def ask_coins(asset_ids) -> None:
    """Put several coins to CoinGecko in one request, before anything asks for them one by one."""
    ids = sorted({str(a) for a in asset_ids if a not in KNOWN_PAIRS and time.time() >= (_COINS.get(a) or (0,))[0]})[:250]
    if not ids:
        return
    rows, keep = [], COIN_FAILED
    try:
        r = requests.get("https://api.coingecko.com/api/v3/coins/markets", headers=_HEADERS, timeout=15,
                         params={"vs_currency": "usd", "ids": ",".join(ids), "per_page": 250, "page": 1})
        if r.status_code == 200:
            rows, keep = r.json(), COIN_NONE
    except Exception:
        pass
    for a in ids:
        _COINS[a] = (time.time() + keep, None)
    for row in rows:
        _COINS[row.get("id")] = (time.time() + COIN_KEEP, {"symbol": row.get("symbol"), "current_price": row.get("current_price")})


def _kept(what: str, asset_id: str):
    """A price check's earlier answer: a yes stands for a day, a no ten minutes (a coin that moved fast between the two
    prices would otherwise go without its prices for a day)."""
    at, answer = _VERDICTS.get((what, asset_id)) or (0.0, None)
    return (answer,) if time.time() - at < (VERDICT_KEEP if answer else COIN_FAILED) else None


def checked_pair(asset_id: str, yahoo_ticker: str | None = None) -> str | None:
    """The coin's Binance pair, one way for every reader (25 Dec 2026): the coin list's own (price-checked overnight), or
    by a ticker from our own tables, or by its CoinGecko symbol when both prices agree. Never by a symbol alone: two
    coins can share one. None: not on Binance, or not confirmed."""
    if asset_id in KNOWN_PAIRS:
        return KNOWN_PAIRS[asset_id]
    # our own hand-checked tables: the ticker given, and the coin's plain one (Yahoo's can carry a number: ARB11841-USD)
    from data_fetchers import YF_BY_COINGECKO_ID

    for ticker in (yahoo_ticker, YF_BY_COINGECKO_ID.get(asset_id)):
        pair = pair_for("crypto", asset_id, ticker) if ticker else None
        if pair:
            return pair
    if asset_id in NOT_ON_BINANCE:
        return None
    hit = _kept("pair", asset_id)
    if hit:
        return hit[0]
    coin = coingecko_coin(asset_id)
    if not coin:
        return None
    base = trading_pairs().get(str(coin.get("symbol") or "").upper())
    pair = pair_for("crypto", asset_id, None, coin, price_of=last_price)
    if pair or not base or (last_price(base) and coin.get("current_price")):      # decided, not merely unanswered
        if trading_pairs():
            _VERDICTS[("pair", asset_id)] = (time.time(), pair)
    return pair


def same_coin(asset_id: str, price: float) -> bool | None:
    """Is another source's latest price this coin's? Against its Binance pair, else CoinGecko. None: nothing to compare."""
    if KNOWN_PAIRS.get(asset_id, "") is None:       # the coin list checked its Yahoo ticker overnight
        return True
    hit = _kept("yahoo", asset_id)
    if hit:
        return hit[0]
    pair = checked_pair(asset_id)
    ours = (last_price(pair) if pair else None) or (coingecko_coin(asset_id) or {}).get("current_price")
    if not ours or not price:
        return None
    verdict = abs(float(price) / float(ours) - 1) <= SAME_COIN
    _VERDICTS[("yahoo", asset_id)] = (time.time(), verdict)
    return verdict


_PRICES = _Timed(60)


def price_at(pair: str | None, at, get=_get) -> float | None:
    """The pair's price at a past moment (the open of that minute's candle). None when it can't be read."""
    if not pair:
        return None
    try:
        rows = get("/api/v3/klines", {"symbol": pair, "interval": "1m", "limit": 1,
                                      "startTime": int(pd.Timestamp(at).timestamp() // 60 * 60_000)})
        return float(rows[0][1]) if rows else None
    except Exception:
        return None


def last_price(pair: str, get=_get) -> float | None:
    def make():
        try:
            return {t["symbol"]: float(t["price"]) for t in get("/api/v3/ticker/price")}
        except Exception:
            return None
    return (_PRICES.get(make) or {}).get(pair)
