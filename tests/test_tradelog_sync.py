"""Trade Log sync (tradelog_sync.py): when connections sync, what gets saved, and that failures back off."""

import time
from datetime import datetime, timedelta, timezone

import tradelog
import tradelog_sync as sync

NOW = datetime(2026, 11, 22, 8, tzinfo=timezone.utc)


class _Result:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, db, table):
        self.db, self.table, self.filters, self.op, self.payload = db, table, [], "select", None

    def select(self, *_a, **_k):
        return self

    def eq(self, col, val):
        self.filters.append((col, val))
        return self

    def gte(self, *_a):
        return self

    def order(self, *_a, **_k):
        return self

    def limit(self, *_a):
        return self

    def range(self, start, end):
        self.window = (start, end)
        return self

    def delete(self):
        self.op = "delete"
        return self

    def lt(self, col, val):
        self.before = (col, val)
        return self

    def upsert(self, rows, on_conflict=None, **_k):
        self.op, self.payload, self.conflict = "upsert", rows if isinstance(rows, list) else [rows], on_conflict
        return self

    def update(self, fields):
        self.op, self.payload = "update", fields
        return self

    def execute(self):
        rows = self.db.tables.setdefault(self.table, [])
        match = lambda r: all(r.get(c) == v for c, v in self.filters)
        if self.op == "select":
            got = [dict(r) for r in rows if match(r)]
            if getattr(self, "window", None):
                got = got[self.window[0]:self.window[1] + 1]
            return _Result(got)
        if self.op == "update":
            for r in rows:
                if match(r):
                    r.update(self.payload)
            return _Result(None)
        if self.op == "delete":
            c, v = self.before
            rows[:] = [r for r in rows if not (match(r) and str(r.get(c)) < v)]
            return _Result(None)
        if getattr(self.db, "refuse", None) == self.table:
            raise RuntimeError("the database is away")
        keys = self.conflict.split(",")
        for new in self.payload:
            old = next((r for r in rows if all(r.get(k) == new.get(k) for k in keys)), None)
            if old:
                old.update(new)
            else:
                rows.append({"id": len(rows) + 1, **new})
        return _Result(None)


class _Db:
    def __init__(self, keys):
        self.tables, self.keys, self.rpcs = {}, keys, []

    def table(self, name):
        return _Query(self, name)

    def rpc(self, name, params):
        self.rpcs.append((name, params))
        keys = self.keys
        return type("Call", (), {"execute": lambda _self: _Result(keys)})()


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


class _Session:
    def __init__(self, status=200):
        self.status = status

    def get(self, url, headers=None, params=None, timeout=None):
        if self.status != 200:
            return _Resp(self.status, {})
        if "trade/history" in url:
            return _Resp(200, [{"positionId": 7, "instrumentId": 1001, "isBuy": True, "openRate": 10, "closeRate": 12,
                                "units": 1, "initialInvestment": 10, "netProfit": 2, "fees": 0, "leverage": 1,
                                "socialTradeId": 0, "parentPositionId": 0, "openTimestamp": "2026-11-01T00:00:00Z",
                                "closeTimestamp": "2026-11-03T00:00:00Z"}])
        if "instrument-types" in url:
            return _Resp(200, {"instrumentTypes": [{"instrumentTypeID": 5, "instrumentTypeDescription": "Stocks"}]})
        if "instruments" in url:
            return _Resp(200, {"instrumentDisplayDatas": [{"instrumentID": 1001, "instrumentDisplayName": "NVIDIA",
                                                            "symbolFull": "NVDA", "instrumentTypeID": 5}]})
        return _Resp(200, {"data": []})


CONN = {"id": "c1", "user_id": "u1", "platform": "etoro", "status": "new", "last_sync_at": None,
        "refresh_requested_at": None}


def test_when_a_connection_is_due():
    assert sync.is_due(CONN, NOW)
    ok = {**CONN, "status": "ok", "last_sync_at": (NOW - timedelta(hours=2)).isoformat()}
    assert not sync.is_due(ok, NOW)
    assert sync.is_due({**ok, "refresh_requested_at": NOW.isoformat()}, NOW)
    assert sync.is_due({**ok, "last_sync_at": (NOW - timedelta(hours=25)).isoformat()}, NOW)
    assert not sync.is_due({**CONN, "status": "paused"}, NOW)
    failing = {**ok, "status": "failing"}
    assert not sync.is_due(failing, NOW)                      # a failing key waits a day, no retry every pass


