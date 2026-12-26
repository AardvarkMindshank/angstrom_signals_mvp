"""Estimated liquidation levels for crypto futures, from free Coinalyze data.

This is an estimate, built the way public liquidation heatmaps are, only simpler:

1. Each hour that open interest (all open futures positions, in USD) rises, the new
   positions are taken to have been opened near that hour's typical price.
2. They are split into longs and shorts with that hour's long/short ratio (half and
   half when there is none), and spread over common leverage levels.
3. A long at 25x is force-closed about 4% below its entry, a short about 4% above
   (less a small maintenance margin). That amount is added to the price bucket there.
4. When open interest falls, positions were closed, so every bucket shrinks by the
   same share. When the price trades through a bucket, those positions are gone.

What is left are the prices where the most positions would still be liquidated:
longs below the current price, shorts above. The leverage mix is an assumption,
so the levels are a rough guide and are not part of the score.
"""

from __future__ import annotations

import math
import time

import requests

from ta_core import keep as keep_figures

API_BASE = "https://api.coinalyze.net/v1"
# Share of new positions assumed at each leverage. A guess, as in every public model.
LEVERAGE_MIX = {10: 0.35, 25: 0.30, 50: 0.20, 100: 0.15}
MAINTENANCE_MARGIN = 0.005
BUCKET_SHARE = 0.0025          # buckets are 0.25% of price wide
MERGE_GAP = 0.01               # levels within 1% of each other are shown as one
LOOKBACK_HOURS = 7 * 24
LEVELS_PER_SIDE = 5
PREFERRED_EXCHANGES = ("binance", "bybit", "okx")
MARKETS_PER_COIN = 3
REFRESH_SECONDS = 60 * 60
MAP_RANGE = 0.15               # the liquidation map shows buckets within 15% of the price
MAP_MIN_USD = 1000             # and leaves out the specks


WAITS, LONGEST_WAIT = 3, 60.0   # Coinalyze.get: how often it waits after a refusal, and for how long at most (seconds)


class RateLimited(Exception):
    """Coinalyze kept answering 429 (Coinalyze.get waited and asked again). Stop for this run; the next carries on."""


# ---------------------------------------------------------------- the model

def _bucket(price: float) -> int:
    """Log-spaced bucket index, so a bucket is the same share of price everywhere."""
    return int(math.floor(math.log(price) / math.log1p(BUCKET_SHARE)))


def _bucket_price(index: int) -> float:
    return math.exp((index + 0.5) * math.log1p(BUCKET_SHARE))


