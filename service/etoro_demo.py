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
from datetime import datetime, timezone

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
INSTRUMENTS = "/v1/market-data/instruments"  # market data: names and types of instruments
RATES = "/v1/market-data/instruments/rates"  # market data: eToro's live bid and ask
TYPES = "/v1/market-data/instrument-types"   # market data: what each instrument type is called
TIMEOUT = 30
READ_TIMEOUT = 12                            # reads give up sooner, so a page never waits long on eToro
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
    if path not in (SEARCH, INSTRUMENTS, RATES, TYPES) and "/demo/" not in path:   # the guard: demo only, whatever the caller asks
        raise LabError("demo_only", 400)
    rid = request_id or str(uuid.uuid4())
    headers = {"x-request-id": rid, "x-api-key": keys["api_key"], "x-user-key": keys["user_key"],
               "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    try:
        r = requests.request(method, BASE + path, headers=headers, json=body, params=params or None,
                             timeout=READ_TIMEOUT if method == "GET" else TIMEOUT)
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
           instrument_id=o.get("instrumentId"), symbol=str(o.get("symbol") or ""), note=str(o.get("note") or ""))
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
    what = ("whole position" if not units else "part of the position") + (f" · {o['note']}" if o.get("note") else "")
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


# ---- 🎫 the trade ticket on the demo account (21 Dec 2026, Angus: test the ticket end to end on the demo) -------------

TICKET_MAX_ORDERS = 5
MIN_ORDER_USD = 10.0           # eToro's smallest order


_INST: dict = {}
_TYPE: dict = {}
LOOKUP_SECONDS = 86400      # which instrument a symbol is, and its type, rarely change: kept a day (21 Dec 2026: a
                            # ticket waited on 2 of its 4 eToro calls for these every time)


def instrument_for(user_id: str, symbol: str, kind: str | None = None) -> dict | None:
    """eToro's instrument for one of our symbols: an exact symbol match only (never a guess from a fuzzy result), and
    of the right kind when it is given (a coin must be eToro's crypto type, anything else must not be: one symbol can
    name a coin and a share). A found one is kept a day; a miss is asked again next time."""
    import time

    sym = str(symbol or "").strip().upper()[:20]
    if not sym:
        return None
    hit = _INST.get((sym, kind))
    if hit and time.time() - hit[0] < LOOKUP_SECONDS:
        return hit[1]
    got = _instrument_for(user_id, sym, kind)
    if got:
        if len(_INST) > 2000:
            _INST.clear()
        _INST[(sym, kind)] = (time.time(), got)
    return got


def _instrument_for(user_id: str, sym: str, kind: str | None) -> dict | None:
    hits = [it for it in search(user_id, sym) if str(it.get("symbol") or "").upper() == sym and it.get("id")]
    if kind and hits:
        types = _types(keys_for(user_id), [it["id"] for it in hits])
        if any(int(it["id"]) not in types for it in hits):
            return None                                   # the kind can't be checked: refuse rather than guess
        hits = [it for it in hits if (types.get(int(it["id"])) == "crypto") == (kind == "crypto")]
    if not hits:
        return None
    return {"id": int(hits[0]["id"]), "symbol": sym, "name": hits[0].get("name") or sym}


def live_rate(user_id: str, instrument_id: int) -> dict | None:
    """eToro's own live price for one instrument: {"bid", "ask", "at"}. A buy fills at the ask, a sell at the bid."""
    status, data, _ = _call("GET", RATES, keys_for(user_id), params={"instrumentIds": str(int(instrument_id))})
    if status != 200:
        return None
    for r in (data or {}).get("rates") or []:
        if isinstance(r, dict) and int(r.get("instrumentID") or 0) == int(instrument_id):
            bid, ask = _num(r.get("bid"), "bid", 0), _num(r.get("ask"), "ask", 0)
            if bid and ask:
                return {"bid": bid, "ask": ask, "at": r.get("date")}
    return None


