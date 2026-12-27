"""
Prism scheduled scans (docs/design/lattice_prism.md §5.2, build stage 3).

A scan is a Set (pinned copy of one version, with a decision) run on its owner's Watchlist on a schedule. It runs
inside the existing background worker (run_alerts.py, every 5 minutes), after all existing alert and digest work,
using only the time left (at most BUDGET_SECONDS). Nothing new runs all the time.

Each run:
1. is due when a cutoff T has passed: a candle close (4H, 1D, 1W; plus SETTLE so providers have the closed candle)
   or a set time in the owner's time zone. Crypto and shares are separate runs, because their candles close at
   different times; shares close at 16:00 New York on weekdays, as the library's share calendar does;
2. is claimed once per (scan, market, cutoff) by a unique database row, so a retry or a second worker cannot repeat
   it or its notifications;
3. evaluates every asset at T through the point-in-time reconstruction, and stores the run record (results, input
   hashes, code identity). The stored record is what the scan said; a later reconstruction may differ if a provider
   revises data;
4. updates the latch per (scan, asset): the first Yes ever seen alerts once; only a confirmed No releases it; Unknown
   and failed runs neither open nor release it;
5. notifies as the scan says (stage 7): instantly (app and email), in the daily digest, in the app only, or not at all;
   when an asset turns Yes, and optionally when it turns No or when the scan can't run. Snoozed assets and the first
   run after resuming a paused scan update the latches without alerting.

Each scan scans its own assets: groups that follow the Watchlist (whole, crypto, shares) and fixed assets. A
"manual" scan has no schedule and runs only with the Play button.

A failure is recorded for that scan only. Missed cutoffs are not back-filled: a late worker runs the latest one.
"""

from __future__ import annotations

import i18n
from i18n import t

import time
import price_basis
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

import cf_markets
import prism
import signal_groups as sg

ALERT_TYPE = "prism"
TIMEFRAMES = ("4H", "1D", "1W")
MARKETS = ("crypto", "equity", "commodity", "forex")    # Commodities and Forex: 9 Dec 2026 (cf_markets)
SETTLE = timedelta(minutes=10)          # a candle that just closed may take a few minutes to reach the provider
BUDGET_SECONDS = 240
MAX_ACTIVE_SCANS = 5
MAX_TIMES = 4
KEEP_DAYS = 90
STALE_CLAIM = timedelta(minutes=30)
NEW_YORK = ZoneInfo("America/New_York")
SHARE_CLOSE = (16, 0)                  # chart_data._US_CLOSE: the library's share calendar
DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
TF_ORDER = {"15m": 0, "30m": 0.5, "1h": 1, "4h": 2, "4H": 2, "12h": 2.5, "1D": 3, "1d": 3, "1W": 4, "1w": 4}
TF_WORDS = {"4H": "4-hour", "1D": "daily", "1W": "weekly"}


# ----------------------------------------------------------------------------------------------- schedules

def _ts(x) -> pd.Timestamp:
    t = pd.Timestamp(x)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def validate_schedule(schedule) -> list[str]:
    if not isinstance(schedule, dict):
        return ["the schedule must be an object"]
    kind = schedule.get("kind")
    if kind == "manual":
        return []
    if kind == "close":
        return [] if schedule.get("timeframe") in TIMEFRAMES else [f"timeframe must be one of {TIMEFRAMES}"]
    if kind != "times":
        return ["schedule kind must be close or times"]
    errors = []
    times = schedule.get("times")
    if not isinstance(times, list) or not 1 <= len(times) <= MAX_TIMES:
        errors.append(f"choose 1 to {MAX_TIMES} times a day")
    else:
        for t in times:
            try:
                h, m = (int(p) for p in str(t).split(":"))
                assert 0 <= h < 24 and 0 <= m < 60
            except (ValueError, AssertionError):
                errors.append(f"{t!r} is not a time like 08:00")
    try:
        ZoneInfo(str(schedule.get("tz") or ""))
    except Exception:
        errors.append("choose a valid time zone")
    days = schedule.get("days", "all")
    if days not in ("all", "weekdays") and not (isinstance(days, list) and days and all(d in range(7) for d in days)):
        errors.append("days must be all, weekdays or a list of weekday numbers (Monday = 0)")
    return errors


