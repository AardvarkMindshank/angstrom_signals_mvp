import liquidation_levels as liq


def bar(t, h, l, c):
    return {"t": t, "h": h, "l": l, "c": c}


def test_rising_open_interest_puts_longs_below_and_shorts_above():
    bars = [bar(0, 101, 99, 100), bar(1, 101, 99, 100)]
    oi = [{"t": 0, "c": 1_000_000}, {"t": 1, "c": 2_000_000}]
    result = liq.estimate_levels(bars, oi)
    assert result["price"] == 100
    assert result["longs"] and all(level["price"] < 99 for level in result["longs"])
    assert result["shorts"] and all(level["price"] > 101 for level in result["shorts"])
    # 10x is the biggest share, so its level (about 9.5% away) is the strongest.
    assert 89 < result["longs"][0]["price"] < 92
    assert 108 < result["shorts"][0]["price"] < 111
    # 100x positions sit 0.5% away, inside that hour's own range, so they are already gone.
    total = sum(l["usd"] for l in result["longs"]) + sum(s["usd"] for s in result["shorts"])
    assert abs(total - 850_000) < 1


def test_long_short_ratio_splits_the_new_positions():
    bars = [bar(0, 101, 99, 100), bar(1, 101, 99, 100)]
    oi = [{"t": 0, "c": 0.0 + 1}, {"t": 1, "c": 1_000_001}]
    result = liq.estimate_levels(bars, oi, [{"t": 1, "r": 3.0}])
    longs = sum(l["usd"] for l in result["longs"])
    shorts = sum(s["usd"] for s in result["shorts"])
    assert abs(longs / (longs + shorts) - 0.75) < 0.01


def test_price_trading_through_a_level_removes_it():
    bars = [bar(0, 101, 99, 100), bar(1, 101, 99, 100), bar(2, 100, 85, 88)]
    oi = [{"t": 0, "c": 1_000_000}, {"t": 1, "c": 2_000_000}, {"t": 2, "c": 2_000_000}]
    result = liq.estimate_levels(bars, oi)
    # The drop to 85 liquidated the 10x and tighter longs; nothing is left above 85.
    assert all(level["price"] < 85 for level in result["longs"])


def test_falling_open_interest_shrinks_every_level():
    bars = [bar(0, 101, 99, 100), bar(1, 101, 99, 100), bar(2, 101, 99, 100)]
    grow = [{"t": 0, "c": 1_000_000}, {"t": 1, "c": 2_000_000}]
    half = grow + [{"t": 2, "c": 1_500_000}]
    before = liq.estimate_levels(bars[:2], grow)
    after = liq.estimate_levels(bars, half)
    assert abs(after["longs"][0]["usd"] - before["longs"][0]["usd"] * 0.75) < 1


def test_open_interest_uses_only_hours_every_market_reported():
    a = [{"t": 1, "c": 10}, {"t": 2, "c": 12}]
    b = [{"t": 2, "c": 5}]
    assert liq.combine_open_interest([a, b]) == [{"t": 2, "c": 17.0}]
    assert liq.combine_open_interest([]) == []


def test_pick_markets_prefers_big_exchanges_and_usdt_perpetuals():
    exchanges = [{"code": "A", "name": "Binance"}, {"code": "6", "name": "Bybit"}, {"code": "Z", "name": "Tiny"}]
    markets = [
        {"symbol": "SUIUSDC_PERP.A", "exchange": "A", "base_asset": "SUI", "quote_asset": "USDC", "is_perpetual": True, "margined": "STABLE"},
        {"symbol": "SUIUSDT_PERP.A", "exchange": "A", "base_asset": "SUI", "quote_asset": "USDT", "is_perpetual": True, "margined": "STABLE"},
        {"symbol": "SUIUSDT.6", "exchange": "6", "base_asset": "SUI", "quote_asset": "USDT", "is_perpetual": True, "margined": "STABLE"},
        {"symbol": "SUIUSD_PERP.A", "exchange": "A", "base_asset": "SUI", "quote_asset": "USD", "is_perpetual": True, "margined": "COIN"},
        {"symbol": "SUIUSDT.Z", "exchange": "Z", "base_asset": "SUI", "quote_asset": "USDT", "is_perpetual": True, "margined": "STABLE"},
        {"symbol": "BTCUSDT_PERP.A", "exchange": "A", "base_asset": "BTC", "quote_asset": "USDT", "is_perpetual": True, "margined": "STABLE"},
    ]
    chosen = [m["symbol"] for m in liq.pick_markets(markets, exchanges, "sui")]
    assert chosen == ["SUIUSDT_PERP.A", "SUIUSDT.6"]


