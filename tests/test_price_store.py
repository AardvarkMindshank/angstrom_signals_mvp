"""Data review step 6: saved daily prices (price_store.py)."""
from datetime import date, datetime, timedelta, timezone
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


def test_a_file_that_does_not_match_its_list_is_refused():
    store = db()
    ps.save(store, "equity", {"SPY": ps.bars_of(yahoo(), LAST)}, ["SPY"])
    store.storage.files["daily/equity.csv.gz"] = ps.pack({"SPY": ps.bars_of(yahoo(seed=9), LAST)})
    with pytest.raises(RuntimeError):
        ps.load(store, "equity")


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


def test_a_check_waits_for_the_night_but_not_for_ever():
    info = {"newest": {"A": "2026-12-22"}}
    close = datetime(2026, 12, 23, 21, 0, tzinfo=timezone.utc)
    assert ps.waiting(info, LAST, close + timedelta(minutes=10)) and ps.waiting(None, LAST, close)
    assert not ps.waiting(info, LAST, close + timedelta(hours=10))
    assert not ps.waiting({"newest": {"A": "2026-12-23"}}, LAST, close + timedelta(minutes=10))
