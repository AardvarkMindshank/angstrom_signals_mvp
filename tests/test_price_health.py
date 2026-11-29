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
