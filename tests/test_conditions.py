"""29 Dec 2026 (Angus): one sea everywhere, the rougher of shares and crypto; every crew clip kept and used when it fits; a
video whose words or screens disagree is never made."""
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

import conditions as cn
import sea_size as ss


def snap(shares="calm", crypto="calm", tide="slack", raw=None, week=(0.0, 0.0), outlook=None, sizes=(1.0, 1.0)):
    m = {"shares": {"state": shares, "size": sizes[0], "week": week[0], "as_of": "2026-12-31"}, "crypto": {"state": crypto, "size": sizes[1], "week": week[1]}}
    state = max(shares, crypto, key=ss.ORDER.index)
    by = sorted((k for k in m if m[k]["state"] == state), key=lambda k: -m[k]["size"])
    return {"sea": {"status": "ok", "state": state, "set_by": by, "markets": m},
            "tide": {"status": "ok", "label": tide, "raw_label": raw or tide, "pending": bool(raw and raw != tide)}, "outlook": outlook or {}}


def closes(moves, end="2024-06-14", freq="D"):
    return pd.Series(100 * np.exp(np.cumsum([0, *moves]) / 100), index=pd.date_range(end=end, periods=len(moves) + 1, freq=freq))


def test_the_rougher_market_sets_the_sea_and_it_is_never_averaged():
    at = datetime(2024, 6, 14, 23, tzinfo=timezone.utc)
    quiet, wild = [0.3, -0.3] * 6, [0.5] * 9 + [10, -11, 9]
    sea = ss.sea({"SPY": closes(quiet), "BTC-USD": closes(wild)}, at)
    assert sea["state"] == "storm" and sea["set_by"] == ["crypto"] and sea["markets"]["shares"]["state"] == "calm"


def test_a_big_move_today_counts_at_once_and_an_old_price_never_does():
    at = datetime(2024, 6, 14, 16, tzinfo=timezone.utc)                        # the session still open
    s = closes([0.3, -0.3] * 5 + [-4.0])
    assert ss.read("shares", s, at)["state"] == "storm"
    assert ss.read("shares", s, datetime(2024, 6, 24, tzinfo=timezone.utc)) is None
    assert ss.sea({}, at) == {"status": "missing"}


@pytest.mark.parametrize("s, weather, lines", [
    (snap(), "sunny", [1]),
    (snap(week=(0.4, 0.3)), "sunny", [2]),
    (snap(week=(0.4, 0.3), tide="out"), "sunny", [1]),                        # up against the Tide is no following wind
    (snap(crypto="moderate"), "fair", [1, 2]),
    (snap(crypto="moderate", tide="out", raw="slack"), "changeable", [1, 2]),
    (snap(tide="out", raw="slack"), "changeable", [1, 2]),
    (snap(crypto="rough", tide="in", week=(0, -1.2)), "rough", [2]),          # the wind against the tide
    (snap(crypto="rough", tide="slack", week=(0, -3)), "rough", [1]),
    (snap(crypto="rough", tide="out", raw="slack"), "rough", [1]),
    (snap(shares="storm", crypto="rough"), "stormy", [1]),
])
def test_which_clip_plays(s, weather, lines):
    c = cn.now(s)
    assert (c["weather"], c["lines"]) == (weather, lines)


def test_every_recorded_weather_clip_has_a_day_it_is_used():
    gale = {"shares": {"reading": 30, "move": 4.7, "rise_5": 40}}
    cases = [snap(), snap(week=(1, 1)), snap(crypto="moderate"), snap(tide="in", raw="slack"), snap(crypto="rough"),
             snap(crypto="rough", tide="in", week=(0, -2)), snap(crypto="storm"), snap(crypto="rough", outlook=gale)]
    used = set()
    for s in cases:
        c = cn.now(s)
        used |= {(c["weather"], n) for n in c["lines"]} | ({("stormy", 2)} if c["gales"] else set())
    assert used == {(w, n) for w in cn.WORDS for n in (1, 2)}


def test_heavy_weather_across_the_markets_only_when_it_is_both():
    assert cn.now(snap(shares="rough", crypto="storm"))["whole"] and not cn.now(snap(crypto="storm"))["whole"]


