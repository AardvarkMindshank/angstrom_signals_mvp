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
