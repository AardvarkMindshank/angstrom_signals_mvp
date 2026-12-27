"""🎬 The daily forecast video's running order and script plumbing (no rendering here)."""
import json
import random
from datetime import datetime

import daily_video as dv
import pytest
import briefing


@pytest.fixture(autouse=True)
def _no_live_prices(monkeypatch):
    """These tests give their own candles: never ask the exchange (27 Dec 2026: on GitHub they got the real Bitcoin price)."""
    monkeypatch.setattr(briefing, "_day_ticker", lambda asset_id: None)


CAPS = ("welcome", "weather", "sign_story", "sign_tides", "sign_equities", "sign_crypto", "sign_horizon", "signoff")


def _caps(kinds):
    return {k: {"file": f"{k}.mp4", "seconds": 3.0} for k in kinds}


def _narr(kinds):
    return {k: {"file": f"{k}.wav", "seconds": 5.0} for k in kinds}


def test_weekday_order_is_the_tide_the_story_then_each_market_news_first():
    """The Morning Outlook (24 Nov 2026): the Tide, the story of the day, then each market's sentiment card and its
    numbers."""
    segs = dv.timeline(_caps(CAPS), _narr(("date", "tides", "story", "stock_mood", "equities", "crypto_mood", "crypto",
                                           "horizon", "close")))
    kinds = [s["kind"] for s in segs]
    assert kinds[:7] == ["welcome", "date", "weather", "sign_tides", "tides", "sign_story", "story"]
    assert kinds[7:13] == ["sign_equities", "stock_mood", "equities", "sign_crypto", "crypto_mood", "crypto"]
    assert kinds[-2:] == ["signoff", "close"]
    assert all(b["start"] > a["end"] for a, b in zip(segs, segs[1:]))


def test_weekend_drops_equities_and_greets_the_weekend():
    day = datetime(2026, 11, 21)                       # a Saturday
    assert day.weekday() == 5 and "equities" not in dv.sections_for(day)
    clips = dict(dv.captain_clips("stormy", random.Random(1), weekend=True))
    assert "sign_equities" not in clips and clips["welcome"].startswith("cap_welcome_weekend_")
    narr = {k: v for k, v in _narr(("date", "story", "tides", "crypto", "horizon", "close")).items()}
    segs = dv.timeline(_caps(clips), narr)
    assert "equities" not in [s["kind"] for s in segs] and "sign_equities" not in [s["kind"] for s in segs]
    assert "stock markets are shut" in dv.system_prompt(dv.sections_for(day), True)


def test_template_story_picks_the_biggest_mover():
    facts = {"key_markets": [{"name": "S&P 500 (the SPY fund)", "change_1d": -0.5}],
             "cryptos": [{"name": "Bitcoin", "change_1d": 1.0}, {"name": "Solana", "change_1d": -6.2}]}
    out = dv._template(facts)
    assert out["story"]["asset"] == "Solana" and "6.2" in out["story"]["text"]


def test_ai_sections_need_a_story():
    reply = json.dumps({"headline": "h", "story": {"title": "t", "text": "x y", "asset": "Bitcoin"},
                        "tides": "a", "equities": "b", "crypto": "c", "horizon": "d",
                        "stock_mood": "s", "crypto_mood": "m"})

    class DB:
        pass

    import ai_providers
    old = ai_providers.available, ai_providers.app_choice
    ai_providers.available, ai_providers.app_choice = (lambda p: True), (lambda db, use: "grok")
    try:
        got, who = dv.write_sections(DB(), {}, chat=lambda *a, **k: (reply, True))
        assert who == "grok" and got["story"]["asset"] == "Bitcoin"
        assert got["stock_mood"] == "s" and got["crypto_mood"] == "m"
        bad = json.dumps({"headline": "h", "tides": "a", "equities": "b", "crypto": "c", "horizon": "d"})
        got, who = dv.write_sections(DB(), {"cryptos": [{"name": "Ether", "change_1d": 3.0}]},
                                     chat=lambda *a, **k: (bad, True))
        assert who == "template" and got["story"]["asset"] == "Ether"
    finally:
        ai_providers.available, ai_providers.app_choice = old