def test_the_words_agree_with_the_screens_and_a_second_sea_is_refused():
    for s in (snap(), snap(crypto="moderate"), snap(crypto="rough", tide="in", week=(0, -2)), snap(crypto="storm"), snap("rough", "rough")):
        for weekend in (False, True):
            c = cn.now(s)
            said = {"sea": cn.sea_words(c, weekend), "horizon": cn.outlook_words(c), "tides": "The Tide is slack.", "story": "Oil fell."}
            clip = [f"cap_weather_{c['weather']}_{c['lines'][0]}_1.mp4"]
            assert cn.clashes(c, said, [cn.screen_words(c)], clip) == []
            wrong = "calm" if c["said"] != "calm" else "rough"
            assert cn.clashes(c, said, [cn.screen_words(c), f"Sea {wrong}"], clip)
            assert cn.clashes(c, {**said, "story": f"{wrong} seas for Bitcoin"}, [cn.screen_words(c)], clip)
            assert cn.clashes(c, said, [cn.screen_words(c)], ["cap_weather_stormy_2_1.mp4"])
    c = cn.now(snap(crypto="moderate"))                                       # today's fault, 29 Dec 2026
    assert cn.clashes(c, {"sea": cn.sea_words(c)}, ["Rough seas", "Sea moderate"], ["mate_weather_rough_1_1.mp4"])
    assert not cn.other_sea(c, "Shipping in the Red Sea and the calm after the Fed.")


def test_the_expected_swings_are_the_reading_over_nine_days():
    assert cn.move(18) == 2.8 and cn.move(45) == 7.1
    c = cn.now(snap(outlook={"shares": {"reading": 18, "move": 2.8, "rise_5": 0}, "crypto": {"reading": 45, "move": 7.1}}))
    assert cn.outlook_words(c) == ("Options prices imply the S&P 500 could move about 2.8 percent and Bitcoin could move about 7.1 percent, up or down, "
                                   "over the next nine days. Roughly one time in three, a move goes further.") and not c["gales"]


def test_bitcoins_nine_day_volatility_lies_between_the_expiries():
    import max_pain

    at = datetime(2024, 6, 1, 8, tzinfo=timezone.utc)
    row = lambda d, k, cp, iv: {"instrument_name": f"BTC-{d}-{k}-{cp}", "mark_iv": iv, "underlying_price": 60000}
    rows = [row("7JUN24", 60000, "C", 40), row("7JUN24", 60000, "P", 40), row("14JUN24", 60000, "C", 50), row("7JUN24", 90000, "C", 99)]
    got = max_pain.implied_volatility(rows, "BTC", 9, at)
    w = (40 ** 2 * 6 + (50 ** 2 * 13 - 40 ** 2 * 6) * 3 / 7) / 9
    assert got == round(w ** 0.5, 2)
    assert max_pain.implied_volatility(rows[:2], "BTC", 9, at) is None and max_pain.implied_volatility([], "BTC", 9, at) is None


def test_a_news_title_with_seas_of_its_own_gives_way_and_never_stops_the_video():
    import daily_video as dv

    c = cn.now(snap(crypto="moderate"))
    facts = {"conditions": c, "cryptos": [{"name": "Bitcoin", "change_1d": 1.2, "change_7d": 2.0, "latest_price": 50000, "as_of": "x"}], "recent_events": []}
    for title in ("Bitcoin faces rough seas as ETF outflows grow", "Stocks sail into calm seas", "Stormy weather hits airlines"):
        story = {"title": title, "why": "", "market": "crypto"}
        got = {**dv._template(facts, dv.SECTIONS, {}, story), "headline": dv.story_headline(story)}
        assert not cn.fits(c, got["headline"])
        out = dv.in_our_words(got, facts, dv.SECTIONS, {}, c)
        assert out["headline"] == dv.GENERIC_HEADLINE and "Bitcoin" in out["story"]["text"]
        said = {k: v["text"] if isinstance(v, dict) else v for k, v in out.items() if k not in ("tides", "horizon")}
        assert cn.clashes(c, {**said, "sea": cn.sea_words(c)}, [cn.screen_words(c)], []) == []


def test_the_weekend_says_which_close():
    c = cn.now(snap(shares="rough", crypto="calm"))
    assert cn.sea_words(c, True) == "The sea is rough because of shares at Thursday's close. Crypto is calm."


def test_a_missing_day_is_not_one_big_move():
    s = closes([1.5, -1.5] * 6)
    at = datetime(2024, 6, 15, 1, tzinfo=timezone.utc)
    trend = closes([1.5] * 12)
    assert ss.read("crypto", trend.drop(trend.index[-2]), at)["size"] == ss.read("crypto", trend, at)["size"] and ss.read("crypto", s, at)
