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
    def __init__(self, db, name):
        self.db, self.name, self.filters, self.row = db, name, [], None

    def select(self, *a, **k): return self
    def eq(self, k, v): self.filters.append((k, v)); return self
    def gte(self, *a): return self
    def lte(self, *a): return self
    def limit(self, *a): return self
    def like(self, *a): return self
    def insert(self, row): self.row = row; return self

    def execute(self):
        class R: pass
        r = R()
        if self.row is not None:
            self.db.setdefault(self.name, []).append(self.row); r.data = [self.row]
        elif self.name == "user_preferences":
            r.data = [{"settings": {"timezone": "Asia/Bangkok", "language": "en"}}]
        elif self.name in ("journal_days",):
            r.data = [{"user_id": "u1"}]
        elif self.name == "trade_reviews":
            r.data = [x for x in self.db.get("trade_reviews", []) if all(x.get(k) == v for k, v in self.filters)]
        else:
            r.data = []
        return r


class FakeDB:
    def __init__(self): self.db = {}
    def table(self, name): return FakeTable(self.db, name)


def test_schedule_asks_once_on_monday_morning_local():
    db = FakeDB()
    monday_8am_bkk = datetime(2026, 11, 30, 1, 0, tzinfo=timezone.utc)                 # 08:00 Monday in Bangkok
    assert jr.schedule(db, monday_8am_bkk) == 1
    row = db.db["trade_reviews"][0]
    assert row["scope"] == "journal:week" and row["week_start"] == "2026-11-23" and row["review"]["auto"]
    assert jr.schedule(db, monday_8am_bkk) == 0                                          # already asked
    sunday = datetime(2026, 11, 29, 1, 0, tzinfo=timezone.utc)
    assert jr.schedule(FakeDB(), sunday) == 0
    first_of_month = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)                    # a Tuesday, 10:00 in Bangkok
    db2 = FakeDB()
    assert jr.schedule(db2, first_of_month) == 1 and db2.db["trade_reviews"][0]["week_start"] == "2026-11-01"
