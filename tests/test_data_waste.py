"""24 Dec 2026, data review: guards so the waste it found can't come back quietly (docs/fixes_register.md, W rows)."""
import json
import sys
from datetime import datetime, timezone
from types import SimpleNamespace

import binance_data as bn

CATALOG = {("Stock", "AAPL"): "Apple", ("Stock", "CC=F"): "Cocoa", ("Stock", "EURUSD=X"): "Euro"}


def _fresh(monkeypatch, known):
    monkeypatch.setattr(bn, "_DAY", {"rows": {}, "retry": 0.0})
    monkeypatch.setattr(bn, "_UNKNOWN_PAIRS", {})
    monkeypatch.setattr(bn, "KNOWN_PAIRS", known)


def _answer(names):
    return [{"symbol": s, "lastPrice": "2", "openPrice": "1", "closeTime": 0} for s in names]


def test_the_day_change_asks_only_for_our_pairs_and_once(monkeypatch):
    _fresh(monkeypatch, {"bitcoin": "BTCUSDT", "solana": "SOLUSDT", "gone": None})
    calls = []

    def get(path, params, timeout=0):
        calls.append(json.loads(params["symbols"]))
        return _answer(calls[-1])
    assert bn.day_ticker("BTCUSDT", get)["last"] == 2
    assert bn.day_ticker("SOLUSDT", get)["open"] == 1
    assert calls == [["BTCUSDT", "SOLUSDT"]]


def test_one_unknown_pair_does_not_lose_the_others_and_is_not_asked_again(monkeypatch):
    _fresh(monkeypatch, {f"c{i}": f"C{i}USDT" for i in range(100)})
    calls = []

    def get(path, params, timeout=0):
        names = json.loads(params["symbols"])
        calls.append(names)
        if "OLDUSDT" in names:
            exc = RuntimeError("bad symbol")
            exc.response = SimpleNamespace(status_code=400, json=lambda: {"code": -1121})
            raise exc
        return _answer(names)
    assert bn.day_ticker("OLDUSDT", get) is None and len(calls) < 20
    n = len(calls)
    assert bn.day_ticker("OLDUSDT", get) is None and bn.day_ticker("C7USDT", get)["last"] == 2 and len(calls) == n


def test_a_binance_timeout_keeps_the_last_figures_then_tries_again(monkeypatch):
    _fresh(monkeypatch, {"bitcoin": "BTCUSDT"})
    clock, down = [1000.0], [False]
    monkeypatch.setattr(bn.time, "time", lambda: clock[0])

    def get(path, params, timeout=0):
        if down[0]:
            raise TimeoutError("busy")
        return _answer(json.loads(params["symbols"]))
    assert bn.day_ticker("BTCUSDT", get)
    clock[0] += 90; down[0] = True
    assert bn.day_ticker("BTCUSDT", get)                     # the last figures stand
    clock[0] += 300
    assert bn.day_ticker("BTCUSDT", get) is None             # but not for ever
    clock[0] += 20; down[0] = False
    assert bn.day_ticker("BTCUSDT", get)


def test_another_refusal_does_not_strike_pairs_off(monkeypatch):
    _fresh(monkeypatch, {"bitcoin": "BTCUSDT"})

    def odd(path, params, timeout=0):
        exc = RuntimeError("bad request")
        exc.response = SimpleNamespace(status_code=400, json=lambda: {"code": -1100})
        raise exc
    assert bn.day_ticker("BTCUSDT", odd) is None and not bn._UNKNOWN_PAIRS
    bn._DAY["retry"] = 0.0
    assert bn.day_ticker("BTCUSDT", lambda p, params, timeout=0: _answer(json.loads(params["symbols"])))


