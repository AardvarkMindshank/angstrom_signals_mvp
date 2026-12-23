"""🧪 The eToro demo trading lab (service/etoro_demo.py): demo endpoints only, and trading needs two-step."""
import base64
import json

import pytest

from service import etoro_demo as lab


def test_every_trading_path_is_a_demo_path():
    for name, path in lab.DEMO_PATHS.items():
        assert "/demo/" in path, name
    assert "/demo/" not in lab.SEARCH and "trading" not in lab.SEARCH          # market data only


def test_a_real_account_path_is_refused_before_any_call(monkeypatch):
    called = []
    monkeypatch.setattr(lab.requests, "request", lambda *a, **k: called.append(a))
    with pytest.raises(lab.LabError) as e:
        lab._call("POST", "/v2/trading/execution/orders", {"api_key": "a", "user_key": "b"}, body={})
    assert str(e.value) == "demo_only" and not called


def _token(aal):
    head = base64.urlsafe_b64encode(b'{"alg":"none"}').decode().rstrip("=")
    body = base64.urlsafe_b64encode(json.dumps({"sub": "u", "aal": aal}).encode()).decode().rstrip("=")
    return f"{head}.{body}.sig"


def test_trading_needs_a_two_step_sign_in():
    pytest.importorskip("fastapi")          # the data service's own packages (not installed in the main test job)
    from fastapi import HTTPException

    from service.app import Member, two_step

    with pytest.raises(HTTPException) as e:
        two_step(Member("u", None, _token("aal1")))
    assert e.value.status_code == 403 and e.value.detail == "two_step"
    two_step(Member("u", None, _token("aal2")))                                   # passes


def test_an_order_is_checked_before_it_is_sent(monkeypatch):
    monkeypatch.setattr(lab, "keys_for", lambda uid: {"api_key": "a", "user_key": "b"})
    sent = {}

    class R:
        status_code = 200

        def json(self):
            return {"orderId": 7, "token": "t"}

    monkeypatch.setattr(lab.requests, "request", lambda m, url, **k: sent.update(m=m, url=url, body=k["json"], h=k["headers"]) or R())
    monkeypatch.setattr(lab, "record", lambda *a, **k: None)
    monkeypatch.setattr(lab, "claim", lambda *a, **k: 1)
    monkeypatch.setattr(lab, "settle", lambda *a, **k: None)
    monkeypatch.setattr(lab, "_touch", lambda *a, **k: None)
    with pytest.raises(lab.LabError):
        lab.place("u", {"transaction": "buy", "instrumentId": 100000, "amount": 50, "units": 1})   # both
    with pytest.raises(lab.LabError):
        lab.place("u", {"transaction": "buy", "instrumentId": 100000, "amount": 50, "orderType": "mit"})  # no trigger
    rid = "3f1c2a7e-5b2d-4c1e-9a7b-2d1e0f9c8b7a"
    out = lab.place("u", {"transaction": "buy", "instrumentId": 100000, "amount": 50, "leverage": 2,
                          "stopLossRate": 40000, "stopLossType": "trailing", "takeProfitRate": 60000, "requestId": rid})
    assert sent["url"].endswith("/v2/trading/execution/demo/orders") and sent["m"] == "POST"
    assert sent["body"] == {"action": "open", "transaction": "buy", "instrumentId": 100000, "orderType": "mkt",
                            "leverage": 2, "amount": 50.0, "orderCurrency": "usd", "stopLossRate": 40000.0,
                            "stopLossType": "trailing", "takeProfitRate": 60000.0}
    assert sent["h"]["x-request-id"] == rid and out["requestId"] == rid


