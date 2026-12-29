"""
🎧 The spoken briefings (20 Nov 2026), in two kinds:

* 🌍 The Morning Outlook: the same for everyone, made twice a day: the Asia & Europe edition just after the US
  close, and the Americas edition before the New York morning. The main markets (S&P 500, Nasdaq, the dollar, gold,
  oil, the VIX), the top five coins, the markets' mood, the Tide and the events on the horizon. Shared files under
  general/ in the bucket, with one shared feed; the app and the daily email always give the newest edition, which is
  the one made for the listener's morning wherever they are.
* 🧭 Your Passage Plan, spoken (Pro and Elite): the day's written AI Passage Plan (navigator.py), read aloud, so the
  written and spoken plans always say the same. Kept in the 📓 Logbook with the written plan.

Both are styled like the shipping forecast, read by the free Kokoro voice, over the music for the morning's weather
(briefing_audio.py).

Where they go (storage bucket "briefings", public, sql/2026-11-20_briefings.sql):
* general/<YYYY-MM-DD>-<edition>.mp3 and .txt, general/episodes.json and general/feed.xml;
* <token>/<YYYY-MM-DD>.mp3 and .txt and <token>/feed.xml for each member's spoken plan, under a random token: anyone
  with the link can listen, like any private podcast link, and the member can make a new one.
The app plays both in 📸 Snapshot (and the plan in 📓 Logbook); the daily summary email links both
(listen_links). The worker is run_briefings.py, every 15 minutes. Both describe; neither says what to buy or sell.
The older choices (sections, assets, length) are kept in the settings but no longer used.
"""

from __future__ import annotations

import html
import json
import re
import secrets
from datetime import datetime, timedelta, timezone

from ta_core import keep

BUCKET = "briefings"
SECTIONS = ("markets", "tides", "watchlist", "changes", "funnels", "events")
SECTION_NAMES = {"markets": "🌍 Market sentiment", "tides": "🌊 The Tide", "watchlist": "⭐ Your watchlist",
                 "changes": "🔔 What changed overnight", "funnels": "🔻 Your funnels", "events": "📅 The week's events"}
LENGTHS = (2, 3, 4, 5)                       # minutes
WORDS_PER_MINUTE = 150
VOICES = {"bf_emma": "Emma (UK)", "bm_george": "George (UK)", "af_heart": "Heart (US)", "am_michael": "Michael (US)"}
MAX_ASSETS = 12
KEEP_EPISODES = 7                            # a week, in the feed and the bucket (21 Nov 2026)
DEFAULT_HOUR = 6


def defaults(zone: str = "UTC") -> dict:
    # On unless the member turns it off (21 Nov 2026): made ready each morning for Pro and Elite (the worker checks
    # the plan and that the member has used the app in the last week).
    return {"on": True, "hour": DEFAULT_HOUR, "zone": zone or "UTC", "minutes": 3, "sections": list(SECTIONS),
            "assets": [], "voice": "bf_emma", "email": False, "token": "", "journal": True}


# One time and one time zone for the account (Angus, 24 Nov 2026): the daily summary's "Send at" and "Time zone" in
# Settings (alert_preferences.digest_hour / digest_tz), passed in as these two keys. The Passage Plan is made the hour
# before, so the summary can link it. It is made every day for Pro and Elite (no on/off switch any more).
ACCOUNT_TZ, ACCOUNT_HOUR = "_account_tz", "_account_hour"


def with_account_time(settings: dict | None, alerts: dict | None) -> dict:
    """The settings with the account's time and time zone (from the alert preferences) added, for reading only."""
    out = dict(settings or {}) if isinstance(settings, dict) else {}
    alerts = alerts if isinstance(alerts, dict) else {}
    if alerts.get("digest_tz"):
        out[ACCOUNT_TZ] = alerts["digest_tz"]
    if alerts.get("digest_hour") is not None:
        out[ACCOUNT_HOUR] = alerts["digest_hour"]
    return out


def settings_of(settings: dict | None) -> dict:
    """The member's briefing choices (user_preferences.settings["briefing"]) over the defaults, with the account's
    time and time zone when given (with_account_time)."""
    settings = settings if isinstance(settings, dict) else {}
    zone = settings.get(ACCOUNT_TZ) or settings.get("digest_tz") or "UTC"
    saved = settings.get("briefing") if isinstance(settings.get("briefing"), dict) else {}
    out = {**defaults(zone), **saved}
    if settings.get(ACCOUNT_TZ):
        out["zone"] = settings[ACCOUNT_TZ]
    if settings.get(ACCOUNT_HOUR) is not None:
        out["hour"] = int(settings[ACCOUNT_HOUR]) - 1          # ready the hour before the summary is sent
    out["on"] = True
    out["sections"] = [s for s in out.get("sections") or [] if s in SECTIONS] or list(SECTIONS)
    out["minutes"] = min(LENGTHS, key=lambda m: abs(m - int(out.get("minutes") or 3)))
    out["hour"] = max(0, min(23, int(out.get("hour") if out.get("hour") is not None else DEFAULT_HOUR)))
    out["voice"] = out["voice"] if out.get("voice") in VOICES else "bf_emma"
    return out


def new_token() -> str:
    return secrets.token_urlsafe(18)


def local_now(zone: str, now: datetime | None = None) -> datetime:
    from digest import safe_zone

    return (now or datetime.now(timezone.utc)).astimezone(safe_zone(zone))


def due(settings: dict | None, now: datetime | None = None) -> bool:
    """Today's episode should be made now: asked for with the button, or switched on, the chosen hour has come in the
    member's zone and today's isn't made yet."""
    raw = settings if isinstance(settings, dict) else {}
    b = settings_of(raw)
    state = raw.get("briefing_state") if isinstance(raw.get("briefing_state"), dict) else {}
    if state.get("requested"):
        return True
    if not b["on"]:
        return False
    here = local_now(b["zone"], now)
    return here.hour >= b["hour"] and state.get("made") != here.date().isoformat()


# ---------------------------------------------------------------------------------------------- gathering facts

def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None


def _report_words(report) -> str:
    if not isinstance(report, dict):
        return ""
    return " ".join(str(report.get("summary") or "").split())[:600]


def _fresh(stamp, hours: float, now: datetime) -> bool:
    try:
        at = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return False
    return now - at <= timedelta(hours=hours)


def watch_assets(prefs: dict, chosen: list | None) -> list[tuple[str, str, str]]:
    """(kind, id, name) of the watchlist assets to cover: the chosen ones (keys "Crypto|bitcoin"), else the whole
    watchlist, at most MAX_ASSETS."""
    out = []
    for kind, column in (("Crypto", "crypto_watchlist"), ("Stock", "stock_watchlist")):
        lst = prefs.get(column) or {}
        items = lst.items() if isinstance(lst, dict) else [(x, x) for x in lst]
        for asset_id, name in items:
            out.append((kind, str(asset_id), str(name or asset_id)))
    if chosen:
        wanted = set(chosen)
        out = [a for a in out if f"{a[0]}|{a[1]}" in wanted or f"{a[0]}|{a[1].lower()}" in wanted
               or f"{a[0]}|{a[1].upper()}" in wanted]
    return out[:MAX_ASSETS]


def plan_of(supabase, user_id: str) -> str:
    """The member's plan (user_plans; no row means the beta default, as in the app)."""
    import plans

    try:
        rows = supabase.table("user_plans").select("plan").eq("user_id", user_id).limit(1).execute().data or []
    except Exception:
        rows = []
    return plans.normalise(rows[0].get("plan") if rows else None)


def personal_allowed(plan: str) -> bool:
    """The spoken Passage Plan comes with Pro and Elite."""
    import plans

    return plans.includes(plan, "pro")