def test_futures_and_currencies_are_never_asked_for_options_or_analysts(monkeypatch):
    import asset_insights
    import options_snapshots as op
    asked = []
    monkeypatch.setattr(op, "latest_snapshots", lambda *a: {})
    monkeypatch.setattr(op, "equity_book", lambda t, now, chain=None: (asked.append(t) or (None, None, "none")))
    monkeypatch.setattr(op, "crypto_book", lambda *a: (None, "none"))
    op.refresh_due(None, CATALOG, now=datetime(2026, 12, 23, 20, 0, tzinfo=timezone.utc), log=lambda *_: None)
    assert asked == ["AAPL"]
    asked.clear()
    monkeypatch.setattr(asset_insights, "_checked", lambda s, keys: ({}, set()))
    monkeypatch.setattr(asset_insights, "stock", lambda s: asked.append(s))
    asset_insights.refresh_due(None, CATALOG)
    assert asked == ["AAPL"]


def test_a_search_with_no_headlines_waits(monkeypatch):
    import shared_refresh as sr
    saved = {}

    class T:
        def __getattr__(self, name): return lambda *a, **k: self
        def upsert(self, row, **k): saved[row["key"]] = row["value"]; return self
        def execute(self): return SimpleNamespace(data=[{"value": saved.get(sr.NO_NEWS_KEY, {})}])
    db = SimpleNamespace(table=lambda name: T())
    sr.remember_no_news(db, "Stock|CC=F", "no_headlines")
    sr.remember_no_news(db, "Stock|AAPL", "model_error")            # the AI was busy: tried again next pass, as before
    waits = sr.no_news_until(db)
    assert list(waits) == [sr.no_news_id("Stock|CC=F")] and "CC=F" not in json.dumps(saved)


def _no_prices(monkeypatch, coingecko):
    import data_fetchers as df
    tickers = []
    monkeypatch.setattr(df, "_coingecko_symbol", coingecko)
    monkeypatch.setattr(df, "_history_from_yahoo", lambda t, *a: tickers.append(t) or (_ for _ in ()).throw(RuntimeError("none")))
    monkeypatch.setattr(df, "_coingecko_ohlc", lambda *a: (_ for _ in ()).throw(RuntimeError("none")))
    monkeypatch.setattr(bn, "checked_pair", lambda *a: None)
    return df, tickers


def test_a_coin_on_our_list_is_not_asked_of_coingecko(monkeypatch):
    df, asked = _no_prices(monkeypatch, lambda c: (_ for _ in ()).throw(AssertionError("asked")))
    monkeypatch.setattr(df, "COIN_LIST_SYMBOLS", {"some-new-coin": "SNC"})
    df._fetch_crypto("some-new-coin", 200, "BTC")
    assert set(asked) == {"SNC-USD"}


def test_a_watchlist_label_never_chooses_the_coin(monkeypatch):
    """A member's "Some coin (BTC)" must not store Bitcoin's prices for it: CoinGecko's symbol outranks the label."""
    df, asked = _no_prices(monkeypatch, lambda c: "FOO")
    monkeypatch.setattr(df, "COIN_LIST_SYMBOLS", {})
    df._fetch_crypto("some-coin", 200, "BTC")
    assert set(asked) == {"FOO-USD"}


