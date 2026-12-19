"""🧪 The eToro demo trading lab's link to eToro (6 Dec 2026, Angus: learn the write API on the demo portfolio before
the trade plan workflow). Demo money only: every trading call goes to an eToro *demo* endpoint, and there is no real-
account path in this file (DEMO_PATHS is checked by a test). The member's demo Write key is read from Supabase Vault
by the service role (sql/2027-01-07_demo_trading.sql) and never leaves the server; every action is recorded in
demo_trade_actions with what was sent and eToro's answer, so the lab is a log we can learn from.

eToro's API (api-portal.etoro.com, Dec 2026): orders POST /api/v2/trading/execution/demo/orders (market "mkt" or
market-if-touched "mit" with triggerRate; stopLossRate / takeProfitRate; stopLossType fixed or trailing); change the
stop and target PATCH /api/v2/trading/demo/positions/{id}; close (all or some units) POST
/api/v1/trading/execution/demo/market-close-orders/positions/{id} with InstrumentID and optional UnitsToDeduct; cancel DELETE /api/v2/trading/execution/demo/
orders/{id}; the order's state GET /api/v2/trading/info/demo/orders:lookup; the account GET
/api/v1/trading/info/demo/pnl; find an instrument GET /api/v1/market-data/search. Logs print counts only."""
from __future__ import annotations

import json
import math
import os
import uuid

import requests

BASE = "https://public-api.etoro.com/api"
DEMO_PATHS = {
    "portfolio": "/v1/trading/info/demo/pnl",
    "order": "/v2/trading/execution/demo/orders",
    "cancel": "/v2/trading/execution/demo/orders/{id}",
    "lookup": "/v2/trading/info/demo/orders:lookup",
    "edit": "/v2/trading/demo/positions/{id}",
    "close": "/v1/trading/execution/demo/market-close-orders/positions/{id}",
}
SEARCH = "/v1/market-data/search"          # market data: no account involved
TIMEOUT = 30
MAX_LEVERAGE = 5                             # security review, 19 Dec 2026 (eToro allows far more)


class LabError(Exception):
    """Something the page can show. Never holds a key."""

    def __init__(self, text: str, status: int = 400):
        super().__init__(text)
        self.status = status


def _db():
    from supabase import create_client

    url, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        raise LabError("not_set_up", 503)
    return create_client(url, key)


def keys_for(user_id: str) -> dict:
    try:
        got = _db().rpc("demo_key", {"p_user": user_id}).execute().data
    except LabError:
        raise
    except Exception as exc:
        raise LabError("no_table" if "demo_key" in str(exc) else "vault", 503) from exc
    if not got or not got.get("api_key") or not got.get("user_key"):
        raise LabError("no_key", 404)
    return got


def _trim(body, limit: int = 6000):
    text = json.dumps(body, default=str)
    return body if len(text) <= limit else {"trimmed": text[:limit]}


def record(user_id: str, action: str, *, request_id: str | None = None, instrument_id=None, symbol: str = "",
           sent: dict | None = None, status: int | None = None, reply=None, order_id=None, position_id=None,
           note: str = "") -> None:
    try:
        _db().table("demo_trade_actions").insert({
            "user_id": user_id, "action": action, "request_id": request_id, "instrument_id": instrument_id,
            "symbol": (symbol or "")[:40], "sent": sent or {}, "status": status, "reply": _trim(reply or {}),
            "order_id": order_id, "position_id": position_id, "note": note[:300]}).execute()
    except Exception as exc:
        print(f"demo lab: action not recorded ({type(exc).__name__})", flush=True)


