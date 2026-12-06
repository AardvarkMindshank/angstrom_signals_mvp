"""💵 Ex-dividend alerts (6 Dec 2026, Angus: an option in Settings → Alerts, off by default). The day before a stock on
a member's watchlist or in their open positions goes ex-dividend, one alert: the dividend per share, roughly how much
the price usually opens lower by, and that a long position gets the dividend while a short pays it.

"The day before" is the US trading day before the ex-date (New York's calendar: Friday for a Monday ex-date). The
dividend facts come from asset_market.dividend (market_extras.py, from Yahoo). Each ex-date is alerted once per member
(asset_symbol "div:SYM:YYYY-MM-DD"). Facts, never advice. Prints counts only.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import i18n
from i18n import t

TYPE = "dividend"


def on(settings) -> bool:
    return isinstance(settings, dict) and settings.get("dividend_alerts") is True        # off unless switched on


def next_trading_day(d: date) -> date:
    d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def new_york_today(now: datetime) -> date:
    try:
        from zoneinfo import ZoneInfo
        return now.astimezone(ZoneInfo("America/New_York")).date()
    except Exception:
        return (now - timedelta(hours=5)).date()


def due(div: dict, today_ny: date) -> bool:
    """The stock goes ex-dividend on the next US trading day."""
    try:
        ex = date.fromisoformat(str((div or {}).get("next_ex") or "")[:10])
    except ValueError:
        return False
    return ex == next_trading_day(today_ny)


def message(sym: str, div: dict, price: float | None, today_ny: date) -> str:
    amount = div.get("last_amount")
    ex = date.fromisoformat(div["next_ex"][:10])
    when = t("tomorrow") if (ex - today_ny).days <= 1 else t("on {d}", d=ex.isoformat())
    if amount and price:
        share = amount / price * 100
        return t("{sym} goes ex-dividend {when}: about ${amt} a share (last paid), about {pct}% of the price. The price "
                 "usually opens lower by about that much; a long position gets the dividend, a short one pays it.",
                 sym=sym, when=when, amt=f"{amount:.2f}", pct=f"{share:.2f}")
    return t("{sym} goes ex-dividend {when}. The price usually opens lower by about the dividend; a long position gets "
             "the dividend, a short one pays it.", sym=sym, when=when)


def run(db, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    today_ny = new_york_today(now)
    users = db.table("user_preferences").select("user_id,settings,stock_watchlist").execute().data or []
    users = [u for u in users if on(u.get("settings"))]
    if not users:
        return "nobody has ex-dividend alerts on"
    held: dict[str, set] = {}
    try:
        for p in db.table("trade_open_positions").select("user_id,symbol,asset_class,copied").execute().data or []:
            if p.get("asset_class") in ("stocks", "etfs") and not p.get("copied") and p.get("symbol"):
                held.setdefault(str(p["user_id"]), set()).add(str(p["symbol"]).upper())
    except Exception:
        pass
    wanted = {}
    for u in users:
        uid = str(u["user_id"])
        syms = {str(x).upper() for x in (u.get("stock_watchlist") or {})} | held.get(uid, set())
        if syms:
            wanted[uid] = syms
    every = sorted(set().union(*wanted.values())) if wanted else []
    facts = {}
    for i in range(0, len(every), 100):
        rows = (db.table("asset_market").select("asset_id,dividend,closes").eq("kind", "Stock")
                .in_("asset_id", every[i:i + 100]).execute().data or [])
        for r in rows:
            div = r.get("dividend") if isinstance(r.get("dividend"), dict) else None
            if div and div.get("pays") and due(div, today_ny):
                closes = [x for x in (r.get("closes") or []) if isinstance(x, (int, float))] if isinstance(r.get("closes"), list) else []
                price = float(closes[-1]) if closes else None
                facts[str(r["asset_id"]).upper()] = (div, price)
    if not facts:
        return f"{len(users)} members with alerts on; no ex-dividend dates tomorrow"
    keys = [f"div:{s}:{d['next_ex'][:10]}" for s, (d, _p) in facts.items()]
    sent = {(str(r["user_id"]), r["asset_symbol"]) for r in
            (db.table("user_notifications").select("user_id,asset_symbol").eq("alert_type", TYPE).in_("asset_symbol", keys)
             .execute().data or [])}
    count = 0
    by_user = {str(u["user_id"]): u for u in users}
    for uid, syms in wanted.items():
        rows = []
        i18n.set_language(i18n.account_language(by_user[uid].get("settings") or {}))
        try:
            for s in sorted(syms & set(facts)):
                div, price = facts[s]
                key = f"div:{s}:{div['next_ex'][:10]}"
                if (uid, key) in sent:
                    continue
                rows.append({"user_id": uid, "alert_type": TYPE, "asset_name": s, "asset_symbol": key,
                             "message": message(s, div, price, today_ny)})
        finally:
            i18n.set_language(None)
        if rows:
            try:
                db.table("user_notifications").insert(rows).execute()
                count += len(rows)
            except Exception as exc:
                print(f"Ex-dividend alerts: one member skipped ({type(exc).__name__})")
    return f"{len(users)} members with alerts on; {len(facts)} stocks ex-dividend tomorrow; {count} alerts sent"