def test_close_sends_the_documented_body(monkeypatch):
    """eToro's fixed close (18 Dec 2026): InstrumentID, and UnitsToDeduct only for a partial close."""
    sent, logged = [], []
    monkeypatch.setattr(lab, "keys_for", lambda u: {"api_key": "a", "user_key": "b"})
    monkeypatch.setattr(lab, "_call", lambda m, path, keys, body=None, params=None, request_id=None:
                        (sent.append((m, path, body)), (200, {"orderForClose": {"orderID": 7}}, request_id))[1])
    monkeypatch.setattr(lab, "claim", lambda *a, **k: 1)
    monkeypatch.setattr(lab, "settle", lambda *a, **k: logged.append(k))
    monkeypatch.setattr(lab, "_touch", lambda *a: None)
    lab.close("u", 123, {"instrumentId": 1001, "units": None})
    lab.close("u", 123, {"instrumentId": 1001, "units": "2.5"})
    assert sent[0] == ("POST", "/v1/trading/execution/demo/market-close-orders/positions/123", {"InstrumentID": 1001})
    assert sent[1][2] == {"InstrumentID": 1001, "UnitsToDeduct": 2.5}
    assert "/demo/" in sent[0][1] and len(sent) == 2 and logged[0]["order_id"] == 7


def test_close_refuses_bad_numbers_before_calling(monkeypatch):
    monkeypatch.setattr(lab, "keys_for", lambda u: {"api_key": "a", "user_key": "b"})
    monkeypatch.setattr(lab, "_call", lambda *a, **k: pytest.fail("called eToro"))
    for o, pid in (({"instrumentId": 1001, "units": "nan"}, 1), ({"instrumentId": 1001, "units": "inf"}, 1),
                   ({"instrumentId": 1001}, 0)):
        with pytest.raises(lab.LabError):
            lab.close("u", pid, o)


# ---- never twice, never unrecorded, leverage capped (security review, 19 Dec 2026) ---------------------------------

class _Q:
    def __init__(self, db, table):
        self.db, self.table, self.op, self.row, self.filters = db, table, "select", None, {}

    def select(self, *_):
        self.op = "select"
        return self

    def insert(self, row):
        self.op, self.row = "insert", row
        return self

    def update(self, row):
        self.op, self.row = "update", row
        return self

    def eq(self, k, v):
        self.filters[k] = v
        return self

    def limit(self, _):
        return self

    def execute(self):
        class D:
            pass
        d = D()
        if self.db.fail == self.op:
            raise RuntimeError("database down")
        if self.op == "select":
            d.data = [r for r in self.db.rows if all(r.get(k) == v for k, v in self.filters.items())]
        elif self.op == "insert":
            if any(r["request_id"] == self.row["request_id"] and r["action"] == self.row["action"] for r in self.db.rows):
                raise RuntimeError('duplicate key value violates unique constraint "23505"')
            self.row = {**self.row, "id": len(self.db.rows) + 1}
            self.db.rows.append(self.row)
            d.data = [self.row]
        else:
            for r in self.db.rows:
                if r["id"] == self.filters.get("id"):
                    r.update(self.row)
            d.data = []
        return d


class _Db:
    def __init__(self, fail=None):
        self.rows, self.fail = [], fail

    def table(self, name):
        return _Q(self, name)


def _lab(monkeypatch, db):
    monkeypatch.setattr(lab, "_db", lambda: db)
    monkeypatch.setattr(lab, "keys_for", lambda uid: {"api_key": "a", "user_key": "b"})
    monkeypatch.setattr(lab, "_touch", lambda *a, **k: None)
    calls = []

    class R:
        status_code = 200

        def json(self):
            return {"orderId": 7}

    monkeypatch.setattr(lab.requests, "request", lambda m, url, **k: calls.append(url) or R())
    return calls


RID = "11111111-1111-4111-8111-111111111111"
ORDER = {"transaction": "buy", "instrumentId": 100000, "amount": 50, "requestId": RID}


def test_an_order_is_recorded_before_it_is_sent_and_never_sent_twice(monkeypatch):
    db = _Db()
    calls = _lab(monkeypatch, db)
    lab.place("u", ORDER)
    assert len(calls) == 1 and db.rows[0]["status"] == 200 and db.rows[0]["order_id"] == 7
    with pytest.raises(lab.LabError) as e:
        lab.place("u", ORDER)                                   # the same request again: refused, nothing sent
    assert str(e.value) == "already_sent" and len(calls) == 1


