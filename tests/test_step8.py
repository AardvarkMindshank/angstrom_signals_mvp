"""Data review step 8 (25 Dec 2026): faults found in the price loaders, each reproduced."""
import time

import numpy as np
import pandas as pd
import pytest

import binance_data as bn
import chart_data as cd


def bars(price=100.0, n=30, end="2026-12-23"):
    days = pd.date_range(end=end, periods=n, tz="UTC")
    return pd.DataFrame({k: float(price) for k in ("open", "high", "low", "close", "volume")}, index=days)


# ---- one load, one request

def test_reading_yahoos_session_details_makes_no_second_request(monkeypatch):
    from yfinance.scrapers.history import PriceHistory

    import data_fetchers
    asked = []

    class Data:
        def get(self, url, params=None, **k):
            asked.append(params)
            raise RuntimeError("throttled")
    h = PriceHistory(Data(), "AAPL", "America/New_York")
    h._history_metadata = {"exchangeTimezoneName": "America/New_York", "regularMarketTime": 5, "YF repair?": False}

    class Ticker:
        def history(self, **k):
            f = bars(); f.columns = [c.title() for c in f.columns]
            return f.tz_convert("America/New_York")

        @property
        def history_metadata(self):
            return h.get_history_metadata()
    monkeypatch.setattr(data_fetchers, "_yahoo", lambda: type("Y", (), {"Ticker": staticmethod(lambda s: Ticker())}))
    _raw, meta = cd._yahoo_fetch("AAPL", "1d", None, "1y")
    assert not asked and meta["exchangeTimezoneName"] == "America/New_York" and "regularMarketTime" in meta
    with pytest.raises(KeyError):
        dict(Ticker().history_metadata)
    assert len(asked) == 1                         # what copying the whole of it did


def test_a_refused_load_is_asked_again_only_in_batch_jobs(monkeypatch):
    calls, slept = [], []
    monkeypatch.setattr(cd.time, "sleep", slept.append)

    def fetch(*a):
        calls.append(a)
        if len(calls) < 3:
            raise RuntimeError("429")
        return bars(), {}
    with pytest.raises(RuntimeError):
        cd._asked(fetch, "A", "1d", None, "1y")
    assert len(calls) == 1 and not slept
    monkeypatch.setattr(cd, "RETRY_WAITS", (0,))
    cd.retry(cd.BATCH_WAITS, 300)
    calls.clear()
    assert len(cd._asked(fetch, "A", "1d", None, "1y")[0]) == 30 and slept == [2, 6]
    # an outage: after six loads in a row have failed every try, no more waiting; and never past the job's allowance
    slept.clear()
    down = lambda *a: (_ for _ in ()).throw(RuntimeError("down"))     # noqa: E731
    for _ in range(50):
        with pytest.raises(RuntimeError):
            cd._asked(down, "A", "1d", None, "1y")
    assert len(slept) == 18
    cd.retry(cd.BATCH_WAITS, 10)
    slept.clear()
    with pytest.raises(RuntimeError):
        cd._asked(down, "A", "1d", None, "1y")
    assert slept == [2, 6]
    cd.retry((0,), 0)


def test_a_funnel_check_loads_each_candle_history_once(monkeypatch):
    import funnel_runner as fr
    import prism
    from signal_library import replay_display as rd

    calls = []
    monkeypatch.setattr(fr, "short_candles", lambda *key: calls.append(key) or f"candles of {key[1]}")
    monkeypatch.setattr(rd, "display_run", lambda *a, **k: k["candles"])
    monkeypatch.setattr(prism, "steps_needed", lambda doc: 1)
    monkeypatch.setattr(prism, "run_now", lambda doc, assets, live_context, replay: [
        {"id": a[1], "answer": replay[0](a[0], a[1], "1h")} for a in assets])
    doc = {"standalone": [{"ref": {"timeframe": "1h"}}]}
    assets = [("crypto", f"c{i}", "") for i in range(40)]
    rows = fr.default_evaluate(None)(doc, assets, pd.Timestamp("2026-12-23", tz="UTC"))
    assert len(calls) == 40 and rows[7]["answer"] == "candles of c7"


# ---- New York's hours

def _given(zone, open_, close):
    """What yfinance really hands over: Yahoo's answer after its own formatting."""
    from yfinance.utils import format_history_metadata
    at = lambda t: int(pd.Timestamp(t, tz=zone).timestamp())     # noqa: E731
    part = lambda: {"timezone": "EST", "gmtoffset": 0, "start": at(open_), "end": at(close)}     # noqa: E731
    return format_history_metadata({"exchangeTimezoneName": zone, "currentTradingPeriod": {k: part() for k in ("pre", "regular", "post")}})


