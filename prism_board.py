"""
Prism Scans board: the data behind the 🔎 Prism Scan page (build stage 7, docs/design/lattice_stage7_report.md).

Pure functions, no Streamlit and no database: what each saved scan shows (summary row and details), what the
library lists hold (saved Sets, Watchlist), and how a button press becomes a new scan object for
`prism_put_scan` (sql/2026-11-08_prism_scan_objects.sql). The page (prism_view.py) reads and writes; the JS board
(prism_component.py) draws.
"""

from __future__ import annotations

from i18n import mark, t

import canvas_tiles
import copy
from datetime import timedelta

import pandas as pd

import perspectives
import prism
import prism_scans as ps
import signal_groups as sg

MAX_SCHEDULED = ps.MAX_ACTIVE_SCANS
MAX_ASSET_ITEMS = 60
SNOOZE_DAYS = (1, 3, 7)
GROUPS = {"watchlist": mark("Whole Watchlist"), "crypto": mark("All crypto"), "shares": mark("All equities")}   # "shares" is the stored id; "equities" is the word used across the app
MARKET_OF = {"crypto": "crypto", "shares": "equity"}            # a market group -> the kind of asset it covers
CHANNELS = {"instant": "Instant (app and email)", "digest": "Daily digest", "app": "App only", "off": "Off",
            "account": "As my alert settings"}
RUNS = {"manual": "Only when I press Play", "4H": "Each 4-hour close", "1D": "Each daily close",
        "1W": "Each weekly close", "times": "At set times"}
ZONES = ["Asia/Bangkok", "UTC", "Europe/London", "Europe/Berlin", "America/New_York", "America/Los_Angeles",
         "Asia/Singapore", "Asia/Tokyo", "Australia/Sydney"]
DOT = {"yes": "yes", "no": "no", "unknown": "unknown", "failed": "failed"}


# ----------------------------------------------------------------------------------------------- library lists

def set_choices(saved: list[dict], user_id: str) -> dict[str, dict]:
    """Every scannable Set the account can read: the demo Sets and the newest scannable version of each saved Set.
    key -> {name, meta, doc, config, version, latest}."""
    out = {}
    for key, doc in prism.demo_sets().items():
        out[key] = {"name": doc["name"], "meta": t("example Set"), "doc": doc, "config": None, "version": None,
                    "provided": True}
    for c in saved:
        if c.get("kind") != "set":
            continue
        usable = [v for v in c.get("versions") or [] if sg.scannable(v.get("body") or {})]
        if not usable:
            continue
        v = max(usable, key=lambda v: v["version"])
        mine = c.get("owner_id") == user_id
        owner = t("yours") if mine else t("shared")
        doc = v["body"]
        parts = len(doc.get("groups") or []) + len(doc.get("standalone") or [])
        out[f"saved:{c['id']}:{v['version']}"] = {
            "name": c["name"], "meta": (t("v{v} · 1 part · {owner}", v=v["version"], owner=owner) if parts == 1 else
                     t("v{v} · {n} parts · {owner}", v=v["version"], n=parts, owner=owner)), "doc": doc,
            "config": c["id"], "version": v["version"], "mine": mine}
    return out


def latest_by_config(choices: dict) -> dict:
    return {c["config"]: (k, c) for k, c in choices.items() if c.get("config")}


def watchlist(assets: list[tuple[str, str, str]]) -> tuple[dict, dict]:
    """(crypto {id: name}, stocks {ticker: name}) from the page's asset list."""
    crypto = {aid: name for kind, aid, name in assets if kind == "crypto"}
    stocks = {aid.upper(): (name[: -len(f" ({aid})")] if name.endswith(f" ({aid})") else name)
              for kind, aid, name in assets if kind != "crypto"}
    return crypto, stocks


