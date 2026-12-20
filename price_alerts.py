"""🔔 Price alerts: checked on each price pass of the alert worker (run_alerts.py), Angus 19-20 Dec 2026, trader-checked.

A member's alert (sql/2027-02-05_price_alerts.sql) is either a level ("rises to" or "falls to", worked out from the
price when it was set) or a big move ("moves more than X% today"). Each check reads the asset's latest daily candle:
its high and low only ever grow through the day, so a new high or low since the last check is exactly what happened
in between, and a quick spike between two passes still counts. When a new day's candle starts, everything in it
happened since the last check; a share that opens past the level says "opened above", not "reached".

Once an alert fires: off, or (repeat) waits until the price has moved back by half a usual daily range so small
wiggles across the level don't repeat it. A big-move alert fires at most once a day. It's MarketNavi's price, not
the platform's; it isn't instant and isn't protection: the stop on the platform protects the money.

The message goes into user_notifications (alert_type 'price'): the app's Alerts list, the member's devices (push)
and the digest, like every other alert. Prices only of assets the app already prices: the worker adds each active
alert's asset to its price list.
"""
from __future__ import annotations

from datetime import datetime, timezone

REARM_RANGES = 0.5          # a repeating alert re-arms after the price moves back by half a usual daily range
ATR_DAYS = 14


def price_text(v: float | None) -> str:
    if v is None:
        return "?"
    v = float(v)
    return f"${v:,.0f}" if v >= 1000 else f"${v:,.2f}" if v >= 1 else f"${v:,.4f}".rstrip("0").rstrip(".")


def _bar(frame) -> dict | None:
    """The latest daily candle and what the check needs from the ones before it."""
    if frame is None or len(frame) < 2:
        return None
    last, prev = frame.iloc[-1], frame.iloc[-2]
    try:
        tail = frame.tail(ATR_DAYS + 1)
        high, low, close = tail["high"], tail["low"], tail["close"]
        tr = (high - low).combine((high - close.shift()).abs(), max).combine((low - close.shift()).abs(), max).iloc[1:]
        atr = float(tr.mean()) if len(tr) else None
    except Exception:            # noqa: BLE001
        atr = None
    return {"day": str(frame.index[-1])[:10], "open": float(last["open"]), "high": float(last["high"]),
            "low": float(last["low"]), "close": float(last["close"]), "prev_close": float(prev["close"]), "atr": atr}


def evaluate(alert: dict, bar: dict, shares: bool) -> tuple[dict, str | None]:
    """(the fields to save on the alert, the message if it fires now, else None). No side effects: easy to test."""
    upd: dict = {"bar_day": bar["day"], "bar_high": bar["high"], "bar_low": bar["low"]}
    new_day = alert.get("bar_day") != bar["day"]
    first = alert.get("bar_day") is None                   # just set (or just changed): start from now, never the past
    if alert["kind"] == "move":
        pct = (bar["close"] / bar["prev_close"] - 1) * 100 if bar["prev_close"] else 0.0
        fired_today = str(alert.get("last_fired_at") or "")[:10] == bar["day"]
        if abs(pct) >= float(alert["move_pct"]) and not fired_today:
            word = "up" if pct > 0 else "down"
            return upd, f"{alert['symbol']} is {word} {abs(pct):.1f}% today, now {price_text(bar['close'])} (your alert: a move of more than {float(alert['move_pct']):g}%)."
        return upd, None
    level, up = float(alert["level"]), alert["direction"] == "up"
    if not alert.get("armed", True):                       # repeating: wait until it has moved back far enough
        back = REARM_RANGES * (bar["atr"] or level * 0.01)
        if (up and bar["close"] <= level - back) or (not up and bar["close"] >= level + back):
            upd["armed"] = True
        return upd, None
    if first:
        hit = bar["close"] >= level if up else bar["close"] <= level
        how = "is at"
    elif new_day:                                          # the whole new candle happened since the last check
        hit = bar["high"] >= level if up else bar["low"] <= level
        opened = bar["open"] >= level if up else bar["open"] <= level
        how = ("opened above" if up else "opened below") if shares and opened else ("reached" if up else "fell to")
    else:                                                  # only what is new since the last check counts
        hit = (bar["high"] > float(alert["bar_high"]) and bar["high"] >= level) if up else \
              (bar["low"] < float(alert["bar_low"]) and bar["low"] <= level)
        how = "reached" if up else "fell to"
    if not hit:
        return upd, None
    if how in ("opened above", "opened below"):
        text = f"{alert['symbol']} {how} {price_text(level)}: it opened at {price_text(bar['open'])}."
    else:
        text = f"{alert['symbol']} {how} {price_text(level)} (now {price_text(bar['close'])})."
    if alert.get("note"):
        text += f" Your note: {alert['note']}"
    upd["armed"] = False
    if not alert.get("repeat"):
        upd["active"] = False
    return upd, text


def load_active(supabase) -> list[dict]:
    try:
        return (supabase.table("price_alerts").select("*").eq("active", True).limit(5000).execute().data or [])
    except Exception as exc:     # noqa: BLE001  (the table isn't installed yet: nothing to check)
        print(f"Price alerts: not read ({str(exc)[:100]})")
        return []


def catalog_of(alerts: list[dict]) -> dict:
    """{(kind, asset id): label} for the worker's price list."""
    out = {}
    for a in alerts:
        kind, _, aid = str(a.get("asset_key") or "").partition("|")
        if kind in ("Crypto", "Stock") and aid:
            out[(kind, aid)] = a.get("symbol") or aid
    return out


def run(supabase, alerts: list[dict], frames, now: datetime | None = None) -> dict:
    """Check every active alert against its asset's latest candle; save each one's state; write a notification for
    each that fires. Counts only in the log (the repository is public)."""
    import cf_markets
    from market_store import canonical_asset_id

    now = now or datetime.now(timezone.utc)
    checked = fired = missing = 0
    for a in alerts:
        kind, _, aid = str(a.get("asset_key") or "").partition("|")
        try:
            bar = _bar(frames.get((kind, canonical_asset_id(kind, aid))))
        except Exception:        # noqa: BLE001
            bar = None
        if bar is None:
            missing += 1
            continue
        shares = kind == "Stock" and not cf_markets.assets().get(aid.upper())
        upd, text = evaluate(a, bar, shares)
        upd["checked_at"] = now.isoformat()
        checked += 1
        if text:
            fired += 1
            upd.update({"fired_count": int(a.get("fired_count") or 0) + 1, "last_fired_at": now.isoformat(),
                        "last_fired_price": bar["close"]})
            try:
                supabase.table("user_notifications").insert({
                    "user_id": a["user_id"], "asset_symbol": a.get("symbol") or aid, "asset_name": a.get("symbol") or aid,
                    "alert_type": "price", "message": text}).execute()
            except Exception as exc:  # noqa: BLE001
                print(f"Price alerts: a notification was not saved ({type(exc).__name__})")
                continue                     # not marked fired: tried again next pass
        try:
            supabase.table("price_alerts").update(upd).eq("id", a["id"]).execute()
        except Exception as exc:  # noqa: BLE001
            print(f"Price alerts: an alert's state was not saved ({type(exc).__name__})")
    out = {"checked": checked, "fired": fired, "no_prices": missing}
    if alerts:
        print(f"Price alerts: {out}")
    return out
