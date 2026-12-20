"""Yahoo publishes the newest finished session late: its row is blank, or (dollar index) left out, for hours."""
import numpy as np
import pandas as pd
import pytest

import chart_data
import data_fetchers as df

NY = "America/New_York"


def daily(days, blank=()):
    idx = pd.DatetimeIndex([pd.Timestamp(d, tz=NY) for d in days])
    out = pd.DataFrame({"Open": 330.0, "High": 335.0, "Low": 329.0, "Close": 331.0, "Volume": 1000}, index=idx)
    for d in blank:
        out.loc[pd.Timestamp(d, tz=NY), ["Open", "High", "Low", "Close"]] = np.nan
    return out


def five(start, periods, price=332.21):
    idx = pd.date_range(pd.Timestamp(start, tz=NY), periods=periods, freq="5min")
    close = price + np.arange(periods) * 0.001
    return pd.DataFrame({"Open": close, "High": close + 0.01, "Low": close - 0.01, "Close": close, "Volume": 5}, index=idx)


QUOTE = {"regularMarketTime": int(pd.Timestamp("2026-12-15 16:00:01", tz=NY).timestamp()), "regularMarketPrice": 327.68,
         "regularMarketDayHigh": 333.37, "regularMarketDayLow": 327.63}
DAYS = ["2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15"]


def clock(monkeypatch, when):
    real = pd.Timestamp
    fake = type("pd", (), {"__getattr__": lambda self, k: getattr(pd, k)})()

    class Stamp:
        def __new__(cls, *a, **k): return real(*a, **k)
        now = staticmethod(lambda tz=None: real(when, tz=NY).tz_convert(tz))

    fake.Timestamp = Stamp
    monkeypatch.setattr(df, "pd", fake)


@pytest.fixture
def yahoo(monkeypatch):
    df._LATE_OPENS.clear()
    clock(monkeypatch, "2026-12-16 01:50")
    state = {"daily": daily(DAYS, blank=DAYS[-1:]), "fine": five("2026-12-15 09:30", 78), "meta": dict(QUOTE), "asked": 0}

    class Ticker:
        def __init__(self, symbol): pass

        def history(self, interval="1d", **kw):
            if interval == "5m":
                state["asked"] += 1
                return state["fine"]
            return state["daily"].copy()

        @property
        def history_metadata(self): return state["meta"]

    monkeypatch.setattr(df, "_yahoo", lambda: type("Y", (), {"Ticker": Ticker}))
    return state


def test_a_blank_session_takes_the_official_close(yahoo):
    last = df._history_from_yahoo("AAPL", "2y").iloc[-1]
    assert [last[c] for c in ("open", "high", "low", "close", "volume")] == [332.21, 333.37, 327.63, 327.68, 1000]


def test_the_quote_time_may_be_a_timestamp(yahoo):
    yahoo["meta"]["regularMarketTime"] = pd.Timestamp("2026-12-15 16:00:01", tz=NY)
    assert len(df._history_from_yahoo("AAPL", "2y")) == 4


def test_the_chart_gets_the_session_too(yahoo):
    bars, _meta = chart_data._yahoo_fetch("AAPL", "1d", None, "max")
    assert bars["close"].iloc[-1] == 327.68


@pytest.mark.parametrize("change", [
    {"regularMarketTime": int(pd.Timestamp("2026-12-16 10:00", tz=NY).timestamp())},   # the next day's quote
    {"regularMarketTime": None}, {"regularMarketPrice": None}, {"regularMarketDayLow": float("nan")},
    {"regularMarketPrice": 400.0}])                                                     # outside its own range
def test_a_doubtful_quote_is_not_used(yahoo, change):
    yahoo["meta"].update(change)
    assert len(df._history_from_yahoo("AAPL", "2y")) == 3


def test_no_intraday_bars_leaves_the_day_out(yahoo):
    yahoo["fine"] = pd.DataFrame()
    assert len(df._history_from_yahoo("AAPL", "2y")) == 3


