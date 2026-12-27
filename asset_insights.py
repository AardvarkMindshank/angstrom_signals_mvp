"""🔎 Asset insights (6 Dec 2026, Angus approved the "New asset insights" mock-ups): the extra facts a trader uses beside
our readings, kept once a day for every watched and funnel asset by the background worker (run_alerts.py), and six
new readings recorded every day so they can be tested in Soundings before they join the signal library.

Stocks (Yahoo Finance, read through yfinance): official links, sector, the 52-week range, the analysts (rating split
and its monthly trend, each firm's upgrade or downgrade with its old and new target, the target range), director
dealings (Form 4: buys, sells, planned sales), share splits, earnings beats and misses with the next-day move worked
out from the daily prices, the move the options market prices in before the next report, ownership and short interest.
Coins (CoinGecko): links, sectors, supply and fully diluted value, the all-time high and low. The crypto market
(CoinGecko): sector moves and trending coins, every 30 minutes, with a daily record for the 7-day comparison.

Stored in asset_insights (asset_key → data, checked_at) and insight_readings (asset_key, day → the six readings),
sql/2027-01-09_asset_insights.sql. Futures crowding (Binance) is recorded by the data service (service/crowding.py),
which Binance doesn't refuse. Figures are descriptive, never advice. Logs print counts only.
"""
from __future__ import annotations

import math
import time
from datetime import date, datetime, timedelta, timezone

DATA_VERSION = 4                   # 4: earnings record the day their move was known, for the rebuilt days (13 Dec 2026); 3: insider buys marked routine or out of pattern (6 Dec 2026); 2: earnings in New York time. Older stocks are redone at once
STOCK_SECONDS = 20 * 3600          # each stock once a day (a little under, so the daily slot doesn't drift)
COIN_SECONDS = 20 * 3600
MARKET_SECONDS = 30 * 60
STOCKS_PER_RUN = 6                 # each stock is about 8 Yahoo calls; the worker runs every 5 minutes
COINS_PER_RUN = 8                  # CoinGecko's free tier allows about 30 calls a minute
CG = "https://api.coingecko.com/api/v3"