def test_sync_saves_round_trips_and_snapshots_and_marks_ok():
    db = _Db({"api_key": "A", "user_key": "U"})
    db.tables["trade_connections"] = [dict(CONN)]
    summary = sync.sync_connection(db, dict(CONN), _Session(), sync.Inputs(db, _Session()), time.monotonic() + 60, NOW)
    assert summary == {"trades": 1, "snapshots": 2, "failed": False}
    [trip] = db.tables["trade_round_trips"]
    assert trip["user_id"] == "u1" and trip["connection_id"] == "c1" and trip["asset_key"] == "Stock|NVDA"
    assert {s["moment"] for s in db.tables["trade_snapshots"]} == {"entry", "exit"}
    conn = db.tables["trade_connections"][0]
    assert conn["status"] == "ok" and conn["refresh_requested_at"] is None and conn["history_from"] == "2026-11-01"
    # a second sync updates in place, no duplicates, and doesn't redo snapshots
    again = sync.sync_connection(db, dict(conn), _Session(), sync.Inputs(db, _Session()), time.monotonic() + 60, NOW)
    assert again["snapshots"] == 0 and len(db.tables["trade_round_trips"]) == 1


def test_refused_key_marks_failing_with_a_safe_message():
    db = _Db({"api_key": "SECRET-A", "user_key": "SECRET-U"})
    db.tables["trade_connections"] = [dict(CONN)]
    summary = sync.sync_connection(db, dict(CONN), _Session(401), sync.Inputs(db, _Session()), time.monotonic() + 60, NOW)
    conn = db.tables["trade_connections"][0]
    assert summary["failed"] and conn["status"] == "failing" and "SECRET" not in conn["last_error"]
    assert conn["last_sync_at"] == NOW.isoformat()


def test_snapshots_stop_at_the_deadline():
    db = _Db({"api_key": "A", "user_key": "U"})
    db.tables["trade_connections"] = [dict(CONN)]
    summary = sync.sync_connection(db, dict(CONN), _Session(), sync.Inputs(db, _Session()), time.monotonic() - 1, NOW)
    assert summary["trades"] == 1 and summary["snapshots"] == 0      # trades saved; snapshots next pass


def test_worker_step_reports_counts_only():
    db = _Db({"api_key": "A", "user_key": "U"})
    db.tables["trade_connections"] = [dict(CONN)]
    text = sync.run_from_worker(db, _Session(), budget_seconds=60)
    assert text.startswith("1 connections, 1 synced") and "NVDA" not in text and "NVIDIA" not in text
    assert tradelog.MIN_TRADES == 10


def test_snapshots_skip_copied_trades_and_read_every_page():
    db = _Db({"api_key": "A", "user_key": "U"})
    db.tables["trade_round_trips"] = (
        [{"id": i, "connection_id": "c1", "copied": False, "asset_key": None, "asset_class": "stocks",
          "opened_at": "2026-11-01T00:00:00Z", "closed_at": "2026-11-03T00:00:00Z"} for i in range(1, 4)]
        + [{"id": 99, "connection_id": "c1", "copied": True, "asset_key": None, "asset_class": "stocks",
            "opened_at": "2026-11-01T00:00:00Z", "closed_at": "2026-11-03T00:00:00Z"}])
    made = sync.fill_snapshots(db, dict(CONN), sync.Inputs(db, _Session()), time.monotonic() + 60)
    assert made == 6 and {r["round_trip_id"] for r in db.tables["trade_snapshots"]} == {1, 2, 3}
    rows = sync._pages(lambda: db.table("trade_round_trips").select("id"), page=2)
    assert len(rows) == 4                                       # read past a full first page


def test_a_share_on_another_exchange_links_when_marketnavi_follows_that_symbol():
    """Siemens (SIE.DE) and Mandatum (MANTA.HE): linked to MarketNavi's own page when it follows that very symbol."""
    import tradelog_sync as tsync

    class Q:
        def __init__(self, data): self.data = data
        def select(self, *a): return self
        def in_(self, col, vals): self.data = [r for r in self.data if r["asset_key"] in vals]; return self
        def execute(self): return self

    class DB:
        def table(self, name):
            return Q([] if name == "crypto_universe" else [{"asset_key": "Stock|SIE.DE"}])

    inst = {1: {"symbolFull": "SIE.DE", "instrumentTypeID": 5}, 2: {"symbolFull": "NESN.ZU", "instrumentTypeID": 5},
            3: {"symbolFull": "SCCO", "instrumentTypeID": 5}}
    out = tsync.asset_keys_for(DB(), inst, {5: "Stocks"})
    assert out == {("stocks", "SIE.DE"): "Stock|SIE.DE", ("stocks", "SCCO"): "Stock|SCCO"}


# ---- open positions George can rely on (30 Dec 2026) -----------------------------------------------------------------

def _row(pid, **k):
    return {"position_id": pid, "instrument_id": "1001", "symbol": "NVDA", "name": "NVIDIA", "asset_class": "stocks",
            "asset_key": "Stock|NVDA", "opened_at": "2026-01-01T00:00:00Z", **k}


def _open(db):
    return sorted(r["position_id"] for r in db.tables.get("trade_open_positions", []))


