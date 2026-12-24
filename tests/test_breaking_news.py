"""📢 Breaking-news bulletins (breaking_news.py) and the market dates in the calendar."""
import json
from datetime import datetime, timedelta, timezone

import breaking_news as bn
import macro_calendar

NOW = datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc)


def _stories(when, outlets=10, title="Fed announces emergency rate cut of one point", sid=1):
    """Ripples' story pool (news_stories), as the news wire keeps it."""
    srcs = [{"title": title, "source": s, "link": f"https://{s}.example/a", "published": when.isoformat()}
            for s in ("Reuters", "Bloomberg", "CNBC", "AP", "FT", "WSJ", "BBC", "Axios", "NYT", "Barron's")[:outlets]]
    return [{"id": sid, "title": title, "link": "https://reuters.example/a", "source": "Reuters",
             "first_seen": when.isoformat(), "outlets": outlets, "sources": srcs}]


class _Q:
    def __init__(self, db, name):
        self.db, self.name, self.f = db, name, []

    def select(self, *_a):
        return self

    def gte(self, col, val):
        num = isinstance(val, (int, float))
        self.f.append(lambda r: (float(r.get(col) or 0) >= val) if num else str(r.get(col)) >= str(val))
        return self

    def eq(self, col, val):
        self.f.append(lambda r: r.get(col) == val)
        return self

    def in_(self, col, vals):
        self.f.append(lambda r: r.get(col) in vals)
        return self

    @property
    def not_(self):
        return self

    def is_(self, col, _null):                  # only ever used after not_
        self.f.append(lambda r: r.get(col) is not None)
        return self

    def order(self, *_a, **_k):
        return self

    def limit(self, *_a):
        return self

    def insert(self, row):
        self.db.inserted.append(row)
        return self

    def upsert(self, row):
        self.db.tables.setdefault(self.name, [])
        self.db.tables[self.name] = [r for r in self.db.tables[self.name] if r.get("key") != row.get("key")] + [row]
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
    monkeypatch.setattr(bn, "sp500_move", lambda load=None, now=None: None)
    import ai_providers
    monkeypatch.setattr(ai_providers, "available", lambda p: True)
    monkeypatch.setattr(bn, "tell_admin", lambda row: "sent")


def _db(when=None, outlets=10, **more):
    return _Db({"news_stories": _stories(when or NOW - timedelta(hours=1), outlets), **more})


def test_a_massive_story_spreading_in_ripples_becomes_one_draft(monkeypatch):
    _on(monkeypatch)
    db = _db()
    out = bn.run(db, 2, NOW, chat=_chat())
    assert out == "1 draft written" and len(db.inserted) == 1
    row = db.inserted[0]
    assert row["status"] == "draft" and row["importance"] == 9.5 and len(row["sources"]) >= 3
    checks = bn.load_log(db)
    assert checks and checks[-1]["importance"] == 9.5 and checks[-1]["outlets"] == 10 and checks[-1]["bar"] == 9


def test_every_ten_minutes_and_only_big_new_unrated_stories(monkeypatch):
    _on(monkeypatch)
    assert bn.run(_db(), 7, NOW) == "not this time"
    assert bn.run(_db(), 12, NOW, chat=_chat(7)).startswith("1 big stories rated, none massive")
    assert bn.run(_db(outlets=5), 2, NOW, chat=_chat()) == f"no new story on {bn.MIN_OUTLETS}+ outlets"
    assert bn.run(_db(NOW - timedelta(hours=5)), 2, NOW, chat=_chat()) == f"no new story on {bn.MIN_OUTLETS}+ outlets"
    key = bn.story_key("Fed announces emergency rate cut of one point")
    seen = _db(bulletins=[{"created_at": (NOW - timedelta(days=3)).isoformat(), "story_key": key, "status": "skipped"}])
    assert bn.run(seen, 2, NOW, chat=_chat()) == f"no new story on {bn.MIN_OUTLETS}+ outlets"
    # rated once: the same story isn't asked about again, until its outlets have grown by half
    db = _db()
    bn.run(db, 2, NOW, chat=_chat(6))
    assert bn.run(db, 12, NOW, chat=_chat(6)) == "big stories already rated"
    db.tables["news_stories"][0]["outlets"] = 15
    assert bn.run(db, 22, NOW, chat=_chat(6)).startswith("1 big stories rated")


def test_caps_a_day_and_a_month(monkeypatch):
    _on(monkeypatch)
    today = _db(bulletins=[{"created_at": (NOW - timedelta(hours=5)).isoformat(), "story_key": "x", "status": "published"}])
    assert bn.run(today, 2, NOW, chat=_chat()) == "one already today"
    month = _db(bulletins=[{"created_at": (NOW - timedelta(days=d + 2)).isoformat(), "story_key": str(d), "status": "skipped"}
                           for d in range(bn.MAX_PER_MONTH)])
    assert bn.run(month, 2, NOW, chat=_chat()) == "month's cap reached"


