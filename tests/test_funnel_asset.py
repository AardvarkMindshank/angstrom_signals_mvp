"""🔻 One asset in the member's funnels (service/funnel_asset.py): each stage's close, since when, late or not, next."""
import pandas as pd

import funnel as fn
from service import funnel_asset as fa

F = {"id": "f1", "name": "Trend equity longs", "direction": "long", "market": "equity", "stages_version": 1, "stages": [
    {"label": "Weekly", "timeframe": "1W"}, {"label": "Daily", "timeframe": "1D"},
    {"label": "4-hour", "timeframe": "4h"}, {"label": "Entry", "timeframe": "1h"}]}
SAT = pd.Timestamp("2026-12-05T06:00:00Z")             # Saturday: the market shut since Friday's close


def _held(closes, since):
    st = fn.CoinState.new(4)
    for s, c, w in zip(st.stages, closes, since):
        s.held, s.answer, s.checked_at, s.held_since = True, "yes", c, w
    return st


def test_a_weekend_candidate_is_up_to_date_and_says_when_it_is_next_checked():
    fri = "2026-12-04T21:00:00+00:00"
    st = _held([fri] * 4, ["2026-11-27T21:00:00+00:00", "2026-12-02T21:00:00+00:00", "2026-12-04T20:00:00+00:00", fri])
    stages = fa.stage_clock(F, st, SAT)
    assert all(not s["late"] for s in stages)
    assert stages[3]["newest_close"] == fri
    assert pd.Timestamp(stages[3]["next_close"]) == pd.Timestamp("2026-12-07T15:30:00Z")   # Monday's first hourly close
    since, floor = fa.reached(stages, 4)
    assert since == fri and not floor                    # a Candidate since the entry stage said Yes


def test_a_missed_check_is_marked_late():
    st = _held(["2026-12-04T21:00:00+00:00"] * 3 + ["2026-12-04T18:30:00+00:00"], [None, None, None, None])
    stages = fa.stage_clock(F, st, SAT)
    assert stages[3]["late"] and not stages[2]["late"]
    assert fa.reached(stages, 4) == (None, False)        # unknown when: no 'since' for every stage


def test_paused_funnels_are_never_late_and_have_no_next_check():
    st = _held(["2026-11-20T21:00:00+00:00"] * 4, [None] * 4)
    stages = fa.stage_clock({**F, "paused": True}, st, SAT)
    assert not any(s["late"] for s in stages) and not any(s["next_close"] for s in stages)


def test_crypto_next_close():
    assert fa.next_close("1h", pd.Timestamp("2026-12-05T06:20:00Z"), "crypto") == pd.Timestamp("2026-12-05T07:00:00Z")


def test_reached_uses_the_latest_stage_and_its_own_floor():
    stages = [{"held": True, "since": "2026-11-07T21:00:00+00:00", "since_floor": True},
              {"held": True, "since": "2026-12-04T21:00:00+00:00", "since_floor": False}]
    assert fa.reached(stages, 2) == ("2026-12-04T21:00:00+00:00", False)


def test_the_equity_market_is_closed_at_the_weekend():
    assert fa._market_closed("equity", SAT) and not fa._market_closed("crypto", SAT)
