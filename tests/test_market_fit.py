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
    assert any("Not for Forex: needs volume" in b for b in blocks)
    fe.apply_action(f, {"op": "swap", "stage": len(f["stages"]) - 1}, choices, ft.library(), {})
    assert f["stages"][-1]["set_source"]["provided"] == "demo:entry_long_1h_novol"
    assert fe.board_data(f, choices, ft.library(), {}, False, "s")["stages"][-1]["misfit"] is None
    assert not [b for b in fs.validate(f)[0] if "needs volume" in b]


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
    i = next(k for k, s in enumerate(f["stages"]) if s["timeframe"] == "12h")
    st = fe.board_data(f, choices, ft.library(), {}, False, "s")["stages"][i]
    assert st["misfit"] == "Stocks: no 12-hour candles" and st["swap"] == "Check it daily"
    fe.apply_action(f, {"op": "swap", "stage": i}, choices, ft.library(), {})
    assert f["stages"][i]["timeframe"] == "1D"
