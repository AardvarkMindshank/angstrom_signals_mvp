"""The Journal's Review (journal_review.py, 29 Nov 2026): the numbers behind the charts, the checked words, the schedule."""
import json
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import journal_review as jr

Z = ZoneInfo("Asia/Bangkok")


def trip(i, opened, closed, res, kind=None, out=None, tp=None, regime="trending_up"):
    t = {"id": i, "connection_id": "c", "position_id": str(i), "symbol": f"A{i}", "opened_at": opened, "closed_at": closed, "result_pct": res}
    plan = {"kind": kind, "out_days": out, "take_profit": tp} if kind else None
    return t, plan, {"regime": regime, "trend": 1}


def build(rows):
    trips = [r[0] for r in rows]
    plans = {("c", str(r[0]["id"])): r[1] for r in rows if r[1]}
    snaps = {r[0]["id"]: r[2] for r in rows}
    return trips, plans, snaps


def test_period():
    assert jr.period("week", date(2026, 11, 26)) == (date(2026, 11, 23), date(2026, 11, 29))
    assert jr.period("month", date(2026, 2, 14)) == (date(2026, 2, 1), date(2026, 2, 28))


def test_ran_past_and_matrix():
    rows = [trip(1, "2026-11-01T02:00:00Z", "2026-11-25T02:00:00Z", 6.8, "dip", 10),        # 24 days on a 10-day plan
            trip(2, "2026-11-20T02:00:00Z", "2026-11-26T02:00:00Z", -3.4, "dip", 14),
            trip(3, "2026-11-10T02:00:00Z", "2026-11-12T02:00:00Z", 2.0, "trend", 30, regime="ranging")]
    trips, plans, snaps = build(rows)
    n = jr.compute(trips, plans, {}, snaps, "week", date(2026, 11, 23), date(2026, 11, 29), Z)
    ids = [f["id"] for f in n["findings"]]
    assert "ran_past" in ids and "matrix" in ids
    rp = next(f for f in n["findings"] if f["id"] == "ran_past")
    assert rp["over"] == 1 and rp["n"] == 2 and rp["kind"] == "dip" and rp["early"] is True
    mx = next(f for f in n["findings"] if f["id"] == "matrix")
    dip = next(r for r in mx["rows"] if r["kind"] == "dip")
    assert dip["cells"]["up"]["n"] == 2 and dip["cells"]["up"]["avg"] == 1.7
    assert n["closed"] == 2 and n["kind"] == "week"


def test_no_findings_without_data_and_gathering_counts():
    n = jr.compute([], {}, {}, {}, "month", date(2026, 11, 1), date(2026, 11, 30), Z)
    assert n["findings"] == [] and {g["id"] for g in n["gathering"]} == {"sure", "mood", "holds"}


def test_kept_days_and_tired():
    rows = [trip(i, f"2026-11-{d:02d}T02:00:00Z", f"2026-11-{d:02d}T09:00:00Z", r) for i, (d, r) in enumerate([(10, 3), (11, 2), (12, -2), (13, 1)], 1)]
    trips, plans, snaps = build(rows)
    days = {date(2026, 11, 10): {"plan": [{"t": "x", "s": "k"}], "mood": 4},
            date(2026, 11, 11): {"plan": [{"t": "x", "s": "k"}], "mood": 4, "tags": ["tired"]},
            date(2026, 11, 12): {"plan": [{"t": "x", "s": "n"}], "mood": 2, "tags": ["tired"]},
            date(2026, 11, 13): {"plan": [{"t": "x", "s": "p"}], "mood": 3}}
    n = jr.compute(trips, plans, days, snaps, "month", date(2026, 11, 1), date(2026, 11, 30), Z)
    kept = next(f for f in n["findings"] if f["id"] == "kept")
    assert kept["groups"]["k"] == {"days": 2, "avg": 2.5} and kept["groups"]["n"]["avg"] == -2.0 and kept["early"]
    tired = next(f for f in n["findings"] if f["id"] == "tired")
    assert tired["tired"]["days"] == 2 and tired["tired"]["trades"] == 2 and tired["other"]["trades"] == 2
    # trading days: the four with trades, a fifth with only a course, one more with a position still open; a check-in
    # on a day off (no trades, no course) and a day marked "didn't trade" don't count
    days[date(2026, 11, 20)] = {"plan": [{"t": "stay out", "s": "k"}], "mood": 3}
    days[date(2026, 11, 21)] = {"mood": 3}
    days[date(2026, 11, 13)]["traded"] = False
    n = jr.compute(trips, plans, days, snaps, "month", date(2026, 11, 1), date(2026, 11, 30), Z, {date(2026, 11, 25)})
    assert (n["trading_days"], n["checked_in"], n["journaled"]) == (5, 4, 4)


def test_words_are_checked_for_advice():
    n = {"kind": "week", "findings": [{"id": "ran_past"}], "closed": 2, "checked_in": 3}
    good = json.dumps({"headline": "A steady week.", "line": "Dip-buys ran long", "titles": {"ran_past": "Dip-buys ran past your plan", "nope": "x"}, "questions": ["Did the purpose change?"]})
    got = jr.words(n, "x", chat=lambda s, m: good)
    assert got["titles"] == {"ran_past": "Dip-buys ran past your plan"} and got["questions"] == ["Did the purpose change?"]
    bad = json.dumps({"headline": "You should buy more SOL.", "titles": {}, "questions": []})
    assert jr.words(n, "x", chat=lambda s, m: bad) is None