def gather(supabase, user_id: str, prefs: dict, b: dict, now: datetime | None = None) -> dict:
    """The facts for one member's briefing, as plain data (no prose beyond the stored summaries)."""
    now = now or datetime.now(timezone.utc)
    settings = prefs.get("settings") if isinstance(prefs.get("settings"), dict) else {}
    crypto = settings.get("trade_crypto", True) is not False
    stocks = settings.get("trade_equities", True) is not False
    facts: dict = {}
    want = set(b["sections"])

    # The conditions behind the morning's weather (the music and the opening's tone), whatever sections are chosen:
    # the Tide's direction and the sea state.
    try:
        import tides

        snap = tides.latest(supabase) or {}
        tide, sea = snap.get("tide") or {}, snap.get("sea") or {}
        facts["conditions"] = {"tide": tide.get("label") if tide.get("status") == "ok" else None,
                               # the new reading waiting to hold 5 closes ("slack" while the label is still "out")
                               "tide_pending": tide.get("raw_label") if tide.get("status") == "ok" and tide.get("pending")
                               else None,
                               "sea": sea.get("state") if sea.get("status") == "ok" else None,
                               # Bitcoin's own volatility score: the weekend's sea, when stock markets are shut
                               "btc_vol_score": sea.get("btc_vol_score") if sea.get("status") == "ok" else None}
    except Exception:
        facts["conditions"] = {}

    if "markets" in want:
        try:
            rows = supabase.table("market_mood").select("market_key, sentiment_score, sentiment_report, "
                                                       "sentiment_updated_at").execute().data or []
        except Exception:
            rows = []
        moods = []
        for row in rows:
            key = row.get("market_key")
            if (key == "crypto" and not crypto) or (key == "stock" and not stocks):
                continue
            if not _fresh(row.get("sentiment_updated_at"), 48, now):
                continue
            score = _num(row.get("sentiment_score"))
            # The app shows this news mood on -100..+100 with words (score_colours, market_store._coverage_label);
            # the forecast says the same number and words. The stored 0..100 score only sets the weather.
            moods.append({"market": "crypto" if key == "crypto" else "stock market",
                          "score_0_to_100": score, **news_mood(score),
                          "summary": _report_words(row.get("sentiment_report"))})
        facts["markets"] = moods

    if "tides" in want:
        # The Tide's daily note (the tide, the sea state, the currents pulling hardest) with the events on the near
        # horizon from the Tides calendar, and "rocks ahead" when a big release is within a day.
        try:
            import macro_calendar
            import tides

            snap = tides.latest(supabase)
            soon = [e for e in macro_calendar.upcoming(now, days=7) if e["tier"] != 0]     # releases, not market dates
            facts["tide"] = [str(x) for x in tides.summary(snap, soon, now)] if snap else []
            storm = macro_calendar.storm_warning(now)
            if storm:
                facts["tide"].append(f"Rocks ahead: {storm['name']} at {storm['at'].strftime('%A %H:%M')} UTC, "
                                     f"{storm['why']}")
        except Exception as exc:
            print(f"Tide skipped in a briefing: {str(exc)[:120]}")
            facts["tide"] = []

    if "watchlist" in want:
        from market_store import asset_market_key

        assets = watch_assets(prefs, b.get("assets"))
        keys = {asset_market_key(k, i): (k, i, n) for k, i, n in assets}
        rows = {}
        if keys:
            try:
                got = (supabase.table("asset_market").select("asset_key, readings, sentiment_score, sentiment_report, "
                                                            "sentiment_updated_at").in_("asset_key", list(keys))
                       .execute().data or [])
                rows = {r["asset_key"]: r for r in got}
            except Exception:
                rows = {}
        items = []
        for key, (kind, asset_id, name) in keys.items():
            row = rows.get(key) or {}
            fields = ((row.get("readings") or {}).get("fields") or {}) if isinstance(row.get("readings"), dict) else {}
            item = {"name": name, "kind": "crypto" if kind == "Crypto" else "stock",
                    "one_day_change_covers": one_day_covers("crypto" if kind == "Crypto" else "equity", None, now)}
            for f in ("latest_price", "change_1d", "change_7d", "rsi"):
                if fields.get(f) is not None:
                    item[f] = fields[f]
            for f, v in fields.items():          # the Trend, Stretch and Flow readings and their words
                if isinstance(v, (int, float, str)) and re.match(r"^(trend|stretch|flow)", str(f)) and v not in ("", None):
                    item[f] = v
            if _fresh(row.get("sentiment_updated_at"), 72, now):
                item["news_sentiment_0_to_100"] = _num(row.get("sentiment_score"))
                words = _report_words(row.get("sentiment_report"))
                if words:
                    item["news_summary"] = words[:300]
            items.append(item)
        facts["watchlist"] = items

    if "changes" in want:
        since = (now - timedelta(hours=24)).isoformat()
        try:
            notes = (supabase.table("user_notifications").select("asset_name, message, alert_type, created_at")
                     .eq("user_id", user_id).gte("created_at", since).neq("alert_type", "funnel")
                     .order("created_at", desc=True).limit(20).execute().data or [])
        except Exception:
            notes = []
        facts["changes"] = [" ".join(str(n.get("message") or "").split())[:200] for n in notes if n.get("message")]

    if "funnels" in want:
        try:
            import funnel_view

            facts["funnels"] = [{"funnel": f["name"], "candidates": f["candidates"], "more": f["more"],
                                 "flagged": f["flagged"], "line": f["line"]}
                                for f in funnel_view.digest_lines(supabase, user_id)]
        except Exception:
            facts["funnels"] = []

    if "events" in want:
        try:
            import macro_calendar

            facts["events"] = [{"what": e["name"], "when_utc": event_when(e), "why": e["why"]}
                               for e in macro_calendar.upcoming(now, days=7) if e["at"] >= now][:6]     # ahead only
        except Exception:
            facts["events"] = []
    return facts


# ---------------------------------------------------------------------------------------------- the Morning Outlook

GENERAL = "general"                         # the shared folder in the bucket
EDITIONS = {
    # made at (UTC hour, minute); named for the morning it serves; its date is that morning's date in `zone`
    "east": {"name": "Asia & Europe edition", "at": (21, 30), "zone": "Asia/Singapore"},
    "west": {"name": "Americas edition", "at": (10, 30), "zone": "America/New_York"},
}
EDITION_WINDOW_HOURS = 8                    # a missed edition is still made this long after its time, then skipped
KEEP_GENERAL = 14                           # a week of both editions (21 Nov 2026)
GENERAL_SECTIONS = ("recent_events", "markets", "key_markets", "cryptos", "tides", "events")
GENERAL_SECTION_NAMES = {"recent_events": "since yesterday: scheduled events that have just happened, and their result from "
                                          "the headlines (say only what the headlines say)",
                         "markets": "market sentiment", "key_markets": "the main markets",
                         "cryptos": "the top five coins", "tides": "the Tide", "events": "the week's events"}
KEY_STOCKS = {"SPY": "S&P 500 (the SPY fund)", "QQQ": "Nasdaq 100 (the QQQ fund)"}
TOP_COINS = {"bitcoin": "Bitcoin", "ethereum": "Ether", "solana": "Solana", "ripple": "XRP", "binancecoin": "BNB"}
TIDES_MARKETS = ("dollar", "gold", "oil", "fear")         # from the Tides readings


def edition_slot(edition: str, now: datetime) -> tuple[datetime, str]:
    """(when the newest run of this edition was due, at or before now; its episode id "<YYYY-MM-DD>-<edition>",
    dated by the morning it serves)."""
    from zoneinfo import ZoneInfo

    hour, minute = EDITIONS[edition]["at"]
    at = now.astimezone(timezone.utc).replace(hour=hour, minute=minute, second=0, microsecond=0)
    if at > now:
        at -= timedelta(days=1)
    day = at.astimezone(ZoneInfo(EDITIONS[edition]["zone"])) + timedelta(hours=6)    # the morning it serves
    return at, f"{day.date().isoformat()}-{edition}"


