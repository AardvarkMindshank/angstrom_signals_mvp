"""🌊 Early sentiment re-reads (early_reread.py) and the stories joining a reading (sentiment.with_stories)."""
from datetime import datetime, timedelta, timezone

import early_reread as er
import sentiment
from tests.test_breaking_news import _Db

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
SYMS = {"BTC": ("Crypto", "bitcoin"), "NVDA": ("Stock", "NVDA")}


def story(sid, outlets, rail="crypto", assets=("BTC",), mins=30, title=None, thread=None, published_mins=None, names=None):
    return {"id": sid, "title": title or f"Story {sid} about markets", "source": "Reuters", "link": "https://x.example",
            "first_seen": (NOW - timedelta(minutes=mins)).isoformat(), "outlets": outlets, "rail": rail, "assets": list(assets),
            "published_at": (NOW - timedelta(minutes=published_mins if published_mins is not None else mins)).isoformat(),
            "thread": thread, "sources": [{"source": n} for n in (names or [])]}


def targets(due):
    return sorted(er.target_name(d["target"]) for d in due)


def test_an_asset_story_on_enough_outlets_sets_off_its_asset_only():
    due = er.plan([story(1, 6)], SYMS, [], {}, NOW.timestamp())
    assert targets(due) == ["Crypto|bitcoin"]          # 6 outlets: not yet a market story


def test_a_wide_story_sets_off_the_market_and_the_asset():
    due = er.plan([story(1, 11)], SYMS, [], {}, NOW.timestamp())
    assert targets(due) == ["Crypto|bitcoin", "market|crypto"]


def test_macro_news_counts_for_both_markets_only_when_very_wide():
    assert targets(er.plan([story(1, 11, rail="macro", assets=())], SYMS, [], {}, NOW.timestamp())) == []
    assert targets(er.plan([story(1, 12, rail="macro", assets=())], SYMS, [], {}, NOW.timestamp())) == ["market|crypto", "market|stock"]


def test_small_old_or_unwatched_stories_set_off_nothing():
    pool = [story(1, 5), story(2, 20, mins=400), story(3, 8, rail="stocks", assets=("AAPL",))]
    assert er.plan(pool, SYMS, [], {}, NOW.timestamp()) == []


def test_the_limits_hold():
    now = NOW.timestamp()
    log = [{"target": "Crypto|bitcoin", "stories": [1], "at": (NOW - timedelta(hours=3)).isoformat()}]
    assert er.plan([story(1, 8)], SYMS, log, {}, now) == []                        # same story: once
    assert targets(er.plan([story(2, 8)], SYMS, log, {}, now)) == ["Crypto|bitcoin"]
    two = log + [{"target": "Crypto|bitcoin", "stories": [2], "at": (NOW - timedelta(hours=1)).isoformat()}]
    assert er.plan([story(3, 8)], SYMS, two, {}, now) == []                        # two a day
    assert er.plan([story(2, 8)], SYMS, [], {"Crypto|bitcoin": now - 1800}, now) == []   # read 30 minutes ago


def test_at_most_a_few_a_round_biggest_first():
    syms = {f"C{i}": ("Crypto", f"c{i}") for i in range(6)}
    pool = [story(i, 6 + i, rail="other", assets=(f"C{i}",)) for i in range(6)]
    due = er.plan(pool, syms, [], {}, NOW.timestamp())
    assert len(due) == er.PER_ROUND and due[0]["target"] == ("asset", "Crypto", "c5")


def test_run_rereads_and_logs(monkeypatch):
    db = _Db({"news_stories": [story(1, 11)]})
    monkeypatch.setattr(er, "last_readings", lambda db, c, s: {})
    import data_fetchers
    monkeypatch.setattr(data_fetchers, "crypto_ticker", lambda a: "BTC" if a == "bitcoin" else None)
    seen = []
    out = er.run(db, {("Crypto", "bitcoin"): "Bitcoin"}, minute=0, now=NOW, reread=lambda t, rows: seen.append((t, rows)) or True)
    assert out.endswith("2 of 2 re-reads done")
    assert {t for t, _ in seen} == {("asset", "Crypto", "bitcoin"), ("market", "crypto")}
    assert seen[0][1][0]["outlets"] == 11 and seen[0][1][0]["published"]
    log = er.load_log(db)
    assert {r["name"] for r in log} == {"Bitcoin", "Crypto market"}
    # the next round: the same story doesn't set them off again
    assert er.run(db, {("Crypto", "bitcoin"): "Bitcoin"}, minute=10, now=NOW + timedelta(minutes=10),
                  reread=lambda t, rows: True).endswith("0 re-reads due")
    assert er.run(db, {}, minute=7, now=NOW) == "not this round"


def test_the_stories_join_the_reading_first_marked_with_their_reach():
    searched = [{"id": "a", "title": "Fed holds rates steady as inflation cools", "source": "CNBC"},
                {"id": "b", "title": "Bitcoin miners expand in Texas", "source": "CoinDesk"}]
    rows = sentiment.with_stories(searched, [{"title": "Fed holds rates steady while inflation cools further",
                                              "source": "Reuters", "outlets": 14, "published": "Fri, 04 Dec 2026 11:00:00 GMT"}])
    assert [r["source"] for r in rows] == ["Reuters", "CoinDesk"]      # the same event gives way to the story
    assert rows[0]["ripples"] and "carried by 14 outlets" in sentiment._line(1, rows[0])
    assert "outlets" not in sentiment._line(2, rows[1])
    assert sentiment.with_stories(searched, None) is searched


def test_one_event_in_several_stories_counts_its_outlets_together():
    a = story(1, 3, thread="Bitcoin two-year low", names=["Yahoo", "CNBC", "WSJ"], mins=200)
    b = story(2, 4, thread="bitcoin two-year low", names=["CNBC", "Bloomberg", "FT", "Decrypt"], mins=20)
    due = er.plan([a, b], SYMS, [], {}, NOW.timestamp())
    assert targets(due) == ["Crypto|bitcoin"] and due[0]["reach"] == 6       # 7 listed, CNBC counted once
    log = [{"target": "Crypto|bitcoin", "events": [due[0]["event"]], "stories": [1], "at": NOW.isoformat()}]
    c = story(3, 9, thread="Bitcoin two-year low", mins=5)
    assert er.plan([a, b, c], SYMS, log, {}, NOW.timestamp() + 7200) == []    # the same event: once


def test_an_event_that_took_more_than_six_hours_to_spread_is_left_alone():
    late = story(1, 12, published_mins=7 * 60, mins=30)          # first reported 7 hours ago, surfaced lately
    assert er.plan([late], SYMS, [], {}, NOW.timestamp()) == []
    thread = [story(1, 2, thread="t", published_mins=7 * 60, mins=7 * 60), story(2, 10, thread="t", mins=20)]
    assert er.plan(thread, SYMS, [], {}, NOW.timestamp()) == []   # its first report counts, not its newest story


def test_the_lead_story_carries_the_events_reach():
    rows = er._story_rows([story(1, 4), story(2, 3)], reach=9)
    assert [r["outlets"] for r in rows] == [9, 3]
