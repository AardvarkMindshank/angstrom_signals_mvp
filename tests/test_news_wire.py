"""📰 The news wire (news_wire.py): headlines from feeds and searches, grouped into stories and kept."""
from datetime import datetime, timedelta, timezone

import news_wire as nw

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
STAMP = (NOW - timedelta(minutes=30)).strftime("%a, %d %b %Y %H:%M:%S GMT")
OLD = (NOW - timedelta(days=3)).strftime("%a, %d %b %Y %H:%M:%S GMT")

RSS = f"""<?xml version="1.0"?><rss><channel>
<item><title>NSA says AI findings affect some cryptography in use</title><link>https://coindesk.example/nsa</link><pubDate>{STAMP}</pubDate></item>
<item><title>Bitcoin price today: live chart</title><link>https://coindesk.example/price</link><pubDate>{STAMP}</pubDate></item>
<item><title>An old story about ether</title><link>https://coindesk.example/old</link><pubDate>{OLD}</pubDate></item>
</channel></rss>"""
ATOM = f"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Fed officials signal patience on rates</title>
<link href="https://atom.example/fed"/><updated>{(NOW - timedelta(minutes=10)).isoformat()}</updated></entry></feed>"""


def test_feeds_rss_and_atom_are_read():
    rows = nw.parse_feed(RSS, "CoinDesk")
    assert rows[0] == {"title": "NSA says AI findings affect some cryptography in use", "source": "CoinDesk",
                       "link": "https://coindesk.example/nsa", "published": STAMP}
    assert nw.parse_feed(ATOM, "X")[0]["link"] == "https://atom.example/fed"


def test_collect_keeps_fresh_news_and_sorts_it_into_rails():
    feed = lambda url, outlet: nw.parse_feed(RSS, outlet) if outlet == "CoinDesk" else []      # noqa: E731
    search = lambda q: ([{"title": "NSA warns AI findings affect some cryptography in use", "source": "Reuters",
                          "link": "https://r.example/a", "published": STAMP},
                         {"title": "Fed officials signal patience on rates", "source": "Bloomberg", "link": "https://b.example/f",
                          "published": STAMP}] if q in [x for x, _ in nw.due_searches(NOW)][:1] else [])  # noqa: E731
    rows, stats = nw.collect(NOW, feed, search)
    titles = [r["title"] for r in rows]
    assert "Bitcoin price today: live chart" not in titles and "An old story about ether" not in titles
    assert {r["rail"] for r in rows if "Fed" in r["title"]} == {"macro"}
    assert stats["feeds"] == len(nw.FEEDS) and stats["failed"] == 0


def test_one_event_is_one_story_however_many_outlets_carry_it():
    heads = [{"title": "NSA says AI findings affect some cryptography in use", "source": "CoinDesk", "link": "l1", "published": NOW, "rail": "crypto"},
             {"title": "NSA says AI findings affect cryptography in use", "source": "Reuters", "link": "l2", "published": NOW, "rail": "crypto"},
             {"title": "NSA says AI findings affect some cryptography in use", "source": "CoinDesk", "link": "l3", "published": NOW, "rail": "crypto"},
             {"title": "Oil edges lower as supply worries ease", "source": "Reuters", "link": "l4", "published": NOW, "rail": "macro"}]
    fresh, changed = nw.merge([], heads, NOW)
    assert len(fresh) == 2 and not changed
    nsa = next(s for s in fresh if "NSA" in s["title"])
    assert nsa["outlets"] == 2 and [x["source"] for x in nsa["sources"]] == ["CoinDesk", "Reuters"]
    # a later round: a third outlet widens the stored story
    stored = [{**nsa, "id": 7}]
    more = [{"title": "NSA: AI findings affect some cryptography in use", "source": "Bloomberg", "link": "l5", "published": NOW, "rail": "crypto"}]
    fresh2, changed2 = nw.merge(stored, more, NOW)
    assert not fresh2 and changed2[7]["outlets"] == 3


def test_it_runs_every_ten_minutes():
    assert nw.run(None, minute=17) == "not this time"


def test_each_search_runs_every_half_hour():
    from datetime import timedelta
    seen = [q for i in range(3) for q, _ in nw.due_searches(NOW + timedelta(minutes=10 * i))]
    assert sorted(seen) == sorted(q for q, _ in nw.SEARCHES) and len(nw.due_searches(NOW)) == nw.SEARCHES_PER_ROUND


class _Q:
    def __init__(self, db):
        self.db, self.f = db, []

    def select(self, *_a):
        return self

    def gte(self, col, val):
        self.f.append(lambda r: r.get(col) is not None and r.get(col) >= val)
        return self

    def order(self, *_a, **_k):
        return self

    def limit(self, *_a):
        return self

    def range(self, a, b):
        self.window = (a, b)
        return self

    @property
    def not_(self):
        return self

    def is_(self, col, _null):
        self.f.append(lambda r: r.get(col) is not None)
        return self

    def update(self, patch):
        self.patch = patch
        return self

    def eq(self, col, val):
        self.f.append(lambda r: r.get(col) == val)
        return self

    def execute(self):
        rows = [r for r in self.db.rows if all(f(r) for f in self.f)]
        if getattr(self, "window", None):
            rows = rows[self.window[0]:self.window[1] + 1]
        if getattr(self, "patch", None) is not None:
            for r in rows:
                r.update(self.patch)
        return type("R", (), {"data": rows})()


class _Db:
    def __init__(self, rows):
        self.rows = rows

    def table(self, _name):
        return _Q(self)


def test_tagging_gives_mood_assets_topics_thread_and_a_summary_for_bigger_stories():
    seen = NOW.isoformat()
    db = _Db([{"id": 1, "title": "NSA says AI findings affect some cryptography in use", "sources": [{"title": "a"}, {"title": "b"}, {"title": "c"}],
               "outlets": 3, "summary": None, "tagged_at": None, "first_seen": seen},
              {"id": 2, "title": "Oil edges lower", "sources": [{"title": "x"}, {"title": "y"}], "outlets": 2, "summary": None,
               "tagged_at": None, "first_seen": seen},
              {"id": 3, "title": "One outlet only", "sources": [{"title": "z"}], "outlets": 1, "tagged_at": None, "first_seen": seen}])
    asked = {}

    def chat(system, text, n):
        asked["text"] = text
        return ('[{"i": 0, "mood": -0.9, "assets": ["BTC", "ETH"], "topics": ["Quantum security"], "thread": "nsa-warning", '
                '"summary": "The NSA warned. Reuters reported it."}, {"i": 1, "mood": 2, "assets": ["Oil"], "topics": [], "thread": "oil"}]')
    assert nw.tag(db, NOW, chat) == "2 of 2 stories tagged"
    nsa, oil, single = db.rows
    assert nsa["sentiment"] == -0.9 and nsa["assets"] == ["BTC", "ETH"] and nsa["thread"] == "nsa-warning" and nsa["summary"].startswith("The NSA")
    assert oil["sentiment"] == 1.0 and "summary" not in oil or oil.get("summary") is None
    assert single.get("tagged_at") is None and "[summary wanted]" in asked["text"]
    assert nw.tag(db, NOW, chat) == "nothing to tag"


def test_searches_look_back_an_hour_with_a_daily_sweep_every_three_hours():
    from datetime import datetime, timezone
    import news_wire as nw

    assert nw.search_window(datetime(2026, 12, 4, 13, 10, tzinfo=timezone.utc)) == "1h"
    assert nw.search_window(datetime(2026, 12, 4, 12, 20, tzinfo=timezone.utc)) == "1d"
    assert nw.search_window(datetime(2026, 12, 4, 12, 40, tzinfo=timezone.utc)) == "1h"


def test_the_pool_to_match_against_is_read_a_page_at_a_time():
    """The database returns at most 1,000 rows a request: the wire reads every recent story, page by page."""
    from datetime import timedelta
    pages = []

    class Q(_Q):
        def range(self, a, b):
            pages.append(a)
            return super().range(a, b)

    rows = [{"id": i, "story_key": f"k{i}", "words": [f"w{i}", "x"], "sources": [], "outlets": 1,
             "first_seen": (NOW - timedelta(minutes=i % 600)).isoformat()} for i in range(2500)]
    db = _Db(rows)
    db.table = lambda _n: Q(db)
    nw.run(db, minute=0, now=NOW, feed=lambda u, o: [], search=lambda q: [])
    assert pages == [0, 1000, 2000]


class _Settings:
    """app_settings only: one row per key, as the database keeps it."""
    def __init__(self):
        self.rows = {}

    def table(self, _name):
        db = self

        class Q:
            def __getattr__(self, _):
                return lambda *a, **k: self

            def eq(self, _col, key):
                self.key = key
                return self

            def upsert(self, row):
                db.rows[row["key"]] = row
                return self

            def execute(self):
                row = db.rows.get(getattr(self, "key", None))
                return type("R", (), {"data": [row] if row else []})()
        return Q()


def _refused(code):
    import requests
    return requests.HTTPError(response=type("Resp", (), {"status_code": code})())


def test_a_feed_that_keeps_refusing_is_seen_by_the_freshness_watch(monkeypatch):
    # 28 Dec 2026 (fixes register H3): CoinDesk refused every pass from about 5 Dec, Google News some searches; both
    # were only a line in the worker's log. Now each source's last success is kept and the watch lists a source with
    # none for FEED_MAX_HOURS.
    from datetime import timedelta

    import freshness
    db = _Settings()

    def feed(url, outlet):
        if outlet == "Decrypt":
            raise _refused(429)
        return []

    def search(query):
        if query == "Bitcoin" and when < NOW + timedelta(hours=1):     # one refusal, then fine again
            raise _refused(429)
        return []
    for i in range(0, 8 * 6):                                            # every 10 minutes for 8 hours
        when = NOW + timedelta(minutes=10 * i)
        _, stats = nw.collect(when, feed, search)
        nw.record_sources(db, when, stats)
    kept = db.rows[nw.SOURCES_KEY]["value"]
    assert kept["Decrypt"]["failed"] == 48 and kept["Decrypt"]["error"] == "HTTPError 429"
    assert kept["search 'Bitcoin'"]["failed"] == 0
    lines = nw.refusing(kept, when)
    assert len(lines) == 1 and lines[0].startswith("Decrypt refused 48 times") and "no success for 8 hours" in lines[0]
    assert not nw.refusing(kept, NOW + timedelta(hours=5))               # under FEED_MAX_HOURS: not yet a problem
    monkeypatch.setattr(freshness, "_mood_ages", lambda d: {})
    monkeypatch.setattr(freshness, "_tides_made", lambda d: None)
    assert any(p.startswith("News: Decrypt refused") for p in freshness.watch_problems(db, when))


def test_news_sources_no_longer_listed_are_dropped_and_two_yahoo_feeds_kept_apart():
    db = _Settings()
    db.rows[nw.SOURCES_KEY] = {"key": nw.SOURCES_KEY, "value": {"CoinDesk": {"ok": None, "failed": 900, "error": "HTTPError 429"}}}
    nw.record_sources(db, NOW, {"ok": ["Yahoo Finance (stocks)"], "errors": {"Yahoo Finance (crypto)": "HTTPError 404"}})
    kept = db.rows[nw.SOURCES_KEY]["value"]
    assert "CoinDesk" not in kept and kept["Yahoo Finance (stocks)"]["failed"] == 0 and kept["Yahoo Finance (crypto)"]["failed"] == 1
    assert {"Yahoo Finance (stocks)", "Yahoo Finance (crypto)", "Decrypt", "search 'Bitcoin'"} <= nw.source_names()