def test_a_complete_history_costs_no_extra_request(yahoo):
    yahoo["daily"] = daily(DAYS)
    assert df._history_from_yahoo("AAPL", "2y")["close"].iloc[-1] == 331.0 and yahoo["asked"] == 0


def test_round_the_clock_markets_are_left_alone(yahoo):
    for symbol in ("GC=F", "BTC-USD"):
        assert len(df._history_from_yahoo(symbol, "2y")) == 3
    assert yahoo["asked"] == 0


def test_the_dollar_index_day_left_out_is_rebuilt(yahoo):
    yahoo["daily"] = daily(["2026-12-08", "2026-12-09", *DAYS[:3], "2026-12-16"])
    yahoo["fine"] = five("2026-12-14 17:00", 400, price=105.0)            # on past 17:00 on the 15th
    out = df._history_from_yahoo("DX-Y.NYB", "2y")
    assert [d.date().isoformat() for d in out.index[-3:]] == ["2026-12-14", "2026-12-15", "2026-12-16"]
    assert out["open"].iloc[-2] == pytest.approx(105.012) and out["close"].iloc[-2] == pytest.approx(105.287)   # 18:00, 16:55


def test_a_dollar_index_day_still_trading_is_not_rebuilt(yahoo, monkeypatch):
    clock(monkeypatch, "2026-12-15 16:35")
    yahoo["daily"] = daily(["2026-12-08", "2026-12-09", *DAYS[:3]])
    yahoo["fine"] = five("2026-12-14 18:00", 271, price=105.0)      # the 16:30 bar still forming
    assert len(df._history_from_yahoo("DX-Y.NYB", "2y")) == 5


def test_a_quote_from_before_the_close_is_refused(yahoo):
    yahoo["meta"]["regularMarketTime"] = pd.Timestamp("2026-12-15 11:02", tz=NY)
    assert len(df._history_from_yahoo("AAPL", "2y")) == 3


def test_a_split_sized_jump_is_refused(yahoo):
    yahoo["meta"].update(regularMarketPrice=33.0, regularMarketDayHigh=34.0, regularMarketDayLow=32.0)
    assert len(df._history_from_yahoo("AAPL", "2y")) == 3


def test_a_newer_row_does_not_hide_the_blank_one(yahoo):
    yahoo["daily"] = daily([*DAYS, "2026-12-16"], blank=DAYS[-1:])
    assert df._history_from_yahoo("AAPL", "2y")["close"].iloc[-2] == 327.68


def test_a_half_day(yahoo):
    yahoo["fine"] = five("2026-12-15 09:30", 42)
    yahoo["meta"]["regularMarketTime"] = pd.Timestamp("2026-12-15 13:00", tz=NY)
    assert df._history_from_yahoo("AAPL", "2y")["close"].iloc[-1] == 327.68


def test_the_session_is_asked_for_once_and_survives_a_failed_request(yahoo):
    df._history_from_yahoo("AAPL", "2y")
    yahoo["fine"] = pd.DataFrame()
    assert len(df._history_from_yahoo("AAPL", "2y")) == 4 and yahoo["asked"] == 1


def test_a_tokyo_share_opens_at_tokyos_open(yahoo):
    zone = "Asia/Tokyo"
    yahoo["daily"].index = pd.DatetimeIndex([pd.Timestamp(d, tz=zone) for d in DAYS])
    fine = five("2026-12-15 09:00", 78)
    fine.index = pd.date_range(pd.Timestamp("2026-12-15 09:00", tz=zone), periods=78, freq="5min")
    yahoo["fine"] = fine
    yahoo["meta"]["regularMarketTime"] = pd.Timestamp("2026-12-15 15:30", tz=zone)
    assert df._history_from_yahoo("7203.T", "2y")["open"].iloc[-1] == 332.21