def test_an_early_day_never_shortens_the_days_before_it():
    """Yahoo gives today's hours. On 24 Dec they end at 13:00: every earlier day would lose its afternoon bars."""
    session = cd.session_from_metadata(_given("America/New_York", "2026-12-24 09:30", "2026-12-24 13:00"))
    assert session == ("America/New_York", 570, 960)
    index = pd.date_range("2026-12-23 09:30", periods=7, freq="1h", tz="America/New_York")
    day = pd.DataFrame({k: np.arange(1.0, 8) for k in ("open", "high", "low", "close", "volume")}, index=index)
    assert len(cd.group_session(day, 60, session)) == 7
    assert cd.candle_end(pd.Timestamp("2026-12-21", tz="UTC"), "1W", "equity", session) == pd.Timestamp("2026-12-24 18:00", tz="UTC")


def test_a_foreign_share_keeps_its_own_hours():
    session = cd.session_from_metadata(_given("Europe/Berlin", "2026-12-22 09:00", "2026-12-22 17:30"))
    assert session == ("Europe/Berlin", 540, 1050)
    assert cd.candle_end(pd.Timestamp("2026-12-22", tz="UTC"), "1D", "equity", session) == pd.Timestamp("2026-12-22 16:30", tz="UTC")


# ---- the same coin

@pytest.fixture
def coin(monkeypatch):
    monkeypatch.setattr(bn, "KNOWN_PAIRS", {})
    monkeypatch.setattr(bn, "NOT_ON_BINANCE", set())
    monkeypatch.setattr(bn, "_VERDICTS", {})
    monkeypatch.setattr(bn, "_COINS", {})
    monkeypatch.setattr(bn, "trading_pairs", lambda *a: {"EDEN": "EDENUSDT", "BTC": "BTCUSDT"})
    state = {"gecko": {"symbol": "eden", "current_price": 0.10}, "binance": 0.101, "asked": 0}

    def gecko(_id):
        state["asked"] += 1
        return state["gecko"]
    monkeypatch.setattr(bn, "coingecko_coin", gecko)
    monkeypatch.setattr(bn, "last_price", lambda pair, *a: state["binance"])
    return state


def test_a_pair_is_used_only_when_the_prices_agree_and_the_answer_is_kept(coin):
    assert bn.checked_pair("openeden") == "EDENUSDT" and bn.checked_pair("openeden") == "EDENUSDT" and coin["asked"] == 1
    coin["gecko"] = {"symbol": "eden", "current_price": 0.001}
    assert bn.checked_pair("eden-network") is None and bn.checked_pair("eden-network") is None and coin["asked"] == 2
    assert bn.checked_pair("bitcoin", "BTC-USD") == "BTCUSDT" and coin["asked"] == 2          # our own table's ticker


def test_a_refusal_is_not_an_answer(coin):
    coin["gecko"] = None
    assert bn.checked_pair("openeden") is None
    coin["gecko"] = {"symbol": "eden", "current_price": 0.10}
    assert bn.checked_pair("openeden") == "EDENUSDT"
    coin["binance"] = None
    assert bn.checked_pair("other") is None
    coin["binance"] = 0.1
    assert bn.checked_pair("other") == "EDENUSDT"


def test_a_coingecko_refusal_is_asked_again_in_ten_minutes(monkeypatch):
    monkeypatch.setattr(bn, "_COINS", {})
    now, codes = [1000.0], [429, 200]
    monkeypatch.setattr(bn.time, "time", lambda: now[0])
    monkeypatch.setattr(bn.requests, "get", lambda *a, **k: type("R", (), {
        "status_code": codes.pop(0), "json": lambda s: [{"symbol": "x", "current_price": 2}]})())
    assert bn.coingecko_coin("x") is None
    now[0] += 500
    assert bn.coingecko_coin("x") is None and len(codes) == 1
    now[0] += 200
    assert bn.coingecko_coin("x")["current_price"] == 2


