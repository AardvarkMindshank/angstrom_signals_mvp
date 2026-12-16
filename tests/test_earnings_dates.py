"""Phase 5 C2: earnings dates as known on the day (docs/research/phase5_c2_earnings_plan_2026-12-16.md). Must-pass
cases cleared by the trader and quant reviewers on 16 Dec 2026. Only days before the hold-out (30 Oct 2024)."""

from datetime import date

import earnings_dates as e


def test_must_pass_estimates():
    a = e.answer("JPM", date(2024, 10, 1))
    assert (a["report_date"], a["report_time"], a["days_to_report"], a["estimated"]) == \
        (date(2024, 10, 11), "before_open", 10, True)
    a = e.answer("NVDA", date(2024, 8, 1))
    assert (a["report_date"], a["reaction"], a["days_to_report"]) == (date(2024, 8, 21), date(2024, 8, 22), 21)


def test_overdue_until_the_late_report_is_public():
    for d in (date(2024, 8, 22), date(2024, 8, 27), date(2024, 8, 28)):     # NVDA reported 28 Aug after the close
        a = e.answer("NVDA", d)
        assert a["overdue"] and a["days_to_report"] is None
    a = e.answer("NVDA", date(2024, 8, 29))
    assert a["days_since_report"] == 0 and not a["overdue"] and a["report_date"] == date(2024, 11, 19)


def test_preliminary_results_do_not_replace_the_report():
    assert e.answer("DXCM", date(2024, 1, 20))["report_date"] == date(2024, 2, 8)


def test_trading_days():
    assert e.reaction_day(date(2017, 9, 29), "after_close") == date(2017, 10, 2)    # Friday -> Monday
    assert e.reaction_day(date(2019, 4, 18), "after_close") == date(2019, 4, 22)    # Good Friday skipped
    assert e.reaction_day(date(2024, 10, 11), "before_open") == date(2024, 10, 11)
    assert e.reaction_day(date(2024, 10, 11), "unknown") == date(2024, 10, 11)
    assert date(2018, 12, 5) in e.nyse_holidays(2018) and date(2022, 6, 20) in e.nyse_holidays(2022)
    assert date(2022, 12, 31) not in e.nyse_holidays(2022) and date(2021, 12, 31) not in e.nyse_holidays(2021)


def test_live_dates_from_the_recorder():
    live = {"report_date": "2027-01-15", "report_time": "before_open", "state": "confirmed"}
    a = e.answer("NOSUCH", date(2027, 1, 5), live)      # no SEC rows read for a live day (hold-out)
    assert (a["report_date"], a["estimated"], a["days_to_report"]) == (date(2027, 1, 15), False, 10)
    assert e.live_row("JPM", date(2024, 1, 5)) is None


def test_unknown_without_history():
    assert "unknown" in e.answer("NOSUCH", date(2024, 1, 5))


def _engine(ticker, day):
    """The signal through the engine, as Groups read it (daily candles labelled 00:00 UTC of their date)."""
    import pandas as pd

    import signal_library as sl
    from signal_library import engine
    from signal_library.core import SignalRef
    idx = pd.bdate_range(end=pd.Timestamp(day), periods=30, tz="UTC")
    fr = pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0, "forming": False}, index=idx)
    ctx = sl.DataContext("equity", ticker, candle_loader=lambda k, a, tf: {"frame": fr, "session": None, "source": "t"},
                         now=pd.Timestamp(day, tz="UTC") + pd.Timedelta(hours=22))
    return list(engine.evaluate([SignalRef("dates.earnings", 1, "1D", ())], ctx).values())[0]


def test_through_the_engine_the_judged_day_is_the_candle_date():
    assert _engine("JPM", "2024-10-01").value["days_to_report"] == 10
    assert _engine("NVDA", "2024-08-01").value["days_to_report"] == 21
    r = _engine("NVDA", "2024-08-22")
    assert r.value["overdue"] and r.value["days_to_report"] is None
    assert _engine("NVDA", "2024-08-29").value["days_since_report"] == 0


def test_no_later_filing_changes_an_earlier_answer():
    # BSX, 21 Apr 2020 (quant/QA): with only what was public that day, the last report was 19 days earlier
    assert e.answer("BSX", date(2020, 4, 21))["days_since_report"] == 19
    # AXP filed before the open on 18 Apr 2019: the reaction is that day, whatever its habit
    assert [r for r in e.reports("AXP", date(2019, 4, 18)) if r[0] == date(2019, 4, 18)][0][1] == "before_open"


