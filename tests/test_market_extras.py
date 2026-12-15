"""market_extras: which stocks are due an earnings lookup, and that a 'no date' never wipes a date still ahead."""
import market_extras as mx


def test_due_is_never_checked_or_stale_oldest_first():
    now = 1_800_000_000
    iso = lambda t: __import__("datetime").datetime.fromtimestamp(t, __import__("datetime").timezone.utc).isoformat()
    catalog = {("Stock", "AAPL"): "", ("Stock", "msft"): "", ("Stock", "NVDA"): "", ("Crypto", "bitcoin"): ""}
    rows = {"Stock|AAPL": {"earnings_checked_at": iso(now - 3600)},
            "Stock|MSFT": {"earnings_checked_at": iso(now - 13 * 3600)}}
    from market_store import asset_market_key
    rows = {asset_market_key("Stock", k.split("|")[1]): v for k, v in rows.items()}
    assert mx.earnings_due(catalog, rows, now) == ["NVDA", "MSFT"]


def test_keep_known_date_ahead():
    from market_store import asset_market_key
    rows = {asset_market_key("Stock", "AAPL"): {"next_earnings": "2099-01-01"},
            asset_market_key("Stock", "OLD"): {"next_earnings": "2000-01-01"}}
    got = mx.keep_known({"AAPL": None, "OLD": None, "NEW": "2099-02-02"}, rows, "2026-11-28")
    assert got == {"AAPL": "2099-01-01", "OLD": None, "NEW": "2099-02-02"}


class _Db:
    """asset_market with just the calls refresh_due makes."""
    def __init__(self, rows):
        self.rows, self.saved = rows, []

    def table(self, _name):
        return _Query(self)


class _Query:
    def __init__(self, db):
        self.db, self.tests, self.n, self.up = db, [], None, None

    def select(self, *_a, **_k): return self
    def order(self, *_a, **_k): return self
    def eq(self, c, v): self.tests.append(lambda r: r.get(c) == v); return self
    def in_(self, c, v): self.tests.append(lambda r: r.get(c) in v); return self
    def is_(self, c, _v): self.tests.append(lambda r: r.get(c) is None); return self
    def or_(self, text):                  # "<column>.is.null,<column>.lt.<time>"
        c, v = text.split(",")[1].split(".lt.")
        assert text == f"{c}.is.null,{c}.lt.{v}"
        self.tests.append(lambda r: r.get(c) is None or r[c] < v)
        return self
    def limit(self, n): self.n = n; return self
    def upsert(self, rows, **_k): self.up = rows; return self

    def execute(self):
        if self.up is not None:
            self.db.saved += self.up
            return type("R", (), {"data": []})()
        return type("R", (), {"data": [r for r in self.db.rows if all(t(r) for t in self.tests)][:self.n]})()


def _row(ticker, days_ago, **extra):
    from datetime import datetime, timedelta, timezone
    from market_store import asset_market_key
    at = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()
    return {"asset_key": asset_market_key("Stock", ticker), "kind": "Stock", "asset_id": ticker, "logo_url": "https://x/l.png",
            "earnings_checked_at": at, "dividend_checked_at": at, **extra}


def test_unwatched_due_skips_watched_fresh_and_futures():
    from market_store import asset_market_key
    db = _Db([_row("COO", 25), _row("AAPL", 25), _row("KO", 0.5), _row("GC=F", 25)])
    for column in ("earnings_checked_at", "dividend_checked_at"):
        got = mx.unwatched_due(db, column, {asset_market_key("Stock", "AAPL")})
        assert [r["asset_id"] for r in got.values()] == ["COO"]
    many = _Db([_row(f"Z{i}", 25) for i in range(40)])
    assert len(mx.unwatched_due(many, "earnings_checked_at", set())) == mx.UNWATCHED_PER_RUN


def test_an_unwatched_stock_whose_report_date_passed_is_looked_up_again(monkeypatch):
    import data_fetchers as df
    asked = {}
    monkeypatch.setattr(df, "stock_next_earnings", lambda t, today=None: asked.setdefault("e", t) and {"COO": None, "AAPL": "2099-01-01"})
    monkeypatch.setattr(df, "stock_dividends", lambda t, today=None: asked.setdefault("d", t) and {x: {"pays": False} for x in t})
    monkeypatch.setattr(df, "stock_market_caps", lambda t: {})
    db = _Db([_row("AAPL", 1), _row("COO", 25, next_earnings="2020-12-02"), _row("KO", 0.1)])
    mx.refresh_due(db, {("Stock", "AAPL"): "Apple"})
    assert asked == {"e": ["AAPL", "COO"], "d": ["AAPL", "COO"]}            # the watched one first
    saved = {r["asset_id"]: r for r in db.saved if "next_earnings" in r}
    assert saved["COO"]["next_earnings"] is None and saved["AAPL"]["next_earnings"] == "2099-01-01"


def test_an_unwatched_stock_with_no_dividend_lookup_yet_is_due():
    db = _Db([_row("COO", 0.1, dividend_checked_at=None)])
    assert [r["asset_id"] for r in mx.unwatched_due(db, "dividend_checked_at", set()).values()] == ["COO"]
    assert mx.unwatched_due(db, "earnings_checked_at", set()) == {}


def test_a_failed_unwatched_read_is_skipped():
    class Boom:
        def table(self, _n): raise RuntimeError("down")
    assert mx.unwatched_due(Boom(), "earnings_checked_at", set()) == {}
