"""Commodity prices: one contract joined to the next without a jump (futures_rolls.py, 28 Dec 2026)."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

import futures_rolls as r

A, B = "SIH27.CMX", "SIK27.CMX"


def bars(days, start=100.0, drift=0.0, volume=1000.0, seed=1):
    rng = np.random.default_rng(seed)
    close = start * np.cumprod(1 + rng.normal(drift, 0.01, len(days)))
    f = pd.DataFrame({"open": close * 0.999, "high": close * 1.01, "low": close * 0.99, "close": close}, index=pd.DatetimeIndex(days))
    return f.assign(adj_close=f["close"], volume=volume)


@pytest.mark.parametrize("ticker, y, m, last", [
    ("CL=F", 2027, 1, "2026-12-21"), ("BZ=F", 2027, 1, "2026-11-30"), ("NG=F", 2026, 12, "2026-11-25"), ("RB=F", 2026, 12, "2026-11-30"),
    ("ZW=F", 2026, 12, "2026-12-14"), ("ZS=F", 2026, 11, "2026-11-13"), ("KC=F", 2026, 12, "2026-12-18"), ("SB=F", 2026, 10, "2026-09-30"),
    ("CT=F", 2026, 12, "2026-12-08"), ("CT=F", 2026, 10, "2026-10-08"), ("SI=F", 2026, 11, "2026-11-25"), ("CL=F", 2026, 3, "2026-02-20")])
def test_last_trading_days_as_yahoos_history_showed_them(ticker, y, m, last):
    assert str(r.last_trade(ticker, y, m)) == last


def test_every_commodity_in_the_app_is_covered_and_nothing_else():
    import cf_markets

    assert set(r.ORDINARY) == set(cf_markets.listed("commodity"))
    assert not r.covers("AAPL") and not r.covers("EURUSD=X") and not r.covers("CLG27.NYM") and not r.covers(None)


def state(contract=A, start="2027-01-04"):
    return {"contract": contract, "clean_from": "2020-01-01", "errors": [], "legs": [{"contract": contract, "from": start, "factor": 1.0, "at": "2027-01-04T00:00:00+00:00"}]}


def test_a_new_contract_scales_the_past_and_every_change_is_one_contracts_own():
    days = pd.bdate_range("2027-01-04", periods=20)
    a = bars(days, 100, volume=1000.0)
    b = bars(days, 130, volume=500.0, seed=2)                     # a very different price: a naive join would jump 30%
    b.loc[days[12]:, "volume"] = 5000.0                           # busier from the 13th session on
    saved, st = a.iloc[:10], state()
    out, st, notes = r.step("SI=F", saved, st, {A: a, B: b}, days[-1].date())
    assert st["contract"] == B and [x["contract"] for x in st["legs"]] == [A, B]
    assert st["legs"][1]["from"] == f"{days[15]:%Y-%m-%d}"        # three busier sessions, then the next one
    change = out["close"].pct_change().dropna()
    want = pd.concat([a["close"].pct_change().iloc[1:15], b["close"].pct_change().iloc[15:]])
    assert np.allclose(change, want) and len(out) == 20
    assert out["close"].iloc[-1] == b["close"].iloc[-1]           # today's price is the contract's own
    assert np.allclose(out["adj_close"], [*a["close"].iloc[:15], *b["close"].iloc[15:]])     # and what traded each day is kept
    assert any("unusual gap" in n for n in notes)


def test_finished_days_only_change_by_one_factor():
    days = pd.bdate_range("2027-01-04", periods=30)
    a, b = bars(days, 100), bars(days, 110, volume=10.0, seed=2)
    b.loc[days[15]:, "volume"] = 9000.0
    one, s1, _ = r.step("SI=F", a.iloc[:5], state(), {A: a, B: b}, days[12].date())
    two, _, _ = r.step("SI=F", one, s1, {A: a, B: b}, days[-1].date())
    ratio = (two["close"].iloc[:13] / one["close"]).to_numpy()
    assert np.allclose(ratio, ratio[0]) and not np.isclose(ratio[0], 1)


def test_never_back_to_an_earlier_month_nor_past_its_last_days():
    days = pd.bdate_range("2027-01-04", periods=5)
    vol = pd.DataFrame({A: 9000.0, B: 10.0}, index=days)
    assert r.pick("SI=F", B, vol, days[-1].date()) == B
    assert r.pick("SI=F", A, vol, r.leave_by("SI=F", 2027, 3)) == B            # busy or not, it must be left
    assert r.pick("SI=F", A, vol, days[-1].date()) == A


def test_brent_changes_by_date_because_yahoos_brent_is_thin():
    days = pd.bdate_range("2027-01-04", periods=5)
    vol = pd.DataFrame({"BZH27.NYM": 1.0, "BZJ27.NYM": 9000.0}, index=days)
    assert r.pick("BZ=F", "BZH27.NYM", vol, date(2027, 1, 8)) == "BZH27.NYM"
    assert r.pick("BZ=F", "BZH27.NYM", vol, r.leave_by("BZ=F", 2027, 3)) == "BZJ27.NYM"


def world(years=3, squeeze=0.0):
    """Crude-like: a fund that is always in the right contract, and Yahoo's front history with a -4% step at each switch."""
    days = pd.bdate_range("2023-01-02", periods=252 * years)
    rng = np.random.default_rng(5)
    true = pd.Series(rng.normal(0, 0.02, len(days)), index=days)
    fund = 50 * (1 + true + rng.normal(0, 0.003, len(days))).cumprod()
    front = true.copy()
    raw = pd.DataFrame(index=days)
    for d, _ in r.switch_days("CL=F", days):
        front[d] = (1 + true[d]) * 0.96 / (1 + squeeze) - 1
        if squeeze:
            front[days[days.get_loc(d) - 1]] += squeeze
    close = 70 * (1 + front).cumprod()
    raw = pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99, "close": close, "adj_close": close, "volume": 1.0})
    return raw, fund, true


