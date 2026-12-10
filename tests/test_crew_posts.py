"""⚓ The crew in Social (crew_posts.py, 8 Dec 2026)."""
import json
import random
from datetime import datetime, timezone

import crew_posts as cp

NOW = datetime(2026, 12, 8, 2, 55, tzinfo=timezone.utc)         # 09:55 Bangkok: a slot, past its random minute


class _Q:
    def __init__(self, db, name):
        self.db, self.name, self.f, self.upd, self.ins = db, name, [], None, None

    def select(self, *_a):
        return self

    def eq(self, c, v):
        self.f.append(lambda r: r.get(c) == v)
        return self

    def in_(self, c, vs):
        self.f.append(lambda r: r.get(c) in vs)
        return self

    def gte(self, c, v):
        self.f.append(lambda r: str(r.get(c) or "") >= str(v))
        return self

    def is_(self, c, v):
        self.f.append(lambda r: r.get(c) is None)
        return self

    def order(self, *_a, **_k):
        return self

    def limit(self, *_a):
        return self

    def insert(self, row):
        self.ins = row
        return self

    def upsert(self, row, **_k):
        self.db.t.setdefault(self.name, [])
        self.db.t[self.name] = [r for r in self.db.t[self.name] if r.get("key") != row.get("key")] + [row]
        return self

    def update(self, cols):
        self.upd = cols
        return self

    def execute(self):
        rows = self.db.t.setdefault(self.name, [])
        if self.ins is not None:
            row = dict(self.ins, id=len(rows) + 1)
            rows.append(row)
            return type("R", (), {"data": [row]})()
        if self.upd is not None:
            for r in rows:
                if all(f(r) for f in self.f):
                    r.update(self.upd)
            return type("R", (), {"data": []})()
        return type("R", (), {"data": [r for r in rows if all(f(r) for f in self.f)]})()


class _Db:
    def __init__(self, t=None):
        self.t = t or {}

    def table(self, name):
        return _Q(self, name)


CREW_IDS = {k: {"id": f"u-{k}", "name": v[0]} for k, v in cp.CREW.items()}


def _db():
    return _Db({"app_settings": [{"key": cp.SETTINGS_KEY, "value": CREW_IDS}],
                "market_mood": [{"market_key": "crypto", "sentiment_score": 40, "sentiment_updated_at": "2026-12-08T01:00:00+00:00"}],
                "news_stories": [{"title": "Bitcoin drops 22.5% in a week", "outlets": 9, "first_seen": "2026-12-08T00:00:00+00:00"}]})


def _chat(posts):
    def chat(system, text, n):
        return json.dumps(posts if system == cp.WRITE else {"text": "Squeak. Cheese is up, at least."})
    return chat


def test_comment_keys():
    assert cp.comment_key("crypto market") == "Mood|crypto" and cp.comment_key("Stock market") == "Mood|stock"
    assert cp.comment_key("Tides") == "Tides|macro" and cp.comment_key("btc") == "Crypto|bitcoin"
    assert cp.comment_key("NVDA") == "Stock|NVDA" and cp.comment_key("Gold") is None


def test_a_slot_writes_checked_posts_and_waits_for_a_look_by_default():
    db = _db()
    rng = random.Random(1)
    who = cp.pick(random.Random(1), cp.POSTS_PER_SLOT, 9)
    posts = [{"who": who[0], "where": "comment", "about": "BTC", "text": "Bitcoin fell 22.5% this week. Lifejackets on.", "fact": "BTC -22.5% week"},
             {"who": "nobody", "where": "chat", "text": "Not one of ours."}]
    out = cp.run(db, NOW, chat=_chat(posts), rng=rng)
    saved = db.t["crew_posts"]
    assert "(pending)" in out and saved[0]["kind"] == "comment" and saved[0]["asset_key"] == "Crypto|bitcoin"
    assert len(saved) == 1 and all(p["crew"] in cp.CREW for p in saved)     # one post a slot
    assert cp.run(db, NOW, chat=_chat(posts), rng=rng).startswith("published 0")      # once per slot


