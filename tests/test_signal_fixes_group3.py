"""Signal fixes, group 3 (13 Dec 2026): misleading names and wording. The renames, the crowding answer turned round so
+100 = longs crowded, and George still reading crowded longs as against a long idea."""

import signal_library as sl


def _d(sid):
    return sl.REGISTRY.get(sid, 1)


def test_the_new_names():
    assert _d("flow.money").name == "Candle pressure (Sonar)"
    assert _d("flow.money").category == "momentum"
    assert "no volume" in _d("flow.money").limitations
    assert _d("regime.state").name == "Regime (ADX)"
    assert _d("insights.squeeze").name == "Short interest"
    assert "firmly" not in _d("trend.direction").interpretation


def test_crowding_reads_plus_as_longs_crowded():
    assert _d("insights.crowding").polarity.startswith("positive = longs crowded")


def test_george_counts_crowded_longs_against_a_long():
    import george
    crowd = [c for c in george.CONTEXT["crypto"] if c[0] == "insights.crowding"]
    assert crowd and crowd[0][3] == -1


def test_candle_pressure_is_not_a_volume_signal():
    import signal_coverage
    assert not any(w in "flow.money" for w in signal_coverage.VOLUME_WORDS) and _d("flow.money").category != "volume"


def _crowding(rows, now):
    from signal_library import signals_insights as si
    from signal_library.core import SignalRef
    si.LOADER = lambda key: {"rows": rows}
    sl.engine.clear_cache()
    try:
        ctx = sl.DataContext("crypto", "bitcoin", candle_loader=lambda *a: {"error": "none"}, now=now)
        return list(sl.evaluate([SignalRef.make(_d("insights.crowding"), "1D")], ctx).values())[0]
    finally:
        si.LOADER = si.default_loader


def test_every_crowding_value_is_turned_round():
    rows = [{"day": "2026-12-01", "crowding": -20, "updated_at": "2026-12-01T10:00:00+00:00"},
            {"day": "2026-12-08", "crowding": -64, "updated_at": "2026-12-08T10:00:00+00:00"}]   # stored: − = longs crowded
    v = _crowding(rows, "2026-12-08T12:00:00Z").value
    assert v["score"] == 64 and v["standard_score"] == 0.64 and v["change_7d"] == 44
    assert [p["score"] for p in v["recent"]] == [20, 64]


def test_a_zero_reading_is_not_minus_zero():
    rows = [{"day": "2026-12-08", "crowding": 0, "updated_at": "2026-12-08T10:00:00+00:00"}]
    assert str(_crowding(rows, "2026-12-08T12:00:00Z").value["score"]) == "0.0"


def test_george_lean_is_unchanged_by_the_flip():
    import george
    assert george.lean(64, -1, "long") == "against"      # longs crowded (+64 now) is against a long idea
    assert george.lean(64, -1, "short") == "with"
    assert george.lean(-64, -1, "long") == "with"        # shorts crowded is with a long idea
