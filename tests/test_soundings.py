"""Soundings: moves are marked from later candles only, conditions come from fixed cuts, and the corrections."""

import numpy as np
import pandas as pd

import soundings as so


def _frame(closes, spread=1.0):
    idx = pd.date_range("2020-01-01", periods=len(closes), freq="D", tz="UTC")
    c = np.asarray(closes, float)
    return pd.DataFrame({"open": c, "high": c + spread, "low": c - spread, "close": c, "volume": 1.0}, index=idx)


def made_grid(market="crypto"):
    """Made-up prices in the shape soundings_run.grid_step writes (the real grid holds closing prices, so it is private)."""
    import numpy as np
    import pandas as pd
    import soundings_view as v

    days = pd.date_range("2021-08-02", "2024-10-29", freq="D" if market == "crypto" else "B")
    report = v.load(v.FILES[market][0])
    names = {n for part in report["targets"].values() for r in part["results"] for n in r["condition"]} | {f"Tide: {x}" for x in so.TIDE_STATES}
    rng, n = np.random.default_rng(3), len(days)
    bits = lambda share: "".join("1" if x else "0" for x in rng.random(n) < share)                  # noqa: E731
    coin = lambda: {"start": f"{days[0]:%Y-%m-%d}", "days": n, "stopped": False,                    # noqa: E731
                    "offsets": None if market == "crypto" else [int((d - days[0]).days) for d in days],
                    "close": [float(x) for x in 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))],
                    "rise": bits(0.3), "fall": bits(0.3), "rows": {name: bits(0.3) for name in names}}
    return {"cut": "2024-10-29", "market": market, "coins": {c: coin() for c in (("BTC-USD", "ETH-USD") if market == "crypto" else ("AAPL", "MSFT"))}}


def test_a_rise_needs_two_typical_moves_before_one_down():
    closes = [100.0] * 40 + [100, 101, 103, 106, 110, 112, 112, 112, 112] + [112] * 10
    mv = so.moves(_frame(closes), cut=pd.Timestamp("2030-01-01"))
    i = 40                                     # the close before the climb
    assert mv["rise"].iloc[i] == 1.0 and mv["fall"].iloc[i] == 0.0
    assert np.isnan(mv["rise"].iloc[-1])       # no complete window at the end


def test_nothing_after_the_cut_is_used():
    closes = [100.0] * 60
    mv = so.moves(_frame(closes), cut=pd.Timestamp("2020-02-15"))
    last = mv["rise"].dropna().index.max().tz_localize(None)
    assert last + pd.Timedelta(days=so.WINDOW) <= pd.Timestamp("2020-02-15")


def test_conditions_use_fixed_cuts_and_labels():
    idx = pd.date_range("2020-01-01", periods=4, freq="D", tz="UTC")
    table = pd.DataFrame({"rsi.level|rsi": [25, 50, 75, None], "trend.direction|": ["up", "down", "up", None]},
                         index=idx)
    c = so.conditions(table)
    assert list(c["RSI (14) under 30"].fillna(-1)) == [1, 0, 0, -1]
    assert list(c["RSI (14) 70 or more"].fillna(-1)) == [0, 0, 1, -1]
    assert list(c["Trend: up"].fillna(-1)) == [1, 0, 1, -1]
    assert so.family("RSI (14) under 30") == so.family("RSI (14) 70 or more")


def test_benjamini_hochberg():
    assert so.bh([0.001, 0.02, 0.5, 0.04], q=0.1) == [True, True, False, True]
    assert so.bh([0.5, 0.6]) == [False, False]


def test_every_reading_is_a_real_signal_field():
    import lattice_editor as le

    cat = {s["id"]: {o["field"] for o in s["operands"]} for s in le.catalogue()}
    for sig, field, _, _ in so.READINGS:
        sig = sig.partition(":")[0]          # tides.current:dollar is tides.current with a setting
        assert sig in cat, sig
        assert field in cat[sig] or field.replace(".0.", ".*.") in cat[sig] or field == "", (sig, field)