def claim(user_id: str, action: str, rid: str, *, instrument_id=None, symbol: str = "", sent: dict | None = None,
          position_id=None, note: str = "") -> int:
    """Write the order's record BEFORE sending it (security review, 19 Dec 2026): if it can't be saved, nothing is
    sent; if this request ID was already sent, it is never sent again (eToro once opened a resent order twice). The
    database refuses a second open or close with the same request ID (sql/2027-02-03_trading_safety.sql)."""
    try:
        seen = (_db().table("demo_trade_actions").select("id").eq("user_id", user_id).eq("request_id", rid)
                .eq("action", action).limit(1).execute().data or [])
    except Exception as exc:
        raise LabError("not_recorded", 503) from exc
    if seen:
        raise LabError("already_sent", 409)
    try:
        got = _db().table("demo_trade_actions").insert({
            "user_id": user_id, "action": action, "request_id": rid, "instrument_id": instrument_id,
            "symbol": (symbol or "")[:40], "sent": sent or {}, "status": None, "reply": {},
            "position_id": position_id, "note": ("sending · " + note)[:300]}).execute().data or []
    except Exception as exc:
        if "duplicate" in str(exc).lower() or "23505" in str(exc):
            raise LabError("already_sent", 409) from exc
        raise LabError("not_recorded", 503) from exc
    if not got or not got[0].get("id"):
        raise LabError("not_recorded", 503)
    return got[0]["id"]


def settle(row_id: int, user_id: str, action: str, *, status=None, reply=None, order_id=None, note: str = "") -> None:
    """Fill in eToro's answer on the record claim() wrote; if that fails, add it as a new record instead."""
    try:
        _db().table("demo_trade_actions").update({"status": status, "reply": _trim(reply or {}), "order_id": order_id,
                                                  "note": note[:300]}).eq("id", row_id).execute()
    except Exception:
        record(user_id, action, status=status, reply=reply, order_id=order_id,
               note=(f"answer for record {row_id} · " + note)[:300])


def _call(method: str, path: str, keys: dict, *, body: dict | None = None, params: dict | None = None,
          request_id: str | None = None) -> tuple[int, object, str]:
    if path != SEARCH and "/demo/" not in path:              # the guard: demo only, whatever the caller asks
        raise LabError("demo_only", 400)
    rid = request_id or str(uuid.uuid4())
    headers = {"x-request-id": rid, "x-api-key": keys["api_key"], "x-user-key": keys["user_key"],
               "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    try:
        r = requests.request(method, BASE + path, headers=headers, json=body, params=params or None, timeout=TIMEOUT)
    except requests.RequestException as exc:
        raise LabError("unreachable", 502) from exc
    try:
        data = r.json()
    except ValueError:
        data = {"text": (r.text or "")[:500]}
    return r.status_code, data, rid


def _said(data) -> str:
    """eToro's own words about a refusal, short and without anything that looks like a key."""
    if isinstance(data, dict):
        for k in ("errorMessage", "message", "error", "title", "detail", "errorCode", "text"):
            v = data.get(k)
            if isinstance(v, str) and v.strip():
                return v.strip()[:160]
    return ""


def _check(status: int, data) -> None:
    if status in (401, 403):
        raise LabError(f"refused|{status}|{_said(data)}", 401)
    if status == 429:
        raise LabError("slow_down", 429)
    if status >= 500:
        raise LabError(f"etoro_{status}", 502)


def _num(v, name: str, lo: float | None = None, hi: float | None = None):
    if v in (None, ""):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError) as exc:
        raise LabError(f"bad_{name}") from exc
    if not math.isfinite(x):                   # "nan" and "inf" would send invalid JSON
        raise LabError(f"bad_{name}")
    if (lo is not None and x < lo) or (hi is not None and x > hi):
        raise LabError(f"bad_{name}")
    return x


# ---- reading --------------------------------------------------------------------------------------------------

def portfolio(user_id: str) -> dict:
    keys = keys_for(user_id)
    status, data, rid = _call("GET", DEMO_PATHS["portfolio"], keys)
    if status != 200:                                    # a failed check is worth keeping: eToro's answer explains it
        record(user_id, "check", request_id=rid, sent={"path": DEMO_PATHS["portfolio"]}, status=status, reply=data)
    _check(status, data)
    if status != 200:
        raise LabError(f"etoro_{status}", 502)
    cp = (data or {}).get("clientPortfolio") or data or {}
    return {"credit": cp.get("credit"), "unrealized": cp.get("unrealizedPnL"), "positions": cp.get("positions") or [],
            "orders": (cp.get("ordersForOpen") or []) + (cp.get("orders") or []) + (cp.get("entryOrders") or []),
            "closing": cp.get("ordersForClose") or [], "raw_keys": sorted(cp.keys())}


