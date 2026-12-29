from datetime import datetime, timezone
from pathlib import Path

import briefing
import briefing_audio
import pytest


@pytest.fixture(autouse=True)
def _no_live_prices(monkeypatch):
    """These tests give their own candles: never ask the exchange (27 Dec 2026: on GitHub they got the real Bitcoin price)."""
    monkeypatch.setattr(briefing, "_day_ticker", lambda asset_id: None)



def test_settings_defaults_and_cleaning():
    b = briefing.settings_of({"digest_tz": "Asia/Bangkok", "briefing": {"minutes": 7, "sections": ["bogus", "events"],
                                                                         "voice": "nope", "hour": 30}})
    assert b["zone"] == "Asia/Bangkok" and b["minutes"] == 5 and b["sections"] == ["events"]
    assert b["voice"] == "bf_emma" and b["hour"] == 23 and b["on"] is True


def test_due_by_hour_in_the_members_zone_and_on_request():
    now = datetime(2026, 11, 20, 23, 30, tzinfo=timezone.utc)            # 06:30 in Bangkok on the 21st
    s = {"briefing": {"on": True, "hour": 6, "zone": "Asia/Bangkok", "token": "x"}}
    assert briefing.due(s, now)
    assert not briefing.due({**s, "briefing_state": {"made": "2026-11-21"}}, now)
    assert not briefing.due({"briefing": {**s["briefing"], "hour": 7}}, now)
    assert briefing.due({"briefing": {"on": False}, "briefing_state": {"requested": "2026-11-21T00:00:00"}}, now)


def test_watch_assets_picks_and_caps():
    prefs = {"crypto_watchlist": {"bitcoin": "Bitcoin", "solana": "Solana"}, "stock_watchlist": {"AAPL": "Apple"}}
    assert [a[1] for a in briefing.watch_assets(prefs, [])] == ["bitcoin", "solana", "AAPL"]
    assert [a[1] for a in briefing.watch_assets(prefs, ["Stock|AAPL"])] == ["AAPL"]


def test_prompt_keeps_section_order_and_skips_empty_ones():
    b = briefing.settings_of({"briefing": {"sections": ["events", "markets", "funnels"], "minutes": 2}})
    facts = {"markets": [{"market": "crypto", "score_0_to_100": 40, "summary": "Fear."}], "events": [], "funnels": []}
    system, messages = briefing.prompt(facts, b, datetime(2026, 11, 20))
    assert "about 300 words" in system and "shipping forecast" in system
    assert '"sections_in_order": ["markets"]' in messages[0]["content"]


def test_plain_script_and_cleaning():
    facts = {"markets": [{"market": "crypto", "score_0_to_100": 41.6, "summary": "Cautious."}],
             "watchlist": [{"name": "Bitcoin", "change_1d": -2.34, "news_sentiment_0_to_100": 38}],
             "events": [{"what": "Fed rate decision", "when_utc": "Wednesday 10 December, 19:00"}]}
    text = briefing.plain_script(facts, briefing.settings_of({}), datetime(2026, 11, 20))
    assert text.startswith("This is the MarketNavi Morning Outlook for Friday 20 November")
    assert "-2.3 percent" in text and "not advice" in text
    assert briefing.clean("**Hi** 🚀 see https://x.y #now") == "Hi see now"


def test_script_falls_back_without_an_ai(monkeypatch):
    import ai_providers

    monkeypatch.setattr(ai_providers, "available", lambda p: False)
    monkeypatch.setattr(ai_providers, "app_choice", lambda db, use: None)
    text, who = briefing.write_script(None, {"events": [{"what": "CPI", "when_utc": "Tue"}]},
                                      briefing.settings_of({}), datetime(2026, 11, 20))
    assert who == "template" and "CPI" in text


def test_feed_is_valid_rss():
    import xml.etree.ElementTree as ET

    xml = briefing.feed_xml("https://x.supabase.co", "tok", [{"day": "2026-11-20", "label": "Friday 20 November 2026",
                                                              "pub": "Fri, 20 Nov 2026 06:00:00 +0000",
                                                              "url": "https://x/a.mp3", "bytes": 10, "seconds": 120,
                                                              "summary": "A & B"}])
    root = ET.fromstring(xml)
    item = root.find("channel/item")
    assert item.find("enclosure").get("type") == "audio/mpeg" and "A & B" in item.find("description").text