def test_old_switches_are_taken_out_beside_a_fund_and_the_error_is_honest():
    raw, fund, true = world()
    out, errors, lines = r.clean("CL=F", raw, {}, {"USO": fund})
    got, want = out["close"].iloc[-1] / out["close"].iloc[-253] - 1, (1 + true.iloc[-252:]).prod() - 1
    err = np.sqrt(sum(e * e for d, e in errors if d > f"{raw.index[-253]:%Y-%m-%d}"))
    assert abs(raw["close"].iloc[-1] / raw["close"].iloc[-253] - 1 - want) > 0.25          # twelve steps of 4%
    assert abs((1 + got) / (1 + want) - 1) < 3 * err and err < 0.08
    assert out["close"].iloc[-1] == pytest.approx(raw["close"].iloc[-1])                   # today's price is never touched
    assert (out["adj_close"] == raw["close"]).all()


def test_a_squeeze_in_a_contracts_last_day_is_not_a_gain():
    raw, fund, true = world(squeeze=0.5)
    out, _, _ = r.clean("CL=F", raw, {}, {"USO": fund})
    assert out["close"].pct_change().abs().max() < 0.12 < raw["close"].pct_change().abs().max()


def test_a_wrong_yardstick_or_a_wrong_day_is_seen():
    """The checks can fail: with a fund of something else, or the calendar off by some sessions, the steps are still there."""
    raw, fund, true = world()
    want = (1 + true.iloc[-252:]).prod()
    other = 50 * (1 + pd.Series(np.random.default_rng(9).normal(0, 0.02, len(raw)), index=raw.index)).cumprod()
    out, errors, _ = r.clean("CL=F", raw, {}, {"USO": other})
    assert np.sqrt(sum(e * e for _, e in errors[-12:])) > 0.12                             # so wide that nothing would be claimed
    moved = raw.copy(); moved.index = raw.index + pd.offsets.BDay(4)
    late, _, _ = r.clean("CL=F", moved, {}, {"USO": fund.set_axis(fund.index + pd.offsets.BDay(4))})
    assert abs(late["close"].iloc[-1] / late["close"].iloc[-253] / want - 1) > 0.2


def test_no_yardstick_no_claim():
    raw, _, _ = world()
    _, errors, lines = r.clean("CL=F", raw, {}, {})
    assert lines[-1][0] >= r.switch_days("CL=F", raw.index)[-1][0] and not errors


def test_metals_take_a_real_contracts_changes():
    days = pd.bdate_range("2025-01-02", periods=400)
    real = bars(days, 30)
    creeping = real.copy()
    creeping[r.OHLC] = creeping[r.OHLC].mul(np.linspace(0.93, 1, 400), axis=0)            # the cost of carry, a little every day
    out, first = r.by_contract(creeping, {B: real.iloc[50:]})
    assert first == f"{days[50]:%Y-%m-%d}"
    assert np.allclose(out["close"].iloc[50:], real["close"].iloc[50:])
    assert ((out["high"] >= out["close"]) & (out["low"] <= out["close"])).all()