def hourly(start, days, price=5000.0):
    """Cocoa-like hourly bars: 04:00 to 13:00 New York on each weekday from `start`."""
    rows = []
    for d in pd.bdate_range(start, periods=days):
        for h in range(4, 14):
            rows.append(pd.Timestamp(d.date().isoformat() + f" {h:02d}:00", tz=NY))
    idx = pd.DatetimeIndex(rows)
    close = price + np.arange(len(idx), dtype=float)
    return pd.DataFrame({"Open": close - 0.5, "High": close + 1, "Low": close - 1, "Close": close, "Volume": 10}, index=idx)


def test_a_future_with_one_daily_row_is_rebuilt_from_hourly_bars(yahoo, monkeypatch):
    """19-20 Dec 2026: Yahoo's daily cocoa series (CC=F) was one row for every range; its hourly bars were complete."""
    seen = {}

    class Ticker:
        def __init__(self, symbol): pass

        def history(self, interval="1d", **kw):
            seen.setdefault(interval, kw)
            return hourly("2026-11-02", 35) if interval == "1h" else daily(["2026-12-18"])

        history_metadata = {}

    monkeypatch.setattr(df, "_yahoo", lambda: type("Y", (), {"Ticker": Ticker}))
    out = df._history_from_yahoo("CC=F", "2y")
    assert len(out) == 35 and seen["1h"]["period"] == "730d"
    first = out.iloc[0]
    assert [first[c] for c in ("open", "high", "low", "close", "volume")] == [4999.5, 5010.0, 4999.0, 5009.0, 100]
    assert out.index[0] == pd.Timestamp("2026-11-02", tz=NY)
    bars, _meta = chart_data._yahoo_fetch("CC=F", "1d", None, "max")          # the daily chart gets them too
    assert len(bars) == 35


def test_futures_sessions_run_from_18_00_to_17_00(yahoo):
    idx = pd.DatetimeIndex([pd.Timestamp(t, tz=NY) for t in (
        "2026-12-13 18:00", "2026-12-14 09:00", "2026-12-14 16:00",          # Sunday evening opens Monday's session
        "2026-12-14 18:00", "2026-12-15 10:00")])
    bars = pd.DataFrame({"Open": [1.0, 2, 3, 4, 5], "High": [1.0, 2, 3, 4, 5], "Low": [1.0, 2, 3, 4, 5],
                         "Close": [1.0, 2, 3, 4, 5], "Volume": 1}, index=idx.tz_convert("UTC"))
    out = df.daily_from_hourly(bars, NY)
    assert [d.date().isoformat() for d in out.index] == ["2026-12-14", "2026-12-15"]
    assert list(out["Open"]) == [1.0, 4.0] and list(out["Close"]) == [3.0, 5.0]


def test_a_future_with_enough_daily_rows_asks_for_no_hourly_bars(yahoo, monkeypatch):
    asked = []

    class Ticker:
        def __init__(self, symbol): pass

        def history(self, interval="1d", **kw):
            asked.append(interval)
            return daily([d.date().isoformat() for d in pd.bdate_range("2026-11-02", periods=20)])

        history_metadata = {}

    monkeypatch.setattr(df, "_yahoo", lambda: type("Y", (), {"Ticker": Ticker}))
    assert len(df._history_from_yahoo("CC=F", "2y")) == 20 and asked == ["1d"]


def test_too_few_hourly_bars_keep_yahoos_rows(yahoo, monkeypatch):
    class Ticker:
        def __init__(self, symbol): pass

        def history(self, interval="1d", **kw):
            return hourly("2026-12-14", 5) if interval == "1h" else daily(["2026-12-18"])

        history_metadata = {}

    monkeypatch.setattr(df, "_yahoo", lambda: type("Y", (), {"Ticker": Ticker}))
    assert len(df._history_from_yahoo("CC=F", "2y")) == 1
