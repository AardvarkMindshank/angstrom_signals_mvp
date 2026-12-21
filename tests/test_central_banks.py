"""Phase 5 C1: the central-bank decision table and days_to_decision (rules: docs/research/phase5_rules_brief_2026-12-14.md
section 4). Must-pass cases are the brief's, cleared by the trader and quant reviewers on 16 Dec 2026."""

from datetime import date

import pytest

import central_banks as cb


@pytest.mark.parametrize("asset,day,days,banks", [
    ("EURUSD=X", date(2024, 9, 11), 1, ["ECB"]),
    ("USDJPY=X", date(2024, 7, 30), 1, ["Fed", "BoJ"]),
    ("GBPUSD=X", date(2022, 9, 8), 7, ["BoE"]),          # the BoE's move to 22 Sep was public only from 9 Sep
    ("GBPUSD=X", date(2022, 9, 13), 8, ["Fed"]),
    ("USDINR=X", date(2020, 3, 10), 8, ["Fed"]),         # 18 Mar scheduled; the move to 15 Mar not yet known
    ("USDINR=X", date(2020, 3, 20), 14, ["RBI"]),        # RBI 3 Apr scheduled; Fed next 29 Apr
    ("USDTHB=X", date(2024, 8, 1), 20, ["BoT"]),
    ("USDINR=X", date(2020, 10, 7), 2, ["RBI"]),         # new date (9 Oct) published 6 Oct
])
def test_must_pass(asset, day, days, banks):
    r = cb.days_to_decision(asset, day)
    assert r["days"] == days and r["banks"] == banks and not r["unknown"]


@pytest.mark.parametrize("day", [date(2027, 3, 1), date(2020, 3, 28), date(2020, 9, 30)])
def test_unknown_when_a_bank_is_unpublished(day):
    r = cb.days_to_decision("USDINR=X", day)
    assert r["days"] is None and r["unknown"] == ["RBI"] and r["banks"] == ["Fed"]


def test_fed_15_march_2020_counted_once():
    assert cb.days_to_decision("SPY", date(2020, 3, 13))["date"] == date(2020, 3, 18)
    assert cb.days_to_decision("SPY", date(2020, 3, 16))["date"] == date(2020, 4, 29)
    assert cb.fed_dates().count(date(2020, 3, 15)) == 1 and date(2020, 3, 18) not in cb.fed_dates()


def test_scope():
    assert cb.banks_for("EURJPY=X") == ["Fed", "ECB", "BoJ"]
    assert cb.banks_for("7203.T") == ["Fed", "BoJ"] and cb.banks_for("SIE.DE") == ["Fed", "ECB"]
    assert cb.banks_for("BRK.B") == ["Fed"] and cb.banks_for("DX-Y.NYB") == ["Fed"]
    assert cb.banks_for("GC=F") == ["Fed"] and cb.banks_for("bitcoin", "crypto") == ["Fed"]
    assert cb.days_to_decision("USDCNY=X", date(2024, 9, 1))["no_bank"] == ["CNY"]


def test_table_is_clean():
    for key, bank in cb.table()["banks"].items():
        ds = [date.fromisoformat(s) for s in bank["dates"]]
        assert ds == sorted(set(ds)), key
        assert all(d.weekday() < 5 for d in ds), key
        assert bank["covered_to"] == bank["dates"][-1], key
        assert ds[0] <= date(2017, 3, 31), key
    for m in cb.table()["moves"]:
        assert m["scheduled"] in cb.table()["banks"][m["bank"]]["dates"]
        assert m["known_on"] <= max(m["actual"], m["scheduled"]) or m.get("postponed_on")


def test_fed_2027_follows_the_new_calendar():
    fed = cb.fed_dates()
    assert date(2027, 11, 17) in fed and date(2027, 12, 8) not in fed


# ---- the weekly calendar check (check_cb_calendars.py)
def test_check_reads_the_usual_ways_of_writing_a_date():
    import check_cb_calendars as c
    assert c.on_page(date(2027, 3, 3), "wed. 3 mar. 2027")                       # Bank of Thailand
    assert c.on_page(date(2027, 3, 17), "16-17 march 2027")
    assert c.on_page(date(2027, 3, 18), "jueves 18 de marzo")                    # Banxico (Spanish)
    assert c.on_page(date(2027, 2, 5), "february 3, 4 and 5, 2027")              # RBI
    assert c.fed_on_page(date(2027, 11, 17), "2027 fomc meetings january 26-27 november 16-17* note")
    assert not c.on_page(date(2027, 3, 7), "17 march")
    assert not c.on_page(date(2027, 3, 17), "2027 march 17-18")                  # moved a day later
    assert not c.on_page(date(2027, 3, 18), "2026 18 march")                      # last year's date
    assert c.on_page(date(2027, 9, 22), "2027 sept. 21 (tue.), 22 (wed.)")
    # SNB event schedule (its upcoming assessments): "18.03.2027 09:30 monetary policy assessment of 18 march 2027"
    assert c.on_page(date(2027, 3, 18), "18.03.2027 09:30 monetary policy assessment of 18 march 2027")