def _run_side(obj: dict) -> tuple[str, str | None]:
    """(direction, chart) a scan's evidence is for: its own side; Both shows none yet (no combined study)."""
    try:
        chart, direction = ps.run_settings({"set_body": obj.get("set") or {}, "set_source": obj.get("source") or {}})
    except Exception:
        return "long", None
    return direction, chart


YES_LIKE = ("yes", "long", "short", "both")
OTHER = ("tight_range", "per_direction", "not_offered")


def count_answers(rows: list[dict]) -> dict:
    """Badge counts (QA, 19 Dec 2026): Yes counts every Yes (▲, ▼ or both); ▲ and ▼ each side; Tight range, a filter's
    per-direction answer and Not offered are counted on their own, never as Unknown."""
    c = {k: 0 for k in ("yes", "no", "unknown", "long", "short", "both") + OTHER}
    for row in rows:
        a = row.get("answer")
        if a in YES_LIKE:
            c["yes"] += 1
            if a != "yes":
                c[a] += 1
        elif a in c:
            c[a] += 1
        else:
            c["unknown"] += 1
    c["up"], c["down"] = c["long"] + c["both"], c["short"] + c["both"]
    return c


def _set_entry(key: str, c: dict) -> dict:
    """One library chip: name, the perspectives it looks at, a one-line description, and for provided Sets the
    "more…" explanation and evidence status (perspectives.py)."""
    doc = c.get("doc") or {}
    more = perspectives.explain(key) if c.get("provided") else None
    line = more["line"] if more else (doc.get("purpose") or doc.get("question") or _auto_line(doc))
    icon, words = perspectives.evidence(doc, key)
    return {"key": key, "name": c["name"], "meta": c["meta"], "provided": bool(c.get("provided")),
            "icons": perspectives.chips(doc), "line": line,
            "tiles": canvas_tiles.tiles_of_doc(doc),       # its signals' pictures (canvas_tiles.py)
            "more": ({k: more[k] for k in ("measures", "why", "not_proven")} if more else None),
            "followed": perspectives.followed_card(doc, key),
            "evidence": {"icon": icon, "hover": words},
            "inside": _inside(doc),
            # Provided Sets open in Signal Sets as your own copy; yours open as they are.
            "open": "copy" if c.get("provided") else ("open" if c.get("config") and c.get("mine") else None)}


def _auto_line(doc: dict) -> str:
    """Your own Set's line in the lists: when it says Yes, written from its decision (10 Dec 2026: the optional
    "What it looks for" box went, so the line can never be out of step with what the Set does)."""
    import set_inside

    rule = (doc.get("decision") or {}).get("rule")
    try:
        text = set_inside.decision_words(doc, rule) if rule else ""
    except Exception:
        text = ""
    text = text or str(doc.get("purpose") or "")
    return text if len(text) <= 160 else text[:157].rsplit(" ", 1)[0] + "…"


def _inside(doc: dict) -> dict | None:
    import set_inside

    try:
        return set_inside.parts(doc)
    except Exception:
        return None


def set_list(choices: dict, user_plan: str = "pro", display: str = "hide") -> dict:
    """The Set entries plus the card view (set_cards.py): trading ideas, twins on one card, plan labels."""
    import set_cards

    sets = [_set_entry(k, c) for k, c in choices.items()]
    cards = set_cards.build(sets, {k: c.get("doc") for k, c in choices.items()}, user_plan, display)
    return {"sets": sets, "cards": cards}


def library(choices: dict, assets: list[tuple[str, str, str]], user_plan: str = "pro", display: str = "hide") -> dict:
    crypto, stocks = watchlist(assets)
    listed = set_list(choices, user_plan, display)
    return {
        "sets": listed["sets"], "cards": listed["cards"],
        "perspectives": [{"key": k, "icon": i, "hover": h} for k, i, h in perspectives.ICONS],
        "family_names": canvas_tiles.family_names(),
        "groups": [{"group": "watchlist", "name": t(GROUPS["watchlist"]), "count": len(crypto) + len(stocks)},
                   {"group": "crypto", "name": t(GROUPS["crypto"]), "count": len(crypto)},
                   {"group": "shares", "name": t(GROUPS["shares"]), "count": len(stocks)}],
        "assets": [{"kind": "crypto" if kind == "crypto" else "equity", "id": aid, "name": name,
                    "market": "crypto" if kind == "crypto" else "equity"} for kind, aid, name in assets],
    }