def test_fear_index_rises_are_bad_news():
    facts = {"key_markets": [{"name": "Fear (VIX)", "value": 29.0, "change_7d": 9.0, "unit_of_changes": "points"},
                             {"name": "Gold", "value": 3500.0, "change_7d": -8.0}], "cryptos": []}
    spec = dv.graphics_data(facts, {"headline": "h", "story": {"title": "t", "asset": "Gold"}}, datetime(2026, 11, 20),
                            load=lambda *a: {"candles": None})
    inv = {c["name"]: c["inverse"] for c in spec["currents"]}
    assert inv == {"Fear (VIX)": True, "Gold": False}
    assert spec["story"]["asset"]["name"] == "Gold" and spec["story"]["asset"]["value"] == 3500.0


def test_presenter_is_a_weighted_daily_surprise_with_the_captain_as_fallback(tmp_path):
    from datetime import timedelta

    days = [datetime(2026, 1, 1) + timedelta(days=i) for i in range(2000)]
    assert {dv.presenter_for(d, tmp_path) for d in days} == {"cap"}       # nobody else's clips yet: the captain
    (tmp_path / "mate_signoff_1_1.mp4").write_bytes(b"")
    assert {dv.presenter_for(d, tmp_path) for d in days[:200]} == {"cap"}  # one clip is not a set
    for who in ("mate", "nav", "deck", "cat", "cook", "rat", "admiral"):
        for line in dv.SET_LINES:
            (tmp_path / f"{who}_{line}_1_1.mp4").write_bytes(b"")
    picks = [dv.presenter_for(d, tmp_path) for d in days]
    share = {w: picks.count(w) / len(picks) for w in dv.CHANCES}
    for who, chance in dv.CHANCES.items():
        assert abs(share[who] - chance) < 0.04, (who, share[who])
    assert dv.presenter_for(days[5], tmp_path) == dv.presenter_for(days[5], tmp_path)   # a re-made day keeps it
    assert dv.presenter_for(days[5], tmp_path, override="deck") == "deck"
    clips = dict(dv.captain_clips("fair", random.Random(2), who="deck"))
    assert all(c.startswith("deck_") for c in clips.values())


def test_easter_and_special_guests(tmp_path):
    assert dv.easter(2027) == (3, 28) and dv.easter(2026) == (4, 5)
    xmas = datetime(2026, 12, 25)
    assert dv.guest_for(xmas, {}, tmp_path) is None                     # no Father Christmas clips yet
    for k in ("welcome", "signoff"):
        (tmp_path / f"santa_{k}_1_1.mp4").write_bytes(b"")
    assert dv.guest_for(xmas, {}, tmp_path) == "santa"
    fed = {"events": [{"what": "Fed · December meeting", "when_utc": "Wednesday 09 December, 19:00"}]}
    assert dv.guest_for(datetime(2026, 12, 9), fed, None) == "neptune"
    assert dv.guest_for(datetime(2026, 12, 8), fed, None) is None
    assert dv.guest_for(datetime(2027, 3, 28), {}, None) == "bunny"


def test_cameo_titles_reach_the_badge():
    caps = _caps(CAPS)
    caps["welcome"]["title"] = "Father Christmas"
    segs = dv.timeline(caps, _narr(("date", "story", "tides", "equities", "crypto", "horizon", "close")))
    assert segs[0]["title"] == "Father Christmas" and "title" not in segs[2]


def test_the_cat_only_with_a_whole_set(tmp_path):
    for line in dv.SET_LINES:
        (tmp_path / f"cat_{line}_1_1.mp4").write_bytes(b"")
    days = [datetime(2027, 1, d) for d in range(1, 32)] + [datetime(2027, 2, d) for d in range(1, 29)]
    cats = sum(dv.presenter_for(d, tmp_path) == "cat" for d in days)
    assert 0 < cats < 15                                                  # now and then, not every day