def _close_cutoff(timeframe: str, market: str, now: pd.Timestamp) -> pd.Timestamp:
    ready = now - SETTLE
    if market in cf_markets.MARKETS:        # round the clock on weekdays (funnel_runner.cf_close)
        from funnel_runner import cf_close

        return cf_close({"4H": "4h"}.get(timeframe, timeframe), ready, market)
    if market == "crypto":
        if timeframe == "4H":
            return ready.floor("4h")
        day = ready.floor("1D")
        return day if timeframe == "1D" else day - pd.Timedelta(days=day.weekday())
    # Shares: one close a day at 16:00 New York on weekdays; a 4-hour scan checks shares at that daily close.
    # (Exchange holidays are not modelled: on a holiday the last closed candle is the previous session's.)
    wanted = (lambda d: d == 4) if timeframe == "1W" else (lambda d: d < 5)
    day = ready.tz_convert(NEW_YORK).date()
    while not wanted(day.weekday()) or _ny_close(day) > ready:
        day -= timedelta(days=1)
    return _ny_close(day)


def _ny_close(day) -> pd.Timestamp:
    local = datetime(day.year, day.month, day.day, SHARE_CLOSE[0], SHARE_CLOSE[1], tzinfo=NEW_YORK)
    return pd.Timestamp(local).tz_convert("UTC")


def _times_cutoff(schedule: dict, now: pd.Timestamp) -> pd.Timestamp:
    zone = ZoneInfo(schedule["tz"])
    local_now = now.tz_convert(zone)
    days = schedule.get("days", "all")
    allowed = set(range(7)) if days == "all" else set(range(5)) if days == "weekdays" else set(days)
    slots = sorted(tuple(int(p) for p in str(t).split(":")) for t in schedule["times"])
    for back in range(0, 8):
        day = (local_now - pd.Timedelta(days=back)).date()
        if day.weekday() not in allowed:
            continue
        for h, m in reversed(slots):
            moment = pd.Timestamp(datetime(day.year, day.month, day.day, h, m, tzinfo=zone)).tz_convert("UTC")
            if moment <= now:
                return moment
    raise ValueError("no scheduled time in the last week")


def latest_cutoff(schedule: dict, market: str, now) -> pd.Timestamp:
    """The most recent cutoff T that is due by `now`."""
    now = _ts(now)
    if schedule["kind"] == "close":
        return _close_cutoff(schedule["timeframe"], market, now)
    return _times_cutoff(schedule, now)


def describe_schedule(schedule: dict) -> str:
    if schedule.get("kind") == "manual":
        return "only when you press Play"
    if schedule.get("kind") == "close":
        return f"every {TF_WORDS.get(schedule.get('timeframe'), '?')} close"
    days = schedule.get("days", "all")
    when = "every day" if days == "all" else "weekdays" if days == "weekdays" else \
        ", ".join(DAY_NAMES[d] for d in sorted(days))
    return f"at {', '.join(schedule.get('times') or [])} ({schedule.get('tz')}), {when}"


def _member_timeframes(doc: dict) -> list[str]:
    out = []
    for g in doc.get("groups") or []:
        out += [m["ref"]["timeframe"] for m in (g.get("snapshot") or {}).get("members") or []]
    out += [i["ref"]["timeframe"] for i in doc.get("standalone") or []]
    return [t for t in out if t in TF_ORDER]


def schedule_warning(schedule: dict, doc: dict) -> str | None:
    """A warning, never a block, when the scan runs more often than any of its members can change."""
    tfs = _member_timeframes(doc)
    if not tfs or schedule.get("kind") != "close":
        return None
    fastest = min(tfs, key=TF_ORDER.get)
    if TF_ORDER[schedule["timeframe"]] < TF_ORDER[fastest]:
        return (t('This Set reads {tf_words_get_fastest_upp} candles at the fastest, so running every {tf_words_schedule_timefr} close gives the same answer until the next {tf_words_get_fastest_upp} close.', tf_words_get_fastest_upp=TF_WORDS.get(fastest.upper(), fastest), tf_words_schedule_timefr=TF_WORDS[schedule['timeframe']]))
    return None


# ----------------------------------------------------------------------------------------------- latches

