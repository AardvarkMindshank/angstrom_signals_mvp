"""🎫 Trade notifications for the eToro demo (Angus, 21 Dec 2026): eToro fills the ticket's waiting orders and closes
positions at their safety exit or take profit by itself; this tells the member when it happened. Every 5 minutes
the data service (the only place the demo key may call eToro from, by eToro's address allowlist) reads each demo
account that has a saved key, compares it with what it saw last time (demo_trade_keys.watch), and writes a
notification (user_notifications, alert_type 'trade') for each order filled, order gone, or position closed, saying
how it closed. The alert worker then pushes it to the member's devices like any other alert. A closed position also
refreshes the demo Trade log. Counts only in logs."""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone

from service import etoro_demo as lab

EVERY_SECONDS = 300
EXIT_BAND = 0.006          # a close within 0.6% of the safety exit (or take profit) counts as hitting it


def _price(v) -> str:
    import price_alerts

    return price_alerts.price_text(v)


def _names(keys: dict, ids) -> dict[int, str]:
    ids = sorted({int(i) for i in ids if i})
    if not ids:
        return {}
    status, data, _ = lab._call("GET", lab.INSTRUMENTS, keys, params={"instrumentIds": ",".join(map(str, ids[:50]))})
    if status != 200:
        return {}
    return {int(it["instrumentID"]): str(it.get("symbolFull") or it.get("instrumentDisplayName") or "")
            for it in (data or {}).get("instrumentDisplayDatas") or [] if isinstance(it, dict) and it.get("instrumentID")}


def snapshot(user_id: str) -> dict:
    """What the demo account holds now: {"orders": {id: {...}}, "positions": {id: {...}}}."""
    pf = lab.portfolio(user_id)
    if not pf.get("raw_keys"):                       # an answer without a portfolio: not "everything closed"
        raise lab.LabError("no_portfolio", 502)
    orders = {}
    for o in pf["orders"]:
        if isinstance(o, dict) and (o.get("orderID") or o.get("orderId")):
            orders[str(o.get("orderID") or o.get("orderId"))] = {
                "inst": o.get("instrumentID") or o.get("instrumentId"), "buy": o.get("isBuy") is not False,
                "price": o.get("rate") or o.get("triggerRate"), "amount": o.get("amount")}
    positions = {}
    for p in pf["positions"]:
        if isinstance(p, dict) and p.get("positionID") is not None:
            positions[str(p["positionID"])] = {
                "inst": p.get("instrumentID"), "buy": p.get("isBuy") is not False, "open": p.get("openRate"),
                "units": p.get("units"), "stop": p.get("stopLossRate"), "target": p.get("takeProfitRate"),
                "order": p.get("orderID") or p.get("orderId"), "tsl": bool(p.get("isTslEnabled")),
                "lev": p.get("leverage")}
    return {"orders": orders, "positions": positions}


def _how_closed(trade: dict, before: dict) -> str:
    """"stop", "target" or "closed": from where it closed against its safety exit and take profit."""
    rate = lab._num(trade.get("closeRate"), "rate", 0)
    for kind, level in (("stop", trade.get("stopLossRate") or before.get("stop")), ("target", trade.get("takeProfitRate") or before.get("target"))):
        level = lab._num(level, "level", 0)
        if rate and level and level > (before.get("open") or 0) * 0.02 and abs(rate / level - 1) <= EXIT_BAND:
            return kind
    return "closed"


def changes(before: dict, now: dict, closed: dict, cancelled: set) -> list[dict]:
    """The events between two snapshots: [{"kind": "fill"|"gone"|"stop"|"target"|"closed", ...}]. closed: eToro's
    closed-trade records by position id; cancelled: order ids the member cancelled from MarketNavi (not news)."""
    out = []
    new_pos = {pid: p for pid, p in now["positions"].items() if pid not in before["positions"]}
    for oid, o in before["orders"].items():
        if oid in now["orders"] or oid in cancelled:
            continue
        filled = next((p for p in new_pos.values() if str(p.get("order") or "") == oid)
                      or (p for p in new_pos.values() if p["inst"] == o["inst"] and p["buy"] == o["buy"]), None)
        if filled:
            out.append({"kind": "fill", "inst": o["inst"], "buy": o["buy"], "price": filled.get("open"), "amount": o.get("amount")})
            new_pos = {k: v for k, v in new_pos.items() if v is not filled}
        else:
            out.append({"kind": "gone", "inst": o["inst"], "buy": o["buy"], "price": o.get("price"), "amount": o.get("amount")})
    for pid, p in before["positions"].items():
        if pid in now["positions"]:
            continue
        t = closed.get(pid) or {}
        out.append({"kind": _how_closed(t, p), "pid": pid, "inst": p["inst"], "buy": p["buy"], "price": t.get("closeRate"),
                    "result": t.get("netProfit")})
    return out


