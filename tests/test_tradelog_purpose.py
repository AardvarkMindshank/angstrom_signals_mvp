"""🎫 tradelog_purpose.py: linking a real account's saved ticket plan, and the one no-purpose reminder (21 Dec 2026)."""
from datetime import datetime, timezone

import tradelog_purpose as tp

NOW = datetime(2026, 12, 21, 8, 0, tzinfo=timezone.utc)
PLAN = {"id": 7, "created_at": "2026-12-20T03:00:00+00:00", "asset_key": "Stock|AAPL", "side": "long", "style": "swing",
        "plan": {"orders": [{"price": 190, "stop": 180}, {"price": 186, "stop": 180}], "tp1": 210, "total": 2000, "page": {"atr": 4},
                 "purpose": {"kind": "trend", "sure": 4, "out_days": None, "why": "x"}}}


def test_a_saved_plan_links_each_part_placed_by_hand():
    rows = [{"position_id": "1", "asset_key": "Stock|AAPL", "direction": "long", "opened_at": "2026-12-19T00:00:00+00:00", "entry_price": 190},   # before
            {"position_id": "2", "asset_key": "Stock|AAPL", "direction": "short", "opened_at": "2026-12-20T05:00:00+00:00", "entry_price": 190},  # other side
            {"position_id": "5", "asset_key": "Stock|AAPL", "direction": "long", "opened_at": "2026-12-20T06:00:00+00:00", "entry_price": 230},   # another idea
            {"position_id": "3", "asset_key": "Stock|AAPL", "direction": "long", "opened_at": "2026-12-20T04:00:00+00:00", "entry_price": 190, "invested_usd": 1000},
            {"position_id": "4", "asset_key": "Stock|AAPL", "direction": "long", "opened_at": "2026-12-21T09:00:00+00:00", "entry_price": 186, "invested_usd": 1000},
            {"position_id": "6", "asset_key": "Stock|AAPL", "direction": "long", "opened_at": "2026-12-22T09:00:00+00:00", "entry_price": 187, "invested_usd": 1000},   # total used
            {"position_id": "7", "asset_key": "Stock|AAPL", "direction": "long", "opened_at": "2026-12-25T09:00:00+00:00", "entry_price": 187}]   # past 3 days
    got = tp.match([PLAN], rows, set())
    assert [(p["id"], [r["position_id"] for r in rs]) for p, rs in got] == [(7, ["3", "4"])]
    assert [r["position_id"] for r in tp.match([PLAN], rows, {"3"})[0][1]] == ["4", "6"]       # one already another plan's
    later = {**PLAN, "links": {"positions": ["3"]}}
    assert [r["position_id"] for r in tp.match([later], rows, {"3"})[0][1]] == ["4"]           # an open plan takes a later part


def test_the_journal_row_carries_the_purpose_and_exits():
    row = tp.journal_row(PLAN, {"id": "c", "user_id": "u"}, {"position_id": "3"})
    assert row["kind"] == "trend" and row["stop"] == 180 and row["take_profit"] == 210 and row["sure"] == 4
    assert tp.journal_row({**PLAN, "plan": {"orders": []}}, {"id": "c", "user_id": "u"}, {"position_id": "3"}) is None


def test_one_reminder_only_for_fresh_own_positions_without_a_purpose():
    rows = [{"position_id": "a", "opened_at": "2026-12-20T00:00:00+00:00"},
            {"position_id": "b", "opened_at": "2026-12-01T00:00:00+00:00"},                 # too old
            {"position_id": "c", "opened_at": "2026-12-20T00:00:00+00:00", "copied": True},  # copy trading
            {"position_id": "d", "opened_at": "2026-12-20T00:00:00+00:00"},                 # has a purpose
            {"position_id": "e", "opened_at": "2026-12-20T00:00:00+00:00"}]                 # already reminded
    assert [r["position_id"] for r in tp.due(rows, {"d"}, {"e"}, NOW)] == ["a"]
