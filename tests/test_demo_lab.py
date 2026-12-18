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
    monkeypatch.setattr(lab, "record", lambda *a, **k: logged.append(k))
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