def test_pick_look_uses_a_second_look_only_when_it_exists(tmp_path):
    import random
    import daily_video as dv
    (tmp_path / "neptune_welcome_1_1.mp4").write_bytes(b"x")
    assert dv.pick_look(tmp_path, "neptune_welcome_1_1.mp4", random.Random(1)) == "neptune_welcome_1_1.mp4"
    (tmp_path / "neptune_welcome_1_2.mp4").write_bytes(b"x")
    seen = {dv.pick_look(tmp_path, "neptune_welcome_1_1.mp4", random.Random(i)) for i in range(20)}
    assert seen == {"neptune_welcome_1_1.mp4", "neptune_welcome_1_2.mp4"}
    assert dv.pick_look(None, "cap_welcome_1_1.mp4", random.Random(1)) == "cap_welcome_1_1.mp4"


def test_video_due_after_the_asia_edition_and_only_once(monkeypatch):
    from datetime import datetime, timezone

    import briefing
    import daily_video as dv
    import run_briefings as rb
    now = datetime(2026, 11, 21, 22, 0, tzinfo=timezone.utc)          # after the 21:30 UTC Asia & Europe edition
    _at, eid = briefing.edition_slot("east", now)
    monkeypatch.setattr(rb, "_meta", lambda db, token: {})
    assert dv.video_due(None, now) == ""                                 # the forecast isn't made yet
    monkeypatch.setattr(rb, "_meta", lambda db, token: {eid: {"made_at": now.isoformat()}})
    monkeypatch.setattr(dv, "videos_meta", lambda db: {})
    assert dv.video_due(None, now) == eid[:10]
    monkeypatch.setattr(dv, "videos_meta", lambda db: {eid[:10]: {}})
    assert dv.video_due(None, now) == ""


def test_figures_cover_the_same_week_and_the_mood_matches_the_app():
    """Feedback 23 Nov 2026: the line is the last 7 days (hourly), a share's week is 5 trading days, and the mood
    gauge shows the app's -100..+100 number and words."""
    import pandas as pd

    import briefing

    asked = []

    def load(kind, aid, interval, rng):
        asked.append((interval, rng))
        return {"candles": pd.DataFrame({"close": [float(i) for i in 1 + pd.RangeIndex(20)], "forming": False})}
    # The line is the week's daily closes, the same ones its changes come from: 8 days for a coin, 6 sessions for a
    # share (24 Nov 2026).
    assert dv._spark(load, "crypto", "bitcoin") == [13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0]
    assert asked == [("1D", "3M")]
    assert len(dv._spark(load, "equity", "SPY")) == 6
    closes = list(range(100, 110))                     # 10 daily closes
    daily = lambda *a: {"candles": pd.DataFrame({"close": [float(c) for c in closes], "forming": False})}  # noqa: E731
    assert briefing._candle_moves("equity", "SPY", daily)["change_7d"] == round((109 / 104 - 1) * 100, 2)
    assert briefing._candle_moves("crypto", "bitcoin", daily)["change_7d"] == round((109 / 102 - 1) * 100, 2)
    assert briefing.news_mood(43) == {"news_mood": -14, "news_mood_words": "mildly bearish"}
    assert briefing.mood_line({"market": "crypto", **briefing.news_mood(43)}) == \
        "News about the crypto market reads mildly bearish, minus 14 on a scale of minus 100 to plus 100."
    facts = {"markets": [{"market": "crypto", "score_0_to_100": 43, **briefing.news_mood(43)}], "cryptos": []}
    spec = dv.graphics_data(facts, {"headline": "h", "story": {}}, datetime(2026, 11, 23), load=load)
    assert spec["crypto_mood"] == {"value": -14, "words": "mildly bearish"}
    assert "score_0_to_100" not in str(briefing.for_ai(facts)["markets"])


