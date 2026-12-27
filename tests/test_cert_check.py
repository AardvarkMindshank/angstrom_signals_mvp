"""--check ignores the informational slice_reason text but compares everything else (point_in_time.md §13)."""

import copy

import replay_certify as rc


def _record():
    return {"suite_version": 2, "code_sha256": "abc", "generated_by": {"run_id": 1},
            "signals": {"bollinger.position@1": {"15m": {"algorithm": "certified", "slice_equivalent": False,
                                                         "slice_reason": "x: .value.lower: differs by 1.0e-06"}}}}


def test_reason_text_and_run_details_are_not_compared():
    a, b = _record(), _record()
    b["signals"]["bollinger.position@1"]["15m"]["slice_reason"] = "x: .value.standard_score: differs by 3.2e-09"
    b["generated_by"] = {"run_id": 2}
    assert rc._compared(a) == rc._compared(b)


def test_equivalence_and_certification_are_still_compared():
    for field, value in (("slice_equivalent", True), ("algorithm", "not_certified")):
        b = _record()
        b["signals"]["bollinger.position@1"]["15m"][field] = value
        assert rc._compared(_record()) != rc._compared(b)
    b = copy.deepcopy(_record())
    b["code_sha256"] = "other"
    assert rc._compared(_record()) != rc._compared(b)


def test_a_run_without_data_the_record_used_is_refused_before_the_work(tmp_path, monkeypatch, capsys):
    """W13: the record of 24 Dec 2026 silently lost the hourly coin prices."""
    import argparse
    import json
    from types import SimpleNamespace

    from signal_library import certify as cf

    record = tmp_path / "certification.json"
    record.write_text(json.dumps({"datasets": [{"name": "made-up"}, {"name": "hourly"}], "signals": {}}))
    monkeypatch.setattr(rc, "RECORD", record)
    monkeypatch.setattr(rc, "datasets", lambda *a: [SimpleNamespace(name="made-up", description="")])
    monkeypatch.setattr(cf, "run_suite", lambda *a, **k: (_ for _ in ()).throw(AssertionError("ran")))
    for flags in ({"write": True, "check": False}, {"write": False, "check": True}):
        args = argparse.Namespace(prices=None, days=1, cutoffs=1, out=str(tmp_path), **flags)
        assert rc.certify(args) == 1
        assert "hourly" in capsys.readouterr().out


def test_a_failed_check_says_what_differs():
    old = {"datasets": [{"name": "a"}], "signals": {"s@1": {"1h": {"algorithm": "certified", "cutoffs": 5}}}}
    new = {"datasets": [{"name": "a"}, {"name": "b"}],
           "signals": {"s@1": {"1h": {"algorithm": "certified", "cutoffs": 9}}, "t@1": {"1D": {"algorithm": "certified"}}}}
    said = "\n".join(rc._differences(old, new))
    assert "not in the committed record: b" in said and "s@1 1h" in said and "cutoffs" in said and "t@1 1D: None" in said


def test_a_signal_that_stops_being_certified_fails_the_run():
    """28 Dec 2026: breakouts came back "not certified" in a new record, the run was green, and the app refused them."""
    yes, no = {"algorithm": "certified"}, {"algorithm": "not_certified"}
    before = {"signals": {"breakout.channel@1": {"1D": yes, "4h": yes}, "momentum.twelve_month@1": {"1D": yes}, "old.one@1": {"1D": yes}, "x.y@1": {"1D": no}}}
    after = {"signals": {"breakout.channel@1": {"1D": no, "4h": yes}, "momentum.twelve_month@2": {"1D": yes}, "x.y@1": {"1D": no}}}
    assert rc._lost(before, after) == ["breakout.channel@1 1D"]
    assert rc._lost(before, before) == [] and rc._lost({}, after) == []


def test_the_committed_record_certifies_every_daily_breakout():
    import json

    signals = json.loads(rc.RECORD.read_text())["signals"]
    assert {tf: e["algorithm"] for tf, e in signals["breakout.channel@1"].items() if tf in ("1D", "1W")} == {"1D": "certified", "1W": "certified"}
