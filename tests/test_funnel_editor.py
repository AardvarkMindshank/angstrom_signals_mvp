"""🔻 Funnels editor helpers (funnel_editor.py): provenance, upgrades, the change summary and what is saved."""

import copy

import funnel_editor as fe
import prism


def test_provenance_and_upgrade():
    lib = prism.demo_sets()
    f = fe.template("crypto", "long")
    assert fe.provenance(f, lib) == "Your copy of a provided funnel"
    old = copy.deepcopy(f)
    old["stages"][1]["set_body"]["decision"]["rule"]["outcome"]["eq"] = "recovering"    # an older provided version
    assert fe.provenance(old, lib) == "Customised"
    text, body, src = fe.upgrade_for(old["stages"][1], lib, {})
    assert "Upgrade" in text and body == lib[src["provided"]]
    assert fe.upgrade_for(f["stages"][1], lib, {}) is None
    mine = {"c1": {"name": "Mine", "versions": [{"version": 1, "body": {}}, {"version": 3, "body": {"x": 1}}]}}
    stage = {"set_body": {}, "set_source": {"config_id": "c1", "version": 1}}
    text, body, src = fe.upgrade_for(stage, lib, mine)
    assert text == "⬆ Upgrade to version 3" and src == {"config_id": "c1", "version": 3}
    own = {**f, "stages": [{**s, "set_source": {"config_id": "c1", "version": 1}} for s in f["stages"]]}
    own["stages"][0]["set_body"] = {"changed": True}
    assert fe.provenance(own, lib) == "My funnel"


def test_change_summary_says_when_places_reset():
    f = fe.template("crypto", "short")
    f["id"] = "x"
    renamed = {**copy.deepcopy(f), "name": "Shorts"}
    what, reset = fe.changes(f, renamed)
    assert what == ["Names changed."] and not reset
    moved = copy.deepcopy(f)
    moved["stages"][0], moved["stages"][1] = moved["stages"][1], moved["stages"][0]
    assert fe.changes(f, moved)[1]
    pooled = {**copy.deepcopy(f), "pool": {"top": 100}}
    assert fe.changes(f, pooled) == (["The pool changed."], True)
    assert fe.changes(None, f)[1] is False


def test_save_arguments():
    f = fe.template("crypto", "long")
    # always all nine arguments (12 Dec 2026), so the database can only reach the current funnel_save
    assert fe.save_args(f)["p_market"] == "crypto" and fe.save_args(f)["p_pool"] == {}
    assert len(fe.save_args(f)) == 9
    assert fe.save_args(fe.template("forex", "long"))["p_market"] == "forex"
    eq = fe.template("equity", "short")
    assert fe.save_args(eq)["p_market"] == "equity"
    assert fe.save_args({**f, "pool": {"top": 50}})["p_pool"] == {"top": 50}


def _editor_app():
    """Lattice → 🔻 Funnels with one saved crypto funnel and no real database."""
    import streamlit as st

    import funnel_editor
    import lattice_panel

    saved = {**funnel_editor.template("crypto", "short"), "id": "f1", "owner_id": "test", "stages_version": 1}

    class Q:
        def __init__(self, rows):
            self.rows = rows

        def __getattr__(self, name):
            return lambda *a, **k: self

        @property
        def data(self):
            return self.rows

    class Db:
        def table(self, name):
            return Q([saved] if name == "funnels" else [])

        def rpc(self, *a, **k):
            return Q("f2")

    st.session_state.setdefault("lattice_open", True)
    st.session_state.setdefault("lattice_section", "funnels")
    lattice_panel.render(st, Db(), [("crypto", "bitcoin", "Bitcoin")], "test")


