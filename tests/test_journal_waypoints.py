"""🧭 Your waypoints: the member's Journal in the Passage Plan (journal_waypoints.py, navigator, briefing)."""
from datetime import datetime, timezone

import briefing
import journal_waypoints as jw
import navigator


class _Q:
    def __init__(self, rows):
        self.rows, self.f = rows, []

    def select(self, *_a):
        return self

    def eq(self, col, val):
        self.f.append(lambda r: r.get(col) == val)
        return self

    def gte(self, col, val):
        self.f.append(lambda r: str(r.get(col)) >= str(val))
        return self

    def in_(self, col, vals):
        self.f.append(lambda r: r.get(col) in vals)
        return self

    def order(self, *_a, **_k):
        return self

    def limit(self, *_a):
        return self

    def execute(self):
        return type("R", (), {"data": [r for r in self.rows if all(f(r) for f in self.f)]})()


class _Db:
    def __init__(self, tables):
        self.tables = tables

    def table(self, name):
        return _Q(self.tables.get(name, []))


NOW = datetime(2026, 11, 30, 1, 0, tzinfo=timezone.utc)      # Monday 08:00 in Bangkok
U = "u1"


def _bars(price=100.0, step=2.0):
    out, p = [], price
    for i in range(25):
        p = p * (1 + (step if i % 2 else -step) / 100)
        out.append({"t": f"2026-11-{i + 1:02d}", "c": p})
    return out


def _db(**extra):
    tables = {
        "trade_plans": [
            {"user_id": U, "connection_id": "c", "position_id": "p1", "kind": "swing", "take_profit": None, "stop": None, "out_days": 7},
            {"user_id": U, "connection_id": "c", "position_id": "p2", "kind": "trend", "take_profit": 105, "stop": 80, "out_days": 14},
            {"user_id": U, "connection_id": "c", "position_id": "p4", "kind": "dip", "take_profit": None, "stop": None, "out_days": 10},
        ],
        "trade_round_trips": [
            # closed yesterday (29 Nov in Bangkok) after 12 days on a 7-day plan: ran past
            {"user_id": U, "connection_id": "c", "position_id": "p1", "asset_key": "Crypto|sol", "symbol": "SOL", "direction": "long",
             "opened_at": "2026-11-17T03:00:00+00:00", "closed_at": "2026-11-29T05:00:00+00:00", "result_pct": 4.21,
             "net_result_usd": 84.1, "exit_kind": "manual", "copied": False},
            # a copied trade: left out
            {"user_id": U, "connection_id": "c", "position_id": "px", "symbol": "XRP", "closed_at": "2026-11-29T05:00:00+00:00",
             "opened_at": "2026-11-20T05:00:00+00:00", "copied": True},
        ],
        "trade_open_positions": [
            # a trend long, 2% from its take-profit (normal move 2%), Trend now -40: two notes
            {"user_id": U, "connection_id": "c", "position_id": "p2", "asset_key": "Crypto|atom", "symbol": "ATOM", "direction": "long",
             "opened_at": "2026-11-25T00:00:00+00:00", "entry_price": 90, "current_price": 103, "pnl_usd": 13, "invested_usd": 90, "copied": False},
            # no purpose yet
            {"user_id": U, "connection_id": "c", "position_id": "p3", "asset_key": "Crypto|ada", "symbol": "ADA", "direction": "long",
             "opened_at": "2026-11-28T00:00:00+00:00", "copied": False},
            # a dip, 9 days into 10: reaches its out-by in 1 day
            {"user_id": U, "connection_id": "c", "position_id": "p4", "asset_key": "Crypto|dot", "symbol": "DOT", "direction": "long",
             "opened_at": "2026-11-21T00:00:00+00:00", "current_price": 2, "copied": False},
            # copied: never counted
            {"user_id": U, "connection_id": "c", "position_id": "p9", "symbol": "SCCO", "copied": True},
        ],
        "asset_market": [{"asset_key": "Crypto|atom", "prices": _bars()}, {"asset_key": "Crypto|dot", "prices": _bars()}],
        "readings_daily": [{"asset_key": "Crypto|atom", "day": "2026-11-29", "trend": -40}],
        "journal_days": [
            {"user_id": U, "day": "2026-11-29", "plan": [{"text": "x"}], "mood": None, "checked_in_at": None},
            {"user_id": U, "day": "2026-11-28", "plan": [], "mood": 4, "checked_in_at": "2026-11-28T12:00:00+00:00"},
            {"user_id": U, "day": "2026-11-27", "plan": [], "mood": 3, "checked_in_at": "2026-11-27T12:00:00+00:00"},
        ],
        "trade_reviews": [{"user_id": U, "scope": "journal:week", "week_start": "2026-11-23",
                           "review": {"words": {"headline": "Trades held past plan did worse."}}}],
    }
    tables.update(extra)
    return _Db(tables)