def _types(keys: dict, ids) -> dict[int, str]:
    """Instrument id -> "crypto" or "other" for the demo positions, for the crypto risk limit (eToro type 10). Kept a
    day per instrument; only ids not seen yet are asked."""
    import time

    ids = sorted({int(i) for i in ids if i is not None})
    if not ids:
        return {}
    now = time.time()
    known = {i: _TYPE[i][1] for i in ids if i in _TYPE and now - _TYPE[i][0] < LOOKUP_SECONDS}
    need = [i for i in ids if i not in known]
    if not need:
        return known
    status, data, _ = _call("GET", INSTRUMENTS, keys, params={"instrumentIds": ",".join(map(str, need[:50]))})
    if status != 200:
        return known
    out = dict(known)
    for it in (data or {}).get("instrumentDisplayDatas") or []:
        if isinstance(it, dict) and it.get("instrumentID") is not None:
            out[int(it["instrumentID"])] = "crypto" if int(it.get("instrumentTypeID") or 0) == 10 else "other"
            if len(_TYPE) > 5000:
                _TYPE.clear()
            _TYPE[int(it["instrumentID"])] = (now, out[int(it["instrumentID"])])
    return out


_STATE: dict = {}
STATE_SECONDS = 45          # a ticket that reloads within this reuses the answer (eToro's rate limit, 21 Dec 2026)


def ticket_state(user_id: str, symbol: str, kind: str | None = None, fresh: bool = False) -> dict:
    """What the ticket needs from the demo account: its money, the open risk of every demo position, the positions
    and pending orders in this asset, and eToro's instrument for it. Same shape as the real account's (trade_ticket).
    Kept for 45 seconds per member and asset, unless fresh (after an order, a close or a change)."""
    import time

    k = (user_id, str(symbol).upper(), kind)
    hit = _STATE.get(k)
    if hit and not fresh and time.time() - hit[0] < STATE_SECONDS:
        return hit[1]
    got = _ticket_state(user_id, symbol, kind)
    if len(_STATE) > 500:
        _STATE.clear()
    _STATE[k] = (time.time(), got)
    return got