def test_open_positions_are_swapped_without_a_gap_and_a_failed_write_keeps_the_last_ones():
    db = _Db({})
    db.tables["trade_connections"] = [dict(CONN)]
    assert sync._save_open(db, CONN, {"cash": 5, "pnl": 1}, [_row("1"), _row("2")], NOW) and _open(db) == ["1", "2"]
    later = NOW + timedelta(hours=1)
    db.refuse = "trade_open_positions"
    assert not sync._save_open(db, CONN, {"cash": 9, "pnl": 1}, [_row("2"), _row("3")], later)
    conn = db.tables["trade_connections"][0]
    assert _open(db) == ["1", "2"] and conn["portfolio_at"] == NOW.isoformat() and conn["cash_usd"] == 5
    db.refuse = None
    assert sync._save_open(db, CONN, {"cash": 9, "pnl": 1}, [_row("2"), _row("3")], later) and _open(db) == ["2", "3"]
    assert conn["portfolio_at"] == later.isoformat()
    assert sync._save_open(db, CONN, {"cash": 9, "pnl": 0}, [], later + timedelta(hours=1)) and _open(db) == []


def test_another_connections_positions_are_never_touched():
    db = _Db({})
    db.tables["trade_connections"] = [dict(CONN), {**CONN, "id": "c2"}]
    sync._save_open(db, {**CONN, "id": "c2"}, {"cash": 0, "pnl": 0}, [_row("9")], NOW)
    sync._save_open(db, CONN, {"cash": 0, "pnl": 0}, [_row("1")], NOW + timedelta(hours=1))
    assert _open(db) == ["1", "9"]


def test_an_odd_reply_from_etoro_is_not_nothing_open():
    import pytest

    for body in ({}, [], None, {"clientPortfolio": None}, {"clientPortfolio": {"credit": 5}}, {"message": "busy"}):
        class S:
            def get(self, *_a, **_k):
                return _Resp(200, body)
        with pytest.raises(tradelog.EtoroError):
            tradelog.fetch_portfolio(S(), {"api_key": "A", "user_key": "U"})


def test_open_positions_are_read_again_every_half_hour():
    ok = {**CONN, "status": "ok", "portfolio_at": (NOW - timedelta(minutes=31)).isoformat()}
    assert sync.open_due(ok, NOW) and not sync.open_due({**ok, "portfolio_at": NOW.isoformat()}, NOW)
    assert not sync.open_due({**ok, "status": "failing"}, NOW) and not sync.open_due({**ok, "platform": "binance"}, NOW)
    assert sync.positions_state(ok, NOW) == "fresh" and sync.positions_state({**ok, "portfolio_at": None}, NOW) == "never"
    old = (NOW - timedelta(hours=3)).isoformat()
    assert sync.positions_state({**ok, "portfolio_at": old}, NOW) == "old"
    assert sync.positions_state({**ok, "platform": "binance", "portfolio_at": old}, NOW) == "fresh"


def test_a_reread_asks_only_for_assets_it_does_not_know():
    asked = []

    class S(_Session):
        def get(self, url, **k):
            asked.append(url)
            if "real/pnl" in url:
                return _Resp(200, {"clientPortfolio": {"credit": 10, "unrealizedPnL": 1, "positions": [
                    {"positionID": 1, "instrumentID": 1001, "isBuy": True, "amount": 100, "openRate": 10, "units": 10}]}})
            return super().get(url, **k)
    db = _Db({"api_key": "A", "user_key": "U"})
    db.tables["trade_connections"] = [{**CONN, "status": "ok"}]
    assert sync.refresh_open(db, {**CONN, "status": "ok"}, S(), NOW) == "saved" and len(asked) == 3       # portfolio, instrument, types
    asked.clear()
    assert sync.refresh_open(db, {**CONN, "status": "ok"}, S(), NOW + timedelta(hours=1)) == "saved" and len(asked) == 1
    [row] = db.tables["trade_open_positions"]
    assert row["asset_key"] == "Stock|NVDA" and row["name"] == "NVIDIA"
    db.tables["trade_open_positions"].append({**row, "position_id": "2"})
    assert sync.refresh_open(db, {**CONN, "status": "ok"}, S(), NOW + timedelta(hours=2)) == "closed"      # its closed trade is due


def test_one_members_failure_never_stops_the_pass():
    class S:
        def get(self, *_a, **_k):
            raise TimeoutError("slow")
    db = _Db({"api_key": "A", "user_key": "U"})
    assert sync.refresh_open(db, {**CONN, "status": "ok"}, S(), NOW) == "failed"


def test_a_position_we_cannot_name_is_a_fault_not_a_closed_one(monkeypatch):
    import pytest

    for cp in ({"positions": [{"id": 5}]}, {"positions": [], "mirrors": [{"positions": [{"id": 5}]}]}, {"positions": [], "mirrors": ["x"]}):
        monkeypatch.setattr(tradelog, "_get", lambda *a, _cp=cp, **k: {"clientPortfolio": _cp})
        with pytest.raises(tradelog.EtoroError):
            tradelog.fetch_portfolio(None, {})