def test_funnels_tab_runs_inside_streamlit():
    import pytest

    testing = pytest.importorskip("streamlit.testing.v1")
    app = testing.AppTest.from_function(_editor_app, default_timeout=120)
    app.run()
    assert not app.exception
    labels = [b.label for b in app.button]
    assert "Save and activate" in labels and "Duplicate" in labels
    save = next(b for b in app.button if b.label == "Save and activate")
    assert save.disabled                                       # nothing changed yet
    app.text_input(key="fe_name_f1").set_value("Shorts").run()
    assert not app.exception
    assert not next(b for b in app.button if b.label == "Save and activate").disabled
    app.selectbox(key="funnel_edit").set_value("new:crypto-trend-follower").run()      # a provided funnel
    app.radio(key="fe_prov_dir").set_value("short").run()                              # its own market; direction only
    labels = [b.label for b in app.button]
    assert not app.exception and "Make my own copy" in labels and "Delete" not in labels


def test_stages_keep_their_sets_when_the_direction_changes():
    """19 Dec 2026 (settings model): direction is a setting of the Set; a stage keeps its Set, and settles short."""
    import funnel_runner
    lib = prism.demo_sets()
    f = fe.template("crypto", "long", "crypto-pullback")
    before = copy.deepcopy(f["stages"])
    f["direction"] = "short"
    fe.follow_all(f, lib)
    assert f["stages"] == before
    assert funnel_runner.stage_doc(f, f["stages"][1])["decision"]["rule"] == {"group": "pb",
                                                                              "outcome": {"eq": "pop_down"}}


def test_stage_questions():
    stages = [{"timeframe": "1D"}, {"timeframe": "1D"}, {"timeframe": "12h"}, {"timeframe": "1h"}]
    qs = [fe.stage_question(i, stages) for i in range(4)]
    assert qs[0] == ("Is the big picture right?", "Watchlist")
    assert qs[1][0] == "What else must be true on this chart?"
    assert qs[2] == ("Does it still hold on the 12-hour chart?", "Shortlist")
    assert qs[3] == ("Is there an entry now?", "Candidate")


def test_first_funnels_legacy_keys_name_the_library_sets():
    assert fe.provided_key({"provided": "funnel:trend:12h:short"}) == "demo:ema_down_12h"
    assert fe.provided_key({"provided": "funnel:entry:long"}) == "demo:entry_long_1h"
    lib = prism.legacy_sets()
    old = fe.template("crypto", "long")
    old["stages"][0]["set_source"] = {"provided": "funnel:trend:1D:long"}
    old["stages"][0]["set_body"] = lib["demo:ema_up_1d"]
    assert fe.upgrade_for(old["stages"][0], lib, {}) is None                  # the same Set as today: nothing to do
    choices = fe._set_choices(lib, {})
    assert fe._choice_of(old["stages"][0], choices) == "provided:demo:ema_up_1d"   # found in the list


def _board():
    lib = prism.demo_sets()
    saved = [{"id": "c1", "kind": "set", "name": "Mine", "owner_id": "u1",
              "versions": [{"version": 2, "body": lib["pv:B2"]}]}]
    return lib, fe.board_choices(saved, "u1")