def test_bad_rows_are_skipped():
    bars = [{"t": 0, "h": None, "l": 1, "c": 1}, bar(1, 101, 99, 100)]
    oi = [{"t": 0, "c": "x"}, {"t": 1, "c": 5}]
    result = liq.estimate_levels(bars, oi)
    assert result["price"] == 100 and result["longs"] == [] and result["shorts"] == []


def test_nearby_levels_are_merged_into_one():
    merged = liq.merge_nearby([(0.820, 100.0), (0.822, 100.0), (0.8241, 200.0), (0.90, 50.0)])
    assert len(merged) == 2
    price, usd = merged[0]
    assert usd == 400.0 and 0.820 < price < 0.8241
    assert merged[1] == (0.90, 50.0)


def test_series_line_up_on_the_price_bars():
    bars = [bar(10, 2, 1, 1.5), bar(20, 2, 1, 1.6)]
    oi = [{"t": 10, "c": 100.0}, {"t": 20, "c": 110.0}]
    ratios = [{"t": 20, "r": 1.4}]
    funding = [{"t": 10, "o": 0.0001, "h": 0.0002, "l": 0.0, "c": 0.0001}]
    liqs = [[{"t": 20, "l": 5.0, "s": 1.0}], [{"t": 20, "l": 2.0, "s": 0.0}]]
    series = liq.build_series(bars, oi, ratios, funding, liqs)
    assert series["t"] == [10, 20] and series["price"] == [1.5, 1.6]
    assert series["oi"] == [100.0, 110.0]
    assert series["ls"] == [None, 1.4]
    assert series["funding"] == [0.0001, None]
    assert series["liq_long"] == [0.0, 7.0] and series["liq_short"] == [0.0, 1.0]


def test_call_budget_per_coin():
    assert liq.calls_for([{}, {}, {}]) == 11


def test_switching_the_chart_levels_off_stays_off():
    import pathlib
    source = pathlib.Path(__file__).resolve().parents[1].joinpath("app.py").read_text(encoding="utf-8")
    block = source[source.index("liq_offered_before = "):][:600]
    assert "not liq_offered_before" in block
    assert 'st.session_state["_chart_liq_offered"] = LIQ_KEY in indicator_keys' in block


def test_the_map_keeps_each_bucket_with_its_leverage_mix():
    # open interest grows once at 100: every leverage adds a long bucket below and a short bucket above
    bars = [{"t": 1, "h": 101, "l": 99, "c": 100}, {"t": 2, "h": 100.5, "l": 99.5, "c": 100}]
    oi = [{"t": 1, "c": 1_000_000}, {"t": 2, "c": 2_000_000}]
    result = liq.estimate_levels(bars, oi)
    rows = result["map"]["rows"]
    assert result["map"]["leverage"] == list(liq.LEVERAGE_MIX)
    longs = [r for r in rows if r[1] == "l"]
    shorts = [r for r in rows if r[1] == "s"]
    assert longs and shorts
    assert all(r[0] < 100 for r in longs) and all(r[0] > 100 for r in shorts)
    # the 10x share sits furthest from the price, higher leverage nearer
    furthest_long = min(longs, key=lambda r: r[0])
    assert furthest_long[2 + list(liq.LEVERAGE_MIX).index(10)] > 0
    nearest_long = max(longs, key=lambda r: r[0])
    assert nearest_long[2 + list(liq.LEVERAGE_MIX).index(10)] == 0


# ---- 7 Dec 2026: sweeps, incremental updates, pacing


