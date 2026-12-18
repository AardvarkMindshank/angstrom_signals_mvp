import funnel_editor as fe
import funnel_spec as fs
import funnel_templates as ft
import signal_groups as sg


def test_every_fast_set_is_valid_and_mirrors():
    lib = ft.fast_library()
    assert len(lib) == 4 * 3 * 2
    for key, doc in lib.items():
        assert sg.validate_set(doc) == [], key
        assert key in ft.library()                       # offered with the other provided Sets
        assert ft.explanations()[key][0].endswith("a stage of a fast funnel.")


def test_fast_funnels_check_every_15_minutes_on_the_top_100():
    for kind in ft.FAST_KINDS:
        for d in ("long", "short"):
            f = fe.template("crypto", d, kind)
            blocks, _warns = fs.validate(f)
            assert not blocks, (kind, d, blocks)
            assert [s["timeframe"] for s in f["stages"]][-1] == "15m"
            assert f["pool"] == {"top": 100}
            assert ft.kind_of(f["stages"]) == kind
            assert "1D" not in {m["ref"]["timeframe"] for s in f["stages"] for m in s["set_body"]["standalone"]}


def test_the_flush_funnel_is_crypto_only():
    assert fe.template("equity", "long", "flush")["market"] == "crypto"
    assert fe.template("equity", "long", "breakout")["market"] == "equity"


def test_the_recency_groups_are_provided_groups():
    import prism

    bodies = {sg.content_sha256(b) for _n, b in prism.legacy_groups().values()}     # the fast Sets retire with these
    for doc in ft.fast_library().values():
        for g in doc.get("groups") or []:
            assert sg.content_sha256(g["snapshot"]) in bodies