def test_the_live_chart_refuses_another_coins_prices(coin, monkeypatch):
    monkeypatch.setattr(cd, "CACHE", cd._Cache())
    monkeypatch.setattr(cd, "yahoo_symbol", lambda *a: "EDEN-USD")
    monkeypatch.setattr(cd, "_binance_candles", lambda *a: "Binance did not send candles for EDENUSDT just now. Try again in a minute.")
    monkeypatch.setattr(cd, "_yahoo_fetch", lambda *a: (bars(0.001, 400, pd.Timestamp.now().strftime("%Y-%m-%d")), {}))
    got = cd.load_candles("crypto", "openeden", "1D", "1Y")
    assert "different coin" in got["error"] and got["candles"].empty
    monkeypatch.setattr(cd, "CACHE", cd._Cache())
    monkeypatch.setattr(bn, "_VERDICTS", {})
    monkeypatch.setattr(cd, "_yahoo_fetch", lambda *a: (bars(0.098, 400, pd.Timestamp.now().strftime("%Y-%m-%d")), {}))
    assert cd.load_candles("crypto", "openeden", "1D", "1Y")["error"] is None
    monkeypatch.setattr(cd, "yahoo_symbol", lambda *a: None)
    assert "Binance did not send" in cd.load_candles("crypto", "openeden", "1D", "1Y")["error"]


def test_a_set_history_never_takes_a_guessed_ticker_unchecked(coin, monkeypatch):
    import data_fetchers
    import set_history as sh

    monkeypatch.setattr(sh, "_FRAMES", {})
    monkeypatch.setattr(data_fetchers, "_history_from_yahoo", lambda *a: bars(0.001, 400))
    monkeypatch.setattr(sh, "calculate_indicators", lambda f: f, raising=False)
    monkeypatch.setattr(bn, "klines", lambda *a, **k: bars(0.1, 200))
    import scoring
    monkeypatch.setattr(scoring, "calculate_indicators", lambda f: f)
    frame = sh.full_daily("crypto", "openeden")
    assert frame is not None and float(frame["close"].iloc[-1]) == 0.1


# ---- Coinalyze

class Answer:
    def __init__(self, code, after=""):
        self.status_code, self.headers = code, {"Retry-After": after}

    def raise_for_status(self): pass

    def json(self): return ["ok"]


def _client(monkeypatch, answers, deadline=None):
    import liquidation_levels as ll

    slept = []
    monkeypatch.setattr(ll.time, "sleep", slept.append)
    monkeypatch.setattr(ll.time, "monotonic", lambda: 0.0)
    c = ll.Coinalyze("k", session=type("S", (), {"get": lambda s, *a, **k: answers.pop(0)})())
    c.deadline = deadline
    return ll, c, slept


def test_coinalyze_waits_and_asks_again(monkeypatch):
    _ll, c, slept = _client(monkeypatch, [Answer(429, "12.5"), Answer(429), Answer(200)], deadline=1000)
    assert c.get("/x") == ["ok"] and slept == [13.0, 20.0]


def test_coinalyze_gives_up_at_the_deadline_or_after_three_waits(monkeypatch):
    ll, c, slept = _client(monkeypatch, [Answer(429, "30")], deadline=20)
    with pytest.raises(ll.RateLimited):
        c.get("/x")
    assert not slept
    ll, c, slept = _client(monkeypatch, [Answer(429, "900")] * 4, deadline=10_000)
    with pytest.raises(ll.RateLimited):
        c.get("/x")
    assert slept == [60.5] * 3


