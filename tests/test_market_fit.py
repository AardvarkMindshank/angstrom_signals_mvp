"""market_fit (12 Dec 2026): which Sets a funnel's market can use, the board's marks and the fixes."""

import copy

import funnel_editor as fe
import funnel_spec as fs
import funnel_templates as ft
import market_fit as mf
import prism_board as pb


def _vol_set():
    return ft.entry_set("long")                     # reads volume.relative


def test_reasons_follow_the_coverage_check():
    assert mf.misfit(_vol_set(), "forex") == "Not for Forex: needs volume"
    assert mf.misfit(_vol_set(), "crypto") is None
    assert mf.misfit(ft.entry_set("long", volume=False), "forex") is None
    flush = ft.fast_set("flush", 1, "long")
    assert mf.misfit(flush, "equity") == "Crypto only" and mf.misfit(flush, "crypto") is None
    assert mf.misfit(ft.money_flow_set("long"), "forex") is None          # Sonar money flow is price only


def test_switching_market_marks_the_stage_and_offers_the_fix():
    f = fe.template("crypto", "long")
    choices = pb.set_choices([], "u")
    assert fe.apply_action(f, {"op": "market", "market": "forex"}, choices, ft.library(), {}) is None
    assert f["market"] == "forex" and f["pool"] == {}
    board = fe.board_data(f, choices, ft.library(), {}, False, "s")
    last = board["stages"][-1]
    assert last["misfit"] == "Not for Forex: needs volume" and "no volume" in last["swap"]
    blocks, _ = fs.validate(f)
    assert any(b.startswith("Fix “") for b in blocks)
    fe.apply_action(f, {"op": "swap", "stage": len(f["stages"]) - 1}, choices, ft.library(), {})
    assert f["stages"][-1]["set_source"]["provided"] == "demo:entry_long_1h_novol"
    assert fe.board_data(f, choices, ft.library(), {}, False, "s")["stages"][-1]["misfit"] is None
    assert not [b for b in fs.validate(f)[0] if b.startswith("Fix “")]


def test_a_set_that_cannot_work_is_refused_and_marked_in_the_list():
    f = fe.template("forex", "long")
    choices = pb.set_choices([], "u")
    before = copy.deepcopy(f["stages"][0])
    err = fe.apply_action(f, {"op": "set", "stage": 0, "set": "demo:entry_long_1h"}, choices, ft.library(), {})
    assert err == "Not for Forex: needs volume" and f["stages"][0] == before
    sets = {s["key"]: s for s in fe.board_data(f, choices, ft.library(), {}, False, "s")["library"]["sets"]}
    assert sets.get("demo:entry_long_1h", {}).get("misfit") == "Not for Forex: needs volume"


def test_stocks_with_a_12_hour_stage_get_the_daily_fix():
    f = fe.template("crypto", "long")
    choices = pb.set_choices([], "u")
    fe.apply_action(f, {"op": "market", "market": "equity"}, choices, ft.library(), {})
    f["stages"][0]["set_body"], f["stages"][0]["set_source"] = ft.money_flow_set("long"), {}   # no daily EMA above
    i = next(k for k, s in enumerate(f["stages"]) if s["timeframe"] == "12h")
    st = fe.board_data(f, choices, ft.library(), {}, False, "s")["stages"][i]
    assert st["misfit"] == "Equities: no 12-hour candles" and st["swap"] == "Check it daily"
    fe.apply_action(f, {"op": "swap", "stage": i}, choices, ft.library(), {})
    assert f["stages"][i]["timeframe"] == "1D" and "12" not in f["stages"][i]["label"]
    assert fe.board_data(f, choices, ft.library(), {}, False, "s")["stages"][i]["misfit"] is None


def test_stocks_12_hour_stage_that_repeats_the_daily_one_is_removed():
    f = fe.template("crypto", "long")
    choices = pb.set_choices([], "u")
    fe.apply_action(f, {"op": "market", "market": "equity"}, choices, ft.library(), {})
    i = next(k for k, s in enumerate(f["stages"]) if s["timeframe"] == "12h")
    n = len(f["stages"])
    st = fe.board_data(f, choices, ft.library(), {}, False, "s")["stages"][i]
    assert st["swap"] == "Remove it: an earlier stage already checks this daily"
    assert fe.apply_action(f, {"op": "swap", "stage": i}, choices, ft.library(), {}) is None
    assert len(f["stages"]) == n - 1 and "12h" not in [s["timeframe"] for s in f["stages"]]
    assert not fs.validate(f)[0]


