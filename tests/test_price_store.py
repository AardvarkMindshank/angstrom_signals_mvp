"""Data review step 6: saved daily prices (price_store.py)."""
from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import chart_data
import price_store as ps

LAST = date(2026, 12, 23)


class Storage:
    def __init__(self, public=False): self.files, self.made, self.public = {}, None, public
    def get_bucket(self, name):
        if not self.made: raise RuntimeError("Bucket not found")
        return SimpleNamespace(public=self.public)
    def create_bucket(self, name, options): self.made = options
    def from_(self, name): return self
    def upload(self, path, data, opts): self.files[path] = data
    def list(self, folder): return [{"name": p.split("/")[1]} for p in self.files]
    def remove(self, paths):
        for p in paths: del self.files[p]
    def download(self, path):
        if path not in self.files: raise RuntimeError("Object not found")
        return self.files[path]


def db(**k): return SimpleNamespace(storage=Storage(**k))


def yahoo(n=600, seed=1, end=LAST):
    """As yfinance answers with auto_adjust=False."""
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    idx = pd.bdate_range(end=end, periods=n, tz="America/New_York")
    return pd.DataFrame({"Open": close * 0.99, "High": close * 1.02, "Low": close * 0.97, "Close": close,
                         "Adj Close": close * 0.98, "Volume": rng.integers(1, 9, n) * 1_000_000}, index=idx)


def test_blank_and_unfinished_sessions_are_never_saved():
    raw = yahoo(end=LAST + timedelta(days=1))
    raw.iloc[-2, :4] = np.nan
    got = ps.bars_of(raw, LAST)
    assert got.index[-1] == pd.Timestamp("2026-12-22") and not got.isna().any().any()


def test_the_file_comes_back_the_same_even_with_odd_tickers():
    store = db()
    new = {t: ps.bars_of(yahoo(seed=i), LAST) for i, t in enumerate(["AAPL", "NA", "TRUE", "BRK-B", "SPY"])}
    info = ps.save(store, "equity", new, list(new))
    back, again = ps.load(store, "equity")
    assert store.storage.made == {"public": False} and again == info and set(back) == set(new)
    for t in new:
        assert np.allclose(back[t].values, new[t].values, rtol=1e-6) and (back[t].index == new[t].index).all()
    assert ps.current(info, LAST) and not ps.current(info, LAST + timedelta(days=1))


def test_a_failed_asset_keeps_its_days_and_a_bad_night_keeps_the_file():
    store = db()
    names = [f"S{i}" for i in range(100)] + ["SPY"]
    first = {t: ps.bars_of(yahoo(60, i, date(2026, 12, 22)), date(2026, 12, 22)) for i, t in enumerate(names)}
    ps.save(store, "equity", first, names)
    tonight = {t: ps.bars_of(yahoo(60, i), LAST) for i, t in enumerate(names) if t != "S7"}
    info = ps.save(store, "equity", tonight, names)
    assert info["newest"]["S7"] == "2026-12-22" and info["newest"]["S8"] == "2026-12-23" and ps.current(info, LAST)
    before = dict(store.storage.files)
    with pytest.raises(RuntimeError):
        ps.save(store, "equity", {}, names + [f"N{i}" for i in range(50)])
    assert store.storage.files == before


def test_a_save_that_stops_half_way_leaves_the_night_before_and_the_next_one_works():
    store = db()
    one = {"SPY": ps.bars_of(yahoo(), LAST)}
    ps.save(store, "equity", one, ["SPY"])
    upload = store.storage.upload

    def broken(path, data, opts):
        if path.endswith(".json"): raise RuntimeError("lost connection")
        upload(path, data, opts)
    store.storage.upload = broken
    with pytest.raises(RuntimeError):
        ps.save(store, "equity", {"SPY": ps.bars_of(yahoo(seed=9), LAST)}, ["SPY"])
    assert np.allclose(ps.load(store, "equity")[0]["SPY"].values, one["SPY"].values, rtol=1e-6)
    store.storage.upload = upload
    for seed in (9, 10, 11):
        ps.save(store, "equity", {"SPY": ps.bars_of(yahoo(seed=seed), LAST)}, ["SPY"])
    assert len([p for p in store.storage.files if p.endswith(".gz")]) == 2                 # tonight's and the one before


