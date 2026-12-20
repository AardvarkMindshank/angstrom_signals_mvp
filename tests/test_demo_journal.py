"""🧪 Demo trades in the Journal (service/demo_journal.py): read from eToro's demo history into the demo tables only."""
import pytest

from service import demo_journal as dj
from service import etoro_demo as lab


class _Q:
    def __init__(self, db, name):
        self.db, self.name, self.op, self.rows = db, name, "select", None

    def select(self, *a, **k):
        return self

    def eq(self, *a):
        return self

    def limit(self, n):
        return self

    def upsert(self, rows, on_conflict=None):
        self.op, self.rows = "upsert", rows
        self.db.calls.append((self.name, "upsert", on_conflict, len(rows)))
        return self

    def insert(self, rows):
        self.op, self.rows = "insert", rows
        self.db.calls.append((self.name, "insert", None, len(rows)))
        return self

    def delete(self):
        self.db.calls.append((self.name, "delete", None, 0))
        return self

    def update(self, v):
        self.db.calls.append((self.name, "update", None, 0))
        return self

    def execute(self):
        return type("R", (), {"data": [] if self.op != "select" else self.db.tables.get(self.name, [])})()


class _DB:
    def __init__(self):
        self.calls, self.tables = [], {"demo_trade_keys": [{"journal_synced_at": None}]}

    def table(self, name):
        return _Q(self, name)


def test_demo_trades_go_only_to_the_demo_tables(monkeypatch):
    db = _DB()
    monkeypatch.setattr(lab, "_db", lambda: db)
    monkeypatch.setattr(lab, "keys_for", lambda uid: {"api_key": "a", "user_key": "b"})
    closed = [{"positionId": 11, "instrumentId": 100000, "isBuy": True, "openRate": 100, "closeRate": 110, "units": 1,
               "investment": 100, "netProfit": 10, "fees": 0, "openTimestamp": "2026-12-01T00:00:00Z",
               "closeTimestamp": "2026-12-05T00:00:00Z", "leverage": 1}]
    pages = {1: closed, 2: []}
    monkeypatch.setattr(dj, "_get", lambda keys, path, params: (pages.get(params.get("page"), []) if path == dj.HISTORY
                                                                 else {"instrumentDisplayDatas": [{"instrumentID": 100000, "symbolFull": "BTC", "instrumentDisplayName": "Bitcoin", "instrumentTypeID": 10}]}
                                                                 if path == lab.INSTRUMENTS else {"instrumentTypes": [{"instrumentTypeID": 10, "instrumentTypeDescription": "Crypto"}]}))
    monkeypatch.setattr(lab, "portfolio", lambda uid: {"positions": [{"positionID": 12, "instrumentID": 100000, "isBuy": True, "openRate": 100,
                                                                      "units": 1, "amount": 100, "leverage": 1, "unrealizedPnL": {"pnL": 5, "closeRate": 105}}]})
    got = dj.sync("u1")
    assert got["closed"] == 1 and got["open"] == 1
    written = {c[0] for c in db.calls if c[1] in ("upsert", "insert", "delete")}
    assert written == {"demo_round_trips", "demo_open_positions"}                  # never the real tables
    assert ("demo_round_trips", "upsert", "user_id,position_id", 1) in db.calls


def test_a_second_read_within_a_minute_is_skipped(monkeypatch):
    from datetime import datetime, timezone

    db = _DB()
    db.tables["demo_trade_keys"] = [{"journal_synced_at": datetime.now(timezone.utc).isoformat()}]
    monkeypatch.setattr(lab, "_db", lambda: db)
    monkeypatch.setattr(lab, "keys_for", lambda uid: pytest.fail("no eToro call expected"))
    assert dj.sync("u1")["recent"] is True
