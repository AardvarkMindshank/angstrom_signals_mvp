"""Public readings for the whole-market sentiment sections.

Google headlines stay the extra sources. These groups are the feeds that can
be read without a paid terminal. A named source that needs a key or has no
stable free feed is left as a short note, never a made-up number.
"""

from __future__ import annotations

from i18n import mark

import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import requests

_TTL_SECONDS = 12 * 60 * 60
_RETRY_SECONDS = 120
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; SignalsDashboard/1.0)"}
_CACHE: dict[str, tuple[float, float, list[dict]]] = {}

# The app's own database, for readings it already stores (Coinalyze derivatives, ETF and stablecoin flows). Set by
# app.py and the worker; without it those readings are simply left out.
_DB = None


def configure(supabase) -> None:
    global _DB
    _DB = supabase


_MONTHS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)


def market_gauge_groups(market_key: str) -> list[dict]:
    """Three reading groups for crypto or stock. Cached for 12 hours when any value lands."""
    if market_key not in ("crypto", "stock"):
        return []
    cached = _CACHE.get(market_key)
    now = time.time()
    if cached and now - cached[0] < cached[1]:
        return mark_stale(cached[2])
    raw = _load_raw(market_key)
    groups = _crypto_groups(raw) if market_key == "crypto" else _stock_groups(raw)
    ttl = _TTL_SECONDS if any(group.get("items") for group in groups) else _RETRY_SECONDS
    if market_key == "crypto" and not raw.get("FLOWS"):
        ttl = min(ttl, 600)                     # the stored readings weren't readable this time: look again soon
    _CACHE[market_key] = (now, ttl, groups)
    return mark_stale(groups)


def gauge_brief(groups: list[dict]) -> str:
    """Plain lines for the market prompt. Notes about missing feeds stay off this list."""
    lines = []
    for group in groups or []:
        items = group.get("items") or []
        if not items:
            continue
        lines.append(str(group.get("title") or "Readings") + ":")
        for item in items:
            if item.get("stale"):
                continue                                   # an out-of-date number must not colour today's summary
            detail = str(item.get("detail") or "").strip()
            source = str(item.get("source") or "").strip()
            tail = ". ".join(part for part in (detail, source) if part)
            lines.append(f"- {item.get('name')}: {item.get('value')}" + (f". {tail}" if tail else ""))
    return "\n".join(lines)


def _load_raw(market_key: str) -> dict:
    jobs = {
        "crypto": ("M2SL", "WALCL", "DFF", "DGS10", "DXY", "FNG", "CG", "FLOWS"),
        "stock": ("DFF", "T10YIE", "UMCSENT", "MICH", "VIX", "CNN", "AV", "POLY"),
    }[market_key]
    raw: dict = {}
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futures = {name: pool.submit(_fetch_one, name) for name in jobs}
        for name, future in futures.items():
            try:
                raw[name] = future.result()
            except Exception:
                raw[name] = None
    return raw


def _fetch_one(name: str):
    if name == "DXY":
        return _yahoo_last("DX-Y.NYB")
    if name == "VIX":
        return _yahoo_last("^VIX")
    if name == "FNG":
        return _fear_greed()
    if name == "CG":
        return _coingecko()
    if name == "FLOWS":
        return _stored_flows()
    if name == "CNN":
        return _cnn()
    if name == "AV":
        return _alpha_market()
    if name == "POLY":
        return _polygon_breadth()
    return _fred_tail(name)


def _session() -> requests.Session:
    session = requests.Session()
    session.headers.update(_HEADERS)
    return session


def _secret_key(env_name: str, section: str) -> str:
    """A vendor key from the worker environment, or from the Streamlit secrets."""
    key = (os.getenv(env_name) or "").strip().strip('"').strip("'")
    if key:
        return key
    try:
        import streamlit as st
        key = str(st.secrets[section]["api_key"]).strip()
    except Exception:
        return ""
    if key:
        os.environ[env_name] = key
    return key


def _fred_api_key() -> str:
    return _secret_key("FRED_API_KEY", "fred")


def _fred_tail(series_id: str):
    key = _fred_api_key()
    if key:
        fetched = _fred_api_tail(series_id, key)
        if fetched:
            return fetched
    return _fred_csv_tail(series_id)


