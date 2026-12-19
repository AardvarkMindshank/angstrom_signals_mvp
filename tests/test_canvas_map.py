"""Canvas's map strip (Angus, 19 Dec 2026): the map data, the ids Canvas opens, and every Canvas section reporting
what it has open (the strip follows it)."""

from __future__ import annotations

import re
from pathlib import Path

import provided as pv
import signal_map
from service import lattice as lat

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "web" / "src" / "pages" / "lattice"


def test_map_has_every_provided_item_and_sound_links():
    d = signal_map.translated("en")
    ids = {n["id"] for k in ("signals", "groups", "sets", "funnels") for n in d[k]}
    assert {signal_map.map_id(k) for k in pv.groups()} <= ids
    assert {signal_map.map_id(k) for k in pv.sets()} <= ids
    assert len(d["funnels"]) == len(pv.FUNNELS)
    for e in d["edges"]:
        assert e[0] in ids and e[1] in ids, e


def test_map_ids_match_what_canvas_opens():
    import funnel_editor as fe
    d = signal_map.translated("en")
    funnels = {f["id"] for f in d["funnels"]}
    assert {signal_map.map_id(f"new:{k}") for k in fe.KINDS} == funnels      # the Funnels page's provided keys
    js = (ROOT / "web" / "src" / "lib" / "mapfocus.js").read_text()
    for prefix in ("starter:", "pv:", "new:"):                                # the same rules in the browser
        assert f'"{prefix}"' in js
    assert signal_map.map_id("saved:abc") is None
    # every map link is a key the Open menus accept (QA, 19 Dec 2026: Groups are starter:starter:<alias>)
    import lattice_view as lv
    _labels, docs = lv._sources([], "u", None, True)
    for g in d["groups"]:
        key = "starter:starter:" + g["id"][2:]
        assert key in docs and signal_map.map_id(key) == g["id"]
    assert {"pv:" + s["id"][2:] for s in d["sets"]} == set(pv.sets())
    assert 'canvas/groups/starter:starter:' in js and 'canvas/sets/pv:' in js and 'canvas/funnels/new:' in js


def test_translated_names():
    import i18n
    en, fr = signal_map.translated("en"), signal_map.translated("fr")
    with i18n.using("fr"):
        assert [s["name"] for s in fr["sets"]] == [i18n.t(s["name"]) for s in en["sets"]]
    assert {n["id"] for n in fr["sets"]} == {n["id"] for n in en["sets"]}


def test_set_map_up_names_provided_groups_by_id_and_yours_by_name():
    choices = {"saved:a:1": {"owner": "starter", "name": "Trend", "provenance": {"source_config": "starter:trend"}},
               "saved:b:2": {"owner": "yours", "name": "My dip v2", "provenance": {"source_config": "b"}}}
    model = {"groups": [{"key": "t", "source": "saved:a:1"}, {"key": "d", "source": "saved:b:2"}],
             "standalone": [{"key": "r", "id": "rsi.level"}]}
    assert lat.set_map_up(model, choices) == ["g:trend", {"name": "My dip v2"}, "s:rsi.level"]


def test_every_canvas_section_reports_what_it_has_open():
    lattice = (PAGES / "Lattice.jsx").read_text()
    assert "<MapStrip />" in lattice and "<MapButton />" in lattice
    assert re.search(r"function Editor\(.*?reportFocus\(", lattice, re.S), "Groups and Sets editor"
    funnels = (PAGES / "Funnels.jsx").read_text()
    assert funnels.count("reportFocus(") >= 2, "provided funnels and your own"
    assert "reportFocus(" in (PAGES / "Prism.jsx").read_text(), "Radar Scan"
    assert "reportFocus(" in (PAGES / "Soundings.jsx").read_text(), "Soundings"
    # a new Canvas section must report too
    sections = re.findall(r'\["(\w+)", "[\w-]+", \(\) => T\(', lattice)
    assert sections == ["groups", "sets", "radar", "funnels", "soundings"], "new Canvas section: make it call reportFocus"


def test_map_endpoint():
    src = (ROOT / "service" / "app.py").read_text()
    assert '@app.get("/lattice/map")' in src