def search(user_id: str, q: str) -> list[dict]:
    q = str(q or "").strip().upper()[:20]
    if not q:
        return []
    keys = keys_for(user_id)
    status, data, _ = _call("GET", SEARCH, keys, params={"internalSymbolFull": q})
    _check(status, data)
    items = (data or {}).get("items") or []
    out = []
    def first(it: dict, word: str) -> str:              # eToro's field names vary: any text field naming it
        for k, v in it.items():
            if word in k.lower() and isinstance(v, str) and v.strip() and "symbol" not in k.lower():
                return v.strip()
        return ""

    for it in items[:20]:
        out.append({"id": it.get("instrumentId") or it.get("instrumentID"), "symbol": it.get("internalSymbolFull") or "",
                    "name": it.get("instrumentDisplayName") or it.get("displayname") or first(it, "name"),
                    "type": it.get("instrumentTypeName") or first(it, "type") or first(it, "class"),
                    "fields": sorted(it.keys())[:30] if not out else None})
    exact = [o for o in out if o["symbol"].upper() == q]
    return exact + [o for o in out if o not in exact]


def lookup(user_id: str, order_id: int) -> dict:
    keys = keys_for(user_id)
    status, data, rid = _call("GET", DEMO_PATHS["lookup"], keys, params={"orderId": int(order_id)})
    record(user_id, "lookup", request_id=rid, sent={"orderId": int(order_id)}, status=status, reply=data,
           order_id=int(order_id))
    _check(status, data)
    return {"status": status, "reply": data}


def lookup_reference(user_id: str, reference: str) -> dict:
    """The order (and its positions) that was sent with this request ID: the safe way to learn whether an order went
    through before sending it again (6 Dec 2026: eToro opened a resent order twice despite the same request ID)."""
    ref = str(uuid.UUID(str(reference)))
    keys = keys_for(user_id)
    status, data, rid = _call("GET", DEMO_PATHS["lookup"], keys, params={"referenceId": ref})
    record(user_id, "lookup", request_id=rid, sent={"referenceId": ref}, status=status, reply=data)
    _check(status, data)
    return {"status": status, "reply": data}


# ---- changing (two-step checked by the caller) ----------------------------------------------------------------

def place(user_id: str, o: dict) -> dict:
    keys = keys_for(user_id)
    side = o.get("transaction")
    if side not in ("buy", "sell"):
        raise LabError("bad_side")
    inst = int(_num(o.get("instrumentId"), "instrument", 1) or 0)
    if not inst:
        raise LabError("bad_instrument")
    amount, units = _num(o.get("amount"), "amount", 0.01), _num(o.get("units"), "units", 0.000001)
    if (amount is None) == (units is None):
        raise LabError("amount_or_units")
    lev = int(_num(o.get("leverage") or 1, "leverage", 1, MAX_LEVERAGE))
    kind = o.get("orderType") or "mkt"
    if kind not in ("mkt", "mit"):
        raise LabError("bad_type")
    trigger = _num(o.get("triggerRate"), "trigger", 0)
    if kind == "mit" and not trigger:
        raise LabError("need_trigger")
    body = {"action": "open", "transaction": side, "instrumentId": inst, "orderType": kind, "leverage": lev}
    if amount is not None:
        body.update(amount=amount, orderCurrency="usd")
    else:
        body["units"] = units
    if kind == "mit":
        body["triggerRate"] = trigger
    sl, tp = _num(o.get("stopLossRate"), "stop", 0), _num(o.get("takeProfitRate"), "target", 0)
    if sl:
        body["stopLossRate"] = sl
        body["stopLossType"] = "trailing" if o.get("stopLossType") == "trailing" else "fixed"
    if tp:
        body["takeProfitRate"] = tp
    rid = _rid(o.get("requestId"))
    row = claim(user_id, "open", rid, instrument_id=inst, symbol=str(o.get("symbol") or ""), sent=body,
                note=str(o.get("note") or ""))
    status, data, rid = _call("POST", DEMO_PATHS["order"], keys, body=body, request_id=rid)
    oid = (data or {}).get("orderId") if isinstance(data, dict) else None
    settle(row, user_id, "open", status=status, reply=data, order_id=oid, note=str(o.get("note") or ""))
    _touch(user_id, status)
    _check(status, data)
    return {"status": status, "reply": data, "requestId": rid}