class FakeTable:
    """Enough of the database client for the schedule: rows by table, inserts and updates recorded, counts given."""
    def __init__(self, db, name):
        self.db, self.name, self.filters, self.row, self.patch, self.counting = db, name, [], None, None, False

    def select(self, *a, **k): self.counting = bool(k.get("count")); return self
    def eq(self, k, v): self.filters.append((k, v)); return self
    @property
    def not_(self): return self
    def is_(self, *a): return self
    def or_(self, *a): return self
    def gte(self, *a): return self
    def lte(self, *a): return self
    def lt(self, *a): return self
    def limit(self, *a): return self
    def like(self, *a): return self
    def order(self, *a, **k): return self
    def insert(self, row): self.row = row; return self
    def update(self, patch): self.patch = patch; return self

    def execute(self):
        class R: pass
        r = R()
        r.count = None
        mine = lambda x: all(str(x.get(k)) == str(v) for k, v in self.filters)  # noqa: E731
        if self.row is not None:
            self.db.setdefault(self.name, []).append(self.row); r.data = [self.row]
        elif self.patch is not None:
            for x in self.db.get(self.name, []):
                if mine(x):
                    x.update(self.patch)
            r.data = []
        elif self.counting:
            r.data, r.count = [], self.db.get("counts", {}).get(self.name, 0)
        elif self.name == "user_preferences":
            r.data = [{"user_id": "u1", "settings": {"timezone": "Asia/Bangkok", "language": "en"}}]
        elif self.name == "trade_reviews":
            r.data = [x for x in self.db.get("trade_reviews", []) if mine(x)]
        else:
            r.data = []
        return r


class FakeDB:
    def __init__(self): self.db = {}
    def table(self, name): return FakeTable(self.db, name)


def test_due_periods_from_six_in_the_morning():
    bkk = jr._zone("Asia/Bangkok")
    early = jr.due_periods(datetime(2026, 11, 30, 5, 0, tzinfo=bkk))       # Monday 05:00: last week not due yet
    late = jr.due_periods(datetime(2026, 11, 30, 7, 0, tzinfo=bkk))
    assert early["week"][0] == date(2026, 11, 16) and late["week"][0] == date(2026, 11, 23)
    assert len(late["week"]) == 12 and len(late["month"]) == 6
    assert jr.due_periods(datetime(2026, 12, 1, 5, 0, tzinfo=bkk))["month"][0] == date(2026, 10, 1)
    first = jr.due_periods(datetime(2026, 12, 1, 7, 0, tzinfo=bkk))["month"]
    assert first[0] == date(2026, 11, 1) and first[-1] == date(2026, 6, 1)


def test_schedule_fills_in_every_finished_period_once():
    db = FakeDB()
    monday_8am_bkk = datetime(2026, 11, 30, 1, 0, tzinfo=timezone.utc)                 # 08:00 Monday in Bangkok
    assert jr.schedule(db, monday_8am_bkk) == 18                                        # 12 weeks and 6 months
    rows = {(r["scope"], r["week_start"]): r["review"] for r in db.db["trade_reviews"]}
    assert rows[("journal:week", "2026-11-23")] == {"pending": True, "zone": "Asia/Bangkok", "auto": True}
    assert not rows[("journal:week", "2026-11-16")]["auto"]                             # filled in: not announced
    assert not rows[("journal:month", "2026-10-01")]["auto"]                            # October's is weeks old
    assert jr.schedule(db, monday_8am_bkk) == 0                                         # already queued


def test_a_recent_review_is_written_again_once_when_late_trades_arrive():
    db = FakeDB()
    monday = datetime(2026, 11, 30, 1, 0, tzinfo=timezone.utc)
    jr.schedule(db, monday)
    for r in db.db["trade_reviews"]:
        r["review"] = {"zone": "Asia/Bangkok", "trade_count": 2, "written_at": "x"}
    db.db["counts"] = {"trade_round_trips": 2, "trade_open_positions": 1}               # one more trade arrived
    assert jr.schedule(db, monday) == 3                                                 # the newest 2 weeks and 1 month
    again = [r for r in db.db["trade_reviews"] if r["review"].get("pending")]
    assert {r["week_start"] for r in again} == {"2026-11-23", "2026-11-16", "2026-10-01"} and all(r["review"]["rewritten"] for r in again)
    for r in again:
        r["review"] = {"zone": "Asia/Bangkok", "trade_count": 2, "rewritten": True}
    assert jr.schedule(db, monday) == 0                                                 # only once


def test_a_period_without_a_trading_day_gets_an_empty_review_saying_why():
    told = []
    db = FakeDB()
    row = {"user_id": "u1", "week_start": "2026-11-23", "scope": "journal:week", "review": {"pending": True, "zone": "UTC", "auto": True}}
    db.db["trade_reviews"] = [dict(row)]
    copied = [{"id": 1, "copied": True, "opened_at": "2026-11-24T10:00:00Z", "closed_at": "2026-11-25T10:00:00Z", "result_pct": 1}]
    got = jr.write_one(db, row, notify=lambda *a: told.append(a), loaded=(copied, {}, {}, {}, set()))
    assert got == "empty" and db.db["trade_reviews"][0]["review"]["reason"] == "copied" and not told
    got = jr.write_one(db, row, notify=lambda *a: told.append(a), loaded=([], {}, {}, {}, set()))
    assert got == "empty" and db.db["trade_reviews"][0]["review"]["reason"] == "none"
    # a course charted (and nothing else) is a trading day: a review, announced
    days = {date(2026, 11, 24): {"plan": [{"t": "stay out", "s": "k"}], "mood": 4}}
    assert jr.write_one(db, row, notify=lambda *a: told.append(a), loaded=([], {}, days, {}, set())) == "written" and told
