"""📏 How much each 5-minute worker run asks of the database (29 Nov 2026: Supabase's free plan counts egress, the
data sent back, and log ingestion, one log line per request). The worker's database client gets a hook that counts the
requests and the bytes sent back per table (or rpc); at the end of the run one summary line is printed. Table names and
totals only: never any row or member data.
"""

from __future__ import annotations

import atexit
import re
from collections import defaultdict

_seen: dict = defaultdict(lambda: [0, 0])          # "table" -> [requests, bytes]


def _name(url: str) -> str:
    m = re.search(r"/rest/v1/(rpc/)?([A-Za-z0-9_]+)", url)
    return (("rpc " if m.group(1) else "") + m.group(2)) if m else "other"


def record(url: str, size: int, method: str = "GET") -> None:
    verb = {"GET": "read", "HEAD": "read", "POST": "write", "PATCH": "write", "PUT": "write", "DELETE": "write"}.get(str(method).upper(), "read")
    name = _name(str(url))
    row = _seen[name if name.startswith("rpc ") or verb == "read" else f"{name} ({verb})"]
    row[0] += 1
    row[1] += int(size or 0)


def summary(top: int = 12) -> str:
    if not _seen:
        return "Database use this run: no requests"
    reqs = sum(r[0] for r in _seen.values())
    size = sum(r[1] for r in _seen.values())
    rows = sorted(_seen.items(), key=lambda kv: -kv[1][1])[:top]
    parts = ", ".join(f"{k} {v[0]}× {v[1] / 1024:.0f} KB" for k, v in rows)
    busiest = ", ".join(f"{k} {v[0]}×" for k, v in sorted(_seen.items(), key=lambda kv: -kv[1][0])[:top])
    return (f"Database use this run: {reqs} requests, {size / 1024 / 1024:.2f} MB back. Largest: {parts}. "
            f"Most requests: {busiest}")


def install(client) -> None:
    """Count every request the client's database session makes, and print the summary when the run ends."""
    try:
        session = client.postgrest.session

        def hook(response):
            try:
                response.read()
                record(response.request.url, len(response.content or b""), response.request.method)
            except Exception:
                pass

        session.event_hooks.setdefault("response", []).append(hook)
        atexit.register(lambda: print(summary(), flush=True))
    except Exception as exc:              # the meter never gets in the way of the run
        print(f"Usage meter not installed: {type(exc).__name__}")