def test_tides_columns_read_the_saved_history():
    got = so.tides_columns(pd.DatetimeIndex(["2020-03-16", "2022-06-15"], tz="UTC"))
    assert got.loc["2020-03-16", "tides.tide|tide"] == "out"
    assert got.loc["2020-03-16", "tides.tide|sea"] == "storm"
    assert got.loc["2022-06-15", "tides.current:dollar|direction"] in ("rising", "flat", "falling")


def test_chart_builds_from_the_saved_grid():
    import soundings_view as v

    class S:
        class context:
            class theme:
                type = "light"

    report, grid = v.load(), made_grid()
    coin = grid["coins"]["BTC-USD"]
    for target in ("rise", "fall"):
        rows = v.chart_rows(report, target, True)
        fig, summary, base = v.build_figure(S, coin, rows, target, "2023-01-01", "2023-12-31")
        assert 0 < base < 1
        assert len(summary) == len([r for r in rows if v.fired(coin, r["condition"]) is not None])
    assert v.fired(coin, ["Tide: in"]).count("1") > 100


def test_tradingview_payload_lines_up_with_the_days():
    import soundings_view as v

    report, grid = v.load(), made_grid()
    coin = grid["coins"]["ETH-USD"]
    rows = v.chart_rows(report, "fall", True)
    payload, summary, base = v.chart_payload(coin, rows, "fall", "2022-01-01", "2022-12-31", False)
    n = len(payload["times"])
    assert n == 365 and len(payload["close"]) == n and len(payload["move_flags"]) == n
    assert payload["rows"][0]["points"]                       # the Tide row
    for row in payload["rows"]:
        assert all(0 <= p[0] < n for p in row["points"])
    assert all(payload["move_flags"][k] == "1" for k in payload["moves"])


def test_open_as_set_hands_a_valid_set_to_the_editor():
    import lattice_sets as ls
    import soundings_view as v

    class S:
        session_state = {}

    report = v.load()
    r = [x for x in report["targets"]["rise"]["results"] if x["verdict"] == "survivor"][0]
    v.open_as_set(S, r, "rise")
    model = S.session_state["lattice_set_model"]
    assert S.session_state["_lattice_section_next"] == "sets"
    assert len(model["standalone"]) == len(r["condition"]) and model["lines"]
    assert not ls.checks(model, {})["blocks"]


def test_every_result_maps_to_set_lines():
    import soundings as so
    import soundings_view as v

    for part in v.load()["targets"].values():
        for r in part["results"]:
            assert so.set_model(r["condition"], "n", "p") is not None, r["condition"]


def test_card_keeps_its_verdict_label():
    import soundings_view as v

    r = [x for x in v.load()["targets"]["rise"]["results"] if x["verdict"] == "survivor"][0]
    html = v.card_html(r, "rise")
    top = html.split("snd-cond")[0]
    assert "Held up" in top and "Tide" not in top


def test_equity_chart_uses_trading_days():
    import pandas as pd
    import soundings_view as v

    g = made_grid("equity")
    coin = g["coins"][sorted(g["coins"])[0]]
    days = v.coin_days(coin)
    assert len(days) == coin["days"] and all(d.weekday() < 5 for d in days)
    assert days[-1] <= pd.Timestamp("2024-10-29")


def test_the_chart_data_is_read_from_the_private_store_and_tried_again(monkeypatch, tmp_path):
    import gzip
    import json

    import soundings_view as v

    good = gzip.compress(json.dumps(made_grid()).encode())
    asked = []

    def private(name):
        asked.append(name)
        if len(asked) == 1:
            raise RuntimeError("busy")
        return good
    monkeypatch.setattr(v, "_private", private)
    monkeypatch.setattr(v, "_GRID", {})
    monkeypatch.setattr(v, "_GRID_TRIED", {})
    path = tmp_path / "soundings_grid.json.gz"
    assert v.load_grid(path) is None and v.load_grid(path) is None and len(asked) == 1      # not asked on every view
    v._GRID_TRIED.clear()
    assert set(v.load_grid(path)["coins"]) == {"BTC-USD", "ETH-USD"} and v.load_grid(path) and len(asked) == 2
