"""Trade ticket context: the member's open risk, holding and names (service/trade_ticket.py)."""
import pytest

from service import trade_ticket as tt


class _Q:
    def __init__(self, rows, log, table):
        self.rows, self.log, self.table = rows, log, table

    def select(self, *a, **k):
        return self

    def eq(self, col, val):
        self.log.append((self.table, col, val))
        self.rows = [r for r in self.rows if r.get(col, val) == val]
        return self

    def limit(self, n):
        return self

    def execute(self):
        return type("R", (), {"data": self.rows})()


class _DB:
    def __init__(self, tables):
        self.tables, self.log = tables, []

    def table(self, name):
        return _Q(list(self.tables.get(name, [])), self.log, name)


def _db():
    return _DB({
        "trade_open_positions": [
            {"connection_id": "c1", "position_id": "1", "user_id": "u1", "asset_key": "Crypto|bitcoin", "direction": "long", "current_price": 100.0, "stop_loss": 90.0,
             "units": 10, "value_usd": 1000, "invested_usd": 1100, "platform": "etoro", "name": "Bitcoin", "symbol": "BTC"},
            {"connection_id": "c1", "position_id": "2", "user_id": "u1", "asset_key": "Stock|NVDA", "direction": "short", "current_price": 200.0, "stop_loss": 210.0,
             "units": 5, "value_usd": 1000, "platform": "etoro"},
            {"connection_id": "c2", "position_id": "3", "user_id": "u1", "asset_key": "Crypto|solana", "direction": "long", "current_price": 50.0, "stop_loss": None,
             "units": 4, "value_usd": 200, "platform": "binance"},
            {"connection_id": "c1", "position_id": "4", "user_id": "u2", "asset_key": "Crypto|bitcoin", "direction": "long", "current_price": 100.0, "units": 999, "value_usd": 99900},
        ],
        "trade_connections": [{"user_id": "u1", "platform": "etoro", "cash_usd": 800, "portfolio_at": "2026-12-20T10:00:00Z"},
                              {"user_id": "u2", "platform": "etoro", "cash_usd": 5000}],
        "crypto_universe": [{"coin_id": "bitcoin", "name": "Bitcoin", "symbol": "btc"}],
        "equity_universe": [{"ticker": "NVDA", "name": "NVIDIA"}],
    })


def test_account_counts_only_this_member_and_a_missing_stop_at_full_size():
    db = _db()
    a = tt._account(db, "u1", "Crypto|bitcoin")
    assert ("trade_open_positions", "user_id", "u1") in db.log
    assert a["capital"] == 3000.0 and a["cash"] == 800.0              # 2200 value + 800 cash, never u2's
    assert a["risk_usd"]["total"] == 100 + 50 and a["risk_usd"]["unread"] == 200    # long to 90, short to 210; Binance gives no safety exits: named apart
    assert a["risk_usd"]["crypto"] == 100 and a["risk_usd"]["no_stop"] == 0
    assert [h["entry"] for h in a["holding"]] == [None] and a["holding"][0]["stop"] == 90.0
    assert a["platforms"]["etoro"]["cash"] == 800.0


def test_a_missing_safety_exit_counts_in_full_and_a_hodl_on_its_own_line():
    rows = [{"connection_id": "c", "position_id": str(i), "asset_key": k, "direction": "long", "current_price": 50.0, "stop_loss": None, "units": 4, "value_usd": 200, "platform": "etoro", "copied": c}
            for i, (k, c) in enumerate((("Crypto|solana", False), ("Crypto|bitcoin", False), ("Stock|NVDA", True)))]
    db = _DB({"user_preferences": [{"settings": {"george_styles": {"c|Crypto|bitcoin|long": {"s": "hold", "p": ["1"]}}}}]})
    r = tt.risk_now(db, "u1", rows, 1000)
    assert (r["total"], r["crypto"], r["no_stop"], r["held"]) == (200, 200, 1, 160)


def test_names_from_the_universe_tables_then_the_holding():
    db = _db()
    assert tt._names(db, "Crypto", "bitcoin", {}) == ("Bitcoin", "BTC")
    assert tt._names(db, "Stock", "nvda", {}) == ("NVIDIA", "NVDA")
    assert tt._names(db, "Crypto", "unknown", {"holding": [{"name": "Odd coin", "symbol": "odd"}]}) == ("Odd coin", "ODD")
    assert tt._names(db, "Crypto", "unknown", {}) == ("unknown", "UNKNOWN")


def test_numbers_that_are_not_finite_are_dropped():
    assert tt._num("1e999") is None and tt._num("nan") is None and tt._num("12.5") == 12.5


class _PlanDB:
    """Just enough of the database for save_plan: the plans table, with contains(), insert() and update()."""
    def __init__(self):
        self.rows, self.updates = [], []

    def table(self, name):
        db = self

        class Q:
            def __init__(self):
                self.rows, self.op = list(db.rows), None

            def select(self, *a):
                return self

            def eq(self, c, v):
                self.rows = [r for r in self.rows if r.get(c) == v]
                self.where = (c, v)
                return self

            def contains(self, c, v):
                self.rows = [r for r in self.rows if all(x in r[c].get(k, []) for k, xs in v.items() for x in xs)]
                return self

            def limit(self, n):
                return self

            def insert(self, row):
                row = {**row, "id": len(db.rows) + 1}
                db.rows.append(row)
                self.rows = [row]
                return self

            def update(self, ch):
                self.op = ch
                return self

            def execute(self):
                if self.op is not None:
                    db.updates.append((self.where, self.op))
                    for r in db.rows:
                        if r.get(self.where[0]) == self.where[1]:
                            r.update(self.op)
                return type("R", (), {"data": self.rows})()
        return Q()


