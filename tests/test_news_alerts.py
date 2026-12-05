"""🌊 News alerts (news_alerts.py): what the news says per asset, each alert kind, cooldowns, the hourly cap and
digest, and Ripples searches matched the way the page does."""
from datetime import datetime, timedelta, timezone

import news_alerts as na

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def story(i, mins_ago, assets=(), outlets=2, sentiment=None, topics=(), title="A story", sources=()):
    return {"id": i, "title": title, "first_seen": (NOW - timedelta(minutes=mins_ago)).isoformat(), "outlets": outlets,
            "assets": list(assets), "topics": list(topics), "sentiment": sentiment, "sources": list(sources)}


ON = {k: True for k in na.KINDS}


def test_prefs_default_on_and_switch_off():
    assert all(na.prefs({}).values())
    assert na.prefs({"news_alerts": {"big": False}})["big"] is False


def test_mine_spike_and_tone():
    rows = [story(1, 5, ["XRP"], outlets=3, title="XRP jumps after ruling")]
    rows += [story(10 + i, 20 + i, ["BTC"]) for i in range(6)]                 # 6 in two hours, none before: a spike
    rows += [story(30 + i, 60 * 8 + i, ["ETH"], sentiment=0.6) for i in range(3)]   # 6 to 12 hours ago: upbeat
    rows += [story(40 + i, 60 * 3 + i, ["ETH"], sentiment=-0.5) for i in range(3)]  # the last 6 hours: downbeat
    facts = na.news_facts(rows, NOW.timestamp())
    got = na.member_alerts(ON, {"XRP": 500.0}, {"BTC", "ETH"}, facts, {}, [], [], {"XRP", "BTC", "ETH"}, set())
    kinds = {(c["kind"], c["sym"]) for c in got}
    assert ("mine", "XRP") in kinds and ("spike", "BTC") in kinds and ("tone", "ETH") in kinds
    assert any("XRP is in the news" in c["message"] for c in got)
    assert any("turned downbeat" in c["message"] for c in got)


def test_big_story_topic_and_quiet_move():
    rows = [story(1, 30, ["BTC"], outlets=7, title="Exchange halts withdrawals", topics=["Hacks and security"]),
            story(2, 60, ["SOL"], topics=["Hacks and security"])]
    facts = na.news_facts(rows, NOW.timestamp())
    held = {"BTC": 600.0, "AVAX": 400.0}
    got = na.member_alerts(ON, held, set(), facts, {"AVAX": (-9.0, 2.0)}, [], [], {"BTC", "AVAX"}, set())
    kinds = {c["kind"] for c in got}
    assert {"big", "topic", "quiet"} <= kinds
    topic = next(c for c in got if c["kind"] == "topic")
    assert "60%" in topic["message"] and "BTC" in topic["message"]
    # a move the news explains is not a quiet move
    got = na.member_alerts(ON, {"BTC": 1.0}, set(), facts, {"BTC": (-9.0, 2.0)}, [], [], {"BTC"}, set())
    assert "quiet" not in {c["kind"] for c in got}
    # a split or a bad price (thousands of percent in a day) is not a move worth an alert
    got = na.member_alerts(ON, {"CAN": 100.0}, set(), facts, {"CAN": (1838.9, 4.0)}, [], [], {"CAN"}, set())
    assert "quiet" not in {c["kind"] for c in got}


def test_saved_search_matches_like_the_page():
    s = story(1, 5, ["XRP"], title="SEC drops appeal", sources=[{"source": "CNBC", "title": "SEC drops XRP appeal"}])
    toks = na.search_tokens("SEC, XRP", {"XRP"}, set(), {"CNBC"})
    assert toks == [("words", "sec"), ("asset", "XRP")] and na.search_hit(s, toks)
    assert not na.search_hit(s, na.search_tokens("ETH, CNBC", {"ETH"}, set(), {"CNBC"}))
    assert na.search_hit(s, na.search_tokens("cnbc", set(), set(), {"CNBC"}))
    facts = na.news_facts([s], NOW.timestamp())
    got = na.member_alerts({**{k: False for k in na.KINDS}, "search": True}, {}, set(), facts, {}, ["SEC, XRP"], [s], {"XRP"}, {"CNBC"})
    assert [c["kind"] for c in got] == ["search"] and "SEC, XRP" in got[0]["message"]


