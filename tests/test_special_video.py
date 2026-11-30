"""📢 The breaking-news special (special_video.py): the facts, the script checks and the plain script."""
from datetime import datetime, timezone

import special_video as sv

B = {"title": "Example exchange pauses withdrawals", "market": "crypto", "summary": "An exchange paused withdrawals for two hours.",
     "readings": "Crypto news sentiment is +42.", "move": "Bitcoin +1.6% in the last hour, +2.1% in a day",
     "sources": [{"source": s, "title": "x", "published": "2026-11-30T03:00:00+00:00"} for s in ("Reuters", "Bloomberg", "reuters", "AP")]}


def _no(*a, **k):
    raise RuntimeError("no network in tests")


def _facts(**kw):
    rows = [(datetime(2026, 11, 30, h, tzinfo=timezone.utc).timestamp(), 100 + h) for h in range(10)]
    return {**sv.story_facts(B, get=_no), "charts": [sv.chart_for("Bitcoin", rows, datetime(2026, 11, 30, 3, tzinfo=timezone.utc))], **kw}


def test_facts_count_outlets_once_and_mark_the_news():
    f = _facts()
    assert f["outlets"] == ["Reuters", "Bloomberg", "AP"]
    c = f["charts"][0]
    assert c["news_index"] == 3 and c["change"] == round((109 / 103 - 1) * 100, 1) and c["span"].startswith("Since the news")
    assert sv.chart_for("Bitcoin", [(0, 1)] * 3, None) is None


def test_the_plain_script_has_both_voices_and_known_numbers_only():
    f = _facts(moods=[{"label": "Crypto market news sentiment", "value": 42}])
    lines = sv.template_lines(f, "cap", "cat")
    assert lines[0]["who"] == "cap" and any(x["who"] == "cat" for x in lines)
    why = sv.check_lines(lines, f, "cap", "cat")
    assert why is None or why.endswith(" words")          # it may be shorter than the AI's, never wrong


def test_checks_refuse_advice_unknown_numbers_and_the_wrong_opener():
    f = _facts()
    good = [{"who": "cap", "text": "An exchange paused withdrawals for two hours, Reuters, Bloomberg and AP reported. " * 2}] + \
           [{"who": "cat" if i % 2 else "cap", "text": "Bitcoin moved 1.6 percent in the last hour, and the readings show 42 now."} for i in range(6)]
    assert sv.check_lines(good, f, "cap", "cat") is None
    assert sv.check_lines([{**good[0], "who": "cat"}] + good[1:], f, "cap", "cat") == "the narrator doesn't start"
    bad = good[:-1] + [{"who": "cap", "text": "Bitcoin could reach 250,000 by spring."}]
    assert "numbers" in sv.check_lines(bad, f, "cap", "cat")
    advice = good[:-1] + [{"who": "cap", "text": "You should buy now."}]
    assert sv.check_lines(advice, f, "cap", "cat") == "advice wording"


def test_scenes_exist_and_start_with_the_headline():
    f = {**_facts(), "charts": [], "moods": [], "readings": ""}
    lines = [{"scene": "chart"}, {"scene": "chart"}, {"scene": "readings"}, {"scene": "sources"}]
    sv.fix_scenes(lines, f)
    assert [x["scene"] for x in lines] == ["headline", "sources", "sources", "sources"]


def test_the_spoken_name():
    assert sv._clean("Visit  MarketNavi now") == "Visit Market Navi now"


def test_words_on_screen_show_digits():
    assert sv.on_screen("Up four point seven percent; sentiment at minus sixteen and plus nineteen.") == \
        "Up 4.7%; sentiment at −16 and +19."


def test_a_stocks_story_leaves_out_bitcoins_move():
    assert sv.story_facts({**B, "market": "stock"}, get=_no)["move"] == ""


def test_names_on_screen_are_written_normally():
    assert sv.on_screen("Market Navi says the S and P 500 rose") == "MarketNavi says the S&P 500 rose"