def test_earnings_box_windows(monkeypatch):
    """Rocks ahead for a confirmed date, from the last trading day before the reaction until it (approved design)."""
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    from datetime import datetime, timezone

    import rocks
    u = timezone.utc

    def at(live, *when):
        monkeypatch.setattr(e, "live_row", lambda t, d: live)
        b = rocks.earnings_box("NOSUCH", datetime(*when, tzinfo=u))
        return None if not b or b.get("report_date") is None else (b["warning"], b["days"])
    ac = {"report_date": "2027-01-22", "report_time": "after_close", "state": "confirmed"}          # a Friday
    assert at(ac, 2027, 1, 21, 15) == (False, 4)
    assert at(ac, 2027, 1, 22, 15) == (True, 3)                     # Friday: reacts on Monday
    assert at(ac, 2027, 1, 25, 13) == (True, 1)                     # Monday before the open
    assert at(ac, 2027, 1, 25, 15) is None                          # after the open: reported (no warning, no next)
    bo = {"report_date": "2027-01-20", "report_time": "before_open", "state": "confirmed"}
    assert at(bo, 2027, 1, 19, 15) == (True, 1) and at(bo, 2027, 1, 20, 15) is None
    gone = rocks.earnings_box("NOSUCH", datetime(2027, 1, 20, 15, tzinfo=u))
    assert gone["reported"]["date"] == "2027-01-20" and gone["report_date"] is None   # a stand-in until the filing
    assert at({**bo, "state": "estimated"}, 2027, 1, 19, 15) == (False, 1)    # never on an estimated date
    # unknown time / during the session on the day itself: kept until the next open / noon New York (QA, 16 Dec 2026)
    un = {"report_date": "2027-01-21", "report_time": "unknown", "state": "confirmed"}            # a Thursday
    assert at(un, 2027, 1, 21, 15) == (True, 0)                     # 10:00 New York on the day
    assert at(un, 2027, 1, 22, 14) == (True, 0)                     # Friday 09:00 New York: before the next open
    assert at(un, 2027, 1, 22, 15) is None                          # after that open: done
    fr = {"report_date": "2027-01-22", "report_time": "unknown", "state": "confirmed"}            # a Friday
    assert at(fr, 2027, 1, 23, 16) == (True, 0)                     # Saturday 11:00 New York: still held
    assert at(fr, 2027, 1, 25, 13) == (True, 0)                     # Monday 08:00: until the open
    assert at(fr, 2027, 1, 25, 15) is None                          # Monday after the open: done
    ds = {**un, "report_time": "during_session"}
    assert at(ds, 2027, 1, 21, 20, 59) == (True, 0)                 # 15:59 New York
    assert at(ds, 2027, 1, 21, 21, 1) is None                       # after the close: done