def editions_due(made: dict, now: datetime | None = None) -> list[tuple[str, str]]:
    """[(edition, episode id)] to make now: its time has come, within the window, and it isn't made yet."""
    now = now or datetime.now(timezone.utc)
    out = []
    for edition in EDITIONS:
        at, eid = edition_slot(edition, now)
        if eid not in made and now - at <= timedelta(hours=EDITION_WINDOW_HOURS):
            out.append((edition, eid))
    return out


def newest(meta: dict) -> str:
    """The newest episode id in an episodes.json record (by when it was made), or ""."""
    best = max(((str(m.get("made_at") or ""), k) for k, m in (meta or {}).items() if isinstance(m, dict)),
               default=("", ""))
    return best[1]


def news_mood(score) -> dict:
    """A stored 0..100 news-mood score as the app shows it: {"news_mood": -100..+100, "news_mood_words": "mildly
    bearish"}, empty when missing."""
    from score_colours import sentiment_category_score, sentiment_shown

    shown, cat = sentiment_shown(score), sentiment_category_score(score)
    if shown is None:
        return {}
    words = ("bullish" if cat >= 60 else "mildly bullish" if cat >= 53 else "mixed" if cat >= 47
             else "mildly bearish" if cat >= 40 else "bearish")
    return {"news_mood": shown, "news_mood_words": words}


# 🌊 One sea (29 Dec 2026, Angus): the Outlook's headline calls the day's weather a sea ("Rough seas", from the news mood),
# and the Tides page's sea state is something else, how much prices swing. Shown together they contradicted each other
# ("Rough seas" beside "Sea moderate"). In the Outlook and the videos only the headline is a sea; swings are "volatility".
VOLATILITY = {"calm": "low", "moderate": "normal", "rough": "high", "storm": "extreme"}
_SEA_STATE_LINE = re.compile(r"\bSea state (calm|moderate|rough|storm) \([^)]*\)\.?", re.I)
_SEA_WORD = {"calm": 0, "calmed": 0, "calmer": 0, "flat": 0, "smooth": 0, "smoother": 0, "gentle": 0, "quiet": 0, "placid": 0, "glassy": 0,
             "tranquil": 0, "clear": 0, "sunny": 0, "blue": 0, "steady": 1, "slight": 1, "moderate": 2, "changeable": 2, "mixed": 2,
             "choppy": 3, "rough": 3, "rougher": 3, "heavy": 3, "stormy": 4, "storm": 4}
_SEA_FITS = {"sunny": {0, 1}, "fair": {0, 1}, "changeable": {2}, "rough": {3}, "stormy": {3, 4}}
_WORDS = "|".join(sorted(_SEA_WORD, key=len, reverse=True))
_SEAS = r"(?:sea state|seas?|waters|skies)"
_SEA_SAID = re.compile(rf"\b({_WORDS})\s+{_SEAS}\b|\b{_SEAS}\s+(?:(?:is|are|was|were|has|have|had|been|stays?|stayed|remains?|remained|looks?|looked|"
                       rf"turns?|turned|still|now|fairly|quite|very|mostly|rather|relatively|largely|a|little|bit)\s+){{0,4}}({_WORDS}|calmed)\b", re.I)
_NAMED_SEA = re.compile(r"\b(?!The\b|Crypto\b|Our\b|These\b|And\b)[A-Z][a-z]+\s+$")          # "Red Sea", "Strait waters": real places
_NEGATED = re.compile(r"\b(?:not|never|no|no longer|hardly|anything but|far from)\s+(?:the\s+|exactly\s+)?$", re.I)


def in_plain_volatility(text: str) -> str:
    return _SEA_STATE_LINE.sub(lambda m: f"Volatility is {VOLATILITY[m[1].lower()]}.", text or "")


def other_seas(text: str, weather_: str) -> list[str]:
    """The seas or skies a text describes that aren't the headline's weather: ["sea is moderate"] on a rough day. Real seas
    ("Red Sea shipping") and "anything but calm seas" are left alone."""
    out = []
    for m in _SEA_SAID.finditer(text or ""):
        before = text[:m.start()]
        if (not m[1] and _NAMED_SEA.search(before)) or _NEGATED.search(before):
            continue
        if _SEA_WORD[(m[1] or m[2]).lower()] not in _SEA_FITS.get(weather_, {2}):
            out.append(m[0])
    return out


def ask_for_one_sea(send, messages: list[dict], text: str, weather_: str) -> str:
    """The AI's script, asked once more when it describes a second sea; "" when it does again (the plain script is used).
    Nothing is ever cut out of a sentence: a real price move could go with it."""
    bad = other_seas(text, weather_)
    if not bad:
        return text
    print(f"Outlook script: a second sea ({', '.join(bad)}) on a {weather_} day, asking again", flush=True)
    again = send(messages + [{"role": "assistant", "content": text}, {"role": "user", "content":
                 f"The weather is {weather_}, but you also wrote: {'; '.join(bad)}. Describe no other sea or weather; keep every "
                 "fact and number. Write the whole script again, script text only."}])
    return "" if other_seas(again, weather_) else again


def for_ai(facts: dict) -> dict:
    """The facts as the AI sees them: the markets' mood only as the app shows it (the stored 0..100 score is left
    out, so it is never spoken)."""
    out = dict(facts)
    if out.get("markets"):
        out["markets"] = [{k: v for k, v in m.items() if k != "score_0_to_100"} for m in out["markets"]]
    if out.get("conditions"):
        cond = dict(out["conditions"])
        cond["volatility"] = VOLATILITY.get(cond.pop("sea", None))
        cond.pop("btc_vol_score", None)
        out["conditions"] = cond
    if out.get("tide"):
        out["tide"] = [in_plain_volatility(str(x)) for x in out["tide"]]
    return out


def mood_line(m: dict) -> str:
    """One spoken line for a market's news mood, as the app shows it."""
    if m.get("news_mood") is None:
        return ""
    n = m["news_mood"]
    market = "crypto market" if m["market"] == "crypto" else m["market"]
    return (f"News about the {market} reads {m['news_mood_words']}, "
            f"{'plus ' if n > 0 else 'minus ' if n < 0 else ''}{abs(n)} on a scale of minus 100 to plus 100.")


def _pct(a, b):
    try:
        return round((float(a) / float(b) - 1) * 100, 2) if b else None
    except (TypeError, ValueError):
        return None


US_CLOSED_UTC = 21              # the US session of a day is over by 21:00 UTC, winter or summer
US_CLOSE_HOUR = 16  # New York


def _late_session(kind: str, asset_id: str, load, last_day: str, now: datetime | None = None):
    """(date, close) of a finished US session that the daily candles don't hold yet, from the hourly candles, or None.
    Yahoo's daily bar for a session can arrive hours after it closes (24 Nov 2026: at 02:00 UTC the daily candles still
    ended on Friday, so the video led with Friday's fall, while the hourly line in the same video showed Monday's
    rebound)."""
    from zoneinfo import ZoneInfo

    try:
        if load is None:
            import chart_data

            load = chart_data.load_candles
        h = load(kind, asset_id, "1h", "7D")["candles"]
        h = h[~h["forming"]] if "forming" in h else h
        h = h.dropna(subset=["close"])
        if not len(h):
            return None
        ny = ZoneInfo("America/New_York")
        stamp = h.index[-1].to_pydatetime()
        stamp = stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)
        day = stamp.astimezone(ny).date()
        if day.isoformat() <= last_day:
            return None
        closed = datetime(day.year, day.month, day.day, US_CLOSE_HOUR, tzinfo=ny)
        if (now or datetime.now(timezone.utc)) < closed:
            return None
        return day.isoformat(), float(h["close"].iloc[-1])
    except Exception:
        return None


