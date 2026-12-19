"""The monthly research coin list's rules, on made-up coins (no network)."""

import pandas as pd

import research_coin_list as rc


def _frame(start, days, close=1.0, dollars=1_000_000.0, trades=100):
    idx = pd.date_range(start, periods=days, freq="D", tz="UTC")
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": dollars / close,
                         "quote_volume": dollars, "trades": trades}, index=idx)


def _coins(daily):
    coins, _ = rc.daily_table(daily)
    return coins


def _ok(_pairs, _month, *_):
    return 0.0


MONTH = pd.Timestamp("2021-01-01", tz="UTC")


def test_rules_pick_by_volume_and_keep_bitcoin():
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000, dollars=100_000)}
    for i in range(105):
        daily[f"ZZ{i:03d}USDT"] = _frame("2019-01-01", 731, dollars=1_000_000 + i * 10_000)
    got = rc.month_list(_coins(daily), MONTH, {"BTC"}, _ok)
    names = [c["coin"] for c in got["coins"]]
    assert len(names) == 100 and "BTC" in names
    assert "ZZ104" in names and "ZZ000" not in names


def test_each_rule_leaves_a_coin_out():
    start = "2019-01-01"
    daily = {
        "BTCUSDT": _frame(start, 731, close=10_000),
        "AAAUSDT": _frame(start, 731),                                   # passes
        "NEWUSDT": _frame("2020-08-01", 153),                            # rule 2: under 200 days
        "LOWUSDT": _frame(start, 731, dollars=100_000),                  # rule 3: too little volume
        "GAPUSDT": _frame(start, 731).drop(pd.Timestamp("2020-12-20", tz="UTC")),   # rule 4: a missing day
        "OLDUSDT": _frame(start, 700),                                   # rule 1: stopped trading
        "USDCUSDT": _frame(start, 731),                                  # rule 6: stablecoin
    }
    got = rc.month_list(_coins(daily), MONTH, {"BTC"}, _ok)
    assert sorted(c["coin"] for c in got["coins"]) == ["AAA", "BTC"]


def test_quiet_hours_and_btc_pairs_count():
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000),
             "QQQUSDT": _frame("2019-01-01", 731, dollars=100_000),
             "QQQBTC": _frame("2019-01-01", 731, dollars=20.0)}          # 20 BTC a day at 10,000 = $200,000
    got = rc.month_list(_coins(daily), MONTH, {"BTC"}, _ok)
    assert "QQQ" in [c["coin"] for c in got["coins"]]
    quiet = rc.month_list(_coins(daily), MONTH, {"BTC"}, lambda p, m, *_: 0.5 if "QQQUSDT" in p else 0.0)
    assert "QQQ" not in [c["coin"] for c in quiet["coins"]] and quiet["left_out_quiet_hours"] == ["QQQ"]


def test_renames_join_one_history():
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000),
             "XZCUSDT": _frame("2019-01-01", 600),
             "FIROUSDT": _frame(pd.Timestamp("2019-01-01") + pd.Timedelta(days=600), 131)}
    got = rc.month_list(_coins(daily), MONTH, {"BTC"}, _ok)
    assert "FIRO" in [c["coin"] for c in got["coins"]]


def test_quiet_share_counts_missing_hours():
    idx = pd.date_range(MONTH - pd.Timedelta(hours=168), MONTH - pd.Timedelta(hours=1), freq="h", tz="UTC")
    h = pd.DataFrame({"trades": 5.0, "volume": 1.0}, index=idx).iloc[10:]
    assert abs(rc.quiet_share(h, MONTH) - 10 / 168) < 1e-9


def test_leveraged_and_lookalikes():
    assert rc.excluded("ETHBULL", {"ETH", "ETHBEAR"}) == "leveraged"
    assert rc.excluded("JUP", {"J"}) is None
    assert rc.excluded("WBTC", set()) == "wrapped or staked"


def test_luna_split():
    before, after = pd.Timestamp("2022-01-01", tz="UTC"), pd.Timestamp("2022-07-01", tz="UTC")
    assert rc.identity("LUNA", before)[0] == "LUNA-OLD" and rc.identity("LUNC", after)[0] == "LUNA-OLD"
    assert rc.identity("LUNA", after)[0] == "LUNA"


