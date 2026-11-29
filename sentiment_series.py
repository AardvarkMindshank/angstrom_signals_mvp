"""News sentiment over time, for charts (30 Nov 2026).

Every sentiment update for the two markets ("crypto", "stock") and each asset (asset_market keys such as Crypto|sui)
is kept in sentiment_history, stored 0..100 (50 = mixed). Charts show it on -100..+100, the scale used everywhere.

history(): the stored points for some subjects since a time, oldest first.
step_values(): one value per candle: the latest score known at that candle's time (a score holds until the next
update), None before the first one.
"""
from __future__ import annotations

import bisect
from datetime import datetime, timezone

PAGE = 1000
MAX_ROWS = 6000


def shown(stored) -> float | None:
    """A stored 0..100 score on the -100..+100 scale (unrounded); None when missing."""
    try:
        value = float(stored)
    except (TypeError, ValueError):
        return None
    if value != value:
        return None
    return max(-100.0, min(100.0, value * 2.0 - 100.0))


def _when(text) -> float | None:
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def history(db, keys: list[str], since: float | None = None) -> dict[str, list[tuple[float, float]]]:
    """{subject: [(unix seconds, shown score), ...]} oldest first. Empty lists when the table is missing."""
    out: dict[str, list[tuple[float, float]]] = {key: [] for key in keys}
    if not keys:
        return out
    start = 0
    while start < MAX_ROWS:
        try:
            query = db.table("sentiment_history").select("subject_key,score,recorded_at").in_("subject_key", list(keys))
            if since is not None:
                query = query.gte("recorded_at", datetime.fromtimestamp(since, timezone.utc).isoformat())
            rows = query.order("recorded_at").range(start, start + PAGE - 1).execute().data or []
        except Exception:
            return out
        for row in rows:
            when, value = _when(row.get("recorded_at")), shown(row.get("score"))
            if when is not None and value is not None and row.get("subject_key") in out:
                out[row["subject_key"]].append((when, value))
        if len(rows) < PAGE:
            break
        start += PAGE
    for key in out:
        out[key].sort()
    return out


def step_values(times: list[float], points: list[tuple[float, float]], digits: int = 1) -> list:
    """For each candle time (unix seconds, ascending or not), the latest score at or before it; None before the first."""
    if not points:
        return [None] * len(times)
    stamps = [p[0] for p in points]
    out = []
    for t in times:
        i = bisect.bisect_right(stamps, t) - 1
        out.append(None if i < 0 else round(points[i][1], digits))
    return out