def _day_ticker(asset_id: str) -> dict | None:
    """A coin's last 24 hours. 27 Dec 2026: the pair comes from the one checked look-up every reader uses. It came from
    pair_for with no ticker, which only knows a coin once the coin list has been loaded, and the video, the Outlook and
    the stories never load it: since 11 Dec they told the last full UTC day instead, without a word."""
    try:
        import binance_data as bn

        tick = bn.day_ticker(bn.checked_pair(asset_id))
    except Exception as exc:
        print(f"24-hour price of {asset_id}: failed ({type(exc).__name__}); its last full day is told", flush=True)
        return None
    if tick is None:
        print(f"24-hour price of {asset_id}: none; its last full day is told", flush=True)
    return tick


def _week_ago(asset_id: str, at) -> float | None:
    """A coin's price exactly 7 days before `at`."""
    try:
        import binance_data as bn

        return bn.price_at(bn.checked_pair(asset_id), at - timedelta(days=7))
    except Exception:
        return None


# The index each fund stands for (28 Dec 2026): the forecast says "the S&P 500", so its moves are the index's own, as on
# the Snapshot. The SPY fund rose 0.8% on 24 December where the index rose 0.7%, and a fund's price also drops on the day
# it pays its dividend, so its week said 2.9% where the index's said 3.3%.
INDEX_OF = {"SPY": "^GSPC", "QQQ": "^NDX"}


def _week_start(days: list[str], now: datetime | None = None) -> int | None:
    """Where a share market's week begins: its last close at least 7 days before the latest weekday, open or not. After
    a holiday, 5 sessions back is a day earlier than the week the Tides show for gold, oil and the dollar (28 Dec 2026:
    in one video "over the week" ran from Friday 18 December for them and from Thursday 17 for shares)."""
    try:
        last = datetime.fromisoformat(days[-1]).date()
        end = ((now or datetime.now(timezone.utc)) - timedelta(hours=US_CLOSED_UTC)).date()   # the day whose session is over
        while end.weekday() >= 5:
            end -= timedelta(days=1)
        # Only a holiday puts the latest weekday ahead of the last close; a longer gap is late data, so count from it.
        end = end if 0 < (end - last).days <= 3 else last
        start = (end - timedelta(days=7)).isoformat()
        return max(i for i, d in enumerate(days[:-1]) if d and d <= start)
    except (ValueError, IndexError, TypeError):
        return None


def pd_day(at) -> str:
    try:
        return at.date().isoformat()
    except AttributeError:
        return ""


def _candle_moves(kind: str, asset_id: str, load=None, now: datetime | None = None, ticker=None, ago=None) -> dict:
    """Last daily close and its 1-day and 1-week moves, from the chart's candles (Yahoo or Binance). A week is 7
    daily candles for crypto (it trades every day) and 5 for shares (trading days only), so both mean the same week."""
    try:
        if load is None:
            import chart_data

            load = chart_data.load_candles
        got = load(kind, asset_id, "1D", "3M")
        c = got["candles"]
        c = c[~c["forming"]] if "forming" in c else c
        c = c.dropna(subset=["close"])
        closes = [float(x) for x in c["close"].tolist()]
        days = [i.date().isoformat() if hasattr(i, "date") else "" for i in c.index]
        last_day = c.index[-1].date().isoformat() if len(c) and hasattr(c.index[-1], "date") else None
    except Exception:
        return {}
    if kind == "equity" and last_day:
        late = _late_session(kind, asset_id, load, last_day, now)
        if late:
            closes.append(late[1])
            days.append(late[0])
            last_day = late[0]
    as_of, change_24h = None, None
    # Crypto: the latest price, and its change over the last 24 hours (Binance's 24h figures, the same the app shows;
    # 11 Dec 2026, Angus: the app and the videos must match, and crypto never closes). The week runs to the latest
    # price too.
    if kind == "crypto":
        tick = ticker(asset_id) if ticker else _day_ticker(asset_id)
        if tick:
            closes.append(float(tick["last"]))
            days.append(pd_day(tick["at"]))
            last_day = days[-1]
            change_24h = _pct(tick["last"], tick["open"])
            as_of = tick["at"]
    if len(closes) < 8:
        return {}
    week = -8 if kind == "crypto" else -6
    if as_of is not None:
        # A coin's week is the 7 days to its latest price (28 Dec 2026: counted in daily closes it was only 6 just after
        # midnight UTC, and a video made then said Bitcoin rose 9.0% where 7 days gave 6.4%).
        week = -9 if as_of.astimezone(timezone.utc).hour < 12 and len(closes) >= 9 else -8
        was = (ago or (_week_ago if ticker is None else lambda *a: None))(asset_id, as_of)
        if was:
            closes[week], days[week] = float(was), pd_day(as_of - timedelta(days=7))
    if kind == "equity":
        start = _week_start(days, now)
        week = week if start is None else start - len(closes)
    return {"latest_price": round(float(closes[-1]), 4) if abs(closes[-1]) >= 0.01 else keep(float(closes[-1]), 6),
            "change_1d": change_24h if change_24h is not None else _pct(closes[-1], closes[-2]),
            "change_7d": _pct(closes[-1], closes[week]), "last_day": last_day,
            "as_of": as_of.isoformat() if as_of is not None else None,
            "week_closes": [keep(float(x), 6) for x in closes[week:]],         # the closes the week's change spans
            "week_days": days[week:]}


def one_day_covers(kind: str, last_day: str | None, now: datetime, as_of: str | None = None) -> str:
    """What a market's 1-day change covers, in words the script can say (feedback 23 Nov 2026: on a Monday morning
    the S&P 500's "today" was really Friday). Shares: the last finished US session, named by its day. Crypto: the
    last full day, which ends at midnight UTC."""
    if kind == "equity":
        if not last_day:
            return "the last finished US trading session"
        d = datetime.fromisoformat(last_day)
        when = "today" if d.date() >= now.astimezone(timezone.utc).date() else "not today"
        return f"the US trading session of {d.strftime('%A')} {d.day} {d.strftime('%B')} ({when})"
    end = now.astimezone(timezone.utc).date()
    if as_of:
        at = datetime.fromisoformat(as_of).astimezone(timezone(timedelta(hours=7)))
        return f"the last 24 hours, to the latest price at {at.strftime('%H:%M')} Bangkok time on {at.strftime('%A')}"
    first = end - timedelta(days=1)
    return f"the 24 hours to midnight UTC at the start of {end.strftime('%A')} (all of {first.strftime('%A')} UTC)"


def move_span(a: dict) -> str:
    """How a script names a 1-day move's period: "on Friday" for a share, "over the last 24 hours" for crypto."""
    if a.get("session_day"):
        return "on " + datetime.fromisoformat(a["session_day"]).strftime("%A")
    if a.get("kind") == "stock" or "fund" in str(a.get("name", "")):
        return "in the last trading session"
    if str(a.get("one_day_change_covers") or "").startswith("the 24 hours to midnight"):
        return "over the last full day"
    return "over the last 24 hours"


def session_word(last_day: str | None) -> str:
    """A share move's session as a short label: "Fri"."""
    return datetime.fromisoformat(last_day).strftime("%a") if last_day else "Last session"


# 🧾 "Since yesterday" (Drew, 10 Dec 2026: after the Fed decision the video never said what happened): a notable event
# from the calendar that happened in the last day and a half, told with its result from Ripples' own headlines since.
SINCE_HOURS = 36
SINCE_WORDS = {"fomc": ("fed", "fomc", "powell", "rate", "rates", "federal reserve"),
               "cpi": ("cpi", "inflation", "consumer price"),
               "jobs": ("payroll", "payrolls", "jobs", "unemployment", "nonfarm", "labor market"),
               "ppi": ("ppi", "producer price", "wholesale"),
               "deadline": ()}


