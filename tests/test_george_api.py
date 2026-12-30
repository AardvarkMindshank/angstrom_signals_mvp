"""🧭 What George's page may write and to whom it answers (service/app.py /george/*, service/george.py)."""
from datetime import datetime, timezone

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from service import app as A
from service import george

HID = "11111111-1111-1111-1111-111111111111|Stock|X|long"
RID = "22222222-2222-2222-2222-222222222222"


class Who:
    def __init__(self, uid="u1", admin=True):
        self.id, self.email, self.token, self.aal2 = uid, "a@b.c", "t", True
        self.db = type("D", (), {"rpc": lambda _s, *_a: type("Q", (), {"execute": lambda _q: type("R", (), {"data": admin})})()})()


def book(uid):
    h = {"id": HID, "key": "Stock|X", "side": "long", "style": "long", "connection": HID[:36], "positions": ["1"], "stops": [85], "no_stop": 0, "price": 130, "units": 40, "symbol": "X", "name": "X"}
    return {"positions": {"holdings": [h] if uid == "u1" else [], "platforms": [{"id": HID[:36]}]}, "decisions": []}


ADVICE = {"act": "raise", "reasons": ["trail"], "warnings": [], "facts": {"share_pct": 10}, "extra": {"price": 130, "new_exit": 118}, "amount": {"exit": 118, "from": 85}}


@pytest.fixture
def web(monkeypatch):
    who, wrote = {"now": Who()}, []
    A.app.dependency_overrides[A.member] = lambda: who["now"]
    for c in (A._george_mine, A._george_cases, A._george_bases):
        c.data.clear()
    monkeypatch.setattr(george, "mine", lambda db, uid: book(uid))
    monkeypatch.setattr(george, "settle", lambda uid, have: 0)
    monkeypatch.setattr(george, "case", lambda db, key, side, style, trade="open", readings=False: (({"ok": True, "case": {"score": 40, "questions": {}}}, {"b": 1}) if readings else {"ok": True, "case": {"score": 40, "questions": {}}}))
    monkeypatch.setattr(george, "position", lambda have, hid, base, shown: {**shown, "advice": ADVICE, "standing": None})
    monkeypatch.setattr(george, "decide", lambda uid, ask, row: wrote.append((uid, ask, row)) or {"ok": True, "id": 1})
    yield TestClient(A.app), who, wrote
    A.app.dependency_overrides.clear()


def test_another_members_holding_is_not_found_and_only_the_owner_gets_in(web):
    c, who, _ = web
    r = c.get("/george/position", params={"id": HID})
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    who["now"] = Who("u2")
    assert c.get("/george/position", params={"id": HID}).status_code == 404
    who["now"] = Who(admin=False)
    for path in ("/george/positions", "/george/decisions", "/george/position?id=x", "/george/case?key=Stock|X"):
        assert c.get(path).status_code == 403
    assert c.post("/george/decide", json={"request_id": RID, "what": "dismissed", "id": HID}).status_code == 403 and c.post("/george/undo/1").status_code == 403


def test_the_shared_answers_hold_nothing_of_the_member(web):
    c, _w, _ = web
    c.get("/george/position", params={"id": HID})
    kept = str(A._george_cases.data) + str(A._george_bases.data)
    assert "u1" not in kept and HID[:36] not in kept and "advice" not in kept


def test_a_decision_keeps_the_servers_own_advice(web):
    c, _w, wrote = web
    ask = {"request_id": RID, "what": "acted", "id": HID, "exit": 120, "agree": "partly", "words": "mine"}
    assert c.post("/george/decide", json=ask).status_code == 200
    uid, _a, row = wrote[0]
    assert uid == "u1" and row["action"] == "raise" and row["advice"]["exit"] == 120 and row["advice"]["reasons"] == ["trail"] and row["units_before"] == 40
    assert c.post("/george/decide", json={**ask, "exit": 80}).json()["detail"] == "further_away"
    assert c.post("/george/decide", json={**ask, "exit": 131}).json()["detail"] == "past_price"
    assert c.post("/george/decide", json={**ask, "what": "sell"}).status_code == 422 and c.post("/george/decide", json={**ask, "words": "x" * 1001}).status_code == 422
    assert c.post("/george/decide", json={"request_id": RID, "what": "snoozed", "id": HID}).json()["detail"] == "days"


def test_what_still_stands():
    now = datetime(2026, 12, 30, 9, tzinfo=timezone.utc)
    x = {"id": 1, "subject": "idea", "what": "dismissed", "created_at": "2026-12-24T09:00:00+00:00", "breakout_at": "2026-12-24T00:00:00+00:00", "advice": {"name": "X"}}
    on = lambda **k: george.told([{**x, **k}], now)[0]["stands"]                       # noqa: E731
    assert on() and not on(undone_at="2026-12-25T00:00:00+00:00") and not on(breakout_at="2026-12-18T00:00:00+00:00")
    assert on(what="acted", created_at="2026-12-20T00:00:00+00:00") and not on(what="acted", created_at="2026-12-10T00:00:00+00:00")
    assert on(what="acted", done_at="2026-12-30T01:00:00+00:00") and not on(what="acted", done_at="2026-12-28T01:00:00+00:00")
