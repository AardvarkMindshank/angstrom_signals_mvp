"""Phase 5 recorders (14 Dec 2026): futures contracts and the next report date of each share, as seen each day."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import equity_universe as eu
import futures_recorder as fr

NY = ZoneInfo("America/New_York")


def test_every_active_contract_in_the_next_13_months():
    gold = fr.contracts("GC=F", date(2026, 12, 14))
    assert [c for c, _ in gold] == ["GCZ26.CMX", "GCG27.CMX", "GCJ27.CMX", "GCM27.CMX", "GCQ27.CMX", "GCV27.CMX",
                                    "GCZ27.CMX"]
    gas = [c for c, _ in fr.contracts("NG=F", date(2026, 12, 14))]
    assert gas[0] == "NGZ26.NYM" and "NGZ27.NYM" in gas and len(gas) == 14    # December to December: 12 months apart
    assert "LE=F" in fr.ROOTS and len(fr.ROOTS) == 17


def test_only_settled_days_and_live_contracts_are_kept():
    prices = {"BZZ26.NYM": [("2026-10-30", 60.0, 1.0)],                      # expired weeks ago: left out
              "BZF27.NYM": [("2026-11-27", 61.0, 1.0)],                      # expired: left out
              "BZG27.NYM": [("2026-12-11", 62.0, 9e4), ("2026-12-14", 62.5, 8e4), ("2026-12-15", 62.9, 1e3)],
              "BZH27.NYM": [("2026-12-14", 63.0, 5e4)]}
    evening = datetime(2026, 12, 14, 19, 30, tzinfo=NY)
    rows = fr.rows_for("BZ=F", evening, prices)
    assert sorted({r["contract"] for r in rows}) == ["BZG27.NYM", "BZH27.NYM"]
    assert max(r["trade_date"] for r in rows) == "2026-12-14"              # the session dated the 15th isn't final
    late = datetime(2026, 12, 15, 2, 0, tzinfo=NY)                         # a run delayed past midnight
    assert max(r["trade_date"] for r in fr.rows_for("BZ=F", late, prices)) == "2026-12-14"
    morning = datetime(2026, 12, 15, 11, 0, tzinfo=NY)                     # a run by hand during the session
    assert fr.last_final_day(morning) == date(2026, 12, 14)


def test_the_next_report_with_yahoos_own_flag():
    day = "2026-12-14"
    t = int(datetime(2027, 1, 28, 16, 30, tzinfo=NY).timestamp())
    assert eu.next_report({"earningsTimestampStart": t, "earningsTimestampEnd": t, "isEarningsDateEstimate": False},
                          day) == {"report_date": "2027-01-28", "report_time": "after_close", "state": "confirmed"}
    assert eu.next_report({"earningsTimestampStart": t, "isEarningsDateEstimate": True}, day)["state"] == "estimated"
    assert eu.next_report({"earningsTimestampStart": t}, day)["state"] == "unknown"
    wide = eu.next_report({"earningsTimestampStart": t, "earningsTimestampEnd": t + 5 * 86400,
                           "isEarningsDateEstimate": False}, day)
    assert wide["state"] == "estimated" and wide["report_time"] == "unknown"              # a window is never confirmed
    t2 = int(datetime(2027, 4, 29, 7, 0, tzinfo=NY).timestamp())
    assert eu.next_report({"earningsTimestampStart": t2}, day)["report_time"] == "before_open"
    assert eu.next_report({}, day) is None


def test_a_date_only_stamp_keeps_its_day():
    utc_midnight = int(datetime(2027, 2, 3, tzinfo=timezone.utc).timestamp())        # 19:00 the evening before in NY
    assert eu.next_report({"earningsTimestampStart": utc_midnight}, "2026-12-14") == \
        {"report_date": "2027-02-03", "report_time": "unknown", "state": "unknown"}
    ny_midnight = int(datetime(2027, 2, 3, tzinfo=NY).timestamp())
    assert eu.next_report({"earningsTimestampStart": ny_midnight}, "2026-12-14")["report_date"] == "2027-02-03"


def test_the_report_just_made_is_not_the_next_one():
    past = int(datetime(2026, 12, 10, 16, 30, tzinfo=NY).timestamp())
    assert eu.next_report({"earningsTimestampStart": past}, "2026-12-14") is None
    today = int(datetime(2026, 12, 14, 7, 0, tzinfo=NY).timestamp())
    assert eu.next_report({"earningsTimestampStart": today}, "2026-12-14")["report_date"] == "2026-12-14"


class _Db:
    def __init__(self):
        self.calls = []

    def table(self, name):
        db = self

        class Q:
            def upsert(self, rows, **kw):
                db.calls.append(("upsert", name, rows, kw)); return self

            def insert(self, rows, **kw):
                db.calls.append(("insert", name, rows, kw)); return self

            def execute(self):
                return None
        return Q()


def test_one_row_per_share_checked_today_with_raw_fields_and_reason():
    db = _Db()
    raw = {"yahoo_start": 1801000000, "yahoo_end": 1801000000, "yahoo_estimate": False}
    u = {"reports": [{"ticker": "AAPL", "in_universe": True, "reason": "shown", "raw": raw,
                      "report": {"report_date": "2027-01-28", "report_time": "after_close", "state": "confirmed"}},
                     {"ticker": "MSFT", "in_universe": False, "reason": "none_shown", "raw": {}, "report": None}]}
    assert eu.record_reports(db, u, "2026-12-14") == 2
    (_, name, rows, kw), = db.calls
    assert name == "earnings_dates_seen" and kw["on_conflict"] == "ticker,seen_on,source"
    by = {r["ticker"]: r for r in rows}
    assert all(r["seen_on"] == "2026-12-14" and r["source"] == "yahoo" and r["seen_at"] for r in rows)   # rerun moves it
    assert by["AAPL"]["report_time"] == "after_close" and by["AAPL"]["yahoo_start"] == 1801000000
    assert by["AAPL"]["yahoo_estimate"] is False and by["AAPL"]["in_universe"] is True
    assert by["MSFT"]["report_date"] is None and by["MSFT"]["reason"] == "none_shown" and by["MSFT"]["yahoo_start"] is None


def test_every_share_checked_is_reported_in_the_list_or_not_and_failed_lookups_are_not():
    import pandas as pd
    good = {"price": 100.0, "volume_usd": 1e9, "days": 3000, "market_cap": 1e12, "next_earnings": None,
            "report_checked": True, "report": None, "report_raw": {}, "report_reason": "none_shown"}
    qs = {"AAA": good, "BBB": {**good, "price": 1.0}, "CCC": {**good, "report_checked": False}, "DDD": None}

    def quality_of(t):
        if t == "EEE":
            raise RuntimeError("down")
        return qs[t]
    u = eu.build([{"ticker": t} for t in ["AAA", "BBB", "CCC", "DDD", "EEE"]], quality_of,
                 now=pd.Timestamp("2026-12-14T23:00Z"))
    assert {r["ticker"]: r["in_universe"] for r in u["reports"]} == {"AAA": True, "BBB": False}


def test_the_calendar_date_is_recorded_when_the_quote_has_none(monkeypatch):
    import sys
    import types

    import pandas as pd

    idx = pd.to_datetime(["2026-12-11", "2026-12-14"])
    frame = pd.DataFrame({"Close": [10.0, 11.0], "Volume": [1e6, 1e6]}, index=idx)

    class T:
        def __init__(self, _):
            self.fast_info = {"market_cap": 1e9}
            self.info = {"quoteType": "EQUITY",
                         "earningsTimestampStart": int(datetime(2026, 10, 30, 16, 30, tzinfo=NY).timestamp())}
            self.calendar = {"Earnings Date": [date(2027, 1, 29)]}

        def history(self, **_):
            return frame
    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(Ticker=T))
    q = eu.quality("AAA", pd.Timestamp("2026-12-14T23:00Z"))
    assert q["report_checked"] and q["report_reason"] == "calendar"
    assert q["report"] == {"report_date": "2027-01-29", "report_time": "unknown", "state": "unknown"}
    assert q["report_raw"]["yahoo_start"] == int(datetime(2026, 10, 30, 16, 30, tzinfo=NY).timestamp())


def _run_main(monkeypatch, hour, roots_with_data):
    """futures_recorder.main with Yahoo and the database replaced; returns (upsert calls, result or SystemExit)."""
    import sys
    import types

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 14, hour, 45, tzinfo=NY).astimezone(tz)
    monkeypatch.setattr(fr, "datetime", Clock)
    prices = {}
    for root in roots_with_data:
        for c, _ in fr.contracts(root, date(2026, 12, 14))[1:4]:
            prices[c] = [("2026-12-11", 10.0, 5.0), ("2026-12-14", 11.0, 6.0)]
    monkeypatch.setattr(fr, "_download", lambda tickers: {t: v for t, v in prices.items() if t in tickers})
    monkeypatch.setattr(fr, "_open_interest", lambda c: 1234.0)
    db = _Db()
    monkeypatch.setitem(sys.modules, "supabase", types.SimpleNamespace(create_client=lambda *a: db))
    monkeypatch.setenv("SUPABASE_URL", "x"); monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "x")
    try:
        out = fr.main()
    except SystemExit as e:
        out = e
    return db.calls, out


def test_evening_run_keeps_open_interest_readings_apart_and_never_first_seen(monkeypatch):
    calls, out = _run_main(monkeypatch, 19, list(fr.ROOTS))
    assert isinstance(out, str)
    ups = [c for c in calls if c[0] == "upsert"]
    rows = [r for _, _, batch, _ in ups for r in batch]
    assert rows and all("first_seen_at" not in r and r["last_seen_at"] and "open_interest" not in r for r in rows)
    (_, name, reads, _), = [c for c in calls if c[0] == "insert"]
    assert name == "futures_open_interest" and len(reads) == len(fr.ROOTS) * fr.OPEN_INTEREST_CONTRACTS
    assert all(r["open_interest"] == 1234.0 and r["read_at"] and r["read_on"] == "2026-12-14"
               and r["newest_trade_date"] == "2026-12-14" for r in reads)


def test_daytime_run_reads_no_open_interest(monkeypatch):
    calls, _ = _run_main(monkeypatch, 11, list(fr.ROOTS))
    assert calls and not [c for c in calls if c[0] == "insert"]


def test_saves_what_it_got_then_fails_when_yahoo_stops_serving(monkeypatch):
    calls, out = _run_main(monkeypatch, 19, list(fr.ROOTS)[:10])
    assert [c for c in calls if c[0] == "upsert"] and isinstance(out, SystemExit) and "7 commodities" in str(out)


def test_one_download_read_into_closes():
    import pandas as pd
    idx = pd.to_datetime(["2026-12-11", "2026-12-14"])
    frame = pd.concat({"CLF27.NYM": pd.DataFrame({"Close": [60.0, 61.0], "Volume": [1e5, 2e5]}, index=idx),
                       "CLG27.NYM": pd.DataFrame({"Close": [float("nan")] * 2, "Volume": [0.0, 0.0]}, index=idx)},
                      axis=1)
    out = fr._closes(frame, ["CLF27.NYM", "CLG27.NYM", "CLH27.NYM"])
    assert out == {"CLF27.NYM": [("2026-12-11", 60.0, 1e5), ("2026-12-14", 61.0, 2e5)]}


def _fake_ticker(monkeypatch, info=None, info_error=None, calendar=None):
    import sys
    import types

    import pandas as pd
    idx = pd.to_datetime(["2026-12-11", "2026-12-14"])
    frame = pd.DataFrame({"Close": [10.0, 11.0], "Volume": [1e6, 1e6]}, index=idx)
    asked = []

    class T:
        fast_info = {"market_cap": 1e9}

        def __init__(self, _):
            pass

        @property
        def info(self):
            if info_error:
                raise info_error
            return info

        @property
        def calendar(self):
            asked.append("calendar")
            return calendar

        def history(self, **_):
            return frame
    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(Ticker=T))
    return asked


def test_a_failed_quote_lookup_is_not_checked(monkeypatch):
    import pandas as pd
    _fake_ticker(monkeypatch, info_error=RuntimeError("rate limited"), calendar={"Earnings Date": [date(2027, 1, 29)]})
    q = eu.quality("AAA", pd.Timestamp("2026-12-14T23:00Z"))
    assert not q["report_checked"] and q["report"] is None
    assert q["next_earnings"] == "2027-01-29"                      # the funnels' date is unaffected


def test_the_funnels_date_still_comes_from_the_calendar(monkeypatch):
    import pandas as pd
    t = int(datetime(2027, 1, 28, 16, 30, tzinfo=NY).timestamp())
    asked = _fake_ticker(monkeypatch, info={"quoteType": "EQUITY", "earningsTimestampStart": t},
                         calendar={"Earnings Date": [date(2027, 1, 27)]})
    q = eu.quality("AAA", pd.Timestamp("2026-12-14T23:00Z"))
    assert asked == ["calendar"] and q["next_earnings"] == "2027-01-27"          # unchanged live input
    assert q["report"]["report_date"] == "2027-01-28" and q["report_reason"] == "shown"   # the recorder keeps Yahoo's


def test_download_retries_when_yahoo_sends_empty_columns(monkeypatch):
    import sys
    import types

    import pandas as pd
    idx = pd.to_datetime(["2026-12-11", "2026-12-14"])
    tickers = [c for root in fr.ROOTS for c, _ in fr.contracts(root, date(2026, 12, 14))[:1]]
    full = pd.concat({t: pd.DataFrame({"Close": [1.0, 2.0], "Volume": [1.0, 1.0]}, index=idx) for t in tickers}, axis=1)
    empty = pd.concat({t: pd.DataFrame({"Close": [float("nan")] * 2, "Volume": [0.0] * 2}, index=idx)
                       for t in tickers}, axis=1)
    answers = [empty, full]
    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(download=lambda *a, **k: answers.pop(0)))
    import time
    monkeypatch.setattr(time, "sleep", lambda s: None)
    assert len(fr._download(tickers)) == len(tickers) and not answers


def test_admin_watch_flags_a_recorder_that_stopped(monkeypatch):
    import admin_watch as aw

    class Q:
        def __init__(self, name):
            self.name = name

        def __getattr__(self, _):
            return lambda *a, **k: self

        def execute(self):
            day = {"futures_contracts": {"trade_date": "2026-12-04", "root": "CL=F"},
                   "futures_open_interest": {"read_on": "2026-12-14"},
                   "earnings_dates_seen": {"seen_on": "2026-12-14", "ticker": "AAA"}}.get(self.name)
            return type("R", (), {"data": [day] if day else []})()

    db = type("Db", (), {"table": lambda self, n: Q(n)})()
    line = [x for x in aw.report(db, datetime(2026, 12, 14, 23, 50, tzinfo=timezone.utc)) if x.startswith("RECORDERS")]
    assert line and line[0].startswith("RECORDERS: STALE")


def _recorders_line(days: dict, now):
    import admin_watch as aw

    class Q:
        def __init__(self, name):
            self.name = name

        def __getattr__(self, _):
            return lambda *a, **k: self

        def execute(self):
            day = days.get(self.name)
            return type("R", (), {"data": [day] if day else []})()

    db = type("Db", (), {"table": lambda self, n: Q(n)})()
    return [x for x in aw.report(db, now) if x.startswith("RECORDERS")][0]


def test_admin_watch_report_dates_not_stale_over_a_holiday_weekend():
    # 28 Dec 2026, 06:52 UTC: last read 24 Dec, then Christmas (Friday) and the weekend; no read was due
    days = {"futures_contracts": {"trade_date": "2026-12-24", "root": "CL=F"},
            "futures_open_interest": {"read_on": "2026-12-25"},
            "earnings_dates_seen": {"seen_on": "2026-12-24", "ticker": "AAA"}}
    assert _recorders_line(days, datetime(2026, 12, 28, 6, 52, tzinfo=timezone.utc)).startswith("RECORDERS: ok")
    # two trading days with no read (Mon 28 and Tue 29 Dec) is stale
    days["futures_contracts"]["trade_date"] = days["futures_open_interest"]["read_on"] = "2026-12-29"
    assert _recorders_line(days, datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)).startswith("RECORDERS: STALE")
