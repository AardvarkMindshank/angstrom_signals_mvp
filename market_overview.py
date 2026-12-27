"""Market overview: major indices, risk gauges and crypto totals for the top of Snapshot.

One fetch is shared by every account. The background worker refreshes it about every 15 minutes
and saves it (table market_overview); the page reads the saved copy, and fetches it itself only
when the saved copy is missing or old.

Sources: Yahoo Finance (indices, VIX, yields, dollar, gold, oil, Bitcoin, Ether), CoinGecko
(total crypto market cap and Bitcoin's share), Alternative.me (crypto Fear & Greed).
"""

from __future__ import annotations

from i18n import mark, t

import html
import math
import time

from market_store import MINIMAL
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


REFRESH_SECONDS = 15 * 60
STALE_SECONDS = 60 * 60
SPARK_POINTS = 30

# key, label, Yahoo symbol, group, unit, exchange (for the open/closed dot), invert colours
SPECS = (
    ("spx", mark("S&P 500"), "^GSPC", "stocks", "index", "nyse", False),
    ("ndx", mark("Nasdaq 100"), "^NDX", "stocks", "index", "nyse", False),
    ("dji", mark("Dow Jones"), "^DJI", "stocks", "index", "nyse", False),
    ("ftse", mark("FTSE 100"), "^FTSE", "stocks", "index", "lse", False),
    ("dax", mark("DAX"), "^GDAXI", "stocks", "index", "xetra", False),
    ("n225", mark("Nikkei 225"), "^N225", "stocks", "index", "tse", False),
    ("hsi", mark("Hang Seng"), "^HSI", "stocks", "index", "hkex", False),
    ("vix", mark("VIX"), "^VIX", "macro", "index", "", True),
    ("us10y", mark("US 10-year"), "^TNX", "macro", "yield", "", False),
    ("dxy", mark("US dollar"), "DX-Y.NYB", "macro", "index", "", False),
    ("gold", mark("Gold"), "GC=F", "macro", "usd", "", False),
    ("oil", mark("Oil (WTI)"), "CL=F", "macro", "usd", "", False),
    ("btc", mark("Bitcoin"), "BTC-USD", "crypto", "usd", "", False),
    ("eth", mark("Ether"), "ETH-USD", "crypto", "usd", "", False),
)

HINTS = {
    "spx": mark("The 500 largest US companies. The usual yardstick for the US stock market."),
    "ndx": mark("Nasdaq 100: the 100 largest non-financial companies listed on Nasdaq, with a heavy tilt to technology."),
    "dji": mark("Dow Jones Industrial Average: 30 large US companies."),
    "ftse": mark("The 100 largest companies on the London Stock Exchange."),
    "dax": mark("The 40 largest German companies."),
    "n225": mark("Japan's main stock index."),
    "hsi": mark("Hong Kong's main stock index."),
    "vix": mark("The 'fear index': how big a move options traders expect in the S&P 500 over the next month. "
           "Rising means more fear; under about 15 is calm, over about 25 is stressed."),
    "us10y": mark("The US 10-year government bond yield, in percent. Rising yields tend to weigh on stocks "
             "and crypto. The change is in percentage points."),
    "dxy": mark("The US dollar against six major currencies. A stronger dollar often weighs on crypto and commodities."),
    "gold": mark("Gold, US dollars per ounce (front-month future). Often bought as a safe haven."),
    "oil": mark("US crude oil (WTI), US dollars per barrel (front-month future)."),
    "btc": mark("Bitcoin in US dollars."),
    "eth": mark("Ether in US dollars."),
    "crypto_cap": mark("The value of all cryptocurrencies together, with the change over 24 hours. "
                  "The line is our own daily record, so it grows a day at a time."),
    "btc_dom": mark("Bitcoin's share of the whole crypto market. Rising often means money moving to safety within crypto. "
               "The line is our own daily record, so it grows a day at a time; the change is in percentage points."),
    "fng": mark("Crypto Fear & Greed, 0 to 100: below 25 extreme fear, above 75 extreme greed."),
}

# Trading hours, local time. Weekends are closed; public holidays are not tracked.
EXCHANGES = {
    "nyse": ("America/New_York", ((9, 30), (16, 0)), None, "New York"),
    "lse": ("Europe/London", ((8, 0), (16, 30)), None, "London"),
    "xetra": ("Europe/Berlin", ((9, 0), (17, 30)), None, "Frankfurt"),
    "tse": ("Asia/Tokyo", ((9, 0), (15, 30)), ((11, 30), (12, 30)), "Tokyo"),
    "hkex": ("Asia/Hong_Kong", ((9, 30), (16, 0)), ((12, 0), (13, 0)), "Hong Kong"),
}