def plan_alerts(answers: dict, latched: set, mode: str) -> tuple[list, list, list]:
    """(open, release, notify) asset keys. answers: asset key -> "yes" | "no" | "unknown" | "failed"."""
    opens, releases, notify = [], [], []
    for key, answer in answers.items():
        if answer == "yes":
            if key not in latched:
                opens.append(key)
                notify.append(key)
            elif mode == "every":
                notify.append(key)
        elif answer == "no" and key in latched:
            releases.append(key)
    return opens, releases, notify


def message(scan_name: str, row: dict, ended: bool = False) -> str:
    if ended:
        return (t("Radar: “{name}” no longer says Yes.", name=scan_name) + f" {row['reason']}")[:500]
    return (t("Radar: “{name}” says Yes.", name=scan_name) + f" {row['reason']}")[:500]


CHANNELS = ("instant", "digest", "app", "off", "settings")
# "settings" (10 Dec 2026): the scan's bell is on, and its alerts arrive as the account's Settings › Alerts & email
# says for funnels and Radar scans (canvas_alert_channel: instant, digest or app; instant unless changed)
SETTINGS_CHANNELS = ("instant", "digest", "app")
UNKNOWN_SHARE = 0.5                     # "can't run" also covers a run where at least half the answers are Unknown


def alert_settings(scan: dict) -> dict:
    """The scan's alert settings. Scans saved before stage 7 ({in_app, email}) keep their old behaviour: email only
    when the account has instant alerts on ("account")."""
    notify = scan.get("notify") or {}
    if "channel" not in notify:
        return {"channel": "account", "email": notify.get("email", True), "on_yes": True, "on_no": False,
                "on_fail": False}
    channel = notify.get("channel") if notify.get("channel") in CHANNELS else "instant"
    return {"channel": channel, "on_yes": notify.get("on_yes", True) is not False, "on_no": bool(notify.get("on_no")),
            "on_fail": bool(notify.get("on_fail"))}


def snoozed(scan: dict, now) -> set:
    """Asset keys whose alerts are snoozed on this scan at `now`."""
    out = set()
    for key, until in (scan.get("snoozes") or {}).items():
        try:
            if _ts(until) > _ts(now):
                out.add(key)
        except (ValueError, TypeError):
            continue
    return out


# ----------------------------------------------------------------------------------------------- storage

# Every column but the two Set bodies (set_body, rearm), which are tens of KB per scan: the worker reads the scans
# every 5 minutes to see what is due, and fetches a scan's bodies only when it runs (17 Nov 2026: data out).
SCAN_LIGHT = ("id, owner_id, name, set_source, set_version, schedule, alert_mode, notify, paused, last_run_at, "
              "latches_reset_at, created_at, updated_at, assets, builtin, quiet_next, snoozes")
CLAIM_MEMORY = timedelta(days=8)        # the longest gap between closes a schedule can have, with room


