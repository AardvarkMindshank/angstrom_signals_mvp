"""🎫 The trade ticket's data (docs/design/trade.md, mock-up approved by Angus 21 Dec 2026): everything the ticket needs
about one asset in one request, so the page can work out the plan as the member changes it. The plan's maths lives in
the page (web/src/lib/ticket.js, sharing the Pro chart Ladder's engine); the server re-checks every number before any
order (the executor, trade.md section 7). Nothing here places an order.

    context(db, uid, key) -> {asset, price, chart, ladder, readings, events, account, holding, platforms, settings}
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import i18n

# 🏦 What each platform can do, as the ticket needs it (trade.md section 6). Figures to be confirmed on each demo; the
# ticket shows them as the platform's rules, not as advice. fee_pct: each way, as a share of the amount traded.
PLATFORMS = {
    "etoro": {"name": "eToro", "kinds": {"crypto", "equity", "commodity", "forex"}, "can_short": True, "orders": "demo",
              "min_stop_pct": {"crypto": 10.0}, "fee_pct": {"crypto": 1.0},
              "note": "eToro's closest allowed safety exit on crypto is taken as 10% from each order's price, to be confirmed on the demo."},
    "binance": {"name": "Binance", "kinds": {"crypto"}, "can_short": False, "orders": None, "min_stop_pct": {},
                "fee_pct": {"crypto": 0.1}, "note": "Spot: no shorts, no leverage."},
    "coinbase": {"name": "Coinbase", "kinds": {"crypto"}, "can_short": False, "orders": None, "min_stop_pct": {},
                 "fee_pct": {"crypto": 0.6}, "note": "Spot: no shorts; stops are stop-limit only, so a gap can skip them."},
}
RISK = {"cautious": 0.5, "balanced": 1.0, "bold": 2.0}          # loss per trade, % of capital (trade.md section 5)
LIMITS = {"total_risk": 5.0, "cluster_risk": 3.0, "position_value": 20.0}
EVENT_DAYS = 14                                                # how far ahead the ticket looks for events


def _num(v):
    try:
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _kind(asset_type: str, aid: str) -> str:
    import cf_markets

    return "crypto" if asset_type == "Crypto" else (cf_markets.market_of(aid) or "equity")


def _weekly_atr(frame) -> float | None:
    """The usual weekly range (ATR 14 on weekly candles built from the daily ones), for long-term trades."""
    try:
        w = frame.resample("W").agg({"high": "max", "low": "min", "close": "last"}).dropna()
        prev = w["close"].shift()
        tr = (w["high"] - w["low"]).combine((w["high"] - prev).abs(), max).combine((w["low"] - prev).abs(), max).iloc[1:]
        return float(tr.tail(14).mean()) if len(tr) >= 8 else None
    except Exception:     # noqa: BLE001
        return None


def _events(asset_type: str, aid: str, kind: str, now: datetime) -> list[dict]:
    """Events inside the next two weeks that matter for this asset: the big US releases for everything, its own
    central banks (forex, and shares listed abroad), and a share's next earnings."""
    import macro_calendar
    import rocks

    out = []
    for e in macro_calendar.upcoming(now, days=EVENT_DAYS):
        if e.get("tier") in (2, "flag") and e["at"] >= now:
            out.append({"at": e["at"].isoformat(), "name": e["name"], "what": "macro", "major": False})  # shown; no halving
    try:
        for r in rocks.asset_rocks(aid, "crypto" if kind == "crypto" else "equity", now, ahead_days=EVENT_DAYS):
            if r.get("at"):
                out.append({"at": r["at"].isoformat(), "name": i18n.t("{bank} rate decision", bank=r["name"]),
                            "what": "bank", "major": True})
    except Exception:     # noqa: BLE001
        pass
    if kind == "equity":
        try:
            box = rocks.earnings_box(aid, now)
            nxt = (box or {}).get("next") or {}
            if nxt.get("date"):
                out.append({"at": str(nxt["date"]), "name": i18n.t("Earnings report"), "what": "earnings", "major": True})
        except Exception:     # noqa: BLE001
            pass
    return sorted(out, key=lambda e: e["at"])


