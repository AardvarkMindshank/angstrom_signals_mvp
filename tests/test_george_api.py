"""🧭 What George's page may write and to whom it answers (service/app.py /george/*, service/george.py)."""
import json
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


@pytest.fixture
def web(monkeypatch):
    who, wrote = {"now": Who()}, []
    A.app.dependency_overrides[A.member] = lambda: who["now"]
    for c in (A._george_mine, A._george_cases):
        c.data.clear()
    monkeypatch.setattr(george, "mine", lambda db, uid: book(uid))
    monkeypatch.setattr(george, "settle", lambda uid, have: 0)
    monkeypatch.setattr(george, "case", lambda db, key, style, candles=None, readings=False: ({"ok": True, "case": None, "pictures": {}}, {"b": 1}))
    monkeypatch.setattr(george, "position", lambda have, hid, base, shown: {**shown, "risk": {"line": "exits", "now": 1}})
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
    for path in ("/george/positions", "/george/decisions", "/george/position?id=x"):
        assert c.get(path).status_code == 403
    assert c.post("/george/decide", json={"request_id": RID, "what": "dismissed", "id": HID}).status_code == 403 and c.post("/george/undo/1").status_code == 403


def test_the_shared_answers_hold_nothing_of_the_member(web):
    c, _w, _ = web
    c.get("/george/position", params={"id": HID})
    kept = str(A._george_cases.data)
    assert "u1" not in kept and HID[:36] not in kept and "risk" not in kept


def test_george_says_nothing_about_a_position(web):
    c, _w, wrote = web
    got = c.get("/george/position", params={"id": HID}).json()
    assert got["case"] is None and "advice" not in got
    ask = {"request_id": RID, "what": "acted", "id": HID, "exit": 120}
    assert c.post("/george/decide", json=ask).json()["detail"] == "nothing_to_do" and not wrote
    assert c.post("/george/decide", json={**ask, "what": "sell"}).status_code == 422 and c.post("/george/decide", json={**ask, "words": "x" * 1001}).status_code == 422


def test_what_still_stands():
    now = datetime(2026, 12, 30, 9, tzinfo=timezone.utc)
    x = {"id": 1, "subject": "idea", "what": "dismissed", "created_at": "2026-12-24T09:00:00+00:00", "breakout_at": "2026-12-24T00:00:00+00:00", "advice": {"name": "X"}}
    on = lambda **k: george.told([{**x, **k}], now)[0]["stands"]                       # noqa: E731
    assert on() and not on(undone_at="2026-12-25T00:00:00+00:00") and not on(breakout_at="2026-12-18T00:00:00+00:00")
    assert on(what="acted", created_at="2026-12-20T00:00:00+00:00") and not on(what="acted", created_at="2026-12-10T00:00:00+00:00")
    assert on(what="acted", done_at="2026-12-30T01:00:00+00:00") and not on(what="acted", done_at="2026-12-28T01:00:00+00:00")


def test_the_ideas_are_read_through_the_real_route(web, monkeypatch):
    """30 Dec 2026: the route used a module it never imported, so the live page could never read its ideas, and no test asked it."""
    from service import crowding

    c, who, _ = web
    A._george_ideas.data.clear()
    doc = {"v": 1, "markets": {"equity": {"market": "equity", "status": "ok", "as_of": "2026-12-29T21:00:00+00:00", "ideas": [{"key": "Stock|X"}], "counts": {}}}}
    store = type("S", (), {"from_": lambda s, _b: s, "download": lambda s, _f: json.dumps(doc).encode()})()
    monkeypatch.setattr(crowding, "_db", lambda: type("D", (), {"storage": store})())
    got = c.get("/george/ideas")
    assert got.status_code == 200 and got.json()["markets"]["equity"]["ideas"] == [{"key": "Stock|X"}] and got.json()["markets"]["crypto"]["status"] == "never"
    A._george_ideas.data.clear()
    monkeypatch.setattr(crowding, "_db", lambda: None)
    got = c.get("/george/ideas")
    assert got.status_code == 502 and got.json()["detail"] == "ideas AttributeError"          # the page shows this code
    who["now"] = Who(admin=False)
    assert c.get("/george/ideas").status_code == 403


def test_an_owner_check_that_fails_is_asked_again_and_is_not_a_refusal(web, monkeypatch):
    c, who, _ = web
    monkeypatch.setattr(A.time, "sleep", lambda s: None)
    asked = []

    def once_down(times):
        def run(_q):
            asked.append(1)
            if len(asked) <= times:
                raise TimeoutError("x")
            return type("R", (), {"data": True})()
        return type("D", (), {"rpc": lambda _s, *_a: type("Q", (), {"execute": run})()})()
    who["now"].db = once_down(1)
    assert c.get("/george/position", params={"id": HID}).status_code == 200
    asked.clear()
    who["now"].db = once_down(9)
    got = c.get("/george/position", params={"id": HID})
    assert got.status_code == 503 and got.json()["detail"] == "owner TimeoutError" and len(asked) == 2


def test_health_says_since_when():
    got = TestClient(A.app).get("/health").json()
    assert datetime.fromisoformat(got["started"]) <= datetime.fromisoformat(got["at"])


def test_every_failed_read_carries_a_code(web, monkeypatch):
    """A bare 500 reaches the browser without its headers and reads as a dropped connection."""
    c, _w, _ = web

    def broken(*_a, **_k):
        raise RuntimeError("private words")
    monkeypatch.setattr(george, "mine", broken)
    monkeypatch.setattr(george, "positions", broken)
    for path, code in (("/george/positions", "positions RuntimeError"), ("/george/decisions?fresh=1", "decisions RuntimeError")):
        got = c.get(path)
        assert got.status_code == 502 and got.json() == {"detail": code}
