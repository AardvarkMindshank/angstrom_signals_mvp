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

# The outlets' own feeds: (outlet, address, the market it mostly covers). CoinDesk's refused every request from about
# 5 Dec 2026 and was dropped on 27 Dec (Angus); its stories still come through Google News.
FEEDS = (
    ("Cointelegraph", "https://cointelegraph.com/rss", "crypto"),
    ("Decrypt", "https://decrypt.co/feed", "crypto"),
    ("The Block", "https://www.theblock.co/rss.xml", "crypto"),
    ("Bitcoin Magazine", "https://bitcoinmagazine.com/.rss/full/", "crypto"),
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html", "stocks"),
    ("CNBC Markets", "https://www.cnbc.com/id/20910258/device/rss/rss.html", "stocks"),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "stocks"),
    # Yahoo Finance's general feeds are gone (404, Dec 2026); its headline feeds for the S&P 500 and Bitcoin remain
    ("Yahoo Finance", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=^GSPC&region=US&lang=en-US", "stocks"),
    ("Yahoo Finance", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=BTC-USD&region=US&lang=en-US", "crypto"),
    ("Bloomberg", "https://feeds.bloomberg.com/markets/news.rss", "stocks"),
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
POOL_PAGES = 12           # up to 12,000 recent stories to match against (36 hours at about 300 an hour is ~11,000)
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


def search_window(now: datetime) -> str:
    """How far back a search looks. Google returns about 100 results by relevance, not time, so a search over a whole
    day showed a fresh article only once it ranked into those 100, sometimes hours late (4 Dec 2026). Each search runs
    every 30 minutes, so asking for the last hour catches every new article while it's new; once every 3 hours each
    search looks back a day instead, to pick up anything missed."""
    return "1d" if now.hour % 3 == 0 and now.minute < 30 else "1h"


def fetch_search(query: str, window: str = "1h") -> list[dict]:
    """Google News for the last hour, or day (sentiment._fetch_raw looks back a week)."""
    import requests

    r = requests.get("https://news.google.com/rss/search", params={"q": f"{query} when:{window}", "hl": "en-US", "gl": "US", "ceid": "US:en"},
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

    feed, search = feed or fetch_feed, search or (lambda q: fetch_search(q, search_window(now)))
    raw, stats = [], {"feeds": 0, "searches": 0, "failed": 0, "failed_names": [], "ok": [], "errors": {}}
    for outlet, url, hint in FEEDS:
        try:
            raw += [{**r, "hint": hint} for r in feed(url, outlet)]
            stats["feeds"] += 1
            stats["ok"].append(source_name(outlet, hint))
        except Exception as exc:
            stats["failed"] += 1
            why = f"{type(exc).__name__}{' ' + str(getattr(getattr(exc, 'response', None), 'status_code', '') or '')}".strip()
            stats["failed_names"].append(f"{outlet} ({why})")
            stats["errors"][source_name(outlet, hint)] = why
    for query, hint in due_searches(now):
        try:
            raw += [{**r, "hint": hint} for r in search(query)]
            stats["searches"] += 1
            stats["ok"].append(f"search '{query}'")
        except Exception as exc:
            stats["failed"] += 1
            code = getattr(getattr(exc, "response", None), "status_code", "")
            stats["failed_names"].append(f"search '{query}' ({type(exc).__name__} {code})".replace(" )", ")"))
            stats["errors"][f"search '{query}'"] = f"{type(exc).__name__} {code}".strip()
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


def merge(stories: list[dict], headlines: list[dict], now: datetime, strict: bool = True) -> tuple[list[dict], dict]:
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
                     "sources": [{"source": h["source"], "title": h["title"], "link": h["link"], "published": h["published"].isoformat(),
                                  "seen": now.isoformat()}],
                     "_words": words, "_new": True}
            pool.append(story)
            fresh.append(story)
            continue
        if strict and "sources" not in story:                    # its outlet list wasn't read: never overwrite it
            continue
        names = {str(x.get("source") or "").lower() for x in story.get("sources") or []}
        if h["source"].lower() in names:
            continue                                            # the same outlet again: nothing new
        story["outlets"] = int(story.get("outlets") or 1) + 1
        if len(story.get("sources") or []) < MAX_SOURCES:
            story["sources"] = list(story.get("sources") or []) + [
                {"source": h["source"], "title": h["title"], "link": h["link"], "published": h["published"].isoformat(),
                 "seen": now.isoformat()}]     # seen (7 Dec 2026): when the wire found this outlet, so a replay can count
                                               # the outlets a story had at any moment
        story["last_seen"] = now.isoformat()
        if not story.get("_new"):
            changed[story["id"]] = story
    clean = lambda s: {k: v for k, v in s.items() if not k.startswith("_")}     # noqa: E731
    return [clean(s) for s in fresh], {k: clean(v) for k, v in changed.items()}


def with_sources(db, stories: list[dict], headlines: list[dict], now: datetime) -> list[dict]:
    """The stories this round's headlines join, with their outlet lists read (24 Dec 2026, data review step 3: the lists
    of all 11,000 recent stories were read every 10 minutes, most of the database's reading, to use a few hundred).
    A headline joins by its words alone, so a trial run without the lists names exactly the stories that need theirs."""
    _fresh, joined = merge(stories, headlines, now, strict=False)
    ids, got = sorted(joined), {}
    for i in range(0, len(ids), 150):
        # a read that fails stops the round: widening a story from an empty list would lose its outlets
        for r in db.table("news_stories").select("id,sources").in_("id", ids[i:i + 150]).execute().data or []:
            got[r["id"]] = r.get("sources")
    # a story gone since (its keep date passed) is left out, so its headline starts a new one
    return [{**s, "sources": got[s["id"]]} if s["id"] in got else s for s in stories
            if s["id"] in got or s["id"] not in joined]


# 🚦 Each feed's and search's health (28 Dec 2026, fixes register H3): CoinDesk refused every pass for three weeks and
# Google News refuses some searches, each seen only as a line in the worker's log. The last success and the run of
# failures of every source are kept in app_settings "news_sources"; the freshness watch (freshness.py) lists a source
# with no success for FEED_MAX_HOURS, so Admin and the daily admin check see it. A search Google stopped after a 429
# was not asked, so it is neither a success nor a failure.
SOURCES_KEY = "news_sources"
FEED_MAX_HOURS = 6


def source_name(outlet: str, hint: str) -> str:
    """One name per feed (Yahoo Finance has two)."""
    return outlet if sum(o == outlet for o, _, _ in FEEDS) == 1 else f"{outlet} ({hint})"


def source_names() -> set[str]:
    return {source_name(o, h) for o, _, h in FEEDS} | {f"search '{q}'" for q, _ in SEARCHES}


def record_sources(db, now: datetime, stats: dict) -> None:
    """Keep each source's last success and failures in a row (sources no longer listed are dropped)."""
    try:
        rows = db.table("app_settings").select("value").eq("key", SOURCES_KEY).limit(1).execute().data or []
        kept = (rows[0].get("value") or {}) if rows else {}
    except Exception as exc:
        print(f"News sources' health not read ({type(exc).__name__})")
        kept = {}
    names = source_names()
    kept = {k: v for k, v in kept.items() if k in names and isinstance(v, dict)}
    for name in stats.get("ok") or []:
        kept[name] = {"ok": now.isoformat(), "failed": 0}
    for name, why in (stats.get("errors") or {}).items():
        was = kept.get(name) or {}
        kept[name] = {"ok": was.get("ok"), "failed": int(was.get("failed") or 0) + 1, "since": was.get("since") if was.get("failed") else now.isoformat(), "error": why}
    try:
        db.table("app_settings").upsert({"key": SOURCES_KEY, "value": kept, "updated_at": now.isoformat()}).execute()
    except Exception as exc:
        print(f"News sources' health not saved ({type(exc).__name__})")


def refusing(kept: dict, now: datetime) -> list[str]:
    """Sources failing with no success for FEED_MAX_HOURS: one plain line each."""
    out = []
    for name, v in sorted((kept or {}).items()):
        if not isinstance(v, dict) or not v.get("failed"):
            continue
        ok = v.get("ok") or v.get("since")
        try:
            hours = (now - datetime.fromisoformat(str(ok).replace("Z", "+00:00"))).total_seconds() / 3600
        except (TypeError, ValueError):
            hours = FEED_MAX_HOURS + 1
        if hours > FEED_MAX_HOURS:
            out.append(f"{name} refused {v['failed']} times in a row, no success for {hours:.0f} hours ({v.get('error')})")
    return out


def run(db, minute: int | None = None, now: datetime | None = None, feed=None, search=None) -> str:
    """Every 10 minutes (the 5-minute worker asks every time)."""
    if minute is not None and minute % 10 >= 5:
        return "not this time"
    now = now or datetime.now(timezone.utc)
    headlines, stats = collect(now, feed, search)
    record_sources(db, now, stats)
    since = (now - timedelta(hours=MATCH_HOURS)).isoformat()
    # every story of the last MATCH_HOURS, a page at a time: the database returns at most 1,000 rows a request, so one
    # request (asked for 3,000) saw only the latest few hours and older events' new reports started stories of their own
    # (4 Dec 2026, once more feeds brought about 300 stories an hour)
    recent = []
    for page in range(POOL_PAGES):
        got = (db.table("news_stories").select("id,story_key,words,outlets").gte("first_seen", since)
               .order("first_seen", desc=True).order("id", desc=True).range(page * 1000, page * 1000 + 999).execute().data or [])
        recent += got
        if len(got) < 1000:
            break
    recent = with_sources(db, recent, headlines, now)
    fresh, changed = merge(recent, headlines, now)
    for i in range(0, len(fresh), 200):
        db.table("news_stories").upsert(fresh[i:i + 200], on_conflict="story_key", ignore_duplicates=True).execute()
    for sid, s in list(changed.items())[:300]:
        db.table("news_stories").update({"outlets": s["outlets"], "sources": s["sources"], "last_seen": s["last_seen"]}).eq("id", sid).execute()
    if now.hour == 3 and (minute is None or minute < 10):      # once a day: stories past their keep date go
        db.table("news_stories").delete().lt("last_seen", (now - timedelta(days=KEEP_DAYS)).isoformat()).execute()
    tagged = []
    for _ in range(TAG_ROUNDS):                 # up to three batches a round, so a backlog clears within hours
        try:
            r = tag(db, now)
        except Exception as exc:
            r = f"tagging skipped ({type(exc).__name__})"
        tagged.append(r)
        if not r[:1].isdigit() or not r.startswith(f"{TAG_BATCH} of"):
            break
    tagged = "; ".join(tagged)
    more = sum(int(s["outlets"]) for s in changed.values())
    return (f"{stats['headlines']} headlines ({stats['feeds']} feeds, {stats['searches']} searches"
            + (f", failed: {', '.join(stats['failed_names'])}" if stats["failed"] else "") + f"): {len(fresh)} new stories, {len(changed)} widened ({more} outlets); {tagged}")


# ---------------------------------------------------------------------------------------------- step 2: tagging
# Each story two or more outlets carry is tagged once by the AI an admin picks for "news" (Admin → System; Claude by
# default, on its light model): its mood, the assets and topics it names, the event it belongs to (stories with the
# same thread are about one event), and a two-line summary for stories three or more outlets carry. From the
# headlines only. Prints counts and tokens only.
TAG_BATCH = 20
TAG_ROUNDS = 3
TAG_MIN_OUTLETS = 2
SUMMARY_MIN_OUTLETS = 3
STANDING_TOPICS = ("Interest rates", "Inflation", "Jobs", "Regulation", "Earnings", "AI boom", "Oil supply", "Tariffs and trade",
                   "Crypto ETFs", "Stablecoins", "Hacks and security", "Geopolitics", "Banks", "Housing")
LIGHT = {"claude": "claude-haiku-5-5"}

TAG = """You tag market news stories for MarketNavi, an app for people who follow crypto and US stocks.
For each story (its headline and other outlets' headlines on the same event) give:
- "mood": how the news reads for the assets it is about, -1 (clearly bad) to 1 (clearly good); 0 when neutral or mixed.
- "assets": the tickers it is clearly about: crypto (BTC, ETH, SOL, XRP …), US stocks (AAPL, NVDA, MSTR …), or these
  markets: Oil, Gold, USD, Rates. At most 4. Empty when it names none.
- "topics": 0 to 2 themes. Reuse a name from the topic list given when one fits; a new name only for a theme that is
  clearly new (2 to 4 words, title case).
- "thread": a short lower-case slug for the event (e.g. "nsa-crypto-warning"). Reuse a slug from the thread list given
  when the story is about the same event; otherwise a new one.
- "summary": only when asked for the story: two plain sentences of what happened and who reported it, from the
  headlines only; no advice, no forecasts. Otherwise "".
- "expected": "expected" when the story is about something that was announced or scheduled beforehand and has now
  happened or been decided (an approval, a launch, an upgrade going live, a listing, earnings, a rate decision, a token
  unlock); "surprise" when it came without warning (a hack, a sudden move, an unexpected ruling); "" when unclear.
- "event_date": the date of a scheduled future event the story names (YYYY-MM-DD, e.g. an upgrade on a stated day),
  only when the headline gives the date; otherwise "".
Reply with JSON only: [{"i": <number>, "mood": <-1..1>, "assets": [...], "topics": [...], "thread": "...", "summary": "...",
"expected": "...", "event_date": "..."}]"""


def _json_list(text: str) -> list:
    """Every complete {...} item in the answer, even when it was cut off before the list closed."""
    import json

    out, depth, start, quoted, escaped = [], 0, None, False, False
    for i, ch in enumerate(text or ""):
        if quoted:
            escaped = not escaped and ch == "\\"
            if ch == '"' and not escaped:
                quoted = False
            continue
        if ch == '"':
            quoted = True
        elif ch == "{":
            depth += 1
            start = i if depth == 1 else start
        elif ch == "}" and depth:
            depth -= 1
            if not depth and start is not None:
                try:
                    out.append(json.loads(text[start:i + 1]))
                except ValueError:
                    pass
    return out


def tag(db, now: datetime | None = None, chat=None) -> str:
    """Tag the untagged stories (newest first, a batch a round). Returns a short count."""
    import os

    import ai_providers

    now = now or datetime.now(timezone.utc)
    rows = (db.table("news_stories").select("id,title,sources,outlets,summary,tagged_at")
            .gte("first_seen", (now - timedelta(hours=24)).isoformat()).gte("outlets", TAG_MIN_OUTLETS)
            .order("outlets", desc=True).limit(400).execute().data or [])
    # untagged ones, and tagged ones that have since reached three outlets and have no summary yet (asked once:
    # an answer without one stores "", so it isn't asked again)
    todo = [r for r in rows if not r.get("tagged_at") or (int(r.get("outlets") or 0) >= SUMMARY_MIN_OUTLETS and r.get("summary") is None)][:TAG_BATCH]
    if not todo:
        return "nothing to tag"
    recent = (db.table("news_stories").select("topics,thread,title").gte("first_seen", (now - timedelta(days=3)).isoformat())
              .not_.is_("tagged_at", "null").order("outlets", desc=True).limit(300).execute().data or [])
    topics = list(dict.fromkeys([*STANDING_TOPICS, *[t for r in recent for t in (r.get("topics") or [])]]))[:60]
    threads, seen = [], set()
    for r in recent:
        if r.get("thread") and r["thread"] not in seen and len(threads) < 40:
            seen.add(r["thread"]); threads.append(f"{r['thread']}: {str(r.get('title') or '')[:90]}")
    listing = []
    for i, r in enumerate(todo):
        others = [str(s.get("title") or "") for s in (r.get("sources") or [])[1:4]]
        want = int(r.get("outlets") or 0) >= SUMMARY_MIN_OUTLETS and r.get("summary") is None
        listing.append(f"{i}. {r['title']}" + (" | also: " + " | ".join(others) if others else "") + (" [summary wanted]" if want else ""))
    text = ("Topics in use: " + "; ".join(topics) + "\nRecent threads:\n" + "\n".join(threads)
            + "\n\nStories:\n" + "\n".join(listing))
    if chat is None:
        provider = ai_providers.pick("news", ai_providers.app_choice(db, "news"))
        if not ai_providers.available(provider):
            return "no AI available"
        light = os.getenv("NEWS_AI_MODEL") or LIGHT.get(provider)
        state = {}

        def chat(system, body, n):
            text, finished = ai_providers.chat(provider, system, [{"role": "user", "content": body}], max_tokens=n,
                                               json_only=True, timeout=120, model_name=light)
            state["cut"] = not finished
            return text
    try:
        raw = chat(TAG, text, 8000)
        answer = _json_list(raw)
    except Exception as exc:
        return f"tagging failed ({str(exc)[:100]})"
    done = 0
    state_cols: dict = {}
    for a in answer if isinstance(answer, list) else []:
        try:
            r = todo[int(a.get("i"))]
            mood = max(-1.0, min(1.0, float(a.get("mood") or 0)))
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
        patch = {"sentiment": round(mood, 2), "assets": [str(x)[:12] for x in (a.get("assets") or [])][:4],
                 "topics": [str(x)[:40] for x in (a.get("topics") or [])][:2], "thread": str(a.get("thread") or "")[:60] or None,
                 "tagged_at": now.isoformat()}
        if int(r.get("outlets") or 0) >= SUMMARY_MIN_OUTLETS:
            patch["summary"] = str(a.get("summary") or "")[:500]
        # 7 Dec 2026, for the news signal's "sell the news": expected or a surprise, and a scheduled date it names
        extra = {"expected": a.get("expected") if a.get("expected") in ("expected", "surprise") else None,
                 "event_on": str(a.get("event_date"))[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(a.get("event_date") or "")) else None}
        if state_cols.get("extra", True):
            try:
                db.table("news_stories").update({**patch, **extra}).eq("id", r["id"]).execute()
                done += 1
                continue
            except Exception:
                state_cols["extra"] = False         # sql/2027-01-11_news_expected.sql not run yet: tag as before
        db.table("news_stories").update(patch).eq("id", r["id"]).execute()
        done += 1
    note = "" if done else f" (answer of {len(raw or '')} characters had no usable items)"
    return f"{done} of {len(todo)} stories tagged" + note
