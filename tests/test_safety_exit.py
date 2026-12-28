"""🛟 The swing trade's safety exit (agreed with Angus, 19 and 29 Dec 2026; docs/design/whole_trade.md)."""
import random

import pytest

import ladder_helper as L


def _rows(*prices):
    return [{"price": p, "share": 1 / len(prices)} for p in prices]


def test_two_daily_moves_from_the_average_entry():
    rows = _rows(503.86, 502.16, 500.46)
    assert L.safety_exit(rows, 7.58) == pytest.approx(487.00, abs=0.01)
    assert L.safety_exit(_rows(506.14, 507.84, 509.54), 7.58, "short") == pytest.approx(523.00, abs=0.01)


def test_the_swing_point_counts_only_between_one_and_a_half_and_two_moves():
    rows = _rows(100)
    assert L.safety_exit(rows, 10, "long", 85) == 82.5             # 1.75 moves away: just past the swing low
    assert L.safety_exit(rows, 10, "long", 90) == 80               # 1.25 away: too near, so 2 moves
    assert L.safety_exit(rows, 10, "long", 70) == 80               # 3.25 away: too far, so 2 moves
    assert L.safety_exit(rows, 10, "short", 115) == 117.5


def test_never_nearer_and_always_half_a_move_past_every_order():
    r = random.Random(7)
    for _ in range(3000):
        side, atr = r.choice(["long", "short"]), r.uniform(0.5, 8)
        sign = 1 if side == "long" else -1
        rows = _rows(*[100 - sign * r.uniform(0, 3) * atr for _ in range(r.randint(1, 5))])
        avg = 1 / sum(x["share"] / x["price"] for x in rows)
        stop = L.safety_exit(rows, atr, side, 100 - sign * r.uniform(-1, 5) * atr)
        assert sign * (avg - stop) >= 1.5 * atr - 1e-9
        assert all(sign * (x["price"] - stop) >= 0.5 * atr - 1e-9 for x in rows)