def test_a_damaged_file_is_refused_and_the_next_save_repairs_it(monkeypatch):
    store = db()
    info = ps.save(store, "equity", {"SPY": ps.bars_of(yahoo(), LAST)}, ["SPY"])
    store.storage.files[f"daily/equity-{info['file']}.csv.gz"] = b"junk"
    with pytest.raises(RuntimeError):
        ps.load(store, "equity", pause=0)
    monkeypatch.setattr("time.sleep", lambda _s: None)
    ps.save(store, "equity", {"SPY": ps.bars_of(yahoo(seed=2), LAST)}, ["SPY"])
    assert ps.load(store, "equity")[0]["SPY"].shape[0] == 600


def test_a_public_bucket_is_refused():
    store = db(public=True); store.storage.made = {"public": True}
    with pytest.raises(RuntimeError):
        ps.save(store, "equity", {"SPY": ps.bars_of(yahoo(), LAST)}, ["SPY"])


def test_saved_prices_give_the_same_candles_as_a_download(monkeypatch):
    store, raw = db(), yahoo()
    ps.save(store, "equity", {t: ps.bars_of(raw, LAST) for t in ("AAPL", "SPY")}, ["AAPL"])
    monkeypatch.setattr(ps, "finished", lambda *a: LAST)
    from data_fetchers import _ohlcv
    live = lambda s, i, start, period: (_ohlcv(raw[raw.index >= pd.Timestamp(start, tz=raw.index.tz)]),      # noqa: E731
                                        {"exchangeTimezoneName": "America/New_York"})
    now = pd.Timestamp("2026-12-24 02:00", tz="UTC")
    reader = ps.Reader(store, live=lambda *a: (_ for _ in ()).throw(AssertionError("asked Yahoo")))
    monkeypatch.setattr(chart_data, "CACHE", chart_data._Cache())
    a = chart_data.load_candles("equity", "AAPL", "1D", "1Y", now=now, fetch=reader.fetch)
    monkeypatch.setattr(chart_data, "CACHE", chart_data._Cache())
    b = chart_data.load_candles("equity", "AAPL", "1D", "1Y", now=now, fetch=live)
    assert not a["error"] and len(a["candles"]) > 250 and a["session"] == b["session"]
    pd.testing.assert_frame_equal(a["candles"], b["candles"], rtol=1e-6, check_dtype=False)     # volume: 1.0 or 1


def test_missing_assets_are_downloaded_but_only_a_few(monkeypatch):
    store = db()
    ps.save(store, "equity", {"SPY": ps.bars_of(yahoo(), LAST)}, ["SPY"])
    monkeypatch.setattr(ps, "finished", lambda *a: LAST)
    asked = []
    reader = ps.Reader(store, live=lambda s, i, *a: asked.append((s, i)) or ("bars", {}))
    for i in range(ps.Reader.LIVE_AT_MOST):
        reader.fetch(f"N{i}", "1d", None, "max")
    with pytest.raises(RuntimeError):
        reader.fetch("ONE-MORE", "1d", None, "max")
    reader.fetch("SPY", "60m", None, "max")                         # intraday is always live
    assert len(asked) == ps.Reader.LIVE_AT_MOST + 1


def test_the_session_a_check_needs():
    at = lambda t: pd.Timestamp(t, tz="America/New_York")                                   # noqa: E731
    assert ps.session_at(at("2026-12-23 16:00")) == date(2026, 12, 23)
    assert ps.session_at(at("2026-12-23 15:45")) == date(2026, 12, 22)
    assert ps.session_at(at("2026-12-24 13:00")) == date(2026, 12, 24)                      # an early day
    assert ps.session_at(at("2026-12-26 12:00")) == date(2026, 12, 24)                      # Christmas, then a Saturday