def _ticket_state(user_id: str, symbol: str, kind: str | None) -> dict:
    import tradelog

    keys = keys_for(user_id)
    inst = instrument_for(user_id, symbol, kind)
    pf = portfolio(user_id)
    positions = [p for p in pf["positions"] if isinstance(p, dict)]
    types = _types(keys, [p.get("instrumentID") for p in positions] + [o.get("instrumentID") or o.get("instrumentId")
                                                                        for o in pf["orders"] if isinstance(o, dict)])
    pairs = [(p, tradelog.etoro_open_positions([p])) for p in positions]
    pairs = [(p, got[0]) for p, got in pairs if got]
    rows = [r for _, r in pairs]
    risk = {"total": 0.0, "crypto": 0.0, "no_stop": 0}
    for p, r in pairs:
        cur, stop, units = r["current_price"], r["stop_loss"], r["units"] or 0
        if cur and stop:
            loss = max(0.0, units * ((cur - stop) if r["direction"] != "short" else (stop - cur)))
        else:
            risk["no_stop"] += 1
            loss = r["value_usd"] or 0
        risk["total"] += loss
        if types.get(int(p.get("instrumentID") or 0)) == "crypto":
            risk["crypto"] += loss
    # Orders still waiting carry risk once they fill (their amount over the move to their safety exit), and their
    # money is set aside: count both (trader review, 21 Dec 2026). Which eToro list holds them, and whether the free
    # cash already leaves them out, is checked on the demo.
    waiting = [o for o in pf["orders"] if isinstance(o, dict)]
    held = 0.0
    for o in waiting:
        amt, at, sl = tradelog._num(o.get("amount")) or 0, tradelog._num(o.get("rate") or o.get("triggerRate")), tradelog._num(o.get("stopLossRate"))
        held += amt
        loss = amt / at * abs(at - sl) if at and sl and sl > at * 0.02 else amt
        risk["total"] += loss
        if types.get(int(o.get("instrumentID") or o.get("instrumentId") or 0)) == "crypto":
            risk["crypto"] += loss
    if positions and not types:
        risk["crypto_unknown"] = True
    value = sum(r["value_usd"] or 0 for r in rows) + held
    cash = tradelog._num(pf.get("credit")) or 0
    iid = str(inst["id"]) if inst else None
    holding = [{"direction": r["direction"], "entry": r["entry_price"], "units": r["units"], "value": r["value_usd"],
                "invested": r["invested_usd"], "pnl": r["pnl_usd"], "stop": r["stop_loss"], "leverage": r["leverage"],
                "platform": "etoro_demo", "opened_at": r["opened_at"], "position_id": r["position_id"],
                "instrument_id": r["instrument_id"], "current": r["current_price"],
                "target": tradelog._num(next((p.get("takeProfitRate") for p in positions
                                              if str(p.get("positionID")) == r["position_id"]), None))}
               for r in rows if iid and r["instrument_id"] == iid]
    orders = []
    for o in pf["orders"]:
        if not isinstance(o, dict) or not iid or str(o.get("instrumentID") or o.get("instrumentId")) != iid:
            continue
        orders.append({"order_id": o.get("orderID") or o.get("orderId"), "side": "short" if o.get("isBuy") is False else "long",
                       "amount": tradelog._num(o.get("amount")), "price": tradelog._num(o.get("rate") or o.get("triggerRate")),
                       "stop": tradelog._num(o.get("stopLossRate")), "target": tradelog._num(o.get("takeProfitRate")),
                       "at": o.get("openDateTime") or o.get("lastUpdate")})
    live = None
    if inst:
        try:
            live = live_rate(user_id, inst["id"])
        except LabError:
            live = None
    from datetime import datetime, timezone

    return {"connected": True, "instrument": inst, "live": live, "read_at": datetime.now(timezone.utc).isoformat(), "capital": round(value + cash, 2), "cash": round(cash, 2),
            "risk_usd": {k: round(v, 2) if isinstance(v, float) else v for k, v in risk.items()},
            "holding": holding, "orders": orders}


RISK_MAX_PCT = 2.0 * 1.15     # the boldest risk setting (2% of capital), with room for costs
TOTAL_RISK_MAX_PCT = 5.0      # every open position's loss at its safety exit, together (trade.md section 5)
MARKET_BAND = 0.01            # an order sent at market must be within 1% of today's price
CLUSTER_RISK_MAX_PCT = 3.0    # crypto, together
POSITION_MAX_PCT = 20.0       # one position's value, of capital
LIVE_MAX_AGE = 600            # eToro's quote must be under 10 minutes old (shares when the market is shut: not live)


def _strict_rid(v) -> str:
    """The page's own request ID, required: a made-up one would let a retry open the same order twice."""
    try:
        return str(uuid.UUID(str(v)))
    except (TypeError, ValueError) as exc:
        raise LabError("bad_request_id") from exc


def _tick(x: float | None) -> float | None:
    """A price rounded the way eToro quotes it (QA, 21 Dec 2026: 53025.50000000001 may be refused)."""
    if not x:
        return x
    return round(x, 2 if x >= 100 else 4 if x >= 1 else 8)


def _leg_id(rid: str, leg: str) -> str:
    """A stable request ID for each part of a split order, so a resend reuses the same IDs."""
    return str(uuid.uuid5(uuid.UUID(rid), leg))


def _prior(user_id: str, rid: str):
    """How an earlier open with this request ID ended: None (never sent), "sent" (accepted, or the answer unknown),
    or "refused" (eToro answered with a refusal, so nothing was placed)."""
    try:
        rows = (_db().table("demo_trade_actions").select("status").eq("user_id", user_id).eq("request_id", rid)
                .eq("action", "open").limit(1).execute().data or [])
    except Exception as exc:
        raise LabError("not_recorded", 503) from exc
    if not rows:
        return None
    st = rows[0].get("status")
    return "refused" if isinstance(st, int) and 400 <= st < 500 else "sent"