def _account(db, uid: str, key: str) -> dict:
    """The member's money and open risk across every connected platform (as at each platform's last sync), the
    holding in this asset if any, and each platform's free cash. Counts only; nothing printed."""
    from service.signals import market_of_key

    cols = ("asset_key,name,symbol,direction,entry_price,current_price,units,invested_usd,value_usd,pnl_usd,leverage,"
            "stop_loss,platform,opened_at,position_id,connection_id")
    try:
        opened = db.table("trade_open_positions").select(cols).eq("user_id", uid).execute().data or []
        conns = db.table("trade_connections").select("id,platform,label,cash_usd,portfolio_at").eq("user_id", uid).execute().data or []
    except Exception:     # noqa: BLE001
        opened, conns = [], []
    value = sum(_num(p.get("value_usd")) or 0 for p in opened)
    cash = sum(_num(c.get("cash_usd")) or 0 for c in conns)
    risk = {"total": 0.0, "crypto": 0.0, "no_stop": 0}
    for p in opened:
        cur, stop = _num(p.get("current_price")), _num(p.get("stop_loss"))
        size = (_num(p.get("units")) or 0) * (cur or 0) or (_num(p.get("invested_usd")) or 0) * (_num(p.get("leverage")) or 1)
        if not (cur and stop):
            risk["no_stop"] += 1
            loss = size                                   # a position without a stop counts at full size
        else:
            loss = max(0.0, size * ((cur - stop) / cur if p.get("direction") != "short" else (stop - cur) / cur))
        risk["total"] += loss
        if market_of_key(p.get("asset_key")) == "crypto":
            risk["crypto"] += loss
    holding = [{"direction": p.get("direction"), "entry": _num(p.get("entry_price")), "units": _num(p.get("units")),
                "value": _num(p.get("value_usd")), "invested": _num(p.get("invested_usd")), "pnl": _num(p.get("pnl_usd")),
                "stop": _num(p.get("stop_loss")), "leverage": _num(p.get("leverage")), "platform": p.get("platform"),
                "opened_at": p.get("opened_at"), "position_id": p.get("position_id"), "name": p.get("name"), "symbol": p.get("symbol")}
               for p in opened if p.get("asset_key") == key]
    by_platform = {}
    for c in conns:
        b = by_platform.setdefault(c.get("platform"), {"cash": 0.0, "at": None})
        b["cash"] += _num(c.get("cash_usd")) or 0
        b["at"] = max(filter(None, [b["at"], c.get("portfolio_at")]), default=None)
    return {"capital": round(value + cash, 2), "cash": round(cash, 2), "invested": round(value, 2),
            "risk_usd": {k: round(v, 2) if isinstance(v, float) else v for k, v in risk.items()},
            "holding": holding, "platforms": by_platform,
            "at": max((c["portfolio_at"] for c in conns if c.get("portfolio_at")), default=None)}


def _names(db, asset_type: str, aid: str, account: dict) -> tuple[str, str]:
    """(name, symbol) as the rest of the app shows them: the commodity and forex list's own names, else the
    universe tables, else the member's own holding, else the id."""
    import cf_markets

    cf = cf_markets.assets().get(str(aid).upper()) if asset_type == "Stock" else None
    if cf:
        return cf["name"], cf["symbol"]
    try:
        if asset_type == "Crypto":
            r = (db.table("crypto_universe").select("name, symbol").eq("coin_id", aid).limit(1).execute().data or [None])[0]
        else:
            r = (db.table("equity_universe").select("name, ticker").eq("ticker", str(aid).upper()).limit(1).execute().data or [None])[0]
    except Exception:                  # noqa: BLE001
        r = None
    if r and r.get("name"):
        return r["name"], str(r.get("symbol") or r.get("ticker") or aid).upper()
    held = (account.get("holding") or [{}])[0]
    return held.get("name") or str(aid), str(held.get("symbol") or aid).upper()


