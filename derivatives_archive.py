"""📦 The hourly derivatives archive (7 Dec 2026, agreed with Angus).

Coinalyze keeps only the last 1,500 to 2,000 hourly points, and the database keeps only the last 7 days per coin (in
asset_market.liq_levels), so without our own copy the liquidation signals could never be replayed or tested beyond a
couple of months. Once a day the derivatives job writes each finished UTC day as ONE small file on the reports branch,
for every coin it covers, and never rewrites it:

    data/derivatives/hourly/2026-12-06.csv.gz   asset_key, t, price, high, low, oi, ls, funding, liq_long, liq_short, seen

(seen: when we first had the closed hour; for the one-off backfill that is the backfill's own time, so a strict
replay never treats backfilled hours as known earlier than they were.)

about 60 KB a day for 100 coins (about 22 MB a year), with nothing extra in the database. From the last USUAL_DAYS of
files it also writes data/derivatives/usual.json, each coin's usual hourly liquidations (the "compared with usual"
baseline of the Liquidations signal), which the job stores with each coin's record.

Prints counts only.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

COLUMNS = ("asset_key", "t", "price", "high", "low", "oi", "ls", "funding", "liq_long", "liq_short", "seen")
SERIES = COLUMNS[2:]
USUAL_DAYS = 30
USUAL_MIN_HOURS = 72           # fewer hours than this and a coin has no "usual" yet


def day_of(t: int) -> date:
    return datetime.fromtimestamp(int(t), timezone.utc).date()


def _at(values, i):
    return values[i] if values and i < len(values) else None


def rows_for_day(records: dict[str, dict], day: date) -> list[list]:
    """Every coin's hours on one UTC day from their stored records ({asset_key: record with "series"})."""
    out = []
    for key in sorted(records):
        series = (records[key] or {}).get("series") or {}
        for i, t in enumerate(series.get("t") or []):
            if day_of(t) != day:
                continue
            out.append([key, int(t)] + [_at(series.get(k), i) for k in SERIES])
    return out


def complete_day(records: dict[str, dict], day: date, min_hours: int = 20) -> bool:
    """A day is written once most coins hold (nearly) all of its hours, so a day is never saved half-filled."""
    full = 0
    for record in records.values():
        hours = {int(t) for t in ((record or {}).get("series") or {}).get("t") or [] if day_of(t) == day}
        full += len(hours) >= min_hours
    return bool(records) and full >= max(1, len(records) // 2)


def write_day(folder: Path, day: date, rows: list[list]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{day.isoformat()}.csv.gz"
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(COLUMNS)
    w.writerows(["" if v is None else v for v in row] for row in rows)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as fh:
        fh.write(buf.getvalue())
    return path


def read_day(path: Path) -> list[dict]:
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        return [{k: (None if v == "" else (v if k == "asset_key" else float(v))) for k, v in row.items()}
                for row in csv.DictReader(fh)]


def usual(rows: list[dict], to: date) -> dict[str, dict]:
    """Each coin's usual hour over the rows given (the last USUAL_DAYS days): the mean US$ of longs and shorts
    liquidated in an hour, and the mean share of open interest they were, with the hours behind it."""
    by: dict[str, list[dict]] = {}
    for r in rows:
        if r.get("liq_long") is None or r.get("liq_short") is None:
            continue
        by.setdefault(str(r["asset_key"]), []).append(r)
    out = {}
    for key, hours in by.items():
        if len(hours) < USUAL_MIN_HOURS:
            continue
        n = len(hours)
        share = [(h["liq_long"] / h["oi"] * 100, h["liq_short"] / h["oi"] * 100) for h in hours if h.get("oi")]
        out[key] = {"hours": n, "to": to.isoformat(),
                    "longs_usd_hour": round(sum(h["liq_long"] for h in hours) / n, 2),
                    "shorts_usd_hour": round(sum(h["liq_short"] for h in hours) / n, 2),
                    "longs_pct_oi_hour": round(sum(a for a, _b in share) / len(share), 6) if share else None,
                    "shorts_pct_oi_hour": round(sum(b for _a, b in share) / len(share), 6) if share else None}
    return out


def save_days(records: dict[str, dict], held: set[str], out: Path, today: date | None = None,
              archive: Path | None = None, back_days: int = 6) -> dict:
    """Write each finished day (up to `back_days` back: 6 is the database's reach) that the branch doesn't hold yet, then
    usual.json from the last USUAL_DAYS days (the held files in `archive` plus the new ones). Returns counts."""
    today = today or datetime.now(timezone.utc).date()
    written = []
    for back in range(back_days, 0, -1):
        day = today - timedelta(days=back)
        if day.isoformat() in held or not complete_day(records, day):
            continue
        rows = rows_for_day(records, day)
        if rows:
            write_day(out / "hourly", day, rows)
            written.append(day.isoformat())
    counts = {"days_written": len(written), "coins_with_usual": 0}
    if written or not (archive and (archive / "usual.json").exists()):
        rows = []
        for folder in [f for f in (archive and archive / "hourly", out / "hourly") if f and f.exists()]:
            for path in sorted(folder.glob("*.csv.gz")):
                if path.name[:10] >= (today - timedelta(days=USUAL_DAYS)).isoformat():
                    rows += read_day(path)
        base = usual(rows, today - timedelta(days=1))
        if base:
            out.mkdir(parents=True, exist_ok=True)
            (out / "usual.json").write_text(json.dumps(base, separators=(",", ":")), encoding="utf-8")
        counts["coins_with_usual"] = len(base)
    return counts
