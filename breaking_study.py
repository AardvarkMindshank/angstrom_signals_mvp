"""Why did no breaking-news draft come out of the Bitcoin crash of early December 2026? (8 Dec 2026)

Reads Ripples' stories for the last DAYS days and reports, as markdown for the reports branch:
- the biggest threads (Ripples' AI groups stories about one event under one slug) by distinct outlets, with how many
  of their outlets arrived within the busiest 3-hour window, and the widest single story in each;
- the widest single stories (what breaking_news.candidates looks at: one story with 8+ outlets in 3 hours);
- Bitcoin's daily moves (Coinbase) over the same days;
- the breaking-news rating log (what was rated, its score and the bar).
The headlines are public news; the log prints counts only.

Usage: python breaking_study.py --out <dir> [--days 8]
"""
from __future__ import annotations

import argparse
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import breaking_news

DAYS = 8
WINDOW_H = 3


def _ts(v) -> float | None:
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def stories(db, since: datetime) -> list[dict]:
    out, start = [], 0
    while True:
        rows = (db.table("news_stories").select("id,title,source,first_seen,outlets,sources,thread,assets,topics,rail")
                .gte("first_seen", since.isoformat()).order("first_seen").range(start, start + 999).execute().data or [])
        out += rows
        if len(rows) < 1000:
            return out
        start += 1000


def outlet_times(story: dict) -> list[tuple[str, float]]:
    """(outlet, when it carried the story) for each outlet; the story's first sighting when an outlet gives no time."""
    first = _ts(story.get("first_seen")) or 0
    out = {}
    for s in [{"source": story.get("source"), "published": story.get("first_seen")}] + [x for x in story.get("sources") or [] if isinstance(x, dict)]:
        name = str(s.get("source") or "").strip().lower()
        if name and name not in out:
            out[name] = _ts(s.get("published")) or first
    return list(out.items())


def busiest_window(times: list[float], hours: float = WINDOW_H) -> tuple[int, float]:
    times = sorted(times)
    best, at, j = 0, 0.0, 0
    for i, t in enumerate(times):
        while times[j] < t - hours * 3600:
            j += 1
        if i - j + 1 > best:
            best, at = i - j + 1, times[j]
    return best, at


def threads(rows: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for r in rows:
        if r.get("thread"):
            groups[r["thread"]].append(r)
    out = []
    for slug, rs in groups.items():
        first_by_outlet = {}
        for r in rs:
            for name, t in outlet_times(r):
                first_by_outlet[name] = min(t, first_by_outlet.get(name, t))
        peak, at = busiest_window(list(first_by_outlet.values()))
        widest = max(rs, key=lambda r: int(r.get("outlets") or 0))
        out.append({"thread": slug, "stories": len(rs), "outlets": len(first_by_outlet), "peak3h": peak, "peak_at": at,
                    "widest": int(widest.get("outlets") or 0), "title": widest.get("title"),
                    "assets": sorted({a for r in rs for a in (r.get("assets") or [])})[:6]})
    return sorted(out, key=lambda x: -x["outlets"])


def bitcoin_days(days: int, get=None) -> list[tuple[str, float]]:
    import requests

    get = get or requests.get
    try:
        rows = get("https://api.exchange.coinbase.com/products/BTC-USD/candles", params={"granularity": 86400},
                   timeout=20, headers={"User-Agent": "MarketNavi"}).json()
        rows = sorted(rows, key=lambda r: r[0])[-(days + 1):]
        return [(datetime.fromtimestamp(b[0], timezone.utc).strftime("%a %d %b"), round((b[4] / a[4] - 1) * 100, 1))
                for a, b in zip(rows, rows[1:])]
    except Exception:
        return []


def utc(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%a %d %b %H:%M UTC") if t else "?"


def report(db, days: int = DAYS, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    rows = stories(db, now - timedelta(days=days))
    th = threads(rows)
    lines = [f"# Breaking-news study, {now:%d %b %Y %H:%M} UTC", "",
             f"{len(rows)} Ripples stories over the last {days} days; {sum(1 for r in rows if r.get('thread'))} carry a thread.",
             f"Today's rule: one story on {breaking_news.MIN_OUTLETS}+ outlets, first seen within {breaking_news.FRESH_HOURS} hours, "
             f"rated {breaking_news.MIN_IMPORTANCE}+ (or {breaking_news.MOVE_IMPORTANCE}+ when Bitcoin moved "
             f"{breaking_news.MOVE_1H}% in an hour or {breaking_news.MOVE_24H}% in a day).", "",
             "## Bitcoin, day by day (Coinbase, UTC days)", "", "| Day | Change |", "|---|---|"]
    lines += [f"| {d} | {c:+.1f}% |" for d, c in bitcoin_days(days)]
    lines += ["", "## Biggest threads (one event, many differently worded stories)", "",
              f"| Thread | Stories | Outlets | Outlets in busiest {WINDOW_H}h | Busiest from | Widest single story | Assets | Example headline |",
              "|---|---|---|---|---|---|---|---|"]
    for t in th[:25]:
        lines.append(f"| {t['thread']} | {t['stories']} | {t['outlets']} | {t['peak3h']} | {utc(t['peak_at'])} | {t['widest']} | "
                     f"{', '.join(t['assets'])} | {str(t['title'] or '')[:90]} |")
    wide = sorted(rows, key=lambda r: -int(r.get("outlets") or 0))[:15]
    lines += ["", "## Widest single stories (what the rule looks at)", "", "| Outlets | First seen | Thread | Headline |", "|---|---|---|---|"]
    lines += [f"| {r.get('outlets')} | {utc(_ts(r.get('first_seen')) or 0)} | {r.get('thread') or ''} | {str(r.get('title') or '')[:100]} |" for r in wide]
    log = breaking_news.load_log(db)
    lines += ["", f"## Rating log (last {len(log)} ratings)", "", "| When | Outlets | Score | Bar | Why | Headline |", "|---|---|---|---|---|---|"]
    lines += [f"| {str(c.get('at'))[:16]} | {c.get('outlets')} | {c.get('importance')} | {c.get('bar')} | {c.get('why')} | {str(c.get('title'))[:90]} |"
              for c in log[-40:]]
    return "\n".join(lines) + "\n"


def main() -> int:
    from supabase import create_client

    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--days", type=int, default=DAYS)
    a = p.parse_args()
    db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    text = report(db, a.days)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "breaking_study.md"), "w") as f:
        f.write(text)
    print(f"Wrote {text.count(chr(10))} lines.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