def test_an_early_days_candle_closes_at_one(monkeypatch):
    """24 Dec 2026: the day's candle seemed to close at 16:00, so a check at 13:00 read the day before's."""
    import funnel_runner as fr
    from signal_library.replay import window_positions
    store, day = db(), date(2026, 12, 24)
    raw = yahoo(end=day)
    ps.save(store, "equity", {t: ps.bars_of(raw, day) for t in ("AAPL", "SPY")}, ["AAPL"])
    monkeypatch.setattr(ps, "finished", lambda *a, **k: day)
    monkeypatch.setattr(chart_data, "CACHE", chart_data._Cache())
    monkeypatch.setattr(fr, "SAVED", ps.Reader(store, live=lambda *a: 1 / 0))
    real = chart_data.load_candles
    monkeypatch.setattr(chart_data, "load_candles", lambda *a, **k: real(*a, **{**k, "now": pd.Timestamp("2026-12-25 03:00", tz="UTC")}))
    h = fr.short_candles("equity", "AAPL", "1D")
    cutoff = pd.Timestamp("2026-12-24 13:00", tz="America/New_York")
    _first, stop = window_positions(h, cutoff)
    assert h.raw.index[stop - 1].date() == day


def test_a_daily_share_stage_waits_for_the_night_and_only_reads_the_list(monkeypatch):
    import funnel_runner as fr
    store = db()
    ps.save(store, "equity", {t: ps.bars_of(yahoo(end=date(2026, 12, 22)), date(2026, 12, 22)) for t in ("AAPL", "SPY")}, ["AAPL"])
    daily = {"standalone": [{"ref": {"timeframe": "1D"}}]}
    mixed = {"groups": [{"snapshot": {"members": [{"ref": {"timeframe": "4h"}}, {"ref": {"timeframe": "1D"}}]}}]}
    hourly = {"standalone": [{"ref": {"timeframe": "1h"}}]}
    close = pd.Timestamp("2026-12-23 16:00", tz="America/New_York")
    monkeypatch.setattr(fr, "SAVED", ps.Reader(store))
    assert fr.waits_for_prices(daily, close) and fr.waits_for_prices(mixed, close) and not fr.waits_for_prices(hourly, close)
    assert not fr.waits_for_prices(mixed, close - pd.Timedelta(hours=1))                    # in the session: the day before is in
    assert fr.SAVED._frames is None
    ps.save(store, "equity", {t: ps.bars_of(yahoo(), LAST) for t in ("AAPL", "SPY")}, ["AAPL"])
    monkeypatch.setattr(fr, "SAVED", ps.Reader(store))
    assert not fr.waits_for_prices(daily, close)


def test_prices_that_cannot_be_read_fail_the_stage_so_it_is_tried_again(monkeypatch):
    import funnel_runner as fr
    store = db()
    info = ps.save(store, "equity", {t: ps.bars_of(yahoo(), LAST) for t in ("AAPL", "SPY")}, ["AAPL"])
    del store.storage.files[f"daily/equity-{info['file']}.csv.gz"]
    monkeypatch.setattr("time.sleep", lambda _s: None)
    monkeypatch.setattr(fr, "SAVED", ps.Reader(store))
    daily, close = {"standalone": [{"ref": {"timeframe": "1D"}}]}, pd.Timestamp("2026-12-23 16:00", tz="America/New_York")
    assert not fr.waits_for_prices(daily, close)
    with pytest.raises(RuntimeError, match="could not be read"):
        fr.prices_ready(daily, close)
    fr.prices_ready({"standalone": [{"ref": {"timeframe": "1h"}}]}, close)                  # needs no daily prices


def test_a_run_that_passes_the_close_keeps_the_session_it_began_with(monkeypatch):
    store = db()
    ps.save(store, "equity", {t: ps.bars_of(yahoo(), LAST) for t in ("AAPL", "SPY")}, ["AAPL"])
    r = ps.Reader(store, live=lambda *a: 1 / 0)
    monkeypatch.setattr(ps, "finished", lambda *a, **k: date(2026, 12, 24))
    r.need = LAST
    assert len(r.fetch("AAPL", "1d", None, "5y")[0]) == 600