def test_chunks_and_mix_command(tmp_path):
    parts = briefing_audio.chunks("One. " * 200, limit=100)
    assert all(len(p) <= 100 for p in parts) and "".join(parts).count("One.") == 200
    cmd = briefing_audio.mix_command(Path("v.wav"), Path("o.mp3"), 120.0, theme=tmp_path / "none.mp3",
                                     bed=tmp_path / "none.mp3")
    assert "amix=inputs=1" in " ".join(cmd) and cmd[-1] == "o.mp3"


def test_weather_from_market_mood():
    assert briefing.weather({"markets": [{"score_0_to_100": 70}, {"score_0_to_100": 66}]}) == "sunny"
    assert briefing.weather({"markets": [{"score_0_to_100": 30}]}) == "stormy"
    # a scheduled release no longer forces rough weather (11 Dec 2026): the weather follows the readings
    assert briefing.weather({"markets": [{"score_0_to_100": 60}], "tide": ["Storm warning: CPI"]}) == \
        briefing.weather({"markets": [{"score_0_to_100": 60}]})
    assert briefing.weather({}) == "changeable"


def test_script_from_the_ai_reply(monkeypatch):
    import ai_providers

    monkeypatch.setattr(ai_providers, "available", lambda p: True)
    monkeypatch.setattr(ai_providers, "app_choice", lambda db, use: "grok")
    words = "This is the MarketNavi morning forecast. " + "Gold was flat. " * 40
    text, who = briefing.write_script(None, {}, briefing.settings_of({}), datetime(2026, 11, 20),
                                      chat=lambda *a, **k: (words + "\n\nFair winds.", True))
    assert who == "grok" and text.startswith("This is") and not text.startswith("(") and "True" not in text


def test_weather_counts_the_tide_and_the_sea():
    # 20 Dec 2026 (trader review): the backdrop moves the weather one step at most, so mildly bullish news on a
    # Tide going out and a rough sea is changeable, not stormy (ten stormy videos in a row before this).
    today = {"markets": [{"score_0_to_100": 54}, {"score_0_to_100": 55}], "conditions": {"tide": "out", "sea": "rough"}}
    assert briefing.weather(today) == "changeable"
    assert briefing.weather({"markets": [{"score_0_to_100": 46}, {"score_0_to_100": 44}],
                             "conditions": {"tide": "out", "sea": "rough"}}) == "rough"       # mildly bearish news: never lightning
    assert briefing.weather({"markets": [{"score_0_to_100": 61}], "conditions": {"tide": "in", "sea": "calm"}}) == "sunny"
    assert briefing.weather({"markets": [{"score_0_to_100": 38}], "conditions": {"tide": "in", "sea": "calm"}}) == "rough"
    assert briefing.weather({"markets": [{"score_0_to_100": 50}], "conditions": {"tide": "slack", "sea": "moderate"}}) \
        == "changeable"
    # a sea in storm is real stress: no better than rough, but never lightning on its own
    assert briefing.weather({"markets": [{"score_0_to_100": 61}], "conditions": {"sea": "storm"}}) == "rough"
    assert briefing.weather({"markets": [{"score_0_to_100": 61}], "conditions": {"tide": "in", "sea": "storm"}}) == "rough"


def test_weather_uses_the_app_mood_words():
    # the bands are the app's own words: 53 and up mildly bullish (fair), 60 and up bullish (sunny)
    assert briefing.weather({"markets": [{"score_0_to_100": 54}]}) == "fair"
    assert briefing.weather({"markets": [{"score_0_to_100": 60}]}) == "sunny"
    assert briefing.weather({"markets": [{"score_0_to_100": 47}]}) == "changeable"
    assert briefing.weather({"markets": [{"score_0_to_100": 41}]}) == "rough"
    assert briefing.weather({"markets": [{"score_0_to_100": 39}]}) == "stormy"


def test_weekend_weather_is_crypto_only():
    facts = {"markets": [{"market": "stock market", "score_0_to_100": 30}, {"market": "crypto", "score_0_to_100": 54}],
             "conditions": {"tide": "slack", "sea": "rough", "btc_vol_score": 30}}
    r = briefing.weather_reasons(facts, weekend=True)
    assert r == {"weather": "fair", "news": "mildly bullish", "tide": "slack", "sea": "calm", "crypto_sea": True}
    facts["conditions"]["btc_vol_score"] = 99.6     # Bitcoin alone in storm moves nothing (27 Dec 2026) ...
    assert briefing.weather(facts, weekend=True) == "fair"
    facts["markets"][1]["score_0_to_100"] = 70      # ... but rules out sunny
    assert briefing.weather(facts, weekend=True) == "fair"
    facts["markets"][1]["score_0_to_100"] = 54
    assert briefing.weather(facts) == "rough"    # weekdays: both markets (42, mildly bearish) and the rough sea


