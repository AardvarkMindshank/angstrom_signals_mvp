"""Each coin's checked price source and symbol known before the worker fetches (11 Dec 2026)."""
import binance_data as bn
import shared_refresh as sr


class _Q:
    def __init__(self, rows):
        self.rows, self.wanted = rows, None

    def select(self, *a):
        return self

    def in_(self, col, ids):
        self.wanted = set(ids)
        return self

    def execute(self):
        class R:
            pass
        r = R()
        r.data = [x for x in self.rows if x["coin_id"] in self.wanted]
        return r


class _Db:
    def __init__(self, rows):
        self.rows = rows

    def table(self, name):
        assert name == "crypto_universe"
        return _Q(self.rows)


def test_universe_pairs_are_registered_and_symbols_added(monkeypatch):
    monkeypatch.setattr(bn, "KNOWN_PAIRS", {})
    db = _Db([{"coin_id": "blockstack", "symbol": "stx", "pair": "STXUSDT", "included": True},
              {"coin_id": "tiny-coin", "symbol": "tny", "pair": None, "included": False},
              {"coin_id": "other", "symbol": "oth", "pair": "OTHUSDT", "included": True}])
    cat = {("Crypto", "blockstack"): "Stacks", ("Crypto", "tiny-coin"): "Tiny (TNY)", ("Stock", "AAPL"): "Apple"}
    out = sr.with_crypto_sources(db, cat)
    assert bn.KNOWN_PAIRS == {"blockstack": "STXUSDT"}        # only the catalog's coins, only checked pairs
    assert out[("Crypto", "blockstack")] == "Stacks (STX)"
    assert out[("Crypto", "tiny-coin")] == "Tiny (TNY)" and out[("Stock", "AAPL")] == "Apple"
    assert sr.symbol_of(out[("Crypto", "blockstack")]) == "STX"


def test_a_failing_read_leaves_the_catalog_alone(monkeypatch):
    monkeypatch.setattr(bn, "KNOWN_PAIRS", {})

    class Broken:
        def table(self, name):
            raise RuntimeError("no table")
    cat = {("Crypto", "blockstack"): "Stacks"}
    assert sr.with_crypto_sources(Broken(), cat) == cat


def test_symbols_are_added_even_when_the_pair_is_already_known(monkeypatch):
    # 12 Dec 2026: the funnels register the whole universe earlier in the pass, so OpenEden's pair was known, its symbol
    # was never added, and with CoinGecko refusing the worker it went unpriced on every pass.
    monkeypatch.setattr(bn, "KNOWN_PAIRS", {"openeden": "EDENUSDT"})
    db = _Db([{"coin_id": "openeden", "symbol": "eden", "pair": "EDENUSDT", "included": True}])
    out = sr.with_crypto_sources(db, {("Crypto", "openeden"): "OpenEden"})
    assert out[("Crypto", "openeden")] == "OpenEden (EDEN)"