@pytest.fixture
def saved(monkeypatch):
    days = pd.bdate_range("2026-06-01", periods=100)
    a = bars(days, 60)
    frame, live = a.iloc[:97].copy(), a.iloc[80:].copy()
    frame[r.OHLC] *= 1.0
    st = state(start=f"{days[90]:%Y-%m-%d}") | {"errors": [["2026-08-03", 0.03], ["2026-09-02", 0.04]], "clean_from": "2026-06-10"}
    monkeypatch.setattr(r, "held", lambda db=None: ({"SI=F": frame}, {"SI=F": st}))
    raw = live[["open", "high", "low", "close", "volume"]].set_axis(r.YAHOO, axis=1)
    raw.index = raw.index.tz_localize(r.NY)
    return a, raw


def test_a_reader_gets_the_saved_days_and_the_contracts_newest(saved):
    a, raw = saved
    asked = []
    got = r.daily("SI=F", fetch=lambda s, **kw: asked.append(s) or raw)
    assert asked == [A] and len(got) == 100 and str(got.index.tz) == r.NY
    assert np.allclose(got["Close"], a["close"])
    assert len(r.daily("SI=F", "2026-10-01", fetch=lambda s, **kw: raw)) == (a.index >= "2026-10-01").sum()


def test_nothing_is_shown_when_the_contract_cannot_be_read(saved):
    with pytest.raises(RuntimeError):
        r.daily("SI=F", fetch=lambda s, **kw: pd.DataFrame())


def test_the_chart_and_the_stored_prices_take_the_same_path(saved, monkeypatch):
    import chart_data
    import data_fetchers

    monkeypatch.setattr(r, "_fetch", lambda s, **kw: saved[1])
    chart, meta = chart_data._yahoo_fetch("SI=F", "1d", None, "max")
    stored = data_fetchers._history_from_yahoo("SI=F", "max")
    assert np.allclose(chart["close"], stored["close"]) and meta["exchangeTimezoneName"] == r.NY


def test_the_error_counts_only_the_joins_since(saved):
    assert r.error_since("SI=F", "2026-07-01") == pytest.approx(0.05)
    assert r.error_since("SI=F", "2026-08-15") == pytest.approx(0.04)
    assert r.error_since("SI=F", "2026-10-01") == 0 and r.error_since("SI=F", "2026-06-01") == float("inf")


def test_saved_history_that_cannot_be_read_stops_the_reader(monkeypatch):
    monkeypatch.setattr(r, "_HELD", {"at": 0.0, "frames": {}, "info": {}})
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    with pytest.raises(RuntimeError):
        r.daily("GC=F")


def test_the_last_sessions_are_shown_as_they_settled(saved, monkeypatch):
    a, raw = saved
    frames, states = r.held()
    frames["SI=F"].iloc[-1, frames["SI=F"].columns.get_loc("close")] *= 1.02          # a last trade, saved in the evening
    got = r.daily("SI=F", fetch=lambda s, **kw: raw)
    assert np.allclose(got["Close"], a["close"])


def test_a_session_left_out_by_yahoo_is_filled_later_and_told_meanwhile():
    days = pd.bdate_range("2027-01-04", periods=8)
    a = bars(days, 100)
    first, st, notes = r.step("SI=F", a.iloc[:4], state(), {A: a.drop(days[5])}, days[6].date())
    assert days[5] not in first.index and any("no price for 11 Jan" in n for n in notes)
    then, _, notes = r.step("SI=F", first, st, {A: a}, days[7].date())
    assert list(then.index) == list(days) and np.allclose(then["close"], a["close"]) and not any("11 Jan" in n for n in notes)


def test_a_change_of_contract_never_fires_an_alert(monkeypatch):
    import price_alerts as pa

    alert = {"kind": "level", "symbol": "Silver", "level": 101.0, "direction": "up", "armed": True, "bar_day": "2027-01-04", "bar_high": 98, "bar_low": 96}
    behind = {"day": "2027-01-05", "open": 105, "high": 106, "low": 104, "close": 105, "prev_close": 104, "atr": 2}
    upd = pa.new_contract(alert, behind)
    assert upd["armed"] is False and pa.evaluate({**alert, **upd}, behind, False)[1] is None
    ahead = {**behind, "high": 100, "low": 97, "close": 99, "open": 98}
    upd = pa.new_contract(alert, ahead)
    assert "armed" not in upd and pa.evaluate({**alert, **upd}, ahead, False)[1] is None
    assert "reached" in pa.evaluate({**alert, **upd}, {**ahead, "high": 101.5}, False)[1]          # a real move still fires


def test_an_alert_starts_afresh_only_when_last_checked_before_the_change(saved, monkeypatch):
    import price_basis

    monkeypatch.setattr(price_basis, "COMMODITY_SINCE", pd.Timestamp("2026-01-01", tz="UTC").to_pydatetime())
    r.held()[1]["SI=F"]["legs"][-1]["at"] = "2026-02-01T00:00:00+00:00"
    assert r.changed_since("SI=F", "2026-01-31T23:59:00+00:00") and not r.changed_since("SI=F", "2026-02-01T01:00:00+00:00")