def test_nothing_is_sent_when_the_record_cannot_be_saved(monkeypatch):
    calls = _lab(monkeypatch, _Db(fail="insert"))
    with pytest.raises(lab.LabError) as e:
        lab.place("u", ORDER)
    assert str(e.value) == "not_recorded" and not calls


def test_a_close_is_never_sent_twice(monkeypatch):
    db = _Db()
    calls = _lab(monkeypatch, db)
    o = {"instrumentId": 100000, "requestId": RID}
    lab.close("u", 55, o)
    with pytest.raises(lab.LabError):
        lab.close("u", 55, o)
    assert len(calls) == 1


def test_leverage_is_capped(monkeypatch):
    calls = _lab(monkeypatch, _Db())
    with pytest.raises(lab.LabError) as e:
        lab.place("u", {**ORDER, "leverage": lab.MAX_LEVERAGE + 1})
    assert str(e.value) == "bad_leverage" and not calls


# ---- 🎫 the trade ticket on the demo (send_plan, ticket_state) ----------------------------------------------------

RID = "11111111-1111-4111-8111-111111111111"


def _now_quote(bid, ask):
    from datetime import datetime, timezone
    return {"bid": bid, "ask": ask, "at": datetime.now(timezone.utc).isoformat()}


def _plan_env(monkeypatch, cash=10000.0, capital=100000.0, risk=0.0, waiting=None, live="now", prior=None):
    placed = []
    live = _now_quote(99.9, 100.1) if live == "now" else live
    st = {"instrument": {"id": 100000, "symbol": "BTC", "name": "Bitcoin"}, "live": live, "cash": cash, "capital": capital,
          "risk_usd": {"total": risk}, "orders": waiting or []}
    monkeypatch.setattr(lab, "ticket_state", lambda uid, sym, kind=None, fresh=False: st)
    monkeypatch.setattr(lab, "_prior", lambda uid, rid: (prior or {}).get(rid))
    monkeypatch.setattr(lab, "place", lambda uid, ask: placed.append(ask) or {"status": 200, "reply": {}, "requestId": ask["requestId"]})
    return placed


def _o(**kw):
    import uuid as _u
    return {"price": 95, "amount": 300, "stop": 85, "target": 120, "requestId": str(_u.uuid4()), **kw}


def test_the_ticket_plan_is_checked_again_on_the_server(monkeypatch):
    placed = _plan_env(monkeypatch)
    for bad, why in [(_o(stop=99), "bad_stop"), (_o(target=90), "bad_target"), (_o(price=40), "bad_price"),
                     (_o(amount=5), "bad_amount"), (_o(price=float("inf")), "bad_price"), (_o(stop=40), "bad_stop"),
                     (_o(price=104, stop=96), "bad_price"),          # a buy 4% above the market: plan again
                     (_o(requestId=""), "bad_request_id")]:
        with pytest.raises(lab.LabError) as e:
            lab.send_plan("u", {"side": "long", "orders": [bad]}, 100.0, "BTC")
        assert str(e.value) == why, why
    with pytest.raises(lab.LabError) as e:
        lab.send_plan("u", {"side": "long", "orders": [_o()] * 6}, 100.0, "BTC")
    assert str(e.value) == "bad_orders"
    with pytest.raises(lab.LabError) as e:                                         # more than the demo cash
        lab.send_plan("u", {"side": "long", "orders": [_o(amount=6000), _o(amount=6000)]}, 100.0, "BTC")
    assert str(e.value) == "over_cash"
    assert placed == []                                                             # nothing sent on any refusal