def recent_events(db, now: datetime) -> list[dict]:
    """[{what, when_utc, headlines}] for notable events in the last SINCE_HOURS with at least one Ripples headline
    about them since they happened (the result, in the news's own words)."""
    import macro_calendar

    out = []
    for e in macro_calendar.events():
        if e["tier"] == 0 or not (now - timedelta(hours=SINCE_HOURS) <= e["at"] <= now):
            continue
        words = SINCE_WORDS.get(e["kind"]) or tuple(w.lower() for w in re.findall(r"[A-Za-z]{4,}", e["name"]))
        try:
            rows = (db.table("news_stories").select("title,outlets,first_seen").gte("first_seen", e["at"].isoformat())
                    .order("outlets", desc=True).limit(80).execute().data or [])
        except Exception:
            rows = []
        hits = [r["title"] for r in rows if r.get("title") and any(
            re.search(rf"\b{re.escape(w)}\b", r["title"].lower()) for w in words)][:3]
        if hits:
            out.append({"what": e["name"], "when_utc": e["at"].strftime("%A %d %B, %H:%M"), "headlines": hits})
    return out[:2]


def event_when(e: dict) -> str:
    """When an event is, in UTC; a market holiday is the whole day, not a time."""
    day = e["at"].strftime("%A %d %B")
    return f"{day}, all day" if e.get("kind") == "holiday" and "closed" in e["name"].lower() else f"{day}, {e['at']:%H:%M} UTC"


def general_facts(supabase, now: datetime | None = None, load=None) -> dict:
    """The facts for the Morning Outlook, the same for everyone: the markets' mood, the main markets, the top five
    coins, the Tide (with rocks ahead) and the week's events."""
    now = now or datetime.now(timezone.utc)
    prefs = {"crypto_watchlist": dict(TOP_COINS), "stock_watchlist": dict(KEY_STOCKS), "settings": {}}
    b = {"sections": ["markets", "tides", "watchlist", "events"], "assets": []}
    facts = gather(supabase, "", prefs, b, now)
    items = facts.pop("watchlist", []) or []
    by_name = {i["name"]: i for i in items}
    stocks, coins = [], []
    for kind, names, out in (("equity", KEY_STOCKS, stocks), ("crypto", TOP_COINS, coins)):
        for asset_id, name in names.items():
            item = dict(by_name.get(name) or {"name": name})
            item.pop("kind", None)
            moves = {}
            if item.get("change_1d") is None or item.get("latest_price") is None:
                moves = _candle_moves(kind, INDEX_OF.get(asset_id, asset_id), load, now)
                item.update({k: v for k, v in moves.items() if v is not None and k != "last_day"})
            else:
                # Both moves come from the chart's daily candles, the same figures as the chart and the period the
                # script names. Shares: the stored reading can lag a session (24 Nov 2026: Friday's fall was told as
                # Monday's, the day the Nasdaq rose about 7%), and its 7-day change counts 7 trading days where the
                # forecast's week is 5. Coins: the stored reading is a rolling 24 hours, while the script says "the
                # day to midnight UTC" (24 Nov 2026: Bitcoin -1.0% told for a UTC Monday the chart shows at 0.0%).
                moves = _candle_moves(kind, INDEX_OF.get(asset_id, asset_id), load, now)
                for k in ("change_1d", "change_7d", "latest_price"):       # the price beside its moves (10 Dec: BNB's was old)
                    if moves.get(k) is not None:
                        item[k] = moves[k]
            item["as_of"] = moves.get("as_of")            # when a coin's 24 hours end; None: its last full day is told
            if kind == "equity":
                item["session_day"] = moves.get("last_day")
            item["one_day_change_covers"] = one_day_covers(kind, moves.get("last_day"), now, moves.get("as_of"))
            if kind == "equity":        # both editions are heard on a later morning: the session is never "today"
                item["one_day_change_covers"] = item["one_day_change_covers"].replace("(today)", "(not today)")
                item.pop("latest_price", None)            # a fund's price means little to a listener; its moves do
            out.append(item)
    tides_markets = []
    try:
        import tides

        snap = tides.latest(supabase) or {}
        for key in TIDES_MARKETS:
            c = (snap.get("currents") or {}).get(key) or {}
            if c.get("status") == "ok":
                tides_markets.append({"name": c.get("name"), "value": c.get("value"), "change_7d": c.get("change_7"),
                                      "change_30d": c.get("change_30"), "direction_30d": c.get("direction"),
                                      "band_against_5_years": c.get("band"), "last_day": c.get("as_of"),
                                      "unit_of_changes": "points" if c.get("unit") == "pts" else "percent"})
    except Exception as exc:
        print(f"Tides markets skipped in the forecast: {str(exc)[:120]}")
    facts["key_markets"] = stocks + tides_markets
    facts["cryptos"] = coins
    try:
        facts["recent_events"] = recent_events(supabase, now)
    except Exception as exc:
        print(f"Recent events skipped: {type(exc).__name__}")
        facts["recent_events"] = []
    if not facts.get("events"):                           # a quiet week: name the next big release instead
        try:
            import macro_calendar

            nxt = [e for e in macro_calendar.upcoming(now, days=35) if e["tier"] != 0 and e["at"] >= now][:1]   # the next one ahead
            facts["events"] = [{"what": e["name"], "when_utc": event_when(e), "why": e["why"],
                                "note": "nothing scheduled this week; this is the next one"} for e in nxt]
        except Exception:
            pass
    return facts


GENERAL_SYSTEM = (
    "You write the script for the MarketNavi Morning Outlook, a short spoken market briefing that every member "
    "of the app hears, the same for everyone. MarketNavi is a market-signals app whose market-conditions feature "
    "is called Tides. Style it like the shipping forecast sailors listen to at dawn: calm, measured, a steady rhythm, "
    "each area of the market given in turn (the tide, how much prices are swinging, the winds, rocks ahead on the route), with a "
    "light nautical flavour that stays perfectly clear to a newcomer. Never let the metaphor hide a fact: say plainly "
    "what moved and by how much. It is read aloud by a text-to-speech voice and also shown as text, so write for the ear in short "
    "sentences and plain words, but write every number as a figure, the way a reader expects (\"about 3%\", "
    "\"about $62,000\", \"54.4%\", \"-11\", \"19:00 UTC\"); it is turned into speech automatically. No lists, no "
    "headings, no other symbols, no emoji, no markdown, no URLs. Round every price to a natural figure (\"about "
    "$62,000\", \"just under $1\") and changes to one decimal at most. Use only the facts given; never "
    "invent prices, news or events, and say nothing about a section that has no facts. Changes are percent unless "
    "marked as points. " + "Each market's 1-day change covers exactly the period in its one_day_change_covers: name that period "
    "(\"on Friday\", \"over the last 24 hours\") and never call it today's move unless it says today. Describe; never tell the listener to buy, sell or hold, and give no price targets. Trend, "
    "stretch and flow readings run from minus 100 to plus 100 (above zero leans up). A market's news sentiment is given as "
    "news_mood, from minus 100 to plus 100 (0 is mixed), with its words; say it that way, and call it sentiment, never mood. Asset news sentiment runs "
    "from 0 to 100, with 50 neutral. The overall weather given (sunny, fair, changeable, rough or stormy) sets the tone of the "
    "opening line. The overall weather given is the only sea or weather you describe: never call the sea, the waters or the weather anything else. Tell volatility in plain words (\"volatility is normal\"), never as a sea. Open with \"This is the MarketNavi Morning Outlook, {edition}, for\" the day and date, follow "
    "the sections in the order given with a short spoken link between them, and close with one line saying this is a "
    "summary of the app's readings, not advice, then end with exactly \"Fair winds and following seas.\" Write about {words} "
    "words. Reply with the script text only."
)
GENERAL_MINUTES = 3