def test_a_saved_funnel_can_change_market_and_starts_again():
    f = fe.template("crypto", "long")
    f["id"] = "saved-1"
    saved = copy.deepcopy(f)
    choices = pb.set_choices([], "u")
    assert fe.apply_action(f, {"op": "market", "market": "commodity"}, choices, ft.library(), {}) is None
    assert f["market"] == "commodity"
    what, reset = fe.changes(saved, f)
    assert "The market changed." in what and reset
    assert fe.save_args(f)["p_market"] == "commodity" and fe.save_args(f)["p_id"] == "saved-1"


def test_a_change_that_leaves_follow_the_trend_is_refused_on_forex():
    choices = pb.set_choices([], "u")
    f = fe.template("crypto", "long")
    fe.apply_action(f, {"op": "market", "market": "forex"}, choices, ft.library(), {})
    before = copy.deepcopy(f["stages"])
    err = fe.apply_action(f, {"op": "set", "stage": 0, "set": "demo:flow_in_1d"}, choices, ft.library(), {})
    assert ft.kind_of([{**before[0], "set_source": {"provided": "demo:flow_in_1d"}}] + before[1:]) == "dip"
    assert err == mf.trend_only_words() and f["stages"] == before
    bad = copy.deepcopy(fe.template("crypto", "long", "dip"))
    bad["market"] = "forex"
    assert mf.trend_only_words() in fs.validate(bad)[0]
    assert mf.trend_only_words() not in fs.validate(fe.template("forex", "long"))[0]
    assert mf.trend_only_words() not in fs.validate(fe.template("commodity", "short"))[0]


def test_unknown_market_and_trend_only_markets():
    choices = pb.set_choices([], "u")
    f = fe.template("crypto", "long")
    assert fe.apply_action(f, {"op": "market", "market": "moon"}, choices, ft.library(), {}) == "That market isn't available."
    dip = fe.template("crypto", "long", "dip")
    assert fe.apply_action(dip, {"op": "market", "market": "forex"}, choices, ft.library(), {}) == mf.trend_only_words()
    assert dip["market"] == "crypto"
    marks = {m[0]: m[2:] for m in fe.board_data(dip, choices, ft.library(), {}, False, "s")["pool"]["markets"]}
    assert marks["forex"] and marks["commodity"] and not marks["equity"]


def test_switching_market_keeps_the_watchlist_choice():
    f = fe.template("crypto", "long")
    f["pool"] = {"top": 100, "watchlist_only": True}
    fe.apply_action(f, {"op": "market", "market": "equity"}, pb.set_choices([], "u"), ft.library(), {})
    assert f["pool"] == {"watchlist_only": True}


def test_add_is_refused_and_a_swap_without_a_fix_says_why():
    choices = pb.set_choices([], "u")
    f = fe.template("forex", "long")
    f["stages"] = f["stages"][:4]
    assert fe.apply_action(f, {"op": "add", "set": "demo:entry_long_1h"}, choices, ft.library(), {}) == "Not for Forex: needs volume"
    assert len(f["stages"]) == 4
    f["stages"][0]["set_body"], f["stages"][0]["set_source"] = copy.deepcopy(ft.entry_set("long")), {}
    before = copy.deepcopy(f["stages"])
    err = fe.apply_action(f, {"op": "swap", "stage": 0}, choices, ft.library(), {})
    assert err == "No fix is offered for this stage: pick another Set or remove the stage." and f["stages"] == before


def test_at_the_fewest_stages_the_fix_is_daily_not_remove():
    choices = pb.set_choices([], "u")
    f = fe.template("crypto", "long")
    f["market"] = "equity"
    keep = [0] + [k for k, s in enumerate(f["stages"]) if s["timeframe"] == "12h"] + [len(f["stages"]) - 1]
    f["stages"] = [f["stages"][k] for k in keep]
    assert len(f["stages"]) == fe.MIN_STAGES
    st = fe.board_data(f, choices, ft.library(), {}, False, "s")["stages"][1]
    assert st["misfit"] and st["swap"] == "Check it daily"


