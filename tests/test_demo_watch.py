"""🎫 Trade notifications for the eToro demo (service/demo_watch.py): what changed between two looks."""
from service import demo_watch as dw


def _snap(orders=None, positions=None):
    return {"orders": orders or {}, "positions": positions or {}}


def test_a_filled_order_a_gone_order_and_closes_are_told_apart():
    before = _snap(
        orders={"1": {"inst": 100000, "buy": True, "price": 46000, "amount": 300},
                "2": {"inst": 100000, "buy": True, "price": 45000, "amount": 300},
                "3": {"inst": 100000, "buy": True, "price": 44000, "amount": 300}},
        positions={"10": {"inst": 100000, "buy": True, "open": 47000, "stop": 42000, "target": 52000},
                   "11": {"inst": 100000, "buy": True, "open": 47000, "stop": 42000, "target": 52000},
                   "12": {"inst": 1001, "buy": True, "open": 100, "stop": 90, "target": None}})
    now = _snap(orders={}, positions={"20": {"inst": 100000, "buy": True, "open": 45990, "order": "1"}})
    closed = {"10": {"closeRate": 41990}, "11": {"closeRate": 52010, "netProfit": 31.5}, "12": {"closeRate": 104}}
    ev = dw.changes(before, now, closed, cancelled={"3"})
    kinds = sorted(e["kind"] for e in ev)
    assert kinds == ["closed", "fill", "gone", "stop", "target"]          # order 3 was cancelled from MarketNavi: no news
    fill = next(e for e in ev if e["kind"] == "fill")
    assert fill["price"] == 45990
    target = next(e for e in ev if e["kind"] == "target")
    _, text = dw.message(target, "BTC")
    assert "take profit 1" in text and "+$31.50" in text


def test_nothing_changed_means_no_news():
    s = _snap(orders={"1": {"inst": 1, "buy": True}}, positions={"9": {"inst": 1, "buy": True, "open": 5}})
    assert dw.changes(s, s, {}, set()) == []