def test_advice_words_no_longer_keep_a_draft_out(monkeypatch):
    _on(monkeypatch)

    def chat(system, text, n):
        if system == bn.RATE:
            return json.dumps([{"i": 0, "importance": 10, "market": "both"}])
        return json.dumps({"title": "Rates cut", "summary": "You should buy now.", "readings": ""})
    assert bn.run(_db(), 2, NOW, chat=chat) != "draft not usable"


def test_a_big_bitcoin_move_lowers_the_bar(monkeypatch):
    _on(monkeypatch)
    monkeypatch.setattr(bn, "bitcoin_move", lambda get=None: {"h1": -6.0, "h24": -8.0})
    assert bn.run(_db(), 2, NOW, chat=_chat(bn.MOVE_IMPORTANCE)) == "1 draft written"


def test_a_big_sp500_session_lowers_the_bar_and_is_told_to_the_ai(monkeypatch):
    _on(monkeypatch)
    monkeypatch.setattr(bn, "sp500_move", lambda load=None, now=None: -3.3)
    seen = []

    def chat(system, text, n):
        seen.append(text)
        return _chat(7)(system, text, n)
    assert bn.run(_db(), 2, NOW, chat=chat) == "1 draft written"
    assert "S&P 500 -3.3% in its latest session" in seen[0]


def test_sp500_move_reads_the_latest_fresh_session():
    import pandas as pd
    idx = pd.to_datetime(["2026-12-09 14:30", "2026-12-10 14:30"]).tz_localize("UTC")
    c = pd.DataFrame({"close": [100.0, 96.7]}, index=idx)
    load = lambda *a: {"candles": c}  # noqa: E731
    assert bn.sp500_move(load, datetime(2026, 12, 10, 21, 40, tzinfo=timezone.utc)) == -3.3
    assert bn.sp500_move(load, datetime(2026, 12, 12, 21, 40, tzinfo=timezone.utc)) is None


def test_when_one_ai_fails_the_next_is_asked(monkeypatch):
    import ai_providers
    asked = []

    def fake(provider, system, messages, **kw):
        asked.append(provider)
        if provider == "grok":
            raise RuntimeError("Grok answered 429: at capacity")
        return ("ok", True)
    monkeypatch.setattr(ai_providers, "available", lambda p: p in ("grok", "claude"))
    monkeypatch.setattr(ai_providers, "app_choice", lambda db, use: "grok")
    monkeypatch.setattr(ai_providers, "chat", fake)
    chat = bn.default_chat(object())
    assert chat("s", "t", 10) == "ok" and asked == ["grok", "claude"]
    monkeypatch.setattr(ai_providers, "available", lambda p: False)
    assert bn.default_chat(object()) is None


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


def _thread(n=25, per=2, slug="quantum-encryption-warning", when=None):
    """One event told in many differently worded stories, none on more than a few outlets (the 3 Dec 2026 crash)."""
    when = when or NOW - timedelta(hours=1)
    rows = []
    for i in range(n):
        srcs = [{"title": f"Quantum scare story {i}", "source": f"outlet{i}-{j}", "published": when.isoformat()} for j in range(per)]
        rows.append({"id": 100 + i, "title": f"Quantum computing warning hits crypto, version {i}", "link": f"https://x.example/{i}",
                     "source": f"outlet{i}-0", "first_seen": when.isoformat(), "outlets": per, "sources": srcs, "thread": slug})
    return rows


def test_a_thread_of_many_small_stories_is_rated_as_one_event(monkeypatch):
    _on(monkeypatch)
    seen = {}

    def chat(system, text, n):
        if system == bn.RATE:
            seen["listing"] = text
            return json.dumps([{"i": 0, "importance": 9, "market": "crypto", "why": "quantum scare crashes crypto"}])
        return json.dumps({"title": "A quantum-computing warning shook crypto markets",
                           "summary": "Dozens of outlets report a sharp fall across crypto.", "readings": ""})
    db = _Db({"news_stories": _thread()})
    assert bn.run(db, 2, NOW, chat=chat) == "1 draft written"
    assert "THREAD:" in seen["listing"] and "25 stories, 50 outlets" in seen["listing"] and "Market move now" in seen["listing"]
    row = db.inserted[0]
    assert "thread:quantum-encryption-warning" in row["story_key"] and len(row["sources"]) >= 3
    # not drafted again once its thread has a bulletin
    again = _Db({"news_stories": _thread(), "bulletins": [{"created_at": (NOW - timedelta(days=2)).isoformat(),
                                                             "story_key": row["story_key"], "status": "published"}]})
    assert bn.run(again, 2, NOW, chat=chat) == f"no new story on {bn.MIN_OUTLETS}+ outlets"