def general_prompt(facts: dict, edition: str, day: datetime) -> tuple[str, list[dict]]:
    order = [s for s in GENERAL_SECTIONS if facts.get({"tides": "tide"}.get(s, s))]
    user = {"date": day.strftime("%A %d %B %Y"), "edition": EDITIONS[edition]["name"],
            "overall_weather_from_market_mood": weather(facts, day.weekday() >= 5),
            "sections_in_order": [GENERAL_SECTION_NAMES[s] for s in order],
            "facts": {GENERAL_SECTION_NAMES[s]: for_ai(facts).get({"tides": "tide"}.get(s, s)) for s in order}}
    system = GENERAL_SYSTEM.format(edition=EDITIONS[edition]["name"], words=GENERAL_MINUTES * WORDS_PER_MINUTE)
    return system, [{"role": "user", "content": json.dumps(user, ensure_ascii=False, default=str)}]


def plain_general(facts: dict, edition: str, day: datetime) -> str:
    """The forecast without AI, from the facts alone."""
    out = [f"This is the MarketNavi Morning Outlook, {EDITIONS[edition]['name']}, for {day.strftime('%A %d %B')}."]
    for m in facts.get("markets") or []:
        if mood_line(m):
            out.append(mood_line(m))
    for a in (facts.get("key_markets") or []) + (facts.get("cryptos") or []):
        move = a.get("change_1d") if a.get("change_1d") is not None else a.get("change_7d")
        if move is not None:
            span = move_span(a) if a.get("change_1d") is not None else "over the week"
            out.append(f"{a['name']} moved {move:+.1f}% {span}.")
    out += [in_plain_volatility(str(x)) for x in (facts.get("tide") or [])[:3]]
    for e in (facts.get("events") or [])[:4]:
        out.append(f"{e['what']}, {e['when_utc']}.")
    out.append("That's the outlook. It summarises the app's readings and is not advice. Fair winds and following seas.")
    return " ".join(out)


def write_general(supabase, facts: dict, edition: str, day: datetime, chat=None) -> tuple[str, str]:
    """(script, who wrote it) for one edition of the Morning Outlook."""
    import ai_providers

    provider = ai_providers.pick("briefing", ai_providers.app_choice(supabase, "briefing"))
    if ai_providers.available(provider):
        system, messages = general_prompt(facts, edition, day)
        try:
            def send(msgs):
                reply = (chat or ai_providers.chat)(provider, system, msgs, max_tokens=1500)
                if isinstance(reply, (tuple, list)):          # ai_providers.chat gives (text, finished)
                    reply = reply[0]
                return clean(reply.get("text") if isinstance(reply, dict) else str(reply))

            text = ask_for_one_sea(send, messages, send(messages), weather(facts, day.weekday() >= 5))
            if len(text.split()) >= 80:
                return text, provider
        except Exception as exc:
            print(f"Outlook script by AI failed: {str(exc)[:160]}")
    return clean(plain_general(facts, edition, day)), "template"


# ---------------------------------------------------------------------------------------------- the spoken Passage Plan

PLAN_HEADINGS = {"conditions": "First, the conditions.", "weather on the route": "The weather on the route.",
                 "your vessels": "Your vessels.", "your waypoints": "Your waypoints.", "hazards": "Hazards.",
                 "things to watch": "Things to watch.", "today": "And for today."}

# The member's money results are never said aloud (the spoken plan plays from podcast apps and can be overheard): the
# written plan gives them in brackets after a percent ("up 4.2% (+$84.10)"); in Your waypoints any amount goes too.
# Prices elsewhere (an asset at $59,935) stay.
_MONEY_BRACKET = re.compile(r"\s*\((?:[^()]*?[$€£¥฿][^()]*?)\)")
_MONEY = re.compile(r"[+−-]?\s?[$€£¥฿]\s?\d[\d,]*(?:\.\d+)?(?:\s?[kKmM]\b)?")


def no_money(text: str, all_amounts: bool = False) -> str:
    text = _MONEY_BRACKET.sub("", text or "")
    if all_amounts:
        text = _MONEY.sub("", text)
    return re.sub(r"\s+([.,;:!?])", r"\1", re.sub(r"\s{2,}", " ", text)).strip()


def outlook_text(script: str) -> str:
    """The Morning Outlook as people read it (8 Dec 2026): figures, not words ("54.4%", "$47,700"), whatever the
    writer did. The voice gets for_voice() of the same text."""
    import numwords
    return numwords.figures(script)


def for_voice(text: str) -> str:
    """Text written with figures, ready for the text-to-speech voice (as the spoken Passage Plan does)."""
    return _say_numbers(text)


_CLOCK = "twelve one two three four five six seven eight nine ten eleven".split()


def _say_clock(m) -> str:
    """A 24-hour time as people say it (8 Dec 2026): 19:00 -> seven PM, 13:30 -> one thirty PM, 07:05 -> seven oh five
    AM, 00:00 -> midnight, 12:00 -> noon. The voice otherwise read "zero seven zero zero". AM and PM are written
    without dots (11 Dec 2026): the voice paused at each dot of "a.m.", between the two letters."""
    import numwords
    h, mins = int(m.group(1)), int(m.group(2))
    if mins == 0 and h in (0, 12):
        return "midnight" if h == 0 else "noon"
    words = {v: k for k, v in numwords.UNITS.items()}
    words.update({v: k for k, v in numwords.TENS.items()})
    def say(n):
        return words[n] if n in words else f"{words[n - n % 10]} {words[n % 10]}"
    minute = "" if mins == 0 else (" oh " + words[mins] if mins < 10 else " " + say(mins))
    return f"{_CLOCK[h % 12]}{minute} {'AM' if h < 12 else 'PM'}"


_ZONES = {"UTC", "GMT", "ET", "EST", "EDT", "Eastern", "Pacific", "Central", "London", "New", "Bangkok", "Tokyo", "BST",
          "CET", "Hong", "Singapore", "Sydney", "time"}


def _say_ampm(m) -> str:
    """ "a.m." / "p.m." as AM / PM (the voice paused at each dot); its full stop kept when it also ended the sentence
    (the next word starts with a capital and isn't a time zone)."""
    word = "AM" if m.group(1).lower() == "a" else "PM"
    nxt = m.group(4)
    ends = m.group(2) == "." and (nxt is None or (nxt[:1].isupper() and nxt not in _ZONES))
    return word + ("." if ends else "")


def say_ampm(text: str) -> str:
    return re.sub(r"\b([aApP])\.\s?[mM]\b(\.?)(?=(\s+(\w+))?)", _say_ampm, text)