class SupabaseStore:
    """Database access for the worker (service role). Every table is defined in sql/2026-11-06_prism_scans.sql."""

    def __init__(self, supabase):
        self.db = supabase
        self._claimed: set | None = None

    def active_scans(self) -> list[dict]:
        try:
            return (self.db.table("prism_scans").select(SCAN_LIGHT).eq("paused", False).execute().data or [])
        except Exception:                 # an older table without one of these columns: every column, as before
            return (self.db.table("prism_scans").select("*").eq("paused", False).execute().data or [])

    def bodies(self, scan_id) -> dict:
        """The Set bodies of one scan, read when it runs."""
        rows = self.db.table("prism_scans").select("set_body, rearm").eq("id", scan_id).limit(1).execute().data or []
        return rows[0] if rows else {}

    def _already_claimed(self, scan_id, market, cutoff) -> bool:
        """One read per worker run of the recent claims, so a run already made isn't asked for again every 5 minutes
        (each refused claim was a request and a log line)."""
        if self._claimed is None:
            since = (datetime.now(timezone.utc) - CLAIM_MEMORY).isoformat()
            try:
                rows = (self.db.table("prism_scan_runs").select("scan_id, market, cutoff").gte("cutoff", since)
                        .execute().data or [])
                self._claimed = {(str(r["scan_id"]), str(r["market"]), _ts(r["cutoff"])) for r in rows}
            except Exception:
                self._claimed = set()
        return (str(scan_id), str(market), _ts(cutoff)) in self._claimed

    def claim(self, scan_id, market, cutoff, started) -> int | None:
        if self._already_claimed(scan_id, market, cutoff):
            return None
        self._claimed.add((str(scan_id), str(market), _ts(cutoff)))
        try:
            rows = (self.db.table("prism_scan_runs")
                    .insert({"scan_id": scan_id, "market": market, "cutoff": cutoff.isoformat(),
                             "started_at": started.isoformat(), "status": "running"}).execute().data or [])
        except Exception as exc:          # unique (scan_id, market, cutoff): already claimed
            if "duplicate" in str(exc).lower() or "23505" in str(exc):
                return None
            raise
        return rows[0]["id"] if rows else None

    def finish(self, run_id, fields: dict) -> None:
        self.db.table("prism_scan_runs").update(fields).eq("id", run_id).execute()

    def latches(self, scan_id) -> set:
        rows = self.db.table("prism_scan_latches").select("asset_key").eq("scan_id", scan_id).execute().data or []
        return {r["asset_key"] for r in rows}

    def open_latches(self, scan_id, keys, cutoff) -> None:
        if keys:
            self.db.table("prism_scan_latches").upsert(
                [{"scan_id": scan_id, "asset_key": k, "opened_at": cutoff.isoformat()} for k in keys]).execute()

    def release_latches(self, scan_id, keys) -> None:
        for k in keys:
            self.db.table("prism_scan_latches").delete().eq("scan_id", scan_id).eq("asset_key", k).execute()

    def notify(self, rows: list[dict]) -> list[dict]:
        return (self.db.table("user_notifications").insert(rows).execute().data or []) if rows else []

    def mark_emailed(self, note_id, when) -> None:
        self.db.table("user_notifications").update({"emailed_at": when.isoformat()}).eq("id", note_id).execute()

    def touch(self, scan_id, when) -> None:
        self.db.table("prism_scans").update({"last_run_at": when.isoformat()}).eq("id", scan_id).execute()

    def never_ran(self, scan_id, after=None) -> bool:
        """No finished run before this one (the run being made now is still "running"); after: none since then."""
        try:
            asked = self.db.table("prism_scan_runs").select("id").eq("scan_id", scan_id).eq("status", "ok")
            got = (asked.gte("finished_at", after.isoformat()) if after else asked).limit(1).execute().data or []
            return not got
        except Exception:
            return False

    def clear_quiet(self, scan_id) -> None:
        self.db.table("prism_scans").update({"quiet_next": False}).eq("id", scan_id).execute()

    def mark_digested(self, note_ids, when) -> None:
        if note_ids:
            self.db.table("user_notifications").update({"digested_at": when.isoformat()}).in_("id", note_ids).execute()

    def expire_and_prune(self, now) -> None:
        (self.db.table("prism_scan_runs").update({"status": "failed", "error": "stopped before finishing"})
         .eq("status", "running").lt("started_at", (now - STALE_CLAIM).isoformat()).execute())
        self.db.table("prism_scan_runs").delete().lt("cutoff", (now - timedelta(days=KEEP_DAYS)).isoformat()).execute()


# ----------------------------------------------------------------------------------------------- worker

def _assets(watchlist: tuple[dict, dict], market: str) -> list[tuple[str, str, str]]:
    """(kind, id, name) of one market's watchlist assets. Commodities and Forex live in the stock watchlist and are
    read as equities (kind "equity": Yahoo tickers), named by their own list (cf_markets)."""
    crypto, stocks = watchlist
    if market == "crypto":
        return [("crypto", str(k), str(v)) for k, v in crypto.items()]
    return [("equity", str(k).upper(), _name(k, v)) for k, v in stocks.items() if cf_markets.market_of(k) == market]


def _name(ticker, name) -> str:
    t = str(ticker).upper()
    if cf_markets.market_of(t) != "equity":
        return cf_markets.display_name(t)
    return f"{name} ({t})" if name else t