def test_the_file_is_downloaded_once(monkeypatch, tmp_path):
    import price_store as ps

    monkeypatch.chdir(tmp_path)
    data = ps.pack({"SI=F": bars(pd.bdate_range("2027-01-04", periods=5))})
    info, asked = {"file": ps._digest(data), "rolls": {}}, []
    monkeypatch.setattr(ps, "manifest", lambda db, m: info)
    monkeypatch.setattr(ps, "read", lambda db, m: asked.append(1) or (data, info))
    assert len(r._load(None)[0]["SI=F"]) == 5 and len(r._load(None)[0]["SI=F"]) == 5 and asked == [1]


def test_the_switch_in_progress_follows_the_next_contract():
    """Yahoo still shows the December contract on its way out, squeezed; the joined history is on January already."""
    raw, fund, true = world()
    days = raw.index[raw.index <= "2025-11-19"]                      # December's last day is the 20th: it was to be left on the 13th
    raw, true = raw.loc[days].copy(), true.loc[days]
    raw.loc[days[-1], ["high", "close"]] *= 1.4
    jan = pd.DataFrame({c: 60 * (1 + true).cumprod() for c in ("open", "high", "low", "close")}).assign(adj_close=1.0, volume=1.0)
    out, errors, lines = r.clean("CL=F", raw, {"CLF26.NYM": jan}, {"USO": fund})
    assert out["close"].iloc[-1] / out["close"].iloc[-2] - 1 == pytest.approx(true.iloc[-1])
    with pytest.raises(RuntimeError):
        r.clean("CL=F", raw, {}, {"USO": fund})


def test_a_missing_newest_session_says_what_yahoo_sent():
    """31 Dec 2026: 30 Dec was missing for 12 commodities on both evening runs and complete by morning; the note now
    shows Yahoo's own row, so a blank or part-filled row can be told from none."""
    from datetime import date

    import futures_rolls as r

    idx = pd.DatetimeIndex(["2026-12-29", "2026-12-30"]).tz_localize("America/New_York")
    raw = pd.DataFrame({"Open": [80.12, 0.0], "High": [81.18, float("nan")], "Low": [78.66, 0.0],
                        "Close": [78.93, 76.36], "Volume": [146445, 0]}, index=idx)
    assert r._raw_row(raw, date(2026, 12, 30)) == "open 0, high blank, low 0, close 76.36, volume 0"
    assert r._raw_row(raw, date(2026, 12, 31)) == "no row"
    assert r._raw_row(None, date(2026, 12, 30)) == "no answer"


def test_a_zero_in_yahoos_newest_row_is_never_a_price(saved):
    """31 Dec 2026: Yahoo's row for the session still trading held the newest price and 0 for the rest; 12 commodities showed a
    52-week low of $0, and a price alert would have said "moved down 100%"."""
    a, raw = saved
    raw = raw.copy()
    raw.iloc[-1, :3] = 0.0
    day, close = raw.index[-1], float(raw["Close"].iloc[-1])
    hours = pd.DataFrame({"Open": [close - 1, close], "High": [close + 2, close + 1], "Low": [close - 3, close - 1], "Close": [close, close],
                          "Volume": [1, 1]}, index=pd.DatetimeIndex([day - pd.Timedelta(hours=5), day + pd.Timedelta(hours=9)]))
    got = r.daily("SI=F", fetch=lambda s, **kw: hours if kw["interval"] == "1h" else raw).iloc[-1]
    assert [got[c] for c in ("Open", "High", "Low", "Close")] == [close - 1, close + 2, close - 3, close]

    def no_hours(s, **kw):
        if kw["interval"] == "1h":
            raise RuntimeError("refused")
        return raw
    got = r.daily("SI=F", fetch=no_hours).iloc[-1]
    assert [got[c] for c in ("Open", "High", "Low", "Close")] == [close] * 4


def test_a_saved_session_is_not_replaced_by_a_row_with_zeros(saved, capsys):
    a, raw = saved
    raw = raw.copy()
    day = r.held()[0]["SI=F"].index[-1]
    at = raw.index[pd.DatetimeIndex(raw.index).tz_localize(None).normalize() == day][0]
    raw.loc[at, ["Open", "High", "Low"]] = 0.0
    got = r.daily("SI=F", fetch=lambda s, **kw: pd.DataFrame() if kw["interval"] == "1h" else raw)
    assert float(got.loc[at, "High"]) == pytest.approx(float(a.loc[day, "high"])) and "none sent" in capsys.readouterr().out