def message(ev: dict, symbol: str) -> tuple[str, str]:
    """(short title for the asset column, message) in English; the app shows alert messages as written."""
    side = "buy" if ev["buy"] else "short"
    res = ev.get("result")
    tail = f" Result {'+' if (res or 0) >= 0 else '−'}${abs(res):,.2f}." if isinstance(res, (int, float)) else ""
    words = {
        "fill": f"eToro demo: your {side} order on {symbol} filled at {_price(ev.get('price'))}.",
        "gone": f"eToro demo: your waiting {side} order on {symbol} at {_price(ev.get('price'))} is no longer on eToro (cancelled or expired there).",
        "stop": f"eToro demo: {symbol} closed at its safety exit, {_price(ev.get('price'))}.{tail}",
        "target": f"eToro demo: {symbol} reached take profit 1 and that part closed at {_price(ev.get('price'))}.{tail} Move the safety exit to your average entry and cancel orders still waiting for this plan.",
        "closed": f"eToro demo: {symbol} closed at {_price(ev.get('price'))}.{tail}",
    }
    return symbol, words[ev["kind"]]


def check(user_id: str, row: dict, db) -> int:
    """One member: compare, notify, remember. Returns the number of notifications written."""
    import tradelog

    now_snap = snapshot(user_id)
    before = row.get("watch") if isinstance(row.get("watch"), dict) else None
    sent = 0
    if before and isinstance(before.get("orders"), dict) and isinstance(before.get("positions"), dict):
        gone = [pid for pid in before["positions"] if pid not in now_snap["positions"]]
        closed = {}
        if gone:
            keys = lab.keys_for(user_id)
            since = (datetime.now(timezone.utc) - timedelta(days=3)).strftime("%Y-%m-%d")
            status, data, _ = lab._call("GET", "/v1/trading/info/trade/demo/history", keys,
                                        params={"minDate": since, "page": 1, "pageSize": 100})
            if status == 200:
                closed = {str(t.get("positionId")): t for t in tradelog._items(data) if isinstance(t, dict)}
        cancelled = set()
        try:
            since = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
            cancelled = {str(r.get("order_id")) for r in db.table("demo_trade_actions").select("order_id")
                         .eq("user_id", user_id).eq("action", "cancel").gte("at", since).execute().data or []}
        except Exception:
            pass
        events = changes(before, now_snap, closed, cancelled)
        try:                                              # 🎫 the ticket's plans: stale orders, take profit 1, trailing
            from service import ticket_watch

            sent += ticket_watch.check_plans(db, user_id, now_snap, events)
        except Exception as exc:
            print(f"ticket watch: skipped ({type(exc).__name__})", flush=True)
        if events:
            names = _names(lab.keys_for(user_id), [e["inst"] for e in events])
            for ev in events:
                symbol, text = message(ev, names.get(int(ev["inst"] or 0)) or "a demo position")
                try:
                    db.table("user_notifications").insert({"user_id": user_id, "asset_symbol": symbol[:40], "asset_name": symbol[:80],
                                                           "alert_type": "trade", "message": text}).execute()
                    sent += 1
                except Exception as exc:
                    print(f"demo watch: a notification was not saved ({type(exc).__name__})", flush=True)
            if any(e["kind"] in ("stop", "target", "closed") for e in events):
                try:
                    from service import demo_journal

                    demo_journal.sync(user_id)                # the closed trade shows in the demo Trade log
                except Exception:
                    pass
    db.table("demo_trade_keys").update({"watch": now_snap, "watch_at": datetime.now(timezone.utc).isoformat()}) \
        .eq("user_id", user_id).execute()
    return sent


_PAUSE: dict = {}            # member → time to try again after eToro asked us to slow down


def run_once() -> dict:
    """One pass over the saved demo keys. A key eToro refused is left alone until it is saved again (its row's
    last_error), and an account eToro asked to slow down waits 30 minutes (security review, 21 Dec 2026)."""
    db = lab._db()
    rows = db.table("demo_trade_keys").select("user_id,watch,last_error").execute().data or []
    out = {"accounts": 0, "sent": 0, "failed": 0, "skipped": 0}
    for row in rows:
        uid = row["user_id"]
        if str(row.get("last_error") or "").startswith("refused") or _PAUSE.get(uid, 0) > time.time():
            out["skipped"] += 1
            continue
        try:
            out["sent"] += check(uid, row, db)
            out["accounts"] += 1
        except lab.LabError as exc:
            out["failed"] += 1
            if str(exc).startswith("refused"):
                try:
                    db.table("demo_trade_keys").update({"last_error": "refused by eToro: save the key again"}).eq("user_id", uid).execute()
                except Exception:
                    pass
            elif str(exc) == "slow_down":
                _PAUSE[uid] = time.time() + 1800
        except Exception:
            out["failed"] += 1
    if out["sent"] or out["failed"]:
        print(f"demo watch: {out}", flush=True)
    return out


def start() -> None:
    """The loop, on its own thread in the data service. Quietly does nothing until the SQL (watch column) has run."""
    def loop():
        time.sleep(60)
        while True:
            try:
                run_once()
            except Exception as exc:
                print(f"demo watch: pass skipped ({type(exc).__name__})", flush=True)
            time.sleep(EVERY_SECONDS)
    threading.Thread(target=loop, daemon=True, name="demo-watch").start()