def context(db, uid: str, key: str, lang: str = "en", demo: bool = False) -> dict:
    import market_store as ms
    from service import pro_chart as pro

    kind_word, _, aid = key.partition("|")
    asset_type = "Crypto" if kind_word == "Crypto" else "Stock"
    kind = _kind(asset_type, aid)
    with i18n.using(lang):
        ladder = pro.ladder(db, asset_type, aid, "1D", "3M")
        if not ladder.get("ok"):
            return {"ok": False, "why": i18n.t("MarketNavi doesn't have enough prices for this asset to plan a trade.")}
        daily = pro.candles_with_indicators(db, asset_type, aid, "1D", "1Y")
        frame = daily.get("frame")
        tail = frame.tail(90) if frame is not None else None
        chart = {"t": [str(i)[:10] for i in tail.index], "c": [round(float(x), 8) for x in tail["close"]],
                 "h": [round(float(x), 8) for x in tail["high"]], "l": [round(float(x), 8) for x in tail["low"]]} if tail is not None else None
        row = (ms.load_shared_market(db, [key]) or {}).get(key) or {}
        fields = ((row.get("readings") or {}).get("fields") or {}) if isinstance(row.get("readings"), dict) else {}
        now = datetime.now(timezone.utc)
        account = _account(db, uid, key)
        try:
            prefs = (db.table("user_preferences").select("settings").eq("user_id", uid).limit(1).execute().data or [{}])[0]
            settings = prefs.get("settings") or {}
        except Exception:     # noqa: BLE001
            settings = {}
        platforms = []
        for code, p in PLATFORMS.items():
            if kind not in p["kinds"]:
                continue
            platforms.append({"code": code, "name": p["name"], "connected": code in account["platforms"],
                              "can_short": p["can_short"], "orders": p["orders"], "min_stop_pct": p["min_stop_pct"].get(kind, 0.0),
                              "fee_pct": p["fee_pct"].get(kind, 0.0), "fees_known": kind in p["fee_pct"], "note": i18n.t(p["note"]) if p["min_stop_pct"].get(kind) or code != "etoro" else "",
                              "cash": (account["platforms"].get(code) or {}).get("cash")})
        name, symbol = _names(db, asset_type, aid, account)
        # 🧪 The eToro demo account, for a sign-in that passed two-step: its own money, risk, positions and orders
        # (etoro_demo.ticket_state), so the ticket can be tried end to end with demo money (21 Dec 2026).
        demo_state = None
        if demo:
            from service import etoro_demo

            try:
                demo_state = etoro_demo.ticket_state(uid, symbol, kind)
            except etoro_demo.LabError as exc:
                demo_state = None if str(exc).startswith("no_key") else {"connected": False, "why": str(exc).split("|")[0]}
            except Exception:     # noqa: BLE001
                demo_state = {"connected": False, "why": "unreachable"}
        if demo_state is not None:
            e = PLATFORMS["etoro"]
            platforms.insert(0, {"code": "etoro_demo", "name": i18n.t("eToro demo"), "connected": bool(demo_state.get("connected")),
                                 "can_short": True, "orders": "send" if demo_state.get("instrument") else None,
                                 "min_stop_pct": e["min_stop_pct"].get(kind, 0.0), "fee_pct": e["fee_pct"].get(kind, 0.0),
                                 "fees_known": kind in e["fee_pct"],
                                 "note": i18n.t("Demo money: orders really go to your eToro demo account.") if demo_state.get("instrument")
                                 else i18n.t("This asset wasn't found on eToro, so it can't be sent to the demo.") if demo_state.get("connected")
                                 else i18n.t("The demo account couldn't be reached: check its key in Admin › eToro demo lab."),
                                 "cash": demo_state.get("cash")})
        cap = _num(settings.get("trade_capital"))
        pick = (settings.get("trade_platforms") or {}).get(kind) if isinstance(settings.get("trade_platforms"), dict) else None
        return {"ok": True, "key": key, "kind": kind, "symbol": symbol, "name": name, "logo": row.get("logo_url") or "",
                "price": ladder["price"], "price_at": row.get("prices_updated_at"),
                "atr": ladder["atr"], "atr_week": _weekly_atr(frame) if frame is not None else None,
                "regime": ladder.get("regime"), "regime_words": ladder.get("regime_words"), "swings": ladder.get("swings"),
                "styles": ladder.get("styles"), "stop_beyond": ladder.get("stop_beyond"), "fib_sets": ladder.get("fib_sets"),
                "fib_stop_beyond": ladder.get("fib_stop_beyond"), "chart": chart,
                "readings": {k: _num(fields.get(k)) for k in ("trend", "stretch", "flow", "atr_pct", "change_1d")},
                "events": _events(asset_type, aid, kind, now), "account": account, "platforms": platforms, "demo": demo_state,
                "risk_levels": RISK, "limits": LIMITS,
                "settings": {"risk": settings.get("trade_risk") if settings.get("trade_risk") in RISK else "balanced",
                             "capital": cap if cap and cap > 0 else None,
                             "platform": pick if pick in PLATFORMS else None}}


def _kind_of(key: str) -> str:
    kind_word, _, aid = key.partition("|")
    return _kind("Crypto" if kind_word == "Crypto" else "Stock", aid)


def send_demo(db, uid: str, key: str, plan: dict) -> dict:
    """🧪 Send a ticket's plan to the member's eToro demo account (etoro_demo.send_plan checks every number again,
    against today's price from the same ladder engine the ticket used)."""
    from service import etoro_demo
    from service import pro_chart as pro

    kind_word, _, aid = key.partition("|")
    asset_type = "Crypto" if kind_word == "Crypto" else "Stock"
    ladder = pro.ladder(db, asset_type, aid, "1D", "3M")
    if not ladder.get("ok"):
        raise etoro_demo.LabError("no_price", 503)
    _, symbol = _names(db, asset_type, aid, {})
    return etoro_demo.send_plan(uid, plan, float(ladder["price"]), symbol, _kind_of(key))


def move_demo(db, uid: str, key: str, position_id: int, stop: float) -> dict:
    from service import etoro_demo

    kind_word, _, aid = key.partition("|")
    _, symbol = _names(db, "Crypto" if kind_word == "Crypto" else "Stock", aid, {})
    return etoro_demo.move_closer(uid, position_id, stop, symbol, _kind_of(key))
