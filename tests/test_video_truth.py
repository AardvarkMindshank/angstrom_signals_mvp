"""27 Dec 2026 (Angus: "stormy again despite all cryptos up"): the daily video told coins' last full day as their last 24
hours, since 11 Dec, and a wrong market-cap change was scored as news (fixes register V1, V2)."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import admin_watch
import binance_data as bn
import briefing
import freshness
import market_gauges as mg


def _no_coin_list(monkeypatch):
    monkeypatch.setattr(bn, "KNOWN_PAIRS", {})                    # as in the video's job: the coin list is never loaded
    monkeypatch.setattr(bn, "trading_pairs", lambda *a, **k: {b: b + "USDT" for b in ("BTC", "ETH", "SOL", "XRP", "BNB")})


def test_every_video_coin_finds_its_24_hours_without_the_coin_list(monkeypatch):
    _no_coin_list(monkeypatch)
    at = pd.Timestamp("2026-12-26 21:40", tz="UTC")
    monkeypatch.setattr(bn, "day_ticker", lambda pair, get=None: {"last": 100.1, "open": 100.0, "at": at} if pair else None)
    for coin in briefing.TOP_COINS:
        assert briefing._day_ticker(coin), coin
    candles = pd.DataFrame({"close": [90.0] * 8 + [98.7, 100.0], "forming": False},
                           index=pd.date_range(end="2026-12-25", periods=10, tz="UTC"))
    m = briefing._candle_moves("crypto", "bitcoin", lambda *a: {"candles": candles})
    assert m["change_1d"] == 0.1 and m["as_of"]                   # not Friday's +1.3%


def test_a_day_old_move_is_never_called_the_last_24_hours():
    now = datetime(2026, 12, 26, 21, 40, tzinfo=timezone.utc)
    coin = {"name": "Bitcoin", "change_1d": 1.41, "one_day_change_covers": briefing.one_day_covers("crypto", "2026-12-25", now)}
    assert briefing.move_span(coin) == "over the last full day"
    assert freshness.day_old_coins({"cryptos": [coin]}) == ["Bitcoin: the last full day is told, not the last 24 hours"]
    assert freshness.day_old_coins({"cryptos": [{**coin, "as_of": "2026-12-26T21:40:00+00:00"}]}) == []


SHARES = {"btc": 55.3, "eth": 10.6, "bnb": 3.6, "sol": 2.0, "xrp": 2.7, "usdt": 10.0, "usdc": 4.0}


def test_a_market_cap_change_the_big_coins_dont_bear_out_is_left_out():
    calm = {"bitcoin": 0.09, "ethereum": 0.4, "binancecoin": 0.47, "solana": -0.98, "ripple": -0.75}.get
    said = lambda x: {"market_cap_change_percentage_24h_usd": x, "market_cap_percentage": SHARES}      # noqa: E731
    assert mg.market_cap_change(said(-4.6), calm) is None
    assert mg.market_cap_change(said(-0.3), calm) == -0.3
    assert mg.market_cap_change(said(-6.0), lambda c: -7.0) == -6.0                 # a real fall is kept
    assert mg.market_cap_change(said(-0.3), lambda c: None) is None                 # can't be checked
    assert mg.market_cap_change({}, calm) is None


class _DB:
    def __init__(self, meta):
        self.meta, self.storage = meta, self

    def from_(self, _):
        return self

    def download(self, _):
        return json.dumps(self.meta).encode()


def test_the_daily_check_holds_the_video_against_the_market():
    now = datetime(2026, 12, 27, 6, 0, tzinfo=timezone.utc)
    def line(told, first=100.0, last=100.1):
        return admin_watch.video_line(_DB({"2026-12-27": {"made_at": "2026-12-26T22:00:00+00:00", "crypto_24h": told}}), now,
                                      lambda name, at: (first, last))
    at = "2026-12-26T21:40:00+00:00"
    assert line({"Bitcoin": [0.1, at]}).startswith("DAILY VIDEO: ok")
    assert "PROBLEM, Bitcoin told +1.4%, was +0.1%" in line({"Bitcoin": [1.41, at]})
    assert "not the last 24 hours" in line({"Bitcoin": [1.41, None]})
    assert "PROBLEM" in line({})


def test_the_storys_moves_are_the_videos_own_with_their_period():
    import daily_video as dv
    facts = {"cryptos": [{"name": "Bitcoin", "change_1d": -1.2, "as_of": "x", "one_day_change_covers": "the last 24 hours"}],
             "key_markets": [{"name": "S&P 500 (the SPY fund)", "change_1d": 0.8, "session_day": "2026-12-24"}]}
    lead = dv.with_the_videos_moves({"title": "t", "moves": [{"name": "Bitcoin", "change_1d": 1.41},
                                                              {"name": "S&P 500", "change_1d": 0.5}, {"name": "Ether", "change_1d": 9}]}, facts)
    assert [(m["name"], m["change_1d"], m["label"]) for m in lead["moves"]] == [("Bitcoin", -1.2, "24h"), ("S&P 500", 0.8, "Thu")]


def test_a_move_that_could_not_be_read_is_never_told_as_zero():
    import daily_video as dv
    out = json.dumps(dv._template({"key_markets": [{"name": "S&P 500 (the SPY fund)"}], "cryptos": [{"name": "Bitcoin"}]}))
    assert "0.0 percent" not in out


def test_events_ahead_only_and_a_holiday_has_no_hour():
    at = datetime(2027, 1, 1, 14, 30, tzinfo=timezone.utc)
    assert briefing.event_when({"kind": "holiday", "name": "US stock markets closed (New Year's Day)", "at": at}) == "Friday 01 January, all day"
    assert briefing.event_when({"kind": "cpi", "name": "US inflation (CPI)", "at": at}) == "Friday 01 January, 14:30 UTC"
    now = datetime(2026, 12, 9, 21, 40, tzinfo=timezone.utc)                # the Fed decided at 19:00
    facts = briefing.gather(None, "", {"settings": {}}, {"sections": ["events"], "assets": []}, now)
    assert facts["events"] and not any("Fed" in e["what"] and "09 December" in e["when_utc"] for e in facts["events"])


def test_the_daily_check_asks_for_two_minutes_a_day_apart(monkeypatch):
    asked = []
    def get(path, params=None, timeout=15):
        asked.append(params)
        return [[0, "100", 0, 0, "100.1"]]
    monkeypatch.setattr(bn, "_get", get)
    db = _DB({"2026-12-27": {"made_at": "2026-12-26T22:00:00+00:00", "crypto_24h": {"Bitcoin": [0.1, "2026-12-26T21:40:30+00:00"]}}})
    assert admin_watch.video_line(db, datetime(2026, 12, 27, 6, tzinfo=timezone.utc)).startswith("DAILY VIDEO: ok")
    assert asked[1]["startTime"] - asked[0]["startTime"] == 86_400_000 and all(p["limit"] == 1 for p in asked)


def test_old_gold_is_flagged():
    now = datetime(2026, 12, 24, 22, 0, tzinfo=timezone.utc)
    assert freshness.old_markets({"key_markets": [{"name": "Gold", "last_day": "2026-12-18"}]}, now) == ["Gold: last value 2026-12-18"]
    assert freshness.old_markets({"key_markets": [{"name": "Gold", "last_day": "2026-12-23"}]}, now) == []


FACTS = {"cryptos": [{"name": "Bitcoin", "change_1d": -0.71, "change_7d": 5.94}, {"name": "Ether", "change_1d": 0.3, "change_7d": 2.2},
                     {"name": "Solana", "change_1d": -1.67, "change_7d": 0.1}, {"name": "BNB", "change_1d": 0.45, "change_7d": 3.6}],
         "key_markets": [{"name": "S&P 500 (the SPY fund)", "change_1d": 0.8, "change_7d": 2.9, "session_day": "2026-12-24"},
                         {"name": "Gold", "change_7d": -0.8}]}


def test_a_script_that_contradicts_its_own_figures_is_sent_back():
    import daily_video as dv
    bad = lambda text: dv.contradictions({"story": {"title": "", "text": text}}, FACTS)      # noqa: E731
    assert bad("No headline explains the modest declines in Bitcoin and Ether prices over the last 24 hours.")
    assert bad("Bitcoin rose 1.4 percent over the last 24 hours.")
    assert bad("Ether gained 0.7 percent on the day.")                   # Bitcoin's number
    assert bad("S&P 500 fell 0.8 percent on Thursday.")
    for fine in ("Bitcoin fell 0.7 percent in the last 24 hours but rose 5.9 percent over the week. Ether gained 0.3 percent on the day "
                 "and 2.2 percent for the week. Solana slipped 1.7 percent while BNB edged up 0.5 percent.",
                 "The S&P 500 rose 0.8 percent in the session of Thursday and 2.9 percent over the week.",
                 "Sentiment stays mixed, with regulatory threats and pockets of ETF resilience.", "Bitcoin fell 1 percent on the day."):
        assert not bad(fine), fine


def test_the_cards_sentence_never_disagrees_with_the_videos_moves():
    import daily_video as dv
    lead = {"why": "Modest declines in Bitcoin and Ether.", "moves": [{"name": "Ether", "change_1d": -0.68}]}
    assert dv.views_at_the_videos_moves({"crypto": {"lead": {**lead, "quiet": True}}}, FACTS)["crypto"]["lead"]["why"] == dv.QUIET_WHY
    assert dv.views_at_the_videos_moves({"crypto": {"lead": lead}}, FACTS)["crypto"]["lead"]["quiet"] is True
    # 28 Dec 2026: "Short Liquidations Spark Crypto Rebound" opened a video in which all five coins fell. The headline goes too.
    assert dv.top_story(dv.views_at_the_videos_moves({"crypto": {"lead": lead}}, FACTS)) is None
    same = {**lead, "moves": [{"name": "Bitcoin", "change_1d": -1.6}]}
    assert dv.views_at_the_videos_moves({"crypto": {"lead": same}, "stock": None}, FACTS)["crypto"]["lead"]["why"] == lead["why"]


def test_a_video_with_wrong_figures_is_never_posted(monkeypatch):
    import sys

    import social_post as sp
    class _R:
        status_code, text = 200, "x"
        def json(self):
            return {"2026-12-27": {"made_at": "m1", "presenter": "The Captain"}}
    sent, stopped = [], []
    monkeypatch.setattr(sp, "_get", lambda path: _R())
    monkeypatch.setattr(sp, "PLATFORMS", {"x": lambda *a: sent.append(a) or "posted"})
    monkeypatch.setattr(sp, "claim", lambda day: sent.append("claimed") or True)
    monkeypatch.setattr(sp, "stop", lambda *a: stopped.append(a))
    monkeypatch.setattr(sp, "wrong_figures", lambda day: "DAILY VIDEO: PROBLEM, Bitcoin told +1.4%, was -0.7%")
    monkeypatch.setattr(sys, "argv", ["social_post.py", "--day", "2026-12-27", "--claim"])
    assert sp.main() == 1 and not sent and stopped[0][:2] == ("2026-12-27", "m1")


def test_only_a_real_mismatch_stops_the_post():
    import social_post as sp
    assert sp.wrong_figures("d", lambda d: "DAILY VIDEO: PROBLEM, x") and not sp.wrong_figures("d", lambda d: "DAILY VIDEO: ok")
    assert not sp.wrong_figures("d", lambda d: "DAILY VIDEO: not read (Timeout)")


def test_the_code_writes_the_coin_and_share_sentences():
    import daily_video as dv
    coins = [{"name": "Bitcoin", "change_1d": -0.37, "change_7d": 6.08, "latest_price": 49268.46, "as_of": "x"},
             {"name": "Ether", "change_1d": 0.37, "change_7d": 2.37}, {"name": "Solana", "change_1d": -1.31}, {"name": "XRP", "change_1d": -1.05},
             {"name": "BNB", "change_1d": 0.63}]
    said = dv.crypto_words(coins)
    assert said == ("Bitcoin fell 0.4 percent over the last 24 hours, to about 49,300 dollars. Over the week it rose 6.1 percent. "
                    "Ether rose 0.4 percent on the day, and over the week it rose 2.4 percent. On the day, Solana fell 1.3 percent, "
                    "XRP fell 1.1 percent and BNB rose 0.6 percent.") or "XRP fell 1.0 percent" in said
    assert dv.crypto_words([{"name": "Bitcoin"}]) == ""
    assert dv.equity_words([{"name": "S&P 500 (the SPY fund)", "change_1d": 0.8, "change_7d": 2.9, "session_day": "2026-12-24"}, {"name": "Gold"}]) \
        == "The S&P 500 rose 0.8 percent on Thursday, and over the week it rose 2.9 percent."
    assert not dv.contradictions({"crypto": said}, {"cryptos": coins})
    assert dv.contradictions({"crypto": "Solana slipped while XRP and BNB edged higher."}, {"cryptos": coins})


def test_every_section_made_of_figures_is_written_by_the_code():
    """27 Dec 2026: the AI said the dollar rose in a week it fell 0.2%, and XRP edged higher on a day it fell 1%."""
    import daily_video as dv
    facts = {"conditions": {"tide": "slack", "sea": "moderate"}, "tide": ["Slack tide: mixed for 3 trading days."],
             "key_markets": [{"name": "US dollar", "change_7d": -0.22, "unit_of_changes": "percent"}, {"name": "Gold", "change_7d": -0.85},
                             {"name": "Fear index (VIX)", "change_7d": -2.57, "unit_of_changes": "points"}],
             "cryptos": [{"name": "Bitcoin", "change_1d": -0.37, "change_7d": 6.08, "latest_price": 49268.46, "as_of": "x"},
                         {"name": "Solana", "change_1d": -1.31, "as_of": "x"}],
             "events": [{"what": "US stock markets closed (New Year's Day)", "when_utc": "Friday 01 January, all day"}]}
    got = dv.written_by_code(facts, dv.WEEKEND_SECTIONS, None, True)
    assert got["tides"] == ("The Tide is slack, leaning neither way, and has been for 3 trading days. Volatility is normal. Over the week, "
                            "the dollar fell 0.2 percent, gold fell 0.8 percent and the fear index fell 2.6 points.") \
        or "gold fell 0.9 percent" in got["tides"]
    assert got["horizon"] == "Next up: US stock markets closed (New Year's Day), Friday 01 January, all day."
    assert got["headline"] == "Bitcoin Near 49,300 Dollars" and "Solana, which fell 1.3 percent" in got["story"]["text"]
    assert set(got) == {"tides", "crypto", "horizon", "headline", "story"}
    assert "headline" not in dv.written_by_code(facts, dv.WEEKEND_SECTIONS, {"title": "News"}, True)


def test_the_week_starts_on_the_same_day_after_a_holiday():
    """28 Dec 2026: with Christmas shut, "over the week" ran from Thursday 17 December for shares and from Friday 18 for
    gold and the dollar in one video. Both now run from the last close a week before the latest weekday."""
    from datetime import datetime, timezone

    import briefing

    days = ["2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"]
    sunday = datetime(2026, 12, 27, 21, 42, tzinfo=timezone.utc)
    assert days[briefing._week_start(days, sunday)] == "2026-12-18"
    thursday = datetime(2026, 12, 24, 21, 42, tzinfo=timezone.utc)
    assert days[briefing._week_start(days, thursday)] == "2026-12-17"          # an ordinary evening: 5 sessions back
    assert days[briefing._week_start(days, datetime(2027, 1, 20, tzinfo=timezone.utc))] == "2026-12-17"      # late data
    assert briefing._week_start(["", "", ""], sunday) is None


def test_the_forecast_tells_the_index_not_its_fund(monkeypatch):
    import briefing

    asked = []
    monkeypatch.setattr(briefing, "gather", lambda *a, **k: {"watchlist": []})
    monkeypatch.setattr(briefing, "_candle_moves", lambda kind, aid, *a, **k: asked.append(aid) or {})
    try:
        briefing.general_facts(None, load=lambda *a: None)
    except Exception:
        pass                    # only which prices were asked for matters here
    assert "^GSPC" in asked and "^NDX" in asked and "SPY" not in asked


def test_a_coins_week_is_the_7_days_to_its_latest_price():
    """28 Dec 2026, 00:35 UTC: counted in daily closes, "over the week" began 6 days back: Bitcoin +9.0% told, +6.4% true."""
    import pandas as pd

    import briefing

    closes = [46443, 45048, 48034, 47068, 49213, 49907, 49346, 49282, 49100]
    c = pd.DataFrame({"close": closes, "forming": [False] * 8 + [True]}, index=pd.date_range("2026-12-20", periods=9, tz="UTC"))
    at = pd.Timestamp("2026-12-28T00:35:11Z")
    tick = lambda _a: {"last": 49120, "open": 49390, "at": at}
    asked = []
    m = briefing._candle_moves("crypto", "bitcoin", lambda *a: {"candles": c}, ticker=tick, ago=lambda a, t: asked.append(t) or 46178)
    assert m["change_7d"] == 6.37 and asked == [at] and m["week_closes"][0] == 46178 and m["week_days"][0] == "2026-12-21"
    m = briefing._candle_moves("crypto", "bitcoin", lambda *a: {"candles": c}, ticker=tick)      # not readable: the nearest close
    assert m["change_7d"] == 5.76 and len(m["week_closes"]) == 9


def test_the_price_at_a_past_minute():
    import binance_data as bn

    asked = {}
    get = lambda path, params: asked.update(params) or [[0, "46178.5", "0", "0", "0", "0", "0", "0"]]
    assert bn.price_at("BTCUSDT", "2026-12-21T00:35:11Z", get) == 46178.5 and asked["startTime"] == 1797813300000
    assert bn.price_at(None, "2026-12-21", get) is None and bn.price_at("X", "2026-12-21", lambda *a: 1 / 0) is None


def test_only_the_headline_is_a_sea():
    """29 Dec 2026: the video said "Rough seas" and "Sea moderate" on the same screen, and again on the Tide's."""
    import itertools

    import briefing
    import daily_video as dv
    for score, sea, tide, weekend in itertools.product((30, 42, 50, 56, 70), briefing.VOLATILITY, ("in", "slack", "out"), (False, True)):
        facts = {"markets": [{"market": "crypto", "score_0_to_100": score}], "tide": ["Slack tide (mixed) for 4 trading days.", f"Sea state {sea} (x volatility)."],
                 "conditions": {"tide": tide, "sea": sea, "btc_vol_score": 50}, "key_markets": [], "cryptos": [], "events": []}
        w = briefing.weather(facts, weekend)
        day = datetime(2026, 12, 26 if weekend else 29, tzinfo=timezone.utc)
        spec = dv.graphics_data(facts, {"headline": "x"}, day, load=lambda *a, **k: None)
        shown = json.dumps({k: spec[k] for k in ("tide", "weather_word", "news_words")})
        assert not briefing.other_seas(shown, w), (w, shown)
        said = " ".join([dv.tide_words(facts), briefing.plain_general(facts, "east", day), json.dumps(briefing.for_ai(facts))])
        assert not re.search(r"\bsea\b", said, re.I), said
    for page in ("video/daily/forecast.html", "video/shore/design/shore.html"):
        text = (Path(__file__).resolve().parent.parent / page).read_text(encoding="utf-8")
        assert "tide.sea" not in text and '"Sea' not in text and ">Sea " not in text


