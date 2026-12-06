"""🧪 The eToro demo trading lab's link to eToro (6 Dec 2026, Angus: learn the write API on the demo portfolio before
the trade plan workflow). Demo money only: every trading call goes to an eToro *demo* endpoint, and there is no real-
account path in this file (DEMO_PATHS is checked by a test). The member's demo Write key is read from Supabase Vault
by the service role (sql/2027-01-07_demo_trading.sql) and never leaves the server; every action is recorded in
demo_trade_actions with what was sent and eToro's answer, so the lab is a log we can learn from.

eToro's API (api-portal.etoro.com, Dec 2026): orders POST /api/v2/trading/execution/demo/orders (market "mkt" or
market-if-touched "mit" with triggerRate; stopLossRate / takeProfitRate; stopLossType fixed or trailing); change the
stop and target PATCH /api/v2/trading/demo/positions/{id}; close (all or some units) POST
/api/v1/trading/execution/demo/market-close-orders/positions/{id}; cancel DELETE /api/v2/trading/execution/demo/
orders/{id}; the order's state GET /api/v2/trading/info/demo/orders:lookup; the account GET
/api/v1/trading/info/demo/pnl; find an instrument GET /api/v1/market-data/search. Logs print counts only."""
from __future__ import annotations

import json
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
    lev = int(_num(o.get("leverage") or 1, "leverage", 1, 100))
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
    status, data, rid = _call("POST", DEMO_PATHS["order"], keys, body=body, request_id=rid)
    oid = (data or {}).get("orderId") if isinstance(data, dict) else None
    record(user_id, "open", request_id=rid, instrument_id=inst, symbol=str(o.get("symbol") or ""), sent=body,
           status=status, reply=data, order_id=oid, note=str(o.get("note") or ""))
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
    """Close a position, or part of it. eToro refuses a close without "ExternalOperationData" (400, 6 Dec 2026), a
    field missing from its documentation, and the plain text field we sent first was refused too. Until we know the
    shape it wants, each refused shape is followed by the next one: a 400 is a validation refusal before anything is
    executed, so at most one shape can close the position. Every try is recorded."""
    keys = keys_for(user_id)
    inst = int(_num(o.get("instrumentId"), "instrument", 1) or 0)
    if not inst:
        raise LabError("bad_instrument")
    units = _num(o.get("units"), "units", 0.000001)
    label = "MarketNavi demo lab"
    shapes = [
        ("pascal text", {"InstrumentID": inst, "UnitsToDeduct": units, "ExternalOperationData": label}, None),
        ("guide casing", {"InstrumentId": inst, "UnitsToDeduct": units, "ExternalOperationData": label}, None),
        ("camel text", {"InstrumentID": inst, "UnitsToDeduct": units, "externalOperationData": label}, None),
        ("object", {"InstrumentID": inst, "UnitsToDeduct": units, "ExternalOperationData": {"Source": label}}, None),
        ("query", {"InstrumentID": inst, "UnitsToDeduct": units}, {"ExternalOperationData": label}),
    ]
    first = True
    for name, body, params in shapes:
        rid = _rid(o.get("requestId")) if first else str(uuid.uuid4())
        first = False
        status, data, rid = _call("POST", DEMO_PATHS["close"].format(id=int(position_id)), keys, body=body,
                                  params=params, request_id=rid)
        ofc = (data or {}).get("orderForClose") or {} if isinstance(data, dict) else {}
        record(user_id, "close", request_id=rid, instrument_id=inst, symbol=str(o.get("symbol") or ""),
               sent={**body, **({"query": params} if params else {})}, status=status, reply=data,
               order_id=ofc.get("orderID"), position_id=int(position_id), note=f"shape: {name}")
        if not (status == 400 and "ExternalOperationData" in json.dumps(data)):
            break
    else:
        # Every v1 shape refused (6 Dec 2026: ExternalOperationData is a text field, yet any text is refused). eToro's
        # unified v2 order endpoint lists action "close" with positionIds: try that, with the same units.
        name = "v2 unified close"
        body = {"action": "close", "transaction": "sell", "orderType": "mkt", "instrumentId": inst,
                "positionIds": [int(position_id)], **({"units": units} if units else {})}
        rid = str(uuid.uuid4())
        status, data, rid = _call("POST", DEMO_PATHS["order"], keys, body=body, request_id=rid)
        record(user_id, "close", request_id=rid, instrument_id=inst, symbol=str(o.get("symbol") or ""), sent=body,
               status=status, reply=data, order_id=(data or {}).get("orderId") if isinstance(data, dict) else None,
               position_id=int(position_id), note=f"shape: {name}")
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
    """The page's own request id (so a resend can test eToro's duplicate protection), or a new one."""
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