def scan_assets(scan: dict, watchlist: tuple[dict, dict], market: str) -> list[tuple[str, str, str]]:
    """The scan's assets in one market: Watchlist groups as the Watchlist is now, plus fixed assets."""
    crypto, stocks = watchlist
    out: dict[str, tuple[str, str, str]] = {}
    for item in scan.get("assets") or [{"group": "watchlist"}]:
        group, kind, aid = item.get("group"), item.get("kind"), str(item.get("id") or "")
        if market == "crypto" and group in ("watchlist", "crypto"):
            out.update({f"crypto:{a[1]}": a for a in _assets(watchlist, "crypto")})
        elif market == "equity" and group in ("watchlist", "shares"):
            out.update({f"equity:{a[1]}": a for a in _assets(watchlist, "equity")})
        elif market in cf_markets.MARKETS and group in ("watchlist", market):
            out.update({f"equity:{a[1]}": a for a in _assets(watchlist, market)})
        elif market == "crypto" and kind == "crypto" and aid:
            out.setdefault(f"crypto:{aid}", ("crypto", aid, str(crypto.get(aid) or aid.replace("-", " ").title())))
        elif market != "crypto" and kind == "equity" and aid and cf_markets.market_of(aid) == market:
            t = aid.upper()
            out.setdefault(f"equity:{t}", ("equity", t, _name(t, stocks.get(t) or stocks.get(aid))))
    return list(out.values())


def due_items(scans: list[dict], watchlists: dict, now) -> list[tuple]:
    """(cutoff, scan, market, assets) for every scheduled scan and market with assets, oldest cutoff first."""
    items = []
    for scan in scans:
        if validate_schedule(scan.get("schedule")) or (scan.get("schedule") or {}).get("kind") == "manual":
            continue
        if scan.get("builtin"):            # the built-in alerts run on stored bars (builtin_alerts.py)
            continue
        for market in MARKETS:
            assets = scan_assets(scan, watchlists.get(scan["owner_id"], ({}, {})), market)
            if not assets:
                continue
            try:
                cutoff = latest_cutoff(scan["schedule"], market, now)
            except ValueError:
                continue
            items.append((cutoff, scan, market, assets))
    return sorted(items, key=lambda i: (i[0], str(i[1].get("last_run_at") or ""), str(i[1]["id"])))


def default_evaluate(supabase):
    """Point-in-time evaluation at T for one scan and market (one replay step for every asset)."""
    def evaluate(doc, assets, cutoff, chart=None, direction="long"):
        from signal_library.replay_display import display_run

        run = display_run(supabase, max_steps=prism.steps_needed(doc), shortcut=True)
        rows = prism.run_now(doc, assets, live_context=None, replay=(run, cutoff), chart=chart, direction=direction)
        return rows, run.record()
    return evaluate


def run_settings(scan: dict) -> tuple[str | None, str]:
    """(chart, direction) a scan runs with (19 Dec 2026, settings model). Saved with the scan in its source, so no
    database change: {"run": {"chart", "direction"}}. A Set with settings runs Both by default; an older Set as written."""
    from signal_groups import settings as st
    run = (scan.get("set_source") or scan.get("source") or {}).get("run") or {}
    doc = scan.get("set_body") or scan.get("set") or {}
    if not st.has_settings(doc, "set"):
        return None, "long"
    default = "long" if st.direction_mode(doc) == "none" else "both"
    if default == "both":
        try:
            st.settle_set(doc, run.get("chart") if run.get("chart") in st.charts_of(doc)[1] else None, "short", "crypto")
        except st.SettleError as e:
            if "benchmark" not in str(e):
                default = "long"                     # a Set whose short side can't be written runs long (19 Dec QA)
    direction = run.get("direction") if run.get("direction") in ("long", "short", "both") else default
    return run.get("chart"), direction


SHORT_KEY = "|short"


def st_charts_default(doc: dict) -> str | None:
    from signal_groups import settings as st
    return st.charts_of(doc or {})[0]          # a latch for the short side of an asset (direction Both or Short)


def latch_key(kind: str, asset_id: str, chart: str | None = None, short: bool = False) -> str:
    """An asset's latch: per chart (a scan moved from 1D to 4h starts afresh) and per side (code review, 19 Dec 2026).
    The default chart keeps the plain key, so scans saved before carry on as they were."""
    return f"{kind}:{asset_id}" + (f"|{chart}" if chart else "") + (SHORT_KEY if short else "")


def asset_of_latch(key: str) -> tuple[str, str]:
    kind, rest = key.split(":", 1)
    return kind, rest.split("|", 1)[0]


