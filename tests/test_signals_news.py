import numpy as np
import pandas as pd

from signal_library import REGISTRY, DataContext, SignalRef, engine, evaluate
from signal_library.core import MISSING, OK
from signal_library.signals_news import known, outlets_by

NOW = pd.Timestamp("2026-12-07 10:00", tz="UTC")


def hourly(closes):
    idx = pd.date_range(end=NOW - pd.Timedelta(hours=1), periods=len(closes), freq="1h")
    frame = pd.DataFrame({"open": closes, "high": closes, "low": closes, "close": closes, "volume": 1.0}, index=idx)
    frame["forming"] = False
    return {"frame": frame, "session": None, "source": "test"}


def story(hours_ago, mood, outlets=5, thread="t1", expected=None, title="Story", tagged_after=0.1, **extra):
    first = NOW - pd.Timedelta(hours=hours_ago)
    sources = [{"source": f"o{i}", "seen": (first + pd.Timedelta(minutes=10 * i)).isoformat()} for i in range(outlets)]
    return {"id": hash((hours_ago, thread)) % 10**6, "title": title, "first_seen": first.isoformat(),
            "tagged_at": (first + pd.Timedelta(hours=tagged_after)).isoformat(), "assets": ["ETH"], "sentiment": mood,
            "thread": thread, "outlets": outlets, "sources": sources, "expected": expected, **extra}


class Ctx(DataContext):
    def __init__(self, news, closes, now=NOW):
        super().__init__("crypto", "ethereum", candle_loader=lambda k, a, tf: hourly(closes), now=now)
        self._news = news

    def news(self):
        return self._news


def run(news, closes, **params):
    engine.clear_cache()
    ref = SignalRef.make(REGISTRY.get("news.asset"), "1h", **params)
    return evaluate([ref], Ctx(news, closes))[ref.instance_key]


FLAT = list(100 + np.sin(np.arange(800) / 3))


def test_coverage_mood_and_swing():
    news = {"asset": [story(2, 0.6, thread="a"), story(3, 0.4, thread="b"), story(8, -0.5, thread="c"),
                      story(50, 0.0, thread="d")], "market": []}
    r = run(news, FLAT)
    v = r.value
    assert r.status == OK
    assert v["stories_recent"] == 2 and v["news_side"] == "good"
    assert v["mood_before"] == -0.5 and v["mood_swing"] > 0.9
    assert v["top_story"]["outlets"] == 5 and v["sell_the_news"] == "none"


def test_a_story_not_yet_tagged_or_seen_does_not_count():
    late = story(1, 0.9, thread="x", tagged_after=2)            # tagged an hour after NOW
    assert known([late], NOW.timestamp(), strict=True) == []
    s = story(5, 0.5, outlets=8)
    assert outlets_by(s, (NOW - pd.Timedelta(hours=5) + pd.Timedelta(minutes=25)).timestamp(), True) == 3


def test_sell_the_news_watch_then_showing():
    rise = [100 * 1.004 ** i for i in range(700)]                 # a steady run-up into the event
    landed_at = 3                                                  # hours ago
    news = {"asset": [story(80, 0.3, thread="etf", expected="expected", title="ETF decision due Friday"),
                      story(landed_at, 0.8, outlets=9, thread="etf", title="ETF approved")], "market": []}
    watch = run(news, rise)
    assert watch.value["sell_the_news"] == "watch"
    peak = rise[-landed_at - 1]
    fall = rise[:-landed_at] + [peak * 0.99, peak * 0.98, peak * 0.97]
    showing = run(news, fall)
    assert showing.value["sell_the_news"] == "showing"
    assert showing.value["landed"]["title"] == "ETF approved"


def test_a_surprise_is_not_sell_the_news():
    rise = [100 * 1.004 ** i for i in range(700)]
    news = {"asset": [story(3, 0.8, outlets=9, thread="hack", expected="surprise")], "market": []}
    assert run(news, rise).value["sell_the_news"] == "none"


def test_quiet_move_and_market_shock():
    drop = FLAT[:-6] + [FLAT[-7] * f for f in (0.97, 0.94, 0.92, 0.9, 0.89, 0.88)]
    shock = story(2, -0.8, outlets=14, thread="fed", title="Fed shock")
    shock["sources"] = [{"source": f"o{i}", "seen": (NOW - pd.Timedelta(hours=2, minutes=-5 * i)).isoformat()}
                        for i in range(14)]
    v = run({"asset": [], "market": [shock]}, drop).value
    assert v["quiet_move"] and v["move_x_usual"] < -2
    assert v["market_shock"] and v["market_shock_side"] == "bad"


def test_no_news_source():
    assert run({"error": "none"}, FLAT).status == MISSING