def test_news_matching_without_the_outlet_lists_gives_the_same_result(monkeypatch):
    """Data review step 3: the wire reads the outlet lists only of the stories it widens; same stories, same outlets."""
    import copy
    import random
    from datetime import timedelta

    import news_filter
    import news_wire as nw
    now = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
    rnd = random.Random(4)
    nouns = "Bitcoin Nvidia Tesla Fed gold oil Solana Apple Boeing Intel Ripple Coinbase Pfizer Shell Toyota Sony".split()
    verbs = "surges plunges beats misses halts launches acquires sues warns recalls delays approves".split()
    things = "earnings exchange factory lawsuit upgrade merger pipeline chip vaccine battery satellite outage".split()

    def line():
        return f"{rnd.choice(nouns)} {rnd.choice(verbs)} {rnd.choice(things)} after {rnd.choice(nouns)} {rnd.choice(things)} report"
    stored = []
    for i in range(300):
        t = line()
        stored.append({"id": i, "story_key": f"k{i}", "words": sorted(news_filter.content_words(t)), "outlets": 1 + i % 4,
                       "sources": [{"source": f"Outlet {j}", "title": t} for j in range(1 + i % 4)]})
    heads = [{"title": line(), "source": f"Outlet {rnd.randrange(8)}", "link": "https://x.example", "rail": "crypto",
              "published": now - timedelta(minutes=k)} for k in range(150)]
    old = nw.merge(copy.deepcopy(stored), heads, now)
    read = []

    class Q:
        def select(self, cols): assert cols == "id,sources"; return self
        def in_(self, col, ids): self.ids = ids; read.extend(ids); return self
        def execute(self): return SimpleNamespace(data=[{"id": s["id"], "sources": s["sources"]} for s in stored if s["id"] in self.ids])
    short = [{k: v for k, v in s.items() if k != "sources"} for s in copy.deepcopy(stored)]
    new = nw.merge(nw.with_sources(SimpleNamespace(table=lambda n: Q()), short, heads, now), heads, now)
    assert len(old[1]) > 20 and new[0] == old[0]
    assert {i: (s["outlets"], s["sources"]) for i, s in new[1].items()} == {i: (s["outlets"], s["sources"]) for i, s in old[1].items()}
    assert len(set(read)) < len(stored)


def test_the_other_seasons_sec_run_stops():
    import sec_filings_read as sec

    def db(n):
        q = SimpleNamespace(execute=lambda: SimpleNamespace(data=[{"ticker": str(i)} for i in range(n)]))
        q.select = q.gte = q.limit = lambda *a: q
        return SimpleNamespace(table=lambda name: q)
    at = lambda m, d, h, mi: datetime(2026, m, d, h, mi, tzinfo=timezone.utc)      # noqa: E731
    assert sec.slot_taken(db(0), at(12, 23, 14, 27)) and sec.slot_taken(db(0), at(12, 23, 20, 17))       # winter: too early
    assert not sec.slot_taken(db(0), at(12, 23, 15, 27)) and not sec.slot_taken(db(0), at(12, 23, 21, 17))
    assert not sec.slot_taken(db(0), at(7, 23, 14, 27)) and not sec.slot_taken(db(0), at(7, 23, 20, 17))  # summer
    assert sec.slot_taken(db(500), at(7, 23, 15, 27)) and sec.slot_taken(db(500), at(7, 23, 21, 17))
    # after the close only reads since 16:00 New York count, so a late morning read can't stand in for the evening's
    seen = []
    q = SimpleNamespace(execute=lambda: SimpleNamespace(data=[]))
    q.select = q.limit = lambda *a: q
    q.gte = lambda col, v: (seen.append(v), q)[1]
    sec.slot_taken(SimpleNamespace(table=lambda n: q), at(12, 23, 21, 17))
    assert seen == ["2026-12-23T21:00:00+00:00"]
    assert not sec.slot_taken(db(200), at(7, 23, 15, 27))                          # an incomplete read is tried again


def test_the_order_book_saves_the_pictures_the_page_shows():
    from service import orderbook as ob
    assert [m for m in range(60) if ob.saved_minute(1_800_000_000 // 3600 * 3600 + m * 60)] == [0, 10, 20, 30, 40, 50]


def test_a_story_whose_outlets_were_not_read_is_left_alone():
    from datetime import timedelta

    import news_filter
    import news_wire as nw
    now = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
    title = "Solana upgrade halts trading after exchange outage"
    story = {"id": 1, "words": sorted(news_filter.content_words(title)), "outlets": 9}
    head = {"title": title, "source": "New", "link": "x", "rail": "crypto", "published": now - timedelta(minutes=1)}
    assert nw.merge([story], [head], now) == ([], {})


def test_the_order_book_says_how_long_it_has_run_since_the_last_break():
    from service import orderbook as ob
    assert ob.unbroken_minutes([]) == 0 and ob.unbroken_minutes([600]) == 1
    assert ob.unbroken_minutes(list(range(0, 7201, 600))) == 121
    assert ob.unbroken_minutes([0, 600, 1200] + list(range(40_000, 43_601, 600))) == 61
