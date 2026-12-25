"""One way to read a FRED series (data review step 7, 25 Dec 2026): the official service with our key, then FRED's public
CSV. There were three loaders: the Tides asked only the CSV and lost a reading when it failed; the drivers asked only the
service.

An error carries the series and the status code, never the address: the address holds the key. First-release (ALFRED)
reads stay in tides_history.py: they ask a different question.
"""
from __future__ import annotations

import os

SERVICE = "https://api.stlouisfed.org/fred/series/observations"
CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv"
ROUTES: dict[str, str] = {}          # series -> "service" or "csv", as last answered in this process


class FredError(RuntimeError):
    pass


def request(get, url: str, series_id: str, timeout: float, params: dict):
    """The answer, or FredError without the address (requests quotes the whole address, key included)."""
    try:
        r = get(url, timeout=timeout, params=params)
        status = getattr(r, "status_code", 200)
    except Exception as exc:
        raise FredError(f"{series_id}: {type(exc).__name__}") from None
    if status != 200:
        raise FredError(f"{series_id}: status {status}")
    return r


def _values(pairs) -> list[tuple[str, float]]:
    out = []
    for day, raw in pairs:
        try:
            value = float(raw)                       # a missing value is "."
        except (TypeError, ValueError):
            continue
        if day and value == value:
            out.append((str(day).strip(), value))
    return sorted(out)


def series(series_id: str, start: str | None = None, *, newest: int | None = None, key: str | None = None, get=None,
           timeout: float = 20) -> list[tuple[str, float]]:
    """[(day, value)], oldest first, blanks left out. newest: only the last few. Raises FredError when neither route
    gives a value."""
    if get is None:
        import requests

        get = requests.get
    key = os.environ.get("FRED_API_KEY", "") if key is None else key
    why = "no key"
    if key:
        params = {"series_id": series_id, "api_key": key, "file_type": "json"}
        if start:
            params["observation_start"] = start
        if newest:
            params.update(sort_order="desc", limit=newest + 6)          # room for blank days
        try:
            r = request(get, SERVICE, series_id, timeout, params)
            try:
                rows = _values((o.get("date"), o.get("value")) for o in r.json().get("observations") or [])
            except (ValueError, AttributeError):
                rows = []
            if rows:
                ROUTES[series_id] = "service"
                return rows[-newest:] if newest else rows
            why = "no values"
        except FredError as exc:
            why = str(exc).split(": ", 1)[-1]
    try:
        text = request(get, CSV, series_id, timeout, {"id": series_id}).text
    except FredError as exc:
        raise FredError(f"{series_id}: service {why}; CSV {str(exc).split(': ', 1)[-1]}") from None
    rows = _values(line.split(",")[:2] for line in text.splitlines()[1:] if "," in line)
    rows = [r for r in rows if len(r[0]) == 10 and r[0][:4].isdigit() and (not start or r[0] >= start)]
    if not rows:
        raise FredError(f"{series_id}: service {why}; CSV had no values")
    ROUTES[series_id] = "csv"
    return rows[-newest:] if newest else rows
