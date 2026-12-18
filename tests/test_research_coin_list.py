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


def _ok(_pair, _month):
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
    quiet = rc.month_list(_coins(daily), MONTH, {"BTC"}, lambda p, m: 0.5 if p == "QQQUSDT" else 0.0)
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