# ----------------------------------------------------------------------------------------------- one scan

def scan_object(scan: dict) -> dict:
    """The writable part of a stored scan, as prism_put_scan takes it."""
    notify = scan.get("notify") or {}
    if "channel" not in notify:
        notify = {"channel": "account", "on_yes": True, "on_no": False, "on_fail": False, "email": notify.get("email", True)}
    return {"name": scan["name"], "set": scan["set_body"], "source": scan.get("set_source") or {},
            "schedule": scan.get("schedule") or {"kind": "manual"}, "notify": notify,
            "assets": scan.get("assets") or [{"group": "watchlist"}], "snoozes": scan.get("snoozes") or {},
            "paused": bool(scan.get("paused"))}


def for_database(obj: dict) -> dict:
    """"account" is how older scans are shown; saving any change turns it into an explicit Instant choice."""
    out = copy.deepcopy(obj)
    if out["notify"].get("channel") == "account":
        out["notify"] = {"channel": "instant" if out["notify"].get("email", True) else "app",
                         "on_yes": True, "on_no": False, "on_fail": False}
    out["notify"].pop("email", None)
    return out


def new_scan(choice_key: str, choices: dict) -> dict:
    c = choices[choice_key]
    return {"name": c["name"][:80], "set": c["doc"],
            "source": {"key": choice_key, "name": c["name"], "config": c.get("config"), "version": c.get("version")},
            "schedule": {"kind": "manual"}, "notify": {"channel": "instant", "on_yes": True, "on_no": False,
                                                       "on_fail": False},
            "assets": [{"group": "watchlist"}], "snoozes": {}, "paused": False}


def asset_label(item: dict, names: dict) -> str:
    if item.get("group"):
        return t(GROUPS.get(item["group"], item["group"]))
    key = f"{item.get('kind')}:{item.get('id')}"
    return names.get(key) or str(item.get("id"))


def add_asset(obj: dict, item: dict) -> tuple[dict, str | None]:
    out = copy.deepcopy(obj)
    clean = ({"group": item["group"]} if item.get("group") in GROUPS else
             {"kind": item.get("kind"), "id": str(item.get("id") or "")[:60]}
             if item.get("kind") in ("crypto", "equity") and item.get("id") else None)
    if clean is None:
        return obj, t("That can't be added to a scan.")
    if clean == {"group": "watchlist"}:
        out["assets"] = [clean]                       # covers everything else
        return out, None
    if clean in out["assets"]:
        return obj, None
    covered = _covered_by(out["assets"], clean)
    if covered:
        return obj, covered
    if clean.get("group") in MARKET_OF:
        # All crypto (or All equities) covers that market's single assets: they go, so nothing is listed twice.
        market = MARKET_OF[clean["group"]]
        out["assets"] = [a for a in out["assets"] if a.get("kind") != market]
        if not out["assets"]:
            out["assets"] = [clean]
            return out, None
    if out["assets"] == [{"group": "watchlist"}]:
        # The whole Watchlist already covers it, so adding one asset or group means narrowing the scan to it.
        out["assets"] = [clean]
        return out, None
    if len(out["assets"]) >= MAX_ASSET_ITEMS:
        return obj, t('A scan holds at most {MAX_ASSET_ITEMS} entries.', MAX_ASSET_ITEMS=MAX_ASSET_ITEMS)
    out["assets"].append(clean)
    return out, None


