"""🔎 Asset insights (asset_insights.py) and the futures crowd (service/crowding.py): the readings' arithmetic."""
from datetime import date

import asset_insights as ai
from service import crowding

TODAY = date(2026, 12, 6)


def test_insider_kinds():
    assert ai.classify_insider("Purchase at price 41.20 per share.") == "buy"
    assert ai.classify_insider("Sale at price 350.93 per share.") == "sell"
    assert ai.classify_insider("Stock Award(Grant) at price 0.00 per share.") == ""
    assert ai.classify_insider("Stock Gift at price 0.00 per share.") == ""


def test_earnings_reaction_after_the_close_uses_the_next_day():
    closes = [("2026-10-30", 100.0), ("2026-11-02", 100.0), ("2026-11-03", 104.0), ("2026-11-04", 103.0)]
    out = ai.earnings_reactions([{"at": "2026-11-02T21:00:00+00:00", "actual": 2.1, "surprise": 5.8}], closes)
    assert out[0]["move"] == 4.0
    before = ai.earnings_reactions([{"at": "2026-11-03T12:30:00+00:00", "actual": 2.1, "surprise": 5.8}], closes)
    assert before[0]["move"] == 4.0                       # before the open: 2 Nov close to 3 Nov close
    ny = ai.earnings_reactions([{"at": "2026-11-02T16:30:00-05:00", "actual": 2.1, "surprise": 5.8}], closes)
    assert ny[0]["move"] == 4.0                           # Yahoo's New York time: 16:30 is after the close
    assert ai._session("2026-11-03T08:30:00-05:00") == ("2026-11-03", False)


def test_analyst_momentum():
    acts = [{"date": "2026-11-20", "action": "up", "pt": 110, "prior_pt": 100},
            {"date": "2026-11-25", "action": "main", "pt": 105, "prior_pt": 100},
            {"date": "2026-10-01", "action": "down", "pt": 90, "prior_pt": 100}]          # outside 30 days
    assert ai.analyst_momentum(acts, TODAY) == 20 + 38                                  # 1 up; targets +7.5% → 37.5
    assert ai.analyst_momentum([], TODAY) is None


def test_insider_buying_counts_buyers_not_sellers():
    ins = [{"date": "2026-11-04", "name": "A", "kind": "buy", "value": 500_000},
           {"date": "2026-11-07", "name": "B", "kind": "buy", "value": 800_000},
           {"date": "2026-11-13", "name": "C", "kind": "buy", "value": 1_100_000},
           {"date": "2026-11-20", "name": "D", "kind": "sell", "value": 30_000_000}]
    assert ai.insider_buying(ins, TODAY) == 100                  # 3 people (90) + money, capped at 100
    assert ai.insider_buying([i for i in ins if i["kind"] == "sell"], TODAY) == 0


def test_squeeze_drift_dilution_room():
    assert ai.squeeze_setup(0.142, 6.1, 0.38) == 92              # 42.6 + 30.5 + 19
    assert ai.squeeze_setup(None, None, None) is None
    rep = [{"at": "2026-11-02T21:00:00", "actual": 2.1, "surprise": 5.8, "move": 4.0}]
    assert ai.earnings_drift(rep, TODAY) == 26                   # (29+32)=61 × (1−34/60)
    assert ai.earnings_drift([{**rep[0], "move": -4.0}], TODAY) == 0
    assert ai.dilution(100, 100) == 0 and ai.dilution(100, 240) == 70
    assert ai.target_room(252, 231, 1.6) == 57


def test_crowding_score():
    assert crowding.score(0.71, 0.48, 100, 140, 0.0004) < -40   # crowd long, big money short, funding high
    assert crowding.score(0.5, 0.5, 1, 1, 0.0001) == 0          # Binance's resting funding alone is not crowding
    assert crowding.score(0.5, 0.5, 1, 1, None) == 0            # no funding figure: no lean either way
    assert crowding.score(0.30, 0.55, 140, 100, -0.0002) > 30   # crowd short: shorts crowded
    assert crowding.score(None, None, None, None, None) is None
