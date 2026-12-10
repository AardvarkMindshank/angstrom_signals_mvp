"""⚓ The crew in Social (8 Dec 2026): the ship's crew post now and then in Comments and Chat.

Angus's idea: the Captain, First Mate, Navigator, Deckhand, Admiral, Cook, Cat and Rat each have an account and post
a few times a day between them, each in their own voice, always from the app's own readings (the latest Morning
Outlook, Ripples' busiest stories and threads, the market sentiment readings and any breaking news). Something real
about the market first, then a little humour. Now and then one crew member answers another (the Cat and the Rat
feud; the Captain and the First Mate tease). The crew never replies to members.

Every post carries the crew badge in the app ("Crew · AI") and members can hide crew posts in Settings. Posts are
kept in public.crew_posts (sql/2027-01-14_crew_posts.sql): with Admin → Crew set to "check first" (the default)
they wait there for a look; set to "automatic" they go straight out. Either way the worker publishes the approved
ones on its next round. A breaking-news bulletin is always announced by the Captain straight away.

Runs from the worker (run_alerts.py) every round; each crew member writes at their own random time of the day.
Logs print counts only.
"""
from __future__ import annotations

import json
import random
import re
from datetime import datetime, timedelta, timezone

BANGKOK = timezone(timedelta(hours=7))
# Each crew member gets their own random time each day between these Bangkok hours (Angus, 10 Dec 2026: "random is
# better" than set slots), and posts that day only with a chance by their weight ("we still don't want all crew members
# posting each day"): the Captain about 3 days in 4, the First Mate, Navigator and Deckhand every other day, the
# Admiral, Cook, Cat and Rat about one day in four; about 3 posts a day in all.
DAY_FROM, DAY_TO = 7, 22
REPLY_CHANCE = 0.4                      # their one turn is a reply to a crewmate's recent post, when there is one
# At most one post or reply per crew member per Bangkok day (Angus, 10 Dec 2026: "reduce the posting by the crew…
# 1 post or reply per day per crew member as a maximum"). The Captain's breaking-news announcement doesn't count.
MAX_CHARS = 240
APP = "https://app.marketnavi.ai"
SETTINGS_KEY, MODE_KEY, SLOT_KEY = "crew", "crew_mode", "crew_last_slot"

CREW = {
    "cap": ("The Captain", "the ship's captain: warm, steady and clear, proud of his ship and crew, explains simply with "
                           "the odd sailing word, fondly exasperated by his crew; has a soft spot for the First Mate", 3),
    "mate": ("The First Mate", "the first mate (she): sharp, confident and quick-witted, keeps the Captain on his toes "
                               "with playful teasing; follows crypto closely", 2),
    "nav": ("The Navigator", "the navigator (she): cool, precise and quietly superior about charts and data; never "
                             "flustered; lets the facts speak and enjoys being proved right", 2),
    "deck": ("The Deckhand", "the young deckhand: eager, quick and cheerful, a bit cheeky, always on the go", 2),
    "admiral": ("The Admiral", "the Admiral: a grand, very British old sea dog who visits now and then, watches the big "
                               "picture (the Tides, central banks, the calendar) and tells the crew off", 1),
    "cook": ("The Ship's Cook", "the ship's cook: a grumpy, theatrical Italian who never leaves his galley and judges "
                                "everything by food, his sauce and his lasagne; secretly soft-hearted", 1),
    "cat": ("The Ship's Cat", "the ship's cat (she): dry, deadpan and sceptical, a little vain, convinced she runs the "
                              "ship; naps, biscuits and sunny spots; feuds with the Rat", 1),
    "rat": ("The Ship's Rat", "the ship's rat: a cheeky contrarian who lives below decks, loves cheese and spotting "
                              "when everyone is on one side of the boat; posts while the Cat is asleep", 1),
}
# The pairs that answer each other most (Angus, 8 Dec 2026).
RIVALS = {"cat": "rat", "rat": "cat", "cap": "mate", "mate": "cap", "cook": "deck", "deck": "cook", "nav": "deck",
          "admiral": "cap"}