def _fred_api_tail(series_id: str, key: str):
    """The last two published observations. The key stays out of any error text."""
    response = _session().get(
        "https://api.stlouisfed.org/fred/series/observations",
        params={
            "series_id": series_id,
            "api_key": key,
            "file_type": "json",
            "sort_order": "desc",
            "limit": 8,
        },
        timeout=15,
    )
    if response.status_code != 200:
        return None
    try:
        observations = response.json().get("observations") or []
    except ValueError:
        return None
    rows = []
    for item in observations:
        if not isinstance(item, dict):
            continue
        date = str(item.get("date") or "").strip()
        raw = str(item.get("value") or "").strip()
        if not date or raw in {"", "."}:
            continue
        try:
            rows.append((date, float(raw)))
        except ValueError:
            continue
        if len(rows) >= 2:
            break
    if not rows:
        return None
    previous = rows[1] if len(rows) > 1 else None
    return rows[0], previous


def _fred_csv_tail(series_id: str):
    response = _session().get(
        "https://fred.stlouisfed.org/graph/fredgraph.csv",
        params={"id": series_id},
        timeout=15,
    )
    response.raise_for_status()
    rows = []
    for line in response.text.splitlines()[1:]:
        date, _, raw = line.partition(",")
        raw = raw.strip()
        if not date or raw in {"", "."}:
            continue
        try:
            rows.append((date.strip(), float(raw)))
        except ValueError:
            continue
    if not rows:
        return None
    previous = rows[-2] if len(rows) > 1 else None
    return rows[-1], previous


def _yahoo_last(symbol: str):
    response = _session().get(
        "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(symbol),
        params={"range": "10d", "interval": "1d"},
        timeout=15,
    )
    response.raise_for_status()
    result = (response.json().get("chart") or {}).get("result") or []
    if not result:
        return None
    meta = result[0].get("meta") or {}
    price = meta.get("regularMarketPrice")
    if price is None:
        return None
    stamp = meta.get("regularMarketTime")
    try:
        date = datetime.fromtimestamp(int(stamp), timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError):
        date = ""
    # The prior day is the last daily close before the latest one's day. Yahoo's chartPreviousClose is the close before
    # the 10-day range began (24 Nov 2026: VIX "up 7.2 points from the prior day" on a day it fell about 9).
    previous = _close_before(result[0], date)
    if previous is None:
        previous = meta.get("previousClose")
    prior = (None, float(previous)) if previous is not None else None
    return (date, float(price)), prior


