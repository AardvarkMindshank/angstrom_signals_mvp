"""🧭 The six questions and the score (docs/design/whole_trade.md, B, D and F)."""
import numpy as np
import pandas as pd
import pytest

import signal_library as sl
import trade_case as tc
from signal_library.core import SignalResult


def ok(value):
    return SignalResult(ref={}, subject="x", status="ok", value=value)


UP = {"ma.line": {"position": "above", "slope": "up"}, "ma.position": {"standard_score": .5}, "ma.pair": {"order": "fast_above"},
      "ichimoku.position": {"cloud": "above"}, "trend.direction": "up", "mtf.alignment": {"trend_counts": {"up": 4, "down": 0}},
      "macd.level": {"histogram": .2, "histogram_rising": True, "cross_up_ago": 3, "cross_down_ago": 40}, "momentum.direction": "up",
      "osc.wavetrend": {"direction": "rising"}, "sonar.markers": {"band_order": "rising"}, "structure.swings": {"structure": "up"},
      "flow.money": {"direction": "up"}, "volume.cmf": .1, "volume.mfi": {"mfi": 60}, "obv.balance": {"standard_score": .4},
      "volume.heavy_candle": {"standard_score": .5}, "insights.crowding": {"score": -60}, "positioning.funding": {"reading": "crowded shorts"},
      "positioning.long_short": {"reading": "more shorts than usual"}, "drivers.positioning": {"score": -70},
      "news.asset": {"news_side": "good", "bad_news_priced_in": "none", "sell_the_news": "none"}, "sentiment.asset": {"thin_news": False, "score": 40},
      "insights.analyst_momentum": {"score": 30}, "insights.earnings_drift": {"score": 30}, "insights.target_room": {"score": 40},
      "insights.insider_buying": {"score": 40}, "insights.squeeze": {"score": 0}, "drivers.stocks": {"score": 30}, "drivers.rate_gap": {"score": 30},
      "tides.tide": {"wind": "tailwind"}}


def results(kind, trade, side="long", aid="x", values=UP, **change):
    out = {}
    for q in tc.asked(kind, trade, aid):
        for s in tc.votes_for(q, side, kind, aid):
            v = change.get(s["signal"].replace(".", "_"), values.get(s["signal"]))
            out[(q, s["name"])] = None if v is None else ok(v)
    return out


CALM = {"rsi": ok({"rsi": 60}), "bands": ok({"position": .7})}


def test_the_questions_asked_by_market_and_trade():
    assert tc.asked("crypto", "breakout") == ("trend", "stage", "money", "crowd", "reason", "context")
    assert "context" not in tc.asked("crypto", "breakout", "bitcoin") and "crowd" not in tc.asked("equity", "breakout")
    assert tc.asked("equity", "dip") == ("trend", "stage", "reason") and "money" not in tc.asked("forex", "trend")
    assert tc.asked("equity", "open", fund=True) == ("trend", "stage", "money", "context")


@pytest.mark.parametrize("kind", ["crypto", "equity", "commodity", "forex"])
def test_everything_for_a_long_is_a_strong_case_and_against_the_short(kind):
    trade = "breakout" if kind in ("crypto", "equity") else "trend"
    up = tc.judge(results(kind, trade), "long", kind, trade, extra=CALM)
    down = tc.judge(results(kind, trade, "short"), "short", kind, trade, extra=CALM)
    assert up["score"] >= 80 and up["band"] == "Strong case" and down["score"] <= -50 and down["band"] == "Case against"
    assert {q["answer"] for q in up["questions"].values()} == {"F"} and up["questions"]["stage"]["word"] == "Starting"


def test_the_funding_rate_is_shown_as_unknown_until_its_history_is_checked():
    case = tc.judge(results("crypto", "breakout"), "long", "crypto", "breakout", extra=CALM)
    v = {x["name"]: x for x in case["questions"]["crowd"]["votes"]}
    assert v["Funding rate"]["vote"] == "U" and v["Funding rate"]["why"] and ("crowd", "Funding rate") not in tc.refs("crypto", "breakout", "x", False, False)


def test_an_unknown_signal_never_lowers_the_number_needed():
    r = results("crypto", "breakout", ma_line=None, ma_position=None, ma_pair=None)
    assert tc.judge(r, "long", "crypto", "breakout", extra=CALM)["questions"]["trend"]["answer"] == "U"


def test_more_than_half_unknown_gives_no_score():
    r = {k: (v if k[0] in ("trend", "stage") else None) for k, v in results("crypto", "breakout").items()}
    case = tc.judge(r, "long", "crypto", "breakout", extra=CALM)
    assert case["known"] == 2 and case["score"] is None and case["band"] is None
    r2 = {k: (v if k[0] in ("trend", "stage", "money") else None) for k, v in results("crypto", "breakout").items()}
    assert tc.judge(r2, "long", "crypto", "breakout", extra=CALM)["score"] == 50        # three full, three unknown: 3 of 6


def test_stretched_counts_against_a_new_breakout_and_not_a_winner_held():
    hot = {"rsi": ok({"rsi": 74}), "bands": ok({"position": 1.1})}
    new = tc.judge(results("crypto", "breakout"), "long", "crypto", "breakout", extra=hot)["questions"]["stage"]
    held = tc.judge(results("crypto", "open"), "long", "crypto", "open", extra=hot)["questions"]["stage"]
    assert (new["word"], new["answer"], new["strength"]) == ("Stretched", "A", -.5) and (held["answer"], held["strength"]) == ("M", 0)


