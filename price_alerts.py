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
    # a price of 0 is a missing one, never a fall of 100% (31 Dec 2026): the candle's own close stands in for it
    frame = frame.tail(ATR_DAYS + 2).copy()
    for c in ("open", "high", "low"):
        frame[c] = frame[c].where(frame[c] != 0, frame["close"])
    if not float(frame["close"].iloc[-1]) or not float(frame["close"].iloc[-2]):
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
    if alert.get("bar_day") and str(bar["day"]) < str(alert["bar_day"])[:10]:
        return {}, None                                    # an older candle than the last one checked is never news
    upd: dict = {"bar_day": bar["day"], "bar_high": bar["high"], "bar_low": bar["low"]}
    new_day = alert.get("bar_day") != bar["day"]
    first = alert.get("bar_day") is None                   # just set (or just changed): start from now, never the past
    if alert["kind"] == "move":
        # The day's high and low against the previous close, so a spike that fades before the next check still
        # counts (trader review, 20 Dec 2026). Crypto's day starts at 00:00 UTC.
        prev = bar["prev_close"] or 0.0
        hi = (bar["high"] / prev - 1) * 100 if prev else 0.0
        lo = (bar["low"] / prev - 1) * 100 if prev else 0.0
        pct = hi if abs(hi) >= abs(lo) else lo
        # once per candle: a share's candle can still be yesterday's long after 00:00 UTC (QA, 20 Dec 2026)
        fired_today = alert.get("fired_day") == bar["day"]
        if abs(pct) >= float(alert["move_pct"]) and not fired_today:
            word = "up" if pct > 0 else "down"
            since = "since 00:00 UTC" if alert.get("asset_key", "").startswith("Crypto|") else "since the previous close"
            now = (bar["close"] / prev - 1) * 100 if prev else 0.0
            upd["fired_day"] = bar["day"]
            return upd, (f"{alert['symbol']} moved {word} {abs(pct):.1f}% {since}; now {price_text(bar['close'])}, "
                         f"{'+' if now >= 0 else ''}{now:.1f}% (your alert: a move of more than {float(alert['move_pct']):g}%).")
        return upd, None
    level, up = float(alert["level"]), alert["direction"] == "up"
    if not alert.get("armed", True):                       # repeating: wait until it has moved back far enough
        back = REARM_RANGES * (bar["atr"] or level * 0.01)
        if (up and bar["close"] <= level - back) or (not up and bar["close"] >= level + back):
            upd.update({"armed": True, "bar_high": bar["close"], "bar_low": bar["close"]})
        return upd, None
    if first:
        hit = bar["close"] >= level if up else bar["close"] <= level
        how = "is above" if up else "is below"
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
    elif how in ("is above", "is below"):
        text = f"{alert['symbol']} {how} your level of {price_text(level)}: it is at {price_text(bar['close'])}."
    else:
        text = f"{alert['symbol']} {how} {price_text(level)} (now {price_text(bar['close'])})."
    if alert.get("note"):
        text += f" Your note: {alert['note']}"
    upd["armed"] = False
    if not alert.get("repeat"):
        upd["active"] = False
    return upd, text


def new_contract(alert: dict, bar: dict) -> dict:
    """The alert's state when its commodity's price has moved to another futures contract (futures_rolls.py): it goes on from this bar, and a
    level now behind the price only because of the change waits until the price has been back."""
    upd: dict = {"bar_day": bar["day"], "bar_high": bar["high"], "bar_low": bar["low"]}
    if alert.get("level") is not None:
        level = float(alert["level"])
        if bar["high"] >= level if alert["direction"] == "up" else bar["low"] <= level:
            upd["armed"] = False
    return upd


