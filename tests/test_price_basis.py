"""Share readings on prices as traded, not dividend-adjusted (R5, price_basis.py)."""
import json
from datetime import timedelta
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import builtin_alerts as ba
import data_fetchers as df_
import price_basis as pb

BEFORE, AFTER = (pb.SINCE - timedelta(hours=1)).isoformat(), (pb.SINCE + timedelta(hours=1)).isoformat()


def yahoo(n=60, dividend=0.0):
    """As Yahoo answers with auto_adjust=False: one dividend halfway lowers the adjusted closes before it."""
    idx = pd.date_range("2024-01-01", periods=n, freq="B", tz="America/New_York")
    c = np.linspace(100, 110, n)
    adj = np.where(np.arange(n) < n // 2, c * (1 - dividend), c)
    return pd.DataFrame({"Open": c, "High": c + 1, "Low": c - 1, "Close": c, "Adj Close": adj, "Volume": 10}, index=idx)


@pytest.fixture
def source(monkeypatch):
    asked = []

    class Ticker:
        history_metadata = {}

        def __init__(self, name):
            pass

        def history(self, **k):
            asked.append(k)
            return yahoo(dividend=0.05)

    monkeypatch.setattr(df_, "_yahoo", lambda: SimpleNamespace(Ticker=Ticker))
    return asked


def test_stored_shares_are_as_traded_and_every_loader_says_so(source):
    import price_join

    got, err = df_.fetch_stock_data("AAPL", "2y")
    assert err is None and got["close"].iloc[0] == 100 and "adj_close" not in got.columns
    price_join.recent_from_provider(("Stock", "AAPL"))
    assert len(source) == 2 and all(k["auto_adjust"] is False for k in source)


def test_returns_still_count_dividends(source):
    got, _ = df_.fetch_stock_data("AAPL", "5y", dividends=True)
    assert got["close"].iloc[0] == 100 and got["adj_close"].iloc[0] == pytest.approx(95)
    assert got["adj_close"].iloc[-1] == got["close"].iloc[-1]


def test_adjusted_closes_follow_a_share_change(source, monkeypatch):
    monkeypatch.setitem(df_.SHARE_CHANGES, "XX", [("2024-02-01", 25.0)])
    raw = yahoo(dividend=0.0)
    raw.loc[raw.index < "2024-02-01", ["Open", "High", "Low", "Close", "Adj Close"]] /= 25
    monkeypatch.setattr(df_, "_yahoo", lambda: SimpleNamespace(Ticker=lambda n: SimpleNamespace(history=lambda **k: raw, history_metadata={})))
    got = df_._history_from_yahoo("XX", "5y", dividends=True)
    assert got["adj_close"].iloc[0] == pytest.approx(got["close"].iloc[0]) == pytest.approx(100)


def test_evidence_reads_trend_from_traded_and_returns_from_adjusted():
    import evidence as ev

    n = 420
    idx = pd.date_range("2020-01-01", periods=n, freq="D")
    c = 100 + np.sin(np.arange(n) / 9) * 5
    frame = pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 10.0}, index=idx)
    seen = []

    def detail(window):
        seen.append(float(window["close"].iloc[-1]))
        return {"score": float(np.sin(len(window) / 9) * 80), "contributions": {}, "atr_pct": 1.0}

    grows = frame.assign(adj_close=c * np.linspace(0.8, 1, n))
    a, b = ev.build_evidence(frame, detail_fn=detail, warmup=50), ev.build_evidence(grows, detail_fn=detail, warmup=50)
    assert b["strategy"]["buy_hold_return_pct"] > a["strategy"]["buy_hold_return_pct"] + 15
    assert seen[: len(seen) // 2] == seen[len(seen) // 2:] and b["basis"] == pb.BASIS


def test_which_keys_are_shares():
    assert pb.is_share("Stock|AAPL") and pb.is_share("equity:AAPL") and pb.is_share("Stock|SPY")
    assert not any(pb.is_share(k) for k in ("Crypto|bitcoin", "crypto:bitcoin", "Stock|GC=F", "equity:EURUSD=X", "", None))
    assert pb.old("Stock|AAPL", BEFORE) and pb.old("Stock|AAPL", None) and not pb.old("Stock|AAPL", AFTER)
    assert not pb.old("Crypto|bitcoin", BEFORE)


def test_set_history_on_the_old_prices_is_worked_out_again():
    import set_history as sh

    rows = [{"def_hash": "h", "asset_key": k, "through": "2026-12-24", "spans": [["a", "b", "yes"]], "computed_at": at}
            for k, at in (("equity:AAPL", BEFORE), ("equity:MSFT", AFTER), ("crypto:bitcoin", BEFORE), ("crypto:arbitrum", BEFORE),
                          ("crypto:jupiter-exchange-solana", AFTER))]
    saved = []

    class Q:
        def select(self, cols):
            assert "computed_at" in cols
            return self

        def in_(self, *a):
            return self

        def upsert(self, row, **k):
            saved.append(row)
            return self

        def execute(self):
            return SimpleNamespace(data=rows)

    db = SimpleNamespace(table=lambda n: Q())
    assert {k for _, k in sh.load(db, ["h"], ["x"])} == {"equity:MSFT", "crypto:bitcoin", "crypto:jupiter-exchange-solana"}
    assert sh.save(db, "h", "equity:AAPL", [["2020-01-01", "2020-01-02", "yes"]])
    assert pd.Timestamp(saved[0]["computed_at"]) > pd.Timestamp("2026-12-01", tz="UTC")       # else it stays old for ever


def test_unchanged_closes_dont_keep_the_old_history():
    from datetime import datetime, timezone

    import shared_refresh as sr

    now = datetime(2026, 12, 27, 9, 30, tzinfo=timezone.utc)
    row = lambda key, at: {"asset_key": key, "prices_updated_at": at, "closes_updated_at": at, "closes": [1.0, 2.0, 3.0]}
    new = {"closes": sr.recent_closes([1.0, 2.0, 3.0])}
    assert not sr.unchanged(row("Stock|AAPL", BEFORE), new, now)
    assert sr.unchanged(row("Stock|AAPL", AFTER), new, now) and sr.unchanged(row("Crypto|bitcoin", BEFORE), new, now)


def test_the_five_minute_jobs_saved_file_starts_again(tmp_path):
    import price_join as pj

    f = pd.DataFrame({c: np.arange(1.0, 31) for c in pj.COLUMNS}, index=pd.date_range("2024-01-01", periods=30))
    pj.save(tmp_path / "h.json", {"Stock|AAPL": f})
    assert "Stock|AAPL" in pj.load(tmp_path / "h.json")
    data = json.loads((tmp_path / "h.json").read_text())
    data.pop("basis")
    (tmp_path / "h.json").write_text(json.dumps(data))
    assert pj.load(tmp_path / "h.json") == {}


@pytest.mark.parametrize("market,basis,known", [("equity", None, False), ("equity", pb.BASIS, True), ("crypto", None, True),
                                                ("commodity", None, False), ("commodity", pb.COMMODITY_BASIS, True)])
def test_the_switch_sends_no_zone_alerts_even_a_day_later(market, basis, known):
    """A changed zone counts only at the second close, so silencing one run would only have delayed the false alert."""
    record = {"mode": "borders", **({"basis": basis} if basis else {})}
    q = SimpleNamespace()
    for name in ("select", "eq", "order", "limit"):
        setattr(q, name, lambda *a, **k: q)
    q.execute = lambda: SimpleNamespace(data=[{"record": record, "results": [{"kind": "equity", "id": "HYG", "zone": 1, "held": 1}]}])
    store = ba.Store.__new__(ba.Store)
    store.__dict__["db"] = SimpleNamespace(table=lambda n: q)
    before = store.last_zones("s", market)
    assert (before is not None) is known
    if not known:
        row = {"kind": "equity", "id": "HYG", "asset": "HYG", "value": -40.0, "zone": -1}
        first, hits = ba.crossings("trend_down", [row], before, ["trend_down_neutral"])
        _, later = ba.crossings("trend_down", [row], {"equity:HYG": first[0]}, list(ba.al.CROSSINGS))
        assert hits == [] and later == [] and first[0]["held"] == -1


def test_the_app_servers_memory_never_joins_new_prices_to_old(monkeypatch):
    import market_store as ms

    old, new = [{"t": "2026-12-23", "c": 95}, {"t": "2026-12-24", "c": 100}], [{"t": "2026-12-23", "c": 97}, {"t": "2026-12-24", "c": 100}]
    stamp = lambda at: {"asset_key": "Stock|KO", **{c.strip(): None for c in ms._STAMPS.split(",")}, "prices_updated_at": at}
    q = SimpleNamespace(select=lambda *a: q, in_=lambda *a: q, execute=lambda: SimpleNamespace(data=[stamp(AFTER)]))
    monkeypatch.setattr(ms, "_ROW_CACHE", {"Stock|KO": (tuple(stamp(BEFORE)[c.strip()] for c in ms._STAMPS.split(",")), {"prices": old}, 9e12)})
    monkeypatch.setattr(ms, "_FULL_AT", {"Stock|KO": 9e12})
    monkeypatch.setattr(ms, "_recent_prices", lambda *a: {"Stock|KO": new[-1:]})
    monkeypatch.setattr(ms, "_load_rows", lambda db, keys, light=False: {k: {"prices": None if light else new} for k in keys})
    assert ms.load_shared_market(SimpleNamespace(table=lambda n: q), ["Stock|KO"])["Stock|KO"]["prices"] == new


def test_a_big_move_alert_names_the_dividend():
    import price_alerts as pa

    bar = {"day": "2027-02-05", "prev_close": 50.0}
    note = pa.dividend_note({"next_ex": "2027-02-05", "last_amount": 2.5}, bar)
    assert "$2.50" in note and "5.0%" in note
    assert pa.dividend_note({"next_ex": "2027-02-06", "last_amount": 2.5}, bar) == "" == pa.dividend_note(None, bar)


def test_readings_are_not_compared_across_the_switch():
    assert pb.across("Stock|KO", "2026-12-24") and not pb.across("Stock|KO", "2026-12-28")
    assert not pb.across("Crypto|bitcoin", "2026-12-24") and pb.across("Stock|GC=F", "2026-12-24") and not pb.across("Stock|GC=F", "2026-12-29")


def query(answers):
    """A stand-in table: each execute gives the next answer; every other call is chained."""
    class Q:
        not_ = property(lambda self: self)

        def __getattr__(self, name):
            return lambda *a, **k: self

        def execute(self):
            return SimpleNamespace(data=answers.pop(0))
    return SimpleNamespace(table=lambda name: Q())


def test_shares_nobody_watches_are_downloaded_once_more_too():
    rows = [{"asset_key": "Stock|XYZ", "asset_id": "XYZ"}, {"asset_key": "Stock|GC=F", "asset_id": "GC=F"}]
    assert pb.still_old(query([rows]), pb.SINCE + timedelta(minutes=5)) == {("Stock", "XYZ"): "XYZ"}
    assert pb.still_old(query([]), pb.SINCE - timedelta(minutes=5)) == {} == pb.still_old(query([]), pb.SINCE + pb.CATCH_UP)


def test_a_portfolio_waits_for_its_shares_new_prices(monkeypatch):
    import portfolio_daily as pd_

    now, wrote = pb.SINCE + timedelta(hours=1), []
    monkeypatch.setattr(pd_, "_positions", lambda *a: [{"asset_key": "Stock|KO", "opened_at": "2026-10-01T00:00:00Z", "closed_at": None}])
    monkeypatch.setattr(pd_, "_closes", lambda *a: {})
    monkeypatch.setattr(pd_, "days_for", lambda pos, closes, first, last: wrote.append(first) or [])
    newest = [{"day": "2026-12-26", "computed_at": BEFORE}]
    held = lambda at: [{"asset_key": "Stock|KO", "prices_updated_at": at}]
    assert pd_.refresh(query([newest, [{"computed_at": BEFORE}], held(BEFORE)]), "u", None, now) == 0 and wrote == []
    pd_.refresh(query([newest, [{"computed_at": BEFORE}], held(AFTER)]), "u", None, now)
    assert wrote == ["2026-10-01"]
    pd_.refresh(query([newest, [{"computed_at": AFTER}]]), "u", None, now)      # an old last day is left, but not redone for ever
    assert wrote[1:] == ["2026-12-16"]


def test_a_coins_set_that_reads_a_share_is_worked_out_again():
    import set_history as sh

    row = {"def_hash": "h", "asset_key": "crypto:bitcoin", "through": "2026-12-24", "spans": [["a", "b", "yes"]], "computed_at": BEFORE}
    pinned = {"groups": [{"subject": {"kind": "equity", "id": "SPY"}}]}
    assert sh.load(query([[row]]), ["h"], ["crypto:bitcoin"], pinned) == {}
    assert sh.load(query([[row]]), ["h"], ["crypto:bitcoin"], {"groups": [{}]}) != {}
    assert sh.load(query([[{**row, "computed_at": AFTER}]]), ["h"], ["crypto:bitcoin"], pinned) != {}


@pytest.mark.parametrize("held,state", [("close", "ok"), ("adj_close", "PROBLEM")])
def test_the_daily_check_sees_prices_lowered_for_dividends(held, state):
    import admin_watch

    idx = pd.date_range("2025-01-01", periods=300, freq="B")
    c = np.linspace(50, 60, 300)
    f = pd.DataFrame({"close": c, "adj_close": np.where(np.arange(300) < 200, c * .95, c)}, index=idx)
    prices = [{"t": str(d)[:10], "c": 2 * v} for d, v in f[held].items()]        # a 1-for-2 change since the nightly file
    db = query([[{"asset_key": "Stock|KO", "prices_updated_at": AFTER}], [{"asset_key": "Stock|KO", "prices": prices}],
                [{"asset_key": "Stock|OLD"}], [{"asset_key": "Stock|KO", "basis": None}]])
    line = admin_watch.share_basis_line(db, {"KO": f})
    assert f": {state}," in line and "1 shares and 1 evidence" in line
    assert "PROBLEM" in admin_watch.share_basis_line(query([[], []]), {})            # nothing compared is not "ok"


def test_a_visit_isnt_compared_with_one_before_the_switch():
    from service import snapshot as sn

    row = {"type": "Stock", "key": "KO", "trend": 60.0, "trend_parts": {}, "symbol": "KO", "logo": "", "price": 1, "change_1d": 0,
           "closes": [], "mood": None, "next_earnings": None}
    was = lambda version: {"Stock:KO": {"trend": -60.0, "factors": {}, "signals_version": version}}
    assert sn.what_changed([row], was("groups-1"), {})["moves"] == [] == sn.what_changed([row], was("groups-1"), {})["crossings"]
    import group_readings

    now = sn.what_changed([row], was(group_readings.VERSION), {})
    assert now["moves"] or now["crossings"]


def test_a_half_finished_portfolio_redo_is_started_again(monkeypatch):
    import portfolio_daily as pd_

    table, fail = {}, [2]                       # day -> computed_at; the second save fails once

    class Q:
        def __init__(self):
            self.key = None

        def __getattr__(self, name):
            return lambda *a, **k: self

        def order(self, key, **k):
            self.key = key
            return self

        def upsert(self, rows, **k):
            fail[0] -= 1
            if fail[0] == 0:
                raise TimeoutError
            table.update({r["day"]: r["computed_at"] for r in rows})
            return self

        def execute(self):
            rows = [{"day": d, "computed_at": at} for d, at in table.items()]
            return SimpleNamespace(data=sorted(rows, key=lambda r: r[self.key], reverse=True)[:1] if self.key else [])

    db = SimpleNamespace(table=lambda n: Q())
    monkeypatch.setattr(pd_, "_positions", lambda *a: [{"asset_key": "Stock|KO", "invested_usd": 1, "opened_at": "2025-01-01T00:00:00Z", "closed_at": None}])
    monkeypatch.setattr(pd_, "_closes", lambda *a: {})
    monkeypatch.setattr(pb, "waiting", lambda *a: False)
    now = pb.SINCE + timedelta(hours=1)
    table["2026-12-26"] = BEFORE
    with pytest.raises(TimeoutError):
        pd_.refresh(db, "u", None, now)
    assert pd_.refresh(db, "u", None, now) > 700 and len(table) > 700              # all of it again
    assert pd_.refresh(db, "u", None, now) < 20                                     # and then only the last days