def edit(user_id: str, position_id: int, o: dict) -> dict:
    keys = keys_for(user_id)
    body = {}
    sl, tp = _num(o.get("stopLossRate"), "stop", 0), _num(o.get("takeProfitRate"), "target", 0)
    if sl:
        body["stopLossRate"] = sl
    if o.get("stopLossType") in ("fixed", "trailing"):
        body["stopLossType"] = o["stopLossType"]
    if tp:
        body["takeProfitRate"] = tp
    if o.get("clearTakeProfit"):
        body["clearTakeProfit"] = True
    if not body:
        raise LabError("nothing_to_change")
    rid = _rid(o.get("requestId"))
    status, data, rid = _call("PATCH", DEMO_PATHS["edit"].format(id=int(position_id)), keys, body=body, request_id=rid)
    record(user_id, "edit", request_id=rid, sent=body, status=status, reply=data, position_id=int(position_id),
           instrument_id=o.get("instrumentId"), symbol=str(o.get("symbol") or ""))
    _touch(user_id, status)
    _check(status, data)
    return {"status": status, "reply": data, "requestId": rid}


def close(user_id: str, position_id: int, o: dict) -> dict:
    """Close a position, or part of it. eToro fixed its close endpoint (their reply to Angus, 18 Dec 2026): POST
    /api/v1/trading/execution/demo/market-close-orders/positions/{positionId} with InstrumentID and, optionally,
    UnitsToDeduct. No units closes the whole position. The earlier ExternalOperationData sweep and the v2 fallback
    are gone. Every call is recorded."""
    keys = keys_for(user_id)
    inst = int(_num(o.get("instrumentId"), "instrument", 1) or 0)
    if not inst:
        raise LabError("bad_instrument")
    if int(position_id) <= 0:
        raise LabError("bad_position")
    units = _num(o.get("units"), "units", 0.000001)
    body = {"InstrumentID": inst, **({"UnitsToDeduct": units} if units else {})}
    name = "documented"
    rid = _rid(o.get("requestId"))
    what = "whole position" if not units else "part of the position"
    row = claim(user_id, "close", rid, instrument_id=inst, symbol=str(o.get("symbol") or ""), sent=body,
                position_id=int(position_id), note=what)
    status, data, rid = _call("POST", DEMO_PATHS["close"].format(id=int(position_id)), keys, body=body, request_id=rid)
    ofc = (data or {}).get("orderForClose") or {} if isinstance(data, dict) else {}
    settle(row, user_id, "close", status=status, reply=data, order_id=ofc.get("orderID"), note=what)
    _touch(user_id, status)
    _check(status, data)
    return {"status": status, "reply": data, "requestId": rid, "shape": name}


def cancel(user_id: str, order_id: int) -> dict:
    keys = keys_for(user_id)
    status, data, rid = _call("DELETE", DEMO_PATHS["cancel"].format(id=int(order_id)), keys)
    record(user_id, "cancel", request_id=rid, sent={"orderId": int(order_id)}, status=status, reply=data,
           order_id=int(order_id))
    _touch(user_id, status)
    _check(status, data)
    return {"status": status, "reply": data, "requestId": rid}


def _rid(v) -> str:
    """The page's own request id (a resend with the same id is refused by claim(): look the order up instead), or a
    new one."""
    try:
        return str(uuid.UUID(str(v)))
    except (TypeError, ValueError):
        return str(uuid.uuid4())


def _touch(user_id: str, status: int) -> None:
    try:
        _db().table("demo_trade_keys").update({"last_used_at": "now()", "last_error": "" if status < 400 else f"HTTP {status}"}) \
            .eq("user_id", user_id).execute()
    except Exception:
        pass
