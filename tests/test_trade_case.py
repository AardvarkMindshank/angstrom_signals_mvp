"""🧭 The six questions and the score (docs/design/whole_trade.md, B, D and F)."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import provided
import signal_library as sl
import trade_case as tc
from signal_groups import settings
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


def _refs():
    """{instance key: signal id} for every signal any of the case's Groups reads, on every chart."""
    out = {}
    for doc in provided.case_groups().values():
        for chart in (doc.get("charts") or {}).get("allowed", [None]):
            for m in settings.settle_group(doc, chart)["members"]:
                r = m["ref"]
                out[sl.SignalRef.make(sl.REGISTRY.get(r["id"], r["version"]), r["timeframe"], **r["params"]).instance_key] = r["id"]
    d = next(x for x in sl.REGISTRY.latest() if x.id == "volume.relative")
    return {**out, **{sl.SignalRef.make(d, tf).instance_key: d.id for tf in ("1D", "1W")}}


KEYS = _refs()
AID = {"crypto": "solana", "equity": "NVDA", "commodity": "CL=F", "forex": "EURUSD=X"}


def case(kind="crypto", trade="breakout", side="long", values=UP, market="up", weekly=False, fund=False, **change):
    """The whole case with every signal's answer given: the Groups engine runs, nothing is loaded."""
    where = lambda a: SimpleNamespace(kind="crypto" if kind == "crypto" else "equity", asset_id=a, subject=a, replay=None)     # noqa: E731
    val = lambda sid: change.get(sid.replace(".", "_"), {**CALM, **values}.get(sid))      # noqa: E731
    give = lambda v: v if isinstance(v, SignalResult) else SignalResult(ref={}, subject="x", status="missing_data", notes=["none"]) if v is None else ok(v)     # noqa: E731
    return tc.build(where(AID[kind]), side, trade, kind, market_ctx=where("SPY"), fund=fund, weekly=weekly,
                    pool={k: give(val(sid)) for k, sid in KEYS.items()}, market_pool={k: give(market) for k in KEYS})


CALM = {"rsi.level": {"rsi": 60}, "bollinger.position": {"position": .7}, "shape.classic": {}, "volume.relative": 1.2}
HOT = {"rsi_level": {"rsi": 74}, "bollinger_position": {"position": 1.1}}


def test_the_questions_asked_by_market_and_trade():
    assert tc.asked("crypto", "breakout") == ("trend", "stage", "money", "crowd", "reason", "context")
    assert "context" not in tc.asked("crypto", "breakout", "bitcoin") and "crowd" not in tc.asked("equity", "breakout")
    assert tc.asked("equity", "dip") == ("trend", "stage", "reason") and "money" not in tc.asked("forex", "trend")
    assert tc.asked("equity", "open", fund=True) == ("trend", "stage", "money", "context")


def test_every_group_is_valid_on_every_chart_it_offers():
    from signal_groups import validate

    for alias, doc in provided.case_groups().items():
        for chart in (doc.get("charts") or {}).get("allowed", [None]):
            assert validate.validate_group(settings.settle_group(doc, chart)) == [], alias


def test_george_holds_no_trading_rule_of_his_own():
    """Angus, 30 Dec 2026: signals, Groups, Sets, funnels, then George. His code names no signal and compares no reading."""
    import re
    from pathlib import Path

    root, ids = Path(tc.__file__).parent, {d.id for d in sl.REGISTRY.latest()}
    for name in ("trade_case.py", "george_ideas.py", "service/george.py", "position_runner.py"):
        text = (root / name).read_text()
        named = {i for i in ids if f'"{i}"' in text} - {"volume.relative"}              # shown beside the money answer, no vote
        assert not named, f"{name} reads a signal itself: {named}"
        assert not re.search(r'"(gte|lte|between|count_at_least)"', text), f"{name} holds a rule"


@pytest.mark.parametrize("weekly", [False, True])
@pytest.mark.parametrize("kind", ["crypto", "equity", "commodity", "forex"])
def test_everything_for_a_long_is_a_strong_case_and_against_the_short(kind, weekly):
    trade = "breakout" if kind in ("crypto", "equity") else "trend"
    up, down = case(kind, trade, weekly=weekly), case(kind, trade, "short", weekly=weekly)
    assert up["score"] >= 80 and up["band"] == "Strong case" and down["score"] <= -50 and down["band"] == "Case against"
    assert {q["answer"] for q in up["questions"].values()} == {"F"} and up["questions"]["stage"]["word"] == "Starting"


