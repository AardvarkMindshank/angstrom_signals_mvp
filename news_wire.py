"""📰 The news wire (3 Dec 2026, agreed with Angus): every 10 minutes, the market news from the outlets' own feeds and
Google News, grouped into stories and kept, for the coming News Flow page and, later, a news sentiment that moves
within minutes instead of twice a day.

Step 1 of the plan: collect and keep only. No AI yet (tagging assets, topics and mood comes once the volume and its
cost are known), and nothing on screen. Each story is one event however many outlets carry it: a new headline joins
the story whose words it shares (news_filter.same_event), and adds its outlet. Headlines and links only, never
article text. Prints counts only.

  run(db, minute) -> "84 headlines (9 feeds, 9 searches): 12 new stories, 7 more outlets"
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

# The outlets' own feeds: (outlet, address, the market it mostly covers)
FEEDS = (
    ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/", "crypto"),
    ("Cointelegraph", "https://cointelegraph.com/rss", "crypto"),
    ("Decrypt", "https://decrypt.co/feed", "crypto"),
    ("The Block", "https://www.theblock.co/rss.xml", "crypto"),
    ("Bitcoin Magazine", "https://bitcoinmagazine.com/.rss/full/", "crypto"),
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html", "stocks"),
    ("CNBC Markets", "https://www.cnbc.com/id/20910258/device/rss/rss.html", "stocks"),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "stocks"),
)
# Google News searches, for the outlets without a feed (Reuters, Bloomberg, the FT and the rest)
SEARCHES = (
    ("Bitcoin", "crypto"), ("Ethereum", "crypto"), ("crypto market", "crypto"), ("SEC crypto", "crypto"),
    ("stock market", "stocks"), ("Wall Street stocks", "stocks"),
    ("Federal Reserve", "macro"), ("inflation economy", "macro"), ("oil gold dollar", "macro"),
)
SEARCHES_PER_ROUND = 3    # Google News allows only so many searches from one server: each search every half hour
FRESH_HOURS = 24          # older headlines are not news any more
MATCH_HOURS = 36          # a headline joins a story first seen this recently
KEEP_DAYS = 30            # stories kept this long, for Replay
MAX_SOURCES = 25          # outlets listed on one story (the count goes on)
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; MarketNavi/1.0; +https://marketnavi.ai)"}

# A first sort into the three rails, until the AI tags each story: macro words win, then crypto words.
MACRO = re.compile(r"\b(fed|federal reserve|powell|inflation|cpi|ppi|rates?|rate cut|rate hike|yields?|treasur|"
                   r"jobs report|payrolls|unemployment|gdp|recession|tariffs?|oil|crude|opec|gold|dollar|euro|yen|"
                   r"ecb|bank of england|boj|central bank|economy|economic)\b", re.I)
CRYPTO = re.compile(r"\b(bitcoin|btc|ether|ethereum|eth|crypto|cryptocurrenc|blockchain|stablecoin|defi|nft|"
                    r"solana|xrp|ripple|dogecoin|binance|coinbase|altcoin|token|web3|satoshi|etf flows?)\b", re.I)


def rail_of(title: str, hint: str) -> str:
    if MACRO.search(title or ""):
        return "macro"
    if CRYPTO.search(title or ""):
        return "crypto"
    return hint if hint in ("crypto", "stocks", "macro") else "stocks"


def _when(text) -> datetime | None:
    if not text:
        return None
    try:
        d = parsedate_to_datetime(str(text))
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def parse_feed(xml: bytes | str, outlet: str) -> list[dict]:
    """The headlines in an RSS or Atom feed: [{title, source, link, published}]."""
    root = ET.fromstring(xml)
    out = []
    atom = "{http://www.w3.org/2005/Atom}"
    for item in list(root.iter("item")) + list(root.iter(atom + "entry")):
        title = html.unescape(item.findtext("title") or item.findtext(atom + "title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if not link:
            node = item.find(atom + "link")
            link = (node.get("href") if node is not None else "") or ""
        published = item.findtext("pubDate") or item.findtext(atom + "published") or item.findtext(atom + "updated") or ""
        if title and link.startswith("http"):
            out.append({"title": re.sub(r"\s+", " ", title), "source": outlet, "link": link, "published": published.strip()})
    return out


def fetch_feed(url: str, outlet: str) -> list[dict]:
    import requests

    r = requests.get(url, headers=_HEADERS, timeout=15)
    r.raise_for_status()
    return parse_feed(r.content, outlet)


def fetch_search(query: str) -> list[dict]:
    """Google News for the last day (sentiment._fetch_raw looks back a week)."""
    import requests

    r = requests.get("https://news.google.com/rss/search", params={"q": f"{query} when:1d", "hl": "en-US", "gl": "US", "ceid": "US:en"},
                     headers=_HEADERS, timeout=15)
    r.raise_for_status()
    rows = []
    for row in parse_feed(r.content, ""):
        title, source = row["title"], ""
        if " - " in title:                                     # Google writes "Headline - Outlet"
            title, source = (s.strip() for s in title.rsplit(" - ", 1))
        rows.append({**row, "title": title, "source": source})
    return rows


def due_searches(now: datetime) -> tuple:
    """This round's share of the searches: a third each round, in turn, so each runs every 30 minutes."""
    turn = (now.hour * 6 + now.minute // 10) % max(1, -(-len(SEARCHES) // SEARCHES_PER_ROUND))
    return SEARCHES[turn * SEARCHES_PER_ROUND:(turn + 1) * SEARCHES_PER_ROUND]


def collect(now: datetime, feed=None, search=None) -> tuple[list[dict], dict]:
    """This round's fresh headlines, each with its rail: ([{title, source, link, published, rail}], counts)."""
    import news_filter
    import sentiment

    feed, search = feed or fetch_feed, search or fetch_search
    raw, stats = [], {"feeds": 0, "searches": 0, "failed": 0, "failed_names": []}
    for outlet, url, hint in FEEDS:
        try:
            raw += [{**r, "hint": hint} for r in feed(url, outlet)]
            stats["feeds"] += 1
        except Exception as exc:
            stats["failed"] += 1
            stats["failed_names"].append(f"{outlet} ({type(exc).__name__}{' ' + str(getattr(getattr(exc, 'response', None), 'status_code', '') or '')})".replace(" )", ")"))
    for query, hint in due_searches(now):
        try:
            raw += [{**r, "hint": hint} for r in search(query)]
            stats["searches"] += 1
        except Exception as exc:
            stats["failed"] += 1
            code = getattr(getattr(exc, "response", None), "status_code", "")
            stats["failed_names"].append(f"search '{query}' ({type(exc).__name__} {code})".replace(" )", ")"))
            if code == 429:                     # Google says too many: no more searches this round
                break
    oldest, out, seen = now - timedelta(hours=FRESH_HOURS), [], set()
    for r in raw:
        title, source = str(r.get("title") or "").strip(), str(r.get("source") or "").strip()
        when = _when(r.get("published"))
        blob = f"{title} {source}".lower()
        if (not title or not source or when is None or when < oldest or when > now + timedelta(hours=1)
                or any(w in blob for w in news_filter.SKIP_WORDS) or sentiment.NOT_NEWS.search(title)):
            continue
        key = (title.lower(), source.lower())
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": title, "source": source, "link": r.get("link") or "", "published": when, "rail": rail_of(title, r.get("hint"))})
    out.sort(key=lambda h: h["published"])                      # oldest first: a story starts from its first report
    stats["headlines"] = len(out)
    return out, stats


def merge(stories: list[dict], headlines: list[dict], now: datetime) -> tuple[list[dict], dict]:
    """Fold the headlines into the stories: (new stories, {story id: updated story}). `stories` are the recent ones as
    stored ({id, story_key, words, sources, outlets, …}); each headline either joins one (adding its outlet) or starts one."""
    import news_filter

    pool = [{**s, "_words": frozenset(s.get("words") or [])} for s in stories]
    fresh, changed = [], {}
    for h in headlines:
        words = news_filter.content_words(h["title"])
        if not words:
            continue
        story = next((s for s in pool if news_filter.same_event(words, s["_words"])), None)
        if story is None:
            story = {"story_key": news_filter.article_id(h), "title": h["title"], "link": h["link"], "source": h["source"],
                     "published_at": h["published"].isoformat(), "first_seen": now.isoformat(), "last_seen": now.isoformat(),
                     "rail": h["rail"], "words": sorted(words), "outlets": 1,
                     "sources": [{"source": h["source"], "title": h["title"], "link": h["link"], "published": h["published"].isoformat()}],
                     "_words": words, "_new": True}
            pool.append(story)
            fresh.append(story)
            continue
        names = {str(x.get("source") or "").lower() for x in story.get("sources") or []}
        if h["source"].lower() in names:
            continue                                            # the same outlet again: nothing new
        story["outlets"] = int(story.get("outlets") or 1) + 1
        if len(story.get("sources") or []) < MAX_SOURCES:
            story["sources"] = list(story.get("sources") or []) + [
                {"source": h["source"], "title": h["title"], "link": h["link"], "published": h["published"].isoformat()}]
        story["last_seen"] = now.isoformat()
        if not story.get("_new"):
            changed[story["id"]] = story
    clean = lambda s: {k: v for k, v in s.items() if not k.startswith("_")}     # noqa: E731
    return [clean(s) for s in fresh], {k: clean(v) for k, v in changed.items()}


def run(db, minute: int | None = None, now: datetime | None = None, feed=None, search=None) -> str:
    """Every 10 minutes (the 5-minute worker asks every time)."""
    if minute is not None and minute % 10 >= 5:
        return "not this time"
    now = now or datetime.now(timezone.utc)
    headlines, stats = collect(now, feed, search)
    since = (now - timedelta(hours=MATCH_HOURS)).isoformat()
    recent = (db.table("news_stories").select("id,story_key,words,sources,outlets").gte("first_seen", since)
              .order("first_seen", desc=True).limit(3000).execute().data or [])
    fresh, changed = merge(recent, headlines, now)
    for i in range(0, len(fresh), 200):
        db.table("news_stories").upsert(fresh[i:i + 200], on_conflict="story_key", ignore_duplicates=True).execute()
    for sid, s in list(changed.items())[:300]:
        db.table("news_stories").update({"outlets": s["outlets"], "sources": s["sources"], "last_seen": s["last_seen"]}).eq("id", sid).execute()
    if now.hour == 3 and (minute is None or minute < 10):      # once a day: stories past their keep date go
        db.table("news_stories").delete().lt("last_seen", (now - timedelta(days=KEEP_DAYS)).isoformat()).execute()
    more = sum(int(s["outlets"]) for s in changed.values())
    return (f"{stats['headlines']} headlines ({stats['feeds']} feeds, {stats['searches']} searches"
            + (f", failed: {', '.join(stats['failed_names'])}" if stats["failed"] else "") + f"): {len(fresh)} new stories, {len(changed)} widened ({more} outlets)")