def test_a_sweep_is_recorded_with_its_size_and_price():
    bars = [bar(0, 101, 99, 100), bar(3600, 101, 99, 100), bar(7200, 100, 85, 88)]
    oi = [{"t": 0, "c": 1_000_000}, {"t": 3600, "c": 2_000_000}, {"t": 7200, "c": 1_800_000}]
    result = liq.estimate_levels(bars, oi)
    longs = [s for s in result["sweeps"] if s["side"] == "longs"]
    assert len(longs) == 1 and longs[0]["t"] == 7200
    assert 85 < longs[0]["price"] < 99
    assert 0 < longs[0]["usd"] <= longs[0]["book_usd"]


class FakeClient:
    """Coinalyze answers from one long made-up history, cut to the window asked for."""

    def __init__(self, hours, now):
        self.calls, self.now = 0, now
        self.rows = []
        price = 100.0
        for i in range(hours):
            t = now - (hours - i) * 3600
            price *= 1.004 if i % 7 < 4 else 0.993
            self.rows.append({"t": t, "o": price, "h": price * 1.01, "l": price * 0.985, "c": price,
                              "oi": 1e6 + 5000 * (i % 13), "r": 1.2, "liq_l": 300.0 * (i % 5), "liq_s": 100.0})

    def history(self, path, symbols, hours, **extra):
        self.calls += len(symbols)
        rows = [r for r in self.rows if r["t"] > self.now - hours * 3600 - 1]
        pick = {"/open-interest-history": lambda r: {"t": r["t"], "c": r["oi"] / len(symbols)},
                "/ohlcv-history": lambda r: {"t": r["t"], "h": r["h"], "l": r["l"], "c": r["c"]},
                "/long-short-ratio-history": lambda r: {"t": r["t"], "r": r["r"]},
                "/funding-rate-history": lambda r: {"t": r["t"], "c": 0.0001},
                "/liquidation-history": lambda r: {"t": r["t"], "l": r["liq_l"] / len(symbols), "s": r["liq_s"] / len(symbols)}}[path]
        return {s: [pick(r) for r in rows] for s in symbols}

    def daily(self, path, symbols, days, **extra):
        self.calls += len(symbols)
        return {s: [] for s in symbols}


MARKETS = [{"symbol": "AUSDT_PERP.A", "has_long_short_ratio_data": True}, {"symbol": "AUSDT.6"}]


def test_an_hourly_update_fetches_only_new_hours_and_gives_the_same_levels():
    now = 1_765_000_000
    full = liq.levels_for_coin(FakeClient(400, now), MARKETS, now=now)
    full["status"] = "ok"
    later = now + 3600
    client = FakeClient(401, later)
    step = liq.levels_for_coin(client, MARKETS, previous=full, now=later)
    again = liq.levels_for_coin(FakeClient(401, later), MARKETS, now=later)
    assert step["longs"] == again["longs"] and step["shorts"] == again["shorts"]
    assert step["series"]["t"] == again["series"]["t"]
    assert len(step["series"]["t"]) <= liq.LOOKBACK_HOURS + 1
    assert step["daily_at"] == full["daily_at"]            # the daily series isn't fetched again within the day
    assert client.calls == 2 * len(MARKETS) + 3


def test_merge_keeps_stored_values_when_the_new_fetch_has_none():
    old = {"t": [1, 2], "price": [1.0, 2.0], "liq_long": [5.0, 6.0]}
    new = {"t": [2, 3], "price": [2.5, 3.0], "liq_long": [None, 7.0]}
    merged = liq.merge_series(old, new)
    assert merged["t"] == [1, 2, 3]
    assert merged["price"] == [1.0, 2.5, 3.0]
    assert merged["liq_long"] == [5.0, 6.0, 7.0]


def test_failed_liquidations_are_unknown_not_zero():
    series = liq.build_series([bar(0, 2, 1, 1.5)], [], [], [], None)
    assert series["liq_long"] == [None]


def test_the_pacer_waits_when_a_minute_is_full():
    clock = [0.0]
    waited = []
    pacer = liq.Pacer(per_minute=10, clock=lambda: clock[0], sleep=lambda s: (waited.append(s), clock.__setitem__(0, clock[0] + s)))
    pacer.wait_for(6)
    pacer.wait_for(4)
    assert not waited
    pacer.wait_for(3)
    assert waited and clock[0] >= 60
