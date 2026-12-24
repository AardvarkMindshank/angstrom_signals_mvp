"""🌊 News alerts from Ripples (4 Dec 2026, agreed with Angus). Every 10 minutes, after the news wire, each member's
positions and watchlist are checked against the news (news_stories, tagged by the AI) and these alerts can go out,
each switched on or off in Settings → Alerts (user_preferences.settings.news_alerts):

- mine:   one of your assets is in a new story two or more outlets carry;
- spike:  one of your assets gets several times its usual coverage in two hours;
- tone:   the news on one of your assets turns clearly upbeat or downbeat (the last 6 hours against the 6 before);
- big:    a story six or more outlets picked up in the last three hours, whatever it names;
- topic:  a single topic in the day's news is tied to a large share of your open money;
- quiet:  one of your positions moved hard on its last daily close and no story in the news names it;
- search: a new story matches a Ripples search you asked to be alerted on (settings.ripple_alerts).

Each alert has a cooldown per asset (or story, topic, search), and a member gets at most CAP_PER_HOUR news alerts an
hour: the rest go into one digest note. What was sent is read back from user_notifications (asset_symbol holds the
alert's key). Described from the news, never advice. Prints counts only.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import i18n
from i18n import t

KINDS = ("mine", "spike", "tone", "big", "topic", "quiet", "search")
TYPES = tuple(f"news_{k}" for k in KINDS) + ("news_digest",)
COOLDOWN_H = {"mine": 6, "spike": 12, "tone": 12, "big": 72, "topic": 24, "quiet": 20, "search": 3}
PRIORITY = {"big": 0, "quiet": 1, "tone": 2, "spike": 3, "topic": 4, "mine": 5, "search": 6}
CAP_PER_HOUR = 4
SEARCH_HOURS = 2           # a saved search counts its matches over this long ("3 stories" means 3 in 2 hours)
NEW_MIN = 30                 # a story is "new" for this long after it was first seen (the worker runs every 10 minutes)
MIN_OUTLETS = 2              # "in the news": a story two or more outlets carry
SPIKE_MIN, SPIKE_X = 4, 3.0  # at least 4 stories in 2 hours, and 3× the asset's usual 2 hours (from the 3 days before)
TONE_MIN, TONE_GAP = 3, 0.6  # stories on each side, and the change in average tone (−1 … +1)
BIG_OUTLETS, BIG_HOURS = 6, 3
TOPIC_SHARE = 0.25
QUIET_MIN, QUIET_X = 5.0, 3.0  # percent, and times the asset's usual daily move (the 30 closes before)
# A daily move beyond these is almost always a share split, a reverse split or a bad price, not a real move (6 Dec
# 2026: Canaan showed "+1838.9%" after a reverse split): no quiet-move alert for it.
QUIET_UP_MAX, QUIET_DOWN_MAX = 300.0, -85.0


def prefs(settings: dict) -> dict:
    """Which news alerts are on (all, unless switched off)."""
    got = (settings or {}).get("news_alerts") if isinstance(settings, dict) else None
    got = got if isinstance(got, dict) else {}
    return {k: got.get(k) is not False for k in KINDS}


def _ts(text) -> float | None:
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def _pages(query_for, size: int = 1000, most: int = 8) -> list[dict]:
    rows = []
    for i in range(most):
        try:
            got = query_for().range(i * size, i * size + size - 1).execute().data or []
        except Exception:
            break
        rows += got
        if len(got) < size:
            break
    return rows


def _int(v, default: int) -> int:
    try:
        return max(1, min(20, int(v)))
    except (TypeError, ValueError):
        return default


def _mood(rows: list[dict]) -> float | None:
    vals = [float(r["sentiment"]) for r in rows if r.get("sentiment") is not None]
    return sum(vals) / len(vals) if vals else None


# ---- what the news says per asset (shared by every member) ---------------------------------------------------------

def news_facts(stories: list[dict], now: float) -> dict:
    """Per asset symbol: its stories, new ones, coverage spike and tone turn; plus the big stories and topics."""
    by: dict[str, list[dict]] = {}
    for s in stories:
        s["_t"] = _ts(s.get("first_seen")) or 0
        for a in s.get("assets") or []:
            by.setdefault(str(a).upper(), []).append(s)
    facts = {}
    for sym, rows in by.items():
        two = [r for r in rows if now - r["_t"] <= 2 * 3600]
        before = [r for r in rows if 2 * 3600 < now - r["_t"] <= 72 * 3600]
        usual = len(before) / 35.0                       # 70 hours before = 35 spells of 2 hours
        late = [r for r in rows if now - r["_t"] <= 6 * 3600]
        early = [r for r in rows if 6 * 3600 < now - r["_t"] <= 12 * 3600]
        a, b = _mood(early), _mood(late)
        tone = None
        if a is not None and b is not None and sum(r.get("sentiment") is not None for r in late) >= TONE_MIN \
                and sum(r.get("sentiment") is not None for r in early) >= TONE_MIN and abs(b - a) >= TONE_GAP:
            tone = "up" if b > a else "down"
        facts[sym] = {
            "new": sorted([r for r in rows if now - r["_t"] <= NEW_MIN * 60 and int(r.get("outlets") or 1) >= MIN_OUTLETS],
                          key=lambda r: -int(r.get("outlets") or 1)),
            "day": [r for r in rows if now - r["_t"] <= 24 * 3600],
            "spike": (len(two), round(len(two) / usual, 1) if usual else None)
            if len(two) >= SPIKE_MIN and (not usual or len(two) >= SPIKE_X * usual) else None,
            "tone": (tone, len(late)) if tone else None,
        }
    big = [s for s in stories if int(s.get("outlets") or 1) >= BIG_OUTLETS and now - s["_t"] <= BIG_HOURS * 3600]
    topics: dict[str, set] = {}
    for s in stories:
        if now - s["_t"] <= 24 * 3600:
            for tp in s.get("topics") or []:
                topics.setdefault(str(tp), set()).update(str(a).upper() for a in s.get("assets") or [])
    return {"assets": facts, "big": sorted(big, key=lambda s: -int(s.get("outlets") or 1)), "topics": topics}


def daily_move(closes) -> tuple[float, float] | None:
    """(last daily move %, usual daily move %) from a list of closes, or None."""
    c = [float(x) for x in (closes or []) if x is not None]
    if len(c) < 12:
        return None
    rets = [(c[i] / c[i - 1] - 1) * 100 for i in range(max(1, len(c) - 31), len(c)) if c[i - 1]]
    if len(rets) < 10:
        return None
    last, prior = rets[-1], rets[:-1]
    mean = sum(prior) / len(prior)
    sd = (sum((x - mean) ** 2 for x in prior) / len(prior)) ** 0.5
    return last, sd


# ---- a Ripples search, matched the way the page does (same kind: either; different kinds: both) -------------------

def search_tokens(q: str, symbols: set, topics: set, outlets: set) -> list[tuple[str, str]]:
    out = []
    for raw in str(q or "").split(","):
        w = raw.strip()
        if not w:
            continue
        low = w.lower()
        if w.upper() in symbols:
            out.append(("asset", w.upper()))
        elif low in {x.lower() for x in topics}:
            out.append(("topic", low))
        elif len(low) >= 2 and any(low in o.lower() for o in outlets):
            out.append(("outlet", low))
        else:
            out.append(("words", low))
    return out


def spot_terms(rows: list[tuple[str, str]]) -> dict[str, list]:
    """{symbol: [patterns]} to find an asset in a headline the AI hasn't tagged, as the Ripples page does: the ticker
    as a word (or $TICKER), and the name when it is at least 4 letters."""
    out: dict[str, list] = {}
    for sym, name in rows:
        sym = str(sym or "").upper().strip()
        if len(sym) < 2:
            continue
        pats = out.setdefault(sym, [re.compile(rf"(^|[^A-Za-z0-9])\$?{re.escape(sym)}(?![A-Za-z0-9])")])
        name = re.sub(r"\s*\([^)]*\)\s*$", "", str(name or "")).strip()
        if len(name) >= 4 and name.lower() not in COMMON_NAMES:
            pats.append(re.compile(rf"\b{re.escape(name)}\b", re.I))
    return out


COMMON_NAMES = {"bitcoin cash", "the graph", "maker", "pepe", "gold", "oil", "target", "apple", "amazon", "visa", "best", "general"}


def search_hit(story: dict, toks: list[tuple[str, str]], spot: dict | None = None) -> bool:
    if not toks:
        return False
    assets = {str(a).upper() for a in story.get("assets") or []}
    topics = {str(x).lower() for x in story.get("topics") or []}
    srcs = [str(o.get("source") or "").lower() for o in story.get("sources") or [] if isinstance(o, dict)] + [str(story.get("source") or "").lower()]
    text = " ".join([str(story.get("title") or "")] + [str(o.get("title") or "") for o in story.get("sources") or [] if isinstance(o, dict)]).lower()
    for kind in ("asset", "topic", "outlet", "words"):
        want = [v for k, v in toks if k == kind]
        if not want:
            continue
        raw = " ".join([str(story.get("title") or "")] + [str(o.get("title") or "") for o in story.get("sources") or [] if isinstance(o, dict)])
        named = lambda v: not story.get("assets") and any(p.search(raw) for p in (spot or {}).get(v, []))   # untagged: spotted by name
        hit = {"asset": lambda v: v in assets or named(v), "topic": lambda v: v in topics,
               "outlet": lambda v: any(v in s for s in srcs), "words": lambda v: v in text}[kind]
        if not any(hit(v) for v in want):
            return False
    return True


# ---- one member ---------------------------------------------------------------------------------------------------

def _short(title: str, n: int = 110) -> str:
    title = " ".join(str(title or "").split())
    return title if len(title) <= n else title[:n - 1].rstrip() + "…"


def member_alerts(on: dict, held: dict, watch: set, facts: dict, moves: dict, searches: list, recent_new: list[dict],
                  symbols: set, outlets: set, spot: dict | None = None, now: float | None = None) -> list[dict]:
    """The alerts one member could get now, before cooldowns and the cap: [{kind, key, sym, message}]. held: {symbol:
    value in dollars}; watch: symbols; moves: {symbol: (last %, usual %)}."""
    out = []
    mine = set(held) | set(watch)
    af = facts["assets"]
    for sym in sorted(mine):
        f = af.get(sym)
        if on["mine"] and f and f["new"]:
            top, more = f["new"][0], len(f["new"]) - 1
            msg = t("{sym} is in the news: “{title}” ({n} outlets).", sym=sym, title=_short(top.get("title")), n=int(top.get("outlets") or 1))
            if more:
                msg += " " + t("And {n} more new stories.", n=more)
            out.append({"kind": "mine", "key": f"news:mine:{sym}", "sym": sym, "message": msg, "q": sym, "story": top.get("id")})
        if on["spike"] and f and f["spike"]:
            n, x = f["spike"]
            msg = (t("{sym}: {n} stories in the last 2 hours, about {x}× its usual coverage.", sym=sym, n=n, x=x) if x
                   else t("{sym}: {n} stories in the last 2 hours, after none in the days before.", sym=sym, n=n))
            out.append({"kind": "spike", "key": f"news:spike:{sym}", "sym": sym, "message": msg, "q": sym})
        if on["tone"] and f and f["tone"]:
            way, n = f["tone"]
            msg = (t("{sym}: the news has turned upbeat over the last 6 hours ({n} stories).", sym=sym, n=n) if way == "up"
                   else t("{sym}: the news has turned downbeat over the last 6 hours ({n} stories).", sym=sym, n=n))
            out.append({"kind": "tone", "key": f"news:tone:{sym}:{way}", "sym": sym, "message": msg, "q": sym})
    for sym, value in held.items():
        mv = moves.get(sym)
        f = af.get(sym)
        if on["quiet"] and mv and abs(mv[0]) >= max(QUIET_MIN, QUIET_X * mv[1]) and QUIET_DOWN_MAX < mv[0] < QUIET_UP_MAX \
                and not (f and f["day"]):
            out.append({"kind": "quiet", "key": f"news:quiet:{sym}", "sym": sym, "q": sym,
                        "message": t("{sym} moved {chg} on its last daily close, and no story in the news names it.",
                                     sym=sym, chg=f"{mv[0]:+.1f}%")})
    if on["big"]:
        for s in facts["big"][:2]:
            out.append({"kind": "big", "key": f"news:big:{s.get('id')}", "sym": "", "q": "",
                        "message": t("Big story: “{title}”, carried by {n} outlets.", title=_short(s.get("title")), n=int(s.get("outlets") or 1))})
    total = sum(v for v in held.values() if v > 0)
    if on["topic"] and total > 0:
        best = None
        for tp, syms in facts["topics"].items():
            names = [s for s in held if s in syms]
            share = sum(held[s] for s in names if held[s] > 0) / total
            if share >= TOPIC_SHARE and len(names) >= 1 and (not best or share > best[1]):
                best = (tp, share, names)
        if best:
            tp, share, names = best
            out.append({"kind": "topic", "key": f"news:topic:{tp}", "sym": "", "q": tp,
                        "message": t("{pct}% of your open money sits in assets tied to “{topic}” in today's news: {list}.",
                                     pct=round(100 * share), topic=tp, list=", ".join(sorted(names)))})
    if on["search"]:
        topics = set(facts["topics"])
        for item in searches[:5]:
            q, need = (item if isinstance(item, tuple) else (item, 1))
            toks = search_tokens(q, symbols, topics, outlets)
            # recent_new holds the last SEARCH_HOURS of stories; an alert needs at least one new one (NEW_MIN) and,
            # when the member asked for more, that many matches in the whole window
            hits = sorted([s for s in recent_new if search_hit(s, toks, spot)], key=lambda s: -(_ts(s.get("first_seen")) or 0))
            fresh = [s for s in hits if now is None or now - (_ts(s.get("first_seen")) or 0) <= NEW_MIN * 60]
            if not fresh or len(hits) < max(1, need):
                continue
            if need > 1:
                msg = t("{n} stories on your Ripples search “{q}” in the last 2 hours. The latest: “{title}”.", n=len(hits), q=q, title=_short(fresh[0].get("title")))
            else:
                msg = t("New on your Ripples search “{q}”: “{title}”.", q=q, title=_short(fresh[0].get("title"))) \
                    + (" " + t("And {n} more new stories.", n=len(fresh) - 1) if len(fresh) > 1 else "")
            out.append({"kind": "search", "key": f"news:search:{q.lower()}", "sym": "", "q": q, "message": msg, "story": fresh[0].get("id")})
    return out


def choose(cands: list[dict], sent: dict, sent_last_hour: int, now: float) -> tuple[list[dict], list[dict]]:
    """Cooldowns, then the cap: (alerts to send one by one, alerts for one digest note)."""
    fresh = [c for c in cands if now - sent.get(c["key"], 0) >= COOLDOWN_H[c["kind"]] * 3600]
    fresh.sort(key=lambda c: PRIORITY[c["kind"]])
    room = max(0, CAP_PER_HOUR - sent_last_hour)
    if len(fresh) <= room:
        return fresh, []
    if room <= 0:
        return [], []
    return fresh[:room - 1], fresh[room - 1:]


# ---- the run ------------------------------------------------------------------------------------------------------

def run(db, minute: int | None = None, now: datetime | None = None) -> str:
    """Once every 10 minutes (minute % 10 < 5, right after the news wire). Returns a count line."""
    if minute is not None and minute % 10 >= 5:
        return "not this round"
    now_dt = now or datetime.now(timezone.utc)
    now_ts = now_dt.timestamp()
    since = (now_dt - timedelta(hours=72)).isoformat()
    # no outlet lists for the 72 hours (24 Dec 2026, data review step 3): only their names were used, to tell a saved
    # search for an outlet from one for a word, and an outlet can only match the last SEARCH_HOURS, read in full below
    stories = _pages(lambda: db.table("news_stories").select("id,title,source,first_seen,outlets,assets,topics,sentiment")
                     .gte("first_seen", since).not_.is_("tagged_at", "null").order("first_seen", desc=True))
    recent = _pages(lambda: db.table("news_stories").select("id,title,source,sources,first_seen,outlets,assets,topics")
                    .gte("first_seen", (now_dt - timedelta(hours=SEARCH_HOURS)).isoformat()), most=3)
    facts = news_facts(stories, now_ts)
    outlets = {str(o.get("source")) for s in stories + recent for o in [s, *(s.get("sources") or [])] if isinstance(o, dict) and o.get("source")}
    # members: settings and watchlists, open positions, coin ids → symbols
    users = _pages(lambda: db.table("user_preferences").select("user_id,settings,crypto_watchlist,stock_watchlist"))
    coin_rows = _pages(lambda: db.table("crypto_universe").select("coin_id,symbol,name"), most=3)
    coins = {r["coin_id"]: str(r.get("symbol") or "").upper() for r in coin_rows if r.get("coin_id")}
    stock_rows = _pages(lambda: db.table("equity_universe").select("ticker,name"), most=3)
    spot = spot_terms([(r.get("symbol"), r.get("name")) for r in coin_rows] + [(r.get("ticker"), r.get("name")) for r in stock_rows])
    symbols = set(coins.values()) | {str(a).upper() for s in stories for a in s.get("assets") or []}
    positions = _pages(lambda: db.table("trade_open_positions").select(
        "user_id,asset_key,symbol,invested_usd,pnl_usd,copied,asset_class,leverage,direction,opened_at"), most=10)
    import journal_waypoints

    held_by: dict[str, dict] = {}
    keys_by_sym: dict[str, str] = {}
    for p in positions:
        if p.get("copied") or journal_waypoints.reward_position(p) or not p.get("asset_key"):
            continue
        sym = str(p.get("symbol") or "").upper()
        if not sym:
            continue
        v = float(p.get("invested_usd") or 0) + float(p.get("pnl_usd") or 0)
        h = held_by.setdefault(str(p["user_id"]), {})
        h[sym] = h.get(sym, 0) + v
        keys_by_sym[sym] = p["asset_key"]
    # daily moves of the held assets (asset_market closes), for "moved with no news"
    moves = {}
    keys = sorted(set(keys_by_sym.values()))
    for i in range(0, len(keys), 100):
        try:
            rows = db.table("asset_market").select("asset_key,closes").in_("asset_key", keys[i:i + 100]).execute().data or []
        except Exception:
            rows = []
        for r in rows:
            mv = daily_move(r.get("closes"))
            if mv:
                moves[str(r["asset_key"]).split("|", 1)[-1].upper()] = mv
    # a share split in the last 3 days is not a move (insight_alerts.py sends a split alert instead)
    try:
        import insight_alerts

        today = now_dt.date()
        stock_keys = [k for k in keys if k.startswith("Stock|")]
        for i in range(0, len(stock_keys), 100):
            for r in (db.table("asset_insights").select("asset_key,data").in_("asset_key", stock_keys[i:i + 100]).execute().data or []):
                if insight_alerts.recent_split(r.get("data") or {}, today):
                    moves.pop(str(r["asset_key"]).split("|", 1)[-1].upper(), None)
    except Exception:
        pass
    for sym, key in keys_by_sym.items():          # the symbol's move under the symbol (the key holds the coin id)
        mv = moves.get(str(key).split("|", 1)[-1].upper())
        if mv:
            moves[sym] = mv
    # what was sent in the last 3 days (keys and times), for cooldowns and the hourly cap
    sent_rows = _pages(lambda: db.table("user_notifications").select("user_id,asset_symbol,created_at")
                       .in_("alert_type", list(TYPES)).gte("created_at", (now_dt - timedelta(hours=72)).isoformat()), most=10)
    sent: dict[str, dict] = {}
    hour: dict[str, int] = {}
    for r in sent_rows:
        uid, at = str(r.get("user_id")), _ts(r.get("created_at")) or 0
        k = str(r.get("asset_symbol") or "").split("@", 1)[0]
        for one in (k.removeprefix("news:digest:").split("|") if k.startswith("news:digest:") else [k]):
            d = sent.setdefault(uid, {})
            d[one] = max(d.get(one, 0), at)
        if now_ts - at <= 3600:
            hour[uid] = hour.get(uid, 0) + 1
    members = alerts = digests = 0
    for u in users:
        uid = str(u.get("user_id"))
        settings = u.get("settings") if isinstance(u.get("settings"), dict) else {}
        on = prefs(settings)
        if not any(on.values()):
            continue
        held = held_by.get(uid, {})
        watch = {coins.get(cid, "") for cid in (u.get("crypto_watchlist") or {})} | {str(x).upper() for x in (u.get("stock_watchlist") or {})}
        watch.discard("")
        mins = settings.get("ripple_alert_min") if isinstance(settings.get("ripple_alert_min"), dict) else {}
        searches = [(str(x), _int(mins.get(str(x).lower()), 1)) for x in (settings.get("ripple_alerts") or []) if str(x).strip()] \
            if isinstance(settings.get("ripple_alerts"), list) else []
        if not held and not watch and not on["big"] and not searches:
            continue
        members += 1
        i18n.set_language(i18n.account_language(settings))
        try:
            cands = member_alerts(on, held, watch - set(held), facts, moves, searches, recent, symbols, outlets, spot, now_ts)
            one_by_one, rolled = choose(cands, sent.get(uid, {}), hour.get(uid, 0), now_ts)
            # the key, and the story the alert is about after an "@" (the app opens Ripples with it picked)
            rows = [{"user_id": uid, "alert_type": f"news_{c['kind']}", "asset_name": c["sym"],
                     "asset_symbol": c["key"] + (f"@{c['story']}" if c.get("story") else ""),
                     "message": c["message"]} for c in one_by_one]
            if rolled:
                names = [c["sym"] or c["q"] or t("a big story") for c in rolled]
                rows.append({"user_id": uid, "alert_type": "news_digest", "asset_name": "",
                             "asset_symbol": "news:digest:" + "|".join(c["key"] for c in rolled)[:900],
                             "message": t("{n} more news alerts: {list}. See Ripples.", n=len(rolled), list=", ".join(dict.fromkeys(names)))})
                digests += 1
            if rows:
                db.table("user_notifications").insert(rows).execute()
                alerts += len(one_by_one)
        except Exception as exc:
            print(f"News alerts: one member skipped ({type(exc).__name__})")
        finally:
            i18n.set_language(None)
    return f"{len(stories)} tagged stories read; {members} members checked; {alerts} alerts and {digests} digests sent"


def link_for(alert_type: str, key: str) -> str:
    """Where an alert opens in the app: Ripples, searched for its asset, topic or saved search, with the story it is
    about picked (Alerts.jsx reads the same key)."""
    k, _, story = str(key or "").partition("@")
    story = story if story.isdigit() else ""
    m = re.match(r"news:(mine|spike|tone|quiet|topic|search):([^:]+)", k)
    big = re.match(r"news:big:(\d+)", k)
    story = story or (big.group(1) if big else "")
    if m and m.group(1) == "quiet":          # a move with no news behind it: the asset, not Ripples
        return f"#search/{m.group(2)}"
    sym = m.group(2) if m and m.group(1) in ("mine", "spike", "tone") else ""
    if story or sym:          # the whole pond, the story picked and the asset selected (Alerts.jsx builds the same)
        return f"#ripples//{story}" + (f"!{sym}" if sym else "")
    return f"#ripples/{m.group(2)}" if m else "#ripples"