def test_moves_name_their_session_and_today_is_sent_back():
    """Feedback 23 Nov 2026: on a Monday morning the S&P 500's move is Friday's, never "today"."""
    from datetime import timezone

    import ai_providers
    import briefing

    monday = datetime(2026, 11, 23, 1, 0, tzinfo=timezone.utc)
    assert briefing.one_day_covers("equity", "2026-11-20", monday) == \
        "the US trading session of Friday 20 November (not today)"
    assert "all of Sunday UTC" in briefing.one_day_covers("crypto", None, monday)
    assert briefing.move_span({"session_day": "2026-11-20"}) == "on Friday"
    assert briefing.move_span({"name": "Bitcoin"}) == "over the last 24 hours"
    assert briefing.session_word("2026-11-20") == "Fri"

    good = {"headline": "Up on Friday", "story": {"title": "t", "text": "Ether rose over the last 24 hours.", "asset": ""},
            "tides": "x", "equities": "On Friday the S&P 500 rose.", "crypto": "y", "horizon": "z",
            "stock_mood": "n", "crypto_mood": "m"}
    bad = {**good, "equities": "The S&P 500 is up today."}
    replies = [json.dumps(bad), json.dumps(good)]
    old = ai_providers.available, ai_providers.app_choice
    ai_providers.available, ai_providers.app_choice = (lambda p: True), (lambda db, k: "grok")
    try:
        got, who = dv.write_sections(None, {}, chat=lambda *a, **k: replies.pop(0))
        assert who != "template" and got["equities"] == "On Friday the S&P 500 rose." and not replies
    finally:
        ai_providers.available, ai_providers.app_choice = old


def test_the_admiral_comes_on_big_days_and_the_new_crew_moves(tmp_path):
    """23 Nov 2026: the Admiral is likelier on CPI and jobs-report days; the Cook's galley sways, the Rat's candle
    flickers; the Rat's candlelit tag follows his sign-off."""
    from datetime import timedelta

    for who in ("mate", "nav", "deck", "cat", "cook", "rat", "admiral"):
        for line in dv.SET_LINES:
            (tmp_path / f"{who}_{line}_1_1.mp4").write_bytes(b"")
    days = [datetime(2026, 1, 1) + timedelta(days=i) for i in range(600)]
    cpi = lambda d: {"events": [{"what": "CPI (inflation)", "when_utc": d.strftime("%A %d %B, 13:30")}]}   # noqa: E731
    share = sum(dv.presenter_for(d, tmp_path, facts=cpi(d)) == "admiral" for d in days) / len(days)
    assert 0.3 < share < 0.5
    assert sum(dv.presenter_for(d, tmp_path) == "admiral" for d in days) / len(days) < 0.07
    assert "rotate=" in dv.clip_effect("cook_welcome_1_1.mp4", 600, 812)
    assert "eq=brightness" in dv.clip_effect("ratd_tag_1_1.mp4", 600, 812)
    assert "rotate" not in dv.clip_effect("admiral_welcome_1_1.mp4", 600, 812)
    assert dv.clip_effect("nav_signoff_1_1.mp4", 600, 812).startswith("crop=iw*0.72")       # above the wheel
    caps = {k: {"file": f"{k}.mp4", "seconds": 2.0} for k in ("welcome", "weather", "signoff", "tag")}
    narr = {k: {"file": f"{k}.wav", "seconds": 2.0} for k in ("date", "close")}
    kinds = [s["kind"] for s in dv.timeline(caps, narr)]
    assert kinds.index("tag") == kinds.index("signoff") + 1 and kinds[-1] == "close"


def test_speech_seconds_cuts_a_silent_tail(tmp_path):
    """A presenter clip padded with silent mouth movement ends shortly after the last word."""
    import subprocess
    clip = tmp_path / "admiral_signoff_1_1.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=64x64:d=5",
                    "-f", "lavfi", "-i", "sine=f=300:d=3", "-af", "apad=whole_dur=5", "-t", "5",
                    "-c:v", "libx264", "-c:a", "aac", str(clip)], check=True)
    secs = dv.speech_seconds(clip)
    assert 3.0 < secs < 3.6


def test_speech_seconds_keeps_a_clip_that_talks_to_the_end(tmp_path):
    import subprocess
    clip = tmp_path / "cap_welcome_1_1.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=64x64:d=3",
                    "-f", "lavfi", "-i", "sine=f=300:d=3", "-t", "3", "-c:v", "libx264", "-c:a", "aac", str(clip)],
                   check=True)
    assert abs(dv.speech_seconds(clip) - dv.duration(clip)) < 0.01