def market_open(exchange: str, now: datetime | None = None) -> bool | None:
    """True while the exchange is in its trading hours on a weekday. None for an unknown exchange."""
    spec = EXCHANGES.get(exchange)
    if not spec:
        return None
    zone, (start, end), lunch, _name = spec
    local = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo(zone))
    if local.weekday() >= 5:
        return False
    minutes = local.hour * 60 + local.minute
    if not (start[0] * 60 + start[1] <= minutes < end[0] * 60 + end[1]):
        return False
    if lunch and lunch[0][0] * 60 + lunch[0][1] <= minutes < lunch[1][0] * 60 + lunch[1][1]:
        return False
    return True


def _finite(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


TRADING_DAY_POINTS = 22      # about 30 calendar days of weekday closes, so a "30-day line" covers 30 days


def series_item(closes, unit: str, points: int = SPARK_POINTS) -> dict | None:
    """Value, day change and sparkline points from a list of daily closes (oldest first)."""
    values = [v for v in (_finite(c) for c in closes or []) if v is not None]
    if not values:
        return None
    last = values[-1]
    before = values[-2] if len(values) >= 2 else None
    change = None
    if before:
        change = (last - before) if unit == "yield" else (last / before - 1) * 100
    return {"value": last, "change": change, "spark": [round(v, 6) for v in values[-points:]]}


def _yahoo_closes(errors: list | None = None) -> dict[str, list[float]]:
    """Daily closes for each symbol, one at a time (the same way the rest of the app reads Yahoo).
    A symbol that fails is skipped."""
    import yfinance as yf

    import futures_rolls

    out = {}
    for _key, _label, symbol, *_rest in SPECS:
        try:
            frame = futures_rolls.daily(symbol, period="3mo") if futures_rolls.covers(symbol) else \
                yf.Ticker(symbol).history(period="3mo", interval="1d", auto_adjust=False)
            closes = frame["Close"].dropna().tolist() if frame is not None and not frame.empty else []
        except Exception as exc:
            if errors is not None:
                errors.append(f"{symbol}: {str(exc)[:100]}")
            continue
        if closes:
            out[symbol] = closes
    return out


def _get(url: str, **params):
    from market_gauges import _session
    response = _session().get(url, params=params or None, timeout=15)
    response.raise_for_status()
    return response.json()


def _crypto_global() -> dict:
    from market_gauges import coingecko_global, market_cap_change
    data = coingecko_global()                       # one shared, cached fetch with a back-off after a 429 (F9)
    return {
        "cap": _finite((data.get("total_market_cap") or {}).get("usd")),
        "cap_change": _finite(market_cap_change(data)),       # None when it disagrees with the big coins
        "btc_dom": _finite((data.get("market_cap_percentage") or {}).get("btc")),
    }


def _fear_greed() -> list[float]:
    import fear_greed
    from market_gauges import _session

    return [r["value"] for r in reversed(fear_greed.read(SPARK_POINTS, get=_session().get))]   # oldest first


def fetch_overview() -> dict:
    """Every reading that could be fetched. A source that fails is left out; the rest still show."""
    items = {}
    errors = []
    try:
        closes = _yahoo_closes(errors)
    except Exception as exc:
        errors.append(f"Yahoo: {str(exc)[:160]}")
        closes = {}
    for key, _label, symbol, group, unit, _exchange, _invert in SPECS:
        item = series_item(closes.get(symbol), unit, SPARK_POINTS if group == "crypto" else TRADING_DAY_POINTS)
        if item:
            items[key] = item
    # Crypto trades all day: Bitcoin and Ether are told over the last 24 hours to the latest price (Binance's own
    # ticker), like the watchlist and the videos, not from a daily close that resets at midnight (11 Dec 2026).
    try:
        import binance_data
        for key, pair in (("btc", "BTCUSDT"), ("eth", "ETHUSDT")):
            tick = binance_data.day_ticker(pair)
            if tick and tick.get("last") and tick.get("open"):
                item = items.get(key) or {"spark": []}
                item["value"], item["change"] = tick["last"], (tick["last"] / tick["open"] - 1) * 100
                item["span"] = "24h"
                item["spark"] = (item.get("spark") or [])[:-1] + [round(tick["last"], 6)] if item.get("spark") else []
                items[key] = item
    except Exception as exc:
        errors.append(f"Binance: {str(exc)[:160]}")
    try:
        crypto = _crypto_global()
        if crypto.get("cap"):
            items["crypto_cap"] = {"value": crypto["cap"], "change": crypto.get("cap_change"), "spark": []}
        if crypto.get("btc_dom"):
            items["btc_dom"] = {"value": crypto["btc_dom"], "change": None, "spark": []}
    except Exception as exc:
        errors.append(f"CoinGecko: {str(exc)[:160]}")
    try:
        fng = _fear_greed()
        if fng:
            items["fng"] = {"value": fng[-1], "change": (fng[-1] - fng[-2]) if len(fng) > 1 else None, "spark": fng}
    except Exception as exc:
        errors.append(f"Fear & Greed: {str(exc)[:160]}")
    for line in errors:
        print(f"Market overview: {line}")
    return {"items": items, "fetched_at": time.time(), "errors": errors[:20]}


# ---------------------------------------------------------------- saving and reading

def save_overview(supabase, overview: dict) -> bool:
    if not overview.get("items"):
        return False
    try:
        supabase.table("market_overview").upsert({
            "id": "latest",
            "data": overview,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }, on_conflict="id", returning=MINIMAL).execute()
        return True
    except Exception as exc:
        print(f"Market overview not saved. Run the latest supabase_rls.sql. {str(exc)[:160]}")
        return False


def load_overview(supabase) -> dict | None:
    try:
        rows = supabase.table("market_overview").select("data").eq("id", "latest").limit(1).execute().data or []
    except Exception:
        return None
    data = (rows[0] or {}).get("data") if rows else None
    return data if isinstance(data, dict) and data.get("items") else None


# Readings with no free history: we keep our own, one value per day (the latest of that day).
KEPT_HISTORY = ("btc_dom", "crypto_cap")


def carry_history(overview: dict, previous: dict | None, today: str | None = None) -> dict:
    """Add today's value of each KEPT_HISTORY reading to the daily history saved last time, and use
    that history for the card's line. Bitcoin share also gets its change since the last earlier day."""
    today = today or datetime.now(timezone.utc).date().isoformat()
    history = dict((previous or {}).get("history") or {})
    items = overview.get("items") or {}
    for key in KEPT_HISTORY:
        days = dict(history.get(key) or {})
        item = items.get(key)
        if item and _finite(item.get("value")) is not None:
            days[today] = round(float(item["value"]), 6)
        days = dict(sorted(days.items())[-SPARK_POINTS:])
        history[key] = days
        if item:
            values = [v for _d, v in sorted(days.items())]
            item["spark"] = values if len(values) >= 2 else []
            if key == "btc_dom" and len(values) >= 2:
                item["change"] = values[-1] - values[-2]
    overview["history"] = history
    return overview


def keep_recent(overview: dict, previous: dict | None) -> dict:
    """A reading its source refused this time (CoinGecko's 429s) keeps its last value, so its card doesn't vanish until the
    next refresh. Only while that value is under STALE_SECONDS old, counted from when it was really fetched ("at"). When
    nothing at all was fetched nothing is kept, so the saved copy goes stale and is flagged."""
    items = overview.get("items") or {}
    if not items:
        return overview
    now = float(overview.get("fetched_at") or time.time())
    for item in items.values():
        item["at"] = now
    for key, item in ((previous or {}).get("items") or {}).items():
        if key in items or not isinstance(item, dict):
            continue
        at = float(item.get("at") or (previous or {}).get("fetched_at") or 0)
        if now - at < STALE_SECONDS:
            items[key] = {**item, "at": at}
    return overview


def refresh_due(supabase) -> None:
    """Worker step: fetch and save when the saved copy is older than REFRESH_SECONDS."""
    try:      # the save time only: the whole saved copy is downloaded only when a new one is due (database egress)
        rows = (supabase.table("market_overview").select("fetched_at:data->fetched_at").eq("id", "latest").limit(1)
                .execute().data or [])
        fetched = float((rows[0] or {}).get("fetched_at") or 0) if rows else 0.0
    except Exception:
        fetched = 0.0
    if time.time() - fetched < REFRESH_SECONDS:
        return
    saved = load_overview(supabase)
    overview = keep_recent(carry_history(fetch_overview(), saved), saved)   # history first: a kept value isn't today's
    if save_overview(supabase, overview):
        print(f"Market overview saved: {len(overview['items'])} readings")


# ---------------------------------------------------------------- display

_GREEN, _GREEN_BG = "#15803d", "#dcfce7"
_RED, _RED_BG = "#b91c1c", "#fee2e2"
_GREY, _GREY_BG = "#6b7280", "#f3f4f6"


def value_text(key: str, unit: str, value: float) -> str:
    if key == "crypto_cap":
        return f"${value / 1e12:.2f}T" if value >= 1e12 else f"${value / 1e9:.0f}B"
    if key == "btc_dom":
        return f"{value:.1f}%"
    if unit == "yield":
        return f"{value:.2f}%"
    if key == "fng":
        return f"{value:.0f}"
    prefix = "$" if unit == "usd" else ""
    if value >= 1000:
        return f"{prefix}{value:,.0f}"
    return f"{prefix}{value:,.2f}"


def change_pill(change, unit: str, invert: bool = False) -> str:
    if change is None:
        return ""
    if unit in ("yield", "pct"):
        text = t("{change:+.2f} pt", change=change)
    elif unit == "points":
        text = f"{change:+.0f}"
    else:
        text = f"{change:+.1f}%"
    small = abs(change) < (0.005 if unit in ("yield", "pct") else 0.05)
    up = change > 0
    if small:
        fg, bg, arrow = _GREY, _GREY_BG, ""
    elif up != invert:
        fg, bg, arrow = _GREEN, _GREEN_BG, "▲ " if up else "▼ "
    else:
        fg, bg, arrow = _RED, _RED_BG, "▲ " if up else "▼ "
    if small:
        arrow = ""
    return (
        f"<span style='display:inline-block;padding:1px 7px;border-radius:999px;background:{bg};color:{fg};"
        f"font-size:0.75rem;font-weight:700;white-space:nowrap;'>{arrow}{html.escape(text.lstrip('+-') if arrow else text)}</span>"
    )


def spark_svg(values, invert: bool = False, width: int = 84, height: int = 24) -> str:
    points = [v for v in (_finite(x) for x in values or []) if v is not None]
    if len(points) < 2:
        return ""
    low, high = min(points), max(points)
    span = (high - low) or 1.0
    last = len(points) - 1
    path = " ".join(
        f"{2 + (width - 4) * i / last:.1f},{2 + (height - 4) * (1 - (v - low) / span):.1f}"
        for i, v in enumerate(points)
    )
    rising = points[-1] >= points[0]
    colour = _GREEN if rising != invert else _RED
    # Stretches to the card's width; the line keeps its shape.
    return (
        f"<svg viewBox='0 0 {width} {height}' preserveAspectRatio='none' aria-hidden='true' "
        f"style='display:block;width:100%;height:{height}px;'>"
        f"<polyline fill='none' stroke='{colour}' stroke-width='1.5' stroke-linejoin='round' "
        f"stroke-linecap='round' vector-effect='non-scaling-stroke' points='{path}'/></svg>"
    )


def _fng_word(value: float) -> str:
    if value < 25:
        return mark("Extreme fear")
    if value < 45:
        return mark("Fear")
    if value <= 55:
        return mark("Neutral")
    if value <= 75:
        return mark("Greed")
    return mark("Extreme greed")


# Display groups, in order: (name, heading).
# Crypto and Sentiment & risk first, then Stock markets, then Rates & dollar beside Commodities (24 Nov 2026, Angus).
GROUPS = (
    ("crypto", mark("🪙 Crypto")),
    ("risk", mark("🧭 Sentiment & risk")),
    ("stocks", mark("📈 Stock markets")),
    ("rates", mark("🏦 Rates & dollar")),
    ("commodities", mark("🛢️ Commodities")),
)
_GROUP_OF = {
    "spx": "stocks", "ndx": "stocks", "dji": "stocks", "ftse": "stocks", "dax": "stocks", "n225": "stocks",
    "hsi": "stocks", "us10y": "rates", "dxy": "rates", "gold": "commodities", "oil": "commodities",
    "btc": "crypto", "eth": "crypto", "crypto_cap": "crypto", "btc_dom": "crypto", "vix": "risk", "fng": "risk",
}
_EXTRA = (("crypto_cap", mark("Crypto market cap"), "usd"), ("btc_dom", mark("Bitcoin share"), "pct"),
          ("fng", mark("Fear & Greed"), "points"))


def _wanted(key: str, crypto: bool, stocks: bool) -> bool:
    """Which readings a trader of these markets sees. Crypto-only traders still get the
    VIX, the dollar and the 10-year yield, which move crypto too."""
    group = _GROUP_OF.get(key)
    if group in ("stocks", "commodities"):
        return stocks
    if group == "rates":
        return stocks or crypto
    if group == "crypto":
        return crypto
    if key == "vix":
        return stocks or crypto
    if key == "fng":
        return crypto
    return False


def card_list(overview: dict | None, crypto: bool, stocks: bool, now: datetime | None = None) -> list[dict]:
    """The cards to show, in display order, for the markets this account trades."""
    items = (overview or {}).get("items") or {}
    found = {}
    for key, label, _symbol, _group, unit, exchange, invert in SPECS:
        if key in items and _wanted(key, crypto, stocks):
            found[key] = {"key": key, "label": label, "unit": unit, "exchange": exchange, "invert": invert, **items[key]}
    for key, label, unit in _EXTRA:
        if key in items and _wanted(key, crypto, stocks):
            found[key] = {"key": key, "label": label, "unit": unit, "exchange": "", "invert": False, **items[key]}
    cards = []
    order = [spec[0] for spec in SPECS] + [extra[0] for extra in _EXTRA]
    for group, _heading in GROUPS:
        for key in order:
            if key in found and _GROUP_OF.get(key) == group:
                card = found[key]
                card["group"] = group
                card["open"] = market_open(card["exchange"], now) if card["exchange"] else None
                cards.append(card)
    return cards


CRYPTO_KEYS = ("btc", "eth", "crypto_cap", "btc_dom", "fng")


def _card_html(card: dict) -> str:
    key, unit = card["key"], card["unit"]
    hint = t(HINTS.get(key, ""))
    dot = ""
    if card["open"] is not None:
        place = EXCHANGES[card["exchange"]][3]
        state = t("{place} is open", place=place) if card["open"] else t("{place} is closed", place=place)
        dot = (
            f"<span title='{html.escape(state)}' style='display:inline-block;width:8px;height:8px;"
            f"border-radius:50%;margin-right:5px;vertical-align:1px;"
            f"background:{'#22c55e' if card['open'] else '#cbd5e1'};'></span>"
        )
        hint = f"{hint} " + (t("{place} is open now (public holidays are not shown).", place=place) if card["open"]
                             else t("{place} is closed now (public holidays are not shown).", place=place))
    if key in CRYPTO_KEYS:
        hint += " " + (t("The change is over the last 24 hours.") if key == "crypto_cap" else
                       t("The change is since 00:00 UTC.") if key in ("btc", "eth") else "")
    else:
        hint += " " + t("The change is since the previous close; while the market is closed it is the last trading "
                        "session's move.")
    value = value_text(key, unit, card["value"])
    sub = ""
    if key == "fng":
        sub = f"<span style='font-size:0.75rem;color:{_GREY};'>{html.escape(t(_fng_word(card['value'])))}</span>"
    pill = change_pill(card.get("change"), unit, card["invert"])
    spark = spark_svg(card.get("spark"), card["invert"])
    return (
        f"<div class='ang-card' title='{html.escape(hint, quote=True)}' "
        "style='min-width:0;padding:8px 10px;margin:0;'>"
        f"<div class='ang-kicker' style='white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'>{dot}{html.escape(t(card['label']))}</div>"
        "<div style='display:flex;align-items:baseline;gap:6px;flex-wrap:wrap;margin:2px 0;'>"
        f"<span style='font-weight:700;font-size:1.05rem;'>{html.escape(value)}</span>{pill}{sub}</div>"
        f"{spark}</div>"
    )


def overview_html(overview: dict | None, crypto: bool, stocks: bool, now: datetime | None = None) -> str:
    """The cards in labelled groups. Empty when nothing has been fetched yet.

    Wide screens: groups flow side by side, each taking room for its cards, so small groups share a row.
    Phones: each group is one row you swipe sideways."""
    cards = card_list(overview, crypto, stocks, now)
    if not cards:
        return ""
    parts = [
        "<style>"
        ".ang-mkt{display:flex;flex-wrap:wrap;gap:10px 14px;margin:-10px 0 16px;}"
        ".ang-mkt-group{min-width:0;}"
        ".ang-mkt-cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(128px,1fr));gap:8px;}"
        "@media (max-width:640px){.ang-mkt-group{flex:1 1 100% !important;}"
        ".ang-mkt-cards{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;padding-bottom:4px;}"
        ".ang-mkt-cards>div{flex:0 0 150px;scroll-snap-align:start;}}"
        "</style>",
        "<div class='ang-mkt'>",
    ]
    for group, heading in GROUPS:
        members = [card for card in cards if card["group"] == group]
        if not members:
            continue
        count = len(members)
        parts.append(
            # Grows in proportion to its number of cards; never narrower than they need.
            f"<div class='ang-mkt-group' style='flex:{count} 1 {count * 136 - 8}px;'>"
            f"<div class='ang-kicker' style='font-weight:600;margin:0 0 4px;'>{html.escape(t(heading))}</div>"
            "<div class='ang-mkt-cards'>" + "".join(_card_html(card) for card in members) + "</div></div>"
        )
    parts.append("</div>")
    return "".join(parts)