def test_approved_posts_go_out_as_the_crew_member():
    db = _db()
    db.t["crew_posts"] = [{"id": 1, "crew": "mate", "kind": "chat", "asset_key": None, "body": "Morning, Captain.",
                           "status": "published", "target_id": None, "reply_to": None, "created_at": "a"},
                          {"id": 2, "crew": "cap", "kind": "comment", "asset_key": "Mood|crypto", "body": "Stormy seas.",
                           "status": "published", "target_id": None, "reply_to": None, "created_at": "b"}]
    assert cp.publish_approved(db) == 2
    assert db.t["chat_messages"][0]["user_id"] == "u-mate"
    c = db.t["sentiment_comments"][0]
    assert c["user_id"] == "u-cap" and c["sentiment_at"] == "2026-12-08T01:00:00+00:00" and c["responded_score"] == -20
    assert all(p["target_id"] for p in db.t["crew_posts"])
    # a reply follows its parent: into the chat thread, or under the comment
    db.t["crew_posts"].append({"id": 3, "crew": "cap", "kind": "reply", "body": "Steady.", "reply_to": 1,
                               "status": "published", "target_id": None, "created_at": "c"})
    db.t["crew_posts"].append({"id": 4, "crew": "rat", "kind": "reply", "body": "Squeak.", "reply_to": 2,
                               "status": "published", "target_id": None, "created_at": "d"})
    assert cp.publish_approved(db) == 2
    assert db.t["chat_messages"][-1]["parent_id"] == db.t["crew_posts"][0]["target_id"]
    assert db.t["sentiment_replies"][0]["comment_id"] == db.t["crew_posts"][1]["target_id"]


def test_automatic_mode_publishes_at_once_and_the_captain_announces_breaking_news():
    db = _db()
    db.t["app_settings"].append({"key": cp.MODE_KEY, "value": "auto"})
    who = cp.pick(random.Random(2), cp.POSTS_PER_SLOT, 9)
    out = cp.run(db, NOW, chat=_chat([{"who": who[0], "where": "chat", "text": "The Tide is out, crew."}]), rng=random.Random(2))
    assert "(published)" in out and db.t["crew_posts"][0]["status"] == "published"
    assert cp.announce_breaking(db, {"title": "A quantum scare shook crypto"}) == "queued 1"
    assert db.t["crew_posts"][-1]["crew"] == "cap" and "Breaking news" in db.t["crew_posts"][-1]["body"]


def test_outside_a_slot_nothing_is_written():
    db = _db()
    assert cp.run(db, datetime(2026, 12, 8, 3, 30, tzinfo=timezone.utc), chat=_chat([])) == "published 0"


def test_each_crew_member_writes_at_most_once_a_day():
    db = _db()
    today = "2026-12-08T00:30:00+00:00"                     # 07:30 Bangkok, the same day as NOW
    db.t["crew_posts"] = [{"id": i + 1, "crew": k, "kind": "chat", "body": "x", "status": "published", "why": "",
                           "created_at": today} for i, k in enumerate(cp.CREW) if k != "rat"]
    assert cp.posted_today(db, NOW) == set(cp.CREW) - {"rat"}
    assert cp.pick(random.Random(3), 2, 9, cp.posted_today(db, NOW)) == ["rat"]
    db.t["crew_posts"].append({"id": 99, "crew": "rat", "kind": "reply", "body": "y", "status": "pending", "why": "reply",
                               "created_at": today})
    assert cp.pick(random.Random(3), 1, 9, cp.posted_today(db, NOW)) == []
    # the Captain's breaking news doesn't use up his post; a rejected post doesn't count
    db2 = _db()
    db2.t["crew_posts"] = [{"id": 1, "crew": "cap", "kind": "chat", "body": "b", "status": "published", "why": "breaking news", "created_at": today},
                           {"id": 2, "crew": "mate", "kind": "chat", "body": "m", "status": "rejected", "why": "", "created_at": today}]
    assert cp.posted_today(db2, NOW) == set()


def test_a_slot_waits_for_its_random_minute():
    db = _db()
    early = datetime(2026, 12, 8, 2, 0, tzinfo=timezone.utc)
    minute = random.Random("2026-12-08 09").randrange(0, 50)
    assert (cp.slot_due(db, early) is None) == (minute > 0)
