"""spread_sampler.book_costs: half spread and a $1,000 walk through the book (Set test plan, 21 Dec 2026)."""
import pytest

import spread_sampler as ss


def test_book_costs():
    r = ss.book_costs([["99", "100"]], [["101", "5"], ["102", "100"]])
    assert r["half_spread"] == pytest.approx(0.01)
    # buy: 5 units at 101 ($505), then $495 at 102 -> average above 101, cost above the half spread
    assert r["buy_1k"] > r["half_spread"]
    assert r["sell_1k"] == pytest.approx(0.01)


def test_thin_book_and_bad_input():
    assert ss.book_costs([["99", "1"]], [["101", "1"]])["buy_1k"] is None
    assert ss.book_costs([], [["101", "1"]]) is None
    assert ss.book_costs([["101", "1"]], [["100", "1"]]) is None
