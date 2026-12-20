"""Every provided Set is built only from parts a user can find and copy (provided Groups, listed signals), so each
opens in the Set editor and saves back as the same check."""

import copy

import prism
import provided_groups_sql
import lattice_sets as ls
import signal_groups as sg
import table_columns


def _saved_like_the_database():
    """The provided Groups as the database lists them after sql/2026-11-15_provided_groups.sql."""
    out = []
    for n, (alias, (name, body)) in enumerate(prism.provided_groups().items()):
        out.append({"id": f"00000000-0000-0000-0000-00000000000{n}", "kind": "group", "name": name, "owner_id": None,
                    "starter_alias": alias, "current_version": 2,
                    "versions": [{"version": 1, "body": sg.starter(alias) if alias in sg.STARTERS else body},
                                 {"version": 2, "body": copy.deepcopy(body)}]})
    return out


def test_every_provided_set_opens_in_the_editor_and_saves_as_the_same_check():
    choices = ls.group_choices(_saved_like_the_database(), "me")
    for key, doc in table_columns.provided_sets().items():
        model, why = ls.from_document(copy.deepcopy(doc), choices)
        assert why is None, f"{key}: {why}"
        again = ls.to_document(model, choices)
        assert sg.validate_stored_set(again) == [], key
        assert again["decision"] == doc["decision"], key
        for a, b in zip(again["groups"], doc["groups"]):
            assert sg.content_sha256(a["snapshot"]) == sg.content_sha256(b["snapshot"]), key
            assert a.get("subject") == b.get("subject"), key
        assert [(m["ref"], m.get("subject")) for m in again["standalone"]] == \
               [(m["ref"], m.get("subject")) for m in doc["standalone"]], key


def test_the_sql_file_is_up_to_date():
    assert provided_groups_sql.OUT.read_text(encoding="utf-8") == provided_groups_sql.text(), \
        "run python provided_groups_sql.py"


def test_provided_groups_show_once_without_versions():
    choices = ls.group_choices(_saved_like_the_database(), "me")
    names = [g["name"] for g in ls.state_for_screen(ls.empty_model(), choices)["groups"]]
    # 19 Dec 2026 (settings model): the 18 Groups, chart and direction as settings
    assert names == ["Trend", "Long-term trend (10-month)", "Stretch", "Flow", "Recent structure break",
                     "Recent RSI divergence", "WaveTrend divergence", "Short-term pullback (RSI 2)",
                     "Volatility state", "New highs and lows", "Relative strength", "Earnings risk", "Event risk",
                     "Crypto flush", "Session VWAP position", "Opening range breakout", "Gap and prior day",
                     "Trending or ranging (ADX)"]


def test_open_menu_and_about_for_every_provided_group():
    """18 Dec 2026 (approved Groups page): every provided Group is in the Open menu with its question and markets,
    and opens with About this Group. The Sets that use it are found although the menu shows a shorter name."""
    import service.lattice as L
    L_plan, L_saved = L._plan, L._saved
    L._plan, L._saved = (lambda db, uid: (None, None, {})), (lambda db: [])
    try:
        items = L.group_sources(None, "u", "en")["items"]
        assert items[0]["section"] == "new"
        provided = [i for i in items if i["section"] == "provided"]
        assert len(provided) == 18 and all(len(i["fit"]) == 4 for i in provided)
        abouts = {i["key"]: L.group_open(None, "u", i["key"], "en")["about"] for i in provided}
    finally:
        L._plan, L._saved = L_plan, L_saved
    names = lambda k: {n for n, _key in abouts[k]["feeds"]}          # noqa: E731  [name, Set key] pairs
    assert "Trend up" in names("starter:starter:trend")
    assert all(key.startswith("pv:") for _n, key in abouts["starter:starter:trend"]["feeds"])
    assert abouts["starter:starter:trend"]["style"] == "Swing"
    assert {"Fresh breakout", "Breakout after a squeeze"} <= names("starter:starter:highs-lows")
    assert abouts["starter:starter:long-term-trend"]["rules"][0].startswith("Uptrend")
    assert abouts["starter:starter:opening-range"]["rules"][0].startswith("No opening range")


def test_set_about_links_its_groups():
    """About this Set's Made from (20 Dec 2026): each provided Group carries the key that opens it in Canvas."""
    import sys
    sys.path.insert(0, "service")
    import lattice as L
    import table_columns
    import lattice_view as lv

    opens = {f"starter:{alias}" for alias, _n, _d in lv.provided_groups()}
    linked = 0
    for key in table_columns.provided_sets():
        made = L.set_about(key)["made_from"]
        assert all(isinstance(n, str) and n for n, _k in made)
        for _n, k in made:
            assert k is None or k in opens
            linked += k is not None
    assert linked > 0
