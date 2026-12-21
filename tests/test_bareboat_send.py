"""Bareboat sends (21 Dec 2026; security and QA reviews): the take profit goes on the whole order, the 0.2% take-profit
gap is checked at send, and the Journal note keeps only a known mode."""
import pytest

from service import etoro_demo as lab, trade_ticket
from tests.test_demo_lab import _o, _plan_env


def _try(plan):
    try:
        return lab.send_plan("u", plan, 100.0, "BTC")
    except lab.LabError as e:
        return str(e)


@pytest.mark.parametrize("tp,ok", [(100.2, False), (100.31, True), (100.45, True)])
def test_take_profit_gap_at_send(monkeypatch, tp, ok):        # live ask 100.1: 0.2% past it is 100.30
    _plan_env(monkeypatch)
    assert (_try({"side": "long", "orders": [_o(target=tp)], "whole": True}) != "bad_target") == ok


def test_whole_sends_one_order_thirds_send_two(monkeypatch):
    placed = _plan_env(monkeypatch)
    _try({"side": "long", "orders": [_o(amount=300)], "whole": True})
    assert len(placed) == 1
    placed = _plan_env(monkeypatch)
    _try({"side": "long", "orders": [_o(amount=300)]})
    assert len(placed) == 2


def test_take_profit_below_the_live_price_is_refused(monkeypatch):
    _plan_env(monkeypatch)
    assert _try({"side": "long", "orders": [_o(price=90, stop=80, target=95)], "whole": True}) == "bad_target"


def test_note_mode_kept_only_when_known():
    assert trade_ticket._note({"mode": "bareboat"}) == {"mode": "bareboat"}
    assert trade_ticket._note({"mode": "flotilla"}) == {"mode": "flotilla"}
    assert trade_ticket._note({"mode": "autopilot"}) == {}
    assert trade_ticket._note({"mode": ["bareboat"]}) == {}
