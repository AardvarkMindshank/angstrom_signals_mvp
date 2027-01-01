"""MarketNavi's own funnels in the members' tables (funnel_runner.sync_provided, sql/2027-02-17)."""
import copy
import json
import re
from pathlib import Path

import pandas as pd

import funnel_runner as fr
import funnel_templates as ft
from test_funnel_runner import FUNNEL, UNIVERSE, Store, _evaluate

ROOT = Path(__file__).resolve().parents[1]


class Db(Store):
    def __init__(self, rows=()):
        super().__init__()
        self.rows = {r["id"]: r for r in rows}

    def provided_rows(self):
        return copy.deepcopy([r for r in self.rows.values() if r.get("owner_id") is None])

    def save_provided(self, fid, fields):
        if fid is None:
            fid = f"p{len(self.rows)}"
            self.rows[fid] = {"id": fid, "owner_id": None, "stages_version": 1}
        assert self.rows[fid]["owner_id"] is None
        self.rows[fid].update(json.loads(json.dumps(fields)))       # as the database gives it back
        return fid


def test_all_seven_swing_and_long_term_funnels_run_and_nothing_else():
    keys = set(ft.running_funnels())
    assert {k.split(":")[0] for k in keys} == {"crypto-trend-follower", "crypto-breakout", "crypto-pullback", "shares-market-leaders",
                                               "shares-pullback", "shares-52-week-high", "equity-breakout"}
    assert len(keys) == 13 and "shares-pullback:short" not in keys


NOW = pd.Timestamp("2026-11-10 00:20", tz="UTC")
quiet = lambda *_: None


def test_sync_writes_once_and_only_a_changed_check_starts_again(monkeypatch):
    db = Db()
    got = fr.sync_provided(db, quiet)
    assert len(got) == 13 and len(db.rows) == 13 and all(f["id"] and f["stages"] for f in got)
    db.save_provided = lambda *_: 1 / 0                              # nothing to write the second time
    assert len(fr.sync_provided(db, quiet)) == 13
    del db.save_provided
    want = fr.provided_wanted()
    row = next(r for r in db.rows.values() if r["provided_key"] == "crypto-breakout:long")
    monkeypatch.setattr(fr, "provided_wanted", lambda: {**want, "crypto-breakout:long": {**want["crypto-breakout:long"], "name": "New name"}})
    fr.sync_provided(db, quiet)
    assert row["name"] == "New name" and row["stages_version"] == 1
    short = {**want["crypto-breakout:long"], "stages": want["crypto-breakout:long"]["stages"][:1]}
    monkeypatch.setattr(fr, "provided_wanted", lambda: {**{k: v for k, v in want.items() if k != "crypto-pullback:long"}, "crypto-breakout:long": short})
    assert len(fr.sync_provided(db, quiet)) == 12 and row["stages_version"] == 2
    assert next(r for r in db.rows.values() if r["provided_key"] == "crypto-pullback:long")["paused"] is True


def test_a_change_in_the_code_that_settles_a_set_starts_again_too(monkeypatch):
    db = Db()
    fr.sync_provided(db, quiet)
    real = fr.stage_doc
    monkeypatch.setattr(fr, "stage_doc", lambda f, s: {**real(f, s), "holds": {"closes": 9}})
    import what_followed
    monkeypatch.setattr(what_followed, "logic_hash", lambda doc: fr._sha(doc))
    fr.sync_provided(db, quiet)
    assert all(r["stages_version"] == 2 for r in db.rows.values())


def test_they_do_not_start_when_members_used_up_the_time(monkeypatch):
    clock, ran, db = [0.0], [], Db()
    monkeypatch.setattr(fr, "run_funnel", lambda store, f, *a, **k: ran.append(f["id"]) or clock.__setitem__(0, 40 * 60.0) or {})
    fr.run_all(db, None, now=NOW, log=quiet, clock=lambda: clock[0])
    assert ran == ["f1"]


class Q:
    """A table as the admin line asks for it."""
    def __init__(self, rows, count=0):
        self.rows, self.n = rows, count

    def __getattr__(self, _name):
        return lambda *a, **k: self

    def eq(self, col, v):
        return Q([r for r in self.rows if r.get(col, v) == v], self.n)

    def execute(self):
        return type("R", (), {"data": self.rows, "count": self.n})()


def _line(db, runs, reached=0):
    import admin_watch

    tables = {"funnels": Q(list(db.rows.values())), "funnel_runs": Q(runs), "funnel_coins": Q([], reached), "set_answers": Q([], 4500)}
    return admin_watch.provided_line(type("D", (), {"table": lambda _s, n: tables[n]})(), NOW + pd.Timedelta(hours=1))