def test_a_small_or_old_thread_is_not_a_candidate():
    assert bn.thread_candidates(_Db({"news_stories": _thread(n=5)}), NOW) == []              # 10 outlets
    assert bn.thread_candidates(_Db({"news_stories": _thread(n=2, per=12)}), NOW) == []      # 2 stories
    assert bn.thread_candidates(_Db({"news_stories": _thread(when=NOW - timedelta(hours=5))}), NOW) == []
    [t] = bn.thread_candidates(_Db({"news_stories": _thread()}), NOW)
    assert t["outlets"] == 50 and t["stories"] == 25 and t["id"] == "thread:quantum-encryption-warning"


class _UpdDb(_Db):
    """The fake database, plus update and rpc as the publish step uses them."""
    def table(self, name):
        q = _Q(self, name)
        db = self

        def update(cols):
            q.f_update = cols
            return q
        q.update = update
        orig = q.execute

        def execute():
            if getattr(q, "f_update", None) is not None:
                for r in db.tables.get(name, []):
                    if all(f(r) for f in q.f):
                        r.update(q.f_update)
                return type("R", (), {"data": []})()
            return orig()
        q.execute = execute
        return q

    def rpc(self, name, args):
        return type("X", (), {"execute": lambda s: type("R", (), {"data": [{"user_id": "u1"}, {"user_id": "u2"}]})()})()


def test_a_bulletin_publishes_itself_alerts_members_and_emails_the_owner(monkeypatch):
    mails = []
    monkeypatch.setattr(bn, "tell_admin", lambda row, video=None, failed=False: mails.append((video, failed)) or "sent")
    row = {"id": 7, "title": "Quantum scare hits crypto", "status": "draft", "created_at": NOW.isoformat()}
    db = _UpdDb({"bulletins": [row]})
    out = bn.publish(db, row, {"port": "p", "land": "l"}, NOW)
    assert out.startswith("published") and row["status"] == "published" and row["decided_at"] == NOW.isoformat()
    alerts = [r for r in db.inserted if isinstance(r, list)][0]
    assert {a["user_id"] for a in alerts} == {"u1", "u2"} and alerts[0]["alert_type"] == "breaking"
    assert mails == [({"port": "p", "land": "l"}, False)]
    assert bn.publish(db, row, None, NOW) == "already decided" and len(mails) == 1      # never announced twice


def test_a_draft_without_its_video_after_an_hour_publishes_on_its_own(monkeypatch):
    monkeypatch.setattr(bn, "tell_admin", lambda row, video=None, failed=False: "sent")
    old = {"id": 1, "title": "Old", "status": "draft", "created_at": (NOW - timedelta(minutes=bn.PUBLISH_AFTER_MIN + 5)).isoformat()}
    new = {"id": 2, "title": "New", "status": "draft", "created_at": (NOW - timedelta(minutes=10)).isoformat()}
    db = _UpdDb({"bulletins": [old, new]})
    assert bn.publish_stale(db, NOW) == 1 and old["status"] == "published" and new["status"] == "draft"


def test_forced_by_hand_ignores_the_bar_and_freshness(monkeypatch):
    _on(monkeypatch)
    db = _db(when=NOW - timedelta(hours=10))
    assert bn.run(db, 2, NOW, chat=_chat(7), force_hours=24).startswith("1 draft written by hand")
    assert len(db.inserted) == 1


def test_the_writer_sees_which_outlet_wrote_each_headline(monkeypatch):
    # the crash rule (12 Dec 2026) follows what the best-known outlets call it, so each headline carries its outlet
    _on(monkeypatch)
    seen = {}

    def chat(system, text, n):
        if system == bn.RATE:
            return json.dumps([{"i": 0, "importance": 10, "market": "both"}])
        seen["text"] = text
        return json.dumps({"title": "Rates cut", "summary": "Reported by several outlets.", "readings": ""})
    bn.run(_db(), 2, NOW, chat=chat)
    lines = [ln for ln in seen["text"].split("\n") if ln.startswith("- ")]
    assert lines and all(": " in ln for ln in lines)
    assert "crash" in bn.WRITE and "at least two of the best-known outlets" in bn.WRITE


def test_the_published_email_opens_the_specials_posting_pack(monkeypatch):
    """17 Dec 2026: the separate pack email never arrived; the "published" email carries the pack button itself."""
    import beta_worker
    sent = []
    monkeypatch.setenv("BULLETIN_TO", "owner@example.com")
    monkeypatch.setenv("RESEND_API_KEY", "test")
    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setattr(beta_worker, "_send_resend", lambda to, subject, page, plain: sent.append((subject, page, plain)) or True)
    row = {"id": 9, "title": "Stocks jump on chip news", "summary": "Shares rose. More later.", "sources": [{}, {}]}
    assert bn.tell_admin(row, video={"port": "p", "land": "l", "made_at": "2026-12-17T21:05:00+00:00"}) == "sent"
    page = sent[0][1]
    assert "Open the video pack" in page and "pack.html?d=special-9" in page and "v=20261217210500" in page
    assert "TikTok, Facebook, Instagram and Threads" in sent[0][2]
    sent.clear()
    assert bn.tell_admin(row, failed=True) == "sent"
    assert "pack.html" not in sent[0][1] and "admin/bulletins" in sent[0][1]