def test_check_reads_the_right_page_and_follows_moved_notices():
    import check_cb_calendars as c
    snb = c.central_banks.table()["banks"]["SNB"]
    assert "event-schedule" in c.calendar_page("SNB", snb)        # the decisions page lists only past ones
    rba = c.central_banks.table()["banks"]["RBA"]
    assert c.calendar_page("RBA", rba) == rba["source"]
    moved = ('<head><title>Page has moved. Redirecting to the new location.</title><meta http-equiv="refresh" '
             'content="0; url=/schedules-events/calendar/" /></head>')                 # RBA, Dec 2026
    assert c.REFRESH.search(moved).group(1) == "/schedules-events/calendar/"


def test_check_horizon_now_is_clean():
    import check_cb_calendars as c
    problems, _ = c.check(date(2026, 12, 16), offline=True)
    assert problems == []
    problems, _ = c.check(date(2027, 2, 9), offline=True)                        # RBI: its April date not yet added
    assert any(p.startswith("RBI:") for p in problems)


# ---- Rocks ahead windows (rocks.py)
def test_warning_windows():
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo

    import rocks
    ny, utc = ZoneInfo("America/New_York"), timezone.utc
    s, e = rocks.warning_window("equity", datetime(2027, 1, 27, 14, 0, tzinfo=ny))      # in session: day before + until it
    assert (s.astimezone(ny).day, e.astimezone(ny).hour) == (26, 14)
    s, e = rocks.warning_window("equity", datetime(2027, 1, 26, 16, 5, tzinfo=ny))      # after close: until next open
    assert (s.astimezone(ny).day, e.astimezone(ny).day, e.astimezone(ny).hour) == (26, 27, 9)
    s, e = rocks.warning_window("equity", datetime(2027, 2, 1, 7, 0, tzinfo=ny))        # before Monday's open: Friday
    assert s.astimezone(ny).weekday() == 4
    s, e = rocks.warning_window("forex", datetime(2027, 3, 1, 1, 0, tzinfo=utc))        # Monday 01:00 UTC: Friday
    assert s.weekday() == 4 and e == datetime(2027, 3, 1, 1, 0, tzinfo=utc)


def test_asset_rocks_for_a_pair():
    from datetime import datetime, timezone

    import rocks
    got = rocks.asset_rocks("EURJPY=X", now=datetime(2027, 1, 21, 12, tzinfo=timezone.utc))
    assert [r["bank"] for r in got] == ["BoJ"] and got[0]["warning"]
    assert rocks.asset_rocks("SPY", now=datetime(2027, 1, 21, 12, tzinfo=timezone.utc)) == []


# ---- the asset page box and the watchlist rock (approved design, 16 Dec 2026)
def test_rate_box_and_watch_rock():
    from datetime import datetime, timezone

    import rocks
    u = timezone.utc
    b = rocks.box("EURJPY=X", now=datetime(2027, 1, 21, 12, tzinfo=u))
    assert b["warning"] and [n["bank"] for n in b["next"]] == ["BoJ"] and b["next"][0]["approx"]
    b = rocks.box("EURJPY=X", now=datetime(2027, 1, 11, 12, tzinfo=u))
    assert not b["warning"] and b["next"][0]["at"].startswith("2027-01-22")
    b = rocks.box("USDJPY=X", now=datetime(2024, 7, 30, 12, tzinfo=u))
    assert b["warning"] and [n["bank"] for n in b["next"]] == ["BoJ", "Fed"] and not b["next"][1]["approx"]
    w = rocks.watch_rock("USDJPY=X", now=datetime(2024, 7, 30, 12, tzinfo=u))
    assert w["names"] == ["Bank of Japan", "Fed"] and len(w["at"]) == 2
    b = rocks.box("USDINR=X", now=datetime(2027, 3, 1, 12, tzinfo=u))
    assert [n["bank"] for n in b["next"]] == ["Fed"] and b["unknown"][0]["bank"] == "RBI"
    assert rocks.box("AAPL", now=datetime(2027, 1, 21, tzinfo=u)) is None
    assert rocks.box("bitcoin", "crypto", now=datetime(2027, 1, 21, tzinfo=u)) is None
    assert rocks.watch_rock("EURJPY=X", now=datetime(2027, 1, 21, 12, tzinfo=u))["names"] == ["Bank of Japan"]
    assert rocks.watch_rock("EURJPY=X", now=datetime(2027, 1, 11, 12, tzinfo=u)) is None