def answers_by_side(rows: list[dict], direction: str, chart: str | None = None) -> dict[str, dict]:
    """asset key (and asset key + "|short") -> the row whose answer an alert follows. Both: each side latches on its
    own, so a long Yes and a later short Yes are two alerts. A filter (one answer both ways) uses the plain key."""
    out = {}
    for r in rows:
        key = latch_key(r["kind"], r["id"], chart)
        if direction == "both" and "long" in r:
            out[key] = {**r["long"], "kind": r["kind"], "id": r["id"], "asset": f"{r['asset']} ▲"}
            out[key + SHORT_KEY] = {**r["short"], "kind": r["kind"], "id": r["id"], "asset": f"{r['asset']} ▼"}
        elif direction == "short":
            out[key + SHORT_KEY] = {**r, "asset": f"{r['asset']} ▼"}
        else:
            out[key] = r
    return out


def run_due_scans(store, *, watchlists: dict, prefs: dict, evaluate, now=None, budget_seconds=BUDGET_SECONDS,
                  send_email=None, email_of=None, log=print, clock=time.monotonic, languages=None) -> dict:
    """Run every due scan that fits in the budget. watchlists: owner -> (crypto {id: name}, stocks {ticker: name});
    prefs: owner -> alert preferences row; evaluate(doc, assets, cutoff) -> (rows, record)."""
    now = _ts(now or datetime.now(timezone.utc))
    started = clock()
    summary = {"ran": 0, "skipped_claimed": 0, "failed": 0, "waiting": 0, "notified": 0}
    try:
        store.expire_and_prune(now)
    except Exception as exc:
        log(f"Radar: housekeeping skipped: {str(exc)[:160]}")
    items = due_items(store.active_scans(), watchlists, now)
    for n, (cutoff, scan, market, assets) in enumerate(items):
        if clock() - started > budget_seconds:
            summary["waiting"] = len(items) - n
            log(f"Radar: {summary['waiting']} scan runs wait for the next pass (time budget used).")
            break
        i18n.set_language((languages or {}).get(scan["owner_id"]))     # its alerts in the owner's language
        run_id = store.claim(scan["id"], market, cutoff, now)
        if run_id is None:
            summary["skipped_claimed"] += 1
            continue
        due_at = cutoff + (SETTLE if scan["schedule"]["kind"] == "close" else timedelta(0))
        late = max(0, int((now - due_at).total_seconds()))
        try:
            if "set_body" not in scan and hasattr(store, "bodies"):
                scan.update(store.bodies(scan["id"]))          # read only now that it runs
            chart, direction = run_settings(scan)
            extra = {} if (chart is None and direction == "long") else {"chart": chart, "direction": direction}
            rows, record = evaluate(scan["set_body"], assets, cutoff, **extra)
            default_chart = st_charts_default(scan["set_body"])
            key_chart = chart if chart and chart != default_chart else None
            by_key = answers_by_side(rows, direction, key_chart)
            answers = {k: r["answer"] for k, r in by_key.items()}
            latched = store.latches(scan["id"])
            stale = [k for k in latched if k not in answers]      # made under other run settings: released quietly
            latched = [k for k in latched if k in answers]
            opens, releases, notify = plan_alerts(answers, latched, scan.get("alert_mode") or "change")
            if scan.get("rearm"):          # re-arm only when the re-arm Set says Yes, not on any No; each side alone
                releases = []
                for short in (False, True):
                    keys = [k for k in latched if k.endswith(SHORT_KEY) == short]
                    if not keys:
                        continue
                    held = {asset_of_latch(k) for k in keys}
                    side = {} if (chart is None and not short) else {"chart": chart, "direction": "short" if short else "long"}
                    try:
                        again, _ = evaluate(scan["rearm"], [a for a in assets if (a[0], a[1]) in held], cutoff, **side)
                    except Exception as exc:          # a re-arm Set without a short side keeps its latches
                        log(f"Radar: re-arm skipped for one side: {str(exc)[:120]}")
                        continue
                    releases += [latch_key(r["kind"], r["id"], key_chart, short) for r in again
                                 if r["answer"] == "yes"]
            store.open_latches(scan["id"], opens, cutoff)
            store.release_latches(scan["id"], releases + stale)
            settings = alert_settings(scan)
            # a new scan's first run records its answers quietly unless Settings › Alerts & email says to alert
            # (10 Dec 2026); built-in scans set quiet_next themselves
            first = (not scan.get("builtin") and getattr(store, "never_ran", lambda _i: False)(scan["id"])
                     and not (prefs.get(scan["owner_id"]) or {}).get("canvas_first_alerts"))
            # and so does the first one on currencies' or commodities' corrected prices (price_basis.py): the prices changed, not the market
            switch = price_basis.latest_switch(a[1] for a in assets)
            if not scan.get("builtin") and not first and hasattr(store, "never_ran") and switch:
                first = store.never_ran(scan["id"], switch)
            quiet = bool(scan.get("quiet_next")) or settings["channel"] == "off" or first
            muted = snoozed(scan, now)
            notes = []
            if not quiet:
                if settings["on_yes"]:
                    notes += [_note(scan, by_key[k], False) for k in notify if k not in muted]
                if settings["on_no"]:
                    notes += [_note(scan, by_key[k], True) for k in releases if k not in muted and k in by_key]
                unknown = sum(r["answer"] == "unknown" for r in by_key.values())
                if settings["on_fail"] and by_key and unknown / len(by_key) >= UNKNOWN_SHARE:
                    notes.append(_fail_note(scan, f"{unknown} of {len(by_key)} answers were Unknown (missing data)."))
            inserted = store.notify(notes)
            summary["notified"] += len(inserted)
            _deliver(store, scan, settings, inserted, prefs.get(scan["owner_id"]) or {}, send_email, email_of, now,
                     log)
            if scan.get("quiet_next"):
                store.clear_quiet(scan["id"])
            store.finish(run_id, {
                "status": "ok", "finished_at": datetime.now(timezone.utc).isoformat(), "late_seconds": late,
                "results": [{**{k: r[k] for k in ("kind", "id", "asset", "answer", "how_sure", "reason", "available",
                                                  "armed") if k in r},
                             **({"long": r["long"]["answer"], "short": r["short"]["answer"]} if "long" in r else {})}
                            for r in rows],
                "run_settings": {"chart": chart, "direction": direction},
                "opened": opens, "released": releases, "record": record, "set_version": scan.get("set_version")})
            store.touch(scan["id"], now)
            summary["ran"] += 1
        except Exception as exc:          # this scan only; never counted as an answer
            summary["failed"] += 1
            log(f"Radar: scan {scan['id']} ({market}) failed: {str(exc)[:200]}")
            try:
                store.finish(run_id, {"status": "failed", "error": str(exc)[:500], "late_seconds": late,
                                      "finished_at": datetime.now(timezone.utc).isoformat()})
                settings = alert_settings(scan)
                if settings["on_fail"] and settings["channel"] != "off":
                    inserted = store.notify([_fail_note(scan, t('The run failed: {str_exc_160}', str_exc_160=str(exc)[:160]))])
                    _deliver(store, scan, settings, inserted, prefs.get(scan["owner_id"]) or {}, send_email,
                             email_of, now, log)
            except Exception:
                pass
    i18n.set_language(None)
    return summary


