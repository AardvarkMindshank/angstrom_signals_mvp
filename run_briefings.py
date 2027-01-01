"""
🎧 Makes the spoken briefings that are due (briefing.py): every 15 minutes from .github/workflows/briefing.yml.

    python run_briefings.py --check                 # prints how many are due (the voice is set up only when some are)
    python run_briefings.py                         # makes them
    python run_briefings.py --sample out.mp3 general|passage   # a sample from today's readings, saved nowhere

🌍 The Morning Outlook (the same for everyone): each edition once a day (briefing.EDITIONS), under general/ in the
"briefings" bucket, with episodes.json and one shared feed.xml (the last 28 episodes).

🧭 The spoken Passage Plan (Pro and Elite, when switched on or asked for): the member's newest written Passage Plan
from the last 14 hours (navigator.latest_plan), else one written now and saved in their logbook, read aloud, under
<token>/<day>.mp3 and .txt with their private feed. The repository is public, so the log names no member and prints
no briefing text.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import briefing


def _client():
    from supabase import create_client

    import run_alerts

    url, key = run_alerts.load_credentials()
    db = create_client(url, key)
    ensure_bucket(db)
    return db, url


def ensure_bucket(db) -> None:
    """The public "briefings" storage bucket (sql/2026-11-20_briefings.sql), made here if it is missing so the
    episodes always have somewhere to go. Needs the service key; quietly does nothing without it."""
    opts = {"public": True, "file_size_limit": 26214400,             # 25 MB: the daily videos live here too
            "allowed_mime_types": ["audio/mpeg", "text/plain", "application/json", "application/rss+xml",
                                   "video/mp4", "image/jpeg"]}
    try:
        got = db.storage.get_bucket(briefing.BUCKET)
        if "video/mp4" not in (getattr(got, "allowed_mime_types", None) or []):
            db.storage.update_bucket(briefing.BUCKET, opts)
            print("Briefings bucket now takes the daily videos too.")
    except Exception:
        try:
            db.storage.create_bucket(briefing.BUCKET, options=opts)
            print("Made the briefings storage bucket.")
        except Exception as exc:
            print(f"Could not make the briefings bucket: {type(exc).__name__}")


def _prefs(db) -> list[dict]:
    """Every member's preferences, with the account's time and time zone (Settings: the daily summary's) added to
    their settings for reading (briefing.with_account_time); nothing extra is ever saved back."""
    rows = (db.table("user_preferences").select("user_id, crypto_watchlist, stock_watchlist, settings")
            .execute().data or [])
    try:
        alerts = {a["user_id"]: a for a in (db.table("alert_preferences").select("user_id, digest_tz, digest_hour")
                                            .execute().data or [])}
    except Exception:
        alerts = {}
    return [{**r, "settings": briefing.with_account_time(r.get("settings"), alerts.get(r["user_id"]))} for r in rows]


def _meta(db, token: str) -> dict:
    try:
        return json.loads(db.storage.from_(briefing.BUCKET).download(f"{token}/episodes.json"))
    except Exception:
        return {}


def general_due(db, now=None) -> list[tuple[str, str]]:
    return briefing.editions_due(_meta(db, briefing.GENERAL), now or datetime.now(timezone.utc))


ACTIVE_DAYS = 7                     # a morning plan is made only for members who used the app this past week


def recently_active(db, now=None, days: int = ACTIVE_DAYS) -> set | None:
    """User ids seen in the app in the last <days> (user_activity, else the last sign-in). None when neither can be
    read, so nobody is left out by mistake."""
    now = now or datetime.now(timezone.utc)
    since = (now - timedelta(days=days)).isoformat()
    try:
        rows = db.table("user_activity").select("user_id").gte("last_seen_at", since).execute().data or []
        return {r["user_id"] for r in rows}
    except Exception:
        pass
    try:
        out, page = set(), 1
        while True:
            users = db.auth.admin.list_users(page=page, per_page=1000) or []
            for u in users:
                seen = getattr(u, "last_sign_in_at", None)
                seen = seen.isoformat() if hasattr(seen, "isoformat") else str(seen or "")
                if seen and seen >= since[:19]:
                    out.add(str(u.id))
            if len(users) < 1000:
                return out
            page += 1
    except Exception:
        return None


def _due_row(db, p: dict, now, active_now) -> dict | None:
    """This member's row if their briefing should be made now, or None."""
    settings = p.get("settings") if isinstance(p.get("settings"), dict) else {}
    if not briefing.due(settings, now):
        return None
    b = briefing.settings_of(settings)
    state = settings.get("briefing_state") if isinstance(settings.get("briefing_state"), dict) else {}
    asked = str(state.get("requested") or "")
    if not asked:
        # The morning plan made ahead: only for Pro and Elite members who used the app this past week.
        if p["user_id"] not in active_now() or not briefing.personal_allowed(briefing.plan_of(db, p["user_id"])):
            return None
    if not b.get("token") and not asked:
        b["token"] = briefing.new_token()          # first morning plan: the member's private folder and feed
        _save_state(db, p["user_id"], settings, briefing={"token": b["token"]})
        settings = {**settings, "briefing": {**(settings.get("briefing") or {}), "token": b["token"]}}
        p = {**p, "settings": settings}
    if not b.get("token"):
        return None                                 # a button press: the app makes the token first
    meta = _meta(db, b["token"])
    made = max((m.get("made_at") or "" for m in meta.values() if isinstance(m, dict)), default="")
    today = briefing.local_now(b["zone"], now).date().isoformat()
    if (asked and asked > made) or (b["on"] and today not in meta
                                    and briefing.local_now(b["zone"], now).hour >= b["hour"]):
        if briefing.personal_allowed(briefing.plan_of(db, p["user_id"])):
            return p
        elif asked:
            _save_state(db, p["user_id"], settings, briefing_state={"requested": None,
                        "error": "The spoken Passage Plan comes with Pro and Elite.", "error_at": now.isoformat()})
    return None


def due_rows(db, now=None) -> list[dict]:
    """The members whose briefing should be made now. The settings say so (briefing.due); the bucket's own record
    (episodes.json: the days made and when) is the final word, as the app may save an older copy of the settings
    over the worker's note."""
    now = now or datetime.now(timezone.utc)
    out, active, failed = [], None, 0

    def active_now():
        nonlocal active
        if active is None:
            found = recently_active(db, now)
            active = found if found is not None else {q["user_id"] for q in _prefs(db)}
        return active

    rows = _prefs(db)
    for p in rows:
        try:                                           # one member's odd settings never stop everyone else's
            row = _due_row(db, p, now, active_now)
        except Exception as exc:
            failed += 1
            print(f"A member's Passage Plan was skipped ({type(exc).__name__}).")
            continue
        if row:
            out.append(row)
    if failed and failed == len(rows):                     # not one odd member: the job itself is broken, so the run must show as failed
        raise RuntimeError("no member's Passage Plan could be looked at")
    if failed:
        print(f"::warning::{failed} Passage Plan(s) skipped: their settings couldn't be read or saved.")
    return out


def _save_state(db, user_id: str, settings: dict, **changes) -> None:
    """Merge into settings["briefing_state"] / ["briefing"] on the member's row (the worker's service key)."""
    import member_settings
    member_settings.change(db, user_id, lambda now: {k: {**(now.get(k) or {}), **v} for k, v in changes.items()}, job=True)


def _episodes(db, url: str, token: str) -> list[dict]:
    """The episodes in a folder (a member's token, or general/), newest first:
    [{day, label, title, pub, url, bytes, seconds, summary}]. General ids are "<day>-<edition>"."""
    try:
        files = db.storage.from_(briefing.BUCKET).list(token, {"limit": 200}) or []
    except Exception:
        files = []
    meta = _meta(db, token)
    ids = {f["name"][:-4] for f in files if str(f.get("name", "")).endswith(".mp3")}
    out = []
    for eid in ids:
        m = meta.get(eid) or {}
        day, edition = eid[:10], eid[11:]
        try:
            made = datetime.fromisoformat(str(m.get("made_at")).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            made = datetime.fromisoformat(day).replace(hour=6, tzinfo=timezone.utc)
        label = datetime.fromisoformat(day).strftime("%A %d %B %Y")
        title = (f"Morning Outlook, {briefing.EDITIONS[edition]['name']}, {label}"
                 if edition in briefing.EDITIONS else None)
        out.append({"day": eid, "label": label, "title": title, "made": made,
                    "pub": made.strftime("%a, %d %b %Y %H:%M:%S +0000"),
                    "url": briefing.public_url(url, f"{token}/{eid}.mp3"), "bytes": m.get("bytes", 0),
                    "seconds": m.get("seconds", 0), "summary": m.get("summary", "")})
    return sorted(out, key=lambda e: e["made"], reverse=True)


def _upload(db, path: str, data: bytes, kind: str) -> None:
    db.storage.from_(briefing.BUCKET).upload(path, data, {"content-type": kind, "upsert": "true",
                                                         "cache-control": "300"})


def _email(db, user_id: str, day_label: str, listen: str, feed: str) -> None:
    import run_alerts
    from email_brand import render_email

    to = run_alerts.user_email(db, user_id)
    if not to:
        return
    page, plain = render_email(
        "🧭 Your Passage Plan is ready to play",
        [f"Today's Passage Plan, {day_label}, is ready to play. It is the same plan you can read in your 📓 Logbook, "
         "read aloud.", "It describes the app's readings for your watchlist and funnels. It is not advice."],
        button=("▶️ Listen now", listen),
        footnote=("To get it in a podcast app, add your private feed (Apple Podcasts: Library, then Follow a Show by "
                  f"URL): {feed}. Change the time and voice in the app under 📓 Logbook."),
        preheader="Your Passage Plan is ready to play.")
    run_alerts.send_digest_email(to, f"🧭 Your Passage Plan, {day_label}", page, plain)


def _watchlist(row: dict) -> dict:
    def as_dict(v):
        return v if isinstance(v, dict) else {str(x): str(x) for x in (v or [])}

    return {"crypto": as_dict(row.get("crypto_watchlist")), "stock": as_dict(row.get("stock_watchlist"))}


def _plan_for(db, user_id: str, row: dict, now: datetime) -> tuple[dict, str]:
    """(the written plan to read, who wrote it): the newest from the last 14 hours, else one written now with the AI
    chosen for briefings and saved in the member's logbook."""
    import ai_providers
    import navigator
    import tides

    kept = navigator.latest_plan(db, user_id, now=now)
    if kept:
        return kept, str(kept.get("model") or "logbook")
    provider = ai_providers.pick("briefing", ai_providers.app_choice(db, "briefing"))
    b = briefing.settings_of(row.get("settings") if isinstance(row.get("settings"), dict) else {})
    body, used = navigator.write_plan(db, user_id, _watchlist(row), tides.latest(db), provider,
                                      zone=b["zone"], journal=b.get("journal") is not False)
    if not navigator.complete(body):
        raise RuntimeError("the Passage Plan came back cut short")
    return {"body": body, "created_at": datetime.now(timezone.utc).isoformat()}, used


def sample_for_admins(now: datetime | None = None) -> int:
    """🧭 The new member-focused Passage Plan (passage.py) for each admin account, sent to that admin by email
    (written plan, spoken script, and the audio attached), saved nowhere (24 Nov 2026). Prints no member data."""
    import base64
    import html as html_

    import briefing_audio
    import passage
    import run_alerts
    from email_brand import render_email

    db, _url = _client()
    now = now or datetime.now(timezone.utc)
    ids = [r["user_id"] for r in (db.table("profiles").select("user_id").eq("role", "admin").execute().data or [])]
    sent = 0
    for user_id in ids:
        row = next((p for p in _prefs(db) if p["user_id"] == user_id), None)
        if not row:
            continue
        b = briefing.settings_of(row.get("settings") if isinstance(row.get("settings"), dict) else {})
        here = briefing.local_now(b["zone"], now)
        f = passage.facts(db, user_id, row, now)
        plan, writer = passage.write(db, f, here)
        if not plan:
            print(f"Sample Passage Plan not written: {writer}")
            continue
        weather = briefing.weather(briefing.gather(db, user_id, row, {"sections": ["markets", "tides"],
                                                                     "assets": []}, now))
        with tempfile.TemporaryDirectory() as tmp:
            mp3 = Path(tmp) / "passage_plan_sample.mp3"
            seconds = briefing_audio.make(plan["spoken"], mp3, b["voice"], Path(tmp), weather=weather,
                                          tag=briefing.tag_line("passage", here))
            audio = base64.b64encode(mp3.read_bytes()).decode()
        to = run_alerts.user_email(db, user_id)
        written = html_.escape(plan["written"]).replace("\n", "<br>")
        written = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", written)
        page, plain = render_email(
            "🧭 A sample of the new Passage Plan",
            ["A sample of the new Passage Plan, about your own watchlist, funnels and alerts, written from today's "
             "readings. It is saved nowhere: your real plan and Logbook are unchanged. The spoken version is "
             f"attached ({round(seconds)} s).", written, "<b>The spoken script</b><br>" + html_.escape(plan["spoken"])],
            preheader="A sample of the new Passage Plan.")
        ok = run_alerts.send_digest_email(to, f"🧭 Sample: the new Passage Plan, {here.strftime('%a %d %b')}", page,
                                          plain, attachments=[{"filename": "passage_plan_sample.mp3",
                                                               "content": audio}])
        sent += int(bool(ok))
        print(f"Sample Passage Plan: {'sent' if ok else 'not sent'} ({round(seconds)} s, written by {writer})")
    return sent


def make_one(db, url: str, row: dict, now: datetime) -> bool:
    import briefing_audio

    user_id = row["user_id"]
    settings = row.get("settings") if isinstance(row.get("settings"), dict) else {}
    b = briefing.settings_of(settings)
    token = b["token"]
    here = briefing.local_now(b["zone"], now)
    day = here.date().isoformat()
    plan, writer = _plan_for(db, user_id, row, now)
    script = briefing.spoken_plan(plan["body"], here)
    facts = briefing.gather(db, user_id, row, {"sections": ["markets", "tides"], "assets": []}, now)
    with tempfile.TemporaryDirectory() as tmp:
        mp3 = Path(tmp) / f"{day}.mp3"
        seconds = briefing_audio.make(script, mp3, b["voice"], Path(tmp), weather=briefing.weather(facts),
                                      tag=briefing.tag_line("passage", here))
        data = mp3.read_bytes()
    _upload(db, f"{token}/{day}.mp3", data, "audio/mpeg")
    _upload(db, f"{token}/{day}.txt", script.encode(), "text/plain")
    meta = _meta(db, token)
    meta[day] = {"bytes": len(data), "seconds": round(seconds), "summary": " ".join(script.split()[:40]) + " …",
                 "writer": writer, "plan_at": plan.get("created_at"), "made_at": datetime.now(timezone.utc).isoformat()}
    episodes = _episodes(db, url, token)
    old = [e["day"] for e in episodes[briefing.KEEP_EPISODES:]]
    if old:
        try:
            db.storage.from_(briefing.BUCKET).remove([f"{token}/{d}.{x}" for d in old for x in ("mp3", "txt")])
        except Exception:
            pass
        for d in old:
            meta.pop(d, None)
    _upload(db, f"{token}/episodes.json", json.dumps(meta).encode(), "application/json")
    episodes = [e for e in _episodes(db, url, token) if e["day"] not in old]
    feed = briefing.public_url(url, f"{token}/feed.xml")
    _upload(db, f"{token}/feed.xml", briefing.feed_xml(url, token, episodes).encode(), "application/rss+xml")
    state = {"made": day, "requested": None, "last_seconds": round(seconds), "writer": writer, "error": None}
    _save_state(db, user_id, settings, briefing_state=state)
    if b.get("email"):
        try:
            _email(db, user_id, here.strftime("%A %d %B"), briefing.public_url(url, f"{token}/{day}.mp3"), feed)
        except Exception as exc:
            print(f"Briefing email failed: {str(exc)[:120]}")
    print(f"Passage Plan spoken: {round(seconds)} s, plan by {writer}, {len(data) // 1024} KB")
    return True


def make_general(db, url: str, edition: str, eid: str, now: datetime) -> bool:
    """One edition of the Morning Outlook, shared by everyone."""
    import briefing_audio

    import freshness

    folder = briefing.GENERAL
    day = datetime.fromisoformat(eid[:10])
    facts = briefing.general_facts(db, now)
    # 🚦 the freshness gate: stale sentiment or Tides are refreshed and checked once more; late US closes are waited
    # for up to an hour after the edition's time (the next 15-minute run tries again); what still fails is published
    # anyway, with a note to the owner of what happened (Angus, 2 Dec 2026)
    notes = freshness.problems(db, facts, now)
    if notes:
        print("Freshness gate: " + "; ".join(notes))
        due_at, _ = briefing.edition_slot(edition, now)
        if freshness.missing_closes(facts, now) and now < due_at + timedelta(minutes=freshness.CLOSES_WAIT_MINUTES):
            print("Waiting for the US closes; the next run tries again.")
            return False
        if freshness.stale_inputs(db, now):
            freshness.gather(db, now, sentiment_hours=0)
            facts = briefing.general_facts(db, now)
        notes = freshness.problems(db, facts, now)
    script, writer = briefing.write_general(db, facts, edition, day)
    script = briefing.outlook_text(script)          # figures for readers (website, crew); the voice gets words
    weather = briefing.weather(facts, day.weekday() >= 5)
    with tempfile.TemporaryDirectory() as tmp:
        mp3 = Path(tmp) / f"{eid}.mp3"
        seconds = briefing_audio.make(briefing.for_voice(script), mp3, "bf_emma", Path(tmp), weather=weather,
                                      tag=briefing.tag_line("general", day))
        data = mp3.read_bytes()
    _upload(db, f"{folder}/{eid}.mp3", data, "audio/mpeg")
    _upload(db, f"{folder}/{eid}.txt", script.encode(), "text/plain")
    meta = _meta(db, folder)
    meta[eid] = {"bytes": len(data), "seconds": round(seconds), "summary": " ".join(script.split()[:40]) + " …",
                 "writer": writer, "edition": edition, "weather": weather,
                 "made_at": datetime.now(timezone.utc).isoformat(),
                 # the scores it told, so the daily video can check it tells the same (freshness gate)
                 "scores": {str(m.get("market") or m.get("name")): m.get("score_0_to_100") for m in facts.get("markets") or []},
                 "stale": notes}
    episodes = _episodes(db, url, folder)
    old = [e["day"] for e in episodes[briefing.KEEP_GENERAL:]]
    if old:
        try:
            db.storage.from_(briefing.BUCKET).remove([f"{folder}/{d}.{x}" for d in old for x in ("mp3", "txt")])
        except Exception:
            pass
        for d in old:
            meta.pop(d, None)
    _upload(db, f"{folder}/episodes.json", json.dumps(meta).encode(), "application/json")
    episodes = [e for e in _episodes(db, url, folder) if e["day"] not in old]
    _upload(db, f"{folder}/feed.xml", briefing.feed_xml(
        url, "general", episodes, title="MarketNavi Morning Outlook",
        about="The MarketNavi Morning Outlook: the main markets, the top coins, the Tide and the week's events, "
              "twice a day. A summary of the app's readings, not advice.", item="Morning Outlook").encode(),
        "application/rss+xml")
    print(f"Morning Outlook made: {edition}, {round(seconds)} s, script by {writer}, weather {weather}")
    if notes:
        name = briefing.EDITIONS[edition]["name"]
        freshness.tell(f"Morning Outlook ({name}) published with stale data",
                       [f"The {name} was published at its time, but the freshness check still found this after "
                        "refreshing once:", *[f"• {n}" for n in notes],
                        "Nothing to do unless it looks wrong: the next edition starts afresh."], tone="down")
    return True


def sample(out: str, kind: str = "general") -> int:
    """A sample from today's real readings, saved to no account: "general" (the Morning Outlook, the edition due
    next) or "passage" (a Passage Plan for a made-up member watching three coins, not saved)."""
    import ai_providers
    import briefing_audio
    import navigator
    import tides

    db, _url = _client()
    now = datetime.now(timezone.utc)
    voice = os.getenv("VOICE") or "bf_emma"
    if kind == "passage":
        watch = {"crypto": {"bitcoin": "Bitcoin", "ethereum": "Ethereum", "solana": "Solana"}, "stock": {"NVDA": "NVIDIA"}}
        provider = ai_providers.pick("briefing", ai_providers.app_choice(db, "briefing"))
        body, writer = navigator.write_plan(db, "00000000-0000-0000-0000-000000000000", watch, tides.latest(db),
                                            provider, save=False)
        Path(out).with_suffix(".plan.md").write_text(body)
        script = briefing.spoken_plan(body, now)
        facts = briefing.gather(db, "", {"settings": {}}, {"sections": ["markets", "tides"], "assets": []}, now)
    else:
        edition = "west" if 3 <= now.hour < 15 else "east"
        facts = briefing.general_facts(db, now)
        script, writer = briefing.write_general(db, facts, edition, briefing.local_now(
            briefing.EDITIONS[edition]["zone"], now + timedelta(hours=6)))
        Path(out).with_suffix(".facts.json").write_text(json.dumps(facts, default=str, indent=1))
    if kind != "passage":
        script = briefing.outlook_text(script)
    Path(out).with_suffix(".txt").write_text(script)
    seconds = briefing_audio.make(briefing.for_voice(script) if kind != "passage" else script, Path(out), voice, weather=briefing.weather(facts),
                                  tag=briefing.tag_line(kind, now))
    print(f"Sample made ({kind}): {round(seconds)} s, script by {writer}, weather {briefing.weather(facts)}")
    return 0


def diagnose_admins(now: datetime | None = None) -> None:
    """Why an admin's Passage Plan is or isn't being made: dates, counts and yes/no only (no member content)."""
    import navigator

    db, _url = _client()
    now = now or datetime.now(timezone.utc)
    active = recently_active(db, now)
    ids = [r["user_id"] for r in (db.table("profiles").select("user_id").eq("role", "admin").execute().data or [])]
    # and the accounts made in the last three days (a new beta member's first morning), labelled "New"
    try:
        since = (now - timedelta(days=3)).isoformat()[:19]
        new = [str(u.id) for u in (db.auth.admin.list_users(page=1, per_page=1000) or [])
               if str(getattr(u, "created_at", "") or "")[:19].replace(" ", "T") >= since and str(u.id) not in ids]
    except Exception:
        new = []
    for n, user_id in enumerate(ids + new, 1):
        if n > len(ids):
            print(f"Admin {n} is a new account (made in the last 3 days), not an admin")
        settings = (next((p for p in _prefs(db) if p["user_id"] == user_id), {}) or {}).get("settings") or {}
        b = briefing.settings_of(settings)
        state = settings.get("briefing_state") if isinstance(settings.get("briefing_state"), dict) else {}
        meta = _meta(db, b["token"]) if b.get("token") else {}
        plans = navigator.recent_plans(db, user_id, limit=6)
        print(f"Admin {n}: on={b['on']} hour={b['hour']} zone={b['zone']} "
              f"due_now={briefing.due(settings, now)} plan={briefing.plan_of(db, user_id)} "
              f"allowed={briefing.personal_allowed(briefing.plan_of(db, user_id))} "
              f"active={None if active is None else user_id in active} token={bool(b.get('token'))} "
              f"state_made={state.get('made')} state_error={bool(state.get('error'))} "
              f"audio_days={sorted(meta)[-4:]} logbook_days={[str(p.get('day') or p.get('created_at'))[:10] for p in plans]}")
        if state.get("error"):
            print(f"Admin {n} last error: {str(state['error'])[:160]}")
        if n <= len(ids):
            _journal_counts(db, user_id, b["zone"], n)


def _journal_counts(db, user_id: str, zone: str, n: int) -> None:
    """The Journal's trade counts by month (counts only): own trades opened and closed, copied, rewards, and the days
    with an own trade opened or closed, as the Journal's Overview counts trading days."""
    import journal_waypoints
    from collections import Counter

    def day(v):
        return briefing.local_now(zone, datetime.fromisoformat(str(v).replace("Z", "+00:00"))).date().isoformat() if v else None

    trips, page = [], 0
    while True:
        got = db.table("trade_round_trips").select("opened_at,closed_at,copied,reward").eq("user_id", user_id) \
            .range(page * 1000, page * 1000 + 999).execute().data or []
        trips += got
        if len(got) < 1000:
            break
        page += 1
    opens = db.table("trade_open_positions").select("opened_at,copied,asset_class,leverage,direction,invested_usd,symbol") \
        .eq("user_id", user_id).limit(5000).execute().data or []
    c = Counter()
    days = {}
    for t in trips:
        for col, kind in (("opened_at", "opened"), ("closed_at", "closed")):
            d = day(t.get(col))
            if not d:
                continue
            tag = "copied" if t.get("copied") else "reward" if t.get("reward") else "own"
            c[(d[:7], f"trips_{kind}_{tag}")] += 1
            if tag == "own":
                days.setdefault(d[:7], set()).add(d)
    for p in opens:
        d = day(p.get("opened_at"))
        if not d:
            continue
        tag = "copied" if p.get("copied") else "reward" if journal_waypoints.reward_position(p) else "own"
        c[(d[:7], f"open_{tag}")] += 1
        if tag == "own":
            days.setdefault(d[:7], set()).add(d)
    print(f"Admin {n} journal: {len(trips)} round trips, {len(opens)} open positions in all")
    for m in sorted({k[0] for k in c})[-4:]:
        parts = ", ".join(f"{k}={v}" for (mm, k), v in sorted(c.items()) if mm == m)
        print(f"Admin {n} journal {m}: {parts}; days with an own trade={len(days.get(m, ()))}")


def main() -> int:
    if "--diagnose-me" in sys.argv:
        diagnose_admins()
        return 0
    if "--sample-me" in sys.argv:                     # the new Passage Plan, emailed to each admin
        sample_for_admins()
        return 0
    if "--sample" in sys.argv:
        i = sys.argv.index("--sample")
        return sample(sys.argv[i + 1], sys.argv[i + 2] if len(sys.argv) > i + 2 else "general")
    db, url = _client()
    now = datetime.now(timezone.utc)
    if "--remake" in sys.argv:                        # one edition again, in place of the one in the app (a fault in it)
        edition = sys.argv[sys.argv.index("--remake") + 1]
        _at, eid = briefing.edition_slot(edition, now)
        return 0 if make_general(db, url, edition, eid, now) else 1
    rows = due_rows(db, now)
    editions = general_due(db, now)
    if "--check" in sys.argv:
        print(len(rows) + len(editions))
        out = os.getenv("GITHUB_OUTPUT")
        if out:
            with open(out, "a") as fh:
                fh.write(f"due={len(rows) + len(editions)}\n")
        return 0
    if editions or rows:
        # 🚦 step 1 of the pipeline (freshness.py): the Tides after the last close, and for an Outlook edition the
        # Market sentiment rewritten unless under an hour old (the daily video, made next, reuses it)
        import freshness

        freshness.gather(db, now, sentiment_hours=1.0 if editions else 1e9)
    for edition, eid in editions:
        try:
            make_general(db, url, edition, eid, now)
        except Exception as exc:
            print(f"The Morning Outlook failed ({edition}): {type(exc).__name__}: {str(exc)[:200]}")
    made = 0
    for row in rows:
        try:
            made += make_one(db, url, row, now)
        except Exception as exc:
            print(f"A briefing failed: {type(exc).__name__}: {str(exc)[:200]}")
            try:
                _save_state(db, row["user_id"], row.get("settings") or {}, briefing_state={"requested": None,
                            "error": f"{type(exc).__name__}: {str(exc)[:160]}", "error_at": now.isoformat()})
            except Exception:
                pass
    print(f"Passage Plans spoken: {made} of {len(rows)} due")
    return 0


if __name__ == "__main__":
    sys.exit(main())
