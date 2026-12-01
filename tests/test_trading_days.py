"""Trading days in Python (trading_days.py) count the same as the app's web/src/lib/days.js (tests/test_journal_days.py)."""
import trading_days as td

P = [{"t": "a", "s": "k"}]


def test_trading_day_and_journaled():
    assert [td.trading_day(None, False), td.trading_day(None, True), td.trading_day({"plan": P}, False), td.trading_day({"mood": 3}, False),
            td.trading_day({"traded": True}, False), td.trading_day({"traded": False, "plan": P}, True)] == [False, True, True, False, True, False]
    assert [td.journaled({"plan": P}), td.journaled({"plan": P, "mood": 2}), td.journaled({"checked_in_at": "x"})] == [False, True, False]


def test_the_run_counts_trading_days_only():
    since, today = "2026-11-01", "2026-11-29"
    gaps = {"2026-11-29": {"plan": P, "checked_in_at": "x"}, "2026-11-26": {"plan": P, "mood": 3}, "2026-11-20": {"plan": P, "mood": 3}}
    morning = {"2026-11-29": {"plan": P}, "2026-11-27": {"plan": P}, "2026-11-26": {"plan": P, "mood": 4}}
    broken = {"2026-11-28": {"plan": P}, "2026-11-27": {"plan": P}, "2026-11-26": {"plan": P, "mood": 4}}
    no_course = {"2026-11-28": {"plan": P, "mood": 3}, "2026-11-27": {"mood": 3}}
    marked = {"2026-11-28": {"plan": P, "mood": 3}, "2026-11-27": {"traded": False}, "2026-11-26": {"plan": P, "mood": 3}}
    assert td.streak(gaps, set(), today, since) == 3
    assert td.streak(morning, set(), today, since) == 1
    assert td.streak(broken, set(), today, since) == 0
    assert td.streak(no_course, {"2026-11-27"}, today, since) == 1
    assert td.streak(marked, {"2026-11-27"}, today, since) == 2


def test_last_trading_day():
    since, today = "2026-11-01", "2026-11-29"
    assert td.last_trading_day({"2026-11-27": {"plan": P}}, {"2026-11-25"}, today, since) == "2026-11-27"
    assert td.last_trading_day({}, {"2026-11-25"}, today, since) == "2026-11-25"
    assert td.last_trading_day({}, set(), today, since) is None
