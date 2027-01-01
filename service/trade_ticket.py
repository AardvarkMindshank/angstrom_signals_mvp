"""🎫 The trade ticket's data (docs/design/trade.md, mock-up approved by Angus 21 Dec 2026): everything the ticket needs
about one asset in one request, so the page can work out the plan as the member changes it. The plan's maths lives in
the page (web/src/lib/ticket.js, sharing the Pro chart Ladder's engine); the server re-checks every number before any
order (the executor, trade.md section 7). Nothing here places an order.

    context(db, uid, key) -> {asset, price, chart, ladder, readings, events, account, holding, platforms, settings}
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import pandas as pd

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


def _events(asset_type: str, aid: str, kind: str, now: datetime) -> tuple[list[dict], bool]:
    """(events, whether all could be read). The big US releases and the asset's own central banks for the next two weeks, and a share's next
    earnings report whenever it is (the ticket keeps those inside the trade's holding time). when: "about" an estimated date, "any_day" overdue."""
    import macro_calendar
    import rocks

    out, read = [], True
    for e in macro_calendar.upcoming(now, days=EVENT_DAYS):
        if e.get("tier") in (2, "flag") and e["at"] >= now:
            out.append({"at": e["at"].isoformat(), "name": e["name"], "what": "macro", "major": False})  # shown; no halving
    try:
        for r in rocks.asset_rocks(aid, "crypto" if kind == "crypto" else "equity", now, ahead_days=EVENT_DAYS):
            if r.get("at"):
                out.append({"at": r["at"].isoformat(), "name": i18n.t("{bank} rate decision", bank=r["name"]),
                            "what": "bank", "major": True})
    except Exception as exc:     # noqa: BLE001
        read = False
        print(f"ticket: rate decisions not read ({type(exc).__name__})", flush=True)
    if kind == "equity":
        try:
            box = rocks.earnings_box(aid, now) or {}
            if box.get("report_date"):
                late = bool(box.get("overdue"))
                out.append({"at": now.isoformat() if late else box["at"], "name": i18n.t("Earnings report"), "what": "earnings", "major": True,
                            "when": "any_day" if late else "about" if box.get("estimated") else None})
        except Exception as exc:     # noqa: BLE001
            read = False
            print(f"ticket: earnings date not read ({type(exc).__name__})", flush=True)
    return sorted(out, key=lambda e: e["at"]), read


def risk_now(db, uid: str, opened: list[dict], money: float) -> dict:
    """What is lost from today's prices if every safety exit is hit: the figure the 5% limit is about, the same here and on George's page
    (position_runner.at_risk). HODLs, exits a platform doesn't give us and copied trades are named apart, outside it (agreed 29 Dec 2026)."""
    import position_runner
    from service import george
    from service.signals import market_of_key

    try:
        styles, chosen = george._styles(db, uid), george._chosen(db, uid)
    except Exception:     # noqa: BLE001  without the styles everything counts as a trade
        styles, chosen = {}, {}
    out = {"total": 0.0, "crypto": 0.0, "no_stop": 0, "held": 0.0, "unread": 0.0}
    for h in george.holdings(opened, styles, money, chosen):
        r = position_runner.at_risk(h, None, money)
        if r["line"] != "exits":
            out[r["line"]] += r["now"]
            continue
        out["total"] += r["now"]
        out["no_stop"] += h["no_stop"] or 0
        if h["key"] and market_of_key(h["key"]) == "crypto":
            out["crypto"] += r["now"]
    return out


def _account(db, uid: str, key: str) -> dict:
    """The member's money and open risk across every connected platform (as at each platform's last sync), the
    holding in this asset if any, and each platform's free cash. Counts only; nothing printed."""
    cols = ("asset_key,name,symbol,direction,entry_price,current_price,units,invested_usd,value_usd,pnl_usd,leverage,"
            "stop_loss,take_profit,platform,opened_at,position_id,connection_id,copied")
    try:
        try:
            opened = db.table("trade_open_positions").select(cols).eq("user_id", uid).execute().data or []
        except Exception:     # noqa: BLE001  before the take-profit SQL has run
            opened = db.table("trade_open_positions").select(cols.replace("take_profit,", "")).eq("user_id", uid).execute().data or []
        conns = db.table("trade_connections").select("id,platform,label,cash_usd,portfolio_at").eq("user_id", uid).execute().data or []
    except Exception as exc:     # noqa: BLE001  never taken for "no platform connected": no size is worked out on a guess
        print(f"ticket: the account could not be read ({type(exc).__name__})", flush=True)
        return {"unread": True, "capital": None, "cash": None, "invested": None, "risk_usd": {}, "holding": [], "platforms": {}, "at": None}
    value = sum(_num(p.get("value_usd")) or 0 for p in opened)
    cash = sum(_num(c.get("cash_usd")) or 0 for c in conns)
    risk = risk_now(db, uid, opened, value + cash)
    holding = [{"direction": p.get("direction"), "entry": _num(p.get("entry_price")), "units": _num(p.get("units")),
                "value": _num(p.get("value_usd")), "invested": _num(p.get("invested_usd")), "pnl": _num(p.get("pnl_usd")),
                "stop": _num(p.get("stop_loss")), "target": _num(p.get("take_profit")), "leverage": _num(p.get("leverage")), "platform": p.get("platform"),
                "opened_at": p.get("opened_at"), "position_id": p.get("position_id"), "name": p.get("name"), "symbol": p.get("symbol")}
               for p in opened if p.get("asset_key") == key]
    by_platform = {}
    for c in conns:
        b = by_platform.setdefault(c.get("platform"), {"cash": 0.0, "at": None, "connection": c.get("id")})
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
    from service import george_settings
    from service import pro_chart as pro

    kind_word, _, aid = key.partition("|")
    asset_type = "Crypto" if kind_word == "Crypto" else "Stock"
    import time

    kind = _kind(asset_type, aid)
    took, t0 = {}, time.time()          # how long each part took, in ms: returned and logged (times only)

    def lap(name):
        nonlocal t0
        took[name] = round((time.time() - t0) * 1000)
        t0 = time.time()
    with i18n.using(lang):
        ladder = pro.ladder(db, asset_type, aid, "1D", "3M")
        lap("ladder")
        if not ladder.get("ok"):
            return {"ok": False, "why": i18n.t("MarketNavi doesn't have enough prices for this asset to plan a trade.")}
        daily = pro.candles_with_indicators(db, asset_type, aid, "1D", "1Y")
        frame = daily.get("frame")
        tail = frame.tail(100) if frame is not None else None     # 3 calendar months plus a few days, every market
        chart = {"t": [str(i)[:10] for i in tail.index], "c": [round(float(x), 8) for x in tail["close"]],
                 "h": [round(float(x), 8) for x in tail["high"]], "l": [round(float(x), 8) for x in tail["low"]]} if tail is not None else None
        row = (ms.load_shared_market(db, [key]) or {}).get(key) or {}
        fields = ((row.get("readings") or {}).get("fields") or {}) if isinstance(row.get("readings"), dict) else {}
        now = datetime.now(timezone.utc)
        lap("chart")
        account = _account(db, uid, key)
        lap("account")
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
                              "cash": (account["platforms"].get(code) or {}).get("cash"),
                              "connection": (account["platforms"].get(code) or {}).get("connection")})
        name, symbol = _names(db, asset_type, aid, account)
        # 🧪 The eToro demo account, for a sign-in that passed two-step: its own money, risk, positions and orders
        # (etoro_demo.ticket_state), so the ticket can be tried end to end with demo money (21 Dec 2026).
        lap("names")
        demo_state = None
        if demo:
            from service import etoro_demo

            try:
                demo_state = etoro_demo.ticket_state(uid, symbol, kind)
            except etoro_demo.LabError as exc:
                demo_state = None if str(exc).startswith("no_key") else {"connected": False, "why": str(exc).split("|")[0]}
            except Exception:     # noqa: BLE001
                demo_state = {"connected": False, "why": "unreachable"}
        if demo_state and demo_state.get("connected"):
            try:                  # 🎫 this asset's open ticket plans (sql/2027-02-08), for snooze and trailing in Manage
                rows = db.table("trade_ticket_plans").select("id,style,side,created_at,snooze_until,tp1_at,trail,plan,links") \
                    .eq("user_id", uid).eq("asset_key", key).eq("account", "demo").eq("status", "open") \
                    .order("created_at", desc=True).limit(10).execute().data or []
                demo_state = {**demo_state, "plans": [
                    {"id": r["id"], "style": r["style"], "side": r["side"], "created_at": r["created_at"],
                     "snooze_until": r.get("snooze_until"), "tp1_at": r.get("tp1_at"),
                     "tp1": (r.get("plan") or {}).get("tp1"), "avg": (r.get("plan") or {}).get("avg"),
                     "trail": (r.get("trail") or {}).get("level"),
                     "orders": (r.get("plan") or {}).get("orders") or [],
                     "order_ids": [str(o) for o in (r.get("links") or {}).get("orders") or []],
                     "positions": [str(q) for q in (r.get("links") or {}).get("positions") or []],
                     # trailed by MarketNavi: sent since the setting exists, not Bareboat, not paused by a hand move
                     "auto": (r.get("plan") or {}).get("split") in ("third", "all", "none") and not (r.get("trail") or {}).get("paused")} for r in rows]}
            except Exception:     # noqa: BLE001
                pass
        lap("demo")
        # 🎫 Held positions on the chart (Angus, 21 Dec 2026): the price since the first open position (real or demo),
        # as on a trade's page in the Trade log
        held_chart = None
        opened = [str(h.get("opened_at"))[:10] for h in (account.get("holding") or []) + ((demo_state or {}).get("holding") or [])
                  if h.get("opened_at")]
        if opened:
            first = min(opened)
            try:
                since = pd.Timestamp(first, tz="UTC") - pd.Timedelta(days=5)
                src = frame
                if src is None or src.index[0] > since:
                    longer = pro.candles_with_indicators(db, asset_type, aid, "1D", "All")
                    src = longer.get("frame") if not longer.get("error") else src
                if src is not None:
                    part = src[src.index >= since]
                    held_chart = {"t": [str(i)[:10] for i in part.index], "c": [round(float(x), 8) for x in part["close"]], "first": first}
            except Exception:     # noqa: BLE001
                held_chart = None
        lap("held")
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
        events, events_read = _events(asset_type, aid, kind, now)
        lap("events")
        print(f"ticket context: {took}", flush=True)
        cap = _num(settings.get("trade_capital"))
        mine = george_settings.clean(settings.get("george"))            # the limits follow George's settings; the demo's order service keeps its own
        most, per = george_settings.limits(mine), mine["numbers"]["per"]
        pick = (settings.get("trade_platforms") or {}).get(kind) if isinstance(settings.get("trade_platforms"), dict) else None
        return {"ok": True, "key": key, "kind": kind, "symbol": symbol, "name": name, "logo": row.get("logo_url") or "",
                "price": ladder["price"], "price_at": row.get("prices_updated_at"),
                "atr": ladder["atr"], "atr_week": _weekly_atr(frame) if frame is not None else None,
                "regime": ladder.get("regime"), "regime_words": ladder.get("regime_words"), "swings": ladder.get("swings"), "exit_swings": ladder.get("exit_swings"),
                "styles": ladder.get("styles"), "stop_beyond": ladder.get("stop_beyond"), "fib_sets": ladder.get("fib_sets"),
                "fib_stop_beyond": ladder.get("fib_stop_beyond"), "chart": chart, "held_chart": held_chart,
                "readings": {k: _num(fields.get(k)) for k in ("trend", "stretch", "flow", "atr_pct", "change_1d")},
                "events": events, "events_read": events_read, "timings": took, "account": account, "platforms": platforms, "demo": demo_state,
                "risk_levels": {**RISK, **({} if per in RISK.values() else {"custom": per})},
                "limits": {**LIMITS, "total_risk": most["total_risk"], "cluster_risk": most["crypto_risk"]}, "demo_limits": LIMITS,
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
    got = etoro_demo.send_plan(uid, plan, float(ladder["price"]), symbol, _kind_of(key))
    try:
        got["plan_id"] = save_plan(etoro_demo._db(), uid, key, symbol, plan, got)
    except Exception as exc:          # the orders went; a missing record must not hide that from the member
        print(f"ticket plan: not saved ({type(exc).__name__})", flush=True)
        got["plan_id"] = None
    return got


NOTE_KEYS = ("style", "risk", "place", "regime", "readings", "events", "total", "loss", "avg", "tp1",
             "rr", "break_even", "stop_why", "atr", "mode", "market", "smaller", "george", "exits", "half", "rate")      # mode: "bareboat" (typed by the member) or "flotilla"


def _note(raw) -> dict:
    """What the ticket showed when the plan was sent, as the page described it: kept for the Journal to show, never
    used for an order (the orders themselves are the server-checked ones). Small and plain only."""
    import json

    if not isinstance(raw, dict):
        return {}
    out = {k: raw[k] for k in NOTE_KEYS if k in raw and isinstance(raw[k], (str, int, float, bool, list, dict, type(None)))}
    if out.get("mode") not in ("bareboat", "flotilla"):
        out.pop("mode", None)                              # only the two known modes are kept
    try:
        if len(json.dumps(out, default=str)) <= 6000:
            return out
    except (ValueError, RecursionError):
        pass
    small = {k: out[k] for k in ("style", "risk", "total", "loss", "avg", "tp1")       # too big: the plain numbers only
             if isinstance(out.get(k), (int, float)) or (isinstance(out.get(k), str) and len(out[k]) <= 20)}
    return small


KINDS = ("trend", "dip", "swing", "hold", "hedge", "punt")
OUT_STEPS = (1, 2, 3, 5, 7, 10, 14, 21, 30, 45, 60, 90)     # web/src/lib/plans.js OUT_STEPS; empty = no limit


def purpose(raw) -> dict:
    """The Journal's questions as answered in the ticket (what it's for, how sure, out by, why): checked and small.
    Empty when nothing was picked."""
    raw = raw if isinstance(raw, dict) else {}
    kind = raw.get("kind") if raw.get("kind") in KINDS else None
    if not kind:
        return {}
    sure = raw.get("sure")
    out = raw.get("out_days")
    whole = lambda v: isinstance(v, int) and not isinstance(v, bool)
    return {"kind": kind, "sure": sure if whole(sure) and 1 <= sure <= 5 else None,
            "out_days": out if whole(out) and out in OUT_STEPS else None,
            "why": str(raw.get("why") or "")[:1000], "suggested": raw.get("suggested") if raw.get("suggested") in KINDS else None}


def prepare_plan(db, uid: str, key: str, symbol: str, platform: str, plan: dict, connection_id: str | None = None) -> int:
    """🎫 A real account's plan, saved from the ticket's Review (real accounts can't send from the ticket yet): the
    member places the orders on the platform, and the Trade log's sync links the new position to it
    (tradelog_sync.link_prepared). Written once, like a sent plan."""
    q = db.table("trade_connections").select("id,platform").eq("user_id", uid).eq("platform", platform)
    if connection_id:
        q = q.eq("id", connection_id)
    conns = q.limit(5).execute().data or []                # the member's own connection (their client, row-level security)
    if not conns:
        raise ValueError("no_connection")
    orders = [{"price": float(o["price"]), "amount": round(float(o["amount"]), 2), "stop": float(o["stop"]),
               "target": float(o["target"]) if o.get("target") else None} for o in plan.get("orders") or []][:5]
    if not orders or any(o["price"] <= 0 or o["amount"] <= 0 or o["stop"] <= 0 for o in orders):
        raise ValueError("bad_orders")
    total = sum(o["amount"] for o in orders)
    avg = total / sum(o["amount"] / o["price"] for o in orders)
    note = _note(plan.get("note"))
    style = "long" if note.get("style") == "long" else "swing"
    record = {"side": plan.get("side"), "orders": orders, "rids": [], "avg": avg, "total": round(total, 2),
              "tp1": next((o["target"] for o in orders if o.get("target")), None), "page": note,
              "purpose": purpose((plan.get("note") or {}).get("purpose"))}
    from service import etoro_demo                      # members only read plans: the service writes them (as save_plan)

    same = etoro_demo._db().table("trade_ticket_plans").select("id,plan").eq("user_id", uid).eq("asset_key", key) \
        .eq("connection_id", conns[0]["id"]).eq("status", "prepared").limit(20).execute().data or []
    for r in same:                                       # the same plan saved again: the one already waiting
        if (r.get("plan") or {}).get("orders") == orders and (r.get("plan") or {}).get("side") == plan.get("side"):
            return r["id"]

    row = etoro_demo._db().table("trade_ticket_plans").insert({
        "user_id": uid, "account": "real", "platform": platform[:20], "connection_id": conns[0]["id"], "asset_key": key,
        "symbol": symbol[:40], "side": plan.get("side"), "style": style, "plan": record, "links": {"orders": [], "positions": []},
        "status": "prepared"}).execute().data or []
    return row[0]["id"] if row else 0


def save_plan(db, uid: str, key: str, symbol: str, plan: dict, got: dict) -> int | None:
    """🎫 The ticket's write-once plan record (sql/2027-02-08_ticket_plans.sql), when at least one order went. A second
    press for the same plan (the same request IDs) adds the new eToro order IDs to the same record."""
    legs = [l for o in got.get("orders") or [] for l in o.get("legs") or []]
    if not any(l.get("ok") for l in legs):
        return None
    rids = [o["rid"] for o in got.get("sent") or []]
    oids = sorted({int(l["order_id"]) for l in legs if l.get("order_id")})
    found = (db.table("trade_ticket_plans").select("id,links").eq("user_id", uid).eq("asset_key", key)
             .contains("plan", {"rids": rids}).limit(1).execute().data or []) if rids else []
    if found:
        links = found[0].get("links") or {}
        links["orders"] = sorted(set(links.get("orders") or []) | set(oids))
        db.table("trade_ticket_plans").update({"links": links}).eq("id", found[0]["id"]).execute()
        return found[0]["id"]
    sent = got.get("sent") or []
    total = sum(o["amount"] for o in sent)
    avg = total / sum(o["amount"] / o["price"] for o in sent) if sent else None
    note = _note(plan.get("note"))
    style = "long" if note.get("style") == "long" else "swing"
    tp1 = next((o["target"] for o in sent if o.get("target")), None)
    record = {"side": plan.get("side"), "orders": sent, "rids": rids, "avg": avg, "total": round(total, 2), "tp1": tp1,
              "live": got.get("live"), "page": note, "purpose": purpose((plan.get("note") or {}).get("purpose")),
              "split": plan.get("split") if plan.get("split") in ("third", "all", "none") and not plan.get("whole") else ("whole" if plan.get("whole") else "third")}
    row = db.table("trade_ticket_plans").insert({
        "user_id": uid, "account": "demo", "platform": "etoro", "asset_key": key, "symbol": symbol[:40],
        "instrument_id": (got.get("instrument") or {}).get("id"), "side": plan.get("side"), "style": style,
        "plan": record, "links": {"orders": oids, "positions": []}}).execute().data or []
    return row[0]["id"] if row else None


def move_demo(db, uid: str, key: str, position_id: int, stop: float) -> dict:
    from service import etoro_demo

    kind_word, _, aid = key.partition("|")
    _, symbol = _names(db, "Crypto" if kind_word == "Crypto" else "Stock", aid, {})
    return etoro_demo.move_closer(uid, position_id, stop, symbol, _kind_of(key))


def target_demo(db, uid: str, key: str, position_id: int, target: float | None) -> dict:
    from service import etoro_demo

    kind_word, _, aid = key.partition("|")
    _, symbol = _names(db, "Crypto" if kind_word == "Crypto" else "Stock", aid, {})
    return etoro_demo.set_target(uid, position_id, target, symbol, _kind_of(key))


SNOOZE_DAYS = {"swing": (1, 3), "long": (7, 14)}


def snooze_demo(db, uid: str, plan_id: int, days: int) -> dict:
    """🎫 Leave a plan's waiting orders in place and hear about them again later (Angus, 21 Dec 2026): swing 1 or 3
    days, long-term 1 or 2 weeks. A safety exit hit or take profit 1 is still told straight away."""
    rows = db.table("trade_ticket_plans").select("id,style").eq("id", int(plan_id)).eq("user_id", uid).limit(1).execute().data or []
    if not rows:
        raise ValueError("no_plan")
    if int(days) not in SNOOZE_DAYS[rows[0]["style"]]:
        raise ValueError("bad_days")
    until = (datetime.now(timezone.utc) + timedelta(days=int(days))).isoformat()
    db.table("trade_ticket_plans").update({"snooze_until": until}).eq("id", int(plan_id)).eq("user_id", uid).execute()
    return {"snooze_until": until}