def test_bloopers_rare_and_the_rat_never_with_the_cat():
    from datetime import timedelta
    start = datetime(2027, 1, 1)
    sections = {"story": {}, "tides": {}, "equities": {}, "crypto": {}}
    picks = [dv.blooper_for(start + timedelta(days=i), "cap", None, sections) for i in range(1000)]
    share = sum(p is not None for p in picks) / len(picks)
    assert 0.06 < share < 0.14
    assert all(p["after"] in dv.BLOOPER_AFTER for p in picks if p)
    cat_days = [dv.blooper_for(start + timedelta(days=i), "cat", None, sections) for i in range(400)]
    assert all(p["file"] in ("blooper_cat_chase_1.mp4", "blooper_cook_wave_1.mp4") for p in cat_days if p)


def test_blooper_plays_between_sections_and_the_cook_reveal_at_the_end():
    caps = {k: {"file": f"cook_{k}.mp4", "seconds": 2.0} for k in ("welcome", "weather", "sign_story", "sign_tides",
                                                                  "sign_crypto", "sign_horizon", "signoff")}
    caps["reveal"] = {"file": dv.COOK_REVEAL, "seconds": 5.0}
    caps["blooper"] = {"file": "blooper_rat_pocket_1.mp4", "seconds": 5.0, "after": "tides", "title": "Blooper",
                       "caption": ["Outtake", "Meanwhile, in the galley"]}
    narr = {k: {"file": f"{k}.wav", "seconds": 3.0} for k in ("date", "story", "tides", "crypto", "horizon", "close")}
    kinds = [s["kind"] for s in dv.timeline(caps, narr)]
    assert kinds[kinds.index("tides") + 1] == "blooper"
    assert kinds[-2:] == ["reveal", "close"]
    seg = next(s for s in dv.timeline(caps, narr) if s["kind"] == "blooper")
    assert seg["title"] == "Blooper" and seg["caption"][0] == "Outtake"


def test_wave_bloopers_only_in_rough_weather():
    from datetime import timedelta
    sections = {"story": {}, "tides": {}, "crypto": {}}
    calm = [dv.blooper_for(datetime(2027, 1, 1) + timedelta(days=i), "cap", None, sections, "sunny") for i in range(400)]
    assert not any(p and "wave" in p["file"] for p in calm)
    rough = [dv.blooper_for(datetime(2027, 1, 1) + timedelta(days=i), "cap", None, sections, "stormy") for i in range(400)]
    assert any(p and "wave" in p["file"] for p in rough)


def _report(score, lead=None, summary="Headlines are about Nvidia. Readings show fear."):
    return {"ok": True, "score": score, "summary": summary, "lead": lead,
            "headlines": [{"title": "Nasdaq jumps 7%", "source": "FT", "score": 95}],
            "gauges": [{"items": [{"name": "CBOE VIX", "value": "26.62", "detail": "Down 9.27 points", "score": 55},
                                  {"name": "Old", "value": "1", "score": 50, "stale": True}]}]}


def test_the_cards_are_read_as_the_app_shows_them_and_the_bigger_story_leads():
    stock_lead = {"title": "Nasdaq jumps 7% as Nvidia shares soar", "source": "FT", "why": "Huang is back.",
                  "moves": [{"name": "S&P 500", "change_1d": 4.71}, {"name": "Nasdaq 100", "change_1d": 7.0}]}
    crypto_lead = {"title": "Bitcoin ETF exodus", "source": "Bloomberg", "why": "Money left the funds.",
                   "moves": [{"name": "Bitcoin", "change_1d": 0.0}, {"name": "Ether", "change_1d": -0.79}]}
    views = {"stock": dv.mood_view(_report(61, stock_lead)), "crypto": dv.mood_view(_report(41, crypto_lead))}
    v = views["stock"]
    assert v["score"] == 22 and v["words"] == "bullish" and v["summary"] == "Headlines are about Nvidia."
    assert [r["name"] for r in v["readings"]] == ["CBOE VIX"]                 # out-of-date readings left out
    assert dv.top_story(views)["market"] == "stock"
    assert dv.top_story(views, weekend=True)["market"] == "crypto"           # stocks are shut at weekends
    quiet = {"stock": dv.mood_view(_report(50, {"quiet": True, "why": "Nothing."})), "crypto": None}
    assert dv.top_story(quiet) is None
    assert dv.mood_view(None) is None


