"""Trade ticket context: the member's open risk, holding and names (service/trade_ticket.py)."""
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
            {"user_id": "u1", "asset_key": "Crypto|bitcoin", "direction": "long", "current_price": 100.0, "stop_loss": 90.0,
             "units": 10, "value_usd": 1000, "invested_usd": 1100, "platform": "etoro", "name": "Bitcoin", "symbol": "BTC"},
            {"user_id": "u1", "asset_key": "Stock|NVDA", "direction": "short", "current_price": 200.0, "stop_loss": 210.0,
             "units": 5, "value_usd": 1000, "platform": "etoro"},
            {"user_id": "u1", "asset_key": "Crypto|solana", "direction": "long", "current_price": 50.0, "stop_loss": None,
             "units": 4, "value_usd": 200, "platform": "binance"},
            {"user_id": "u2", "asset_key": "Crypto|bitcoin", "direction": "long", "current_price": 100.0, "units": 999, "value_usd": 99900},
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
    assert a["risk_usd"]["total"] == 100 + 50 + 200                 # long to 90, short to 210, no stop = all of it
    assert a["risk_usd"]["crypto"] == 300 and a["risk_usd"]["no_stop"] == 1
    assert [h["entry"] for h in a["holding"]] == [None] and a["holding"][0]["stop"] == 90.0
    assert a["platforms"]["etoro"]["cash"] == 800.0


def test_names_from_the_universe_tables_then_the_holding():
    db = _db()
    assert tt._names(db, "Crypto", "bitcoin", {}) == ("Bitcoin", "BTC")
    assert tt._names(db, "Stock", "nvda", {}) == ("NVIDIA", "NVDA")
    assert tt._names(db, "Crypto", "unknown", {"holding": [{"name": "Odd coin", "symbol": "odd"}]}) == ("Odd coin", "ODD")
    assert tt._names(db, "Crypto", "unknown", {}) == ("unknown", "UNKNOWN")


def test_numbers_that_are_not_finite_are_dropped():
    assert tt._num("1e999") is None and tt._num("nan") is None and tt._num("12.5") == 12.5
