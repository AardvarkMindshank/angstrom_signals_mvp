"""📢 Breaking-news bulletins (30 Nov 2026).

Every hour the background worker (run_alerts.py) looks for a massive market story, and on the rare hour it finds one
it writes a draft bulletin for an admin to publish or skip (Admin → Bulletins; an email says one is waiting).

A story counts only when all of these hold:
- new: first reported in the last 6 hours, and not drafted before (its key words don't match an earlier bulletin's);
- widely reported: at least MIN_SOURCES different outlets carry it;
- very important: a low-cost AI rates it at least MIN_IMPORTANCE out of 10 for crypto and stock investors in
  general (9 to 10 is kept for rare, market-wide events), or at least MOVE_IMPORTANCE when Bitcoin has moved hard
  at the same time (MOVE_1H in an hour or MOVE_24H in a day);
- and the caps allow it: at most one draft a day and MAX_PER_MONTH a month (drafts that were skipped count too).

The bulletin itself is written by the AI from the headlines only: a short title, two or three plain sentences, and
what MarketNavi's readings show now. Described, never advice. Prints counts only.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

SEARCHES = ("stock market news", "Wall Street", "crypto news", "Bitcoin", "Federal Reserve", "SEC crypto",
            "markets breaking news")
FRESH_HOURS = 6
MIN_SOURCES = 3
MIN_IMPORTANCE = 9
MOVE_IMPORTANCE = 8
MOVE_1H, MOVE_24H = 5.0, 10.0          # Bitcoin, percent
MAX_PER_MONTH = 6
CANDIDATES = 12                         # the most widely reported new stories the AI looks at, each hour

RATE = """You rate news stories for MarketNavi, an app for people who follow crypto and US stocks.
For each story give importance 0 to 10 for crypto and stock investors in general:
10 = rare, market-wide and historic (an emergency Fed move, a major exchange collapsing, war breaking out between
major powers, a landmark law or court ruling for crypto, a crash or surge across whole markets);
9 = very rare and market-wide (an unscheduled policy shock, a top-five coin or mega-cap company in crisis);
7 to 8 = big for one market or sector; 5 to 6 = notable; 0 to 4 = routine (price updates, opinions, forecasts,
company results, scheduled data already expected, ads, listicles).
Be strict: most hours have nothing above 6. Rate the event, not the wording; rumours and opinion pieces are 0 to 3.
Reply with JSON only: [{"i": <number>, "importance": <0-10>, "market": "crypto"|"stock"|"both", "why": "<8 words>"}]"""

WRITE = """Write a short MarketNavi news bulletin about this story, from the headlines given (nothing else).
Plain, calm words for everyday readers; no hype, no exclamation marks; never say what to buy, sell or do.
Reply with JSON only: {"title": "<at most 70 characters>", "summary": "<two or three sentences: what happened, when,
who reported it>", "readings": "<one or two sentences: what MarketNavi's readings given below show right now,
described, or empty if none are given>"}"""


# Advice wording that keeps a draft out (the Trade Log coach's list, less the words news reports use normally).
ADVICE = re.compile("|".join(p for p in __import__("tradelog_coach").FORBIDDEN if "caused" not in p and "because" not in p), re.I)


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


def fresh_stories(now: float, fetch=None) -> list[dict]:
    """New, widely reported stories: [{title, source, link, published, sources, outlets}] most reported first."""
    import news_filter
    import sentiment

    fetch = fetch or sentiment._fetch_raw
    raw = []
    for search in SEARCHES:
        try:
            raw += fetch(search)
        except Exception:
            pass
    raw = [r for r in raw if not sentiment.NOT_NEWS.search(str(r.get("title") or ""))]
    rows, _stats = news_filter.clean_headlines(raw, now, {}, 400)
    out = []
    for r in rows:
        stamp = _when(r.get("published_at"))
        names = [r.get("source")] + list(r.get("also_sources") or [])
        outlets = len({str(n).strip().lower() for n in names if n})          # different outlets, not repeats
        if stamp is None or now - stamp > FRESH_HOURS * 3600 or outlets < MIN_SOURCES:
            continue
        words = news_filter.content_words(r.get("title"))
        also, seen = [], {str(r.get("source") or "").strip().lower()}       # the other outlets' own headlines
        for item in raw:
            t, src = str(item.get("title") or ""), str(item.get("source") or "").strip().lower()
            if src and src not in seen and news_filter.same_event(news_filter.content_words(t), words) and len(also) < 6:
                seen.add(src)
                also.append({"title": t, "source": item.get("source"), "link": item.get("link"),
                             "published": item.get("published")})
        out.append({"title": r.get("title"), "source": r.get("source"), "link": r.get("link"),
                    "published": r.get("published_at"), "outlets": outlets, "also": also})
    return sorted(out, key=lambda x: -x["outlets"])[:CANDIDATES]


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


def run(db, minute: int | None = None, now: datetime | None = None, chat=None, fetch=None, get=None) -> str:
    """The hourly check (minute < 5 of each hour, as the worker runs every 5 minutes). Returns a short count."""
    if minute is not None and minute >= 5:
        return "not this time"
    now = now or datetime.now(timezone.utc)
    recent = _rows(db.table("bulletins").select("created_at,story_key,status").gte(
        "created_at", (now - timedelta(days=31)).isoformat()).order("created_at", desc=True).limit(50))
    if len(recent) >= MAX_PER_MONTH:
        return "month's cap reached"
    if any((_when(r.get("created_at")) or 0) > (now - timedelta(hours=24)).timestamp() for r in recent):
        return "one already today"
    keys = [r.get("story_key") or "" for r in recent]
    stories = [s for s in fresh_stories(now.timestamp(), fetch) if not seen_before(s["title"], keys)]
    if not stories:
        return "no new widely reported story"

    chat = chat or default_chat()
    if chat is None:
        return "no AI available"
    try:
        rated = rate(stories, chat)
    except Exception as exc:
        return f"rating failed ({str(exc)[:80]})"
    move = bitcoin_move(get)
    big_move = bool(move) and (abs(move.get("h1", 0)) >= MOVE_1H or abs(move.get("h24", 0)) >= MOVE_24H)
    best = None
    for i, score, market in rated:
        if score >= MIN_IMPORTANCE or (big_move and score >= MOVE_IMPORTANCE):
            if best is None or score > best[1] or (score == best[1] and stories[i]["outlets"] > stories[best[0]]["outlets"]):
                best = (i, score, market)
    if best is None:
        return f"{len(stories)} new stories, none massive"
    try:
        row = draft(db, stories[best[0]], best[1], best[2], move, chat)
    except Exception as exc:
        return f"writing failed ({str(exc)[:80]})"
    if row is None:
        return "draft not usable"
    db.table("bulletins").insert(row).execute()
    # No email yet: the worker now makes the draft's video (special_video.py), and the email goes when it is ready.
    return "1 draft written"


def default_chat():
    """The low-cost AI that rates and writes, or None when none is set up."""
    import ai_providers

    provider = ai_providers.pick("briefing", None)
    if not ai_providers.available(provider):
        return None
    return lambda system, text, n: ai_providers.chat(provider, system, [{"role": "user", "content": text}],  # noqa: E731
                                                   max_tokens=n, json_only=True, timeout=90)[0]


def rate(stories: list[dict], chat) -> list[tuple[int, float, str]]:
    """The AI's ratings: [(story index, importance, market)]."""
    listing = "\n".join(f"{i}. {s['title']} ({s['source']}; {s['outlets']} outlets)" for i, s in enumerate(stories))
    rated = _json(chat(RATE, listing, 1200)) or []
    out = []
    for r in rated if isinstance(rated, list) else []:
        try:
            i, score = int(r.get("i")), float(r.get("importance"))
        except (TypeError, ValueError, AttributeError):
            continue
        if 0 <= i < len(stories):
            out.append((i, score, r.get("market") if r.get("market") in ("crypto", "stock", "both") else "both"))
    return out


def draft(db, story: dict, importance: float, market: str, move: dict, chat) -> dict | None:
    """The bulletin row for a story (None when the AI's words are unusable or sound like advice)."""
    heads = [story["title"]] + [a["title"] for a in story["also"]]
    readings = readings_text(db)
    moved = (f"Bitcoin {move['h1']:+.1f}% in the last hour, {move['h24']:+.1f}% in a day" if move else "")
    words = _json(chat(WRITE, "Headlines:\n- " + "\n- ".join(h for h in heads if h)
                       + f"\nSources: {story['source']} and {story['outlets'] - 1} more"
                       + (f"\nMarket move now: {moved}" if moved else "")
                       + (f"\nMarketNavi's readings now: {readings}" if readings else ""), 800)) or {}
    text = " ".join(str(words.get(k) or "") for k in ("title", "summary", "readings"))
    if not words.get("title") or not words.get("summary") or ADVICE.search(text):
        return None
    return {"story_key": story_key(story["title"]), "market": market, "title": str(words["title"])[:120],
            "summary": str(words["summary"])[:900], "readings": str(words.get("readings") or "")[:500],
            "sources": [{"title": story["title"], "source": story["source"], "link": story["link"],
                         "published": story["published"]}] + story["also"][:5],
            "importance": importance, "move": moved, "status": "draft"}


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
    """The email that a draft is waiting, with its special video to check (to the address the posting pack goes to).
    Publishing it in Admin → Bulletins puts it in the app and posts the video to the social channels."""
    import os

    to = (os.getenv("BULLETIN_TO") or os.getenv("SOCIAL_PACK_TO") or "").strip()
    if not (to and os.getenv("RESEND_API_KEY")):
        return "skipped (no address)"
    import beta_worker
    from email_brand import render_email

    lines = [row["title"], row["summary"], f"Rated {float(row.get('importance') or 0):g} of 10, from "
             f"{len(row.get('sources') or [])} outlets." + (f" {row['move']}." if row.get("move") else "")]
    if video:
        lines.append("Its special video is ready to check: watch it below, then Publish (the bulletin goes into the "
                     "app and the video to the social channels) or Skip. If you tidy the words, you can ask for the "
                     "video to be made again.")
    elif failed:
        lines.append("Its special video could not be made this time; you can still publish the bulletin on its own.")
    foot = "Nothing reaches members or the social channels until you publish it."
    if video:
        foot = f"Watch: tall {video.get('port', '')} · wide {video.get('land', '')}. " + foot
    page, plain = render_email(
        "A breaking-news special is waiting" if video else "A breaking-news bulletin is waiting", lines,
        button=("Check it and publish or skip", "https://app.marketnavi.ai/#admin/bulletins"), tone="info",
        footnote=foot, preheader=row["title"])
    subject = ("Special ready to check: " if video else "Bulletin waiting: ") + row["title"]
    return "sent" if beta_worker._send_resend(to, subject, page, plain) else "failed"


def latest_published(db, hours: int = 24, now: datetime | None = None) -> dict | None:
    """The newest bulletin published in the last `hours` (for the Passage Plan and the app)."""
    now = now or datetime.now(timezone.utc)
    rows = _rows(db.table("bulletins").select("title,summary,readings,decided_at,market").eq("status", "published")
                 .gte("decided_at", (now - timedelta(hours=hours)).isoformat()).order("decided_at", desc=True).limit(1))
    return rows[0] if rows else None