def test_the_server_keeps_the_risk_limits(monkeypatch):
    _plan_env(monkeypatch, capital=10000.0)
    with pytest.raises(lab.LabError) as e:                    # 3000 × 10/95 ≈ 316 lost = 3.2% of 10,000
        lab.send_plan("u", {"side": "long", "orders": [_o(amount=3000)]}, 100.0, "BTC")
    assert str(e.value) == "over_risk"
    _plan_env(monkeypatch, capital=10000.0, risk=450.0)
    with pytest.raises(lab.LabError) as e:                    # 450 open + 105 = 5.6% > 5%
        lab.send_plan("u", {"side": "long", "orders": [_o(amount=1000)]}, 100.0, "BTC")
    assert str(e.value) == "over_limit"
    _plan_env(monkeypatch, waiting=[{"order_id": 1}])
    with pytest.raises(lab.LabError) as e:
        lab.send_plan("u", {"side": "long", "orders": [_o()]}, 100.0, "BTC")
    assert str(e.value) == "orders_waiting"
    _plan_env(monkeypatch, live={"bid": 99.9, "ask": 100.1, "at": "2026-01-01T00:00:00Z"})   # an old quote isn't live
    with pytest.raises(lab.LabError) as e:
        lab.send_plan("u", {"side": "long", "orders": [_o(price=100, stop=90)]}, 100.0, "BTC")
    assert str(e.value) == "no_live_price"
    _plan_env(monkeypatch, cash=50000.0)
    with pytest.raises(lab.LabError) as e:                    # a quarter of capital in one position
        lab.send_plan("u", {"side": "long", "orders": [_o(amount=25000, stop=94)]}, 100.0, "BTC")
    assert str(e.value) == "over_size"
    assert lab.send_plan("u", {"side": "long", "orders": [_o()], "more": True}, 100.0, "BTC")["orders"][0]["ok"]


def test_the_ticket_splits_each_order_for_take_profit_1_and_uses_the_live_price(monkeypatch):
    placed = _plan_env(monkeypatch, live=_now_quote(99.5, 100.5))
    got = lab.send_plan("u", {"side": "long", "orders": [_o(price=100.4, amount=300, stop=88, requestId=RID), _o(amount=20)]}, 97.0, "BTC")
    assert [o["ok"] for o in got["orders"]] == [True, True]
    a, b, c = placed
    assert a["orderType"] == "mkt" and a["triggerRate"] is None                    # at eToro's ask: at market
    assert a["amount"] == 100 and a["takeProfitRate"] == 120 and b["amount"] == 200 and b["takeProfitRate"] is None
    assert a["stopLossRate"] == b["stopLossRate"] == 88 and a["leverage"] == 1
    assert a["requestId"] != RID and len({a["requestId"], b["requestId"]}) == 2    # a stable ID for each part
    assert c["orderType"] == "mit" and c["triggerRate"] == 95 and c["amount"] == 20 and c["takeProfitRate"] == 120  # under $30: whole
    again = []
    _plan_env(monkeypatch, live=_now_quote(99.5, 100.5), prior={a["requestId"]: "sent", b["requestId"]: "refused"})
    monkeypatch.setattr(lab, "place", lambda uid, ask: again.append(ask) or {"status": 200, "reply": {}, "requestId": ask["requestId"]})
    lab.send_plan("u", {"side": "long", "orders": [_o(price=100.4, amount=300, stop=88, requestId=RID)], "more": True}, 97.0, "BTC")
    assert [x["amount"] for x in again] == [200] and again[0]["requestId"] not in (a["requestId"], b["requestId"])  # only the refused part, new ID
    _plan_env(monkeypatch, live=_now_quote(99.5, 100.5))
    short = lab.send_plan("u", {"side": "short", "orders": [_o(price=105, amount=50, stop=115, target=None)]}, 100.0, "BTC")
    assert short["orders"][0]["ok"]


