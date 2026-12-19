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


def test_the_recency_groups_are_provided_groups():
    import prism

    bodies = {sg.content_sha256(b) for _n, b in prism.legacy_groups().values()}     # the fast Sets retire with these
    for doc in ft.fast_library().values():
        for g in doc.get("groups") or []:
            assert sg.content_sha256(g["snapshot"]) in bodies
