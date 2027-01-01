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


def test_all_seven_swing_and_long_term_funnels_run_and_nothing_else():
    keys = set(ft.running_funnels())
    assert {k.split(":")[0] for k in keys} == {"crypto-trend-follower", "crypto-breakout", "crypto-pullback", "shares-market-leaders",
                                               "shares-pullback", "shares-52-week-high", "equity-breakout"}
    assert len(keys) == 13 and "shares-pullback:short" not in keys


def test_sync_writes_once_and_only_a_changed_check_starts_again():
    db = Db()
    assert fr.sync_provided(db, lambda *_: None) == 13 and fr.sync_provided(db, lambda *_: None) == 0
    row = next(r for r in db.rows.values() if r["provided_key"] == "crypto-breakout:long")
    row["name"] = "An older name"
    assert fr.sync_provided(db, lambda *_: None) == 1 and row["stages_version"] == 1 and row["name"] != "An older name"
    row["stages"] = row["stages"][:1]
    fr.sync_provided(db, lambda *_: None)
    assert row["stages_version"] == 2
    db.save_provided(None, {**{k: row[k] for k in ("name", "stages", "market", "direction")}, "provided_key": "gone:long", "paused": False})
    assert fr.sync_provided(db, lambda *_: None) == 1
    assert next(r for r in db.rows.values() if r["provided_key"] == "gone:long")["paused"] is True


def test_an_ownerless_funnel_runs_after_members_and_alerts_and_pays_for_nothing():
    own = {**FUNNEL, "id": "p1", "owner_id": None, "provided_key": "x:long", "alerts": {"in_app": True, "first_matches": True}}
    db = Db()
    db.provided_rows = lambda: []
    db.active_funnels = lambda: [own, FUNNEL]
    seen = []
    real = fr.run_funnel
    fr.run_funnel = lambda store, f, *a, **k: seen.append(f["id"]) or {}
    db.save_provided = lambda *a: None
    try:
        fr.run_all(db, None, log=lambda *_: None)
    finally:
        fr.run_funnel = real
    assert seen == ["f1", "p1"]
    yes = {s["set_body"]["n"]: {c: "yes" for c in UNIVERSE} for s in FUNNEL["stages"]}
    db = Db()
    fr.run_funnel(db, own, UNIVERSE, _evaluate(yes)[0], pd.Timestamp("2026-11-10 00:20", tz="UTC"), log=lambda *_: None)
    assert db.saved and not db.notes and not getattr(db, "sentiment", [])


def test_the_sql_adds_no_way_to_read_or_write_them():
    sql = re.sub(r"--.*", "", (ROOT / "sql/2027-02-17_provided_funnels.sql").read_text()).lower()
    assert "grant" not in sql and "policy" not in sql and "function" not in sql
    assert "(owner_id is null) <> (provided_key is null)" in sql