def test_an_hour_is_seen_when_its_answer_came_not_when_it_was_asked(monkeypatch):
    import liquidation_levels as ll

    clock = [1_800_000_000.0]
    monkeypatch.setattr(ll.time, "time", lambda: clock[0])
    hour = int(clock[0] // 3600 * 3600) - 7200

    class Client:
        def history(self, path, symbols, hours, **k):
            clock[0] += 60                                       # each answer takes a minute, as after a refusal
            row = {"t": hour, "o": 1, "h": 1, "l": 1, "c": 1, "r": 1, "s": 1}
            return {s: [row] for s in symbols}
        daily = history
    start = clock[0]
    got = ll.levels_for_coin(Client(), [{"symbol": "BTC", "has_long_short_ratio_data": True}], daily=False)
    assert got["series"]["seen"] == [int(start + 300)]
    later = ll.levels_for_coin(Client(), [{"symbol": "BTC", "has_long_short_ratio_data": True}], daily=False,
                               previous={**got, "status": "ok"})
    assert later["series"]["seen"] == [int(start + 300)]              # an hour we had keeps its time


# ---- drivers (R12)

def test_a_value_revised_and_put_back_is_recorded_again():
    import cf_drivers

    history = {}
    for at, reading in (("t1", 1), ("t2", 2), ("t3", 1), ("t4", 1)):
        d = {"as_of": "2026-12-22", "reading": reading}
        cf_drivers.merge_history(history, {"made_at": at, "assets": {"GC=F": {"positioning": d}}})
    assert [(e["reading"], e["first_seen_at"]) for e in history["assets"]["GC=F"]["positioning"]] == [(1, "t1"), (2, "t2"), (1, "t3")]
    assert d["first_seen_at"] == "t3"


def test_arbitrum_and_jupiter_use_their_own_yahoo_tickers():
    assert cd.yahoo_symbol("crypto", "arbitrum") == "ARB11841-USD" and cd.yahoo_symbol("crypto", "ARB") == "ARB11841-USD"
    assert cd.yahoo_symbol("crypto", "jupiter-exchange-solana") == "JUP29210-USD"


def test_a_failed_benchmark_is_not_an_unknown(monkeypatch):
    """The S&P 500 not loading made every share in the check Unknown, saved for that close and never tried again."""
    import funnel_runner as fr
    import prism
    from signal_library import replay_display as rd

    monkeypatch.setattr(fr, "short_candles", lambda k, a, tf: {"error": "429"} if a == "SPY" else "bars")
    monkeypatch.setattr(rd, "display_run", lambda *a, **k: k["candles"])
    monkeypatch.setattr(prism, "steps_needed", lambda doc: 1)

    def run_now(doc, assets, live_context, replay):
        replay[0]("equity", "SPY", "1D")
        return [{"id": "AAPL", "answer": "unknown", "reason": "x"}, {"id": "MSFT", "answer": "no", "reason": "y"}]
    monkeypatch.setattr(prism, "run_now", run_now)
    rows = fr.default_evaluate(None)({"standalone": [{"ref": {"timeframe": "1D"}}]}, [("equity", "AAPL", ""), ("equity", "MSFT", "")],
                                     pd.Timestamp("2026-12-23 21:00", tz="UTC"))
    assert rows[0]["reason"].startswith("Not evaluated") and "SPY" in rows[0]["reason"] and rows[1]["answer"] == "no"


def test_a_no_is_checked_again_in_ten_minutes_and_a_yes_tomorrow(coin, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(bn.time, "time", lambda: now[0])
    coin["gecko"] = {"symbol": "eden", "current_price": 0.12}             # it moved fast between the two prices
    assert bn.checked_pair("openeden") is None
    coin["gecko"] = {"symbol": "eden", "current_price": 0.10}
    now[0] += 700
    assert bn.checked_pair("openeden") == "EDENUSDT"
    coin["gecko"] = None
    now[0] += 80_000
    assert bn.checked_pair("openeden") == "EDENUSDT"


def test_the_coins_not_on_the_list_cost_one_request(monkeypatch):
    monkeypatch.setattr(bn, "_COINS", {})
    monkeypatch.setattr(bn, "KNOWN_PAIRS", {"bitcoin": "BTCUSDT"})
    asked, code = [], [429]
    monkeypatch.setattr(bn.requests, "get", lambda url, **k: asked.append(k["params"]["ids"]) or type("R", (), {
        "status_code": code[0], "json": lambda s: [{"id": "a", "symbol": "a", "current_price": 1}]})())
    bn.ask_coins(["bitcoin", "a", "b"])
    assert bn.coingecko_coin("a") is None and bn.coingecko_coin("b") is None and asked == ["a,b"]      # refused: one ask in all
    bn._COINS.clear(); code[0] = 200
    bn.ask_coins(["a", "b"])
    assert bn.coingecko_coin("a")["current_price"] == 1 and bn.coingecko_coin("b") is None and len(asked) == 2


def test_a_missing_share_is_downloaded_once_a_job():
    import price_store as ps

    asked = []
    r = ps.Reader(None, live=lambda *a: asked.append(a) or (bars(), {}))
    r._frames, r.info = {"X": bars()}, {"newest": {}}
    for _ in range(3):
        r.fetch("AAPL", "1d", None, "max")
    assert len(asked) == 1 and r.live_used == 1


def test_a_half_day_abroad_never_cuts_the_days_before_it():
    """London closes at 12:30 on 24 and 31 December."""
    days = pd.bdate_range("2026-12-01", "2026-12-23", tz="Europe/London")
    index = pd.DatetimeIndex([d + pd.Timedelta(hours=h) for d in days for h in range(8, 17)])
    raw = pd.DataFrame({k: 1.0 for k in ("open", "high", "low", "close", "volume")}, index=index)
    half = _given("Europe/London", "2026-12-24 08:00", "2026-12-24 12:30")
    normal = _given("Europe/London", "2026-12-23 08:00", "2026-12-23 16:30")
    assert len(cd.build_candles(raw, "1h", "equity", half)[0]) == len(raw)
    candles, session = cd.build_candles(raw, "1h", "equity", normal)
    assert len(candles) == len(raw) and session == ("Europe/London", 480, 990)
    assert len(cd.build_candles(raw, "1h", "equity", {})[0]) == len(raw)


def test_a_coin_with_a_numbered_yahoo_ticker_keeps_its_binance_pair(coin, monkeypatch):
    coin["gecko"] = None                                                   # CoinGecko refusing
    monkeypatch.setattr(bn, "trading_pairs", lambda *a: {"ARB": "ARBUSDT", "JUP": "JUPUSDT", "SUI": "SUIUSDT"})
    for name, pair in (("arbitrum", "ARBUSDT"), ("jupiter-exchange-solana", "JUPUSDT"), ("sui", "SUIUSDT")):
        assert bn.checked_pair(name, cd.yahoo_symbol("crypto", name)) == pair


def test_bitcoin_failing_in_its_own_batch_is_seen_as_a_lost_benchmark(monkeypatch):
    import funnel_runner as fr
    import prism
    from signal_library import replay_display as rd

    monkeypatch.setattr(fr, "short_candles", lambda k, a, tf: {"error": "429"} if a == "bitcoin" else "bars")
    monkeypatch.setattr(rd, "display_run", lambda *a, **k: k["candles"])
    monkeypatch.setattr(prism, "steps_needed", lambda doc: 1)
    monkeypatch.setattr(prism, "run_now", lambda doc, assets, live_context, replay: [
        {"id": a[1], "answer": "yes" if replay[0]("crypto", "bitcoin", "1D") == "bars" else "unknown", "reason": ""} for a in assets])
    rows = fr.default_evaluate(None)({"standalone": [{"ref": {"timeframe": "1D"}}]}, [("crypto", "bitcoin", ""), ("crypto", "ethereum", "")],
                                     pd.Timestamp("2026-12-23", tz="UTC"))
    assert all(r["reason"].startswith("Not evaluated") for r in rows)


def test_the_app_never_shows_or_asks_binance_for_a_yahoo_code():
    """Monero's page said "Binance yahoo:XMR-USD" and its hourly chart asked Binance for that (25 Dec 2026)."""
    import pathlib
    text = (pathlib.Path(__file__).resolve().parent.parent / "web/src/lib/assets.js").read_text()
    line = next(x for x in text.splitlines() if "pair: " in x and "r.pair" in x)
    assert 'startsWith("yahoo:") ? null : r.pair' in line


def test_a_failed_chart_reads_plainly_and_says_the_true_reason(monkeypatch):
    """A failed source showed its raw error, and Bitcoin's saved prices said no source had it (tester, 25 Dec 2026)."""
    from service import pro_chart as pro

    raw = "Could not load 1 hour candles for XMR-USD (HTTPSConnectionPool(host='query2.finance.yahoo.com'))."
    said = {"error": raw, "candles": None}
    monkeypatch.setattr(pro.chart_candles, "load_candles", lambda *a, **k: dict(said))
    pro._frames.clear()
    got = pro.candles_with_indicators(None, "Crypto", "monero", "1h", "1M")["error"]
    assert got == "The chart couldn't load just now. Please try again."
    assert pro._plain_error("Binance sent no 1 hour candles for EDENUSDT. Try again in a minute.") == got
    assert "same ticker" not in pro._plain_error("Yahoo Finance's X-USD is a different coin with the same ticker, so ...")

    days = pd.date_range(end=pd.Timestamp.now(tz="UTC").normalize(), periods=400, freq="D")
    held = pd.DataFrame({c: [float(100 + i % 7) for i in range(400)] for c in ("open", "high", "low", "close", "volume")}, index=days)
    monkeypatch.setattr(pro, "_stored_daily", lambda *a: held)
    for kind, error, words in (("Crypto", raw, "couldn't load just now"), ("Stock", raw, "couldn't load just now"),
                               ("Crypto", "Neither Binance nor Yahoo Finance has candles for this coin", "neither Binance")):
        said["error"] = error
        pro._frames.clear()
        assert words in pro.candles_with_indicators(None, kind, "x", "1D", "1Y")["source"]
