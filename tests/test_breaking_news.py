"""📢 Breaking-news bulletins (breaking_news.py) and the market dates in the calendar."""
import json
from datetime import datetime, timedelta, timezone

import breaking_news as bn
import macro_calendar

NOW = datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc)


def _rss(when):
    stamp = when.strftime("%a, %d %b %Y %H:%M:%S GMT")
    return lambda search: [
        {"title": "Fed announces emergency rate cut of one point", "source": s, "published": stamp, "link": f"https://{s}.example/a"}
        for s in ("Reuters", "Bloomberg", "CNBC", "AP")
    ] + [{"title": "Bitcoin price today", "source": "X", "published": stamp, "link": "https://x.example"},
         {"title": "Five stocks to watch this week", "source": "Blog", "published": stamp, "link": "https://b.example"}]


class _Q:
    def __init__(self, db, name):
        self.db, self.name, self.f = db, name, []

    def select(self, *_a):
        return self

    def gte(self, col, val):
        self.f.append(lambda r: str(r.get(col)) >= str(val))
        return self

    def eq(self, col, val):
        self.f.append(lambda r: r.get(col) == val)
        return self

    def in_(self, col, vals):
        self.f.append(lambda r: r.get(col) in vals)
        return self

    def order(self, *_a, **_k):
        return self

    def limit(self, *_a):
        return self

    def insert(self, row):
        self.db.inserted.append(row)
        return self

    def execute(self):
        rows = [r for r in self.db.tables.get(self.name, []) if all(f(r) for f in self.f)]
        return type("R", (), {"data": rows})()


class _Db:
    def __init__(self, tables=None):
        self.tables, self.inserted = tables or {}, []

    def table(self, name):
        return _Q(self, name)


def _chat(importance=9.5):
    def chat(system, text, n):
        if system == bn.RATE:
            return json.dumps([{"i": 0, "importance": importance, "market": "both", "why": "emergency policy move"}])
        return json.dumps({"title": "The Fed cut rates by a full point in an emergency move",
                           "summary": "Reuters, Bloomberg, CNBC and AP report an unscheduled cut.", "readings": ""})
    return chat


def _on(monkeypatch):
    monkeypatch.setattr(bn, "bitcoin_move", lambda get=None: {"h1": 1.0, "h24": 2.0})
    import ai_providers
    monkeypatch.setattr(ai_providers, "available", lambda p: True)
    monkeypatch.setattr(bn, "tell_admin", lambda row: "sent")


def test_a_massive_widely_reported_story_becomes_one_draft(monkeypatch):
    _on(monkeypatch)
    db = _Db()
    out = bn.run(db, 2, NOW, chat=_chat(), fetch=_rss(NOW - timedelta(hours=1)))
    assert out == "1 draft written" and len(db.inserted) == 1
    row = db.inserted[0]
    assert row["status"] == "draft" and row["importance"] == 9.5 and len(row["sources"]) >= 3


def test_only_once_an_hour_and_not_routine_or_old_or_repeated(monkeypatch):
    _on(monkeypatch)
    assert bn.run(_Db(), 30, NOW) == "not this time"
    assert bn.run(_Db(), 2, NOW, chat=_chat(7), fetch=_rss(NOW - timedelta(hours=1))).endswith("none massive")
    assert bn.run(_Db(), 2, NOW, chat=_chat(), fetch=_rss(NOW - timedelta(hours=9))) == "no new widely reported story"
    key = bn.story_key("Fed announces emergency rate cut of one point")
    seen = _Db({"bulletins": [{"created_at": (NOW - timedelta(days=3)).isoformat(), "story_key": key, "status": "skipped"}]})
    assert bn.run(seen, 2, NOW, chat=_chat(), fetch=_rss(NOW - timedelta(hours=1))) == "no new widely reported story"


def test_caps_a_day_and_a_month(monkeypatch):
    _on(monkeypatch)
    today = _Db({"bulletins": [{"created_at": (NOW - timedelta(hours=5)).isoformat(), "story_key": "x", "status": "published"}]})
    assert bn.run(today, 2, NOW, chat=_chat(), fetch=_rss(NOW)) == "one already today"
    month = _Db({"bulletins": [{"created_at": (NOW - timedelta(days=d + 2)).isoformat(), "story_key": str(d), "status": "skipped"}
                               for d in range(bn.MAX_PER_MONTH)]})
    assert bn.run(month, 2, NOW, chat=_chat(), fetch=_rss(NOW)) == "month's cap reached"


def test_advice_words_keep_a_draft_out(monkeypatch):
    _on(monkeypatch)

    def chat(system, text, n):
        if system == bn.RATE:
            return json.dumps([{"i": 0, "importance": 10, "market": "both"}])
        return json.dumps({"title": "Rates cut", "summary": "You should buy now.", "readings": ""})
    assert bn.run(_Db(), 2, NOW, chat=chat, fetch=_rss(NOW - timedelta(hours=1))) == "draft not usable"


def test_a_big_bitcoin_move_lowers_the_bar(monkeypatch):
    _on(monkeypatch)
    monkeypatch.setattr(bn, "bitcoin_move", lambda get=None: {"h1": -6.0, "h24": -8.0})
    assert bn.run(_Db(), 2, NOW, chat=_chat(8), fetch=_rss(NOW - timedelta(hours=1))) == "1 draft written"


def test_market_dates_are_named_but_never_a_storm_warning():
    soon = macro_calendar.upcoming(datetime(2026, 12, 5, tzinfo=timezone.utc), days=3)
    names = [e["name"] for e in soon]
    assert "US stocks start trading 23 hours a day" in names
    e = next(x for x in soon if x["kind"] == "market")
    assert e["tier"] == 0 and "one-hour break" in e["why"]
    assert macro_calendar.storm_warning(datetime(2026, 12, 7, 2, tzinfo=timezone.utc)) is None
    assert any(x["name"].startswith("US stock markets closed (Christmas") for x in macro_calendar.events())


def test_admins_get_a_notification_that_opens_bulletins():
    import push_notify

    class Db(_Db):
        def table(self, name):
            q = _Q(self, name)
            if name == "profiles":
                q.execute = lambda: type("R", (), {"data": [{"user_id": "a1"}, {"user_id": "a2"}]})()
            return q
    db = Db()
    assert bn.notify_admins(db, {"title": "Fed cuts rates"}, video=True) == 2
    assert db.inserted[0]["alert_type"] == "bulletin" and "Fed cuts rates" in db.inserted[0]["message"]
    p = push_notify.note_payload({"id": 9, "alert_type": "bulletin", "message": db.inserted[0]["message"]})
    assert p["url"] == "/#admin/bulletins" and p["title"].endswith("Breaking-news special")