def test_files_are_cut_at_the_holdout():
    import io, zipfile
    rows = []
    for d in ("2024-10-28", "2024-10-29", "2024-10-30", "2024-10-31"):
        t = int(pd.Timestamp(d, tz="UTC").timestamp() * 1000)
        rows.append(f"{t},1,1,1,1,1,{t + 1},1,1,0,0,0")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("ZZZUSDT-1d-2024-10.csv", "\n".join(rows))
    f = rc._read_zip(buf.getvalue())
    assert f.index.max() < rc.HOLDOUT and len(f) == 2


def test_a_renamed_coin_keeps_trading_after_the_old_pair_stops():
    daily = {"BTCUSDT": _frame("2019-01-01", 900, close=10_000),
             "LENDUSDT": _frame("2019-01-01", 600),
             "AAVEUSDT": _frame(pd.Timestamp("2019-01-01") + pd.Timedelta(days=590), 310)}
    month = pd.Timestamp("2021-06-01", tz="UTC")
    got = rc.month_list(_coins(daily), month, {"BTC"}, _ok)
    assert "AAVE" in [c["coin"] for c in got["coins"]]


# ---------------------------------------------------------------- coin list reviews, 19 Dec 2026 (made-up tickers)

def _names(got):
    return [c["coin"] for c in got["coins"]]


def test_bitcoin_is_kept_before_it_has_200_days():
    daily = {"BTCUSDT": _frame("2020-10-01", 92, close=10_000)}
    assert _names(rc.month_list(_coins(daily), MONTH, {"BTC"}, _ok)) == ["BTC"]


def test_a_swap_pause_and_a_rename_keep_the_coin(monkeypatch):
    monkeypatch.setattr(rc, "SYMBOL_MAP", rc.SYMBOL_MAP + [("OLDQ", "NEWQ", 1.0, "2020-12-20")])
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000),
             "OLDQUSDT": _frame("2019-01-01", 715),                       # last day 15 Dec 2020
             "NEWQUSDT": _frame("2020-12-22", 10)}                        # starts after a 6-day pause
    coins = _coins(daily)
    assert len(coins["NEWQ"]["pause"]) == 6
    assert "NEWQ" in _names(rc.month_list(coins, MONTH, {"BTC"}, _ok))
    gap = dict(daily, NEWQUSDT=_frame("2020-12-22", 10).drop(pd.Timestamp("2020-12-27", tz="UTC")))
    got = rc.month_list(_coins(gap), MONTH, {"BTC"}, _ok)                # a missing day after the pause still counts
    assert "NEWQ" not in _names(got)


def test_exchange_wide_missing_hours_dont_count():
    want = pd.date_range(MONTH - pd.Timedelta(hours=168), MONTH - pd.Timedelta(hours=1), freq="h", tz="UTC")
    h = pd.DataFrame({"trades": 5.0, "volume": 1.0, "quote_volume": 200_000.0}, index=want).iloc[40:]
    assert rc.hour_stats(h, MONTH)["quiet"] > 0.2
    got = rc.hour_stats(h, MONTH, set(want[:40]))
    assert got["quiet"] == 0 and got["counted"] == 128 and got["p10"] == 200_000


def test_too_few_hours_falls_back_to_the_daily_rules():
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000), "AAAUSDT": _frame("2019-01-01", 731)}
    got = rc.month_list(_coins(daily), MONTH, {"BTC"}, lambda *_: {"quiet": 0.9, "p10": 0.0, "counted": 20})
    assert "AAA" in _names(got) and "AAA" in got["hourly_check_skipped"]


