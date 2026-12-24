"""📢 Breaking-news bulletins (30 Nov 2026; from Ripples since 4 Dec 2026).

Every 10 minutes, right after the news wire (news_wire.py, the stories Ripples shows), the background worker
(run_alerts.py) looks for a massive market story, and on the rare round it finds one it writes a bulletin. Since
8 Dec 2026 bulletins publish themselves (Angus: like the daily videos, no waiting for him): once its special video is
made (special_video.py) the bulletin goes into the app, every member gets an alert, the video goes to the social
channels, and the owner gets an email (and the posting pack for the channels posted by hand). If the video fails, or
hasn't come after PUBLISH_AFTER_MIN minutes, the bulletin publishes on its own. Admin → Bulletins can withdraw one.

It used to run its own news searches once an hour; it now reads Ripples' stories, so the app has one source of news,
sees a story within minutes, and knows how widely it spread. A story counts only when all of these hold:
- new and spreading: first seen in the last FRESH_HOURS, and already carried by at least MIN_OUTLETS different
  outlets (a story that leaps from 2 to 15 outlets in an hour is the clearest sign of breaking news). Big events are
  often told in many differently worded stories instead, so Ripples' threads count too (8 Dec 2026): a thread whose
  stories from the last FRESH_HOURS reach THREAD_OUTLETS different outlets is rated as one event, with its headlines
  together (the quantum-computing scare of 3 Dec 2026 ran to 260 stories and 42 outlets in three hours, yet no single
  story passed 21 outlets until a day later);
- not drafted before (its key words don't match an earlier bulletin's);
- very important: an AI rates it at least MIN_IMPORTANCE out of 10 for crypto and stock investors in general (9 to 10
  is kept for rare, market-wide events), or at least MOVE_IMPORTANCE when Bitcoin has moved hard at the same time
  (MOVE_1H in an hour or MOVE_24H in a day) or the S&P 500 has (MOVE_SPX in its latest session; added 11 Dec 2026
  after the 3.3% fall of 10 Dec: the rater was told only Bitcoin's move, rated the sell-off 7, and no bulletin came).
  Wide coverage alone isn't enough: big political news can be small
  market news, and the rating tells those apart;
- and the caps allow it: at most one draft a day and MAX_PER_MONTH a month (drafts that were skipped count too).

Each story is rated once (again only when its outlets have grown by half since), and every rating goes in a log
(app_settings "breaking_log", shown in Admin → Bulletins) so near misses can be seen and the bar tuned. If the chosen
AI fails (busy, out of credit, any error), the next AI with a key is asked instead.

The bulletin itself is written by the AI from the headlines only: a short title, two or three plain sentences, and
what MarketNavi's readings show now. Described, never advice. Prints counts only.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

FRESH_HOURS = 3
MIN_OUTLETS = 8
MIN_IMPORTANCE = 9
MOVE_IMPORTANCE = 7
MOVE_1H, MOVE_24H = 5.0, 7.0           # Bitcoin, percent (24h was 10 until 8 Dec 2026)
MOVE_SPX = 2.5                          # the S&P 500 (SPY) in its latest session, percent (11 Dec 2026)
SPX_FRESH_H = 20                        # a session counts only while this recent (hours since it started)
THREAD_OUTLETS, THREAD_STORIES = 20, 3  # a thread: outlets and stories within FRESH_HOURS
MAX_PER_MONTH = 6
CANDIDATES = 8                          # the most widely carried new stories looked at each round
RERATE_GROWTH = 1.5                     # rate a story again once its outlets have grown by half
LOG_KEY, LOG_KEEP = "breaking_log", 60
PUBLISH_AFTER_MIN = 60                  # a draft whose video hasn't come by then publishes without it

RATE = """You rate news stories for MarketNavi, an app for people who follow crypto and US stocks.
For each story give importance 0 to 10 for crypto and stock investors in general:
10 = rare, market-wide and historic (an emergency Fed move, a major exchange collapsing, war breaking out between
major powers, a landmark law or court ruling for crypto, a sharp sell-off or surge across whole markets);
9 = very rare and market-wide (an unscheduled policy shock, a top-five coin or mega-cap company in crisis);
7 to 8 = big for one market or sector; 5 to 6 = notable; 0 to 4 = routine (price updates, opinions, forecasts,
company results, scheduled data already expected, ads, listicles).
Be strict: most stories, even widely reported ones, are 6 or below; political news matters only when it moves markets. Rate the event, not the wording; rumours and opinion pieces are 0 to 3.
Some items are threads: one event told in many stories at once (their headlines are listed together with how many
outlets carried them). Dozens of outlets on one event within hours is itself a sign of a big event. A move of
10% or more within 24 hours for Bitcoin or the whole crypto market, or 3% or more in a day for the S&P 500, is a
market-wide move (9 to 10), not a routine price update; the market move now is given below the list.
Reply with JSON only: [{"i": <number>, "importance": <0-10>, "market": "crypto"|"stock"|"both", "why": "<8 words>"}]"""

WRITE = """Write a short MarketNavi news bulletin about this story, from the headlines given (nothing else).
Plain, calm words for everyday readers; no hype, no exclamation marks; never say what to buy, sell or do.
Call a fall a "crash" only when at least two of the best-known outlets given (Reuters, Bloomberg, the Financial Times,
the Wall Street Journal, CNBC and their like) use the word in their own headlines as a description, not inside quotes or
as a question. Then say who called it that, e.g. "what Reuters and Bloomberg called a crash". If they don't, or they
disagree, say "sharp fall" or "sell-off". Only count headlines in English. Crypto sites, blogs and social posts never
count. Always give the percentage and period from the market move given below.
Reply with JSON only: {"title": "<at most 70 characters>", "summary": "<two or three sentences: what happened, when,
who reported it: name the first outlets given (the best-known, in that order), then how many more outlets carried it,
e.g. "Reported by Reuters, CNBC and Bloomberg, and 20 more outlets"; always "outlets", never "sources" or "papers">", "readings": "<one or two sentences: what MarketNavi's readings given below show right now,
described, or empty if none are given>"}"""


# Advice wording that keeps a draft out (the Trade Log coach's list, less the words news reports use normally).


def _rows(query) -> list[dict]:
    try:
        return query.execute().data or []
    except Exception:
        return []


def _when(text) -> float | None:
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def story_key(title: str) -> str:
    import news_filter

    return " ".join(sorted(news_filter.content_words(title)))[:300]


def seen_before(title: str, keys: list[str]) -> bool:
    import news_filter

    words = news_filter.content_words(title)
    return any(news_filter.same_event(words, frozenset(k.split())) for k in keys if k)


# The best-known outlets, named first in a bulletin and its video (11 Dec 2026, Angus: leading with small regional
# papers looks less credible). Lower is better; matched on the outlet's name, case and punctuation aside.
MAJOR_OUTLETS = ["Reuters", "Bloomberg", "Associated Press", "AP News", "The Wall Street Journal", "Wall Street Journal",
                 "Financial Times", "CNBC", "The New York Times", "New York Times", "BBC", "The Washington Post",
                 "Washington Post", "MarketWatch", "Barron's", "Yahoo Finance", "CNN", "Fox Business", "The Economist",
                 "Fortune", "Forbes", "Business Insider", "Axios", "The Guardian", "Nikkei Asia", "CoinDesk", "The Block",
                 "Cointelegraph", "Decrypt", "Investing.com", "Politico", "NPR", "CBS News", "ABC News", "NBC News",
                 "Los Angeles Times", "USA Today", "The Hill", "Benzinga", "Motley Fool", "The Motley Fool", "Kiplinger"]
_MAJOR = {re.sub(r"[^a-z0-9]", "", n.lower()): i for i, n in enumerate(MAJOR_OUTLETS)}


def outlet_rank(name) -> int:
    """Where an outlet stands: its place in MAJOR_OUTLETS, or a large number for the rest (kept in their order)."""
    return _MAJOR.get(re.sub(r"[^a-z0-9]", "", str(name or "").lower()), 999)


def is_major(name) -> bool:
    return outlet_rank(name) < 999


def lead_with_majors(items: list[dict]) -> list[dict]:
    """[{source, title, ...}] with one entry per outlet, the best-known first (the rest keep their order)."""
    seen, out = set(), []
    for x in sorted(items, key=lambda x: outlet_rank(x.get("source"))):
        k = str(x.get("source") or "").strip().lower()
        if k and k not in seen and x.get("title"):
            seen.add(k)
            out.append(x)
    return out


def candidates(db, now: datetime, hours: float = FRESH_HOURS) -> list[dict]:
    """New stories Ripples already sees spreading: [{id, title, source, link, published, outlets, also}], the most
    widely carried first."""
    rows = _rows(db.table("news_stories").select("id,title,link,source,first_seen,outlets,sources")
                 .gte("first_seen", (now - timedelta(hours=hours)).isoformat()).gte("outlets", MIN_OUTLETS)
                 .order("outlets", desc=True).limit(CANDIDATES))
    out = []
    for r in rows:
        if int(r.get("outlets") or 0) < MIN_OUTLETS or not r.get("title"):
            continue
        srcs = [x for x in (r.get("sources") or []) if isinstance(x, dict)]
        every = lead_with_majors([{"title": r["title"], "source": r.get("source"), "link": r.get("link"),
                                   "published": r.get("first_seen")}]
                                 + [{"title": x.get("title"), "source": x.get("source"), "link": x.get("link"),
                                     "published": x.get("published")} for x in srcs])
        lead = every[0] if every else {"title": r["title"], "source": r.get("source"), "link": r.get("link")}
        out.append({"id": r.get("id"), "title": r["title"], "source": lead.get("source"), "link": lead.get("link"),
                    "published": r.get("first_seen"), "outlets": int(r.get("outlets") or 0), "also": every[1:7],
                    "lead_title": lead.get("title"),
                    "majors": sum(1 for x in every if is_major(x.get("source")))})
    return sorted(out, key=lambda x: -x["outlets"])


def thread_candidates(db, now: datetime, hours: float = FRESH_HOURS) -> list[dict]:
    """Ripples' threads spreading now: the stories first seen in the last FRESH_HOURS, grouped by thread, kept when
    they reach THREAD_OUTLETS different outlets and THREAD_STORIES stories. Shaped like candidates(), plus "thread"
    and "stories"; the widest story gives the title, the next ones go in "also"."""
    rows = _rows(db.table("news_stories").select("id,title,link,source,first_seen,outlets,sources,thread")
                 .gte("first_seen", (now - timedelta(hours=hours)).isoformat()).not_.is_("thread", "null")
                 .order("first_seen", desc=True).limit(2000))
    groups: dict[str, list[dict]] = {}
    for r in rows:
        if r.get("thread") and r.get("title"):
            groups.setdefault(str(r["thread"]), []).append(r)
    out = []
    for slug, rs in groups.items():
        names = {str(x.get("source") or "").strip().lower() for r in rs
                 for x in [{"source": r.get("source")}] + [y for y in (r.get("sources") or []) if isinstance(y, dict)]}
        names.discard("")
        if len(names) < THREAD_OUTLETS or len(rs) < THREAD_STORIES:
            continue
        rs = sorted(rs, key=lambda r: -int(r.get("outlets") or 0))
        top = rs[0]
        every = lead_with_majors([{"title": r.get("title"), "source": r.get("source"), "link": r.get("link"),
                                   "published": r.get("first_seen")} for r in rs]
                                 + [{"title": y.get("title"), "source": y.get("source"), "link": y.get("link"),
                                     "published": y.get("published")} for r in rs for y in (r.get("sources") or [])
                                    if isinstance(y, dict)])
        lead = every[0] if every else {"source": top.get("source"), "link": top.get("link")}
        out.append({"id": f"thread:{slug}", "thread": slug, "title": top["title"], "source": lead.get("source"),
                    "link": lead.get("link"), "published": min(str(r.get("first_seen")) for r in rs),
                    "outlets": len(names), "stories": len(rs), "also": every[1:7], "lead_title": lead.get("title"),
                    "majors": sum(1 for x in every if is_major(x.get("source")))})
    return sorted(out, key=lambda x: -x["outlets"])


def load_log(db) -> list[dict]:
    rows = _rows(db.table("app_settings").select("value").eq("key", LOG_KEY).limit(1))
    value = rows[0].get("value") if rows else None
    return value.get("checks", []) if isinstance(value, dict) else []


def save_log(db, checks: list[dict], now: datetime) -> None:
    try:
        db.table("app_settings").upsert({"key": LOG_KEY, "value": {"checks": checks[-LOG_KEEP:]},
                                         "updated_at": now.isoformat()}).execute()
    except Exception:
        pass


def bitcoin_move(get=None) -> dict:
    """Bitcoin's change over the last hour and day (Coinbase hourly candles), percent; {} when unavailable."""
    import requests

    get = get or requests.get
    try:
        rows = get("https://api.exchange.coinbase.com/products/BTC-USD/candles", params={"granularity": 3600},
                   timeout=15, headers={"User-Agent": "MarketNavi"}).json()
        closes = [float(r[4]) for r in sorted(rows, key=lambda r: r[0])]
        if len(closes) < 25:
            return {}
        return {"h1": round((closes[-1] / closes[-2] - 1) * 100, 2), "h24": round((closes[-1] / closes[-25] - 1) * 100, 2)}
    except Exception:
        return {}


def _json(text: str):
    m = re.search(r"(\[.*\]|\{.*\})", text or "", re.S)
    return json.loads(m.group(1)) if m else None


def readings_text(db) -> str:
    """What MarketNavi's readings show now: each market's news sentiment, for the bulletin's last line."""
    import sentiment_series

    rows = _rows(db.table("market_mood").select("market_key,sentiment_score").in_("market_key", ["crypto", "stock"]))
    bits = []
    for r in rows:
        v = sentiment_series.shown(r.get("sentiment_score"))
        if v is not None:
            bits.append(f"{'Crypto' if r['market_key'] == 'crypto' else 'Stock'} market news sentiment {v:+.0f} (of -100 to +100)")
    return "; ".join(bits)


def run(db, minute: int | None = None, now: datetime | None = None, chat=None, get=None, spx_load=None,
        force_hours: float | None = None) -> str:
    """Every 10 minutes, right after the news wire (minute % 10 < 5, as the worker runs every 5). Returns a count.
    force_hours (by hand only, Angus 11 Dec 2026): the most important story of that many hours becomes a draft now,
    whatever the bar, the caps and earlier ratings (the market move is today's)."""
    if minute is not None and minute % 10 >= 5:
        return "not this time"
    now = now or datetime.now(timezone.utc)
    if force_hours:
        return _forced(db, now, force_hours, chat, get, spx_load)
    stale = publish_stale(db, now)
    recent = _rows(db.table("bulletins").select("created_at,story_key,status").gte(
        "created_at", (now - timedelta(days=31)).isoformat()).order("created_at", desc=True).limit(50))
    if stale:
        return f"published {stale} waiting too long for its video"
    if len(recent) >= MAX_PER_MONTH:
        return "month's cap reached"
    if any((_when(r.get("created_at")) or 0) > (now - timedelta(hours=24)).timestamp() for r in recent):
        return "one already today"
    keys = [r.get("story_key") or "" for r in recent]
    threads = [t for t in thread_candidates(db, now) if not any(f"thread:{t['thread']}" in k for k in keys)
               and not seen_before(t["title"], keys)]
    in_threads = {a.get("title") for t in threads for a in [t] + t["also"]}
    stories = threads + [s for s in candidates(db, now) if s["title"] not in in_threads and not seen_before(s["title"], keys)]
    stories = sorted(stories, key=lambda x: -x["outlets"])[:CANDIDATES]
    if not stories:
        return f"no new story on {MIN_OUTLETS}+ outlets"
    log = load_log(db)
    rated_at = {}
    for c in log:
        rated_at[str(c.get("id"))] = max(rated_at.get(str(c.get("id")), 0), int(c.get("outlets") or 0))
    stories = [s for s in stories if str(s["id"]) not in rated_at or s["outlets"] >= RERATE_GROWTH * rated_at[str(s["id"])]]
    if not stories:
        return "big stories already rated"

    chat = chat or default_chat(db)
    if chat is None:
        return "no AI available"
    move = dict(bitcoin_move(get))
    spx = sp500_move(spx_load, now)
    if spx is not None:
        move["spx"] = spx
    try:
        rated = rate(stories, chat, move)
    except Exception as exc:
        return f"rating failed ({str(exc)[:80]})"
    big_move = (abs(move.get("h1", 0)) >= MOVE_1H or abs(move.get("h24", 0)) >= MOVE_24H
                or abs(move.get("spx") or 0) >= MOVE_SPX)
    bar = MOVE_IMPORTANCE if big_move else MIN_IMPORTANCE
    best = None
    for i, score, market, why in rated:
        log.append({"id": stories[i]["id"], "title": str(stories[i]["title"])[:160], "outlets": stories[i]["outlets"],
                    "stories": stories[i].get("stories", 1),
                    "importance": score, "market": market, "why": str(why or "")[:80], "bar": bar, "at": now.isoformat()})
        if score >= bar and (best is None or score > best[1] or (score == best[1] and stories[i]["outlets"] > stories[best[0]]["outlets"])):
            best = (i, score, market)
    save_log(db, log, now)
    if best is None:
        top = max((r[1] for r in rated), default=0)
        return f"{len(stories)} big stories rated, none massive (top {top:g} of 10, bar {bar})"
    try:
        row = draft(db, stories[best[0]], best[1], best[2], move, chat)
    except Exception as exc:
        return f"writing failed ({str(exc)[:80]})"
    if row is None:
        return "draft not usable"
    db.table("bulletins").insert(row).execute()
    # The worker now makes its video (special_video.py), which publishes it when ready (publish below).
    return "1 draft written"


FALLBACK = ("claude", "grok", "chatgpt", "gemini")


def _forced(db, now: datetime, hours: float, chat, get, spx_load) -> str:
    keys = [r.get("story_key") or "" for r in _rows(db.table("bulletins").select("story_key").gte(
        "created_at", (now - timedelta(days=31)).isoformat()).limit(50))]
    threads = [t for t in thread_candidates(db, now, hours) if not seen_before(t["title"], keys)]
    in_threads = {a.get("title") for t in threads for a in [t] + t["also"]}
    stories = threads + [s for s in candidates(db, now, hours) if s["title"] not in in_threads and not seen_before(s["title"], keys)]
    stories = sorted(stories, key=lambda x: -x["outlets"])[:CANDIDATES]
    if not stories:
        return f"no story on {MIN_OUTLETS}+ outlets in {hours:g} hours"
    chat = chat or default_chat(db)
    if chat is None:
        return "no AI available"
    move = dict(bitcoin_move(get))
    spx = sp500_move(spx_load, now)
    if spx is not None:
        move["spx"] = spx
    rated = rate(stories, chat, move)
    if not rated:
        return "rating failed"
    i, score, market, _ = max(rated, key=lambda r: (r[1], stories[r[0]]["outlets"]))
    row = draft(db, stories[i], score, market, move, chat)
    if row is None:
        return "draft not usable"
    db.table("bulletins").insert(row).execute()
    return f"1 draft written by hand ({score:g} of 10, {stories[i]['outlets']} outlets)"


def default_chat(db=None):
    """The AI that rates and writes: the admin's choice for briefings first, then every other AI with a key, in turn,
    when one fails (busy, out of credit, any error). None when no AI is set up."""
    import ai_providers

    first = ai_providers.pick("briefing", ai_providers.app_choice(db, "briefing") if db is not None else None)
    order = [p for p in dict.fromkeys([first, *FALLBACK]) if p in ai_providers.PROVIDERS and ai_providers.available(p)]
    if not order:
        return None

    def chat(system, text, n):
        last = None
        for p in order:
            try:
                return ai_providers.chat(p, system, [{"role": "user", "content": text}], max_tokens=n, json_only=True,
                                         timeout=90)[0]
            except Exception as exc:          # busy, no credit, timed out: the next AI
                last = exc
        raise last or RuntimeError("no AI answered")
    return chat


def sp500_move(load=None, now: datetime | None = None) -> float | None:
    """The S&P 500's move in its latest session (SPY daily candles, the forming one included), percent; None when
    unknown or when that session is older than SPX_FRESH_H hours."""
    try:
        if load is None:
            import chart_data

            load = chart_data.load_candles
        c = load("equity", "SPY", "1D", "1M")["candles"].dropna(subset=["close"])
        if len(c) < 2:
            return None
        now = now or datetime.now(timezone.utc)
        start = c.index[-1]
        start = start.tz_localize("UTC") if getattr(start, "tzinfo", None) is None else start
        if (now - start.to_pydatetime()).total_seconds() > SPX_FRESH_H * 3600:
            return None
        return round((float(c["close"].iloc[-1]) / float(c["close"].iloc[-2]) - 1) * 100, 2)
    except Exception:
        return None


def move_words(move: dict | None) -> str:
    """The market move in words for the AI and the bulletin."""
    if not move:
        return ""
    bits = []
    if "h1" in move:
        bits.append(f"Bitcoin {move.get('h1', 0):+.1f}% in the last hour, {move.get('h24', 0):+.1f}% in a day")
    if move.get("spx") is not None:
        bits.append(f"the S&P 500 {move['spx']:+.1f}% in its latest session")
    return "; ".join(bits)


def rate(stories: list[dict], chat, move: dict | None = None) -> list[tuple[int, float, str, str]]:
    """The AI's ratings: [(story index, importance, market, why)]. A thread is listed with its other headlines."""
    def line(i, s):
        if s.get("thread"):
            heads = "; ".join(str(a.get("title") or "")[:110] for a in s["also"][:4])
            return f"{i}. THREAD: {s['title']} ({s['stories']} stories, {s['outlets']} outlets in {FRESH_HOURS} hours; also: {heads})"
        return f"{i}. {s['title']} ({s['source']}; {s['outlets']} outlets)"
    listing = "\n".join(line(i, s) for i, s in enumerate(stories))
    if move_words(move):
        listing += f"\nMarket move now: {move_words(move)}."
    rated = _json(chat(RATE, listing, 1200)) or []
    out = []
    for r in rated if isinstance(rated, list) else []:
        try:
            i, score = int(r.get("i")), float(r.get("importance"))
        except (TypeError, ValueError, AttributeError):
            continue
        if 0 <= i < len(stories):
            out.append((i, score, r.get("market") if r.get("market") in ("crypto", "stock", "both") else "both", r.get("why") or ""))
    return out


def draft(db, story: dict, importance: float, market: str, move: dict, chat) -> dict | None:
    """The bulletin row for a story (None only when the AI gave no title or summary). Advice-like wording no longer
    throws a bulletin away (8 Dec 2026): missing real news over "should" costs more, and every bulletin, video and
    page already says it is not advice. The writing prompt still asks for descriptive wording."""
    # each headline with its outlet (12 Dec 2026): the writer can only follow the crash rule (what the best-known outlets
    # themselves call it) if it can see who wrote each headline
    pairs = [(story.get("source"), story["title"])] + [(a.get("source"), a.get("title")) for a in story["also"]]
    heads = [f"{src}: {title}" if src else title for src, title in pairs if title]
    readings = readings_text(db)
    moved = move_words(move)
    words = _json(chat(WRITE, "Headlines:\n- " + "\n- ".join(h for h in heads if h)
                       + "\nOutlets, best-known first: " + ", ".join(dict.fromkeys(
                           [n for n in [story.get("source")] + [x.get("source") for x in story.get("also") or []] if n]))[:300]
                       + f" ({story['outlets']} outlets in all)"
                       + (f"\nMarket move now: {moved}" if moved else "")
                       + (f"\nMarketNavi's readings now: {readings}" if readings else ""), 800)) or {}
    text = " ".join(str(words.get(k) or "") for k in ("title", "summary", "readings"))
    if not words.get("title") or not words.get("summary"):
        return None
    key = story_key(story["title"]) + (f" thread:{story['thread']}" if story.get("thread") else "")
    return {"story_key": key[:400], "market": market, "title": str(words["title"])[:120],
            "summary": str(words["summary"])[:900], "readings": str(words.get("readings") or "")[:500],
            # "outlets" on the first source: how many outlets carried it in all (only 6 are listed; 11 Dec 2026 the
            # video said 6 on screen and 23 in words)
            "sources": [{"title": story.get("lead_title") or story["title"], "source": story["source"], "link": story["link"],
                         "published": story["published"], "outlets": story["outlets"],
                         "majors": story.get("majors", 0)}] + story["also"][:5],
            "importance": importance, "move": moved, "status": "draft"}


def publish(db, row: dict, video: dict | None = None, now: datetime | None = None) -> str:
    """Publish a bulletin without waiting for anyone (8 Dec 2026): into the app (Snapshot, Passage Plans), an alert
    for every member, and an email to the owner. Its video, when ready, goes to the social channels on the worker's
    next round (special_video.post_due). Only a draft is published, so a bulletin is never announced twice."""
    now = now or datetime.now(timezone.utc)
    current = _rows(db.table("bulletins").select("id,status").eq("id", row["id"]).limit(1))
    if current and current[0].get("status") != "draft":
        return "already decided"
    try:
        db.table("bulletins").update({"status": "published", "decided_at": now.isoformat(), "decided_by": None}).eq(
            "id", row["id"]).execute()
    except Exception as exc:
        return f"not published ({type(exc).__name__})"
    try:
        import crew_posts
        captain = crew_posts.announce_breaking(db, row)     # the Captain tells the chat (8 Dec 2026)
    except Exception as exc:
        captain = f"skipped ({type(exc).__name__})"
    return (f"published; members alerted {alert_members(db, row)}; captain {captain}; "
            f"email {tell_admin(row, video=video, failed=video is None)}")


def publish_stale(db, now: datetime) -> int:
    """Drafts still waiting for their video after PUBLISH_AFTER_MIN minutes publish without it. How many."""
    rows = _rows(db.table("bulletins").select("*").eq("status", "draft").gte(
        "created_at", (now - timedelta(days=2)).isoformat()).limit(5))
    n = 0
    for r in rows:
        made = _when(r.get("created_at"))
        if made and made < (now - timedelta(minutes=PUBLISH_AFTER_MIN)).timestamp():
            n += publish(db, r, None, now).startswith("published")
    return n


def alert_members(db, row: dict) -> int:
    """📢 An alert for every member (Alerts, and their phone if notifications are on), as Admin → Broadcast reaches
    them: everyone but paused and barred accounts. Tapping it opens Quick Snapshot, where the bulletin shows."""
    try:
        ids = [r["user_id"] for r in (db.rpc("_broadcast_targets", {"p_audience": "all", "p_user": None}).execute().data or [])]
    except Exception:
        try:                               # the broadcast list isn't reachable: every profile, less paused ones
            paused = {r["user_id"] for r in _rows(db.table("member_pauses").select("user_id"))}
            try:
                import crew_posts
                paused |= {v.get("id") for v in crew_posts.accounts(db).values()}     # the crew get no alerts
            except Exception:
                pass
            ids = [r["user_id"] for r in _rows(db.table("profiles").select("user_id")) if r.get("user_id") not in paused]
        except Exception:
            return 0
    msg = f"Breaking news: {row['title']}"[:300]
    rows = [{"user_id": u, "alert_type": "breaking", "asset_name": "", "asset_symbol": "breaking", "message": msg}
            for u in dict.fromkeys(ids)]
    n = 0
    for i in range(0, len(rows), 200):
        try:
            db.table("user_notifications").insert(rows[i:i + 200]).execute()
            n += len(rows[i:i + 200])
        except Exception:
            pass
    return n


def notify_admins(db, row: dict, video: bool) -> int:
    """📱 A notification in the app (and on their phones, if push is on) for every admin: tapping it opens Admin →
    Bulletins, where the video plays and Publish or Skip are (Angus, 30 Nov 2026). Returns how many were written."""
    try:
        ids = [r["user_id"] for r in (db.table("profiles").select("user_id").eq("role", "admin").execute().data or [])]
    except Exception:
        return 0
    msg = (f"Ready to check: {row['title']}. Watch the special, then publish or skip it." if video
           else f"Waiting: {row['title']}. The video couldn't be made; you can publish the bulletin on its own.")
    n = 0
    for uid in ids:
        try:
            db.table("user_notifications").insert({"user_id": uid, "alert_type": "bulletin", "asset_name": "", "asset_symbol": "bulletin",
                                                   "message": msg}).execute()
            n += 1
        except Exception:
            pass
    return n


def tell_admin(row: dict, video: dict | None = None, failed: bool = False) -> str:
    """The email that a bulletin was published (8 Dec 2026: they publish themselves), to the address the posting pack
    goes to. With a video, its button opens the special's posting pack (17 Dec 2026: the separate pack email from
    social_post.py never arrived, while this one did; Angus approved one email doing both)."""
    import os

    to = (os.getenv("BULLETIN_TO") or os.getenv("SOCIAL_PACK_TO") or "").strip()
    if not (to and os.getenv("RESEND_API_KEY")):
        return "skipped (no address)"
    import beta_worker
    from email_brand import render_email

    lines = [row["title"], row["summary"], f"Rated {float(row.get('importance') or 0):g} of 10, from "
             f"{len(row.get('sources') or [])} outlets." + (f" {row['move']}." if row.get("move") else ""),
             "It's live: in Quick Snapshot and the next Passage Plans, and every member has an alert."]
    button = ("See it in Admin → Bulletins", "https://app.marketnavi.ai/#admin/bulletins")
    if video:
        lines.append("Its special video goes to YouTube, X and Telegram within 5 minutes. Open the video pack to post "
                     "it by hand to TikTok, Facebook, Instagram and Threads: it saves the video to your phone and has "
                     "each app's caption ready to copy.")
        try:
            import social_post
            day = f"special-{int(row['id'])}"
            caps = social_post.special_captions({"title": row["title"], "summary": row.get("summary") or ""})
            button = ("Open the video pack", social_post.pack_link(day, caps, social_post.urls(day, video.get("made_at"))))
        except Exception as exc:
            print(f"posting pack link not made ({type(exc).__name__})", flush=True)
    elif failed:
        lines.append("Its special video couldn't be made this time, so the bulletin went out on its own.")
    foot = "If anything in it is wrong, withdraw it in Admin → Bulletins (app.marketnavi.ai/#admin/bulletins)."
    if video:
        foot = f"Watch: tall {video.get('port', '')} · wide {video.get('land', '')}. " + foot
    page, plain = render_email("Breaking news published", lines, button=button,
                               tone="info", footnote=foot, preheader=row["title"])
    return "sent" if beta_worker._send_resend(to, "Breaking news published: " + row["title"], page, plain) else "failed"


def latest_published(db, hours: int = 24, now: datetime | None = None) -> dict | None:
    """The newest bulletin published in the last `hours` (for the Passage Plan and the app)."""
    now = now or datetime.now(timezone.utc)
    rows = _rows(db.table("bulletins").select("title,summary,readings,decided_at,market").eq("status", "published")
                 .gte("decided_at", (now - timedelta(hours=hours)).isoformat()).order("decided_at", desc=True).limit(1))
    return rows[0] if rows else None


if __name__ == "__main__":   # by hand: python breaking_news.py --force <hours>
    import sys

    from supabase import create_client
    import os

    if len(sys.argv) == 3 and sys.argv[1] == "--force":
        client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
        print(f"Breaking news: {run(client, force_hours=float(sys.argv[2]))}")
