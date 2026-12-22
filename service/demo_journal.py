"""🧪 Demo trades in the Journal (Angus, 21 Dec 2026). Reads the member's eToro DEMO account (closed trades from
eToro's demo trade history, open positions from the demo portfolio) with their demo key, and saves them in
demo_round_trips and demo_open_positions (sql/2027-02-06_demo_journal.sql): tables of their own, so demo trades can
never mix into real results, stats, alerts or George. Rows are built by the same code as the real Trade Log's
(tradelog.etoro_round_trips, etoro_open_positions). Counts only in logs."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from service import etoro_demo as lab

HISTORY = "/v1/trading/info/trade/demo/history"     # eToro's demo trade history (a year at most per window)
PAGE_SIZE = 100
MAX_PAGES = 30
MIN_GAP_SECONDS = 60                                  # a second press within a minute reuses the last read


def _get(keys: dict, path: str, params: dict) -> object:
    status, data, _ = lab._call("GET", path, keys, params=params)
    lab._check(status, data)
    if status != 200:
        raise lab.LabError(f"etoro_{status}", 502)
    return data


def _closed(keys: dict, now: datetime) -> list[dict]:
    """Every demo trade closed in the last year (eToro's window is under a year), all pages."""
    import tradelog

    since = (now - timedelta(days=364)).strftime("%Y-%m-%d")
    out, seen = [], set()
    for page in range(1, MAX_PAGES + 1):
        batch = [b for b in tradelog._items(_get(keys, HISTORY, {"minDate": since, "page": page, "pageSize": PAGE_SIZE}))
                 if isinstance(b, dict)]
        new = [b for b in batch if tradelog._pid(b) not in seen]
        if not new:
            break
        seen.update(tradelog._pid(b) for b in new)
        out += new
    return out


def _instruments(keys: dict, ids) -> tuple[dict, dict]:
    """eToro's names and types for these instruments, as the real Trade Log reads them."""
    ids = sorted({int(i) for i in ids if i is not None})
    found: dict[int, dict] = {}
    for start in range(0, len(ids), 50):
        body = _get(keys, lab.INSTRUMENTS, {"instrumentIds": ",".join(map(str, ids[start:start + 50]))})
        for item in (body or {}).get("instrumentDisplayDatas") or []:
            if isinstance(item, dict) and item.get("instrumentID") is not None:
                found[int(item["instrumentID"])] = item
    types = {}
    if ids:
        body = _get(keys, lab.TYPES, {})
        types = {int(t["instrumentTypeID"]): str(t.get("instrumentTypeDescription") or "")
                 for t in (body or {}).get("instrumentTypes") or [] if isinstance(t, dict) and "instrumentTypeID" in t}
    return found, types


def sync(user_id: str) -> dict:
    """Read the demo account into the Journal now. Returns counts: {"closed", "open", "at"}."""
    import tradelog
    import tradelog_sync

    db = lab._db()
    now = datetime.now(timezone.utc)
    try:
        last = (db.table("demo_trade_keys").select("journal_synced_at").eq("user_id", user_id).limit(1).execute().data or [{}])[0]
    except Exception:
        last = {}
    when = tradelog._when(last.get("journal_synced_at"))
    if when and (now - when).total_seconds() < MIN_GAP_SECONDS:
        return {"closed": None, "open": None, "at": when.isoformat(), "recent": True}
    keys = lab.keys_for(user_id)
    try:
        closed = _closed(keys, now)
        positions = [p for p in lab.portfolio(user_id)["positions"] if isinstance(p, dict)]
        ids = {p.get("instrumentId") or p.get("instrumentID") for p in closed} | {p.get("instrumentID") for p in positions}
        ids.discard(None)
        instruments, types = _instruments(keys, ids)
    finally:
        keys = None
    keys_map = tradelog_sync.asset_keys_for(db, instruments, types)
    trips = tradelog.etoro_round_trips(closed, instruments, types, keys_map)
    rows = [{**t, "user_id": user_id, "connection_id": None} for t in trips]
    for start in range(0, len(rows), 200):
        db.table("demo_round_trips").upsert(rows[start:start + 200], on_conflict="user_id,position_id").execute()
    opens = [{**r, "user_id": user_id, "connection_id": None, "read_at": now.isoformat()}
             for r in tradelog.etoro_open_positions(positions, instruments, types, keys_map)]
    db.table("demo_open_positions").delete().eq("user_id", user_id).execute()
    for start in range(0, len(opens), 200):
        tradelog_sync.insert_without_missing(db, "demo_open_positions", opens[start:start + 200], ("take_profit",))
    db.table("demo_trade_keys").update({"journal_synced_at": now.isoformat()}).eq("user_id", user_id).execute()
    print(f"demo journal: {len(rows)} closed, {len(opens)} open", flush=True)
    return {"closed": len(rows), "open": len(opens), "at": now.isoformat()}


_OPEN: dict = {}                                       # user id → (read at, summary): one read per 45 seconds
OPEN_TTL = 45


def open_summary(user_id: str) -> dict | None:
    """⛵ What is open on the member's demo account now, in the shape of the Trade Log's Open now
    (tradelog_insights.open_now), for the Trade page and an asset's "Your trades" (Angus, 21 Dec 2026). Reads the demo
    portfolio only (not the trade history), nothing is saved."""
    import time

    import tradelog
    import tradelog_insights
    import tradelog_sync

    got = _OPEN.get(user_id)
    if got and time.monotonic() - got[0] < OPEN_TTL:
        return got[1]
    db = lab._db()
    pf = lab.portfolio(user_id)
    positions = [p for p in pf["positions"] if isinstance(p, dict)]
    keys = lab.keys_for(user_id)
    try:
        instruments, types = _instruments(keys, {p.get("instrumentID") for p in positions} - {None})
    finally:
        keys = None
    rows = tradelog.etoro_open_positions(positions, instruments, types, tradelog_sync.asset_keys_for(db, instruments, types))
    try:
        regimes = tradelog_sync.Inputs(db, None).latest_many({r.get("asset_key") for r in rows})
    except Exception:
        regimes = {}
    now = datetime.now(timezone.utc).isoformat()
    try:
        cash = float(pf.get("credit") or 0)
    except (TypeError, ValueError):
        cash = 0.0
    out = tradelog_insights.open_now(rows, [{"cash_usd": cash, "portfolio_at": now}], regimes)
    if out:
        for r in out["rows"]:                         # since when (an asset page's row says it)
            r["since"] = min((p.get("opened_at") for p in rows if p.get("name") == r["name"] and p.get("opened_at")), default=None)
    for k in [k for k, v in _OPEN.items() if time.monotonic() - v[0] >= OPEN_TTL]:
        _OPEN.pop(k, None)                            # nothing kept past its 45 seconds
    _OPEN[user_id] = (time.monotonic(), out)
    return out
