"""The daily price health check: missing days, stale saves and readings behind their prices."""
from datetime import date, datetime, timedelta, timezone

import price_health as ph

NOW = datetime(2026, 11, 29, 2, 30, tzinfo=timezone.utc)      # Sunday morning UTC


def crypto_row(days, as_of="2026-11-28", saved="2026-11-29T01:35:00+00:00"):
    return {"asset_key": "Crypto|bitcoin", "kind": "Crypto", "days": days, "as_of": as_of, "prices_updated_at": saved}


def span(last, n):
    return [(last - timedelta(days=i)).isoformat() for i in range(n)][::-1]


def test_the_lost_day_of_28_november_is_found():
    days = span(date(2026, 11, 27), 39) + ["2026-11-29"]
    issues = ph.check(crypto_row(days, as_of="2026-11-27"), NOW)
    assert any("missing 2026-11-28" in x for x in issues)


def test_a_healthy_crypto_history():
    assert ph.check(crypto_row(span(date(2026, 11, 29), 40)), NOW) == []


def test_readings_behind_and_stale_saves():
    issues = ph.check(crypto_row(span(date(2026, 11, 29), 40), as_of="2026-11-26", saved="2026-11-27T01:00:00+00:00"), NOW)
    assert any("readings dated 2026-11-26" in x for x in issues) and any("last saved" in x for x in issues)


def test_stocks_skip_weekends_and_thanksgiving():
    assert date(2026, 11, 26) in ph.nyse_holidays(2026)           # Thanksgiving
    assert ph.last_finished("Stock", NOW) == date(2026, 11, 27)   # Friday's session
    days = [d.isoformat() for d in ph.expected_days("Stock", date(2026, 11, 27))]
    row = {"asset_key": "Stock|AAPL", "kind": "Stock", "days": days, "as_of": "2026-11-27", "prices_updated_at": "2026-11-28T22:00:00+00:00"}
    assert ph.check(row, NOW) == []
    row["days"] = [d for d in days if d != "2026-11-25"]
    assert any("missing 2026-11-25" in x for x in ph.check(row, NOW))


def test_holidays_are_right():
    h = ph.nyse_holidays(2026)
    assert date(2026, 4, 3) in h and date(2026, 7, 3) in h and date(2026, 12, 25) in h   # Good Friday, July 4th observed
    assert date(2027, 12, 31) not in ph.nyse_holidays(2027)                              # New Year 2028 is a Saturday


class _DB:
    def __init__(self):
        self.notes = []

    def table(self, name):
        db = self

        class Q:
            def select(self, *a): return self
            def eq(self, *a): return self
            def insert(self, row): db.notes.append((name, row)); return self
            def execute(self):
                class R: data = [{"user_id": "admin-1"}]
                return R()
        return Q()


def test_admins_are_told_only_when_problems_are_left():
    db, sent = _DB(), []
    assert ph.tell_admins(db, {"checked": 5, "mended": 1, "problems": []}, send=lambda *a: sent.append(a), admins=["a@x"]) == 0
    assert not db.notes and not sent
    told = ph.tell_admins(db, {"checked": 5, "mended": 1, "problems": [{"asset_key": "Crypto|bitcoin", "issues": ["missing 2026-11-28"]}]},
                          send=lambda *a: sent.append(a) or True, admins=["a@x"])
    assert told == 1 and db.notes[0][1]["alert_type"] == "price_health" and "bitcoin" in db.notes[0][1]["message"]
    assert len(sent) == 1 and "1 problem left" in sent[0][1]


def test_european_bars_keep_their_own_date():
    import pandas as pd
    from market_store import records_from_frame
    idx = pd.DatetimeIndex(["2026-11-23 00:00", "2026-11-24 00:00"]).tz_localize("Europe/Berlin")
    f = pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0}, index=idx)
    assert [r["t"] for r in records_from_frame(f)] == ["2026-11-23", "2026-11-24"]


def test_a_late_newest_session_waits_for_the_second_check():
    first = datetime(2026, 12, 2, 2, 20, tzinfo=timezone.utc)        # 21:20 in New York: 1 Dec's session is the newest
    second = datetime(2026, 12, 2, 6, 20, tzinfo=timezone.utc)
    late = {"asset_key": "Stock|AAPL", "issues": ["missing 2026-12-01"]}
    gap = {"asset_key": "Stock|MSFT", "issues": ["missing 2026-11-24"]}
    coin = {"asset_key": "Crypto|bitcoin", "issues": ["missing 2026-12-01"]}
    report = {"problems": [late, gap, coin]}
    assert ph.only_late(late, first) and not ph.only_late(gap, first) and not ph.only_late(coin, first)
    assert ph.to_tell(report, first)["problems"] == [gap, coin]        # told now; AAPL waits
    assert ph.to_tell(report, second)["problems"] == [late]           # still missing at 06:20: told then, once