def test_the_weekend_of_26_and_27_december():
    """Angus, 27 Dec 2026: stormy on a day of ETF inflows, with crypto news at -7 and Bitcoin's swings at an extreme."""
    def told(score):
        return briefing.weather({"markets": [{"market": "crypto", "score_0_to_100": score}],
                                 "conditions": {"tide": "slack", "sea": "moderate", "btc_vol_score": 99.9}}, weekend=True)
    assert told(34.06) == "stormy" and told(46.56) == "rough" and told(48.5) == "changeable"



# ---- the Morning forecast's editions, and the spoken Passage Plan (20 Nov 2026)
from datetime import datetime as _dt, timezone as _tz


def test_edition_slots_date_the_morning_they_serve():
    now = _dt(2026, 11, 20, 22, 0, tzinfo=_tz.utc)               # just after the east edition's time
    at, eid = briefing.edition_slot("east", now)
    assert at == _dt(2026, 11, 20, 21, 30, tzinfo=_tz.utc) and eid == "2026-11-21-east"
    at, eid = briefing.edition_slot("west", now)
    assert at == _dt(2026, 11, 20, 10, 30, tzinfo=_tz.utc) and eid == "2026-11-20-west"


def test_editions_due_once_and_only_within_the_window():
    now = _dt(2026, 11, 20, 22, 0, tzinfo=_tz.utc)
    assert briefing.editions_due({}, now) == [("east", "2026-11-21-east")]      # west's window (8 h) has passed
    assert briefing.editions_due({"2026-11-21-east": {}}, now) == []
    morning = _dt(2026, 11, 20, 10, 45, tzinfo=_tz.utc)
    assert ("west", "2026-11-20-west") in briefing.editions_due({}, morning)


def test_newest_is_by_when_made():
    meta = {"2026-11-21-east": {"made_at": "2026-11-20T21:40:00+00:00"},
            "2026-11-20-west": {"made_at": "2026-11-20T10:40:00+00:00"}}
    assert briefing.newest(meta) == "2026-11-21-east"
    assert briefing.newest({}) == ""


def test_spoken_plan_keeps_the_words_and_says_the_headings():
    body = ("**⚓ Conditions** - Tide going out (risk-defensive), held 6 trading days.\n\n"
            "**🌦️ Weather on the route**\n- CPI on Wed: dollar +2.1%, score 62/100.\n\n"
            "**🔭 Things to watch** - Expectation: the tide holds 5 closes.")
    out = briefing.spoken_plan(body, _dt(2026, 11, 21))
    assert out.startswith("This is your MarketNavi Passage Plan for Saturday 21 November.")
    assert "First, the conditions. Tide going out (risk-defensive), held 6 trading days." in out
    assert "The weather on the route. CPI on Wed: dollar plus 2.1 percent, score 62 out of 100." in out
    assert "Things to watch.  \nExpectation: the tide holds 5 closes." in out
    assert "*" not in out and "⚓" not in out and out.endswith("Fair winds and following seas.")


def test_general_facts_use_candles_when_no_stored_readings():
    import pandas as pd

    class Empty:
        def __getattr__(self, name):
            return self

        def __call__(self, *a, **k):
            return self

        @property
        def data(self):
            return []

        def execute(self):
            return self

    def load(kind, asset_id, interval, rng):
        closes = [100.0] * 7 + [110.0, 121.0]
        return {"candles": pd.DataFrame({"close": closes, "forming": [False] * 9})}

    facts = briefing.general_facts(Empty(), _dt(2026, 11, 20, 22, tzinfo=_tz.utc), load=load)
    names = [a["name"] for a in facts["key_markets"]]
    assert names[:2] == ["S&P 500 (the SPY fund)", "Nasdaq 100 (the QQQ fund)"]
    btc = facts["cryptos"][0]
    assert btc["name"] == "Bitcoin" and btc["change_1d"] == 10.0 and btc["change_7d"] == 21.0


def test_general_prompt_names_the_edition_and_sections():
    facts = {"markets": [{"market": "crypto", "score_0_to_100": 40}], "cryptos": [{"name": "Bitcoin"}],
             "conditions": {}}
    system, msgs = briefing.general_prompt(facts, "west", _dt(2026, 11, 20))
    assert "Americas edition" in system and "Asia" not in system
    assert "the top five coins" in msgs[0]["content"]