def test_a_dip_is_expected_to_be_falling():
    down = {**UP, "macd.level": {"histogram": -.2, "histogram_rising": False, "cross_down_ago": 2}, "momentum.direction": "down",
            "osc.wavetrend": {"direction": "falling"}, "sonar.markers": {"band_order": "falling"}, "structure.swings": {"structure": "down"}}
    s = tc.judge(results("equity", "dip", values=down), "long", "equity", "dip", extra=CALM)["questions"]["stage"]
    assert (s["word"], s["answer"], s["strength"]) == ("Failing", "M", 0)


def test_a_confirmed_shape_moves_stage_one_step():
    top = {"double_top_stage": "confirmed", "double_top_ago": 3, "double_bottom_stage": "failed", "double_bottom_ago": 1}
    s = tc.judge(results("crypto", "open"), "long", "crypto", "open", extra={**CALM, "shape": ok(top)})["questions"]["stage"]
    assert s["answer"] == "M" and s["strength"] == .5 and s["shape"]["name"] == "Double top" and not s["shape"]["with"]
    old = tc.judge(results("crypto", "open"), "long", "crypto", "open", extra={**CALM, "shape": ok({**top, "double_top_ago": 11})})
    assert old["questions"]["stage"]["answer"] == "F" and old["questions"]["stage"]["shape"] is None


def test_selling_on_good_news_is_against_and_no_news_is_unknown():
    ask = lambda news, **k: tc.judge(results("crypto", "breakout", news_asset=news, **k), "long", "crypto", "breakout", extra=CALM)["questions"]["reason"]     # noqa: E731
    sold = {"news_side": "good", "bad_news_priced_in": "none", "sell_the_news": "showing"}
    r = ask(sold)
    assert r["votes"][0]["vote"] == "A" and r["answer"] == "M"                          # the headline score is still good
    assert ask({**sold, "news_side": "bad", "sell_the_news": "none", "bad_news_priced_in": "showing"})["votes"][0]["vote"] == "F"
    assert ask({**sold, "bad_news_priced_in": "showing"})["votes"][0]["vote"] == "M"
    quiet = ask({"news_side": "none", "bad_news_priced_in": "none", "sell_the_news": "none"}, sentiment_asset={"thin_news": True, "score": 90})
    assert [v["vote"] for v in quiet["votes"]] == ["U", "U"] and quiet["answer"] == "U" and quiet["votes"][0]["status"] == "silent"


def test_the_market_itself_is_not_judged_against_the_market():
    assert "context" not in tc.asked("equity", "open", "SPY", fund=True) and "context" in tc.asked("equity", "open", "QQQ", fund=True)


def test_a_failure_is_counted_and_never_looks_like_silence():
    r = results("crypto", "breakout")
    r[("trend", "Trend direction")] = SignalResult(ref={}, subject="x", status="error", notes=["Calculation failed: boom"])
    case = tc.judge(r, "long", "crypto", "breakout", extra=CALM)
    assert case["faults"] == 1 and [v for v in case["questions"]["trend"]["votes"] if v["vote"] == "U"][0]["status"] == "error"


def test_facts_need_three_known_and_two_agreeing():
    facts = lambda **c: tc.judge(results("equity", "breakout", **c), "long", "equity", "breakout", extra=CALM)["questions"]["reason"]["parts"]["facts"]["answer"]     # noqa: E731
    assert facts(insights_analyst_momentum=None, insights_earnings_drift=None) == "F"
    assert facts(insights_analyst_momentum=None, insights_earnings_drift=None, insights_squeeze=None) == "U"


def test_every_signal_exists_and_the_whole_case_builds_on_candles():
    from scoring import calculate_indicators
    from signal_library import engine

    rng = np.random.default_rng(4)

    def loader(_kind, _aid, tf):
        c = 100 * np.exp(np.cumsum(rng.normal(.004, .01, 500)))
        i = pd.date_range(end=pd.Timestamp("2024-06-14", tz="UTC"), periods=500, freq={"1D": "D", "1W": "W", "4h": "4h", "1h": "h"}.get(tf, "15min"))
        o = np.r_[c[0], c[:-1]]
        f = calculate_indicators(pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.004, "low": np.minimum(o, c) * .996, "close": c,
                                               "volume": rng.uniform(1e6, 2e6, 500)}, index=i))
        f["forming"] = False
        return {"frame": f}

    ctx = lambda k, a: sl.DataContext(k, a, candle_loader=loader, tides_loader=lambda: {"error": "x"}, drivers_loader=lambda: {"error": "x"},   # noqa: E731
                                      now="2024-06-14")
    assert engine.CHECK_AGE is False
    for kind, k, aid, trade, weekly in (("crypto", "crypto", "solana", "breakout", False), ("equity", "equity", "JPM", "open", True),
                                        ("commodity", "equity", "CL=F", "trend", True), ("forex", "equity", "EURUSD=X", "trend", True)):
        case = tc.build(ctx(k, aid), "long", trade, kind, market_ctx=ctx(k, "SPY" if k == "equity" else "bitcoin"), weekly=weekly)
        t = case["questions"]["trend"]
        assert all(v["vote"] != "U" for v in t["votes"]), t
        assert t["answer"] == "F" and case["questions"]["stage"]["word"] and -100 <= (case["score"] or 0) <= 100
