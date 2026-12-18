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


def test_switching_market_keeps_the_watchlist_choice():
    f = fe.template("crypto", "long")
    f["pool"] = {"top": 100, "watchlist_only": True}
    fe.apply_action(f, {"op": "market", "market": "equity"}, pb.set_choices([], "u"), ft.library(), {})
    assert f["pool"] == {"watchlist_only": True}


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


# ----------------------------------------------------------------------------------------------- settings model (19 Dec 2026)
# The 11 provided funnels each have their own market; a Set says which markets it can read; no market copies.

LIB = {}


def _choices():
    return pb.set_choices([], "u")


def test_switching_market_marks_the_stages_that_cannot_work():
    f = fe.template("crypto", "long", "crypto-trend-follower")
    assert fe.apply_action(f, {"op": "market", "market": "forex"}, _choices(), LIB, {}) is None
    assert f["market"] == "forex" and f["pool"] == {}
    marks = [s["misfit"] for s in fe.board_data(f, _choices(), LIB, {}, False, "s")["stages"]]
    assert marks[0].startswith("No market benchmark") and marks[1] is None and marks[2] == "Equities and crypto only"
    assert any(b.startswith("Fix “") for b in fs.validate(f)[0])


def test_a_set_that_cannot_work_is_refused_and_marked_in_the_list():
    f = fe.template("forex", "long")
    before = copy.deepcopy(f["stages"][0])
    assert fe.apply_action(f, {"op": "set", "stage": 0, "set": "pv:D1"}, _choices(), LIB, {}) == "Not for Forex: needs volume"
    assert f["stages"][0] == before
    sets = {s["key"]: s for s in fe.board_data(f, _choices(), LIB, {}, False, "s")["library"]["sets"]}
    assert sets["pv:D1"]["misfit"] == "Not for Forex: needs volume" and sets["pv:B2"]["misfit"] is None
    assert sets["pv:M1"]["misfit"].startswith("No market benchmark") and sets["pv:E1"]["misfit"] == "Equities only"


def test_every_market_can_use_every_funnel():
    assert mf.markets_open(fe.template("crypto", "long", "crypto-breakout")["stages"]) == mf.MARKETS
    for kind in fe.KINDS:
        if ft.FUNNEL_NOTE[kind].startswith("Held back"):      # commodities: no futures history yet (rolls)
            continue
        f = fe.template("crypto", "long", kind)
        assert not [b for b in fs.validate(f)[0] if b.startswith("Fix “")], kind


def test_unknown_market_is_refused():
    f = fe.template("crypto", "long")
    assert fe.apply_action(f, {"op": "market", "market": "moon"}, _choices(), LIB, {}) == "That market isn't available."


def test_stocks_12_hour_stage_gets_the_daily_fix_or_is_removed():
    f = fe.template("equity", "long", "shares-market-leaders")
    f["stages"][1]["timeframe"] = "12h"
    st = fe.board_data(f, _choices(), LIB, {}, False, "s")["stages"][1]
    assert st["misfit"] == "Equities: no 12-hour candles" and st["swap"] == "Check it daily"
    fe.apply_action(f, {"op": "swap", "stage": 1}, _choices(), LIB, {})
    assert f["stages"][1]["timeframe"] == "1D"
    g = fe.template("equity", "long", "shares-market-leaders")
    g["stages"].insert(2, {**copy.deepcopy(g["stages"][1]), "timeframe": "12h"})
    assert fe.board_data(g, _choices(), LIB, {}, False, "s")["stages"][2]["swap"]          # repeats the daily: remove
    fe.apply_action(g, {"op": "swap", "stage": 2}, _choices(), LIB, {})
    assert len(g["stages"]) == 3


def test_a_chart_the_set_is_not_offered_on_is_marked():
    f = fe.template("crypto", "long", "crypto-pullback")
    f["stages"][1]["timeframe"] = "1W"                      # Trend up isn't offered weekly
    assert "1W" in fe.board_data(f, _choices(), LIB, {}, False, "s")["stages"][1]["misfit"]


def test_add_is_refused_and_a_swap_without_a_fix_says_why():
    f = fe.template("forex", "long")
    assert fe.apply_action(f, {"op": "add", "set": "pv:D1"}, _choices(), LIB, {}) == "Not for Forex: needs volume"
    f["stages"][0]["set_body"], f["stages"][0]["set_source"] = copy.deepcopy(prism_sets()["pv:D1"]), {"provided": "pv:D1"}
    before = copy.deepcopy(f["stages"])
    err = fe.apply_action(f, {"op": "swap", "stage": 0}, _choices(), LIB, {})
    assert err == "No fix is offered for this stage: pick another Set or remove the stage." and f["stages"] == before


def test_a_short_funnel_uses_the_same_sets_with_short_names():
    long_, short = fe.template("forex", "long"), fe.template("forex", "short")
    assert [s["set_body"] for s in long_["stages"]] == [s["set_body"] for s in short["stages"]]
    assert short["stages"][0]["label"] == "Long-term downtrend"


def prism_sets():
    import prism
    return prism.demo_sets()