# Comments go on the market readings, the Tides or a few big assets; chat is for everything else.
COINS = {"BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana", "XRP": "ripple", "BNB": "binancecoin",
         "ADA": "cardano", "DOGE": "dogecoin"}
STOCKS = ("NVDA", "TSLA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "COIN", "MSTR")

WRITE = """You write short posts for MarketNavi's ship's crew, cartoon characters who post in the app's Social panel.
Each post: one real, specific point from the FACTS below (a number, a reading, a headline), then the character's own
humour or spin. Use only the facts given; never invent numbers, events or quotes. Plain English, at most 200
characters, no hashtags, no emoji, no exclamation marks in a row. Write numbers as figures, the way a trader writes them: 1.5%, $47,700, -11, 34 days, 19:00 UTC; never spelled out
in words (the Morning Outlook in the facts spells them out for its voice, so turn them back into figures). Never advise: no buy, sell, hold, should, must,
target, entry, exit. Light and good-natured; flirting stays PG and workplace-friendly.
Reply with JSON only: [{"who": "<crew key>", "where": "chat" or "comment", "about": "<where a comment goes: crypto
market, stock market, Tides, or one ticker from the list>", "text": "...", "fact": "<the fact used, 8 words>"}]"""

REPLY = """You write one short reply from one MarketNavi crew character to another's post, for the app's Social panel.
Cheeky and funny, in the replying character's voice, at most 160 characters; it may add one fact from the FACTS but
never invents one, never advises, stays PG. Numbers as figures (1.5%, $47,700), never in words. Reply with JSON only: {"text": "..."}"""

# No advice-word filter (8 Dec 2026): it threw away posts over ordinary words ("exit polls", "inflation target").
# The prompts ask for descriptive wording, every post carries the AI badge, and the disclaimer covers the crew.


# ---- the crew's accounts -------------------------------------------------------------------------------------------
def accounts(db) -> dict:
    """{key: {"id", "name"}} from app_settings "crew"."""
    try:
        rows = db.table("app_settings").select("value").eq("key", SETTINGS_KEY).limit(1).execute().data or []
        value = rows[0].get("value") if rows else None
        return value if isinstance(value, dict) else {}
    except Exception:
        return {}


def ensure_accounts(db) -> dict:
    """Make any crew account that is missing (never signed in to: no password; email to the owner's inbox by
    sub-address, so anything sent to one shows up), with its name and mugshot, and list them in app_settings."""
    have = accounts(db)
    changed = False
    for key, (name, _, _) in CREW.items():
        if key in have and have[key].get("id"):
            continue
        email = f"angus+crew-{key}@marketnavi.ai"
        try:
            made = db.auth.admin.create_user({"email": email, "email_confirm": True,
                                              "user_metadata": {"crew": key, "display_name": name}})
            uid = str(made.user.id)
        except Exception as exc:
            print(f"Crew account {key} not made: {type(exc).__name__}: {str(exc)[:160]}")
            uid = _find_user(db, email)
        if not uid:
            continue
        try:
            db.table("profiles").upsert({"user_id": uid, "display_name": name,
                                         "avatar_url": f"{APP}/crew/{key}.jpg"}, on_conflict="user_id").execute()
        except Exception as exc:
            print(f"Crew profile not saved ({type(exc).__name__})")
        have[key] = {"id": uid, "name": name}
        changed = True
    if changed:
        db.table("app_settings").upsert({"key": SETTINGS_KEY, "value": have,
                                         "updated_at": datetime.now(timezone.utc).isoformat()}).execute()
    return have


def _find_user(db, email: str) -> str | None:
    try:
        for u in db.auth.admin.list_users() or []:
            if str(getattr(u, "email", "")).lower() == email:
                return str(u.id)
    except Exception:
        pass
    return None


# ---- what the crew can talk about --------------------------------------------------------------------------------
def facts(db, now: datetime) -> str:
    """The app's own readings, as plain lines for the writer: the market sentiment readings, the latest Morning
    Outlook's opening, Ripples' busiest threads of the last 12 hours and any breaking news of the last day."""
    lines = []
    try:
        import sentiment_series
        for r in db.table("market_mood").select("market_key,sentiment_score,sentiment_updated_at").in_(
                "market_key", ["crypto", "stock"]).execute().data or []:
            v = sentiment_series.shown(r.get("sentiment_score"))
            if v is not None:
                lines.append(f"{'Crypto' if r['market_key'] == 'crypto' else 'Stock'} market news sentiment {v:+.0f} on MarketNavi's -100 to +100 scale.")
    except Exception:
        pass
    try:
        import briefing
        meta = json.loads(db.storage.from_(briefing.BUCKET).download("general/episodes.json"))
        eid = max(k for k in meta if re.fullmatch(r"\d{4}-\d{2}-\d{2}-(east|west)", k))
        text = db.storage.from_(briefing.BUCKET).download(f"general/{eid}.txt").decode("utf-8", "replace")
        import numwords
        lines.append("From today's Morning Outlook: " + numwords.figures(" ".join(text.split()))[:1800])
    except Exception:
        pass
    try:
        rows = (db.table("news_stories").select("title,outlets,thread,first_seen").gte(
            "first_seen", (now - timedelta(hours=12)).isoformat()).order("outlets", desc=True).limit(12).execute().data or [])
        for r in rows[:8]:
            lines.append(f"Ripples story ({r.get('outlets')} outlets): {r.get('title')}")
    except Exception:
        pass
    try:
        import breaking_news
        b = breaking_news.latest_published(db, 24, now)
        if b:
            lines.append(f"Breaking news published today: {b['title']}. {b.get('summary') or ''}")
    except Exception:
        pass
    return "\n".join(lines)


def comment_key(about: str) -> str | None:
    a = str(about or "").strip()
    low = a.lower()
    if "crypto" in low and "market" in low:
        return "Mood|crypto"
    if ("stock" in low or "equit" in low) and "market" in low:
        return "Mood|stock"
    if "tide" in low:
        return "Tides|macro"
    if a.upper() in COINS:
        return f"Crypto|{COINS[a.upper()]}"
    if a.upper() in STOCKS:
        return f"Stock|{a.upper()}"
    return None


def clean(text) -> str:
    import numwords
    t = numwords.figures(" ".join(str(text or "").split()))         # 54.4%, never "fifty four point four percent"
    return t if len(t) <= MAX_CHARS else t[:MAX_CHARS - 1].rsplit(" ", 1)[0] + "…"


def usable(text: str) -> bool:
    return bool(str(text or "").strip())


# ---- writing -------------------------------------------------------------------------------------------------------
def posted_today(db, now: datetime) -> set[str]:
    """Crew members who already wrote a post or reply today (Bangkok), whatever its status but rejected."""
    start = now.astimezone(BANGKOK).replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        rows = (db.table("crew_posts").select("crew,status,why").gte("created_at", start.isoformat()).execute().data or [])
    except Exception:
        return set(CREW)                                  # can't tell: write nothing rather than too much
    return {r["crew"] for r in rows if r.get("status") != "rejected" and r.get("why") != "breaking news"}


def pick(rng: random.Random, n: int, slot: int, done: set | None = None) -> list[str]:
    done = done or set()
    keys = [k for k in CREW if k not in done]
    if not keys:
        return []
    weights = [CREW[k][2] for k in keys]
    out = []
    n = min(n, len(keys))
    while len(out) < n:
        k = rng.choices(keys, weights)[0]
        if k not in out:
            out.append(k)
    return out


def write_slot(db, chat, now: datetime, rng: random.Random | None = None, who: list[str] | None = None) -> list[dict]:
    """The posts for these crew members (or one picked by weight): [{crew, kind, asset_key, body, why, reply_to}].
    Nothing when there are no facts."""
    rng = rng or random.Random()
    known = facts(db, now)
    if not known:
        return []
    slot = now.astimezone(BANGKOK).hour
    who = who or pick(rng, 1, slot, posted_today(db, now))
    if not who:
        return []
    cast = "\n".join(f"{k}: {CREW[k][0]}, {CREW[k][1]}" for k in who)
    tickers = ", ".join([*COINS, *STOCKS])
    ask = (f"Write one post for each of these characters:\n{cast}\n\nTickers for comments: {tickers}\n"
           f"It is {now.astimezone(BANGKOK):%A %d %B, %H:%M} in Bangkok."
           + (" The Captain's post opens the day in the chat." if "cap" in who and slot < 10 else "")
           + f"\n\nFACTS:\n{known}")
    try:
        got = _json(chat(WRITE, ask, 900)) or []
    except Exception:
        return []
    out = []
    for p in got if isinstance(got, list) else []:
        k, text = str(p.get("who") or ""), clean(p.get("text"))
        if k not in who or not usable(text):
            continue
        key = comment_key(p.get("about")) if p.get("where") == "comment" else None
        out.append({"crew": k, "kind": "comment" if key else "chat", "asset_key": key, "body": text,
                    "why": str(p.get("fact") or "")[:120], "reply_to": None})
    return out


def write_reply(db, chat, now: datetime, rng: random.Random | None = None, done: set | None = None,
                speaker: str | None = None) -> dict | None:
    """Now and then one crew member (speaker, or one picked) answers another's recent published post (their rival's,
    most often), never one who has already written today."""
    rng = rng or random.Random()
    done = posted_today(db, now) if done is None else done
    try:
        recent = (db.table("crew_posts").select("id,crew,body,kind").eq("status", "published").gte(
            "published_at", (now - timedelta(hours=6)).isoformat()).order("published_at", desc=True).limit(6).execute().data or [])
    except Exception:
        return None
    recent = [r for r in recent if r.get("kind") in ("chat", "comment")]
    if not recent:
        return None
    if speaker:
        recent = [r for r in recent if r["crew"] != speaker]
        if not recent:
            return None
        mine = [r for r in recent if RIVALS.get(speaker) == r["crew"]]
        to = rng.choice(mine) if mine and rng.random() < 0.7 else rng.choice(recent)
        free = [speaker]
    else:
        to = rng.choice(recent)
        free = [c for c in CREW if c != to["crew"] and c not in done]
    if not free:
        return None
    k = speaker or (RIVALS.get(to["crew"]) if rng.random() < 0.7 and RIVALS.get(to["crew"]) in free else rng.choice(free))
    ask = (f"{CREW[k][0]} ({CREW[k][1]}) replies to {CREW[to['crew']][0]}, who posted: \"{to['body']}\"\n\n"
           f"FACTS:\n{facts(db, now)[:1500]}")
    try:
        text = clean((_json(chat(REPLY, ask, 300)) or {}).get("text"))
    except Exception:
        return None
    if not usable(text):
        return None
    return {"crew": k, "kind": "reply", "asset_key": None, "body": text, "why": "reply", "reply_to": int(to["id"])}


def _json(text: str):
    m = re.search(r"(\[.*\]|\{.*\})", text or "", re.S)
    return json.loads(m.group(1)) if m else None


# ---- publishing ----------------------------------------------------------------------------------------------------
def mode(db) -> str:
    try:
        rows = db.table("app_settings").select("value").eq("key", MODE_KEY).limit(1).execute().data or []
        v = rows[0].get("value") if rows else None
        return "auto" if (v == "auto" or (isinstance(v, dict) and v.get("mode") == "auto")) else "check"
    except Exception:
        return "check"


def save(db, posts: list[dict], status: str) -> int:
    n = 0
    for p in posts:
        try:
            db.table("crew_posts").insert({k: p.get(k) for k in ("crew", "kind", "asset_key", "body", "why", "reply_to")}
                                          | {"status": status}).execute()
            n += 1
        except Exception as exc:
            print(f"Crew post not saved ({type(exc).__name__})")
    return n


def _reading(db, key: str) -> tuple[str, float | None, str | None]:
    """(when, score, summary) of the reading a comment answers, as members' comments carry it."""
    now = datetime.now(timezone.utc).isoformat()
    try:
        if key.startswith("Mood|"):
            r = (db.table("market_mood").select("sentiment_score,sentiment_updated_at,sentiment_report").eq(
                "market_key", key.split("|")[1]).limit(1).execute().data or [{}])[0]
        elif key.startswith(("Crypto|", "Stock|")):
            r = (db.table("asset_market").select("sentiment_score,sentiment_updated_at,sentiment_report").eq(
                "asset_key", key).limit(1).execute().data or [{}])[0]
        else:
            return now, None, None
        import sentiment_series
        rep = r.get("sentiment_report")
        summary = (rep.get("summary") if isinstance(rep, dict) else None)
        shown = sentiment_series.shown(r.get("sentiment_score"))       # as members' comments keep it, -100..+100
        return (r.get("sentiment_updated_at") or now, round(shown) if shown is not None else None,
                (str(summary)[:220] if summary else None))
    except Exception:
        return now, None, None


def publish_one(db, post: dict, crew_ids: dict) -> int | None:
    """Put an approved crew post where members see it; the new comment, reply or chat message's id."""
    uid = (crew_ids.get(post["crew"]) or {}).get("id")
    if not uid:
        return None
    now = datetime.now(timezone.utc).isoformat()
    if post["kind"] == "comment":
        at, score, summary = _reading(db, post["asset_key"])
        row = {"user_id": uid, "asset_key": post["asset_key"], "sentiment_at": at, "body": post["body"],
               "created_at": now, "responded_score": score, "responded_summary": summary}
        res = db.table("sentiment_comments").insert(row).execute()
    elif post["kind"] == "reply":
        parent = (db.table("crew_posts").select("kind,target_id").eq("id", post["reply_to"]).limit(1).execute().data or [{}])[0]
        if not parent.get("target_id"):
            return None
        if parent.get("kind") == "comment":
            res = db.table("sentiment_replies").insert({"user_id": uid, "comment_id": parent["target_id"], "body": post["body"]}).execute()
        else:
            res = db.table("chat_messages").insert({"user_id": uid, "body": post["body"], "parent_id": parent["target_id"]}).execute()
    else:
        res = db.table("chat_messages").insert({"user_id": uid, "body": post["body"]}).execute()
    data = res.data or []
    return int(data[0]["id"]) if data and data[0].get("id") is not None else None


def publish_approved(db) -> int:
    """Every crew post set to published (automatically, or by an admin) that isn't out yet goes out now."""
    ids = accounts(db)
    try:
        rows = (db.table("crew_posts").select("*").eq("status", "published").is_("target_id", "null")
                .order("created_at").limit(10).execute().data or [])
    except Exception:
        return 0
    n = 0
    for p in rows:
        try:
            target = publish_one(db, p, ids)
        except Exception as exc:
            print(f"Crew post not published ({type(exc).__name__})")
            target = None
        upd = {"target_id": target, "published_at": datetime.now(timezone.utc).isoformat()} if target else {"status": "removed"}
        db.table("crew_posts").update(upd).eq("id", p["id"]).execute()
        n += bool(target)
    return n


def day_plan(day: str) -> dict[str, datetime]:
    """{crew: when they post} for a Bangkok day ("YYYY-MM-DD"): who posts that day (by weight) and a random minute
    between DAY_FROM and DAY_TO for each. The same all day, so every worker round agrees."""
    rng = random.Random(f"crew {day}")
    base = datetime.fromisoformat(day).replace(tzinfo=BANGKOK)
    out = {}
    for k, (_name, _voice, weight) in CREW.items():
        minute = rng.randrange(DAY_FROM * 60, DAY_TO * 60)
        if rng.random() < weight / 4:
            out[k] = base + timedelta(minutes=minute)
    return out


def due(db, now: datetime) -> list[str]:
    """Crew members whose time today has come and who haven't written (or been tried) yet, earliest first."""
    local = now.astimezone(BANGKOK)
    day = f"{local:%Y-%m-%d}"
    plan = day_plan(day)
    try:
        rows = db.table("app_settings").select("value").eq("key", SLOT_KEY).limit(1).execute().data or []
        tried = str((rows[0].get("value") if rows else "") or "")
    except Exception:
        return []
    tried = set(tried.split(" ", 1)[1].split(",")) if tried.startswith(day + " ") else set()
    done = posted_today(db, now) | tried
    return sorted((k for k, at in plan.items() if at <= local and k not in done), key=lambda k: plan[k])


def run(db, now: datetime | None = None, chat=None, rng: random.Random | None = None) -> str:
    """One worker round: publish approved posts; then whoever's time has come writes their one post or reply."""
    now = now or datetime.now(timezone.utc)
    out = f"published {publish_approved(db)}"
    waiting = due(db, now)
    if not waiting:
        return out
    k = waiting[0]
    local = now.astimezone(BANGKOK)
    try:                                                  # tried once, whatever happens (no retry loop on AI errors)
        rows = db.table("app_settings").select("value").eq("key", SLOT_KEY).limit(1).execute().data or []
        before = str((rows[0].get("value") if rows else "") or "")
        names = before.split(" ", 1)[1].split(",") if before.startswith(f"{local:%Y-%m-%d} ") else []
        db.table("app_settings").upsert({"key": SLOT_KEY, "value": f"{local:%Y-%m-%d} " + ",".join([*names, k]),
                                         "updated_at": now.isoformat()}).execute()
    except Exception:
        return out
    if not ensure_accounts(db):
        return out + "; no crew accounts"
    if chat is None:
        import breaking_news
        chat = breaking_news.default_chat(db)
    if chat is None:
        return out + "; no AI available"
    rng = rng or random.Random()
    reply = write_reply(db, chat, now, rng, speaker=k) if rng.random() < REPLY_CHANCE else None
    posts = [] if reply else write_slot(db, chat, now, rng, who=[k])
    status = "published" if mode(db) == "auto" else "pending"
    n = save(db, posts + ([reply] if reply else []), status)
    return out + f"; wrote {n} ({status})"


def announce_breaking(db, bulletin: dict) -> str:
    """📢 The Captain posts a published breaking-news bulletin in the chat at once, whatever the mode."""
    title = clean(f"Breaking news, crew: {bulletin.get('title')}. The full bulletin is in Quick Snapshot.")
    if not ensure_accounts(db).get("cap"):
        return "no Captain account"
    n = save(db, [{"crew": "cap", "kind": "chat", "asset_key": None, "body": title, "why": "breaking news", "reply_to": None}],
             "published")
    return f"queued {n}" if n else "not saved"


def main() -> int:
    """By hand (crew.yml): --setup makes the accounts; --now also writes a slot of posts straight away."""
    import os
    import sys

    from supabase import create_client

    db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    print(f"Crew accounts: {len(ensure_accounts(db))} of {len(CREW)}")
    if "--now" in sys.argv:
        import breaking_news
        chat = breaking_news.default_chat(db)
        now = datetime.now(timezone.utc)
        posts = write_slot(db, chat, now) if chat else []
        reply = None
        status = "published" if mode(db) == "auto" else "pending"
        print(f"Wrote {save(db, posts + ([reply] if reply else []), status)} ({status})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
