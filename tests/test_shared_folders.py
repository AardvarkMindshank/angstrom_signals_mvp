"""A member can write their own settings, so nothing in them may reach the shared folder or stop other members' jobs."""
from datetime import datetime, timezone

import briefing
import member_settings
import run_briefings
from service import nda_page


def test_only_a_token_of_our_own_shape_names_a_folder():
    for bad in ("general", "general/", "../general", "", None, 5, "a" * 23, "a" * 24 + "\n"):
        assert briefing.settings_of({"briefing": {"token": bad}})["token"] == ""
    good = briefing.new_token()
    assert briefing.settings_of({"briefing": {"token": good}})["token"] == good


def test_one_members_odd_settings_stop_nobody_else(monkeypatch):
    rows = [{"user_id": "odd", "settings": {"briefing": {"minutes": "abc"}}}, {"user_id": "list", "settings": [1]},
            {"user_id": "ok", "settings": {"briefing": {"token": briefing.new_token(), "zone": "UTC", "hour": 1}}}]
    monkeypatch.setattr(run_briefings, "_prefs", lambda db: rows)
    monkeypatch.setattr(run_briefings, "recently_active", lambda db, now: {"odd", "ok"})
    monkeypatch.setattr(run_briefings, "_meta", lambda db, token: {})
    monkeypatch.setattr(briefing, "plan_of", lambda db, uid: "pro")
    monkeypatch.setattr(briefing, "personal_allowed", lambda plan: True)
    got = run_briefings.due_rows(None, datetime(2027, 1, 1, 8, tzinfo=timezone.utc))
    assert [p["user_id"] for p in got] == ["ok"]


def test_a_failed_nda_check_is_never_an_answer(monkeypatch):
    monkeypatch.setattr(nda_page.nd, "current", lambda: {"version": "1"})
    monkeypatch.setattr(nda_page.nd, "status", lambda db, n: None)
    assert nda_page.info(None, "t") == {"needed": False, "unknown": True}


def test_settings_that_are_not_a_list_of_names_are_treated_as_empty():
    class Q:
        def __getattr__(self, name): return lambda *a, **k: self
        def execute(self): return type("R", (), {"data": [{"settings": [1]}]})()
    class DB:
        def table(self, name): return Q()
        def rpc(self, name, args):
            assert args["p_was"] == {"a": None}
            return type("C", (), {"execute": lambda s: type("R", (), {"data": {"a": 2}})()})()
    assert member_settings.change(DB(), "u", lambda now: {"a": 2}) == {"a": 2}