def estimate_levels(bars: list[dict], oi: list[dict], ratios: list[dict] | None = None,
                    per_side: int = LEVELS_PER_SIDE) -> dict:
    """bars: [{t, h, l, c}], oi: [{t, c}] in USD, ratios: [{t, r}] longs per short.

    Returns {"price", "longs": [{"price", "usd"}], "shorts": [...], "sweeps": [...], "map"} with the
    strongest levels first. Longs sit below the price, shorts above. sweeps: each hour the price cleared estimated
    levels, [{t, side, usd, price, book_usd}], oldest first (the first days of the window hold less, as the book
    is still building).
    """
    by_time_oi = {int(row["t"]): float(row["c"]) for row in oi if _ok(row.get("c"))}
    by_time_ratio = {int(row["t"]): float(row["r"]) for row in (ratios or []) if _ok(row.get("r"))}
    levs = list(LEVERAGE_MIX)
    # bucket -> amount at each leverage (in LEVERAGE_MIX order), so the map can show the leverage mix
    longs: dict[int, list[float]] = {}
    shorts: dict[int, list[float]] = {}
    previous_oi = None
    last_close = None
    sweeps: list[dict] = []
    for bar in sorted(bars, key=lambda row: int(row["t"])):
        t = int(bar["t"])
        try:
            high, low, close = float(bar["h"]), float(bar["l"]), float(bar["c"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (high > 0 and low > 0 and close > 0):
            continue
        # The price traded through these levels this hour: those positions are gone. Each hour that clears a band is
        # kept as a sweep (7 Dec 2026): how much the model held there, at what money-weighted price, and how big that
        # side's whole book was just before, so a sweep can be judged against the coin's own size.
        low_bucket, high_bucket = _bucket(low), _bucket(high)
        for side, book, hit in (("longs", longs, [k for k in longs if k >= low_bucket]),
                                ("shorts", shorts, [k for k in shorts if k <= high_bucket])):
            if not hit:
                continue
            book_usd = sum(sum(v) for v in book.values())
            usd = sum(sum(book[k]) for k in hit)
            if usd >= MAP_MIN_USD:
                price = sum(_bucket_price(k) * sum(book[k]) for k in hit) / usd
                sweeps.append({"t": t, "side": side, "usd": round(usd, 2), "price": keep_figures(price, 8),
                               "book_usd": round(book_usd, 2)})
            for index in hit:
                del book[index]

        current_oi = by_time_oi.get(t)
        if current_oi is not None and previous_oi:
            change = current_oi - previous_oi
            if change > 0:
                entry = (high + low + close) / 3
                ratio = by_time_ratio.get(t)
                long_share = ratio / (1 + ratio) if ratio and ratio > 0 else 0.5
                for j, (leverage, share) in enumerate(LEVERAGE_MIX.items()):
                    amount = change * share
                    gap = 1 / leverage - MAINTENANCE_MARGIN
                    long_price = entry * (1 - gap)
                    short_price = entry * (1 + gap)
                    if long_price < low:
                        longs.setdefault(_bucket(long_price), [0.0] * len(levs))[j] += amount * long_share
                    if short_price > high:
                        shorts.setdefault(_bucket(short_price), [0.0] * len(levs))[j] += amount * (1 - long_share)
            elif change < 0:
                keep = max(0.0, current_oi / previous_oi)
                for book in (longs, shorts):
                    for key in book:
                        book[key] = [v * keep for v in book[key]]
        if current_oi is not None:
            previous_oi = current_oi
        last_close = close

    def strongest(book: dict[int, list[float]]) -> list[dict]:
        merged = merge_nearby([(_bucket_price(k), sum(v)) for k, v in book.items() if sum(v) > 0])
        rows = sorted(merged, key=lambda item: item[1], reverse=True)[:per_side]
        return [{"price": keep_figures(price, 8), "usd": round(usd, 2)} for price, usd in rows]

    def mapped(book: dict[int, list[float]], side: str) -> list[list]:
        """Every bucket within MAP_RANGE of the price: [price, side, usd at each leverage] (the liquidation map)."""
        out = []
        for k, v in book.items():
            price = _bucket_price(k)
            if sum(v) >= MAP_MIN_USD and last_close and abs(price / last_close - 1) <= MAP_RANGE:
                out.append([keep_figures(price, 8), side] + [round(x) for x in v])
        return out

    return {"price": last_close, "longs": strongest(longs), "shorts": strongest(shorts), "sweeps": sweeps,
            "map": {"leverage": levs, "rows": sorted(mapped(longs, "l") + mapped(shorts, "s"))}}


def merge_nearby(levels: list[tuple[float, float]], gap: float = MERGE_GAP) -> list[tuple[float, float]]:
    """Join levels within `gap` (a share of price) of each other into one, at their
    money-weighted price, so the strongest levels are genuinely different prices."""
    clusters: list[list[float]] = []   # [weighted price sum, usd sum, last price]
    for price, usd in sorted(levels):
        if clusters and price <= clusters[-1][2] * (1 + gap):
            cluster = clusters[-1]
            cluster[0] += price * usd
            cluster[1] += usd
            cluster[2] = price
        else:
            clusters.append([price * usd, usd, price])
    return [(total / usd, usd) for total, usd, _last in clusters if usd > 0]


def _ok(value) -> bool:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return False
    return number == number


# ---------------------------------------------------------------- Coinalyze

class Coinalyze:
    def __init__(self, api_key: str, session: requests.Session | None = None):
        self.key = api_key
        self.session = session or requests.Session()
        self.calls = 0
        self.deadline: float | None = None           # time.monotonic() after which it no longer waits

    def get(self, path: str, **params):
        """A refused request (429) is asked again after the wait Coinalyze names, up to WAITS times and never past the
        deadline: one refusal used to end the hour's run for every coin after it."""
        for left in range(WAITS, -1, -1):
            # the key goes in a header and an error never carries the address (W17): a coin's error text is stored where
            # signed-in members can read it
            try:
                response = self.session.get(f"{API_BASE}{path}", params=params, headers={"api_key": self.key}, timeout=20)
            except Exception as exc:
                raise RuntimeError(f"Coinalyze {path}: {type(exc).__name__}") from None
            if response.status_code != 429:
                if response.status_code != 200:
                    raise RuntimeError(f"Coinalyze {path}: status {response.status_code}")
                return response.json()
            said = response.headers.get("Retry-After", "")
            try:
                wait = min(max(float(said), 1.0), LONGEST_WAIT) + 0.5
            except (TypeError, ValueError):
                wait = 20.0
            if not left or (self.deadline is not None and time.monotonic() + wait > self.deadline):
                raise RateLimited(said)
            time.sleep(wait)

    def daily(self, path: str, symbols: list[str], days: int, **extra) -> dict[str, list[dict]]:
        """Daily points (the close of each UTC day) for the last `days` days; Coinalyze keeps daily data for good."""
        now = int(time.time())
        self.calls += len(symbols)
        rows = self.get(path, symbols=",".join(symbols), interval="daily",
                        **{"from": now - days * 86400, "to": now}, **extra) or []
        return {str(row.get("symbol")): list(row.get("history") or []) for row in rows}

    def history(self, path: str, symbols: list[str], hours: int, **extra) -> dict[str, list[dict]]:
        now = int(time.time())
        self.calls += len(symbols)
        rows = self.get(
            path,
            symbols=",".join(symbols),
            interval="1hour",
            **{"from": now - hours * 3600, "to": now},
            **extra,
        ) or []
        return {str(row.get("symbol")): list(row.get("history") or []) for row in rows}


def pick_markets(markets: list[dict], exchanges: list[dict], coin: str, count: int = MARKETS_PER_COIN) -> list[dict]:
    """The coin's biggest stablecoin perpetual markets, on the preferred exchanges first."""
    names = {str(row.get("code")): str(row.get("name") or "").lower() for row in exchanges or []}
    coin = coin.upper()
    found = []
    for market in markets or []:
        if str(market.get("base_asset") or "").upper() != coin:
            continue
        if not market.get("is_perpetual") or str(market.get("margined") or "").upper() != "STABLE":
            continue
        exchange = names.get(str(market.get("exchange")), str(market.get("exchange") or "").lower())
        rank = next((i for i, name in enumerate(PREFERRED_EXCHANGES) if name in exchange), None)
        if rank is None:
            continue
        found.append((rank, str(market.get("quote_asset") or "") != "USDT", market))
    found.sort(key=lambda item: (item[0], item[1]))
    chosen, seen = [], set()
    for rank, _not_usdt, market in found:
        if rank in seen:
            continue
        seen.add(rank)
        chosen.append(market)
        if len(chosen) >= count:
            break
    return chosen


def combine_open_interest(histories) -> list[dict]:
    """Open interest added up across markets, only for hours every market reported.

    An hour missing from one market would otherwise look like positions closing.
    """
    tables = []
    for rows in histories:
        table = {int(row["t"]): float(row["c"]) for row in rows or [] if _ok(row.get("c"))}
        if table:
            tables.append(table)
    if not tables:
        return []
    shared = set.intersection(*(set(table) for table in tables))
    return [{"t": t, "c": sum(table[t] for table in tables)} for t in sorted(shared)]


def _series_value(row: dict, *names):
    for name in names:
        if _ok(row.get(name)):
            return float(row[name])
    return None


SERIES_KEYS = ("price", "high", "low", "oi", "ls", "funding", "liq_long", "liq_short", "seen")
# seen (7 Dec 2026): when we first fetched the hour after it had closed (epoch seconds), so a replay of a moment T can
# use only the hours we really had by T (decision E, docs/design/point_in_time.md). None while the hour is forming.


def build_series(bars, oi, ratios, funding, liquidations) -> dict:
    """Hourly series for the Leverage & liquidations section, lined up on the price bars.

    funding rows carry o/h/l/c (the close is used); liquidation rows carry l (longs
    liquidated, USD) and s (shorts liquidated, USD), added up across markets. liquidations=None means they could not
    be fetched: those hours hold None (unknown), not 0. high and low (7 Dec 2026) let the levels be rebuilt from the
    stored series alone, so an hourly update only fetches the newest hours.
    """
    oi_at = {int(r["t"]): float(r["c"]) for r in oi or [] if _ok(r.get("c"))}
    ratio_at = {int(r["t"]): _series_value(r, "r") for r in ratios or [] if r.get("t") is not None}
    funding_at = {int(r["t"]): _series_value(r, "c", "value") for r in funding or [] if r.get("t") is not None}
    longs_at: dict[int, float] = {}
    shorts_at: dict[int, float] = {}
    for rows in liquidations or []:
        for r in rows or []:
            if r.get("t") is None:
                continue
            t = int(r["t"])
            longs_at[t] = longs_at.get(t, 0.0) + (_series_value(r, "l") or 0.0)
            shorts_at[t] = shorts_at.get(t, 0.0) + (_series_value(r, "s") or 0.0)
    known = liquidations is not None
    series = {"t": [], **{k: [] for k in SERIES_KEYS}}
    for bar in sorted(bars or [], key=lambda row: int(row["t"])):
        price = _series_value(bar, "c")
        if price is None:
            continue
        t = int(bar["t"])
        series["t"].append(t)
        series["price"].append(price)
        series["high"].append(_series_value(bar, "h"))
        series["low"].append(_series_value(bar, "l"))
        series["oi"].append(oi_at.get(t))
        series["ls"].append(ratio_at.get(t))
        series["funding"].append(funding_at.get(t))
        series["liq_long"].append(round(longs_at.get(t, 0.0), 2) if known else None)
        series["liq_short"].append(round(shorts_at.get(t, 0.0), 2) if known else None)
    return series


def merge_series(old: dict | None, new: dict, since: int | None = None) -> dict:
    """The stored hourly series with newly fetched hours laid over it, oldest first, keeping hours from `since`
    (epoch seconds) on. An hour still forming (or not yet settled) takes the newest fetch, except where it has no value
    and the stored one does; an hour already stamped "seen" keeps the values we had then, so the stored series is what
    we knew at each moment and a replay can trust it (decision E)."""
    rows: dict[int, dict] = {}
    for src in (old or {}, new or {}):
        for i, t in enumerate(src.get("t") or []):
            row = rows.setdefault(int(t), {})
            for k in SERIES_KEYS:
                values = src.get(k) or []
                v = values[i] if i < len(values) else None
                if row.get("seen") is not None:
                    continue                      # a closed hour we already had keeps what we had then (point in time)
                if v is not None or k not in row:
                    row[k] = v
    keep = sorted(t for t in rows if since is None or t >= since)
    return {"t": keep, **{k: [rows[t].get(k) for t in keep] for k in SERIES_KEYS}}


def levels_from_series(series: dict) -> dict:
    """The levels (and sweeps) rebuilt from a stored hourly series alone."""
    t = series.get("t") or []
    col = lambda k: series.get(k) or [None] * len(t)  # noqa: E731
    bars = [{"t": x, "h": h, "l": lo, "c": c} for x, h, lo, c in zip(t, col("high"), col("low"), col("price"))
            if h is not None and lo is not None and c is not None]
    oi = [{"t": x, "c": v} for x, v in zip(t, col("oi")) if v is not None]
    ratios = [{"t": x, "r": v} for x, v in zip(t, col("ls")) if v is not None]
    return estimate_levels(bars, oi, ratios)


DAILY_DAYS = 400               # a year of daily funding and long/short for the daily positioning signals


def build_daily(funding: list[dict], ratios: list[dict]) -> dict:
    """{t, funding, ls}: one point per UTC day (Coinalyze daily closes), oldest first."""
    f = {int(r["t"]): _series_value(r, "c", "value") for r in funding or [] if r.get("t") is not None}
    r_at = {int(r["t"]): _series_value(r, "r") for r in ratios or [] if r.get("t") is not None}
    days = sorted(set(f) | set(r_at))
    return {"t": days, "funding": [f.get(t) for t in days], "ls": [r_at.get(t) for t in days]}


SETTLE = 300                   # seconds after an hour closes before its numbers are taken as final
INCREMENT_HOURS = 4            # an update fetches the last 4 hours (the newest is still forming) and keeps the rest
DAILY_EVERY_HOURS = 20         # the daily funding and long/short series are fetched about once a day


def _incremental(previous: dict | None, symbols: list[str], now: float) -> bool:
    """A stored record this update can build on: same markets, with highs and lows, and no gap of a day or more."""
    series = (previous or {}).get("series") or {}
    t = series.get("t") or []
    return bool(previous and previous.get("status") == "ok" and previous.get("markets") == symbols
                and t and series.get("high") and now - int(t[-1]) < 24 * 3600)


def calls_for(markets: list[dict], previous: dict | None = None, now: float | None = None) -> int:
    """Coinalyze calls one coin costs (each symbol is one call): open interest and liquidations per market, plus
    price, funding and the long/short ratio from one market each, and the daily funding and long/short series when
    they are due."""
    now = now or time.time()
    daily_due = now - float((previous or {}).get("daily_at") or 0) >= DAILY_EVERY_HOURS * 3600
    return 2 * len(markets) + 3 + (2 if daily_due else 0)


def levels_for_coin(client: Coinalyze, markets: list[dict], hours: int = LOOKBACK_HOURS,
                    previous: dict | None = None, now: float | None = None, daily: bool = True) -> dict:
    """Fetch the coin's data from its chosen markets, estimate its levels, and keep
    the hourly series behind them for the Leverage & liquidations section.

    With a usable stored record (7 Dec 2026) only the last INCREMENT_HOURS are fetched and laid over the stored
    series, which then keeps its last `hours`; the levels are rebuilt from the whole series, so the answer is the
    same as a full fetch. That keeps an hourly update of the top 100 coins inside Coinalyze's 40 calls a minute."""
    given, now = now, now or time.time()
    symbols = [str(m["symbol"]) for m in markets]
    step = _incremental(previous, symbols, now)
    span = INCREMENT_HOURS if step else hours
    oi_by_symbol = client.history("/open-interest-history", symbols, span, convert_to_usd="true")
    lead = symbols[0]
    bars = client.history("/ohlcv-history", [lead], span).get(lead, [])
    ratio_market = next((m for m in markets if m.get("has_long_short_ratio_data")), None)
    ratios = []
    if ratio_market:
        ratios = client.history("/long-short-ratio-history", [str(ratio_market["symbol"])], span).get(
            str(ratio_market["symbol"]), []
        )
    oi = combine_open_interest(oi_by_symbol.values())
    result: dict = {"markets": symbols}
    # The extras are for display. A failure here must not lose the levels.
    funding, liquidations = [], None
    try:
        funding = client.history("/funding-rate-history", [lead], span).get(lead, [])
    except RateLimited:
        raise
    except Exception as exc:
        result["funding_error"] = str(exc)[:120]
    try:
        liquidations = list(
            client.history("/liquidation-history", symbols, span, convert_to_usd="true").values()
        )
    except RateLimited:
        raise
    except Exception as exc:
        result["liquidation_error"] = str(exc)[:120]
    fresh = build_series(bars, oi, ratios, funding, liquidations)
    # an hour counts as had once it closed SETTLE seconds ago (the exchanges' last reports for it are in by then)
    # `now` decides which hours were closed when we asked; "seen" is set at the very end, when the last answer is in (a
    # refused request may have waited minutes), so a replay never thinks we had an hour before we did
    known = {t for t, s in zip(((previous or {}).get("series") or {}).get("t") or [],
                               ((previous or {}).get("series") or {}).get("seen") or []) if s is not None} if step else set()
    fresh["seen"] = [int(now) if int(t) + 3600 + SETTLE <= now else None for t in fresh["t"]]
    series = merge_series((previous or {}).get("series") if step else None, fresh, since=int(now) - hours * 3600)
    result.update(levels_from_series(series))
    result["series"] = series
    if not daily:
        pass
    elif now - float((previous or {}).get("daily_at") or 0) < DAILY_EVERY_HOURS * 3600 and (previous or {}).get("daily"):
        result["daily"], result["daily_at"] = previous["daily"], previous["daily_at"]
    else:
        try:                               # daily series for the daily positioning signals
            funding_d = client.daily("/funding-rate-history", [lead], DAILY_DAYS).get(lead, [])
            ratios_d = (client.daily("/long-short-ratio-history", [str(ratio_market["symbol"])], DAILY_DAYS)
                        .get(str(ratio_market["symbol"]), []) if ratio_market else [])
            result["daily"], result["daily_at"] = build_daily(funding_d, ratios_d), int(now)
        except RateLimited:
            raise
        except Exception as exc:
            result["daily_error"] = str(exc)[:120]
            if (previous or {}).get("daily"):
                result["daily"], result["daily_at"] = previous["daily"], previous.get("daily_at")
    had = int(given or time.time())
    series["seen"] = [had if s is not None and t not in known else s for t, s in zip(series["t"], series["seen"])]
    if (previous or {}).get("usual"):
        result["usual"] = previous["usual"]          # the 30-day baselines, refreshed daily from the archive
    if (previous or {}).get("usuals"):
        result["usuals"] = previous["usuals"]
    return result


USUALS_KEPT = 8                # earlier usual hours kept with a record, so a replay of the last week finds its own


def with_usual(record: dict, usual: dict | None) -> dict:
    """The record with today's usual hour, the one it replaces kept in "usuals" (newest first)."""
    old = record.get("usual")
    if usual and (not old or old.get("to") != usual.get("to")):
        record["usuals"] = ([old] if old else []) + [u for u in record.get("usuals") or [] if u.get("to") != (old or {}).get("to")]
        record["usuals"] = record["usuals"][:USUALS_KEPT]
        record["usual"] = usual
    return record


# ---------------------------------------------------------------- worker step

CALLS_PER_MINUTE = 36          # Coinalyze allows 40 calls a minute per key; a little room for the clock's slack
TOP_COINS = 100                # the top coins by market cap kept up to date (the fast funnels' pool), besides watched ones


class Pacer:
    """Keeps a run under CALLS_PER_MINUTE: before a coin's calls, waits until the last minute has room for them."""

    def __init__(self, per_minute: int = CALLS_PER_MINUTE, clock=time.monotonic, sleep=time.sleep):
        self.per_minute, self.clock, self.sleep = per_minute, clock, sleep
        self.spent: list[tuple[float, int]] = []

    def wait_for(self, calls: int) -> None:
        while True:
            now = self.clock()
            self.spent = [(t, n) for t, n in self.spent if now - t < 60]
            if sum(n for _t, n in self.spent) + calls <= self.per_minute or not self.spent:
                self.spent.append((now, calls))
                return
            self.sleep(max(0.5, 60 - (now - self.spent[0][0]) + 0.2))


def coins_to_refresh(supabase, catalog: dict, top: int = TOP_COINS) -> dict[str, str]:
    """{coin id: ticker or ""} for the watched coins and the top `top` coins of the crypto universe."""
    coins = {str(asset_id): "" for kind, asset_id in catalog if kind == "Crypto"}
    try:
        rows = (supabase.table("crypto_universe").select("coin_id, symbol, rank").eq("included", True)
                .order("rank").limit(top).execute().data or [])
    except Exception:
        rows = []
    for r in rows:
        if r.get("coin_id"):
            coins[str(r["coin_id"])] = str(r.get("symbol") or "").upper()
    return coins


def refresh_due(supabase, catalog: dict, api_key: str, crypto_ticker, budget: int = 30, top: int = 0,
                pacer: Pacer | None = None, deadline: float | None = None, usual: dict | None = None) -> dict:
    """Update the stored levels of coins older than an hour, oldest first, and return counts.

    The hourly derivatives job (derivatives_job.py, 7 Dec 2026) passes top=100 and a Pacer: it covers the watched
    coins and the top 100, fetching only each coin's newest hours (levels_for_coin), at most `budget` calls, stopping
    at `deadline` (time.monotonic()). A 429 answer ends the run; the next one carries on. crypto_ticker maps a coin id
    to its ticker (SUI, BTC, ...). usual: {asset_key: 30-day baselines} from the archive, stored with each record.
    """
    from market_store import asset_market_key
    counts = {"due": 0, "ok": 0, "no_market": 0, "error": 0, "calls": 0, "stopped": ""}
    coins = coins_to_refresh(supabase, catalog, top) if top else {str(a): "" for k, a in catalog if k == "Crypto"}
    if not coins or not api_key:
        if coins and not api_key:
            print("Liquidation levels skipped: set the COINALYZE_API_KEY secret for the background worker.")
        return counts
    keys = {asset_market_key("Crypto", coin): coin for coin in coins}
    try:
        rows = []
        listed = list(keys)
        for i in range(0, len(listed), 100):
            rows += (supabase.table("asset_market").select("asset_key, liq_updated_at, liq_levels")
                     .in_("asset_key", listed[i:i + 100]).execute().data or [])
    except Exception as exc:
        print(f"Liquidation levels skipped. Run the latest supabase_rls.sql. {str(exc)[:160]}")
        return counts
    stored = {str(row.get("asset_key")): row for row in rows}
    now = time.time()
    due = sorted(
        (_epoch((stored.get(key) or {}).get("liq_updated_at")) or 0.0, key)
        for key in keys
        if now - (_epoch((stored.get(key) or {}).get("liq_updated_at")) or 0.0) >= REFRESH_SECONDS - 600
    )
    counts["due"] = len(due)
    if not due:
        return counts
    client = Coinalyze(api_key)
    client.deadline = deadline if deadline is not None else time.monotonic()      # no deadline given: no waiting
    try:
        if pacer:
            pacer.wait_for(2)
        markets = client.get("/future-markets")
        exchanges = client.get("/exchanges")
        client.calls += 2
    except RateLimited:
        print("Liquidation levels: Coinalyze rate limit reached; trying again next run.")
        counts["stopped"] = "rate limit"
        return counts
    except Exception as exc:
        print(f"Liquidation levels: Coinalyze market list failed: {str(exc)[:160]}")
        counts["stopped"] = "market list"
        return counts

    for _stamp, key in due:
        coin = keys[key]
        ticker = (coins.get(coin) or crypto_ticker(coin) or "").upper()
        chosen = pick_markets(markets, exchanges, ticker) if ticker else []
        previous = (stored.get(key) or {}).get("liq_levels")
        previous = previous if isinstance(previous, dict) else None
        cost = calls_for(chosen, previous, now) if chosen else 0
        if client.calls + cost > budget:
            counts["stopped"] = "budget"
            break
        if deadline is not None and time.monotonic() > deadline:
            counts["stopped"] = "time"
            break
        if pacer and cost:
            pacer.wait_for(cost)
        stored_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        if not chosen:
            record = {"status": "no_market", "ticker": ticker}
        else:
            try:
                record = levels_for_coin(client, chosen, previous=previous)
                record["status"] = "ok"
                if usual and usual.get(key):
                    with_usual(record, usual[key])
            except RateLimited:
                print("Liquidation levels: Coinalyze rate limit reached; trying again next run.")
                counts["stopped"] = "rate limit"
                break
            except Exception as exc:
                record = {"status": "error", "detail": str(exc)[:200]}
        counts[record["status"]] = counts.get(record["status"], 0) + 1
        try:
            supabase.table("asset_market").upsert(
                {"asset_key": key, "kind": "Crypto", "asset_id": coin, "liq_levels": record, "liq_updated_at": stored_at},
                on_conflict="asset_key", returning="minimal").execute()
        except Exception as exc:
            print(f"Liquidation levels: one coin could not be saved: {str(exc)[:160]}")
    counts["calls"] = client.calls
    return counts


def _epoch(value) -> float | None:
    from datetime import datetime

    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None
