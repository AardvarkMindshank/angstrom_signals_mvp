"""Open positions onto the watchlist (29 Nov 2026): for members who turn it on in Trade Log › Manage, each asset held
on a connected platform (eToro, Binance, Coinbase) that isn't on their watchlist yet is added after the platform
updates. It only ever adds. An asset it added and the member then removed is never added again (the watchlist's own
remove records it: sql/2026-12-20_tradelog_autowatch.sql). Holdings MarketNavi doesn't follow, and any that don't fit
the plan's watchlist, are listed in Manage instead. One notification under the bell for what was added.

The worker runs this every pass (run_alerts.py); it reads only members who have it on, and only when their open
positions or their choice changed since the last time. Logs show counts only.
"""

from __future__ import annotations

from datetime import datetime, timezone

import i18n
import plans

ADDED = i18n.mark("Added to your watchlist from your open positions: {names}.")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _when(v) -> datetime | None:
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")) if v else None
    except ValueError:
        return None


def covered(supabase) -> dict:
    """asset key → (watchlist kind, id, name) for every asset MarketNavi follows."""
    from crypto_universe import coin_label

    out = {}
    for r in supabase.table("crypto_universe").select("coin_id,symbol,name").eq("included", True).execute().data or []:
        out[f"Crypto|{r['coin_id']}"] = ("crypto", r["coin_id"], coin_label(r.get("name") or "", r.get("symbol") or ""))
    for r in supabase.table("equity_universe").select("ticker,name").eq("included", True).execute().data or []:
        t = str(r["ticker"]).upper()
        out[f"Stock|{t}"] = ("equity", t, str(r.get("name") or t))
    return out


def plan_for(opened: list[dict], prefs: dict, choice: dict, known: dict, room: int | None) -> dict:
    """What to add for one member: {"crypto": {id: name}, "equity": {id: name}, "added_keys": [...], "names": [...],
    "uncovered": [names], "full": n}. Pure: the inputs are what the database holds."""
    watch = {"crypto": dict(prefs.get("crypto_watchlist") or {}), "equity": dict(prefs.get("stock_watchlist") or {})}
    skipped = set(choice.get("skipped") or [])
    out = {"crypto": {}, "equity": {}, "added_keys": [], "names": [], "uncovered": [], "full": 0}
    seen = set()
    count = len(watch["crypto"]) + len(watch["equity"])
    for o in opened:
        if o.get("copied") and not choice.get("include_copied"):
            continue
        key = o.get("asset_key")
        name = str(o.get("name") or o.get("symbol") or "").strip()
        if key in seen or (not key and name in seen):
            continue
        seen.add(key or name)
        hit = known.get(key) if key else None
        if not hit:
            if name and name not in out["uncovered"]:
                out["uncovered"].append(name)
            continue
        kind, aid, label = hit
        if aid in watch[kind] or key in skipped:
            continue
        if room is not None and count >= room:
            out["full"] += 1
            continue
        out[kind][aid] = label
        out["added_keys"].append(key)
        out["names"].append(label)
        count += 1
    out["uncovered"].sort()
    return out


def run(supabase, now: datetime | None = None) -> str:
    """The worker's step. Returns counts only."""
    now = now or _now()
    try:
        choices = supabase.table("tradelog_autowatch").select("*").eq("enabled", True).execute().data or []
    except Exception:                                   # before the SQL is run
        return "not set up"
    if not choices:
        return "0 members"
    known = None
    members = added = 0
    for choice in choices:
        uid = choice["user_id"]
        try:
            opened = (supabase.table("trade_open_positions").select("asset_key,name,symbol,copied,read_at")
                      .eq("user_id", uid).execute().data or [])
            last = _when((choice.get("last_report") or {}).get("at"))
            newest = max((_when(o.get("read_at")) for o in opened if o.get("read_at")), default=None)
            changed = _when(choice.get("updated_at"))
            if last and (newest is None or newest <= last) and (changed is None or changed <= last):
                continue                                # nothing new since the last look
            members += 1
            if known is None:
                known = covered(supabase)
            prefs = (supabase.table("user_preferences").select("crypto_watchlist,stock_watchlist,settings")
                     .eq("user_id", uid).limit(1).execute().data or [{}])[0]
            plan_rows = supabase.table("user_plans").select("plan").eq("user_id", uid).limit(1).execute().data or []
            plan = plans.normalise(plan_rows[0].get("plan") if plan_rows else None)
            room = plans.LIMITS[plan].get("watchlist")
            todo = plan_for(opened, prefs, choice, known, room)
            if todo["crypto"] or todo["equity"]:
                supabase.rpc("tradelog_autowatch_add", {"p_user": uid, "p_crypto": todo["crypto"],
                                                        "p_stock": todo["equity"],
                                                        "p_keys": todo["added_keys"]}).execute()
                lang = i18n.normalise((prefs.get("settings") or {}).get("language")) or i18n.BASE
                msg = i18n.translate(ADDED, lang, names=", ".join(todo["names"]))
                try:
                    supabase.table("user_notifications").insert({"user_id": uid, "alert_type": "autowatch",
                                                                 "asset_name": "", "message": msg}).execute()
                except Exception:
                    pass
                added += len(todo["added_keys"])
            prev = choice.get("last_report") or {}
            report = {"at": now.isoformat(), "uncovered": todo["uncovered"][:30], "full": todo["full"],
                      "added": todo["names"] or prev.get("added") or [],
                      "added_at": now.isoformat() if todo["names"] else prev.get("added_at")}
            supabase.table("tradelog_autowatch").update({"last_report": report}).eq("user_id", uid).execute()
        except Exception as exc:                        # one member's trouble never stops the others
            print(f"Watchlist from positions: one member skipped ({type(exc).__name__})")
    return f"{len(choices)} on, {members} checked, {added} assets added"