def test_watch_rock_day_only_without_a_clock_time(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    from datetime import datetime, timezone

    import rocks
    monkeypatch.setattr(e, "live_row", lambda t, d: {"report_date": "2027-01-21", "report_time": "unknown", "state": "confirmed"})
    monkeypatch.setattr(rocks, "asset_rocks", lambda *a, **k: [])
    r = rocks.watch_rock("NOSUCH", "equity", datetime(2027, 1, 21, 15, tzinfo=timezone.utc))
    assert r["names"] == ["Earnings"] and r["day"] == [{"date": "2027-01-21", "time": "unknown"}]


# ---- the twice-daily SEC reads (plan docs/research/phase5_c2_sec_daily_plan_2026-12-16.md) ------------------------------
def _db(monkeypatch, filings, checks=None):
    from datetime import datetime
    ny = e.NY
    rows = {"NOSUCH": sorted((datetime(*a, tzinfo=ny), datetime(*s, tzinfo=ny), acc) for a, s, acc in filings)}
    monkeypatch.setattr(e, "_db_refresh", lambda: None)
    monkeypatch.setitem(e._DB, "filings", rows)
    monkeypatch.setitem(e._DB, "checks", {t: [datetime(*c, tzinfo=ny) for c in v] for t, v in (checks or {}).items()})
    monkeypatch.setitem(e._DB, "checks_from", date(2026, 12, 1))
    _db.n = getattr(_db, "n", 1000) + 1                     # a fresh cache key every time (the cache keys on it)
    monkeypatch.setitem(e._DB, "version", _db.n)


_YEAR = [((2026, 1, 21, 16, 5), (2026, 1, 21, 16, 20), "a1"), ((2026, 4, 21, 16, 5), (2026, 4, 21, 16, 20), "a2"),
         ((2026, 7, 21, 16, 5), (2026, 7, 21, 16, 20), "a3"), ((2026, 10, 20, 16, 5), (2026, 10, 20, 16, 20), "a4")]
_JAN = ((2027, 1, 20, 16, 5), (2027, 1, 20, 16, 20), "a5")                      # reported Wed 20 Jan after the close


def test_live_sec_reads_stop_a_false_due_any_day(monkeypatch):
    _db(monkeypatch, _YEAR + [_JAN], checks={"NOSUCH": [(2027, 1, 21, 16, 20)]})
    a = e.answer("NOSUCH", date(2027, 1, 22), live=True, rules=2)
    assert not a["overdue"] and a["report_date"] == date(2027, 4, 20) and a["days_since_report"] == 1
    _db(monkeypatch, _YEAR)                                                          # the read never got it
    assert e.answer("NOSUCH", date(2027, 1, 22), live=True, rules=2)["overdue"]
    assert "unknown" in e.answer("NOSUCH", date(2027, 1, 22))                       # studies: the file alone


def test_a_filing_seen_later_never_changes_an_earlier_day(monkeypatch):
    late = ((2027, 1, 20, 16, 5), (2027, 1, 25, 10, 27), "a5")                       # first read on the 25th
    _db(monkeypatch, _YEAR + [late])
    assert e.answer("NOSUCH", date(2027, 1, 22), live=True, rules=2)["overdue"]
    assert not e.answer("NOSUCH", date(2027, 1, 25), live=True, rules=2)["overdue"]


def test_checked_per_share_and_over_christmas(monkeypatch):
    _db(monkeypatch, _YEAR, checks={"NOSUCH": [(2026, 12, 24, 16, 20)]})
    assert e.checked("NOSUCH", date(2026, 12, 28), True)        # Thu 24 evening read covers Mon 28 (25th is a holiday)
    assert not e.checked("OTHER", date(2026, 12, 28), True)     # this share's read failed
    assert not e.checked("NOSUCH", date(2026, 12, 29), True)    # no read since Mon 28 16:00
    assert e.checked("OTHER", date(2026, 12, 29), False)        # studies: the file is the whole truth
    _db(monkeypatch, _YEAR, checks={"NOSUCH": [(2026, 12, 23, 16, 20), (2026, 12, 24, 10, 27)]})
    assert e.checked("NOSUCH", date(2026, 12, 24), True)                       # the page, during the day
    assert not e.checked("NOSUCH", date(2026, 12, 24), True, end_of_day=True)  # the closing answer needs a read
    _db(monkeypatch, _YEAR, checks={"NOSUCH": [(2026, 12, 24, 16, 2)]})        # at or after 16:00 that day
    assert e.checked("NOSUCH", date(2026, 12, 24), True, end_of_day=True)
    a = e.answer("NOSUCH", date(2026, 12, 29), live=True, rules=2)
    assert a["checked"] is False and a["days_since_report"] is None


def test_confirmed_date_kept_on_its_own_reaction_day(monkeypatch):
    _db(monkeypatch, _YEAR, checks={"NOSUCH": [(2027, 1, 20, 16, 20), (2027, 1, 21, 10, 27)]})
    live = {"report_date": "2027-01-21", "report_time": "before_open", "state": "confirmed"}
    a2 = e.answer("NOSUCH", date(2027, 1, 21), live, live=True, rules=2)
    assert a2["report_date"] == date(2027, 1, 21) and a2["days_to_report"] == 0 and not a2["overdue"]
    assert e.answer("NOSUCH", date(2027, 1, 21), live, live=True, rules=1)["overdue"]     # @1 as it was


def test_sec_read_keeps_the_first_sighting(monkeypatch):
    from datetime import datetime, timezone

    import sec_filings_read as r
    calls = []

    class T:
        def __init__(self, name): self.name = name
        def upsert(self, rows, **kw): calls.append((self.name, rows, kw)); return self
        def execute(self): return None

    class Db:
        def table(self, name): return T(name)
    f = [{"accession": "x1", "ticker": "AAA", "form": "8-K", "accepted_at": "2027-01-20T21:05:00+00:00"},
         {"accession": "x2", "ticker": "AAA", "form": "8-K/A", "accepted_at": "2027-01-20T21:30:00+00:00"}]
    r.save(Db(), f, ["AAA"], datetime(2027, 1, 20, 21, 20, tzinfo=timezone.utc))
    assert calls[0][0] == "sec_earnings_filings" and calls[0][2]["ignore_duplicates"] and len(calls[0][1]) == 2
    assert calls[0][2]["on_conflict"] == "accession,ticker"           # share classes filing together keep a row each
    assert calls[1][0] == "sec_reads" and calls[1][1][0]["read_on"] == "2027-01-20"


def test_box_shows_the_report_just_made_for_five_trading_days(monkeypatch):
    from datetime import datetime, timezone

    import rocks
    _db(monkeypatch, _YEAR + [_JAN], checks={"NOSUCH": [(2027, 1, d, 16, 20) for d in range(19, 30)]})
    monkeypatch.setattr(e, "live_row", lambda t, d: None)
    box = lambda *w: rocks.earnings_box("NOSUCH", datetime(*w, tzinfo=timezone.utc))
    b = box(2027, 1, 21, 15)                                          # Thu 10:00 New York: the reaction day
    assert b["reported"] == {"date": "2027-01-20", "time": "after_close", "days_ago": 1} and not b["warning"]
    assert box(2027, 1, 27, 15)["reported"]["days_ago"] == 7          # Wed 27th: 4 trading days on
    assert box(2027, 1, 28, 15)["reported"] is None                   # Thu 28th: the 6th trading day


def test_old_day_checks_looked_up_once_and_recent_days_never_kept(monkeypatch):
    calls = []

    def get(table, params):
        calls.append(params)
        return [{"read_at": "2026-11-27T21:20:00+00:00"}]
    monkeypatch.setattr(e, "SEC_FROM", date(2026, 11, 1))
    monkeypatch.setattr(e, "_db_refresh", lambda: None)
    monkeypatch.setattr(e, "_db_get", get)
    monkeypatch.setitem(e._DB, "checks", {})
    monkeypatch.setitem(e._DB, "checks_from", None)            # the refresh never worked: every day is looked up
    e._OLD_CHECKS.clear()
    e._FAILED.clear()
    assert e.checked("NOSUCH", date(2026, 11, 30), True) and e.checked("NOSUCH", date(2026, 11, 30), True)
    assert len(calls) == 1                                       # an old day: looked up once, same answer again
    today = e.datetime.now(e.NY).date()
    e.checked("NOSUCH", today, True)
    e.checked("NOSUCH", today, True)
    assert len(calls) == 3                                       # today: never kept, so a later read is seen


def test_studies_read_the_file_alone():
    import importlib
    import signal_library.signals_dates as sd
    src = importlib.util.find_spec(sd.__name__).origin
    assert "live = earnings_dates.LIVE and not isinstance(ctx, ReplayContext)" in open(src, encoding="utf-8").read()


def test_yesterday_answered_from_memory(monkeypatch):
    calls = []
    monkeypatch.setattr(e, "_db_get", lambda *a: calls.append(a) or [])
    monkeypatch.setitem(e._DB, "checks", {"AAA": []})
    today = e.datetime.now(e.NY).date()
    monkeypatch.setitem(e._DB, "checks_from", today - e.timedelta(days=7))
    e._checks("AAA", today - e.timedelta(days=1))
    e._checks("AAA", today - e.timedelta(days=1))
    assert calls == []


def test_box_holds_and_stands_in_when_the_estimate_matches_the_date(monkeypatch):
    """QA 16 Dec: last year's estimate on the same day as the confirmed unknown-time date; then no filing read yet."""
    from datetime import datetime, timezone

    import rocks
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    last = ((2026, 1, 23, 16, 5), (2026, 1, 23, 16, 20), "b1")                     # Fri 23 Jan 2026, after the close
    _db(monkeypatch, _YEAR[1:] + [last], checks={"NOSUCH": [(2027, 1, d, 16, 20) for d in range(18, 30)]})
    monkeypatch.setattr(e, "live_row", lambda t, d: {"report_date": "2027-01-22", "report_time": "unknown", "state": "confirmed"})
    box = lambda *w: rocks.earnings_box("NOSUCH", datetime(*w, tzinfo=timezone.utc))
    assert box(2027, 1, 22, 22)["warning"]                            # Fri 17:00 New York
    assert box(2027, 1, 23, 17)["warning"]                            # Sat 12:00: held
    assert box(2027, 1, 25, 13)["warning"]                            # Mon 08:00: held
    b = box(2027, 1, 25, 15)                                          # Mon 10:00, filing not read yet
    assert b["report_date"] is None and b["reported"]["date"] == "2027-01-22"