def test_stages_board_drop_add_move_remove_and_settings():
    lib, choices = _board()
    f = fe.template("equity", "long")      # 4 stages: room to add one
    n = len(f["stages"])
    assert fe.apply_action(f, {"op": "set", "stage": 0, "set": "saved:c1:2"}, choices, lib, {}) is None
    assert f["stages"][0]["set_source"] == {"config_id": "c1", "version": 2}
    assert fe.apply_action(f, {"op": "set", "stage": 1, "set": "pv:B2"}, choices, lib, {}) is None
    assert f["stages"][1]["set_source"] == {"provided": "pv:B2"} and f["stages"][1]["set_body"] is not lib["pv:B2"]
    assert fe.apply_action(f, {"op": "add", "set": "pv:B2"}, choices, lib, {}) is None
    assert len(f["stages"]) == n + 1 and f["stages"][-1]["timeframe"] == f["stages"][-2]["timeframe"] == "1D"
    while len(f["stages"]) < fe.MAX_STAGES:
        fe.apply_action(f, {"op": "add", "set": "pv:B2"}, choices, lib, {})
    assert "at most" in fe.apply_action(f, {"op": "add", "set": "pv:B2"}, choices, lib, {})
    first = f["stages"][0]
    fe.apply_action(f, {"op": "move", "stage": 0, "dir": 1}, choices, lib, {})
    assert f["stages"][1] is first
    # dragged by its ⠿ handle: to any place, and a place outside the list changes nothing
    order = list(f["stages"])
    assert fe.apply_action(f, {"op": "moveto", "stage": 1, "to": 3}, choices, lib, {}) is None
    assert f["stages"][3] is first and f["stages"][1] is order[2] and len(f["stages"]) == len(order)
    fe.apply_action(f, {"op": "moveto", "stage": 3, "to": 99}, choices, lib, {})
    assert f["stages"][3] is first
    fe.apply_action(f, {"op": "moveto", "stage": 3, "to": 1}, choices, lib, {})
    assert f["stages"] == order
    fe.apply_action(f, {"op": "tf", "stage": 1, "tf": "4h"}, choices, lib, {})
    fe.apply_action(f, {"op": "label", "stage": 1, "label": "  Mine first " + "x" * 50}, choices, lib, {})
    assert f["stages"][1]["timeframe"] == "4h" and f["stages"][1]["label"].startswith("Mine first") \
        and len(f["stages"][1]["label"]) == 40
    assert fe.apply_action(f, {"op": "tf", "stage": 1, "tf": "2h"}, choices, lib, {})
    while len(f["stages"]) > fe.MIN_STAGES:
        assert fe.apply_action(f, {"op": "remove", "stage": 0}, choices, lib, {}) is None
    assert "at least" in fe.apply_action(f, {"op": "remove", "stage": 0}, choices, lib, {})
    assert "no longer" in fe.apply_action(f, {"op": "set", "stage": 9, "set": "pv:B2"}, choices, lib, {})
    assert "no longer" in fe.apply_action(f, {"op": "set", "stage": 0, "set": "gone"}, choices, lib, {})


def test_stages_board_upgrade_and_data():
    lib, choices = _board()
    old = fe.template("crypto", "long")
    old["stages"][1]["set_body"]["decision"]["rule"]["outcome"]["eq"] = "recovering"
    data = fe.board_data(old, choices, lib, {}, True, "f1")
    assert data["stages"][1]["upgrade"] and not data["stages"][0]["upgrade"]
    assert {s["key"] for s in data["library"]["sets"]} >= {"pv:B2", "saved:c1:2"}
    assert data["timeframes"][0] == ["15m", "15m"] and data["max_stages"] == fe.MAX_STAGES
    fe.apply_action(old, {"op": "upgrade", "stage": 1}, choices, lib, {})
    assert fe.upgrade_for(old["stages"][1], lib, {}) is None


def test_the_pool_sits_in_the_board_and_a_provided_funnel_is_read_only():
    lib, choices = _board()
    f = fe.template("crypto", "long")
    data = fe.board_data(f, choices, lib, {}, True, "f1")
    pool = data["pool"]
    assert not data["readonly"] and pool["top"] == 0 and [0, "All eligible"] in pool["sizes"]
    assert fe.apply_action(f, {"op": "pool", "top": 100, "min_volume": 1_000_000, "watchlist_only": False},
                           choices, lib, {}) is None
    assert f["pool"] == {"top": 100, "min_volume": 1_000_000}
    assert fe.apply_action(f, {"op": "pool", "top": 7}, choices, lib, {}) and f["pool"]["top"] == 100
    fe.apply_action(f, {"op": "pool", "top": 0, "min_volume": 0, "watchlist_only": True}, choices, lib, {})
    assert f["pool"] == {"watchlist_only": True}
    ro = fe.board_data(fe.template("equity", "short"), {}, {}, {}, False, "p", readonly=True)
    assert ro["readonly"] and ro["library"]["sets"] == [] and "S&P 500" in ro["pool"]["summary"]
    assert all(s["upgrade"] is None for s in ro["stages"])