def test_digest_lists_the_listen_links():
    import digest

    _, page, plain = digest.render_digest([], [], {"digest_tz": "UTC"}, "https://app",
                                          listen=[("🌍 The Morning Outlook", "https://x/general/a.mp3")])
    assert "https://x/general/a.mp3" in page and "🌍 The Morning Outlook: https://x/general/a.mp3" in plain


def test_tag_line_after_the_sign_off():
    assert briefing.tag_line("general", _dt(2026, 11, 20)) == (
        "That was your daily market briefing for 20 November 2026, brought to you by MarketNavi.")
    assert "Passage Plan briefing for 3 December 2026" in briefing.tag_line("passage", _dt(2026, 12, 3))
    assert briefing.spoken_plan("**⚓ Conditions** - Calm.", _dt(2026, 11, 21)).endswith("Fair winds and following seas.")


def test_morning_plans_made_ahead_only_for_active_pro_and_elite(monkeypatch):
    from datetime import datetime, timezone

    import run_briefings as rb
    now = datetime(2026, 11, 21, 3, 0, tzinfo=timezone.utc)          # 10:00 in Bangkok, after the 6 am default
    zone = {"digest_tz": "Asia/Bangkok"}
    rows = [{"user_id": "pro_active", "settings": dict(zone)}, {"user_id": "pro_away", "settings": dict(zone)},
            {"user_id": "free_active", "settings": dict(zone)},
            {"user_id": "free_asked", "settings": {**zone, "briefing": {"token": "t1"}, "briefing_state": {"requested": "2026-11-21T02:00:00+00:00"}}},
            {"user_id": "pro_off", "settings": {**zone, "briefing": {"on": False}}}]
    plans = {"pro_active": "pro", "pro_away": "elite", "free_active": "free", "free_asked": "free", "pro_off": "pro"}
    saved = []
    monkeypatch.setattr(rb, "_prefs", lambda db: rows)
    monkeypatch.setattr(rb, "_meta", lambda db, token: {})
    monkeypatch.setattr(rb, "recently_active", lambda db, now=None: {"pro_active", "free_active", "free_asked", "pro_off"})
    monkeypatch.setattr(rb, "_save_state", lambda db, uid, s, **ch: saved.append((uid, ch)))
    monkeypatch.setattr(briefing, "plan_of", lambda db, uid: plans[uid])
    got = [p["user_id"] for p in rb.due_rows(None, now)]
    # No on/off switch any more (24 Nov 2026): a Pro member who once switched it off gets it too.
    assert got == ["pro_active", "pro_off"]
    assert any(uid == "pro_active" and ch.get("briefing", {}).get("token") for uid, ch in saved)   # its feed folder
    assert any(uid == "free_asked" and "Pro and Elite" in ch["briefing_state"]["error"] for uid, ch in saved)


def test_the_email_links_only_today_s_passage_plan(monkeypatch):
    """23 Nov 2026: Monday's email linked Sunday's plan. Only the plan for the member's own today is linked."""
    from datetime import datetime, timezone

    store = {"general/episodes.json": {}, "tok/episodes.json": {"2026-11-22": {"made_at": "2026-11-22T06:02:00+00:00"}}}
    monkeypatch.setattr(briefing, "stored_json", lambda db, path: store.get(path.replace(briefing.GENERAL, "general"), {}))
    monkeypatch.setattr(briefing, "personal_allowed", lambda plan: True)
    settings = {"digest_tz": "Asia/Bangkok", "briefing": {"token": "tok"}}
    monday_morning = datetime(2026, 11, 23, 0, 30, tzinfo=timezone.utc)             # 07:30 in Bangkok
    assert briefing.listen_links(None, "https://b", settings, "pro", monday_morning) == []
    sunday_evening = datetime(2026, 11, 22, 12, 0, tzinfo=timezone.utc)
    assert [w for w, _ in briefing.listen_links(None, "https://b", settings, "pro", sunday_evening)] == ["🧭 Your Passage Plan"]