def test_a_week_closes_on_its_last_trading_day():
    assert ps.week_close(date(2026, 12, 21)) == pd.Timestamp("2026-12-24 13:00", tz="America/New_York")
    assert ps.week_close(date(2026, 12, 14)) == pd.Timestamp("2026-12-18 16:00", tz="America/New_York")


def test_a_job_that_cannot_wait_checks_the_last_saved_session(monkeypatch):
    """George's build and the audit: never tonight's close with last night's prices."""
    import funnel_runner as fr
    store = db()
    ps.save(store, "equity", {t: ps.bars_of(yahoo(end=date(2026, 12, 22)), date(2026, 12, 22)) for t in ("AAPL", "SPY")}, ["AAPL"])
    ev = fr.default_evaluate(None)
    monkeypatch.setattr(fr, "SAVED", ps.Reader(store))
    daily, hourly = {"standalone": [{"ref": {"timeframe": "1D"}}]}, {"standalone": [{"ref": {"timeframe": "1h"}}]}
    now = pd.Timestamp("2026-12-23 21:30", tz="UTC")
    assert fr.close_to_check(ev, daily, "1D", now, "equity") == pd.Timestamp("2026-12-22 21:00", tz="UTC")
    assert fr.close_to_check(ev, hourly, "1h", now, "equity") == pd.Timestamp("2026-12-23 21:00", tz="UTC")


def test_the_day_enough_shares_hold():
    assert ps.held_by_enough({"newest": {**{f"A{i}": "2026-12-23" for i in range(50)}, **{f"B{i}": "2026-12-22" for i in range(50)}}}) == "2026-12-22"
    assert ps.held_by_enough({"newest": {**{f"A{i}": "2026-12-23" for i in range(99)}, "B": "2026-12-20"}}) == "2026-12-23"
    assert ps.held_by_enough({}) is None


def test_a_week_cut_short_is_read_the_same_evening():
    """24 Dec 2026, 13:10 in New York: the week is over (Friday is Christmas), but its candle was dropped as unfinished
    until Friday 16:00, so the check read the week before."""
    c = pd.DataFrame({k: [50.0, 60.0] for k in ("open", "high", "low", "close", "volume")},
                     index=pd.DatetimeIndex(["2026-12-14", "2026-12-21"], tz="UTC"))
    forming = lambda t: bool(chart_data.mark_forming(c, "1W", "equity", pd.Timestamp(t, tz="America/New_York"),   # noqa: E731
                                                     ("America/New_York", 570, 960))["forming"].iloc[-1])
    assert not forming("2026-12-24 13:10") and forming("2026-12-24 12:50") and forming("2026-12-23 16:10")


def test_weekly_share_candles_come_from_the_saved_file_and_wait_for_it(monkeypatch):
    """The first stage of the provided share funnel is weekly: it asked Yahoo for about 500 whole histories at once."""
    import funnel_runner as fr
    store = db()
    ps.save(store, "equity", {t: ps.bars_of(yahoo(), LAST) for t in ("AAPL", "SPY")}, ["AAPL"])
    monkeypatch.setattr(ps, "finished", lambda *a, **k: LAST)
    monkeypatch.setattr(chart_data, "CACHE", chart_data._Cache())
    monkeypatch.setattr(fr, "SAVED", ps.Reader(store, live=lambda *a: 1 / 0))
    weekly = {"standalone": [{"ref": {"timeframe": "1W"}}]}
    close = pd.Timestamp("2026-12-24 13:00", tz="America/New_York")
    assert fr.waits_for_prices(weekly, close) and not fr.waits_for_prices(weekly, close - pd.Timedelta(days=1))
    assert len(fr.short_candles("equity", "AAPL", "1W").raw) > 100