def test_a_redenomination_is_one_price_history(monkeypatch):
    monkeypatch.setattr(rc, "SYMBOL_MAP", [("RDQ", "RDQ", 0.001, "2020-07-01"), ("RDQ", "RDZ", 1.0, "2020-10-01")])
    before = _frame("2019-01-01", 547, close=5.0)                       # to 30 Jun 2020, in old units
    after = _frame("2020-07-01", 92, close=0.005)                       # new units: 1 old = 1,000 new
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000), "RDQUSDT": pd.concat([before, after]),
             "RDZUSDT": _frame("2020-10-01", 92, close=0.005)}
    assert rc.identity("RDQ", pd.Timestamp("2020-01-01", tz="UTC")) == ("RDZ", 0.001)
    coins = _coins(daily)
    assert rc.jumps(coins, {}) == []
    checks = rc.map_checks(coins)
    assert all(c["ok"] for c in checks), checks


def test_collapsed_and_fan_tokens_are_left_out(monkeypatch):
    monkeypatch.setattr(rc, "FAILED", {"BUSTQ": ("2020-12-15", "made-up collapse")})
    monkeypatch.setattr(rc, "FAN_TOKENS", {"FANQ"})
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000), "BUSTQUSDT": _frame("2019-01-01", 731),
             "FANQUSDT": _frame("2019-01-01", 731)}
    assert _names(rc.month_list(_coins(daily), MONTH, {"BTC"}, _ok)) == ["BTC"]
    early = rc.month_list(_coins(daily), pd.Timestamp("2020-12-01", tz="UTC"), {"BTC"}, _ok)
    assert "BUSTQ" in _names(early)                                      # dated: in the list before the event


def test_why_a_coin_left_is_given():
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000), "AAAUSDT": _frame("2019-01-01", 700)}
    got = rc.month_list(_coins(daily), MONTH, {"BTC"}, _ok, previous={"BTC", "AAA"})
    assert got["left"] == {"AAA": "rule 1: no USDT trade on the last day"}


def test_entries_carry_ratio_and_tiers():
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000, dollars=50_000_000)}
    got = rc.month_list(_coins(daily), MONTH, {"BTC"}, lambda *_: {"quiet": 0.0, "p10": 500_000, "counted": 168})
    e = got["coins"][0]
    assert e["ratio"] == 1.0 and e["tiers"] == ["swing", "day"] and e["pair"] == "BTCUSDT"


# ---------------------------------------------------------------- quant re-check, 19 Dec 2026 (made-up tickers)

def test_map_check_flags_a_wrong_ratio_as_real_booleans(monkeypatch):
    import json
    monkeypatch.setattr(rc, "SYMBOL_MAP", [("WRQ", "WRZ", 1 / 25, "2020-07-01")])   # true swap is 1:60
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000),
             "WRQUSDT": _frame("2019-01-01", 547, close=6.0),
             "WRZUSDT": _frame("2020-07-01", 92, close=0.1)}
    ck = rc.map_checks(_coins(daily))[0]
    assert ck["ok"] is False and isinstance(ck["step"], float)
    assert json.loads(json.dumps(ck, default=rc._plain))["ok"] is False


def test_unknown_types_are_refused_in_the_frozen_file():
    import json
    import numpy as np
    import pytest
    assert json.dumps({"ok": np.bool_(False)}, default=rc._plain) == '{"ok": false}'
    with pytest.raises(TypeError):
        json.dumps({"t": pd.Timestamp("2020-01-01")}, default=rc._plain)


def test_no_hours_left_skips_the_hourly_check_and_no_data_has_its_own_reason():
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000), "AAAUSDT": _frame("2019-01-01", 731)}
    got = rc.month_list(_coins(daily), MONTH, {"BTC"}, lambda *_: {"quiet": None, "p10": None, "counted": 0})
    assert "AAA" in _names(got) and "AAA" in got["hourly_check_skipped"]
    none = rc.month_list(_coins(daily), MONTH, {"BTC"}, lambda *_: {"quiet": None, "p10": None, "counted": 168},
                         previous={"AAA"})
    assert none["left"] == {"AAA": "rule 5: no hourly data"}


