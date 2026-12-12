"""Signal pictures are linked by permanent signal ID, never by place in the list (13 Dec 2026).

On 10 Dec a signal was added to the families list and, because pictures were handed out by position, Analysts,
Insiders and After earnings each showed the wrong picture. These checks fail the build if that can happen again.
"""

import collections

import canvas_tiles as ct
import signal_families as sf
import signal_library  # noqa: F401  (registers every signal)
from signal_library.core import REGISTRY
import build_tiles as bt


def _entries():
    return [(key, name, ids) for key, _t, _q, sigs in sf.FAMILIES for name, _w, ids in sigs]


def test_every_families_signal_has_exactly_one_picture_id():
    for key, name, ids in _entries():
        mapped = [i for i in ids if i in ct.SIGNAL_PICTURE]
        assert len(mapped) == 1, f"{name}: picture IDs {mapped} (needs exactly one in canvas_tiles.SIGNAL_PICTURE)"


def test_no_two_signals_share_a_picture_and_every_picture_exists():
    counts = collections.Counter(ct.SIGNAL_PICTURE.values())
    assert not [p for p, n in counts.items() if n > 1], counts
    for pic in ct.SIGNAL_PICTURE.values():
        assert pic in bt.TILES, f"no drawing called {pic} in tools/build_tiles.py"
    codes = [p.split("-", 1)[0] for p in ct.SIGNAL_PICTURE.values()]
    assert len(set(codes)) == len(codes)


def test_every_picture_id_is_a_real_signal_in_the_families_list():
    known = {d.id for d in REGISTRY.latest()}
    listed = {i for _k, _n, ids in _entries() for i in ids}
    for sid in ct.SIGNAL_PICTURE:
        assert sid in known, f"{sid} is not a library signal"
        assert sid in listed, f"{sid} is not in signal_families.FAMILIES"


def test_every_variant_gets_its_signals_picture_and_family():
    for key, name, ids in _entries():
        pic = next(ct.SIGNAL_PICTURE[i] for i in ids if i in ct.SIGNAL_PICTURE).split("-", 1)[0]
        for i in ids:
            assert ct.tile_of(i) == pic, (name, i)
            assert ct.family_of(i) == key, (name, i)
        assert pic in ct.bodies()


def test_the_company_pictures_are_their_own():
    assert ct.tile_of("insights.analyst_momentum") == "19"        # 19-analysts
    assert ct.tile_of("insights.insider_buying") == "20"          # 20-insiders
    assert ct.tile_of("insights.earnings_drift") == "21"          # 21-after-earnings
    assert ct.tile_of("drivers.positioning") == "27"              # 27-commodity-drivers


def test_renaming_or_reordering_cannot_move_a_picture(monkeypatch):
    families = list(sf.FAMILIES)
    shuffled = tuple(reversed([(k, t, q, list(reversed(s))) for k, t, q, s in families]))
    before = {i: ct.tile_of(i) for _k, _n, ids in _entries() for i in ids}
    monkeypatch.setattr(sf, "FAMILIES", shuffled)
    ct._by_signal.cache_clear()
    try:
        after = {i: ct.tile_of(i) for _k, _t, _q, sigs in shuffled for _n, _w, ids in sigs for i in ids}
    finally:
        monkeypatch.undo()
        ct._by_signal.cache_clear()
    assert before == after


def test_the_signal_list_cards_use_the_same_pictures():
    catalogue = [{"id": d.id, "name": d.name, "category": d.category} for d in REGISTRY.latest()]
    for fam in sf.build(catalogue, "pro", "grey"):
        for sig in fam["signals"]:
            assert sig["tile"] == ct.tile_of(sig["variants"][0]["id"]), sig["name"]
            assert sig["tile"] in ct.bodies(), sig["name"]
    names = {s["name"]: s["tile"] for f in sf.build(catalogue, "pro", "grey") for s in f["signals"]}
    assert names["Analysts"] == "19" and names["Insiders"] == "20" and names["After earnings"] == "21"
    assert names["Commodity and currency drivers"] == "27"