def test_the_ticket_reads_the_demo_account(monkeypatch):
    monkeypatch.setattr(lab, "keys_for", lambda uid: {"api_key": "a", "user_key": "b"})
    monkeypatch.setattr(lab, "instrument_for", lambda uid, sym, kind=None: {"id": 100000, "symbol": sym, "name": "Bitcoin"})
    monkeypatch.setattr(lab, "live_rate", lambda uid, iid: {"bid": 104, "ask": 105, "at": None})
    monkeypatch.setattr(lab, "_types", lambda keys, ids: {100000: "crypto", 1001: "other"})
    monkeypatch.setattr(lab, "portfolio", lambda uid: {"credit": 500.0, "orders": [
        {"orderID": 9, "instrumentID": 100000, "isBuy": True, "amount": 50, "rate": 90, "stopLossRate": 80}],
        "positions": [
            {"positionID": 1, "instrumentID": 100000, "isBuy": True, "openRate": 100, "units": 2, "amount": 200,
             "stopLossRate": 90, "leverage": 1, "unrealizedPnL": {"pnL": 10, "closeRate": 105}},
            {"positionID": 2, "instrumentID": 1001, "isBuy": True, "openRate": 50, "units": 2, "amount": 100,
             "stopLossRate": 0.01, "leverage": 1, "unrealizedPnL": {"pnL": 0, "closeRate": 50}}]})
    st = lab.ticket_state("u", "BTC", fresh=True)
    assert st["capital"] == 860.0 and st["cash"] == 500.0                         # positions 310 + the waiting order 50 + cash
    # 2×(105−90) + the no-stop one at its value + the waiting order's 50/90×10
    assert st["risk_usd"] == {"total": 135.56, "crypto": 35.56, "no_stop": 1} and st["live"]["ask"] == 105
    assert [h["position_id"] for h in st["holding"]] == ["1"] and st["holding"][0]["stop"] == 90
    assert [o["order_id"] for o in st["orders"]] == [9]


def test_the_demo_open_summary_has_the_trade_logs_shape(monkeypatch):
    """⛵ The Trade page's demo Open now: the Trade Log's open_now from the demo portfolio, cached, nothing saved."""
    from service import demo_journal, etoro_demo as lab
    import tradelog_sync

    demo_journal._OPEN.clear()
    pos = {"positionID": 7, "instrumentID": 1001, "isBuy": True, "openRate": 100, "amount": 500, "units": 5,
           "leverage": 1, "openDateTime": "2026-12-01T10:00:00Z", "unrealizedPnL": {"pnL": 50, "closeRate": 110}}
    monkeypatch.setattr(lab, "_db", lambda: object())
    monkeypatch.setattr(lab, "portfolio", lambda uid: {"positions": [pos], "credit": 1000})
    monkeypatch.setattr(lab, "keys_for", lambda uid: {"api_key": "x", "user_key": "y"})
    monkeypatch.setattr(demo_journal, "_instruments", lambda keys, ids: ({1001: {"symbolFull": "TSLA", "instrumentDisplayName": "Tesla", "instrumentTypeID": 5}}, {5: "Stocks"}))
    monkeypatch.setattr(tradelog_sync, "asset_keys_for", lambda db, i, t: {("stocks", "TSLA"): "Stock|TSLA"})
    calls = []
    monkeypatch.setattr(tradelog_sync.Inputs, "latest_many", lambda self, keys: calls.append(keys) or {"Stock|TSLA": {"regime": "trending_up"}})
    out = demo_journal.open_summary("u1")
    assert out["account"] == 1550 and out["rows"][0]["key"] == "Stock|TSLA" and out["rows"][0]["now"] == "up"
    assert out["rows"][0]["since"] == "2026-12-01T10:00:00Z"
    demo_journal.open_summary("u1")
    assert len(calls) == 1                                  # read once in 45 seconds


def test_the_take_profit_1_setting_sends_each_order_whole(monkeypatch):
    placed = _plan_env(monkeypatch, live=_now_quote(99.5, 100.5))
    lab.send_plan("u", {"side": "long", "split": "all", "orders": [_o(price=100.4, amount=300, stop=88, requestId=RID)]}, 97.0, "BTC")
    assert len(placed) == 1 and placed[0]["amount"] == 300 and placed[0]["takeProfitRate"] == 120
    placed = _plan_env(monkeypatch, live=_now_quote(99.5, 100.5))
    lab.send_plan("u", {"side": "long", "split": "none", "orders": [_o(price=100.4, amount=300, stop=88, requestId=RID)]}, 97.0, "BTC")
    assert len(placed) == 1 and placed[0]["amount"] == 300 and placed[0]["takeProfitRate"] is None
    placed = _plan_env(monkeypatch, live=_now_quote(99.5, 100.5))      # anything else: the default third
    lab.send_plan("u", {"side": "long", "split": "bogus", "orders": [_o(price=100.4, amount=300, stop=88, requestId=RID)]}, 97.0, "BTC")
    assert [p["amount"] for p in placed] == [100, 200]