def test_cooldown_cap_and_digest():
    now = NOW.timestamp()
    cands = [{"kind": k, "key": f"news:{k}:X{i}", "sym": f"X{i}", "message": "m", "q": ""}
             for i, k in enumerate(["mine", "spike", "tone", "big", "quiet", "mine"])]
    sent = {"news:mine:X0": now - 3600}                       # sent an hour ago: still cooling down (6 hours)
    send, rolled = na.choose(cands, sent, 0, now)
    assert len(send) == na.CAP_PER_HOUR - 1 and len(rolled) == 2
    assert send[0]["kind"] == "big" and all(c["key"] != "news:mine:X0" for c in send + rolled)
    assert na.choose(cands, {}, na.CAP_PER_HOUR, now) == ([], [])


def test_daily_move():
    closes = [100 + (i % 2) for i in range(31)] + [90]
    last, usual = na.daily_move(closes)
    assert round(last, 1) == round((90 / 100 - 1) * 100, 1) and usual < 2
    assert na.daily_move([1, 2]) is None


class _Q:
    def __init__(self, db, table):
        self.db, self.table, self.rows = db, table, None

    def __getattr__(self, name):
        return lambda *a, **k: self

    @property
    def not_(self):
        return self

    def insert(self, rows):
        self.db.inserted += rows
        return self

    def range(self, a, b):
        self.rows = self.db.data.get(self.table, [])[a:b + 1]
        return self

    def execute(self):
        return type("R", (), {"data": self.rows if self.rows is not None else self.db.data.get(self.table, [])})()


class _DB:
    def __init__(self, data):
        self.data, self.inserted = data, []

    def table(self, name):
        return _Q(self, name)


def test_run_end_to_end_counts_only():
    db = _DB({"news_stories": [story(1, 5, ["XRP"], outlets=3, title="XRP jumps")],
              "user_preferences": [{"user_id": "u1", "settings": {}, "crypto_watchlist": {"ripple": "XRP"}, "stock_watchlist": {}}],
              "crypto_universe": [{"coin_id": "ripple", "symbol": "xrp"}], "trade_open_positions": [],
              "asset_market": [], "user_notifications": []})
    line = na.run(db, minute=0, now=NOW)
    assert "1 members checked" in line and "1 alerts" in line
    assert db.inserted[0]["alert_type"] == "news_mine" and db.inserted[0]["asset_symbol"].startswith("news:mine:XRP@")
    assert na.run(db, minute=7, now=NOW) == "not this round"
    assert na.link_for("news_mine", "news:mine:XRP") == "#ripples//!XRP"


def test_saved_search_spots_untagged_assets_and_waits_for_enough_stories():
    spot = na.spot_terms([("XRP", "XRP"), ("SOL", "Solana"), ("AAPL", "Apple Inc.")])
    untagged = story(1, 5, (), outlets=1, title="Solana network halts for an hour")
    assert na.search_hit(untagged, [("asset", "SOL")], spot)
    assert not na.search_hit(story(2, 5, ["BTC"], title="Solana mentioned"), [("asset", "SOL")], spot)   # the AI's tags win
    only = {**{k: False for k in na.KINDS}, "search": True}
    pool = [story(10 + i, 20 + 20 * i, (), outlets=1, title="Solana outage") for i in range(3)]   # 20, 40, 60 minutes ago
    facts = na.news_facts([], NOW.timestamp())
    now = NOW.timestamp()
    got = na.member_alerts(only, {}, set(), facts, {}, [("SOL", 3)], pool, {"SOL"}, set(), spot, now)
    assert got and "3 stories on your Ripples search" in got[0]["message"]
    assert not na.member_alerts(only, {}, set(), facts, {}, [("SOL", 5)], pool, {"SOL"}, set(), spot, now)
    old = [story(10, 50, (), title="Solana outage")]            # a match, but none new in the last 30 minutes
    assert not na.member_alerts(only, {}, set(), facts, {}, [("SOL", 1)], old, {"SOL"}, set(), spot, now)


def test_an_alert_opens_ripples_with_its_story_picked():
    assert na.link_for("news_mine", "news:mine:XRP@4512") == "#ripples//4512!XRP"
    assert na.link_for("news_big", "news:big:77") == "#ripples//77"
    assert na.link_for("news_spike", "news:spike:BTC") == "#ripples//!BTC"
    assert na.link_for("news_topic", "news:topic:Inflation") == "#ripples/Inflation"