def _say_numbers(text: str) -> str:
    """Signs and symbols a voice reads badly, as words: +2.1% -> plus 2.1 percent, 62/100 -> 62 out of 100."""
    text = full_dates(text)
    text = re.sub(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", _say_clock, text)     # 19:00 UTC -> seven PM UTC
    text = text.replace("m..", "m.")
    text = say_ampm(text)
    text = re.sub(r"(?<![\w.])\+(?=\d)", "plus ", text)
    text = re.sub(r"(?<![\w.])[-−–](?=\d)", "minus ", text)
    text = re.sub(r"(\d)\s*/\s*100\b", r"\1 out of 100", text)
    text = text.replace("%", " percent").replace("→", " to ").replace("≈", "about ").replace("&", " and ")
    text = re.sub(r"\be\.g\.", "for example", text)
    text = re.sub(r"\bi\.e\.", "that is", text)
    return text


def spoken_plan(body: str, day: datetime) -> str:
    """The written Passage Plan as a script to read aloud: the same words, with a spoken opening and close, each
    heading said as a short line, and signs said as words."""
    out = [f"This is your MarketNavi Passage Plan for {day.strftime('%A %d %B')}."]
    section = ""
    for raw in (body or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^[#>*\s]*\**\s*[^\w*]*\s*([A-Za-z][A-Za-z ]+?)\s*\**\s*(?:[-–—:]\s*(.*))?$", line)
        heading = m and m.group(1).strip().lower() in PLAN_HEADINGS and (line.startswith(("*", "#")) or m.group(2))
        if heading:
            section = m.group(1).strip().lower()
            out.append(PLAN_HEADINGS[section])
            line = m.group(2) or ""
        line = re.sub(r"^[-*•]\s+", "", line)
        line = clean(_say_numbers(no_money(line, all_amounts=section == "your waypoints")))
        if line:
            out.append(line if line[-1] in ".!?:" else line + ".")
    out.append("That's your Passage Plan. It describes the app's readings and is not advice. Fair winds and following "
               "seas.")
    return plan_paragraphs(" ".join(out))


def plan_paragraphs(text: str) -> str:
    """The spoken Passage Plan laid out to read (24 Nov 2026, Angus): a paragraph per heading, each Expectation on a
    line of its own, and the close in its own paragraph with "Fair winds" on its own line. Only line breaks change,
    so the voice reads it the same; works on plans saved before as one block, too."""
    text = " ".join(str(text or "").split())
    if not text:
        return ""
    for head in list(PLAN_HEADINGS.values()) + ["That's your Passage Plan."]:
        text = text.replace(" " + head, "\n\n" + head)
    text = re.sub(r" (?=Expectation:)", "  \n", text)
    return text.replace(" Fair winds and following seas.", "  \nFair winds and following seas.")


def tag_line(kind: str, day: datetime) -> str:
    """The closing line, said after a pause with the music still playing: "That was your daily market briefing for
    20 November 2026, brought to you by MarketNavi." kind: "general" or "passage"."""
    what = "Passage Plan briefing" if kind == "passage" else "daily market briefing"
    return f"That was your {what} for {day.day} {day.strftime('%B %Y')}, brought to you by MarketNavi."


# ---------------------------------------------------------------------------------------------- the weather

WEATHERS = ("sunny", "fair", "changeable", "rough", "stormy")


MOOD_WEATHER = {"bullish": 0, "mildly bullish": 1, "mixed": 2, "mildly bearish": 3, "bearish": 4}


def weather_reasons(facts: dict, weekend: bool = False) -> dict:
    """What sets the morning's weather (20 Dec 2026, trader review; ten stormy videos in a row on mildly bullish news):
    - the news mood, in the app's own words (news_mood): bullish sunny, mildly bullish fair, mixed changeable, mildly
      bearish rough, bearish stormy. The average of the markets covered; at the weekend only crypto's;
    - the backdrop (the Tide, and on weekdays the sea) moves it one step at most, but never to either end: stormy needs
      bearish news, sunny needs bullish news (27 Dec 2026: -7 on a day of ETF inflows was told as stormy);
    - on weekdays a sea in storm across markets (real stress: it needs the VIX high too) means no better than rough;
    - at the weekend the sea shown is Bitcoin's volatility alone (the VIX is Friday's). It adds no step, whichever way
      prices moved, because it can stay extreme for weeks; in storm it only rules out sunny."""
    markets = [m for m in facts.get("markets") or [] if m.get("score_0_to_100") is not None]
    crypto_only = weekend and any(m.get("market") == "crypto" for m in markets)
    if crypto_only:
        markets = [m for m in markets if m.get("market") == "crypto"]
    scores = [m["score_0_to_100"] for m in markets]
    if not scores:
        scores = [a.get("news_sentiment_0_to_100") for a in facts.get("watchlist") or []
                  if a.get("news_sentiment_0_to_100") is not None]
    words = news_mood(sum(scores) / len(scores)).get("news_mood_words") if scores else None
    cond = facts.get("conditions") or {}
    sea, crypto_sea = cond.get("sea"), False
    if crypto_only and cond.get("btc_vol_score") is not None:      # a crypto weekend: Bitcoin's own sea
        import tides

        sea = next(n for top, n, _ in tides.SEA_BANDS if cond["btc_vol_score"] < top)
        crypto_sea = True
    step = {"in": -1, "out": 1}.get(cond.get("tide"), 0)
    if not crypto_sea:
        step += {"calm": -1, "rough": 1, "storm": 1}.get(sea, 0)
    level = MOOD_WEATHER.get(words or "mixed", 2) + max(-1, min(1, step))
    if words != "bearish":
        level = min(level, 3)
    if words != "bullish":
        level = max(level, 1)
    if sea == "storm":                         # a storm across markets; Bitcoin alone is often there (trader review)
        level = max(level, 1 if crypto_sea else 3)
    return {"weather": WEATHERS[max(0, min(4, level))], "news": words, "tide": cond.get("tide"), "sea": sea,
            "crypto_sea": crypto_sea}


def weather(facts: dict, weekend: bool = False) -> str:
    """The morning's weather, sunny to stormy (rules in weather_reasons). Picks the music
    (video/music/briefing_bed_<weather>.mp3) and sets the opening's tone. 11 Dec 2026 (trader review): a scheduled
    release no longer forces the weather to rough; the warning is still read out in the briefing."""
    return weather_reasons(facts, weekend)["weather"]


# ---------------------------------------------------------------------------------------------- the script

SYSTEM = (
    "You write the script for a short spoken morning briefing for one member of MarketNavi, a market-signals "
    "app whose market-conditions feature is called Tides. Style it like the shipping forecast sailors listen to at "
    "dawn: calm, measured, a steady rhythm, each area of the market given in turn (the tide, how much prices are swinging, the "
    "winds, rocks ahead on the route), with a light nautical flavour that stays perfectly clear to a newcomer. "
    "Never let the metaphor hide a fact: say plainly what moved and by how much. It will be read aloud by a "
    "text-to-speech voice, so write for the ear: short sentences, plain words, numbers rounded and said naturally "
    "(\"about 3 percent\", \"sixty-two thousand dollars\"), no lists, no headings, no symbols, no emoji, no markdown, "
    "no URLs. Use only the facts given; never invent prices, news or events, and say nothing about a section that has "
    "no facts. Describe; never tell the listener to buy, sell or hold, and give no price targets. Trend, stretch and "
    "flow readings run from minus 100 to plus 100 (above zero leans up). Each 1-day change covers exactly the period "
    "in its one_day_change_covers: name that period (\"in the last session\", \"over the last 24 hours\") and "
    "never call it today's move unless it says today. A market's news mood is given as news_mood, "
    "from minus 100 to plus 100 (0 is mixed), with its words; say it that way. Asset news sentiment runs from 0 to "
    "100, with 50 neutral. The overall weather given (sunny, fair, changeable, rough or stormy) sets the tone of the "
    "opening line. The overall weather given is the only sea or weather you describe: never call the sea, the waters or the weather anything else. Tell volatility in plain words (\"volatility is normal\"), never as a sea. Open with \"This is the MarketNavi Morning Outlook for\" the day and date, follow the sections "
    "in the order given with a short spoken link between them, and close with one line saying this is a summary of "
    "the app's readings, not advice, then end with exactly \"Fair winds and following seas.\" Write about {words} words. Reply "
    "with the script text only."
)


def prompt(facts: dict, b: dict, day: datetime, name: str = "") -> tuple[str, list[dict]]:
    order = [s for s in b["sections"] if facts.get({"tides": "tide"}.get(s, s))]
    words = b["minutes"] * WORDS_PER_MINUTE
    user = {"listener_first_name": name or None, "date": day.strftime("%A %d %B %Y"),
            "overall_weather_from_market_mood": weather(facts, day.weekday() >= 5),
            "sections_in_order": order, "facts": {s: for_ai(facts).get({"tides": "tide"}.get(s, s)) for s in order}}
    return SYSTEM.format(words=words), [{"role": "user", "content": json.dumps(user, ensure_ascii=False, default=str)}]


def plain_script(facts: dict, b: dict, day: datetime) -> str:
    """A script without AI, from the facts alone (used when the AI is unavailable)."""
    out = [f"This is the MarketNavi Morning Outlook for {day.strftime('%A %d %B')}."]
    for m in facts.get("markets") or []:
        out.append(mood_line(m))
        if m.get("summary"):
            out.append(m["summary"])
    out += [in_plain_volatility(str(x)) for x in (facts.get("tide") or [])[:3]]
    for a in facts.get("watchlist") or []:
        bits = [a["name"]]
        if a.get("change_1d") is not None:
            bits.append(f"moved {a['change_1d']:+.1f} percent {move_span(a)}")
        if a.get("news_sentiment_0_to_100") is not None:
            bits.append(f"with news sentiment at {round(a['news_sentiment_0_to_100'])}")
        out.append(", ".join(bits) + ".")
    for c in (facts.get("changes") or [])[:6]:
        out.append(c if c.endswith(".") else c + ".")
    for f in facts.get("funnels") or []:
        n = len(f.get("candidates") or []) + int(f.get("more") or 0)
        out.append(f"Your funnel {f['funnel']} has {n} candidate{'s' if n != 1 else ''}.")
    for e in facts.get("events") or []:
        out.append(f"{e['what']}, {e['when_utc']}.")
    out.append("That's the outlook. It summarises the app's readings and is not advice. Fair winds and following seas.")
    return " ".join(x for x in out if x)


_MONTHS = {"jan": "January", "feb": "February", "mar": "March", "apr": "April", "jun": "June", "jul": "July",
           "aug": "August", "sep": "September", "sept": "September", "oct": "October", "nov": "November",
           "dec": "December"}
_DAYS = {"mon": "Monday", "tue": "Tuesday", "tues": "Tuesday", "wed": "Wednesday", "thu": "Thursday",
         "thur": "Thursday", "thurs": "Thursday", "fri": "Friday", "sat": "Saturday", "sun": "Sunday"}
_MONTH_RE = re.compile(r"(?<=\d )(" + "|".join(_MONTHS) + r")\b\.?|\b(" + "|".join(_MONTHS) + r")\.?(?= \d)", re.I)
_DAY_RE = re.compile(r"\b(" + "|".join(d.capitalize() for d in _DAYS) + r")\b\.?(?=,? \d)")   # "Fri 4", not "sun 3"


def full_dates(text: str) -> str:
    """Dates said in full (25 Nov 2026, Angus: "Dec" is confusing in a spoken briefing): "Fri 4 Dec" -> "Friday 4
    December". Only short names next to a day number change, so words like "march" or "sun" are left alone."""
    text = _MONTH_RE.sub(lambda m: _MONTHS[(m.group(1) or m.group(2)).lower()], text or "")
    return _DAY_RE.sub(lambda m: _DAYS[m.group(1).lower()], text)


def clean(text: str) -> str:
    """Strip what a voice would read out badly: markdown marks, emoji, URLs, stray symbols; dates in full."""
    text = full_dates(re.sub(r"https?://\S+", "", text or ""))
    text = re.sub(r"[*_#`>|~\[\]]", "", text).replace("\\n", " ")
    text = re.sub(r"[\U0001F000-\U0001FAFF☀-➿️]", "", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def write_script(supabase, facts: dict, b: dict, day: datetime, name: str = "", chat=None) -> tuple[str, str]:
    """(script, who wrote it): the AI chosen for briefings, else the plain script."""
    import ai_providers

    provider = ai_providers.pick("briefing", ai_providers.app_choice(supabase, "briefing"))
    if ai_providers.available(provider):
        system, messages = prompt(facts, b, day, name)
        try:
            def send(msgs):
                reply = (chat or ai_providers.chat)(provider, system, msgs, max_tokens=1500)
                if isinstance(reply, (tuple, list)):          # ai_providers.chat gives (text, finished)
                    reply = reply[0]
                return clean(reply.get("text") if isinstance(reply, dict) else str(reply))

            text = ask_for_one_sea(send, messages, send(messages), weather(facts, day.weekday() >= 5))
            if len(text.split()) >= 60:
                return text, provider
        except Exception as exc:
            print(f"Briefing script by AI failed: {str(exc)[:160]}")
    return clean(plain_script(facts, b, day)), "template"


# ---------------------------------------------------------------------------------------------- storage and feed

def public_url(supabase_url: str, path: str) -> str:
    return f"{supabase_url.rstrip('/')}/storage/v1/object/public/{BUCKET}/{path}"


def feed_xml(base: str, token: str, episodes: list[dict], title: str = "Your MarketNavi Passage Plan",
             about: str = "Your private daily Passage Plan from MarketNavi, read aloud: a summary of the app's "
                          "readings, not advice.", item: str = "Passage Plan") -> str:
    """A podcast feed (RSS 2.0 + iTunes tags): episodes [{day, label, url, bytes, seconds, summary}] newest first."""
    esc = html.escape
    items = "".join(
        f"<item><title>{esc(e.get('title') or (item + ', ' + e['label']))}</title><guid isPermaLink=\"false\">{esc(token[:6] + '-' + e['day'])}</guid>"
        f"<pubDate>{esc(e['pub'])}</pubDate><description>{esc(e.get('summary') or '')}</description>"
        f"<enclosure url=\"{esc(e['url'])}\" length=\"{int(e.get('bytes') or 0)}\" type=\"audio/mpeg\"/>"
        f"<itunes:duration>{int(e.get('seconds') or 0)}</itunes:duration></item>"
        for e in episodes)
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
            "<rss version=\"2.0\" xmlns:itunes=\"http://www.itunes.com/dtds/podcast-1.0.dtd\"><channel>"
            f"<title>{esc(title)}</title><link>https://marketnavi.ai</link>"
            f"<description>{esc(about)}</description><language>en</language><itunes:author>MarketNavi</itunes:author>"
            "<itunes:image href=\"https://marketnavi.ai/podcast-cover.jpg\"/><itunes:block>Yes</itunes:block>"
            f"<itunes:explicit>false</itunes:explicit>{items}</channel></rss>")


def stored_json(supabase, path: str) -> dict:
    try:
        got = json.loads(supabase.storage.from_(BUCKET).download(path))
        return got if isinstance(got, dict) else {}
    except Exception:
        return {}


def listen_links(supabase, base: str, settings: dict | None, plan: str, now: datetime | None = None
                 ) -> list[tuple[str, str]]:
    """[(words, url)] for the daily email: the newest Morning Outlook, and, for Pro and Elite, the spoken Passage
    Plan only when it is today's in the member's own time zone (23 Nov 2026: Monday's email linked Sunday's plan,
    made 18 hours before; one not made yet today is left out rather than an old one linked)."""
    now = now or datetime.now(timezone.utc)
    out = []
    general = stored_json(supabase, f"{GENERAL}/episodes.json")
    eid = newest(general)
    if eid and base:
        name = EDITIONS.get(eid[11:], {}).get("name", "")
        out.append((f"🌍 The Morning Outlook ({name})" if name else "🌍 The Morning Outlook",
                    public_url(base, f"{GENERAL}/{eid}.mp3")))
    b = settings_of(settings)
    if b.get("token") and base and personal_allowed(plan):
        meta = stored_json(supabase, f"{b['token']}/episodes.json")
        day = newest(meta)
        if day and day[:10] == local_now(b["zone"], now).date().isoformat():
            out.append(("🧭 Your Passage Plan", public_url(base, f"{b['token']}/{day}.mp3")))
    return out