def _fresh_id(user_id: str, rid: str, leg: str) -> tuple[str, bool]:
    """The request ID to send this part under, and whether it was already sent: the same ID again (never sent
    twice), or, after eToro clearly refused it, the next retry ID (up to three retries)."""
    for n in range(4):
        cand = rid if (leg == "all" and n == 0) else _leg_id(rid, leg if n == 0 else f"{leg}:{n}")
        seen = _prior(user_id, cand)
        if seen is None:
            return cand, False
        if seen == "sent":
            return cand, True
    raise LabError("too_many_retries")


def send_plan(user_id: str, plan: dict, price: float, symbol: str, kind: str | None = None) -> dict:
    """Send a ticket's entry orders to the demo account. Every number is checked here, whatever the page sent
    (security and trader reviews, 21 Dec 2026):
    - the side; 1 to 5 orders; each with the page's own request ID;
    - prices against eToro's own live price (the ask for a buy, the bid for a short), or today's close when eToro
      gives none: each price within half of it; an order at or past it goes at market, and must be within 1% of it;
    - each safety exit past its order's price and the live price, no more than half the price away; a take profit
      on the other side of both;
    - the loss at the safety exits within the boldest risk setting of the demo capital, and the demo account's open
      risk (waiting orders included) within the 5% total; the total within the demo cash; no leverage;
    - no new orders while orders in this asset are still waiting, unless the member said so (plan["more"]).
    eToro can't sell part of a position at a price, so each order is sent as two: a third with take profit 1 and
    two thirds without (they trail by hand), unless a part would be under eToro's $10, when it goes whole; a Bareboat
    ticket (plan["whole"]) sends each order whole with the take profit the member typed. The member's setting
    plan["split"] can instead send each order whole: "all" with take profit 1, "none" without any. Each part
    is claimed with its own stable request ID before it is sent, so a resend never opens it twice."""
    side = plan.get("side")
    if side not in ("long", "short"):
        raise LabError("bad_side")
    orders = plan.get("orders") or []
    if not isinstance(orders, list) or not 1 <= len(orders) <= TICKET_MAX_ORDERS:
        raise LabError("bad_orders")
    st = ticket_state(user_id, symbol, kind, fresh=True)
    inst = st.get("instrument")
    if not inst:
        raise LabError("no_instrument")
    live = st.get("live") or {}
    fresh_quote = False
    try:
        when = datetime.fromisoformat(str(live.get("at")).replace("Z", "+00:00")) if live.get("at") else None
        fresh_quote = bool(when and (datetime.now(timezone.utc) - when).total_seconds() < LIVE_MAX_AGE)
    except ValueError:
        fresh_quote = False
    quote = (live.get("ask") if side == "long" else live.get("bid")) if fresh_quote else None
    ref = quote or price                              # waiting orders may be checked against today's close
    if not (ref and math.isfinite(ref) and ref > 0):
        raise LabError("no_price", 503)
    sign = 1 if side == "long" else -1
    clean = []
    for o in orders:
        o = o or {}
        p = _num(o.get("price"), "price", ref * 0.5, ref * 1.5)
        amt = _num(o.get("amount"), "amount", MIN_ORDER_USD)
        stop = _num(o.get("stop"), "stop", 0)
        tp = _num(o.get("target"), "target", 0)
        if not p or not amt:
            raise LabError("bad_price")
        at_market = sign * (p - ref) >= -ref * 0.001
        if at_market and not quote:
            raise LabError("no_live_price", 503)          # a market order needs eToro's own price now (security, 21 Dec)
        if at_market and abs(p / ref - 1) > MARKET_BAND:
            raise LabError("bad_price")                   # past the live price by more than 1%: plan again
        if not stop or sign * (p - stop) <= 0 or sign * (ref - stop) <= 0 or abs(p - stop) / p > 0.5:
            raise LabError("bad_stop")
        if tp and (sign * (tp - p) <= 0 or sign * (tp - ref) <= 0 or abs(tp / ref - 1) < TARGET_GAP):   # 0.2% past the price (security, 21 Dec)
            raise LabError("bad_target")
        clean.append({"price": _tick(ref if at_market else p), "amount": round(amt, 2), "stop": _tick(stop), "target": _tick(tp),
                      "market": at_market, "rid": _strict_rid(o.get("requestId"))})
    if len({o["rid"] for o in clean}) != len(clean):
        raise LabError("bad_request_id")
    if st.get("orders") and not plan.get("more"):
        raise LabError("orders_waiting", 409)
    if sum(o["amount"] for o in clean) > (st.get("cash") or 0) + 0.01:
        raise LabError("over_cash")
    capital = st.get("capital") or 0
    loss = sum(o["amount"] / o["price"] * abs(o["price"] - o["stop"]) for o in clean)
    if not capital or loss / capital * 100 > RISK_MAX_PCT:
        raise LabError("over_risk")
    if ((st.get("risk_usd") or {}).get("total", 0) + loss) / capital * 100 > TOTAL_RISK_MAX_PCT:
        raise LabError("over_limit")
    if kind == "crypto" and ((st.get("risk_usd") or {}).get("crypto", 0) + loss) / capital * 100 > CLUSTER_RISK_MAX_PCT:
        raise LabError("over_limit")                      # crypto moves together: 3% for all of it
    if sum(o["amount"] for o in clean) / capital * 100 > POSITION_MAX_PCT + 0.5:
        raise LabError("over_size")
    # what happens at take profit 1, from Settings › Trading (Angus, 23 Dec 2026); Bareboat sends as typed
    split = plan.get("split") if plan.get("split") in ("third", "all", "none") and not plan.get("whole") else "third"
    out = []
    stop_all = False
    for i, o in enumerate(clean):
        third = round(o["amount"] / 3, 2)
        if split == "none":                               # the member's setting: no take profit, it all trails
            legs = [("all", o["amount"], None)]
        elif split == "all":                              # the member's setting: it all closes at take profit 1
            legs = [("all", o["amount"], o["target"] or None)]
        else:
            legs = ([("tp", third, o["target"]), ("rest", round(o["amount"] - third, 2), None)]
                    if o["target"] and third >= MIN_ORDER_USD and not plan.get("whole")
                    else [("all", o["amount"], o["target"] or None)])          # Bareboat: as typed, the whole order
        res = {"n": i + 1, "ok": True, "legs": []}
        for leg, amt, tp in legs:
            if stop_all:
                res["ok"] = False
                res["legs"].append({"leg": leg, "ok": False, "error": "not_sent"})
                continue
            rid, done = _fresh_id(user_id, o["rid"], leg)
            if not done and len(legs) == 1 and any(_fresh_id(user_id, o["rid"], part)[1] for part in ("tp", "rest")):
                done = True                              # sent before as two parts (another split): never again whole (code review)
            elif not done and leg in ("tp", "rest") and _fresh_id(user_id, o["rid"], "all")[1]:
                done = True                              # sent before whole: never again as parts
            if done:                                     # this part went before: never send it again
                res["legs"].append({"leg": leg, "ok": True, "again": True, "check": True, "rid": rid})
                continue
            ask = {"transaction": "buy" if side == "long" else "sell", "instrumentId": inst["id"], "amount": amt,
                   "leverage": 1, "orderType": "mkt" if o["market"] else "mit", "triggerRate": None if o["market"] else o["price"],
                   "stopLossRate": o["stop"], "takeProfitRate": tp, "symbol": inst["symbol"], "requestId": rid,
                   "note": f"trade ticket · order {i + 1} of {len(clean)} · {leg}"}
            try:
                got = place(user_id, ask)
                ok = got["status"] < 400
                reply = got.get("reply") if isinstance(got.get("reply"), dict) else {}
                res["legs"].append({"leg": leg, "ok": ok, "refused": not ok, "said": "" if ok else _said(got["reply"]),
                                    "rid": rid, "order_id": reply.get("orderId") if ok else None})
            except LabError as exc:
                row = {"leg": leg, "ok": False, "error": str(exc)}
                if str(exc) == "already_sent":           # sent before: say whether eToro has it
                    try:
                        found = lookup_reference(user_id, rid).get("reply") or {}
                        row.update(ok=bool(found.get("orderId") or found.get("orders") or found.get("positions")))
                    except LabError:
                        pass
                res["legs"].append(row)
                if str(exc) == "unreachable":
                    row["check"] = True                   # it may have gone through: look on eToro before sending again
                if str(exc) == "not_recorded" or exc.status in (401, 429, 502, 503):
                    stop_all = True                      # the account or eToro is refusing: send no more
            res["ok"] = res["ok"] and res["legs"][-1]["ok"]
        res["refused"] = any(l.get("refused") for l in res["legs"]) and not any(l["ok"] for l in res["legs"])
        out.append(res)
    _STATE.pop((user_id, str(symbol).upper(), kind), None)
    sent = [{"price": o["price"], "amount": o["amount"], "stop": o["stop"], "target": o["target"], "market": o["market"],
             "rid": o["rid"]} for o in clean]
    return {"instrument": inst, "orders": out, "sent": sent, "live": ref}