def _note(scan: dict, row: dict, ended: bool) -> dict:
    name = scan["name"]
    if str(row.get("asset", "")).endswith(" ▼"):       # the short side: named as it reads (QA, 19 Dec 2026)
        short = (scan.get("set_body") or {}).get("short_name")
        name = f"{name} ▼ ({short})" if short and short != name else f"{name} ▼"
    return {"user_id": scan["owner_id"], "asset_symbol": row["id"], "asset_name": row["asset"],
            "alert_type": ALERT_TYPE, "message": message(name, row, ended)}


def _fail_note(scan: dict, why: str) -> dict:
    return {"user_id": scan["owner_id"], "asset_symbol": None, "asset_name": scan["name"], "alert_type": ALERT_TYPE,
            "message": (t("Radar: “{name}” could not run properly.", name=scan["name"]) + f" {why}")[:500]}


def _deliver(store, scan, settings, notes, pref, send_email, email_of, now, log) -> None:
    """instant: email now, keep out of the digest; digest: leave for the daily digest; app: keep out of the digest.
    Scans saved before stage 7 follow the account's instant setting, as before."""
    if not notes:
        return
    channel = settings["channel"]
    if channel == "settings":
        channel = pref.get("canvas_alert_channel") if pref.get("canvas_alert_channel") in SETTINGS_CHANNELS else "instant"
    if channel == "account":
        _instant_emails(store, scan, notes, pref, send_email, email_of, now, log)
        return
    if channel == "instant":
        _instant_emails(store, {**scan, "notify": {"email": True}}, notes, {"instant_email": True}, send_email,
                        email_of, now, log)
    if channel in ("instant", "app"):
        try:
            store.mark_digested([n["id"] for n in notes if n.get("id") is not None], now)
        except Exception as exc:
            log(f"Radar: could not keep notes out of the digest: {str(exc)[:120]}")


