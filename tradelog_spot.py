"""Trade Log for the spot exchanges, Coinbase and Binance (28 Nov 2026) and Kraken (7 Dec 2026), beside eToro (tradelog.py).

eToro hands over finished positions. Spot exchanges list single buys and sells ("fills"), so trades are paired here:
every sell closes the oldest coins still held (first in, first out), and becomes one round trip for the amount sold.
Coins bought and not yet sold are open positions. Coins sold that were never bought on this platform (moved in from
elsewhere) have no known entry, so that part of a sell is left out rather than guessed. Everything is valued in US
dollars: USD and the dollar stablecoins count 1:1, any other quote currency at that day's close against USDT (Binance's
public market data, which needs no key).

Keys are read-only and never logged. Coinbase signs each request with the member's CDP key (a short-lived token).
Binance answers only from outside the US while the worker runs in the US, so its signed requests go through the data
service in Singapore (service/app.py, /relay/binance), which passes them on without ever seeing the secret.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import requests

STABLE = {"USD", "USDT", "USDC", "FDUSD", "BUSD", "DAI", "TUSD", "USDP", "PYUSD", "USDS"}
PUBLIC = "https://data-api.binance.vision"


class SpotError(Exception):
    """A plain-words problem with a member's key or the exchange, safe to show (never contains the key)."""


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _iso(ms_or_text) -> str:
    if isinstance(ms_or_text, (int, float)):
        return datetime.fromtimestamp(ms_or_text / 1000, tz=timezone.utc).isoformat()
    return datetime.fromisoformat(str(ms_or_text).replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()


# ---- dollar prices from Binance's public market data (no key) ---------------------------------------------------

class Prices:
    """Daily closes in USD per asset, loaded once per pass: usd(asset, when) and now(asset)."""

    def __init__(self, session=None):
        self.session = session or requests.Session()
        self.daily: dict[str, dict[str, float]] = {}
        self.latest: dict[str, float] | None = None

    def _get(self, path: str, params: dict):
        r = self.session.get(PUBLIC + path, params=params, timeout=20)
        r.raise_for_status()
        return r.json()

    def usd(self, asset: str, when_iso: str) -> float | None:
        asset = asset.upper()
        if asset in STABLE:
            return 1.0
        if asset not in self.daily:
            closes: dict[str, float] = {}
            try:
                start = int((datetime.now(timezone.utc) - timedelta(days=3 * 365)).timestamp() * 1000)
                for _ in range(2):
                    rows = self._get("/api/v3/klines", {"symbol": f"{asset}USDT", "interval": "1d", "startTime": start,
                                                         "limit": 1000})
                    for k in rows:
                        closes[datetime.fromtimestamp(k[0] / 1000, tz=timezone.utc).strftime("%Y-%m-%d")] = float(k[4])
                    if len(rows) < 1000:
                        break
                    start = int(rows[-1][0]) + 86_400_000
            except Exception:
                pass
            self.daily[asset] = closes
        day = when_iso[:10]
        closes = self.daily[asset]
        if day in closes:
            return closes[day]
        earlier = [d for d in closes if d <= day]
        return closes[max(earlier)] if earlier else None

    def now(self, asset: str) -> float | None:
        asset = asset.upper()
        if asset in STABLE:
            return 1.0
        if self.latest is None:
            try:
                self.latest = {r["symbol"]: float(r["price"]) for r in self._get("/api/v3/ticker/price", {})}
            except Exception:
                self.latest = {}
        return self.latest.get(f"{asset}USDT")


# ---- first in, first out: fills → round trips and open lots ------------------------------------------------------

def pair_trades(platform: str, fills: list[dict]) -> tuple[list[dict], dict[str, list[dict]]]:
    """fills: {id, asset, side ("buy"/"sell"), qty, price_usd, fee_usd, at (ISO)}. Returns (round trips, open lots by
    asset). One round trip per sell, for the coins it closed; a sell larger than what was bought here closes only
    what was bought here."""
    lots: dict[str, list[dict]] = {}
    trips = []
    for f in sorted(fills, key=lambda x: (x["at"], 0 if x["side"] == "buy" else 1)):
        asset, qty = f["asset"], f["qty"]
        if qty <= 0 or not f.get("price_usd"):
            continue
        held = lots.setdefault(asset, [])
        if f["side"] == "buy":
            held.append({"qty": qty, "cost": qty * f["price_usd"] + (f.get("fee_usd") or 0), "at": f["at"]})
            continue
        left, cost, used, first = qty, 0.0, 0.0, None
        while left > 1e-12 and held:
            lot = held[0]
            take = min(left, lot["qty"])
            share = take / lot["qty"]
            cost += lot["cost"] * share
            lot["cost"] -= lot["cost"] * share
            lot["qty"] -= take
            used += take
            left -= take
            first = first or lot["at"]
            if lot["qty"] <= 1e-12:
                held.pop(0)
        if used <= 1e-12:
            continue
        fee = (f.get("fee_usd") or 0) * (used / qty)
        proceeds = used * f["price_usd"] - fee
        net = proceeds - cost
        trips.append({
            "platform": platform,
            "position_id": f"{platform}:{f['id']}",
            "instrument_id": asset,
            "symbol": asset[:40],
            "name": asset[:120],
            "asset_class": "crypto",
            "direction": "long",
            "opened_at": first,
            "closed_at": f["at"],
            "entry_price": round(cost / used, 10),
            "exit_price": f["price_usd"],
            "units": used,
            "invested_usd": round(cost, 2),
            "leverage": 1,
            "fees_usd": round(fee, 4),
            "net_result_usd": round(net, 2),
            "result_pct": round(net / cost * 100, 2) if cost else None,
            "copied": False,
            "parts": 1,
        })
    trips.sort(key=lambda t: t["closed_at"], reverse=True)
    return trips, {a: [x for x in v if x["qty"] > 1e-12] for a, v in lots.items()}


def open_rows(platform: str, balances: dict[str, float], lots: dict[str, list[dict]], prices: Prices,
              names: dict[str, str] | None = None, min_usd: float = 1.0) -> tuple[list[dict], float]:
    """What is held now, as trade_open_positions rows (coins, not cash), and the cash in dollar stablecoins."""
    names = names or {}
    rows, cash = [], 0.0
    for asset, units in balances.items():
        if units <= 0:
            continue
        if asset in STABLE:
            cash += units
            continue
        price = prices.now(asset)
        if not price or units * price < min_usd:
            continue
        mine = lots.get(asset) or []
        known_units = sum(x["qty"] for x in mine)
        known_cost = sum(x["cost"] for x in mine)
        entry = known_cost / known_units if known_units > 0 else None
        invested = entry * units if entry else None
        value = units * price
        rows.append({
            "platform": platform, "position_id": f"{platform}:hold:{asset}", "instrument_id": asset,
            "symbol": asset[:40], "name": (names.get(asset) or asset)[:120], "asset_class": "crypto",
            "direction": "long", "opened_at": min((x["at"] for x in mine), default=None),
            "entry_price": round(entry, 10) if entry else None, "current_price": price, "units": units,
            "invested_usd": round(invested, 2) if invested else None, "value_usd": round(value, 2),
            "pnl_usd": round(value - invested, 2) if invested else None, "leverage": 1, "copied": False,
        })
    rows.sort(key=lambda r: -(r["value_usd"] or 0))
    return rows, round(cash, 2)


# ---- Coinbase (Advanced Trade API, a CDP key with View permission) -----------------------------------------------

COINBASE = "api.coinbase.com"


def coinbase_token(keys: dict, method: str, path: str) -> str:
    """The short-lived signed token Coinbase asks for on each request (ES256 for ECDSA keys, EdDSA for Ed25519)."""
    import jwt
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    name, secret = str(keys.get("api_key") or "").strip(), str(keys.get("api_secret") or "").strip()
    if not name or not secret:
        raise SpotError("The saved Coinbase key is incomplete. Connect again.")
    now = int(time.time())
    claims = {"sub": name, "iss": "cdp", "nbf": now, "exp": now + 120, "uri": f"{method} {COINBASE}{path}"}
    head = {"kid": name, "nonce": secrets.token_hex(16)}
    secret = secret.replace("\\n", "\n")
    if "BEGIN" in secret:
        return jwt.encode(claims, secret, algorithm="ES256", headers=head)
    import base64
    raw = base64.b64decode(secret)
    key = Ed25519PrivateKey.from_private_bytes(raw[:32])
    return jwt.encode(claims, key, algorithm="EdDSA", headers=head)


def _coinbase_get(session, keys: dict, path: str, params: dict | None = None) -> dict:
    token = coinbase_token(keys, "GET", path)
    r = session.get(f"https://{COINBASE}{path}", params=params or {}, timeout=30,
                    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    if r.status_code in (401, 403):
        raise SpotError("Coinbase refused the key. Check it has View permission and was pasted whole, then connect again.")
    if r.status_code >= 400:
        raise SpotError(f"Coinbase answered {r.status_code}. It will try again later.")
    return r.json()


def coinbase_fills(session, keys: dict, since: str | None, prices: Prices) -> list[dict]:
    """Every fill since `since` (ISO) or all of them, as pair_trades fills. Product ids are BASE-QUOTE."""
    out, cursor = [], ""
    for _ in range(200):                                   # 250 a page: up to 50,000 fills
        params = {"limit": 250}
        if cursor:
            params["cursor"] = cursor
        if since:
            params["start_sequence_timestamp"] = since
        body = _coinbase_get(session, keys, "/api/v3/brokerage/orders/historical/fills", params)
        for f in body.get("fills") or []:
            if str(f.get("trade_type") or "FILL") != "FILL":
                continue
            base, _, quote = str(f.get("product_id") or "").partition("-")
            price, size = _num(f.get("price")), _num(f.get("size"))
            if not base or price <= 0 or size <= 0:
                continue
            qty = size / price if f.get("size_in_quote") else size
            at = _iso(f.get("trade_time"))
            rate = prices.usd(quote, at) if quote else None
            if not rate:
                continue
            out.append({"id": f.get("trade_id") or f.get("entry_id"), "asset": base.upper(),
                        "side": "buy" if str(f.get("side")).upper() == "BUY" else "sell", "qty": qty,
                        "price_usd": price * rate, "fee_usd": _num(f.get("commission")) * rate, "at": at})
        cursor = body.get("cursor") or ""
        if not cursor or not body.get("fills"):
            break
    return out


def coinbase_balances(session, keys: dict) -> dict[str, float]:
    out: dict[str, float] = {}
    cursor = ""
    for _ in range(20):
        params = {"limit": 250}
        if cursor:
            params["cursor"] = cursor
        body = _coinbase_get(session, keys, "/api/v3/brokerage/accounts", params)
        for a in body.get("accounts") or []:
            cur = str(a.get("currency") or "").upper()
            amt = _num((a.get("available_balance") or {}).get("value")) + _num((a.get("hold") or {}).get("value"))
            if cur and amt > 0:
                out[cur] = out.get(cur, 0.0) + amt
        if not body.get("has_next"):
            break
        cursor = body.get("cursor") or ""
    return out


# ---- Binance (spot and Convert, a key with Enable Reading only), through the Singapore relay ------------------------

BINANCE_PATHS = {"/api/v3/account", "/api/v3/myTrades", "/sapi/v1/convert/tradeFlow", "/sapi/v1/account/apiRestrictions"}


def _relay() -> tuple[str, str]:
    base = (os.getenv("DATA_URL") or "https://marketnavi-data.onrender.com").rstrip("/")
    token = (os.getenv("BINANCE_RELAY_TOKEN") or "").strip()
    if not token:
        raise SpotError("Binance isn't set up on the server yet. It will try again later.")
    return base, token


def binance_signed(keys: dict, params: dict) -> str:
    """The signed query string (HMAC-SHA256 of the query with the secret)."""
    secret = str(keys.get("api_secret") or "").strip()
    query = urlencode({**params, "timestamp": int(time.time() * 1000), "recvWindow": 60000})
    return query + "&signature=" + hmac.new(secret.encode(), query.encode(), hashlib.sha256).hexdigest()


def _binance_get(session, keys: dict, path: str, params: dict | None = None):
    if not keys.get("api_key") or not keys.get("api_secret"):
        raise SpotError("The saved Binance key is incomplete. Connect again.")
    base, token = _relay()
    r = None
    for attempt in range(3):              # the data service may be waking up (Render answers 502/503 meanwhile)
        try:
            r = session.post(f"{base}/relay/binance", timeout=60, headers={"X-Relay-Token": token},
                             json={"path": path, "query": binance_signed(keys, params or {}), "api_key": keys["api_key"]})
        except Exception:
            r = None
        if r is not None and r.status_code not in (502, 503, 504):
            break
        time.sleep(8)
    if r is None or r.status_code in (502, 503, 504):
        raise SpotError("The Binance relay isn't answering. It will try again later.")
    if r.status_code == 403:
        raise SpotError("The Binance relay password doesn't match: BINANCE_RELAY_TOKEN must be the same in GitHub and Render.")
    if r.status_code == 404:
        raise SpotError("The data service doesn't have the Binance relay yet. It will try again later.")
    if r.status_code != 200:
        raise SpotError(f"The Binance relay answered {r.status_code}. It will try again later.")
    got = r.json()
    status, body = got.get("status"), got.get("body")
    if status in (401, 403) or (isinstance(body, dict) and body.get("code") in (-2014, -2015, -1022)):
        raise SpotError("Binance refused the key. Check it has Enable Reading ticked and was pasted whole, then connect again.")
    if status and status >= 400:
        msg = body.get("msg") if isinstance(body, dict) else ""
        raise SpotError(f"Binance answered {status}{': ' + str(msg)[:120] if msg else ''}. It will try again later.")
    return body


READ_ONLY_REFUSED = {
    "binance": "This Binance key can trade or move money. MarketNavi only accepts read-only keys: delete it on Binance and "
               "connect a new one with only Enable Reading ticked.",
    "coinbase": "This Coinbase key can trade or move money. MarketNavi only accepts read-only keys: delete it on Coinbase "
                "and connect a new one with only View permission.",
}


def check_read_only(session, platform: str, keys: dict) -> None:
    """Refuse a key that can trade or move money (security review, 19 Dec 2026): read-only connections must stay
    read-only. Binance and Coinbase say what a key may do; Kraken and eToro can't be asked, so their guide says it."""
    if platform == "binance":
        r = _binance_get(session, keys, "/sapi/v1/account/apiRestrictions", {})
        if not isinstance(r, dict) or "enableReading" not in r:            # an empty or odd answer: never assume safe
            raise SpotError("Binance didn't say what this key may do. It will try again later.")
        # anything switched on except reading counts, including permissions Binance adds later
        risky = any(v is True for k, v in r.items()
                    if k.startswith(("enable", "permits")) and k not in ("enableReading", "enableFixReadOnly"))
    elif platform == "coinbase":
        r = _coinbase_get(session, keys, "/api/v3/brokerage/key_permissions")
        if not isinstance(r, dict) or "can_trade" not in r:
            raise SpotError("Coinbase didn't say what this key may do. It will try again later.")
        risky = bool(r.get("can_trade") or r.get("can_transfer"))
    else:
        return
    if risky:
        raise SpotError(READ_ONLY_REFUSED[platform])


def binance_symbols(session) -> dict[str, tuple[str, str]]:
    """Every trading spot symbol → (base, quote), from the public market data."""
    r = session.get(PUBLIC + "/api/v3/exchangeInfo", params={"permissions": "SPOT"}, timeout=30)
    r.raise_for_status()
    return {s["symbol"]: (s["baseAsset"], s["quoteAsset"]) for s in r.json().get("symbols") or []
            if s.get("status") == "TRADING"}


def binance_balances(session, keys: dict) -> dict[str, float]:
    body = _binance_get(session, keys, "/api/v3/account", {"omitZeroBalances": "true"})
    out = {}
    for b in (body or {}).get("balances") or []:
        amt = _num(b.get("free")) + _num(b.get("locked"))
        asset = str(b.get("asset") or "").upper()
        if asset.startswith("LD") and len(asset) > 3:        # Simple Earn "LD" receipts are the same coin, earning
            asset = asset[2:]
        if amt > 0 and asset:
            out[asset] = out.get(asset, 0.0) + amt
    return out


def binance_converts(session, keys: dict, prices: Prices, since: datetime, until: datetime, deadline: float) -> list[dict]:
    """Convert history in 30-day windows (Binance's limit), newest first, as pair_trades fills (a sell of one coin and
    a buy of the other)."""
    out, end = [], until
    while end > since and time.monotonic() < deadline:
        start = max(since, end - timedelta(days=30))
        body = _binance_get(session, keys, "/sapi/v1/convert/tradeFlow",
                            {"startTime": int(start.timestamp() * 1000), "endTime": int(end.timestamp() * 1000),
                             "limit": 1000})
        for c in (body or {}).get("list") or []:
            if str(c.get("orderStatus") or "SUCCESS") != "SUCCESS":
                continue
            at = _iso(int(c.get("createTime") or 0))
            fa, ta = str(c.get("fromAsset") or "").upper(), str(c.get("toAsset") or "").upper()
            fq, tq = _num(c.get("fromAmount")), _num(c.get("toAmount"))
            if not (fa and ta and fq > 0 and tq > 0):
                continue
            if fa in STABLE:
                value = fq
            elif ta in STABLE:
                value = tq
            else:                                          # coin for coin: the dollar value of either side
                pt, pf = prices.usd(ta, at), prices.usd(fa, at)
                value = tq * pt if pt else (fq * pf if pf else 0)
            if not value:
                continue
            oid = c.get("orderId") or c.get("quoteId")
            if fa not in STABLE:
                out.append({"id": f"cv{oid}s", "asset": fa, "side": "sell", "qty": fq, "price_usd": value / fq,
                            "fee_usd": 0.0, "at": at})
            if ta not in STABLE:
                out.append({"id": f"cv{oid}b", "asset": ta, "side": "buy", "qty": tq, "price_usd": value / tq,
                            "fee_usd": 0.0, "at": at})
        end = start
    return out


def last_ids(fills: list[dict]) -> dict[str, int]:
    """The newest Binance trade id already kept, per symbol (fill ids are "SYMBOL-id")."""
    out: dict[str, int] = {}
    for f in fills:
        sym, _, tid = str(f.get("id") or "").rpartition("-")
        if sym and tid.isdigit() and not sym.startswith("cv"):
            out[sym] = max(out.get(sym, -1), int(tid))
    return out


def binance_trades(session, keys: dict, prices: Prices, symbols: list[str], pairs: dict[str, tuple[str, str]],
                   deadline: float, known: dict[str, int] | None = None) -> list[dict]:
    """Spot trades on the given symbols (Binance asks one symbol at a time), as pair_trades fills: from the first
    trade (fromId 0) the first time, then only those after the newest one kept."""
    out, known = [], known or {}
    for sym in symbols:
        if time.monotonic() > deadline:
            break
        base, quote = pairs[sym]
        from_id = known.get(sym, -1) + 1
        for _ in range(20):
            params = {"symbol": sym, "limit": 1000, "fromId": from_id}
            rows = _binance_get(session, keys, "/api/v3/myTrades", params) or []
            for t in rows:
                at = _iso(int(t.get("time") or 0))
                rate = prices.usd(quote, at)
                qty, price = _num(t.get("qty")), _num(t.get("price"))
                if not rate or qty <= 0:
                    continue
                fee_rate = prices.usd(str(t.get("commissionAsset") or quote), at) or 0
                out.append({"id": f"{sym}-{t.get('id')}", "asset": base.upper(),
                            "side": "buy" if t.get("isBuyer") else "sell", "qty": qty, "price_usd": price * rate,
                            "fee_usd": _num(t.get("commission")) * fee_rate, "at": at})
            if len(rows) < 1000:
                break
            from_id = int(rows[-1]["id"]) + 1
    return out


def binance_symbols_to_check(balances: dict[str, float], converted: set[str], watched: set[str],
                             pairs: dict[str, tuple[str, str]], cap: int = 80) -> list[str]:
    """Binance gives trade history one symbol at a time: the coins held, converted or watched, against the usual
    quotes, where Binance lists that pair."""
    coins = [a for a in dict.fromkeys(list(balances) + sorted(converted) + sorted(watched)) if a and a not in STABLE]
    out = []
    for coin in coins:
        for quote in ("USDT", "USDC", "FDUSD", "BTC", "BNB", "ETH", "EUR"):
            sym = coin + quote
            if sym in pairs and pairs[sym] == (coin, quote):
                out.append(sym)
    return out[:cap]


# ---- the stored fills, so each pass asks only for what is new --------------------------------------------------------

def merge(cache: dict | None, fresh: list[dict]) -> list[dict]:
    """The connection's known fills plus new ones, by id (a fill seen twice is kept once)."""
    by_id = {str(f["id"]): f for f in (cache or {}).get("fills") or []}
    for f in fresh:
        by_id[str(f["id"])] = f
    return sorted(by_id.values(), key=lambda f: f["at"])


# ---- Kraken (7 Dec 2026): a key with Query Funds and Query Closed Orders & Trades only -----------------------------

KRAKEN = "https://api.kraken.com"
# Kraken's own names for a few coins, and the suffixes it puts on balances held in Earn or staking
KRAKEN_NAMES = {"XBT": "BTC", "XXBT": "BTC", "XDG": "DOGE", "XXDG": "DOGE", "XETH": "ETH", "XXRP": "XRP", "XLTC": "LTC",
                "XXLM": "XLM", "XETC": "ETC", "XZEC": "ZEC", "XXMR": "XMR", "XREP": "REP", "XMLN": "MLN",
                "ETH2": "ETH", "ZUSD": "USD", "ZEUR": "EUR", "ZGBP": "GBP", "ZCAD": "CAD", "ZJPY": "JPY", "ZAUD": "AUD", "ZCHF": "CHF"}


def kraken_asset(code: str) -> str:
    """'XXBT' or 'XBT.F' → 'BTC', 'ZUSD' → 'USD', 'SOL.S' → 'SOL'."""
    c = str(code or "").upper().split(".")[0]
    if c in KRAKEN_NAMES:
        return KRAKEN_NAMES[c]
    if len(c) == 4 and c[0] in "XZ" and c[1:] in KRAKEN_NAMES:
        return KRAKEN_NAMES[c[1:]]
    return c


def kraken_sign(secret: str, path: str, nonce: str, body: str) -> str:
    """Kraken's API-Sign: HMAC-SHA512 (key: the base64-decoded secret) of the path and SHA-256 of nonce + body."""
    import base64
    digest = hashlib.sha256((nonce + body).encode()).digest()
    mac = hmac.new(base64.b64decode(secret), path.encode() + digest, hashlib.sha512)
    return base64.b64encode(mac.digest()).decode()


def _kraken_post(session, keys: dict, path: str, data: dict | None = None) -> dict:
    key, secret = str(keys.get("api_key") or "").strip(), str(keys.get("api_secret") or "").strip()
    if not key or not secret:
        raise SpotError("The saved Kraken key is incomplete. Connect again.")
    nonce = str(int(time.time() * 1000))
    body = urlencode({"nonce": nonce, **(data or {})})
    try:
        sign = kraken_sign(secret, path, nonce, body)
    except Exception:
        raise SpotError("The saved Kraken private key isn't valid. Copy it again from Kraken and connect again.")
    r = session.post(KRAKEN + path, data=body, timeout=30,
                     headers={"API-Key": key, "API-Sign": sign, "Content-Type": "application/x-www-form-urlencoded"})
    if r.status_code >= 500:
        raise SpotError(f"Kraken answered {r.status_code}. It will try again later.")
    j = r.json()
    errs = [str(e) for e in j.get("error") or []]
    if errs:
        e = errs[0]
        if "Invalid key" in e or "Invalid signature" in e:
            raise SpotError("Kraken refused the key. Check it was pasted whole (both parts), then connect again.")
        if "Permission denied" in e:
            raise SpotError("Kraken says the key lacks a permission. It needs Query Funds and Query Closed Orders & Trades.")
        if "Rate limit" in e or "Invalid nonce" in e:
            raise SpotError("Kraken asked us to slow down. It will try again later.")
        raise SpotError(f"Kraken answered: {e[:80]}. It will try again later.")
    return j.get("result") or {}


def kraken_pairs(session) -> dict[str, tuple[str, str]]:
    """Every Kraken pair name (and its other spellings) → (base, quote) in common names, from public data."""
    r = session.get(KRAKEN + "/0/public/AssetPairs", timeout=30)
    r.raise_for_status()
    out = {}
    for name, p in (r.json().get("result") or {}).items():
        base, quote = kraken_asset(p.get("base")), kraken_asset(p.get("quote"))
        for k in (name, p.get("altname"), (p.get("wsname") or "").replace("/", "")):
            if k:
                out[k] = (base, quote)
    return out


def kraken_fills(session, keys: dict, since: str | None, prices: Prices) -> list[dict]:
    """Every trade since `since` (ISO), or all of them, as pair_trades fills (50 a page, newest first)."""
    pairs = kraken_pairs(session)
    start = int(datetime.fromisoformat(since.replace("Z", "+00:00")).timestamp()) if since else None
    out, ofs = [], 0
    for _ in range(400):                                    # up to 20,000 trades
        data = {"ofs": ofs}
        if start:
            data["start"] = start
        got = _kraken_post(session, keys, "/0/private/TradesHistory", data)
        trades = got.get("trades") or {}
        for txid, t in trades.items():
            base, quote = pairs.get(str(t.get("pair") or ""), (None, None))
            price, vol = _num(t.get("price")), _num(t.get("vol"))
            if not base or price <= 0 or vol <= 0:
                continue
            at = _iso(_num(t.get("time")) * 1000)
            rate = prices.usd(quote, at)
            if not rate:
                continue
            out.append({"id": txid, "asset": base, "side": "buy" if t.get("type") == "buy" else "sell", "qty": vol,
                        "price_usd": price * rate, "fee_usd": _num(t.get("fee")) * rate, "at": at})
        ofs += len(trades)
        if not trades or ofs >= int(got.get("count") or 0):
            break
        time.sleep(2)                                        # Kraken's counter for history calls refills slowly
    return out


def kraken_balances(session, keys: dict) -> dict[str, float]:
    out: dict[str, float] = {}
    for code, amt in (_kraken_post(session, keys, "/0/private/Balance") or {}).items():
        a, v = kraken_asset(code), _num(amt)
        if a and v > 0:
            out[a] = out.get(a, 0.0) + v
    return out
