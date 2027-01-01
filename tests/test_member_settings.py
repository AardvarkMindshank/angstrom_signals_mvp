"""Settings and funnels are never saved over newer work (1 Jan 2027)."""
import pytest

import member_settings
from service import funnels_page


class _Db:
    """One member's settings, with settings_put's rule (sql/2027-02-16): refused when a named setting changed since it was read."""
    def __init__(self, settings, meanwhile=None):
        self.s, self.meanwhile, self.calls = settings, list(meanwhile or []), []

    def table(self, _): return self
    def select(self, *_): return self
    def eq(self, *_): return self
    def limit(self, *_): return self

    def rpc(self, name, args):
        self.calls.append((name, args))
        if self.meanwhile:
            self.s = {**self.s, **self.meanwhile.pop(0)}
        ok = all(self.s.get(k) == v for k, v in args["p_was"].items())
        if ok:
            self.s = {**self.s, **args["p_set"]}
        self.result = dict(self.s) if ok else None
        self.done = True
        return self

    def execute(self):
        data = self.result if getattr(self, "done", False) else [{"settings": dict(self.s)}]
        self.done = False
        return type("R", (), {"data": data})


def test_only_the_named_settings_change():
    db = _Db({"language": "th", "briefing_state": {"made": "a", "n": 1}}, meanwhile=[{"language": "de"}])
    member_settings.change(db, "u", lambda now: {"briefing_state": {**now["briefing_state"], "n": 2}}, job=True)
    assert db.s == {"language": "de", "briefing_state": {"made": "a", "n": 2}} and db.calls[0][1]["p_user"] == "u"


def test_a_setting_changed_meanwhile_is_read_and_worked_out_again():
    db = _Db({"b": {"x": 1}}, meanwhile=[{"b": {"x": 1, "y": 5}}])
    member_settings.change(db, "u", lambda now: {"b": {**now["b"], "x": 2}})
    assert db.s == {"b": {"x": 2, "y": 5}} and len(db.calls) == 2


def test_it_gives_up_out_loud():
    with pytest.raises(RuntimeError):
        member_settings.change(_Db({"b": 0}, meanwhile=[{"b": i} for i in range(1, 9)]), "u", lambda now: {"b": 99})


def test_a_funnel_changed_elsewhere_is_refused(monkeypatch):
    import funnel_editor
    import funnel_spec
    import funnel_view

    monkeypatch.setattr(funnel_spec, "validate", lambda f: ([], []))
    monkeypatch.setattr(funnel_editor, "save_args", lambda f: {"p_id": f.get("id"), **({"p_name": f["name"]} if "name" in f else {})})
    there = {"id": "x", "name": "theirs"}
    monkeypatch.setattr(funnel_view, "load_funnels", lambda db, uid: [there])
    seen = []

    class Db:
        def rpc(self, name, args):
            seen.append((name, args)); return self
        def execute(self): raise RuntimeError("{'message': 'changed_elsewhere'}")
    got = funnels_page.save(Db(), "u", {"id": "x", "updated_at": "2027-01-01T00:00:00+00:00"}, "en")
    assert got["status"] == "changed" and seen == [("funnel_save_opened", {"p_id": "x", "p_opened": "2027-01-01T00:00:00+00:00"})]
    funnels_page.save(Db(), "u", {"id": None, "updated_at": "2027-01-01T00:00:00+00:00"}, "en")
    assert seen[1][0] == "funnel_save"
    there.pop("name")                         # what is stored is what was sent: our own save, whose answer was lost
    assert funnels_page.save(Db(), "u", {"id": "x", "updated_at": "2027-01-01T00:00:00+00:00"}, "en")["status"] == "ok"