def test_every_number_in_the_script_must_be_the_apps():
    known = dv.known_numbers({"change_1d": 4.71, "price": 60354.2, "readings": [{"value": "26.62",
                                                                                 "detail": "Down 9.27 points"}],
                              "score": 22, "event": "Friday 04 December, 13:30", "change_7d": -2.39})
    ok = ("The S&P 500 rose 4.7 percent on Monday, about 5 percent, and Bitcoin sits near 60,354 dollars, or 60.4 "
          "thousand. The VIX fell 9.3 points to 26.6. Plus 22, bullish. Down 2.4 percent this week. Jobs on the 4th "
          "of December at 13:30, in 2026.")
    assert dv.unknown_numbers(ok, known) == []
    assert dv.unknown_numbers("The Nasdaq rose 8.3 percent and Bitcoin hit 70,000 dollars.", known) == ["8.3", "70,000"]


def test_a_number_not_in_the_apps_data_is_sent_back_then_that_section_is_the_template():
    import ai_providers

    base = {"headline": "Up", "story": {"title": "t", "text": "Stocks rose 4.7 percent on Monday.", "asset": ""},
            "tides": "x", "stock_mood": "Plus 22.", "equities": "e", "crypto_mood": "m", "crypto": "c", "horizon": "z"}
    wrong = {**base, "stock_mood": "Plus 22, with the Nasdaq up 9.9 percent."}
    facts = {"key_markets": [{"name": "S&P 500 (the SPY fund)", "value": None, "change_1d": 4.71,
                              "session_day": "2026-11-23"}], "cryptos": []}
    views = {"stock": dv.mood_view(_report(61)), "crypto": None}
    old = ai_providers.available, ai_providers.app_choice
    ai_providers.available, ai_providers.app_choice = (lambda p: True), (lambda db, k: "grok")
    try:
        replies = [json.dumps(wrong), json.dumps(base)]
        got, who = dv.write_sections(None, facts, chat=lambda *a, **k: replies.pop(0), views=views)
        assert who == "grok" and not replies
        assert got["equities"] == "The S&P 500 rose 4.7 percent on Monday."      # the figures' sentences are the code's (27 Dec 2026)
        got, who = dv.write_sections(None, facts, chat=lambda *a, **k: json.dumps(wrong), views=views)
        assert who == "grok (partly template)" and got["stock_mood"] != wrong["stock_mood"]
    finally:
        ai_providers.available, ai_providers.app_choice = old


def test_the_crew_skip_their_first_story_line_now_the_tide_comes_first():
    clips = dict(dv.captain_clips("rough", random.Random(3), who="mate"))
    assert clips["sign_story"] == "mate_sign_story_2_1.mp4"
    order = [k for k, _ in dv.captain_clips("rough", random.Random(3), who="mate")]
    assert order.index("sign_tides") < order.index("sign_story")


def test_the_close_asks_people_to_join_the_beta():
    assert "marketnavi.ai" in dv.CTA_WORDS and "dot A-I." in dv.CTA_SPOKEN and "listen to or read" in dv.CTA_SPOKEN
    assert dv.CLOSE_VOICE == "bf_emma"


def test_a_faint_hum_after_the_last_word_is_cut_too(tmp_path):
    """24 Nov 2026: the Deckhand's lips moved on after his sign-off, over a faint hum rather than silence."""
    import subprocess

    clip = tmp_path / "hum.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=220:duration=2", "-f", "lavfi",
                    "-i", "anoisesrc=amplitude=0.004:duration=2", "-filter_complex",
                    "[0:a]volume=0.8[a];[a][1:a]concat=n=2:v=0:a=1[o]", "-map", "[o]", "-c:a", "aac", str(clip)],
                   check=True)
    assert 1.9 < dv.speech_seconds(clip) < 2.6                      # the 2 s of voice and the short tail