def test_a_second_sea_is_caught_and_real_news_kept():
    import briefing
    for bad in ("The sea is moderate.", "Seas stay calm across the board.", "Sea state moderate.", "It was calm waters for gold.",
                "Placid waters and clear skies.", "The seas are still calm.", "The sea is very calm.", "The sea has been calm.",
                "The seas are a little calmer.", "The seas have calmed.", "Calm seas return for Bitcoin."):
        assert briefing.other_seas(bad, "rough"), bad
    for good in ("Rough seas this morning, with a heavy swell running.", "And now, the crypto seas.", "Fair winds and following seas.",
                 "Volatility is normal.", "Red Sea shipping remains quiet, so oil fell 2.1%.", "North Sea output was flat.", "North Sea flat.",
                 "Waves of heavy selling hit chips.", "It was anything but calm seas.", "These are no longer calm seas.", "Strait waters remain quiet.", "Not the calmest of seas, I'm told."):
        for w in briefing.WEATHERS[3:]:
            assert not briefing.other_seas(good, w), good


def test_a_second_sea_is_rewritten_never_cut(monkeypatch):
    import ai_providers
    import briefing
    monkeypatch.setattr(ai_providers, "available", lambda p: True)
    monkeypatch.setattr(ai_providers, "app_choice", lambda db, use: "grok")
    facts, day = {"markets": [{"market": "crypto", "score_0_to_100": 42}]}, datetime(2026, 12, 29)
    first = "Gold fell 2% while the sea is moderate.\n\n" + "Oil was flat. " * 40
    asked = []

    def chat(_p, _s, messages, **_k):
        asked.append(messages)
        return (first if len(asked) == 1 else first.replace(" while the sea is moderate", ""), True)
    text, who = briefing.write_general(None, facts, "east", day, chat=chat)
    assert who != "template" and len(asked) == 2 and "Gold fell 2%." in text and "\n" in text
    text, who = briefing.write_general(None, facts, "east", day, chat=lambda *a, **k: (first, True))
    assert who == "template"


def test_the_admiral_never_calls_calm_seas_lively():
    import random

    import daily_video as dv
    for w in ("sunny", "fair", "changeable"):
        assert "sign_crypto" not in dict(dv.captain_clips(w, random.Random(1), False, "admiral"))
    assert "sign_crypto" in dict(dv.captain_clips("rough", random.Random(1), False, "admiral"))
    assert "sign_crypto" in dict(dv.captain_clips("fair", random.Random(1), False, "cap"))


def test_the_plain_story_never_brings_a_second_sea():
    import daily_video as dv
    facts = {"markets": [{"market": "crypto", "score_0_to_100": 30}], "cryptos": [{"name": "Bitcoin", "change_1d": -3.0}], "key_markets": [], "events": []}
    got = dv._template(facts, dv.SECTIONS, {}, {"title": "Calm seas return for Bitcoin", "why": "x"})
    assert "Calm seas" not in json.dumps(got) and "Bitcoin" in got["story"]["text"]