def test_an_unknown_signal_never_lowers_the_number_needed():
    t = lambda **c: case(**c)["questions"]["trend"]["answer"]          # noqa: E731
    assert t(ma_line=None, ma_position=None, ma_pair=None) == "U"
    assert t(ma_line=None, ma_position=None) == "F" and t(ma_line=None, ma_position=None, trend_direction="mixed") == "M"


def test_more_than_half_unknown_gives_no_score():
    gone = {k.replace(".", "_"): None for k in ("insights.crowding", "positioning.long_short", "news.asset", "sentiment.asset", "tides.tide")}
    money = {k.replace(".", "_"): None for k in ("flow.money", "volume.cmf", "volume.mfi", "obv.balance", "volume.heavy_candle")}
    c = case(**gone, **money)
    assert c["known"] == 2 and c["score"] is None and c["band"] is None
    assert case(**gone)["score"] == 50                                  # three full, three unknown: 3 of 6


def test_stretched_counts_against_a_new_breakout_and_not_a_winner_held():
    new, held = case(**HOT)["questions"]["stage"], case(trade="open", **HOT)["questions"]["stage"]
    assert (new["word"], new["answer"], new["strength"]) == ("Stretched", "A", -.5) and (held["answer"], held["strength"]) == ("M", 0)


def test_a_dip_is_expected_to_be_falling():
    s = case("equity", "dip", macd_level={"histogram": -.2, "histogram_rising": False, "cross_down_ago": 2}, momentum_direction="down",
             osc_wavetrend={"direction": "falling"}, sonar_markers={"band_order": "falling"}, structure_swings={"structure": "down"})["questions"]["stage"]
    assert (s["word"], s["answer"], s["strength"]) == ("Failing", "M", 0)


def test_a_confirmed_shape_moves_stage_one_step():
    top = {"double_top_stage": "confirmed", "double_top_ago": 3, "double_bottom_stage": "failed", "double_bottom_ago": 1}
    s = case(trade="open", shape_classic=top)["questions"]["stage"]
    assert s["answer"] == "M" and s["strength"] == .5 and s["shape"]["name"] == "Double top" and not s["shape"]["with"]
    old = case(trade="open", shape_classic={**top, "double_top_ago": 11})["questions"]["stage"]
    assert old["answer"] == "F" and old["shape"] is None
    assert case(trade="open", shape_classic={**top, "double_bottom_stage": "confirmed"})["questions"]["stage"]["shape"] is None      # they disagree


def test_selling_on_good_news_is_against_and_no_news_is_unknown():
    ask = lambda news, **k: case(news_asset=news, **k)["questions"]["reason"]     # noqa: E731
    sold = {"news_side": "good", "bad_news_priced_in": "none", "sell_the_news": "showing"}
    r = ask(sold)
    assert r["votes"][0]["vote"] == "A" and r["answer"] == "M"                          # the headline score is still good
    assert ask({**sold, "news_side": "bad", "sell_the_news": "none", "bad_news_priced_in": "showing"})["votes"][0]["vote"] == "F"
    quiet = ask({"news_side": "none", "bad_news_priced_in": "none", "sell_the_news": "none"}, sentiment_asset={"thin_news": True, "score": 90})
    assert [v["vote"] for v in quiet["votes"]] == ["U", "U"] and quiet["answer"] == "U" and quiet["votes"][0]["status"] == "silent"


def test_the_market_itself_is_not_judged_against_the_market():
    assert "context" not in tc.asked("equity", "open", "SPY", fund=True) and "context" in tc.asked("equity", "open", "QQQ", fund=True)


def test_a_failure_is_counted_and_never_looks_like_silence():
    c = case(trend_direction=SignalResult(ref={}, subject="x", status="error", notes=["Calculation failed: boom"]))
    assert c["faults"] == 1 and [v for v in c["questions"]["trend"]["votes"] if v["vote"] == "U"][0]["status"] == "error"


def test_facts_need_three_known_and_two_agreeing():
    facts = lambda **c: case("equity", **c)["questions"]["reason"]["parts"]["facts"]["answer"]     # noqa: E731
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
