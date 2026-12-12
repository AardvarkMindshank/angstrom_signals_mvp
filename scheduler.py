"""⏰ The clock for MarketNavi's scheduled jobs (12 Dec 2026, fix plan item 2).

GitHub skips many timed runs on this repository, so a Render cron job runs this every 5 minutes. For each workflow
with a `schedule:` in .github/workflows/, it finds the latest time the schedule says it should have started. If no
run of that workflow (started by GitHub, by hand, by Supabase or by this script) began at or after that time, and none
is waiting or running, it starts one on main. GitHub's own timer stays as a backup; a run it does start counts.

The schedules stay in the workflow files (one place). A missed time is caught up once, not once per missed time, and
only within CATCH_UP (an older miss waits for the next time). It waits DELAY after each time, so GitHub's own late run
usually comes first and nothing runs twice.

Needs GITHUB_DISPATCH_TOKEN: a fine-grained token for this repository only, with "Actions: read and write". Set in
Render (Environment), never in code, chat or logs. Logs print workflow names and times only.

    python scheduler.py           start what is due
    python scheduler.py --dry     print what would start, start nothing
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
import yaml

REPO = os.getenv("GITHUB_REPOSITORY", "AardvarkMindshank/angstrom_signals_mvp")
API = f"https://api.github.com/repos/{REPO}/actions"
WORKFLOWS = Path(__file__).resolve().parent / ".github" / "workflows"
CATCH_UP = timedelta(hours=26)       # a time missed longer ago than this is not caught up
GRACE = timedelta(minutes=2)         # GitHub's own run may start up to this long before the time it was due
DELAY = timedelta(minutes=15)        # GitHub's own timer usually fires 5-20 minutes late: give it that long first
MAX_STARTS = 10                      # never more than this many starts in one check
SKIP = set()                         # workflow files never started from here


# --- cron: the five fields GitHub uses (minute hour day month weekday, UTC), with *, lists, ranges and steps ---
def _field(text: str, lo: int, hi: int) -> set[int]:
    out: set[int] = set()
    for part in text.split(","):
        step = 1
        if "/" in part:
            part, s = part.split("/")
            step = int(s)
        if part == "*":
            a, b = lo, hi
        elif "-" in part:
            a, b = (int(x) for x in part.split("-"))
        else:
            a = b = int(part)
            if step > 1:
                b = hi
        out.update(range(a, b + 1, step))
    return out


def parse_cron(expr: str) -> tuple:
    f = expr.split()
    if len(f) != 5:
        raise ValueError(f"not a 5-field cron: {expr!r}")
    dom_any, dow_any = f[2] == "*", f[4] == "*"
    dow = {d % 7 for d in _field(f[4], 0, 7)}                          # 7 is Sunday too
    return (_field(f[0], 0, 59), _field(f[1], 0, 23), _field(f[2], 1, 31), _field(f[3], 1, 12), dow, dom_any, dow_any)


def _matches(c: tuple, t: datetime) -> bool:
    mins, hours, doms, months, dows, dom_any, dow_any = c
    if t.minute not in mins or t.hour not in hours or t.month not in months:
        return False
    dom_ok, dow_ok = t.day in doms, (t.isoweekday() % 7) in dows
    if dom_any or dow_any:                                             # cron: both restricted means either matches
        return dom_ok and dow_ok
    return dom_ok or dow_ok


def last_due(expr: str, now: datetime, limit: timedelta = timedelta(days=32)) -> datetime | None:
    """The latest minute at or before `now` that the schedule names (None if none within `limit`)."""
    c = parse_cron(expr)
    t = now.replace(second=0, microsecond=0)
    end = t - limit
    while t >= end:
        if _matches(c, t):
            return t
        t -= timedelta(minutes=1)
    return None


def schedules(folder: Path = WORKFLOWS) -> dict[str, list[str]]:
    """{workflow file: [cron, ...]} for every workflow that has a schedule and can be started by hand."""
    out = {}
    for path in sorted(folder.glob("*.yml")):
        try:
            doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception:                    # one unreadable file never stops the others
            continue
        if not isinstance(doc, dict):
            continue
        on = doc.get("on", doc.get(True)) or {}              # YAML reads a bare `on:` key as True
        if not isinstance(on, dict) or "workflow_dispatch" not in on or not on.get("schedule"):
            continue
        crons = [s["cron"] for s in on["schedule"] if isinstance(s, dict) and s.get("cron")]
        if crons and path.name not in SKIP:
            out[path.name] = crons
    return out


def decide(crons: list[str], runs: list[dict], now: datetime) -> tuple[bool, str]:
    """(start?, why) for one workflow, from its schedule and its latest runs (newest first, GitHub's shape)."""
    due = max((d for d in (last_due(c, now - DELAY) for c in crons) if d), default=None)
    if due is None:
        return False, "no time due"
    if now - due > CATCH_UP:
        return False, f"last due {due:%Y-%m-%d %H:%M}, too long ago to catch up"
    if any(r.get("status") in ("queued", "in_progress", "waiting", "requested", "pending") for r in runs):
        return False, "a run is already waiting or running"
    started = [datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")) for r in runs if r.get("created_at")]
    if started and max(started) >= due - GRACE:
        return False, f"ran at {max(started):%H:%M} for the {due:%H:%M} time"
    return True, f"due {due:%Y-%m-%d %H:%M} UTC, last run {max(started):%Y-%m-%d %H:%M}" if started else "never run"


def main(dry: bool = False) -> int:
    token = os.getenv("GITHUB_DISPATCH_TOKEN", "").strip()
    if not token and not dry:
        print("GITHUB_DISPATCH_TOKEN is not set: nothing started.")
        return 1
    head = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        head["Authorization"] = f"Bearer {token}"
    now = datetime.now(timezone.utc)
    started, problems = [], 0
    for wf, crons in schedules().items():
        try:
            r = requests.get(f"{API}/workflows/{wf}/runs", params={"per_page": 5, "branch": "main"},
                             headers=head, timeout=20)
            r.raise_for_status()
            go, why = decide(crons, r.json().get("workflow_runs", []), now)
        except Exception as exc:        # one workflow's problem never stops the others
            problems += 1
            print(f"{wf}: could not read its runs ({type(exc).__name__})")
            continue
        if not go:
            print(f"{wf}: {why}")
            continue
        if dry:
            print(f"{wf}: would start ({why})")
            continue
        if len(started) >= MAX_STARTS:
            print(f"{wf}: due, left for the next check (limit of {MAX_STARTS} starts)")
            continue
        try:
            d = requests.post(f"{API}/workflows/{wf}/dispatches", json={"ref": "main"}, headers=head, timeout=20)
            d.raise_for_status()
            started.append(wf)
            print(f"{wf}: started ({why})")
        except Exception as exc:
            problems += 1
            print(f"{wf}: could not start ({type(exc).__name__})")
    print(f"Started {len(started)}; {problems} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(dry="--dry" in sys.argv))