def test_a_flat_halt_candle_is_a_pause_not_a_lost_coin(monkeypatch):
    monkeypatch.setattr(rc, "SYMBOL_MAP", [("HLQ", "HLQ", 0.01, "2020-12-20")])
    f = _frame("2019-01-01", 731)
    halt = [pd.Timestamp(d, tz="UTC") for d in ("2020-12-18", "2020-12-19")]
    f.loc[halt, ["quote_volume", "volume", "trades"]] = 0.0               # the archive printed flat candles
    coins = _coins({"BTCUSDT": _frame("2019-01-01", 731, close=10_000), "HLQUSDT": f})
    assert set(halt) <= coins["HLQ"]["pause"]
    assert "HLQ" in _names(rc.month_list(coins, MONTH, {"BTC"}, _ok))


def test_hours_join_across_pairs_and_skip_gaps_and_pauses():
    want = rc.week_hours(MONTH)
    a = pd.DataFrame({"trades": 5.0, "volume": 1.0, "quote_volume": 300_000.0}, index=want[:84])
    b = pd.DataFrame({"trades": 5.0, "volume": 1.0, "quote_volume": 300_000.0}, index=want[84:160])
    btc = pd.DataFrame({"trades": 9.0}, index=want[:164])                 # last 4 hours missing everywhere
    gaps = rc.exchange_gaps(btc, MONTH)
    assert len(gaps) == 4
    got = rc.joined_hour_stats([a, b], MONTH, gaps, set())
    assert got["counted"] == 164 and abs(got["quiet"] - 4 / 164) < 1e-9
    paused = rc.joined_hour_stats([a, b], MONTH, gaps, {want[-1].normalize()})
    assert paused["counted"] == 144                                       # the last day's 24 hours (gaps inside it)
    empty = rc.joined_hour_stats([pd.DataFrame(columns=["trades", "volume", "quote_volume"])], MONTH, set(), set())
    assert empty["quiet"] is None and empty["counted"] == 168


def test_segments_give_the_price_schedule(monkeypatch):
    monkeypatch.setattr(rc, "SYMBOL_MAP", [("SGQ", "SGQ", 1000.0, "2020-07-01"), ("SGQ", "SGZ", 1.0, "2020-10-01")])
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000),
             "SGQUSDT": _frame("2020-01-01", 274, close=0.001),
             "SGZUSDT": _frame("2020-10-01", 30, close=1.0)}
    segs = rc.segments(_coins(daily)["SGZ"])
    assert [(s["from"], s["pair"], s["ratio"]) for s in segs] == [
        ("2020-01-01", "SGQUSDT", 1000.0), ("2020-07-01", "SGQUSDT", 1.0), ("2020-10-01", "SGZUSDT", 1.0)]


def test_a_likely_missing_rename_is_reported():
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000), "OLDXUSDT": _frame("2019-01-01", 715)}
    coins = _coins(daily)
    lists = [{"month": "2021-01", "left": {"OLDX": "rule 1: no USDT trade on the last day"}}]
    first = {"NEWXUSDT": pd.Timestamp("2020-12-20", tz="UTC"), "FARUSDT": pd.Timestamp("2020-06-01", tz="UTC")}
    got = rc.rename_candidates(lists, coins, first)
    assert got == [{"month": "2021-01", "coin": "OLDX", "last_day": "2020-12-15", "new_pairs": ["NEWXUSDT"]}]


def test_the_switch_days_are_left_out_of_the_hourly_check(monkeypatch):
    monkeypatch.setattr(rc, "SYMBOL_MAP", rc.SYMBOL_MAP + [("OLDQ", "NEWQ", 1.0, "2020-12-29")])
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000),
             "OLDQUSDT": _frame("2019-01-01", 727),                       # last day 27 Dec 2020
             "NEWQUSDT": _frame("2020-12-29", 3)}                         # first day 29 Dec, after a 1-day pause
    coins = _coins(daily)
    edges = {pd.Timestamp(d, tz="UTC") for d in ("2020-12-27", "2020-12-29")}
    assert coins["NEWQ"]["swap_edges"] == edges
    seen = {}

    def check(_pairs, _month, skip):
        seen["skip"] = skip
        return 0.0
    rc.month_list(coins, MONTH, {"BTC"}, check)
    assert edges <= seen["skip"] and pd.Timestamp("2020-12-28", tz="UTC") in seen["skip"]
    assert not _coins({"BTCUSDT": _frame("2019-01-01", 731), "AAAUSDT": _frame("2019-01-01", 700)})["AAA"]["swap_edges"]   # no switch, no edges


