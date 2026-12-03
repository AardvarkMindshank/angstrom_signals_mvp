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