def test_numbers_said_in_words_are_checked_too():
    """24 Nov 2026: the script said "four point seven percent" in words, which a digits-only check never saw."""
    text = ("Nasdaq jumped nearly seven percent and the S&P rose four point seven percent; minus twenty five; "
            "sixty thousand four hundred dollars; one regulatory note; the twenty-fourth of November.")
    assert dv.digits_for_words(text) == ("Nasdaq jumped nearly 7 percent and the S&P rose 4.7 percent; minus 25; "
                                         "60400 dollars; one regulatory note; the twenty-fourth of November.")
    known = dv.known_numbers({"a": 7.0, "b": 4.71, "c": -25, "d": 60400})
    assert dv.script_numbers_problems({"x": text}, known) == {}
    # 11 Dec 2026: said as shown on screen, so a price rounded further than the screen's is caught
    assert dv.script_numbers_problems({"x": text}, dv.known_numbers({"a": 7.0, "b": 4.71, "c": -25, "d": 60354})) == {"x": ["60400"]}
    assert dv.script_numbers_problems({"x": "about sixty thousand four hundred dollars"}, dv.known_numbers({"d": 60354})) == {}
    assert dv.script_numbers_problems({"x": "It rose nine point nine percent."}, known) == {"x": ["9.9"]}


def test_scale_words_and_dotted_times_pass_the_number_check():
    known = dv.known_numbers("Record $4.7 Billion as Bitcoin falls below $60,000")
    out = {"story": "ETF outflows hit a record 4.7 billion dollars.", "horizon": "Jobs data at 13.30 UTC."}
    assert dv.script_numbers_problems(out, known) == {}
    assert dv.script_numbers_problems({"story": "Outflows of 9.9 billion dollars."}, known) == {"story": ["9.9"]}


def test_a_failing_section_keeps_the_rest_of_the_ai_script():
    good = {"headline": "Bitcoin slips under 60,000", "story": {"title": "t", "text": "Outflows hit 4.7 billion dollars.",
            "asset": ""}, "tides": "The Tide is going out.", "equities": "Stocks were mixed.",
            "crypto": "Bitcoin fell 2.4 percent over the last 24 hours.", "horizon": "Jobs data on Friday."}
    bad_story = dict(good, story={"title": "t", "text": "Outflows hit 9.9 billion dollars.", "asset": ""})
    replies = iter([json.dumps(bad_story)] * 3)
    facts = {"key_markets": [], "cryptos": [{"name": "Bitcoin", "change_1d": -2.4}], "tide": ["The Tide is going out."],
             "events": []}
    story = {"title": "Crypto Market Today, Nov. 24: Bitcoin Falls Below $60,000 as ETF Outflows Hit a Record $4.7 Billion",
             "why": "Record outflows.", "market": "crypto"}
    import ai_providers
    old = ai_providers.available
    ai_providers.available = lambda p: True
    try:
        out, who = dv.write_sections(None, facts, chat=lambda *a, **k: {"text": next(replies)},
                                     sections={"tides": 1, "story": 1, "crypto": 1}, story=story)
    finally:
        ai_providers.available = old
    assert "partly template" in who and out["tides"] == "The Tide is going out."
    assert out["story"]["text"].startswith("Crypto Market Today")          # only the story fell back


def test_template_headline_comes_from_the_story():
    assert dv.story_headline({"title": "Crypto Market Today, Nov. 24: Bitcoin Falls Below $60,000 as ETF Outflows "
                                       "Hit a Record $4.7 Billion"}) == "Bitcoin Falls Below $60,000"
    assert dv.story_headline(None) == dv.GENERIC_HEADLINE


def test_on_the_horizon_has_words_for_every_event_shown():
    from datetime import datetime
    day = datetime(2026, 12, 1)
    assert dv.sections_for(day, 0)["horizon"] == dv.HORIZON_WORDS
    assert dv.sections_for(day, 2)["horizon"] == 2 * dv.HORIZON_WORDS
    assert dv.sections_for(day, 7)["horizon"] == dv.HORIZON_SHOWN * dv.HORIZON_WORDS
    assert "name every one" in dv.system_prompt(dv.sections_for(day, 2), False)


def test_the_cover_still_skips_a_blink(tmp_path):
    import subprocess
    from PIL import Image
    # 16 frames of one look, with a "blink" (a different picture) where the old fixed moment (1.2 s) fell
    for i in range(16):
        Image.new("RGB", (64, 64), (200, 200, 200) if i != 5 else (20, 20, 20)).save(tmp_path / f"in{i:02d}.png")
    clip = tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "6.6667", "-i", str(tmp_path / "in%02d.png"),
                    "-vf", "format=yuv420p", str(clip)], check=True)
    out = dv.typical_frame(clip, tmp_path / "face.jpg", tmp_path / "frames", start=0.0)
    assert sum(Image.open(out).convert("L").getpixel((32, 32)) for _ in [0]) > 150