def dividend_note(div: dict | None, bar: dict) -> str:
    """Added to a big-move alert on the day a share goes ex-dividend: its price opens lower by about the dividend, and the
    app's prices are as traded, so part of that move is the payment and not trading (trader review, 25 Dec 2026)."""
    div = div if isinstance(div, dict) else {}
    amount, prev = div.get("last_amount"), bar.get("prev_close")
    if not amount or not prev or bar["day"] not in (div.get("next_ex"), div.get("last_ex")):
        return ""
    return f" It went ex-dividend today: about ${float(amount):,.2f} a share, {float(amount) / float(prev) * 100:.1f}% of the price, came off at the open."


def _dividend(supabase, asset_key: str) -> dict | None:
    try:
        rows = supabase.table("asset_market").select("dividend").eq("asset_key", asset_key).limit(1).execute().data or []
        return rows[0].get("dividend") if rows else None
    except Exception:            # noqa: BLE001  (a note only: the alert goes out without it)
        return None


LIMIT = 5000


def load_active(supabase) -> list[dict]:
    """Active alerts on assets the app already tracks (a row in asset_market): a member's alert never adds a new
    asset to the price worker, never fetches an unknown name, and never puts one in the public logs (security
    review, 20 Dec 2026). The longest-unchecked first."""
    try:
        rows = (supabase.table("price_alerts").select("*").eq("active", True).order("checked_at", desc=False, nullsfirst=True)
                .limit(LIMIT).execute().data or [])
    except Exception as exc:     # noqa: BLE001  (the table isn't installed yet: nothing to check)
        print(f"Price alerts: not read ({type(exc).__name__})")
        return []
    if len(rows) >= LIMIT:
        print(f"Price alerts: {LIMIT} or more active; the rest wait for the next pass")
    keys = sorted({r["asset_key"] for r in rows})
    known: set = set()
    for i in range(0, len(keys), 100):
        try:
            known |= {r["asset_key"] for r in (supabase.table("asset_market").select("asset_key")
                                                .in_("asset_key", keys[i:i + 100]).execute().data or [])}
        except Exception:        # noqa: BLE001
            pass
    kept = [r for r in rows if r["asset_key"] in known]
    if len(kept) < len(rows):
        print(f"Price alerts: {len(rows) - len(kept)} on assets MarketNavi doesn't price, skipped")
    return kept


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
    import futures_rolls
    from shared_refresh import canonical_asset_id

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
        if a.get("checked_at") and futures_rolls.covers(aid) and futures_rolls.changed_since(aid, a["checked_at"]):
            upd, text = new_contract(a, bar), None
        else:
            upd, text = evaluate(a, bar, shares)
        upd["checked_at"] = now.isoformat()
        checked += 1
        if text and shares and a.get("kind") == "move":
            text += dividend_note(_dividend(supabase, a["asset_key"]), bar)
        if text:
            upd.update({"fired_count": int(a.get("fired_count") or 0) + 1, "last_fired_at": now.isoformat(),
                        "last_fired_price": bar["close"]})
        # The state first (so a failure never repeats a push), and only if the member hasn't changed the alert since
        # it was read: their edit wins and is checked afresh next pass.
        try:
            q = supabase.table("price_alerts").update(upd).eq("id", a["id"])
            if a.get("updated_at"):
                q = q.eq("updated_at", a["updated_at"])
            saved = q.execute().data
        except Exception as exc:  # noqa: BLE001
            print(f"Price alerts: an alert's state was not saved ({type(exc).__name__})")
            continue
        if not text or not saved:
            continue
        fired += 1
        try:
            supabase.table("user_notifications").insert({
                "user_id": a["user_id"], "asset_symbol": a.get("symbol") or aid, "asset_name": a.get("symbol") or aid,
                "alert_type": "price", "message": text}).execute()
        except Exception as exc:  # noqa: BLE001
            print(f"Price alerts: a notification was not saved ({type(exc).__name__})")
    out = {"checked": checked, "fired": fired, "no_prices": missing}
    if alerts:
        print(f"Price alerts: {out}")
    return out