def _covered_by(assets: list, item: dict) -> str | None:
    """A message when an entry already in the scan covers the new one (one coin while All crypto is in)."""
    group = next((g for g, m in MARKET_OF.items() if m == item.get("kind")), None)
    if group and {"group": group} in assets:
        return t("{name} already covers it.", name=t(GROUPS[group]))
    if item.get("kind") and {"group": "watchlist"} in assets and len(assets) > 1:
        return t("Whole Watchlist already covers it.")
    return None


def remove_asset(obj: dict, index: int) -> tuple[dict, str | None]:
    if len(obj["assets"]) <= 1:
        return obj, (t("A scan needs at least one asset or group. To scan something else, drop it here (or tap + "
                     "beside it in the Watchlist list): it takes the place of this one."))
    out = copy.deepcopy(obj)
    if 0 <= index < len(out["assets"]):
        out["assets"].pop(index)
    return out, None


def scan_markets(obj: dict, assets: list[tuple[str, str, str]]) -> dict[str, list]:
    wl = watchlist(assets)
    return {m: ps.scan_assets({"assets": obj["assets"]}, wl, m) for m in ps.MARKETS}


def next_run(schedule: dict, markets: list[str], now) -> pd.Timestamp | None:
    """When the scan next runs (the next cutoff plus the settle time), or None for a manual scan."""
    if not schedule or schedule.get("kind") == "manual" or ps.validate_schedule(schedule) or not markets:
        return None
    now = pd.Timestamp(now)
    best = None
    for market in markets:
        try:
            current = ps.latest_cutoff(schedule, market, now)
        except ValueError:
            current = None
        step = pd.Timedelta(minutes=10)
        probe = now + step
        for _ in range(8 * 24 * 6):
            try:
                cut = ps.latest_cutoff(schedule, market, probe)
            except ValueError:
                cut = None
            if cut is not None and cut != current:
                due = cut + (ps.SETTLE if schedule["kind"] == "close" else timedelta(0))
                best = due if best is None or due < best else best
                break
            probe += step
    return best