def _instant_emails(store, scan, notes, pref, send_email, email_of, now, log) -> None:
    if not notes or not send_email or not email_of or not (scan.get("notify") or {}).get("email", True):
        return
    if not pref.get("instant_email"):
        return                            # the daily digest picks them up
    to = email_of(scan["owner_id"])
    if not to:
        return
    for note in notes:
        try:
            if send_email(to, note["asset_name"], note["message"]):
                store.mark_emailed(note["id"], now)
        except Exception as exc:
            log(f"Radar: email for {note.get('asset_name')} failed: {str(exc)[:120]}")


def run_from_worker(supabase, user_prefs: list[dict], alert_rows: dict, send_email, email_of, log=print) -> dict:
    """Entry point for run_alerts.py, called after the existing alert and digest work."""
    watchlists, languages = {}, {}
    for p in user_prefs:
        languages[p["user_id"]] = i18n.account_language(p.get("settings") if isinstance(p.get("settings"), dict) else {})
        crypto = p.get("crypto_watchlist") if isinstance(p.get("crypto_watchlist"), dict) else {}
        stocks = p.get("stock_watchlist") if isinstance(p.get("stock_watchlist"), dict) else {}
        watchlists[p["user_id"]] = (crypto, stocks)
    store = SupabaseStore(supabase)
    alert_rows = dict(alert_rows or {})
    for p in user_prefs:                 # Settings › Alerts & email: how a scan with its bell on sends its alerts
        st = p.get("settings") if isinstance(p.get("settings"), dict) else {}
        if st.get("canvas_alert_channel") or st.get("canvas_first_alerts"):
            alert_rows[p["user_id"]] = {**(alert_rows.get(p["user_id"]) or {}),
                                        "canvas_alert_channel": st.get("canvas_alert_channel"),
                                        "canvas_first_alerts": bool(st.get("canvas_first_alerts"))}
    import chart_data

    chart_data.retry((0, 2, 6), 45)      # a refused Yahoo load is asked again; the 5-minute worker has more to do after this
    try:
        return run_due_scans(store, watchlists=watchlists, prefs=alert_rows, evaluate=default_evaluate(supabase),
                             send_email=send_email, email_of=email_of, log=log, languages=languages)
    except Exception as exc:
        text = str(exc)
        if "prism_scans" in text and ("does not exist" in text or "relation" in text or "PGRST" in text):
            return {"skipped": "Radar tables not installed (sql/2026-11-06_prism_scans.sql)"}
        raise
    finally:
        chart_data.retry((0,), 0)


def latest_runs(supabase, scan_id) -> list[dict]:
    """Newest run per market for one scan (the owner reads these through row-level security)."""
    rows = (supabase.table("prism_scan_runs").select("*").eq("scan_id", scan_id)
            .order("cutoff", desc=True).limit(10).execute().data or [])
    out, seen = [], set()
    for r in rows:
        if r["market"] not in seen:
            seen.add(r["market"])
            out.append(r)
    return out


def group_results(runs: list[dict], latched_since: dict | None = None) -> dict:
    """Results of the latest runs grouped for the page: new_yes, still_yes, unknown, no, failed."""
    out = {"new_yes": [], "still_yes": [], "unknown": [], "no": [], "failed": []}
    for run in runs:
        if run.get("status") != "ok":
            out["failed"].append(run)
            continue
        opened = set(run.get("opened") or [])
        for r in run.get("results") or []:
            key = f"{r['kind']}:{r['id']}"
            bucket = {"yes": "new_yes" if key in opened else "still_yes", "no": "no"}.get(r["answer"], "unknown")
            out[bucket].append({**r, "cutoff": run["cutoff"]})
    return out
