"""The NONE box in Sets (10 Dec 2026): "…but NONE of these". One line holding makes the answer No; a line that
can't be read makes it Unknown, never Yes; it saves as NOT(ANY(...)) and reads back as a NONE box, never as an
"is not" line."""
from __future__ import annotations

import copy

import lattice_sets as ls
import prism
import signal_groups as sg
from tests.test_lattice_stage5 import _ctx, setup_function  # noqa: F401


def _doc(rsi_max: float, rule_extra=None):
    body = prism.labelled_starter("starter:trend")
    item = {"key": "rsi_lead", "label": "RSI", "role": "condition",
            "ref": {"id": "rsi.level", "version": 1, "timeframe": "1D", "params": {}}}
    none = {"not": {"any": [{"member": "rsi_lead", "field": "rsi", "lte": rsi_max}]}}
    rule = {"all": [{"group": "lead", "status": {"eq": "complete"}}, none]} if rule_extra else none
    return {"schema": "angstrom.set/1", "name": "No dips", "lineage_version": 3, "score": None,
            "groups": [{"key": "lead", "snapshot": body}], "standalone": [item], "market_context": [],
            "decision": {"version": 1, "rule": rule}}


def test_a_none_line_that_holds_makes_the_answer_no_and_one_that_doesnt_lets_it_through():
    ctx = _ctx("crypto", "bitcoin", 1)
    assert sg.validate_set(_doc(100)) == []
    assert sg.evaluate_set(_doc(100), ctx)["decision"]["answer"] == "no"      # RSI is always <= 100: the line holds
    assert sg.evaluate_set(_doc(0), _ctx("crypto", "bitcoin", 1))["decision"]["answer"] == "yes"   # RSI 0 or below never happens


def test_the_editor_saves_a_none_box_and_reads_it_back():
    model = {"name": "No dips", "purpose": "", "groups": [], "standalone": [
        {"key": "rsi_lead", "id": "rsi.level", "version": 1, "timeframe": "1D", "role": "condition"}],
        "lines": [{"none": [{"target": "member", "member": "rsi_lead", "field": "rsi", "op": "lte", "value": "30"}]}]}
    doc = ls.to_document(copy.deepcopy(model), {})
    assert doc["decision"]["rule"] == {"not": {"any": [doc["decision"]["rule"]["not"]["any"][0]]}}
    back, err = ls.from_document(doc, {})
    assert err is None and "none" in back["lines"][0] and len(back["lines"][0]["none"]) == 1
    assert "none of (" in ls.describe(model, {})
    # an "is not" line stays a plain line
    plain = {"not": {"group": "g", "outcome": {"eq": "bullish"}}}
    assert ls._line(plain)["op"] == "is_not"