def test_tide_currents_must_move_the_way_their_week_did():
    km = [{"name": "Gold", "value": 3858, "change_7d": 4.8}, {"name": "Oil", "value": 82.35, "change_7d": -5.3},
          {"name": "US dollar", "value": 105, "change_7d": -0.2}, {"name": "S&P 500 (the SPY fund)", "value": None}]
    assert dv.direction_problems("Gold and oil both falling this week.", km) == ["gold: said falling, +4.8% on the week"]
    assert dv.direction_problems("Gold climbed this week while oil slid.", km) == []
    assert dv.direction_problems("The dollar edged lower.", km) == []          # too small a move to judge


def test_since_yesterday_tells_a_recent_event_with_its_result_from_the_headlines(monkeypatch):
    from datetime import timedelta, timezone
    import macro_calendar

    now = datetime(2026, 12, 10, 2, 0, tzinfo=timezone.utc)
    fed = {"kind": "fomc", "name": "Fed rate decision", "tier": 2, "at": now - timedelta(hours=8)}
    old = {"kind": "cpi", "name": "CPI inflation", "tier": 2, "at": now - timedelta(days=5)}
    soon = {"kind": "cpi", "name": "CPI inflation", "tier": 2, "at": now + timedelta(hours=11)}
    monkeypatch.setattr(macro_calendar, "events", lambda: [old, fed, soon])

    class Q:
        def __init__(self, rows): self.rows = rows
        def select(self, *a): return self
        def gte(self, c, v): self.rows = [r for r in self.rows if r[c] >= v]; return self
        def order(self, *a, **k): return self
        def limit(self, n): return self
        def execute(self): return type("R", (), {"data": self.rows})()

    stories = [{"title": "Fed holds rates at 3.75%, Powell signals patience", "outlets": 12, "first_seen": "2026-12-09T19:30:00+00:00"},
               {"title": "Bitcoin climbs back above $50,000", "outlets": 20, "first_seen": "2026-12-09T20:00:00+00:00"},
               {"title": "Fed chatter ahead of the decision", "outlets": 30, "first_seen": "2026-12-09T10:00:00+00:00"}]
    db = type("D", (), {"table": lambda self, n: Q(list(stories))})()
    import briefing
    got = briefing.recent_events(db, now)
    assert len(got) == 1 and got[0]["what"] == "Fed rate decision"
    assert got[0]["headlines"] == ["Fed holds rates at 3.75%, Powell signals patience"]      # after the event only
    plain = dv._template({"recent_events": got}, {"since": 22})
    assert "Fed rate decision" in plain["since"] and "Powell" in plain["since"]


def test_presenter_chances_come_from_admin_settings():
    """23 Dec 2026: Admin › Crew sets the presenter chances (app_settings "crew_chances"); bad or missing values fall
    back to the defaults, and a presenter set to 0 is never drawn."""
    class Q:
        def __init__(self, rows): self.rows = rows
        def select(self, *_): return self
        def eq(self, *_): return self
        def limit(self, *_): return self
        def execute(self): return type("R", (), {"data": self.rows})()
    class DB:
        def __init__(self, rows): self.rows = rows
        def table(self, _): return Q(self.rows)
    got = dv.crew_chances(DB([{"value": {"weights": {"mate": 60, "nav": 40, "bogus": 5}}}]))
    assert got["mate"] == 60 and got["cap"] == 0 and "bogus" not in got
    assert dv.crew_chances(DB([])) == dv.CHANCES
    assert dv.crew_chances(DB([{"value": {"weights": {"mate": "x"}}}])) == dv.CHANCES
    from datetime import datetime, timedelta
    days = [datetime(2027, 1, 1) + timedelta(days=i) for i in range(200)]
    assert {dv.presenter_for(d, None, chances={"mate": 1, "cap": 0}) for d in days} == {"mate"}
