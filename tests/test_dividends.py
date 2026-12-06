"""💵 Dividends (data_fetchers.stock_dividend, dividend_alerts.py)."""
from datetime import date, datetime

import pandas as pd

import data_fetchers


class FakeTicker:
    def __init__(self, divs, cal):
        self.dividends, self.calendar = divs, cal


def _patch(monkeypatch, divs, cal):
    class Y:
        @staticmethod
        def Ticker(_s):
            return FakeTicker(divs, cal)
    monkeypatch.setattr(data_fetchers, "_yahoo", lambda: Y)


def test_a_quarterly_payer_with_the_next_ex_date_announced(monkeypatch):
    idx = pd.to_datetime(["2026-03-13", "2026-06-12", "2026-09-15", "2025-12-12"]).tz_localize("America/New_York")
    _patch(monkeypatch, pd.Series([0.51, 0.51, 0.51, 0.485], index=idx), {"Ex-Dividend Date": date(2026, 12, 8), "Dividend Date": date(2026, 12, 15)})
    d = data_fetchers.stock_dividend("KO", today=date(2026, 12, 6))
    assert d["pays"] and d["next_ex"] == "2026-12-08" and d["next_pay"] == "2026-12-15"
    assert d["last_amount"] == 0.51 and d["last_ex"] == "2026-09-15" and d["per_year"] == 4
    assert abs(d["year_total"] - 2.015) < 1e-9


def test_yahoos_next_date_that_is_the_one_already_paid_is_not_shown_as_next(monkeypatch):
    idx = pd.to_datetime(["2026-12-08"]).tz_localize("America/New_York")
    _patch(monkeypatch, pd.Series([0.51], index=idx), {"Ex-Dividend Date": date(2026, 12, 8)})
    d = data_fetchers.stock_dividend("KO", today=date(2026, 12, 7))
    assert d["next_ex"] is None and d["last_ex"] == "2026-12-08"


def test_a_stock_that_pays_none(monkeypatch):
    _patch(monkeypatch, pd.Series([], dtype=float), {})
    assert data_fetchers.stock_dividend("TSLA", today=date(2026, 12, 6)) == {"pays": False}


def test_yahoo_failing_saves_nothing(monkeypatch):
    class Y:
        @staticmethod
        def Ticker(_s):
            raise RuntimeError("down")
    monkeypatch.setattr(data_fetchers, "_yahoo", lambda: Y)
    assert data_fetchers.stock_dividend("KO") is None


def test_the_alert_goes_the_trading_day_before_and_is_off_by_default():
    import dividend_alerts as da

    assert not da.on({}) and not da.on({"dividend_alerts": False}) and da.on({"dividend_alerts": True})
    assert da.due({"next_ex": "2026-12-08"}, date(2026, 12, 7))                 # Monday's date, asked on Monday's eve
    assert da.due({"next_ex": "2026-12-14"}, date(2026, 12, 11))                # a Monday ex-date: alerted on Friday
    assert not da.due({"next_ex": None}, date(2026, 12, 7))
    text = da.message("KO", {"next_ex": "2026-12-08", "last_amount": 0.51}, 70.0, date(2026, 12, 7))
    assert "KO" in text and "0.51" in text and "0.73%" in text and "tomorrow" in text