def test_the_admin_line_says_what_is_wrong():
    db = Db()
    fr.sync_provided(db, quiet)
    ids = {r["provided_key"]: r["id"] for r in db.rows.values()}
    runs = [{"funnel_id": i, "stage": 0, "cutoff": "2026-11-10T00:00:00+00:00", "status": "ok"} for i in ids.values()]
    assert _line(db, runs) == "PROVIDED FUNNELS: ok, 13 running, about 4500 shared answers kept"
    assert "crypto-breakout:long stage 2" in _line(db, runs, reached=3)               # assets reached it and it never ran
    bad = [{**r, "status": "failed"} if r["funnel_id"] == ids["equity-breakout:long"] else r for r in runs]
    assert "failed or late equity-breakout:long stage 1" in _line(db, bad)
    db.rows[ids["crypto-breakout:long"]]["provided"]["logic"] = "old"
    db.rows[ids["crypto-pullback:long"]]["paused"] = True
    got = _line(db, runs)
    assert "missing crypto-pullback:long" in got and "not the current version crypto-breakout:long" in got


def test_one_that_cannot_be_written_is_not_run():
    db = Db()
    db.save_provided = lambda *_: 1 / 0
    said = []
    assert fr.sync_provided(db, said.append) == [] and len(said) == 13


def test_a_finished_close_is_passed_over_without_reading_its_assets(monkeypatch):
    db, ran = Db(), []
    db.unfinished = lambda *_: False
    say = {}
    monkeypatch.setattr(fr, "run_funnel", lambda store, f, *a, **k: ran.append(f["provided_key"]) or say.get(f["provided_key"], {}))
    say["crypto-breakout:long"] = {"for_prices": 1}
    go = lambda at: (ran.clear(), fr.run_provided(db, None, at, quiet, lambda m: UNIVERSE))[1]
    go(NOW)
    assert len(ran) == 13
    go(NOW + pd.Timedelta(minutes=15))
    assert ran == ["crypto-breakout:long"]
    say.clear()
    go(NOW + pd.Timedelta(minutes=30))
    go(NOW + pd.Timedelta(hours=4))
    assert sorted(ran) == ["crypto-pullback:long", "crypto-pullback:short"]           # its last stage is every 4 hours
    db.unfinished = lambda *_: True
    go(NOW + pd.Timedelta(hours=8))
    go(NOW + pd.Timedelta(hours=8, minutes=15))
    assert len(ran) == 2


def test_shares_wait_for_the_nights_prices_without_reading_anything(monkeypatch):
    db, ran = Db(), []
    db.unfinished = lambda *_: False
    monkeypatch.setattr(fr, "_waits", lambda *_: True)
    monkeypatch.setattr(fr, "run_funnel", lambda store, f, *a, **k: ran.append(f["market"]) or {})
    assert fr.run_provided(db, None, NOW, quiet, lambda m: UNIVERSE)["waiting"] == 7 and set(ran) == {"crypto"}


def test_they_have_their_own_short_time_limit_and_come_after_members(monkeypatch):
    clock, ran, db = [0.0], [], Db()
    db.unfinished = lambda *_: False

    def slow(store, f, *a, **k):
        ran.append(f.get("provided_key") or f["id"])
        clock[0] += 200
        return {}
    monkeypatch.setattr(fr, "run_funnel", slow)
    out = fr.run_all(db, None, now=NOW, log=quiet, clock=lambda: clock[0])
    assert ran[0] == "f1" and len(ran) == 4 and out["provided"]["waiting"] == 10
    ran.clear()
    fr.run_all(db, None, now=NOW, log=quiet, clock=lambda: clock[0], only="f1")
    assert ran == ["f1"]


def test_an_ownerless_funnel_alerts_nobody_and_pays_for_nothing():
    own = {**FUNNEL, "id": "p1", "owner_id": None, "provided_key": "x:long", "alerts": {"in_app": True, "first_matches": True}}
    yes = {s["set_body"]["n"]: {c: "yes" for c in UNIVERSE} for s in FUNNEL["stages"]}
    db = Store()
    fr.run_funnel(db, own, UNIVERSE, _evaluate(yes)[0], NOW, log=quiet)
    assert db.saved and not db.notes and not getattr(db, "sentiment", [])


def test_the_sql_adds_no_way_to_read_or_write_them():
    sql = re.sub(r"--.*", "", (ROOT / "sql/2027-02-17_provided_funnels.sql").read_text()).lower()
    assert "grant" not in sql and "policy" not in sql and "function" not in sql
    assert "(owner_id is null) <> (provided_key is null)" in sql