def test_back_to_crypto_restores_the_volume_entry():
    choices = pb.set_choices([], "u")
    f = fe.template("crypto", "long")
    fe.apply_action(f, {"op": "market", "market": "forex"}, choices, ft.library(), {})
    fe.apply_action(f, {"op": "swap", "stage": len(f["stages"]) - 1}, choices, ft.library(), {})
    fe.apply_action(f, {"op": "market", "market": "crypto"}, choices, ft.library(), {})
    assert f["stages"][-1]["set_source"]["provided"] == "demo:entry_long_1h"


def test_label_rename_only_for_12_hour_names():
    choices = pb.set_choices([], "u")
    f = fe.template("crypto", "long")
    f["market"] = "equity"
    f["stages"][0]["set_body"], f["stages"][0]["set_source"] = ft.money_flow_set("long"), {}
    i = next(k for k, s in enumerate(f["stages"]) if s["timeframe"] == "12h")
    f["stages"][i]["label"] = "EMA 12 cross"
    fe.apply_action(f, {"op": "swap", "stage": i}, choices, ft.library(), {})
    assert f["stages"][i]["label"] == "EMA 12 cross" and f["stages"][i]["timeframe"] == "1D"


def test_other_reasons_and_groups_and_read_only():
    stock_only = {"standalone": [{"ref": {"id": "insights.squeeze"}}]}
    cf_only = {"standalone": [], "groups": [{"snapshot": {"members": [{"ref": {"id": "drivers.rate_gap"}}]}}]}
    assert mf.misfit(stock_only, "crypto") == "Equities only" and mf.misfit(stock_only, "equity") is None
    assert mf.misfit(cf_only, "equity") == "Commodities and Forex only" and mf.misfit(cf_only, "forex") is None
    assert mf.misfit({"standalone": [{"ref": {"id": "flows.btc_etf"}}]}, "equity") == "Crypto only"
    f = fe.template("crypto", "long")
    f["market"] = "forex"
    board = fe.board_data(f, {}, ft.library(), {}, False, "s", readonly=True)
    assert all(s["misfit"] is None for s in board["stages"])


def test_stocks_divergence_and_12_hour_timeframe():
    choices = pb.set_choices([], "u")
    # 18 Dec 2026: the merged WaveTrend Group skips its 12-hour member for shares (F7), so the Set still fits
    assert mf.misfit(ft.turn_shape_set("long", "4h", "crypto"), "equity") is None
    assert mf.misfit(ft.turn_shape_set("long", "4h", "equity"), "equity") is None
    f = fe.template("equity", "long")
    assert fe.apply_action(f, {"op": "tf", "stage": 1, "tf": "12h"}, choices, ft.library(), {}) == "Equities: no 12-hour candles"
    tfs = {t_[0]: t_[2:] for t_ in fe.board_data(f, choices, ft.library(), {}, False, "s")["timeframes"]}
    assert tfs["12h"] and not tfs["1D"]


def test_forex_short_keeps_the_no_volume_entry():
    f = fe.template("forex", "long")
    assert f["stages"][-1]["set_source"]["provided"] == "demo:entry_long_1h_novol"
    fe.follow_all({**f, "direction": "short"}, ft.library())
    assert f["stages"][-1]["set_source"]["provided"] == "demo:entry_short_1h_novol"


def test_other_funnels_sets_are_greyed_on_forex():
    choices = pb.set_choices([], "u")
    f = fe.template("forex", "long")
    sets = {s["key"]: s for s in fe.board_data(f, choices, ft.library(), {}, False, "s")["library"]["sets"]}
    assert sets["demo:flow_in_1d"]["misfit"] == mf.trend_only_words()
    assert sets.get("demo:ema_up_1d", {}).get("misfit") is None
    g = fe.template("equity", "long")
    eq = {s["key"]: s for s in fe.board_data(g, choices, ft.library(), {}, False, "s")["library"]["sets"]}
    assert eq["demo:flow_in_1d"]["misfit"] is None