def test_stock_moves_come_from_the_session_they_name(monkeypatch):
    """24 Nov 2026: a lagging stored reading told Friday's fall as Monday's rise day."""
    import pandas as pd

    def gather(*a, **k):
        return {"watchlist": [{"name": "S&P 500 (the SPY fund)", "change_1d": -2.0, "latest_price": 600.0,
                               "change_7d": -5.0}]}

    def load(kind, asset_id, interval, rng):
        idx = pd.date_range("2026-11-11", periods=9, freq="B", tz="America/New_York")
        closes = [100.0] * 7 + [98.0, 101.92]                  # Friday down 2%, Monday up 4%
        return {"candles": pd.DataFrame({"close": closes, "forming": [False] * 9}, index=idx)}

    monkeypatch.setattr(briefing, "gather", gather)
    facts = briefing.general_facts(object(), _dt(2026, 11, 23, 21, 41, tzinfo=_tz.utc), load=load)
    spy = facts["key_markets"][0]
    assert spy["session_day"] == "2026-11-23" and spy["change_1d"] == 4.0


def test_a_session_missing_from_the_daily_candles_comes_from_the_hourly_ones(monkeypatch):
    """24 Nov 2026: at 02:00 UTC Yahoo's daily candles still ended on Friday, so Monday's rebound was missed."""
    import pandas as pd

    def gather(*a, **k):
        return {"watchlist": [{"name": "S&P 500 (the SPY fund)", "change_1d": -2.0, "latest_price": 600.0,
                               "change_7d": -5.0}]}

    def load(kind, asset_id, interval, rng):
        if interval == "1h":
            idx = pd.date_range("2026-11-23 14:30", periods=7, freq="h", tz="UTC")   # Monday's session
            return {"candles": pd.DataFrame({"close": [99.0] * 6 + [103.88], "forming": [False] * 7}, index=idx)}
        idx = pd.date_range("2026-11-10", periods=9, freq="B", tz="UTC")              # ends Friday 20 Nov
        return {"candles": pd.DataFrame({"close": [100.0] * 8 + [98.0], "forming": [False] * 9}, index=idx)}

    monkeypatch.setattr(briefing, "gather", gather)
    facts = briefing.general_facts(object(), _dt(2026, 11, 24, 1, 54, tzinfo=_tz.utc), load=load)
    spy = facts["key_markets"][0]
    assert spy["session_day"] == "2026-11-23" and spy["change_1d"] == 6.0
    # Before Monday's close the hourly bars are not a finished session, so Friday stands.
    facts = briefing.general_facts(object(), _dt(2026, 11, 23, 19, 0, tzinfo=_tz.utc), load=load)
    assert facts["key_markets"][0]["session_day"] == "2026-11-20"



def test_one_account_time_and_zone_from_notifications():
    """24 Nov 2026: the Passage Plan follows the daily summary's time and zone (Settings), ready the hour before."""
    s = briefing.with_account_time({"briefing": {"hour": 6, "zone": "UTC", "on": False}},
                                   {"digest_tz": "Asia/Bangkok", "digest_hour": 8})
    b = briefing.settings_of(s)
    assert b["zone"] == "Asia/Bangkok" and b["hour"] == 7 and b["on"] is True
    assert briefing.settings_of({})["zone"] == "UTC"


def test_spoken_plan_reads_in_paragraphs_and_sounds_the_same():
    import briefing
    from datetime import datetime

    body = ("**🌊 Conditions** - Tide going out.\n**🌦️ Weather on the route** - No events.\n**⛵ Your vessels** - None.\n"
            "**⚠️ Hazards** - Fear high.\n**🔭 Things to watch** - Expectation: A. Expectation: B.")
    out = briefing.spoken_plan(body, datetime(2026, 11, 24))
    assert "\n\nFirst, the conditions." in out and "\n\nHazards." in out and "\n\nThat's your Passage Plan." in out
    assert out.count("  \nExpectation:") == 2 and out.endswith("  \nFair winds and following seas.")
    assert briefing.plan_paragraphs(out) == out
    assert briefing.plan_paragraphs(" ".join(out.split())) == out


def test_dates_are_said_in_full():
    import briefing

    assert briefing.full_dates("Jobs report on 4 Dec, Fed on 9 Dec") == "Jobs report on 4 December, Fed on 9 December"
    assert briefing.full_dates("Fri 4 Dec, 13:30") == "Friday 4 December, 13:30"
    assert briefing.full_dates("Sept 30 and Wed, 25 Nov") == "September 30 and Wednesday, 25 November"
    assert briefing.full_dates("They march on in the sun.") == "They march on in the sun."
    assert "December" in briefing.clean("CPI on 10 Dec.") and "December" in briefing._say_numbers("on 10 Dec")