def test_the_dollar_index_keeps_new_yorks_calendar():
    # DX-Y.NYB (ICE Futures US, New York) has no Thanksgiving bar, and its bar for today appears before the day ends.
    now = datetime(2026, 12, 10, 6, 21, tzinfo=timezone.utc)
    assert ph.new_york("Stock|DX-Y.NYB") and ph.new_york("Stock|AAPL") and not ph.new_york("Stock|SAP.DE")
    days = [d.isoformat() for d in ph.expected_days("Stock", date(2026, 12, 9))] + ["2026-12-10"]
    assert "2026-11-26" not in days
    row = {"asset_key": "Stock|DX-Y.NYB", "kind": "Stock", "days": days, "as_of": "2026-12-09",
           "prices_updated_at": "2026-12-10T06:00:00+00:00"}
    assert ph.check(row, now) == []
    row["asset_key"] = "Stock|SAP.DE"                                  # a European listing still expects every weekday
    assert any("missing 2026-11-26" in x for x in ph.check(row, now))


# 19 Dec 2026: the probe tries other ranges and the next contracts itself when the daily series is short
def test_next_contracts_names_months_with_the_exchange():
    from datetime import date

    from price_health import next_contracts

    assert next_contracts("CC=F", "NYB", today=date(2026, 12, 19), months=3) == ["CCF27.NYB", "CCG27.NYB", "CCH27.NYB"]
    assert next_contracts("AAPL", "NMS", today=date(2026, 12, 19)) == []
    assert next_contracts("CC=F", None, today=date(2026, 12, 19)) == []


def test_probe_ranges_reports_each_try_and_survives_errors():
    from datetime import date

    import pandas as pd

    from price_health import PROBE_RANGES, probe_ranges

    class FakeTicker:
        history_metadata = {"exchangeName": "NYB"}

        def __init__(self, sym):
            self.sym = sym

        def history(self, **kw):
            if self.sym == "CCG27.NYB":
                raise ValueError("no such contract")
            if self.sym == "CC=F" and kw.get("interval") != "1h":
                return pd.DataFrame({"Close": [5595.0]}, index=pd.to_datetime(["2026-12-18"]))
            return pd.DataFrame({"Close": [1.0, 2.0]}, index=pd.to_datetime(["2026-12-17", "2026-12-18"]))

    class FakeYF:
        Ticker = FakeTicker

    lines = probe_ranges(FakeYF, "CC=F", today=date(2026, 12, 19))
    assert len(lines) == len(PROBE_RANGES) + 6
    assert "1 rows" in lines[0] and "2 rows" in lines[len(PROBE_RANGES) - 1]
    assert any("CCG27.NYB: ValueError" in line for line in lines)


def test_an_exchange_abroad_keeps_its_own_holidays():
    # 29 Dec 2026: Siemens (SIE.DE) was reported missing 24 and 25 December, days Xetra was shut. Xetra's own calendar
    # is used now; a weekday it did trade (23 Dec) is still reported, and a listing with no known calendar says so.
    now = datetime(2026, 12, 29, 6, 21, tzinfo=timezone.utc)
    assert ph.exchange_calendar("Stock|SIE.DE") == "XETR" and ph.exchange_calendar("Stock|AAPL") is None
    weekdays = [d.isoformat() for d in ph.expected_days("Stock", date(2026, 12, 28), us=False)]
    held = [d for d in weekdays if d not in ("2026-12-24", "2026-12-25")]
    row = {"asset_key": "Stock|SIE.DE", "kind": "Stock", "days": held, "as_of": "2026-12-28",
           "prices_updated_at": "2026-12-29T06:00:00+00:00"}
    assert ph.check(row, now) == []
    row["days"] = [d for d in held if d != "2026-12-23"]
    assert any("missing 2026-12-23" in x and "calendar" not in x for x in ph.check(row, now))
    row["asset_key"], row["days"] = "Stock|ABC.XX", held                # unknown suffix: weekdays, and it says so
    issues = ph.check(row, now)
    assert any("missing 2026-12-24, 2026-12-25" in x and "SUFFIX_CALENDARS" in x for x in issues)