def test_gather_builds_the_waypoints():
    f = jw.gather(_db(), U, "Asia/Bangkok", NOW)
    assert f["yesterday"] == "2026-11-29"
    [c] = f["closed_yesterday"]                       # the copied XRP left out
    assert c["asset"] == "SOL" and c["result_pct"] == 4.2 and c["result_usd"] == 84.1 and c["against_plan"] == "ran past its time"
    assert f["open_without_a_purpose"] == 1           # ADA (the copied SCCO never counts)
    looks = {a["asset"]: a for a in f["open_needing_a_look"]}
    assert set(looks) == {"ATOM", "DOT"}
    assert any("take-profit" in n for n in looks["ATOM"]["notes"]) and any("Trend reading is now -40" in n for n in looks["ATOM"]["notes"])
    assert looks["ATOM"]["open_result_pct"] == 14.4
    assert looks["DOT"]["notes"] == ["reaches its out-by of 10 days in 1 day"]
    # trading days: 29 Nov (a course, SOL closed), 28 Nov (ADA opened), 27 Nov and 25 Nov (DOT and ATOM opened);
    # the last, 29 Nov, waits for this morning's check-in; 28 Nov was checked in but had no course, so the run is 0
    assert f["last_trading_day"] == "2026-11-29" and not f["last_trading_day_checked_in"]
    assert f["trading_days_in_a_row_journaled"] == 0
    assert f["weekly_review_headline"] == "Trades held past plan did worse."     # it is a Monday


def test_nothing_of_their_own_gives_none():
    assert jw.gather(_Db({}), U, "UTC", NOW) is None


def test_normal_move_needs_enough_days():
    assert jw.normal_move(_bars()[:3]) is None
    assert 1.9 < jw.normal_move(_bars()) < 2.1


def test_request_and_todo():
    f = jw.gather(_db(), U, "Asia/Bangkok", NOW)
    req = navigator.passage_request(f)
    assert req.index("Your vessels") < req.index("Your waypoints") < req.index("Hazards") and "Under 550 words" in req
    assert navigator.passage_request(None) == navigator.PASSAGE_REQUEST
    todo = jw.todo_line(f)
    assert todo.startswith("Start in your Daily log: check in on yesterday, your last trading day, then chart today's course.")
    assert "your new position a purpose" in todo
    f2 = {**f, "open_without_a_purpose": 0, "trading_days_in_a_row_journaled": 4, "last_trading_day": "2026-11-27"}
    assert jw.todo_line(f2).startswith("Start in your Daily log: check in on Friday,")
    f3 = {**f2, "last_trading_day_checked_in": True}
    assert jw.todo_line(f3).startswith("Chart today's course") and jw.todo_line(f3).endswith("You've journaled 4 trading days in a row: keep it going.")


def test_spoken_plan_never_says_their_money():
    body = ("**⛵ Your vessels** - Bitcoin at $59,935.\n**🧭 Your waypoints** - SOL closed up 4.2% (+$84.10); ATOM is up "
            "14.4% (+$13.00).\n\n**✅ Today** - Set today's plan.")
    spoken = briefing.spoken_plan(body, datetime(2026, 11, 30))
    assert "$59,935" in spoken                        # a price elsewhere stays
    assert "84" not in spoken and "$13" not in spoken and "Your waypoints. SOL closed up 4.2 percent;" in spoken
    assert "And for today. Set today's plan." in spoken


def test_staking_rewards_and_old_positions_are_not_new_positions_without_a_purpose():
    extra = [
        # an airdrop credited as a small position: left out
        {"user_id": U, "connection_id": "c", "position_id": "r1", "symbol": "FLR", "asset_class": "crypto", "direction": "long",
         "leverage": 1, "invested_usd": 3.2, "opened_at": "2026-11-28T00:00:00+00:00", "copied": False},
        # an old position with no purpose: not counted as new
        {"user_id": U, "connection_id": "c", "position_id": "o1", "symbol": "AAPL", "asset_class": "stocks", "direction": "long",
         "invested_usd": 500, "opened_at": "2025-03-01T00:00:00+00:00", "copied": False},
    ]
    db = _db()
    db.tables["trade_open_positions"] = db.tables["trade_open_positions"] + extra
    f = jw.gather(db, U, "Asia/Bangkok", NOW)
    assert f["open_without_a_purpose"] == 1               # ADA from 28 Nov only
    assert jw.reward_position(extra[0]) and not jw.reward_position(extra[1])
    assert jw.reward_position({**extra[0], "symbol": "SOL", "opened_at": "2026-11-03T00:00:00+00:00"})   # staking
    assert not jw.reward_position({**extra[0], "symbol": "SOL", "invested_usd": 400})