def _until(when, now, short: bool = False) -> str:
    """"next in 3h 05m", or under a "Next run" heading (short) just "in 3h 05m"."""
    mins = max(0, int((pd.Timestamp(when) - pd.Timestamp(now)).total_seconds() // 60))
    if mins < 60:
        return t("in {mins} min", mins=mins) if short else t("next in {mins} min", mins=mins)
    hours, mins = divmod(mins, 60)
    if hours < 48:
        return t("in {hours}h {mins}m", hours=hours, mins=f"{mins:02d}") if short else t("next in {hours}h {mins}m", hours=hours, mins=f"{mins:02d}")
    return t("in {days} days", days=hours // 24) if short else t("next in {days} days", days=hours // 24)


def _ago(when, now) -> str:
    mins = max(0, int((pd.Timestamp(now) - pd.Timestamp(when)).total_seconds() // 60))
    if mins < 60:
        return t("{mins} min ago", mins=mins)
    if mins < 48 * 60:
        return t("{h} h ago", h=mins // 60)
    return t("{days} days ago", days=mins // 1440)


def run_dot(run: dict) -> str:
    if run.get("status") != "ok":
        return "failed"
    answers = [r.get("answer") for r in run.get("results") or []]
    if "yes" in answers:
        return "yes"
    if answers and answers.count("unknown") * 2 >= len(answers):
        return "unknown"
    return "no"


def view(scan: dict, runs: list[dict], latched: list[str], choices: dict, assets: list[tuple[str, str, str]],
         now, session_result: dict | None = None) -> dict:
    """Everything the board shows for one scan."""
    obj = scan_object(scan)
    names = {f"{'crypto' if k == 'crypto' else 'equity'}:{i if k == 'crypto' else i.upper()}": n for k, i, n in assets}
    markets = scan_markets(obj, assets)
    in_use = [m for m, a in markets.items() if a]
    sched = obj["schedule"]
    paused = obj["paused"]
    when = None if paused else next_run(sched, in_use, now)
    if sched.get("kind") == "manual":
        next_text = t("runs when you press Play")
    elif paused:
        next_text = t("paused")
    else:
        next_text = _until(when, now) if when is not None else t("no assets to scan")
    next_short = (t("when you press Play") if sched.get("kind") == "manual" else next_text if paused or when is None
                  else _until(when, now, short=True))

    runs = sorted(runs, key=lambda r: str(r.get("cutoff")), reverse=True)
    latest, seen = [], set()
    for r in runs:
        if r.get("market") not in seen:
            seen.add(r.get("market"))
            latest.append(r)
    stored = [row for r in latest for row in r.get("results") or []]
    counts = count_answers(stored)
    last_text = (t('Last scheduled run {ago_runs_0_cutoff_now}', ago_runs_0_cutoff_now=_ago(runs[0]['cutoff'], now)) if runs else t("Not run on a schedule yet"))

    source = obj["source"] or {}
    newer = latest_by_config(choices).get(source.get("config")) if source.get("config") else None
    update = None
    if newer and source.get("version") and newer[1]["version"] > source["version"]:
        update = {"key": newer[0], "version": newer[1]["version"]}

    snoozes = {k: str(v)[:10] for k, v in obj["snoozes"].items() if k in ps.snoozed(scan, now)}
    results, results_title = stored, (last_text if stored else "")
    if session_result:
        results, results_title = session_result["rows"], session_result["title"]
        # The badges follow what is shown: after ▶ or ⏪ they count that answer, not the last scheduled run (28 Nov
        # 2026: a Play said "No 12" while the badges stayed at Yes 0 · No 0 · ? 0).
        counts = count_answers(results)
    order = {"yes": 0, "both": 0, "long": 0, "short": 0, "tight_range": 1, "per_direction": 1, "unknown": 2, "no": 3,
             "not_offered": 4}
    results = sorted(results, key=lambda r: (order.get(r.get("answer"), 3), str(r.get("asset"))))
    notify = obj["notify"]
    return {
        "id": scan["id"], "name": obj["name"],
        "version": f"v{source['version']}" if source.get("version") else t("example"),
        "update": update, "paused": paused, "scheduled": sched.get("kind") != "manual",
        "schedule": sched, "schedule_text": ps.describe_schedule(sched), "next_text": next_text, "next_short": next_short,
        "notify": {"channel": notify.get("channel", "instant"), "on_yes": notify.get("on_yes", True),
                   "on_no": bool(notify.get("on_no")), "on_fail": bool(notify.get("on_fail"))},
        "assets": [{"label": asset_label(a, names), "group": bool(a.get("group")),
                    "watchlist": a.get("group") == "watchlist"} for a in obj["assets"]],
        "asset_count": sum(len(v) for v in markets.values()),
        # 🔍 Look inside: the Set this scan runs (as saved in the scan), and how to open it in Signal Sets
        "inside": _inside(obj["set"]),
        "set_key": source.get("key") if source.get("key") in choices else None,
        "set_open": ("copy" if (choices.get(source.get("key")) or {}).get("provided") else "open")
        if source.get("key") in choices else None,
        "counts": counts, "dots": [run_dot(r) for r in reversed(runs[:10])], "last_text": last_text,
        "tiles": canvas_tiles.tiles_of_doc(obj["set"]),            # its Set's pictures (canvas_tiles.py)
        "yes_now": [{"key": k, "name": names.get(k) or k.split(":", 1)[-1]} for k in sorted(latched)],
        "snoozes": [{"key": k, "name": names.get(k) or k.split(":", 1)[-1], "until": u} for k, u in snoozes.items()],
        "results_title": results_title,
        "results": [_result_row(r) for r in results[:prism.MAX_ASSETS * 2]],
        "evidence": dict(zip(("icon", "hover"), perspectives.evidence(obj["set"], None, *_run_side(obj)))),
        "warning": ps.schedule_warning(sched, obj["set"]) if sched.get("kind") == "close" else None,
        "run": run_choices(obj),
    }


CHART_WORDS = {"1W": mark("Weekly"), "1D": mark("Daily"), "12h": "12h", "4h": "4h", "1h": "1h", "15m": "15m"}
DIRECTION_WORDS = {"both": mark("Both"), "long": mark("Long ▲"), "short": mark("Short ▼")}


def run_choices(obj: dict) -> dict | None:
    """The scan row's chart and direction pickers (19 Dec 2026, approved): what is chosen, and every choice with
    whether it can be used and why not. None for an older Set without settings (it runs as written)."""
    from signal_groups import settings as st
    doc = obj.get("set") or {}
    if not st.has_settings(doc, "set"):
        return None
    chart, direction = ps.run_settings({"set_body": doc, "set_source": obj.get("source") or {}})
    default, allowed = st.charts_of(doc)
    chart = chart if chart in allowed else default
    reasons = {"1W": t("Not offered: use Long-term uptrend"), "12h": t("Not offered on this chart"),
               "1h": t("Not offered on this chart"), "4h": t("Not offered on this chart"),
               "1D": t("Not offered on this chart"), "15m": t("Not offered on this chart")}
    charts = [[c, t(CHART_WORDS[c]), c in allowed, "" if c in allowed else reasons[c]]
              for c in ("1W", "1D", "4h", "1h", "15m") if c in allowed or c in ("1D", "4h", "1h")]
    mode = st.direction_mode(doc)
    if mode == "none":
        dirs = [["both", t("Any"), True, ""], ["long", t(DIRECTION_WORDS["long"]), False, t("No direction: a filter")],
                ["short", t(DIRECTION_WORDS["short"]), False, t("No direction: a filter")]]
        direction = "both"
    else:
        try:
            st.settle_set(doc, chart, "short", "crypto")
            short_ok, why = True, ""
        except st.SettleError as e:
            short_ok, why = "benchmark" in str(e), e.words()     # a benchmark refusal is per market, not per Set
        dirs = [[d, t(DIRECTION_WORDS[d]), d == "long" or short_ok, "" if d == "long" or short_ok else why]
                for d in ("both", "long", "short")]
    return {"chart": chart, "direction": direction, "charts": charts, "directions": dirs,
            "short_name": doc.get("short_name"), "name": doc.get("name"), "filter": mode == "none"}


def set_run(obj: dict, chart: str | None, direction: str | None) -> tuple[dict, str | None]:
    """Change the scan's chart or direction; a choice the Set doesn't offer is refused with its reason."""
    choices = run_choices(obj)
    if choices is None:
        return obj, t("This Set has one rule only, so it runs as written.")
    ok_c = {c[0]: (c[2], c[3]) for c in choices["charts"]}
    ok_d = {d[0]: (d[2], d[3]) for d in choices["directions"]}
    chart = chart or choices["chart"]
    direction = direction or choices["direction"]
    if not ok_c.get(chart, (False, t("Unknown chart.")))[0]:
        return obj, ok_c.get(chart, (False, t("Unknown chart.")))[1]
    if not ok_d.get(direction, (False, t("Unknown direction.")))[0]:
        return obj, ok_d.get(direction, (False, t("Unknown direction.")))[1]
    out = copy.deepcopy(obj)
    out["source"] = {**(out.get("source") or {}), "run": {"chart": chart, "direction": direction}}
    return out, None


def _result_row(r: dict) -> dict:
    """Asset, answer, deciding line, and the data-completeness mark (● complete, ◐ partial, ○ none)."""
    out = {"asset": r.get("asset"), "answer": r.get("answer"), "reason": r.get("reason")}
    for side in ("long", "short"):          # direction Both: each side's answer, for the tap-through
        x = r.get(side)
        if isinstance(x, dict):
            out[side] = {"answer": x.get("answer"), "reason": x.get("reason")}
        elif isinstance(x, str):
            out[side] = {"answer": x, "reason": ""}
    if r.get("armed"):
        out["armed"] = r["armed"]
    if r.get("available"):
        icon, words = perspectives.data_mark(r["available"])
        detail = r.get("available_detail") or ""
        out["data"] = {"icon": icon, "hover": words + (f": {detail}" if detail and detail != "All readings available" else "")}
    return out


def scheduled_count(scans: list[dict]) -> int:
    return sum(1 for s in scans if not s.get("paused") and (s.get("schedule") or {}).get("kind") != "manual")


# ----------------------------------------------------------------------------------------------- settings from the board

def schedule_from(raw: dict) -> tuple[dict | None, str | None]:
    runs = raw.get("runs")
    if runs == "manual":
        return {"kind": "manual"}, None
    if runs in ("4H", "1D", "1W"):
        return {"kind": "close", "timeframe": runs}, None
    if runs == "times":
        times = [t.strip() for t in str(raw.get("times") or "").split(",") if t.strip()]
        days = raw.get("days") if raw.get("days") in ("all", "weekdays") else "all"
        tz = raw.get("tz") if raw.get("tz") in ZONES else "Asia/Bangkok"
        schedule = {"kind": "times", "times": times, "days": days, "tz": tz}
        errors = ps.validate_schedule(schedule)
        return (None, errors[0]) if errors else (schedule, None)
    return None, t("Choose when the scan runs.")


def notify_from(raw: dict) -> dict:
    # "settings": the bell is on and alerts arrive as Settings › Alerts & email says (10 Dec 2026)
    channel = raw.get("channel") if raw.get("channel") in ("instant", "digest", "app", "off", "settings") else "instant"
    return {"channel": channel, "on_yes": raw.get("on_yes", True) is not False, "on_no": bool(raw.get("on_no")),
            "on_fail": bool(raw.get("on_fail"))}


def snooze(obj: dict, key: str, days: int, now) -> dict:
    out = copy.deepcopy(obj)
    if days in SNOOZE_DAYS and isinstance(key, str) and len(key) <= 80:
        out["snoozes"][key] = (pd.Timestamp(now) + pd.Timedelta(days=days)).isoformat()
    return out


def unsnooze(obj: dict, key: str) -> dict:
    out = copy.deepcopy(obj)
    out["snoozes"].pop(key, None)
    return out


def tidy_snoozes(obj: dict, now) -> dict:
    """Drop snoozes that have ended, so the stored object stays small."""
    out = copy.deepcopy(obj)
    out["snoozes"] = {k: v for k, v in out["snoozes"].items() if k in ps.snoozed({"snoozes": out["snoozes"]}, now)}
    return out


def unique_name(name: str, taken) -> str:
    """The name, or "name (2)", "name (3)" … when one of your scans already has it (any letter case)."""
    base = " ".join(str(name or "Scan").split())[:72]
    used = {" ".join(str(t or "").split()).casefold() for t in taken}
    if base.casefold() not in used:
        return base
    n = 2
    while f"{base} ({n})".casefold() in used:
        n += 1
    return f"{base} ({n})"


def duplicate(obj: dict, taken=()) -> dict:
    out = copy.deepcopy(obj)
    out["name"] = unique_name(out["name"], taken)
    out["schedule"] = {"kind": "manual"}            # a copy starts manual, so it never pushes past the limit
    out["snoozes"] = {}
    out["paused"] = False
    return out


def switch_set(obj: dict, key: str, choices: dict) -> dict:
    c = choices[key]
    out = copy.deepcopy(obj)
    out["set"] = c["doc"]
    out["source"] = {"key": key, "name": c["name"], "config": c.get("config"), "version": c.get("version")}
    return out