TARGET_GAP = 0.002          # a take profit at least 0.2% past today's price (security review, 21 Dec 2026)


def set_target(user_id: str, position_id: int, target: float | None, symbol: str, kind: str | None = None) -> dict:
    """Set, change or remove a demo position's take profit (Angus, 21 Dec 2026). It only ever closes the position in
    profit, so any price on the profit side of today's (checked here against eToro's own position) is allowed; none
    removes it."""
    import tradelog

    pos = next((p for p in portfolio(user_id)["positions"] if isinstance(p, dict)
                and str(p.get("positionID")) == str(int(position_id))), None)
    if not pos:
        raise LabError("bad_position")
    inst = instrument_for(user_id, symbol, kind)
    if not inst or int(pos.get("instrumentID") or 0) != inst["id"]:
        raise LabError("bad_position")                      # the position must be the asset the page is about
    row = tradelog.etoro_open_positions([pos])[0]
    cur, short = row["current_price"], row["direction"] == "short"
    if target is None:
        got = edit(user_id, int(position_id), {"clearTakeProfit": True, "instrumentId": pos.get("instrumentID"), "symbol": symbol})
    else:
        tp = _tick(_num(target, "target", 0))              # rounded the way eToro quotes it (QA)
        gap = cur * TARGET_GAP if cur else 0                # a take profit a hair past the price would close it at once
        if not cur or not tp or (short and not tp < cur - gap) or (not short and not tp > cur + gap):
            raise LabError("target_side")
        got = edit(user_id, int(position_id), {"takeProfitRate": tp, "instrumentId": pos.get("instrumentID"), "symbol": symbol})
    _STATE.pop((user_id, str(symbol).upper(), kind), None)
    return got


def move_closer(user_id: str, position_id: int, stop: float, symbol: str, kind: str | None = None, note: str = "") -> dict:
    """Move a demo position's safety exit closer, never further away (checked here against eToro's own position and
    its current price, whatever the page sent)."""
    import tradelog

    stop = _tick(_num(stop, "stop", 0))                    # rounded the way eToro quotes it (QA)
    pos = next((p for p in portfolio(user_id)["positions"] if isinstance(p, dict)
                and str(p.get("positionID")) == str(int(position_id))), None)
    if not pos or not stop:
        raise LabError("bad_position")
    row = tradelog.etoro_open_positions([pos])[0]
    cur, old, short = row["current_price"], row["stop_loss"], row["direction"] == "short"
    if not cur or (short and not (stop > cur and (not old or stop < old))) or (not short and not (stop < cur and (not old or stop > old))):
        raise LabError("not_closer")
    got = edit(user_id, int(position_id), {"stopLossRate": stop, "instrumentId": pos.get("instrumentID"), "symbol": symbol, "note": note})
    _STATE.pop((user_id, str(symbol).upper(), kind), None)
    return got