def test_a_merged_coin_says_where_it_went(monkeypatch):
    monkeypatch.setattr(rc, "MERGED", {"AAA": "BBB"})
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000), "AAAUSDT": _frame("2019-01-01", 700)}
    got = rc.month_list(_coins(daily), MONTH, {"BTC"}, _ok, previous={"BTC", "AAA"})
    assert got["left"] == {"AAA": "merged into BBB"}


def test_every_ratio_points_the_right_way():
    per = {(o, n): r for o, n, r, _ in rc.SYMBOL_MAP}
    assert per[("BTT", "BTTC")] == 0.001 and per[("GXS", "REI")] == 0.1 and per[("FRONT", "SLF")] == 1.0


def test_a_spinoff_scales_the_old_prices_by_the_kept_share(monkeypatch):
    monkeypatch.setattr(rc, "SPINOFFS", [("OLDF", "KEPT", "SPUN")])
    daily = {"KEPTUSDT": _frame("2020-06-02", 5, close=6.0), "SPUNUSDT": _frame("2020-06-03", 5, close=4.0)}
    got, notes = rc.with_spinoffs(daily, [("OLDF", "KEPT", 1.0, "2020-06-02"), ("AAA", "BBB", 2.0, "2020-01-01")])
    assert got == [("OLDF", "KEPT", 0.6, "2020-06-02"), ("AAA", "BBB", 2.0, "2020-01-01")]
    assert "2020-06-03" in notes[0]
    assert rc.with_spinoffs({}, [("OLDF", "KEPT", 1.0, "x")])[0] == [("OLDF", "KEPT", 1.0, "x")]   # no data: unchanged


def test_a_coin_in_a_swap_pause_at_the_month_start_stays_and_says_when_it_opens(monkeypatch):
    monkeypatch.setattr(rc, "SYMBOL_MAP", rc.SYMBOL_MAP + [("OLDQ", "NEWQ", 1.0, "2021-01-03")])
    daily = {"BTCUSDT": _frame("2019-01-01", 740, close=10_000),
             "OLDQUSDT": _frame("2019-01-01", 728),                       # last day 29 Dec 2020
             "NEWQUSDT": _frame("2021-01-03", 5)}                         # opens 3 Jan, after the pause
    got = rc.month_list(_coins(daily), MONTH, {"BTC"}, _ok)
    entry = next(e for e in got["coins"] if e["coin"] == "NEWQ")
    assert entry["pair"] == "NEWQUSDT" and entry["tradable_from"] == "2021-01-03"
    on_last = dict(daily, OLDQUSDT=_frame("2019-01-01", 731))           # old pair trades to 31 Dec, new opens 3 Jan
    entry = next(e for e in rc.month_list(_coins(on_last), MONTH, {"BTC"}, _ok)["coins"] if e["coin"] == "NEWQ")
    assert entry["pair"] == "NEWQUSDT" and entry["tradable_from"] == "2021-01-03"
    plain = next(e for e in got["coins"] if e["coin"] == "BTC")
    assert "tradable_from" not in plain


def test_a_delisting_gives_its_announcement(monkeypatch):
    monkeypatch.setattr(rc, "DELISTED", {"AAA": ("2020-11-20", "src")})
    daily = {"BTCUSDT": _frame("2019-01-01", 731, close=10_000), "AAAUSDT": _frame("2019-01-01", 700)}
    got = rc.month_list(_coins(daily), MONTH, {"BTC"}, _ok, previous={"BTC", "AAA"})
    assert got["left"] == {"AAA": "rule 1: delisted from USDT (announced 2020-11-20)"}


def test_a_long_halt_is_recorded():
    daily = {"BTCUSDT": _frame("2019-01-01", 731),
             "AAAUSDT": pd.concat([_frame("2019-01-01", 100), _frame("2019-06-01", 10)])}
    assert rc.halts(_coins(daily)["AAA"]) == [["2019-04-10", "2019-06-01"]]