def _f(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _clamp(x, lo=-100, hi=100):
    return int(round(max(lo, min(hi, x))))


def _day(v) -> str | None:
    try:
        return str(v)[:10] if v is not None and str(v)[:4].isdigit() else None
    except Exception:
        return None


def _rows(df, limit=None):
    if df is None:
        return []
    try:
        d = df.reset_index()
        rows = d.to_dict("records")
        return rows[:limit] if limit else rows
    except Exception:
        return []


# ---- stocks --------------------------------------------------------------------------------------------------------

def classify_insider(text: str) -> str:
    """'buy' (open-market purchase), 'sell', 'planned' (a sale under a planned-sale scheme, shown but barely counted),
    or '' (awards, gifts, option exercises: not a decision to buy or sell)."""
    t = str(text or "").lower()
    if t.startswith("purchase") or "purchase at price" in t:
        return "buy"
    if t.startswith("sale") or "sale at price" in t:
        return "planned" if "10b5" in t or "planned" in t else "sell"
    return ""


def _session(when: str) -> tuple[str, bool]:
    """(the New York trading day of a report, whether it came after the close). Yahoo stamps reports in New York
    time (16:30-05:00 is after the close, 08:30-05:00 before the open); a stamp without a time counts as before the
    open. 6 Dec 2026: the hour used to be read off the string as if it were UTC, so an after-close report was
    measured on the day before it and Apple's usual move came out at ±0.7%."""
    if not when[:10]:
        return "", False
    try:
        from zoneinfo import ZoneInfo

        t = datetime.fromisoformat(when.replace("Z", "+00:00"))
        if t.tzinfo is None:
            return when[:10], False
        ny = t.astimezone(ZoneInfo("America/New_York"))
        return ny.date().isoformat(), (ny.hour, ny.minute) >= (16, 0)
    except ValueError:
        return when[:10], False


def earnings_reactions(reports: list[dict], closes: list[tuple[str, float]]) -> list[dict]:
    """The price move the trading day after each past report: a report after the close (from 20:00 UTC) is judged
    close-to-next-close, one before the open close-to-close across that day."""
    if not closes:
        return reports
    days = [d for d, _ in closes]
    px = dict(closes)
    out = []
    for r in reports:
        d, after = _session(str(r.get("at") or ""))
        if not d or r.get("actual") is None:
            out.append(r)
            continue
        try:
            i = next(k for k, x in enumerate(days) if x >= d)
        except StopIteration:
            out.append(r)
            continue
        if after:
            a, b = (days[i], days[i + 1]) if days[i] == d and i + 1 < len(days) else (None, None)
        else:
            a, b = (days[i - 1], days[i]) if i > 0 else (None, None)
        move = (px[b] / px[a] - 1) * 100 if a and b and px.get(a) else None
        out.append({**r, "move": round(move, 2) if move is not None else None,
                    "move_on": b if move is not None else None})   # the day whose close made the move known
    return out


def analyst_momentum(actions: list[dict], today: date) -> int | None:
    """Upgrades minus downgrades over 30 days (20 points each, at most ±60) plus the average change in the price
    targets set in that time (5 points per 1%, at most ±40). None when no firm acted."""
    since = (today - timedelta(days=30)).isoformat()
    recent = [a for a in actions if str(a.get("date") or "") >= since]
    if not recent:
        return None
    net = sum(1 for a in recent if a.get("action") == "up") - sum(1 for a in recent if a.get("action") == "down")
    moves = [(a["pt"] / a["prior_pt"] - 1) * 100 for a in recent if _f(a.get("pt")) and _f(a.get("prior_pt"))]
    tgt = sum(moves) / len(moves) if moves else 0.0
    return _clamp(max(-60, min(60, 20 * net)) + max(-40, min(40, 5 * tgt)))


def target_room(target: float | None, price: float | None, daily_vol: float | None) -> int | None:
    """How far the average target is from the price, in the stock's usual daily moves (10 points each)."""
    if not target or not price or not daily_vol:
        return None
    return _clamp((target / price - 1) * 100 / daily_vol * 10)


def insider_buying(insiders: list[dict], today: date) -> int:
    """Open-market buys over 90 days: 30 points for each insider who bought out of their usual pattern, plus up to 40
    for the money they put in (10 per tenfold above $10,000). 6 Dec 2026: a routine buyer (one who bought in the same
    month in each of the 3 years before, marked by routine_marks) adds only 5 points and no money: research
    (Cohen, Malloy & Pomorski) finds those buys predict almost nothing, while out-of-pattern ones carry the signal.
    Selling alone never scores below 0: it is common and usually means little."""
    since = (today - timedelta(days=90)).isoformat()
    buys = [i for i in insiders if i.get("kind") == "buy" and str(i.get("date") or "") >= since]
    if not buys:
        return 0
    fresh = [i for i in buys if not i.get("routine")]
    people = len({i.get("name") for i in fresh})
    routine = len({i.get("name") for i in buys if i.get("routine")} - {i.get("name") for i in fresh})
    value = sum(_f(i.get("value")) or 0 for i in fresh)
    money = max(0.0, min(40.0, 10 * math.log10(max(value, 1) / 1e4))) if value > 1e4 else 0.0
    return _clamp(30 * people + 5 * routine + money, 0, 100)


# The months each insider bought in, from the SEC's filings (insider_history.py, kept on the reports branch).
INSIDER_MONTHS = "https://raw.githubusercontent.com/AardvarkMindshank/angstrom_signals_mvp/reports/data/insiders/months/{t}.json"


def routine_marks(ticker: str, insiders: list[dict], get=None) -> bool:
    """Marks each buy routine (True) or not (False) when the SEC history knows the company. False if the history
    can't be read: then every buy counts as out of pattern, as before 6 Dec 2026."""
    from insider_history import name_key

    try:
        if get is None:
            import requests
            get = lambda url: requests.get(url, timeout=10)  # noqa: E731
        r = get(INSIDER_MONTHS.format(t=ticker.upper().replace(".", "-")))
        if r.status_code != 200:
            return False
        owners = {k: set(v) for k, v in (r.json().get("owners") or {}).items()}
    except Exception:
        return False
    for i in insiders:
        if i.get("kind") != "buy" or not str(i.get("date") or "")[:7]:
            continue
        y, m = int(i["date"][:4]), i["date"][5:7]
        had = owners.get(name_key(i.get("name")), set())
        i["routine"] = all(f"{y - k}-{m}" in had for k in (1, 2, 3))
    return True


def squeeze_setup(short_pct: float | None, days_to_cover: float | None, change: float | None) -> int | None:
    """Short interest (3 points per 1% of the free shares), days to cover (5 points a day) and the rise since last
    month (5 points per 10%), 0 to 100."""
    if short_pct is None and days_to_cover is None:
        return None
    s = (short_pct or 0) * 100 * 3 + (days_to_cover or 0) * 5 + max(0.0, (change or 0) * 100) / 10 * 5
    return _clamp(s, 0, 100)


def earnings_drift(reports: list[dict], today: date) -> int | None:
    """After the latest report (within 60 days): when the surprise and the first-day move agree, a score that fades
    to 0 over 60 days; when they disagree, 0."""
    past = [r for r in reports if r.get("actual") is not None and r.get("move") is not None]
    if not past:
        return None
    last = max(past, key=lambda r: str(r.get("at")))
    try:
        age = (today - date.fromisoformat(str(last["at"])[:10])).days
    except ValueError:
        return None
    if age > 60 or age < 0:
        return 0
    s, m = _f(last.get("surprise")) or 0.0, _f(last.get("move")) or 0.0
    if s == 0 or m == 0 or (s > 0) != (m > 0):
        return 0
    size = min(100.0, abs(s) * 5 + abs(m) * 8)
    return _clamp(math.copysign(size * (1 - age / 60), m))


def expected_move(t, price: float | None, after: str | None) -> dict | None:
    """The at-the-money straddle of the first expiry on or after `after` (the next report), as a share of the price:
    the move the options market prices in up to that day."""
    if not price or not after:
        return None
    try:
        exp = next((e for e in t.options if e >= after), None)
        if not exp or (date.fromisoformat(exp) - date.fromisoformat(after[:10])).days > 7:
            return None                   # no expiry soon after the report: the straddle would price weeks of other news
        ch = t.option_chain(exp)
        calls, puts = ch.calls, ch.puts
        k = min(calls["strike"], key=lambda s: abs(s - price))

        def mid(df):
            row = df[df["strike"] == k].iloc[0]
            b, a = _f(row.get("bid")), _f(row.get("ask"))
            return (b + a) / 2 if b and a else _f(row.get("lastPrice"))
        c, p = mid(calls), mid(puts)
        if not c or not p:
            return None
        return {"expiry": exp, "pct": round((c + p) / price * 100, 2), "strike": float(k)}
    except Exception:
        return None


def stock(ticker: str, today: date | None = None) -> dict | None:
    import yfinance as yf

    today = today or date.today()
    t = yf.Ticker(ticker)
    try:
        info = t.info or {}
    except Exception:
        return None
    out: dict = {"kind": "stock", "as_of": today.isoformat()}
    out["links"] = {k: v for k, v in {"website": info.get("website"), "ir": info.get("irWebsite"),
                                      "sec": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={ticker}&type=&dateb=&owner=include&count=40",
                                      "news": None}.items() if v}
    out["profile"] = {"sector": info.get("sector"), "industry": info.get("industry"),
                      "employees": info.get("fullTimeEmployees"), "summary": str(info.get("longBusinessSummary") or "")[:400]}
    price = _f(info.get("currentPrice")) or _f(info.get("regularMarketPrice"))
    out["range52"] = {"high": _f(info.get("fiftyTwoWeekHigh")), "low": _f(info.get("fiftyTwoWeekLow")), "price": price}
    out["analysts"] = {"key": info.get("recommendationKey"), "mean": _f(info.get("recommendationMean")),
                       "count": info.get("numberOfAnalystOpinions"),
                       "target": {"low": _f(info.get("targetLowPrice")), "mean": _f(info.get("targetMeanPrice")),
                                  "median": _f(info.get("targetMedianPrice")), "high": _f(info.get("targetHighPrice"))}}
    try:
        trend = []
        for r in _rows(t.recommendations):
            trend.append({"period": r.get("period"), "sb": int(r.get("strongBuy") or 0), "b": int(r.get("buy") or 0),
                          "h": int(r.get("hold") or 0), "s": int(r.get("sell") or 0), "ss": int(r.get("strongSell") or 0)})
        out["analysts"]["trend"] = trend[:4]
    except Exception:
        pass
    try:
        since = (today - timedelta(days=200)).isoformat()
        acts = []
        for r in _rows(t.upgrades_downgrades):
            d = _day(r.get("GradeDate"))
            if not d or d < since:
                continue
            acts.append({"date": d, "firm": str(r.get("Firm") or "")[:40], "to": r.get("ToGrade"), "from": r.get("FromGrade"),
                         "action": r.get("Action"), "pt_action": r.get("priceTargetAction"),
                         "pt": _f(r.get("currentPriceTarget")) or None, "prior_pt": _f(r.get("priorPriceTarget")) or None})
        out["analysts"]["actions"] = sorted(acts, key=lambda a: a["date"], reverse=True)[:60]
    except Exception:
        out["analysts"]["actions"] = []
    try:
        ins = []
        since = (today - timedelta(days=370)).isoformat()
        for r in _rows(t.insider_transactions):
            d = _day(r.get("Start Date"))
            kind = classify_insider(r.get("Text"))
            if not d or d < since or not kind:
                continue
            ins.append({"date": d, "name": str(r.get("Insider") or "")[:40], "role": str(r.get("Position") or "")[:40],
                        "kind": kind, "shares": _f(r.get("Shares")), "value": _f(r.get("Value"))})
        out["insiders"] = ins[:80]
        out["insiders_checked"] = routine_marks(ticker, out["insiders"])
    except Exception:
        out["insiders"] = None                  # the feed failed (not "no buys"): a redo waits for it (13 Dec 2026)
    try:
        out["splits"] = [{"date": str(k)[:10], "ratio": float(v)} for k, v in t.splits.items()][-6:]
    except Exception:
        out["splits"] = []
    out["holders"] = {"institutions": _f(info.get("heldPercentInstitutions")), "insiders": _f(info.get("heldPercentInsiders"))}
    short_date = info.get("dateShortInterest")
    out["short"] = {"pct_float": _f(info.get("shortPercentOfFloat")), "days_to_cover": _f(info.get("shortRatio")),
                    "shares": _f(info.get("sharesShort")), "prior": _f(info.get("sharesShortPriorMonth")),
                    "as_of": datetime.fromtimestamp(int(short_date), timezone.utc).date().isoformat() if str(short_date or "").isdigit() else None}
    closes = []
    try:
        hist = t.history(period="3y", interval="1d", auto_adjust=False)      # as traded, like the chart
        closes = [(str(i)[:10], float(c)) for i, c in hist["Close"].items() if c == c]
    except Exception:
        pass
    try:
        reps = []
        for r in _rows(t.earnings_dates, 14):
            at = r.get("Earnings Date")
            reps.append({"at": at.isoformat() if hasattr(at, "isoformat") else str(at), "estimate": _f(r.get("EPS Estimate")),
                         "actual": _f(r.get("Reported EPS")), "surprise": _f(r.get("Surprise(%)"))})
        out["earnings"] = earnings_reactions(sorted(reps, key=lambda r: r["at"]), closes)[-10:]
    except Exception:
        out["earnings"] = []
    rets = [math.log(closes[i][1] / closes[i - 1][1]) * 100 for i in range(max(1, len(closes) - 30), len(closes)) if closes[i - 1][1]]
    vol = (sum(x * x for x in rets) / len(rets)) ** 0.5 if len(rets) >= 10 else None
    out["daily_vol"] = round(vol, 3) if vol else None
    nxt = next((r["at"][:10] for r in out.get("earnings", []) if r.get("actual") is None and r["at"][:10] >= today.isoformat()), None)
    out["next_report"] = nxt
    out["expected_move"] = expected_move(t, price, nxt) if nxt else None
    out["readings"] = readings_for_stock(out, today)
    return out


def readings_for_stock(d: dict, today: date) -> dict:
    a = d.get("analysts") or {}
    sh = d.get("short") or {}
    change = (sh["shares"] / sh["prior"] - 1) if _f(sh.get("shares")) and _f(sh.get("prior")) else None
    return {"analyst_momentum": analyst_momentum(a.get("actions") or [], today),
            "target_room": target_room((a.get("target") or {}).get("mean"), (d.get("range52") or {}).get("price"), d.get("daily_vol")),
            "insider_buying": insider_buying(d["insiders"], today) if d.get("insiders") is not None else None,
            "squeeze": squeeze_setup(sh.get("pct_float"), sh.get("days_to_cover"), change),
            "earnings_drift": earnings_drift(d.get("earnings") or [], today)}


# ---- coins and the crypto market ---------------------------------------------------------------------------------

def dilution(mcap: float | None, fdv: float | None) -> int | None:
    """How much of the coin is still to come: 0 when everything is out, 100 at a fully diluted value 3× the market cap."""
    if not mcap or not fdv:
        return None
    return _clamp((fdv / mcap - 1) * 50, 0, 100)


def coin(session, coin_id: str) -> dict | None:
    r = session.get(f"{CG}/coins/{coin_id}", params={"localization": "false", "tickers": "false", "market_data": "true",
                                                    "community_data": "false", "developer_data": "false"}, timeout=20)
    if r.status_code != 200:
        raise RuntimeError(f"CoinGecko {r.status_code}")
    j = r.json()
    ln = j.get("links") or {}
    md = j.get("market_data") or {}
    usd = lambda k: _f((md.get(k) or {}).get("usd")) if isinstance(md.get(k), dict) else _f(md.get(k))  # noqa: E731
    gh = ((ln.get("repos_url") or {}).get("github") or [])
    links = {"website": next((u for u in ln.get("homepage") or [] if u), None), "whitepaper": ln.get("whitepaper") or None,
             "explorer": next((u for u in ln.get("blockchain_site") or [] if u), None),
             "x": f"https://x.com/{ln['twitter_screen_name']}" if ln.get("twitter_screen_name") else None,
             "reddit": ln.get("subreddit_url") or None, "github": gh[0] if gh else None}
    mcap, fdv = usd("market_cap"), usd("fully_diluted_valuation")
    out = {"kind": "coin", "as_of": date.today().isoformat(), "links": {k: v for k, v in links.items() if v},
           "categories": [c for c in (j.get("categories") or []) if c and "Portfolio" not in c and "Index" not in c][:4],
           "genesis": j.get("genesis_date"),
           "supply": {"circulating": _f(md.get("circulating_supply")), "total": _f(md.get("total_supply")), "max": _f(md.get("max_supply"))},
           "market_cap": mcap, "fdv": fdv,
           "ath": {"price": usd("ath"), "date": _day((md.get("ath_date") or {}).get("usd")), "change_pct": usd("ath_change_percentage")},
           "atl": {"price": usd("atl"), "date": _day((md.get("atl_date") or {}).get("usd"))}}
    out["readings"] = {"dilution": dilution(mcap, fdv)}
    return out


SECTORS = {"layer-1": "Layer 1", "layer-2": "Layer 2", "decentralized-finance-defi": "DeFi", "meme-token": "Memes",
           "artificial-intelligence": "AI", "ai-agents": "AI agents", "real-world-assets-rwa": "RWA", "stablecoins": "Stablecoins",
           "exchange-based-tokens": "Exchange", "gaming": "Gaming", "decentralized-exchange": "DEX", "liquid-staking": "Liquid staking"}


def market(session, before: dict | None) -> dict | None:
    r = session.get(f"{CG}/coins/categories", timeout=20)
    if r.status_code != 200:
        raise RuntimeError(f"CoinGecko {r.status_code}")
    cats = {c["id"]: c for c in r.json() if isinstance(c, dict) and c.get("id") in SECTORS}
    sectors = [{"id": k, "name": SECTORS[k], "market_cap": _f(c.get("market_cap")), "change_24h": _f(c.get("market_cap_change_24h"))}
               for k, c in cats.items()]
    btc = btc_24h = None
    try:
        b = session.get(f"{CG}/simple/price", params={"ids": "bitcoin", "vs_currencies": "usd", "include_24hr_change": "true"},
                        timeout=20).json().get("bitcoin") or {}
        btc, btc_24h = _f(b.get("usd")), _f(b.get("usd_24h_change"))
    except Exception:
        pass
    if btc is None:                       # CoinGecko busy: Coinbase's last 24 hours instead
        try:
            st = session.get("https://api.exchange.coinbase.com/products/BTC-USD/stats", timeout=20).json()
            o, last = _f(st.get("open")), _f(st.get("last"))
            if o and last:
                btc, btc_24h = last, (last / o - 1) * 100
        except Exception:
            pass
    day = date.today().isoformat()
    hist = dict((before or {}).get("history") or {})
    hist[day] = {s["id"]: s["market_cap"] for s in sectors if s["market_cap"]}
    if btc:
        hist[day]["_btc"] = btc
    hist = {d: v for d, v in sorted(hist.items())[-9:]}
    week = next((v for d, v in sorted(hist.items()) if d <= (date.today() - timedelta(days=7)).isoformat()), None)
    for s in sectors:
        old = (week or {}).get(s["id"])
        s["change_7d"] = round((s["market_cap"] / old - 1) * 100, 2) if old and s["market_cap"] else None
    old_btc = (week or {}).get("_btc")
    btc_7d = round((btc / old_btc - 1) * 100, 2) if btc and old_btc else None
    trending = []
    try:
        tr = session.get(f"{CG}/search/trending", timeout=20).json().get("coins", [])[:8]
        for c in tr:
            it = c.get("item") or {}
            ch = ((it.get("data") or {}).get("price_change_percentage_24h") or {}).get("usd")
            trending.append({"id": it.get("id"), "symbol": str(it.get("symbol") or "").upper(), "name": it.get("name"),
                             "change_24h": round(ch, 2) if _f(ch) is not None else None})
    except Exception:
        pass
    return {"kind": "market", "sectors": sorted(sectors, key=lambda s: -(s["market_cap"] or 0)), "trending": trending,
            "btc_24h": round(btc_24h, 2) if btc_24h is not None else None, "btc_7d": btc_7d,
            "history": hist, "at": datetime.now(timezone.utc).isoformat()}


# ---- the worker's pass ----------------------------------------------------------------------------------------------

def _checked(supabase, keys: list[str]) -> tuple[dict, set]:
    """(when each asset was last checked, the stocks saved by an older DATA_VERSION). REDO_TRIES gets each old stock's
    saved count of redos tried without the insider feed (13 Dec 2026)."""
    out, old = {}, set()
    for i in range(0, len(keys), 150):
        rows = supabase.table("asset_insights").select("asset_key, checked_at, v:data->v, t:data->redo_tries").in_("asset_key", keys[i:i + 150]).execute().data or []
        out.update({r["asset_key"]: r.get("checked_at") for r in rows})
        old.update(r["asset_key"] for r in rows if r["asset_key"].startswith("Stock|") and (r.get("v") or 1) < DATA_VERSION)
        REDO_TRIES.update({r["asset_key"]: int(r.get("t") or 0) for r in rows})
    return out, old


REDO_TRIES: dict[str, int] = {}


def _age(stamp) -> float:
    try:
        return time.time() - datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except Exception:
        return 1e12


def _save(supabase, key: str, kind: str, data: dict, redo: bool = False) -> None:
    """Today's reading, then the rebuild, then the facts (with their DATA_VERSION) last (13 Dec 2026): if the rebuild
    fails, the stock still counts as old and is tried again, rather than being marked done."""
    now = datetime.now(timezone.utc)
    rd = {k: v for k, v in (data.get("readings") or {}).items() if v is not None}
    if rd:                                  # today's reading first: a failing redo can't stop the daily record
        supabase.table("insight_readings").upsert({"asset_key": key, "day": now.date().isoformat(), **rd,
                                                   "rebuilt": False},   # recorded today; the table stamps the time
                                                  on_conflict="asset_key,day").execute()
    if kind == "stock":
        _backfill(supabase, key, data, now.date(), redo)
    # A redo with the insider feed down would rebuild without insider buying for good: keep the stock old (tried
    # again on a later pass), up to 3 tries, counted in the saved facts.
    tries = REDO_TRIES.get(key, 0)
    if redo and kind == "stock" and data.get("insiders") is None and tries < 3:
        data["redo_tries"], data["v"] = tries + 1, DATA_VERSION - 1
    else:
        data["v"] = DATA_VERSION
    supabase.table("asset_insights").upsert({"asset_key": key, "kind": kind, "data": data, "checked_at": now.isoformat()},
                                            on_conflict="asset_key").execute()


BACKFILL_DAYS = 180


def filed_by(trade_day: str) -> str:
    """The day an insider's trade is safely public by (13 Dec 2026): the SEC's Form 4 deadline is 2 business days
    after the trade; one more business day of margin covers filings accepted late in the evening. US market holidays
    don't count (signal_library/market_hours.py). The feed gives the trade date, not the filing date."""
    from signal_library.market_hours import US_HOLIDAYS

    try:
        d = date.fromisoformat(trade_day[:10])
    except ValueError:
        return "9999-12-31"
    covered = {int(h[:4]) for h in US_HOLIDAYS}
    n, need = 0, 3 if d.year in covered else 4          # a year the holiday list doesn't cover: one more day
    while n < need:
        d += timedelta(days=1)
        if d.weekday() < 5 and d.isoformat() not in US_HOLIDAYS:
            n += 1
    return d.isoformat()


def backfill_rows(d: dict, today: date, days: int = BACKFILL_DAYS) -> list[dict]:
    """The readings rebuilt for past days from the history the feeds keep: analyst momentum (Yahoo keeps the firms'
    actions), insider buying (the filings) and earnings drift (reports and closes). The other readings depend on
    figures with no history (the current target, short interest), so they start from the first day recorded."""
    a = d.get("analysts") or {}
    out = []
    for back in range(days, 0, -1):
        day = today - timedelta(days=back)
        acts = [x for x in a.get("actions") or [] if str(x.get("date") or "") <= day.isoformat()]
        # 13 Dec 2026: only what was public by the end of `day`. An insider's buy counts from 3 business days after
        # the trade (the SEC's Form 4 deadline of 2, plus 1 of margin; the feed gives the trade date, not the filing date). A report counts
        # once the close that made its first-day move known is in (move_on); older saved data without it is left out.
        ins = [x for x in d.get("insiders") or [] if filed_by(str(x.get("date") or "")) <= day.isoformat()]
        reps = [x for x in d.get("earnings") or [] if x.get("move_on") and str(x["move_on"]) <= day.isoformat()]
        row = {"day": day.isoformat(), "analyst_momentum": analyst_momentum(acts, day) if a.get("actions") else None,
               "insider_buying": insider_buying(ins, day) if d.get("insiders") is not None else None,
               "earnings_drift": earnings_drift(reps, day) if reps else None, "rebuilt": True}
        if any(v is not None for k, v in row.items() if k not in ("day", "rebuilt")):
            out.append(row)
    return out


def recorded_days(rows: list[dict]) -> set[str]:
    """Days a rebuild must never overwrite (13 Dec 2026): every row not marked rebuilt. (Rows from before recording
    began on 6 Dec 2026 were marked rebuilt by sql/2027-01-28_insight_reading_times.sql.)"""
    return {str(r["day"])[:10] for r in rows if r.get("rebuilt") is not True}


def _backfill(supabase, key: str, data: dict, today: date, redo: bool = False) -> None:
    """Once per stock: when it has no readings yet, the rebuilt past days. With redo (the stock's facts were saved by
    an older version of this file), the rebuilt days in the window are replaced (earlier rebuilt days the new rules no
    longer produce are removed); a recorded day is never touched. A redo that fails raises, so the stock is tried
    again."""
    try:
        since = (today - timedelta(days=BACKFILL_DAYS)).isoformat()
        have = (supabase.table("insight_readings").select("day,rebuilt").eq("asset_key", key).gte("day", since)
                .lt("day", today.isoformat())       # today's reading (just saved) doesn't count: a rebuild never writes today
                .order("day", desc=True).limit(1000).execute().data or [])
        if have and not redo:
            return
        keep = recorded_days(have)
        rows = [{"asset_key": key, **r} for r in backfill_rows(data, today) if r["day"] not in keep]
        for i in range(0, len(rows), 200):
            supabase.table("insight_readings").upsert(rows[i:i + 200], on_conflict="asset_key,day", ignore_duplicates=not redo).execute()
        if redo:
            made = {r["day"] for r in rows}
            gone = [str(r["day"])[:10] for r in have if r.get("rebuilt") is True and str(r["day"])[:10] not in made]
            for i in range(0, len(gone), 200):
                (supabase.table("insight_readings").delete().eq("asset_key", key).eq("rebuilt", True)
                 .in_("day", gone[i:i + 200]).execute())
    except Exception as exc:
        if redo:
            raise
        print(f"Insights: a backfill skipped ({type(exc).__name__})")


def refresh_due(supabase, catalog) -> str:
    import requests

    from market_store import asset_market_key

    import cf_markets

    # analysts, directors and earnings are for shares: futures and currencies have none (24 Dec 2026)
    stocks = sorted({str(a).upper() for k, a in catalog if k == "Stock" and cf_markets.market_of(a) == "equity"})
    coins = sorted({str(a).lower() for k, a in catalog if k == "Crypto"})
    keys = [asset_market_key("Stock", s) for s in stocks] + [asset_market_key("Crypto", c) for c in coins] + ["market:crypto"]
    seen, stale = _checked(supabase, keys)
    done = {"stocks": 0, "coins": 0, "market": 0, "failed": 0}
    due = sorted((s for s in stocks if asset_market_key("Stock", s) in stale or _age(seen.get(asset_market_key("Stock", s))) >= STOCK_SECONDS),
                 key=lambda s: (asset_market_key("Stock", s) not in stale, -_age(seen.get(asset_market_key("Stock", s)))))[:STOCKS_PER_RUN]
    for s in due:
        try:
            d = stock(s)
            if d:
                _save(supabase, asset_market_key("Stock", s), "stock", d, redo=asset_market_key("Stock", s) in stale)
                done["stocks"] += 1
        except Exception as exc:
            done["failed"] += 1
            print(f"Insights: a stock skipped ({type(exc).__name__})")
    # Coins and the crypto sectors come from CoinGecko, which turns GitHub's shared servers away: the data service
    # does those (service/insight_coins.py).
    return f"{done['stocks']} stocks, {done['failed']} failed"
