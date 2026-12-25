"""One way to read the crypto Fear & Greed index (alternative.me; data review step 7, 25 Dec 2026). There were three."""
from __future__ import annotations

from datetime import datetime, timezone

URL = "https://api.alternative.me/fng/"


def read(limit: int = 2, get=None, timeout: float = 15) -> list[dict]:
    """[{day, value, label}], newest first. limit 0: the whole history. Raises when it can't be read or is empty."""
    if get is None:
        import requests

        get = requests.get
    r = get(URL, params={"limit": limit, "format": "json"}, timeout=timeout)
    r.raise_for_status()
    out = []
    for d in r.json().get("data") or []:
        try:
            day = datetime.fromtimestamp(int(d["timestamp"]), timezone.utc).date().isoformat()
            out.append({"day": day, "value": float(d["value"]), "label": str(d.get("value_classification") or "").strip()})
        except (KeyError, TypeError, ValueError):
            continue
    if not out:
        raise RuntimeError("Fear & Greed came back empty")
    return sorted(out, key=lambda d: d["day"], reverse=True)