def _got(ok=True, oid=501):
    return {"instrument": {"id": 100000}, "live": {"bid": 99, "ask": 100},
            "orders": [{"legs": [{"ok": ok, "order_id": oid if ok else None, "rid": "r1"}]}],
            "sent": [{"price": 100.0, "amount": 300.0, "stop": 90.0, "target": 120.0, "market": False, "rid": "r1"},
                     {"price": 95.0, "amount": 300.0, "stop": 90.0, "target": None, "market": False, "rid": "r2"}]}


def test_save_plan_writes_once_and_a_resend_only_adds_order_ids():
    db = _PlanDB()
    plan = {"side": "long", "note": {"style": "long", "risk": 1.5, "loss": 60, "not_allowed": "x" * 9}}
    pid = tt.save_plan(db, "u1", "Crypto|bitcoin", "BTC", plan, _got())
    row = db.rows[0]
    assert pid == 1 and row["style"] == "long" and row["account"] == "demo" and row["links"] == {"orders": [501], "positions": []}
    assert row["plan"]["tp1"] == 120.0 and row["plan"]["total"] == 600.0 and abs(row["plan"]["avg"] - 97.4359) < 1e-3
    assert "not_allowed" not in row["plan"]["page"] and row["plan"]["page"]["risk"] == 1.5
    again = tt.save_plan(db, "u1", "Crypto|bitcoin", "BTC", plan, _got(oid=777))
    assert again == 1 and len(db.rows) == 1 and db.rows[0]["links"]["orders"] == [501, 777]
    assert all(set(ch) == {"links"} for _, ch in db.updates)           # the plan itself is never rewritten


def test_save_plan_keeps_nothing_when_no_order_went():
    db = _PlanDB()
    assert tt.save_plan(db, "u1", "Crypto|bitcoin", "BTC", {"side": "long"}, _got(ok=False)) is None and db.rows == []


def test_purpose_from_the_ticket_is_checked_and_small():
    assert tt.purpose({"kind": "dip", "sure": 4, "out_days": 21, "why": "y" * 2000, "suggested": "dip"}) == \
        {"kind": "dip", "sure": 4, "out_days": 21, "why": "y" * 1000, "suggested": "dip"}
    assert tt.purpose({"kind": "moon", "sure": 4}) == {}
    assert tt.purpose({"kind": "hold", "sure": 9, "out_days": 4})["sure"] is None
    assert tt.purpose({"kind": "hold", "out_days": 4})["out_days"] is None        # not one of the Journal's steps


def test_fast_context_skips_only_the_demo_read(monkeypatch):
    """/trade/context?fast=1 (23 Dec 2026): for a two-step admin it skips the live demo read and says demo_pending;
    for anyone else it is the normal context; without fast the demo is read as before."""
    pytest.importorskip("fastapi")          # the data service's own packages (not installed in the main test job)
    from types import SimpleNamespace
    from service import app as A, trade_ticket

    seen = []
    monkeypatch.setattr(trade_ticket, "context", lambda db, uid, key, lang, demo=False: (seen.append(demo), {"ok": True})[1])
    admin = SimpleNamespace(token="t", id="u", db=SimpleNamespace(rpc=lambda name: SimpleNamespace(execute=lambda: SimpleNamespace(data=True))))
    monkeypatch.setattr(A, "_claims", lambda token: {"aal": "aal2"})
    assert A.trade_context(key="Crypto|bitcoin", lang="en", fast=True, who=admin) == {"ok": True, "demo_pending": True}
    assert A.trade_context(key="Crypto|bitcoin", lang="en", fast=False, who=admin) == {"ok": True}
    monkeypatch.setattr(A, "_claims", lambda token: {"aal": "aal1"})
    assert A.trade_context(key="Crypto|bitcoin", lang="en", fast=True, who=admin) == {"ok": True}
    assert seen == [False, True, False]


def test_the_ticket_sees_a_shares_own_earnings_report(monkeypatch):
    """It read a field earnings_box never had, so no ticket ever showed an earnings report (found 1 Jan 2027)."""
    from datetime import datetime, timezone

    import macro_calendar
    import rocks
    now = datetime(2027, 1, 1, tzinfo=timezone.utc)
    monkeypatch.setattr(macro_calendar, "upcoming", lambda *a, **k: [])
    monkeypatch.setattr(rocks, "asset_rocks", lambda *a, **k: [])
    box = {"report_date": "2027-01-10", "at": "2027-01-10T21:00:00+00:00", "estimated": False, "overdue": False}
    monkeypatch.setattr(rocks, "earnings_box", lambda *a: box)
    got, read = tt._events("Stock", "X", "equity", now)
    assert read and [(e["at"], e["major"], e["when"]) for e in got] == [(box["at"], True, None)]
    monkeypatch.setattr(rocks, "earnings_box", lambda *a: {**box, "overdue": True})
    assert tt._events("Stock", "X", "equity", now)[0][0]["when"] == "any_day"

    def broken(*a):
        raise RuntimeError("down")
    monkeypatch.setattr(rocks, "earnings_box", broken)
    assert tt._events("Stock", "X", "equity", now) == ([], False)            # said on the ticket, never "nothing blocks this plan"


def test_an_account_that_cannot_be_read_is_not_no_platform():
    class Down:
        def table(self, name):
            raise RuntimeError("down")
    got = tt._account(Down(), "me", "Crypto|bitcoin")
    assert got["unread"] and got["capital"] is None