def _close_before(result: dict, date: str):
    """The last daily close in a Yahoo chart result dated before `date` (YYYY-MM-DD), or None."""
    try:
        stamps = result.get("timestamp") or []
        closes = ((result.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
    except (AttributeError, IndexError, TypeError):
        return None
    before = None
    for stamp, close in zip(stamps, closes):
        if close is None:
            continue
        try:
            day = datetime.fromtimestamp(int(stamp), timezone.utc).strftime("%Y-%m-%d")
        except (TypeError, ValueError, OSError):
            continue
        if not date or day < date:
            before = float(close)
    return before


def _fear_greed():
    response = _session().get("https://api.alternative.me/fng/", params={"limit": 2}, timeout=15)
    response.raise_for_status()
    rows = (response.json().get("data") or [])[:2]
    if not rows:
        return None
    return rows


GLOBAL_TTL, GLOBAL_BACKOFF = 120, 600                 # seconds: one /global fetch serves both callers; wait after a 429
_global_cache: dict = {"at": 0.0, "data": None, "wait_until": 0.0}


def coingecko_global() -> dict:
    """CoinGecko's /global "data" block, fetched once for market_gauges and market_overview (weekly review F9, 19 Dec
    2026: two separate calls drew 429s on 4 of 9 admin checks). After a 429 no call is made until its Retry-After (or
    GLOBAL_BACKOFF) has passed; until then the last answer is reused if it is still fresh, else this raises."""
    now = time.time()
    if _global_cache["data"] is not None and now - _global_cache["at"] < GLOBAL_TTL:
        return _global_cache["data"]
    if now < _global_cache["wait_until"]:
        raise RuntimeError("CoinGecko asked us to wait (429); not calling again yet")
    response = _session().get("https://api.coingecko.com/api/v3/global", timeout=15)
    if response.status_code == 429:
        try:
            wait = max(60.0, min(3600.0, float(response.headers.get("Retry-After") or GLOBAL_BACKOFF)))
        except ValueError:
            wait = GLOBAL_BACKOFF
        _global_cache["wait_until"] = now + wait
    response.raise_for_status()
    data = response.json().get("data") or {}
    _global_cache.update(at=now, data=data)
    return data


def _coingecko():
    data = coingecko_global()
    dominance = (data.get("market_cap_percentage") or {}).get("btc")
    change = data.get("market_cap_change_percentage_24h_usd")
    if dominance is None and change is None:
        return None
    return {"btc": dominance, "change": change}


def _cnn():
    response = _session().get(
        "https://production.dataviz.cnn.io/index/fearandgreed/graphdata",
        timeout=15,
    )
    response.raise_for_status()
    block = response.json().get("fear_and_greed") or {}
    if block.get("score") is None:
        return None
    return block


_DENIED = object()


def _alpha_market():
    """How many of the most active US stocks rose or fell. One free Alpha Vantage call."""
    key = _secret_key("ALPHAVANTAGE_API_KEY", "alphavantage")
    if not key:
        return None
    movers, reason = _alpha_json(key, {"function": "TOP_GAINERS_LOSERS"})
    counted = _active_counts(movers)
    if counted:
        return counted
    if reason == "ok":
        reason = "no-count"
    print(f"Alpha Vantage market reading skipped: {reason}.")
    return None


def _alpha_json(key: str, params: dict):
    """JSON from Alpha Vantage, plus a short reason. The key stays out of any error text."""
    query = dict(params)
    query["apikey"] = key
    try:
        response = _session().get("https://www.alphavantage.co/query", params=query, timeout=20)
    except requests.RequestException:
        return None, "no-connection"
    if response.status_code != 200:
        return None, f"http-{response.status_code}"
    try:
        body = response.json()
    except ValueError:
        return None, "not-json"
    if not isinstance(body, dict) or not body:
        return None, "empty"
    for name in ("Error Message", "Information", "Note"):
        if name in body:
            return None, _alpha_refusal(str(body.get(name) or ""))
    return body, "ok"


def _alpha_refusal(text: str) -> str:
    """A short reason. The message itself can echo a key, so it is not printed."""
    lowered = text.lower()
    if any(word in lowered for word in ("per day", "frequency", "spread out", "rate limit")):
        return "daily-limit"
    if "premium" in lowered:
        return "premium"
    if "demo" in lowered:
        return "demo-key"
    if "invalid" in lowered or "apikey" in lowered:
        return "rejected-key"
    return "refused"


def _news_score(body):
    if not isinstance(body, dict):
        return None
    scores = []
    newest = ""
    for item in body.get("feed") or []:
        if not isinstance(item, dict):
            continue
        try:
            scores.append(float(item.get("overall_sentiment_score")))
        except (TypeError, ValueError):
            continue
        stamp = str(item.get("time_published") or "")
        if len(stamp) >= 8 and stamp[:8].isdigit() and stamp[:8] > newest:
            newest = stamp[:8]
    if len(scores) < 5:
        return None
    date = f"{newest[:4]}-{newest[4:6]}-{newest[6:8]}" if newest else ""
    average = sum(scores) / len(scores)
    return {"kind": "news", "score": average, "count": len(scores), "date": date}


def _active_counts(body):
    if not isinstance(body, dict):
        return None
    higher = lower = 0
    for row in body.get("most_actively_traded") or []:
        if not isinstance(row, dict):
            continue
        text = str(row.get("change_percentage") or "").strip().replace("%", "").replace("+", "")
        try:
            change = float(text)
        except ValueError:
            continue
        if change > 0:
            higher += 1
        elif change < 0:
            lower += 1
    total = higher + lower
    if total < 5:
        return None
    refreshed = str(body.get("last_updated") or "")
    date = refreshed[:10] if len(refreshed) >= 10 and refreshed[4] == "-" else ""
    return {"kind": "active", "higher": higher, "lower": lower, "total": total, "date": date}


def _alpha_label(score: float) -> str:
    if score <= -0.35:
        return "Bearish"
    if score <= -0.15:
        return "Somewhat-Bearish"
    if score < 0.15:
        return "Neutral"
    if score < 0.35:
        return "Somewhat-Bullish"
    return "Bullish"


def _alpha_items(payload) -> list[dict]:
    if not isinstance(payload, dict):
        return []
    date = str(payload.get("date") or "")
    stamp = _stamp(date)
    if payload.get("kind") == "news":
        try:
            score = float(payload.get("score"))
            count = int(payload.get("count"))
        except (TypeError, ValueError):
            return []
        detail = f"Average score {score:+.2f} across {count} headlines"
        if stamp:
            detail = f"{detail} · {stamp}"
        return [_reading(
            mark("Market news sentiment"),
            _alpha_label(score),
            detail,
            "Alpha Vantage",
            "https://www.alphavantage.co/",
            "",
            date[:10],
        )]
    if payload.get("kind") != "active":
        return []
    # One reading for both counts (24 Nov 2026: "Most active lower, 5" on its own was scored bearish, though only 5
    # falling is a good sign).
    try:
        up, down = int(payload.get("higher")), int(payload.get("lower"))
    except (TypeError, ValueError):
        return []
    detail = mark("Of the most actively traded US stocks")
    if stamp:
        detail = f"{detail} · {stamp}"
    return [_reading(mark("Most active stocks, up and down"), _up_down(up, down), detail, "Alpha Vantage",
                     "https://www.alphavantage.co/", "", date[:10])]


def _up_down(up: int, down: int) -> str:
    """Counts that rose and fell, in signs every language reads: "15 ▲ · 5 ▼"."""
    return f"{up:,} ▲ · {down:,} ▼"


def _polygon_breadth():
    """How many US stocks rose or fell in the last session. One Polygon call when the day is known."""
    key = _secret_key("POLYGON_API_KEY", "polygon")
    if not key:
        return None
    today = datetime.now(timezone.utc).date()
    for ago in range(8):
        day = today - timedelta(days=ago)
        if day.weekday() >= 5:
            continue
        body = _polygon_json(
            f"/v2/aggs/grouped/locale/us/market/stocks/{day.isoformat()}",
            key,
            {"adjusted": "true"},
        )
        if body is _DENIED:
            break
        counted = _breadth_from_grouped(body, day.isoformat())
        if counted:
            return counted
    # The last session's move from the session before's close (24 Nov 2026: open-to-close called Monday's +4.7%
    # rally "down 0.28%", because the day opened far higher and slipped).
    body = _polygon_json(f"/v2/aggs/ticker/SPY/range/1/day/{(today - timedelta(days=12)).isoformat()}/"
                         f"{today.isoformat()}", key, {"adjusted": "true", "sort": "asc"})
    if body is _DENIED:
        return None
    return _spy_from_range(body)


def _polygon_json(path: str, key: str, params: dict):
    """JSON from Polygon. The key stays out of any error text."""
    query = dict(params)
    query["apiKey"] = key
    try:
        response = _session().get("https://api.polygon.io" + path, params=query, timeout=25)
    except requests.RequestException:
        return None
    if response.status_code in {401, 403, 429}:
        return _DENIED
    if response.status_code != 200:
        return None
    try:
        body = response.json()
    except ValueError:
        return None
    if not isinstance(body, dict):
        return None
    status = str(body.get("status") or "").upper()
    if status in {"ERROR", "NOT_AUTHORIZED"}:
        return _DENIED
    return body


def _breadth_from_grouped(body, day: str):
    if not isinstance(body, dict):
        return None
    up = down = 0
    for row in body.get("results") or []:
        if not isinstance(row, dict):
            continue
        try:
            opened = float(row.get("o"))
            closed = float(row.get("c"))
        except (TypeError, ValueError):
            continue
        if closed > opened:
            up += 1
        elif closed < opened:
            down += 1
    total = up + down
    if total < 100:
        return None
    return {"kind": "breadth", "up": up, "down": down, "total": total, "date": day}


def _spy_from_prev(body):
    if not isinstance(body, dict):
        return None
    results = body.get("results") or []
    if not results or not isinstance(results[0], dict):
        return None
    row = results[0]
    try:
        opened = float(row.get("o"))
        closed = float(row.get("c"))
    except (TypeError, ValueError):
        return None
    date = ""
    try:
        date = datetime.fromtimestamp(int(row.get("t")) / 1000, timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError):
        date = ""
    return {"kind": "spy", "open": opened, "close": closed, "date": date}


def _spy_from_range(body):
    """The last finished daily bar's close and the close before it."""
    if not isinstance(body, dict):
        return None
    rows = [r for r in body.get("results") or [] if isinstance(r, dict) and r.get("c") is not None]
    if len(rows) < 2:
        return None
    last, before = rows[-1], rows[-2]
    try:
        date = datetime.fromtimestamp(int(last.get("t")) / 1000, timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError):
        date = ""
    return {"kind": "spy", "previous_close": float(before["c"]), "close": float(last["c"]), "date": date}


def _polygon_items(payload) -> list[dict]:
    if not isinstance(payload, dict):
        return []
    date = str(payload.get("date") or "")
    stamp = _stamp(date)
    if payload.get("kind") == "breadth":
        total = int(payload.get("total") or 0)
        if total <= 0:
            return []
        try:
            up, down = int(payload.get("up")), int(payload.get("down"))
        except (TypeError, ValueError):
            return []
        share = f"{up / total * 100:.0f}% higher in the last session"
        detail = f"{share} · {stamp}" if stamp else share
        return [_reading(mark("US stocks, up and down"), _up_down(up, down), detail, "Polygon",
                         "https://massive.com/stocks", "", date[:10])]
    if payload.get("kind") != "spy":
        return []
    try:
        closed = float(payload.get("close"))
        if payload.get("previous_close") is not None:
            base, period = float(payload["previous_close"]), "close"
        else:
            base, period = float(payload.get("open")), "open"
    except (TypeError, ValueError):
        return []
    detail = _move_phrase(closed, base, period, "percent")
    if stamp:
        detail = f"{detail} · {stamp}" if detail else stamp
    return [_reading(
        "S&P 500 (SPY)",
        f"{closed:,.2f}",
        detail,
        "Polygon",
        "https://massive.com/stocks",
        "",
        date[:10],
    )]


def _crypto_groups(raw: dict) -> list[dict]:
    return [
        {
            "title": mark("Global liquidity & central bank trackers"),
            "items": _present(
                _money_item(
                    mark("US M2 money supply"),
                    raw.get("M2SL"),
                    "month",
                    lambda value: f"${value / 1000:.1f}T",
                    "https://fred.stlouisfed.org/series/M2SL",
                ),
                _money_item(
                    mark("Fed balance sheet"),
                    raw.get("WALCL"),
                    "week",
                    lambda value: f"${value / 1_000_000:.2f}T",
                    "https://fred.stlouisfed.org/series/WALCL",
                ),
                _rate_item(
                    mark("Federal funds rate"),
                    raw.get("DFF"),
                    "day",
                    "https://fred.stlouisfed.org/series/DFF",
                ),
            ),
            "note": (
                mark("A current four-bank global M2 composite (Fed, ECB, Bank of Japan, and PBOC) "
                "is not a free series, so this group uses the Fed's own published figures.")
            ),
        },
        {
            "title": mark("Currency & yield indicators"),
            "items": _present(
                _level_item(
                    mark("US Dollar Index (DXY)"),
                    raw.get("DXY"),
                    "session",
                    lambda value: f"{value:.2f}",
                    "ICE",
                    "https://finance.yahoo.com/quote/DX-Y.NYB/",
                ),
                _rate_item(
                    mark("10-year Treasury yield"),
                    raw.get("DGS10"),
                    "day",
                    "https://fred.stlouisfed.org/series/DGS10",
                ),
            ),
            "note": "",
        },
        {
            "title": mark("Crypto-specific sentiment & flows"),
            "items": _present(_fear_item(raw.get("FNG")), *_coin_items(raw.get("CG")),
                              *_flow_items(raw.get("FLOWS"))),
            "note": "",
        },
    ]


def _stock_groups(raw: dict) -> list[dict]:
    return [
        {
            "title": mark("Macroeconomic policy & inflation trackers"),
            "items": _present(
                _rate_item(
                    mark("Federal funds rate"),
                    raw.get("DFF"),
                    "day",
                    "https://fred.stlouisfed.org/series/DFF",
                ),
                _rate_item(
                    mark("10-year breakeven inflation"),
                    raw.get("T10YIE"),
                    "day",
                    "https://fred.stlouisfed.org/series/T10YIE",
                ),
                _points_item(
                    mark("Michigan consumer sentiment"),
                    raw.get("UMCSENT"),
                    "month",
                    lambda value: f"{value:.1f}",
                    "https://fred.stlouisfed.org/series/UMCSENT",
                    "Michigan",
                ),
                _rate_item(
                    mark("Michigan inflation expectation"),
                    raw.get("MICH"),
                    "month",
                    "https://fred.stlouisfed.org/series/MICH",
                    "Michigan",
                ),
            ),
            "note": (
                mark("CME FedWatch probabilities and the Conference Board survey are not on a free feed here. "
                "The Michigan survey is the consumer reading that is.")
            ),
        },
        {
            "title": mark("Market-wide sentiment & breadth indicators"),
            "items": _present(
                _cnn_item(raw.get("CNN")),
                # The latest VIX, from the same source as the Tides (24 Nov 2026: FRED's copy lagged days, so the
                # card showed 35.89 from 20 Nov while the Tides showed today's 26.6).
                _points_item(
                    "CBOE VIX",
                    raw.get("VIX"),
                    "day",
                    lambda value: f"{value:.2f}",
                    "https://finance.yahoo.com/quote/%5EVIX/",
                    "CBOE",
                ),
            ),
            "note": "",
        },
        {
            "title": mark("Institutional & professional data providers"),
            "items": _present(*_alpha_items(raw.get("AV")), *_polygon_items(raw.get("POLY"))),
            "note": mark("Bloomberg Terminal and Refinitiv are not connected."),
        },
    ]


def _present(*items) -> list[dict]:
    return [item for item in items if item]


def _money_item(name, pair, period, formatter, href):
    return _move_item(name, pair, period, formatter, "percent", "FRED", href, "")


def _percent(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".") + "%"


def _rate_item(name, pair, period, href, source="FRED"):
    return _move_item(name, pair, period, _percent, "points", source, href, "")


def _points_item(name, pair, period, formatter, href, source="FRED"):
    return _move_item(name, pair, period, formatter, "points", source, href, "")


def _level_item(name, pair, period, formatter, source, href):
    return _move_item(name, pair, period, formatter, "percent", source, href, "")


def _move_item(name, pair, period, formatter, kind, source, href, tone):
    if not pair:
        return None
    latest, previous = pair
    date, value = latest
    prior_value = previous[1] if previous else None
    detail = _move_phrase(value, prior_value, period, kind)
    stamp = _stamp(date)
    if stamp:
        detail = f"{detail} · {stamp}" if detail else stamp
    return _reading(name, formatter(value), detail, source, href, tone, date[:10] if date else "",
                    period if period in STALE_DAYS else "day")


def _fear_item(rows):
    if not rows:
        return None
    latest = rows[0]
    try:
        value = float(latest.get("value"))
    except (TypeError, ValueError):
        return None
    label = str(latest.get("value_classification") or "").strip()
    previous = None
    if len(rows) > 1:
        try:
            previous = float(rows[1].get("value"))
        except (TypeError, ValueError):
            previous = None
    detail = _move_phrase(value, previous, "day", "points")
    iso = ""
    try:
        iso = datetime.fromtimestamp(int(latest.get("timestamp")), timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError):
        iso = ""
    stamp = _stamp(iso) if iso else ""
    if stamp:
        detail = f"{detail} · {stamp}" if detail else stamp
    shown = f"{value:.0f}" + (f" · {label}" if label else "")
    return _reading(
        mark("Crypto Fear & Greed"),
        shown,
        detail,
        "Alternative.me",
        "https://alternative.me/crypto/fear-and-greed-index/",
        _tone(label),
        iso,
    )


def _coin_items(payload):
    if not payload:
        return []
    items = []
    dominance = payload.get("btc")
    if dominance is not None:
        try:
            items.append(_reading(
                "Bitcoin dominance",
                f"{float(dominance):.1f}%",
                mark("Share of the total crypto market cap"),
                "CoinGecko",
                "https://www.coingecko.com/en/global-charts",
                "",
            ))
        except (TypeError, ValueError):
            pass
    change = payload.get("change")
    if change is not None:
        try:
            moved = float(change)
        except (TypeError, ValueError):
            moved = None
        if moved is not None:
            items.append(_reading(
                mark("Crypto market cap, 24h"),
                f"{moved:+.1f}%",
                mark("Change in total crypto market cap over the last 24 hours"),
                "CoinGecko",
                "https://www.coingecko.com/en/global-charts",
                "",
            ))
    return items


def _stored_flows():
    """Bitcoin's derivatives record (Coinalyze, about hourly) and the last days of US spot Bitcoin ETF flows (TFTC)
    and total stablecoin supply (DefiLlama), from the app's own tables."""
    if _DB is None:
        return None
    out = {}
    try:
        rows = (_DB.table("asset_market").select("liq_levels, liq_updated_at")
                .eq("asset_key", "Crypto|bitcoin").limit(1).execute().data or [])
        if rows and isinstance(rows[0].get("liq_levels"), dict) and rows[0]["liq_levels"].get("status") == "ok":
            out["btc"] = {**rows[0]["liq_levels"], "updated_at": rows[0].get("liq_updated_at")}
    except Exception:
        pass
    since = (datetime.now(timezone.utc) - timedelta(days=21)).date().isoformat()
    for key, source, series, subject in (("etf", "tftc_btc_etf", "etf_net_flow", "BTC"),
                                         ("stable", "defillama_stablecoins", "stablecoin_supply", "ALL")):
        try:
            got = (_DB.table("capital_flow_observations").select("observed_date, value")
                   .eq("source", source).eq("series", series).eq("subject", subject)
                   .gte("observed_date", since).order("observed_date").execute().data or [])
            by_day = {}
            for row in got:
                by_day[str(row["observed_date"])[:10]] = float(row["value"])
            if by_day:
                out[key] = sorted(by_day.items())
        except Exception:
            pass
    return out or None


def _usd(value: float, signed: bool = False) -> str:
    sign = ("+" if value >= 0 else "−") if signed else ("−" if value < 0 else "")
    a = abs(value)
    for size, unit in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if a >= size:
            return f"{sign}${a / size:.1f}{unit}"
    return f"{sign}${a:,.0f}"


def _flow_items(payload):
    if not payload:
        return []
    items = []
    btc = payload.get("btc") or {}
    series = btc.get("series") or {}
    day = str(btc.get("updated_at") or "")[:10]

    def values(name):
        return [v for v in series.get(name) or [] if v is not None]

    funding = values("funding")
    if funding:
        now = float(funding[-1])
        week = funding[-24 * 7:]
        lean = ("longs pay shorts, so traders lean long" if now > 0 else
                "shorts pay longs, so traders lean short" if now < 0 else "neither side pays")
        crowd = " (high: a crowded long)" if now >= 0.03 else ""
        items.append(_reading(
            mark("Bitcoin funding rate"), f"{now:+.4f}%",
            f"Per funding period on Binance, Bybit and OKX: {lean}{crowd}. 7-day average {sum(week) / len(week):+.4f}%.",
            "Coinalyze", "https://coinalyze.net/bitcoin/funding-rate/",
            "greed" if now >= 0.03 else "fear" if now < 0 else "neutral", day))
    oi = series.get("oi") or []
    if oi and oi[-1]:
        then = oi[-25] if len(oi) >= 25 and oi[-25] else None
        moved = f"{(oi[-1] / then - 1) * 100:+.1f}% in 24h" if then else ""
        items.append(_reading(
            mark("Bitcoin futures open interest"), _usd(float(oi[-1])),
            "All open Bitcoin futures positions on Binance, Bybit and OKX" + (f", {moved}" if moved else "")
            + ". Rising means new money is betting.",
            "Coinalyze", "https://coinalyze.net/bitcoin/open-interest/", "", day))
    longs = sum(v or 0 for v in (series.get("liq_long") or [])[-24:])
    shorts = sum(v or 0 for v in (series.get("liq_short") or [])[-24:])
    if series.get("liq_long") or series.get("liq_short"):
        side = "mostly longs" if longs > 2 * shorts else "mostly shorts" if shorts > 2 * longs else "both sides"
        items.append(_reading(
            mark("Bitcoin liquidations, 24h"), _usd(longs + shorts),
            f"Positions force-closed in the last 24 hours: longs {_usd(longs)}, shorts {_usd(shorts)} ({side}).",
            "Coinalyze", "https://coinalyze.net/bitcoin/liquidations/",
            "fear" if longs > 2 * shorts else "greed" if shorts > 2 * longs else "", day))
    etf = payload.get("etf") or []
    if etf:
        last_day, last = etf[-1]
        five = sum(v for _, v in etf[-5:])
        items.append(_reading(
            mark("Bitcoin spot ETF net flow"), _usd(last, signed=True),
            f"Money into (+) or out of (−) the US spot Bitcoin funds on {_stamp(last_day)}; "
            f"last {min(5, len(etf))} trading days {_usd(five, signed=True)}. "
            "Source: The Commoner Bitcoin ETF Tracker by TFTC.",
            "TFTC", "https://www.tftc.io/bitcoin-etf-flows/",
            "greed" if five > 0 else "fear" if five < 0 else "", last_day))
    stable = payload.get("stable") or []
    if stable:
        last_day, last = stable[-1]
        week_ago = next((v for d, v in reversed(stable) if d <= (datetime.strptime(last_day, "%Y-%m-%d")
                                                                   - timedelta(days=7)).strftime("%Y-%m-%d")), None)
        moved = f", {(last / week_ago - 1) * 100:+.2f}% in 7 days" if week_ago else ""
        items.append(_reading(
            mark("Stablecoin supply"), _usd(last),
            f"All stablecoins in circulation{moved}. Growing supply is cash waiting at the edge of crypto.",
            "DefiLlama", "https://defillama.com/stablecoins", "", last_day))
    return items


def _cnn_item(block):
    if not block:
        return None
    try:
        score = float(block.get("score"))
    except (TypeError, ValueError):
        return None
    rating = str(block.get("rating") or "").strip()
    previous = block.get("previous_close")
    try:
        previous = float(previous) if previous is not None else None
    except (TypeError, ValueError):
        previous = None
    detail = _move_phrase(score, previous, "close", "points")
    shown = f"{score:.0f}" + (f" · {rating.title()}" if rating else "")
    iso = str(block.get("timestamp") or "")[:10]
    if len(iso) < 10 or iso[4] != "-" or iso[7] != "-":
        iso = ""
    return _reading(
        mark("CNN Fear & Greed"),
        shown,
        detail,
        "CNN",
        "https://edition.cnn.com/markets/fear-and-greed",
        _tone(rating),
        iso,
    )


def _reading(name, value, detail, source, href, tone, published: str = "", cadence: str = "day") -> dict:
    return {
        "name": name,
        "value": value,
        "detail": detail,
        "source": source,
        "href": href,
        "tone": tone,
        "published": published,
        "cadence": cadence,
    }


# How old a reading may be before it is out of date, by how often it is published: a daily reading may lag up to 3
# working days (FRED publishes a day or two late), a weekly one 12 days and a monthly one 92 days (a month's figure is
# dated the 1st and published up to two months after the month ends: September's money supply is still the latest in
# late November).
STALE_WORKDAYS = 3
STALE_DAYS = {"week": 12, "month": 92}


def _workdays_between(start, end) -> int:
    days, day = 0, start
    while day < end:
        day += timedelta(days=1)
        if day.weekday() < 5:
            days += 1
    return days


def is_stale(item: dict, today=None) -> bool:
    """True when a reading is older than its usual publishing delay. Undated readings are not judged."""
    try:
        published = datetime.fromisoformat(str(item.get("published") or "")[:10]).date()
    except ValueError:
        return False
    today = today or datetime.now(timezone.utc).date()
    cadence = item.get("cadence") or "day"
    if cadence in STALE_DAYS:
        return (today - published).days > STALE_DAYS[cadence]
    return _workdays_between(published, today) > STALE_WORKDAYS


def mark_stale(groups: list[dict], today=None) -> list[dict]:
    """A copy of the groups with each out-of-date reading marked "stale" (kept on show, left out of every score)."""
    out = []
    for group in groups or []:
        if not isinstance(group, dict):
            out.append(group)
            continue
        items = [{**item, "stale": True} if isinstance(item, dict) and is_stale(item, today) else item
                 for item in group.get("items") or []]
        out.append({**group, "items": items})
    return out


def _move_phrase(latest: float, previous: float | None, period: str, kind: str) -> str:
    if previous is None:
        return ""
    delta = latest - previous
    if kind == "percent":
        if previous == 0:
            return ""
        pct = abs(delta / previous) * 100
        if pct < 0.005:
            return f"Unchanged from the prior {period}"
        word = "Up" if delta > 0 else "Down"
        shown = f"{pct:.2f}".rstrip("0").rstrip(".") if pct < 1 else f"{pct:.1f}"
        return f"{word} {shown}% from the prior {period}"
    if abs(delta) >= 1 and abs(delta - round(delta)) < 0.05:
        places = 0
    elif abs(delta) >= 1:
        places = 1
    else:
        places = 2
    if abs(delta) < 0.005:
        return f"Unchanged from the prior {period}"
    word = "Up" if delta > 0 else "Down"
    return f"{word} {abs(delta):.{places}f} points from the prior {period}"


def _stamp(iso_date: str) -> str:
    try:
        parsed = datetime.strptime(iso_date[:10], "%Y-%m-%d")
    except ValueError:
        return ""
    return f"{parsed.day} {_MONTHS[parsed.month - 1]} {parsed.year}"


def _tone(label: str) -> str:
    text = label.lower()
    if "greed" in text:
        return "greed"
    if "fear" in text:
        return "fear"
    if text:
        return "neutral"
    return ""
