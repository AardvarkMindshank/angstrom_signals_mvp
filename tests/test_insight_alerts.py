"""🔔 insight_alerts.py and the readings rebuilt for past days (asset_insights.backfill_rows), 6 Dec 2026."""
from datetime import date

import asset_insights as ai
import insight_alerts as ia

TODAY = date(2026, 12, 6)


def test_prefs_defaults():
    assert ia.prefs({}) == {"analyst": True, "insider": True, "crowding": False, "split": True}
    assert ia.prefs({"analyst_alerts": False, "crowding_alerts": True})["crowding"] is True
    assert ia.prefs({"analyst_alerts": False})["analyst"] is False


def test_an_upgrade_in_the_last_two_days_is_news():
    ins = {"analysts": {"actions": [{"date": "2026-12-05", "action": "up", "to": "Buy", "pt": 210, "prior_pt": 200},
                                    {"date": "2026-11-01", "action": "up"}], "target": {"mean": 220}}, "range52": {"price": 200}}
    n = ia.analyst_news(ins, TODAY)
    assert n["way"] == "up" and n["count"] == 1 and n["day"] == "2026-12-05" and round(n["room"]) == 10
    assert "upgraded" in ia.analyst_message("NOVA", n, 40)


def test_three_target_cuts_in_a_week_are_news_and_old_ones_are_not():
    cut = lambda d: {"date": d, "action": "main", "pt": 90, "prior_pt": 100}
    assert ia.analyst_news({"analysts": {"actions": [cut("2026-12-01"), cut("2026-12-03"), cut("2026-12-04")]}}, TODAY)["way"] == "targets_down"
    assert ia.analyst_news({"analysts": {"actions": [cut("2026-11-01"), cut("2026-11-03"), cut("2026-11-04")]}}, TODAY) is None


def test_cluster_needs_two_people_and_a_recent_buy():
    b = lambda d, n, v=1e6: {"date": d, "kind": "buy", "name": n, "value": v}
    c = ia.cluster([b("2026-12-01", "A"), b("2026-11-25", "B"), b("2026-11-27", "A")], TODAY)
    assert c["people"] == 2 and c["days"] == 7 and c["rare"] is True and c["value"] == 3e6
    assert ia.cluster([b("2026-12-01", "A"), b("2026-11-25", "A")], TODAY) is None
    assert ia.cluster([b("2026-10-01", "A"), b("2026-10-02", "B")], TODAY) is None


def test_a_recent_split_and_its_words():
    s = ia.recent_split({"splits": [{"date": "2026-12-04", "ratio": 0.1}]}, TODAY)
    assert s == {"day": "2026-12-04", "ratio": 0.1}
    assert "1-for-10 reverse split" in ia.split_message("CAN", s)
    assert "4-for-1 split" in ia.split_message("X", {"day": "2026-12-04", "ratio": 4.0})
    assert ia.recent_split({"splits": [{"date": "2026-11-01", "ratio": 2}]}, TODAY) is None


def test_crowd_message():
    m = ia.crowd_message("BTC", {"all_long": 0.71, "top_position_long": 0.48, "crowding": -64})   # stored: − = longs crowded
    assert "longs crowded" in m and "71%" in m and "48%" in m and "+64" in m and "Crowding +64." in m    # shown: + = longs crowded (13 Dec 2026)


def test_backfill_rebuilds_three_readings_from_the_feeds_history():
    d = {"analysts": {"actions": [{"date": "2026-11-20", "action": "up"}]},
         "insiders": [{"date": "2026-10-01", "kind": "buy", "name": "A", "value": 2e5}],
         "earnings": [{"at": "2026-10-30T20:00:00", "actual": 1.2, "surprise": 5.0, "move": 3.0, "move_on": "2026-10-31"}]}
    rows = {r["day"]: r for r in ai.backfill_rows(d, TODAY, days=60)}
    assert rows["2026-11-25"]["analyst_momentum"] == 20 and rows["2026-11-19"]["analyst_momentum"] is None
    assert rows["2026-10-15"]["insider_buying"] > 0
    assert rows["2026-11-01"]["earnings_drift"] > 0 and "2026-10-29" not in rows or rows["2026-10-29"]["earnings_drift"] is None
    assert all(set(r) == {"day", "analyst_momentum", "insider_buying", "earnings_drift", "rebuilt"} for r in rows.values())
    assert all(r["rebuilt"] is True for r in rows.values())
