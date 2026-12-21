"""🎫 A trade's purpose on every platform (Angus, 21 Dec 2026: "everything must work with all connected platforms").

After the Trade log reads a platform's open positions (tradelog_sync._save_open), for that connection:

1. link_prepared: a plan saved from the trade ticket for a real account (status "prepared") is linked to the new
   positions it was for: the same asset and side, an entry within a day's range of the planned orders, opened from
   10 minutes before the plan was saved up to 3 days after (14 for a long-term plan), until the plan's total is
   used. The plan's purpose fills the Journal (trade_plans), so the member doesn't answer the questions twice. A
   prepared plan nobody opened turns "expired" after that window.
2. nudge: a position opened in the last 3 days that has no purpose gets one reminder (user_notifications, alert type
   "trade"), opening the Journal's purpose sheet for it. Copied positions (copy trading) are left out. One per
   position, ever (trade_purpose_nudges).

Logs show counts only.
"""
from __future__ import annotations

from datetime import datetime, timedelta

LINK_EARLY = timedelta(minutes=10)
LINK_DAYS = timedelta(days=14)
LINK_SWING = timedelta(days=3)
NUDGE_DAYS = timedelta(days=3)


def _when(v) -> datetime | None:
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")) if v else None
    except ValueError:
        return None


def match(plans: list[dict], rows: list[dict], taken: set[str]) -> list[tuple[dict, list[dict]]]:
    """(plan, positions) pairs. A plan takes the new positions of its asset and side opened after it was saved (within
    3 days for a swing plan, 14 for long-term), whose entry is within a day's range of the planned orders, until the
    plan's total is used: each part placed by hand. Pure (tested on its own)."""
    out, used = [], set(taken)
    for plan in sorted(plans, key=lambda p: str(p.get("created_at"))):
        made = _when(plan.get("created_at"))
        if not made:
            continue
        p = plan.get("plan") or {}
        prices = [float(o["price"]) for o in p.get("orders") or [] if o.get("price")]
        if not prices:
            continue
        rng = float((p.get("page") or {}).get("atr") or 0) or max(prices) * 0.03
        lo, hi = min(prices) - rng, max(prices) + rng
        window = LINK_DAYS if plan.get("style") == "long" else LINK_SWING
        hits = sorted((r for r in rows if r.get("asset_key") == plan.get("asset_key") and r.get("direction") == plan.get("side")
                       and str(r.get("position_id")) not in used and _when(r.get("opened_at"))
                       and made - LINK_EARLY <= _when(r["opened_at"]) <= made + window
                       and (not r.get("entry_price") or lo <= float(r["entry_price"]) <= hi)),
                      key=lambda r: str(r.get("opened_at")))
        mine = {str(q) for q in (plan.get("links") or {}).get("positions") or []}
        total = sum(float(r.get("invested_usd") or 0) * float(r.get("leverage") or 1) for r in rows if str(r.get("position_id")) in mine)
        take, room = [], float(p.get("total") or 0) * 0.95       # the plan counts as filled at 95% of its total
        for r in hits:
            if (take or mine) and room and total >= room:
                break
            take.append(r)
            total += float(r.get("invested_usd") or 0) * float(r.get("leverage") or 1)
        if take:
            used.update(str(r["position_id"]) for r in take)
            out.append((plan, take))
    return out


def journal_row(plan: dict, conn: dict, pos: dict) -> dict | None:
    """The Journal's purpose row (sql/2026-12-25_trade_plans.sql) from a ticket plan, or None without a purpose."""
    p = plan.get("plan") or {}
    pur = p.get("purpose") or {}
    if not pur.get("kind"):
        return None
    stops = [o.get("stop") for o in p.get("orders") or [] if o.get("stop")]
    return {"user_id": conn["user_id"], "connection_id": conn["id"], "position_id": str(pos["position_id"])[:40],
            "kind": pur["kind"], "take_profit": p.get("tp1"), "stop": stops[0] if stops else None,
            "out_days": pur.get("out_days"), "sure": pur.get("sure"), "why": str(pur.get("why") or "")[:1000]}


def link_prepared(supabase, conn: dict, rows: list[dict], now: datetime) -> int:
    plans = supabase.table("trade_ticket_plans").select("id,user_id,status,created_at,asset_key,side,style,plan,links") \
        .eq("connection_id", conn["id"]).eq("user_id", conn["user_id"]).in_("status", ["prepared", "open"]).limit(50).execute().data or []
    window = lambda p: LINK_DAYS if p.get("style") == "long" else LINK_SWING
    plans = [p for p in plans if p.get("user_id") == conn["user_id"]          # only ever the connection owner's own
             and (p.get("status") == "prepared"                                # an open one still takes parts placed later
                  or (_when(p.get("created_at")) and now - _when(p["created_at"]) <= window(p) + LINK_EARLY))]
    if not plans:
        return 0
    linked = supabase.table("trade_ticket_plans").select("links").eq("connection_id", conn["id"]) \
        .in_("status", ["open", "done"]).limit(500).execute().data or []        # positions already some plan's
    taken = {str(q) for r in linked for q in (r.get("links") or {}).get("positions") or []}
    n = 0
    got = match(plans, rows, taken)
    for plan, poss in got:
        links = {"orders": [], **dict(plan.get("links") or {})}
        links["positions"] = sorted({*(str(q) for q in links.get("positions") or []), *(str(p["position_id"]) for p in poss)})
        supabase.table("trade_ticket_plans").update({"links": links, "status": "open"}).eq("id", plan["id"]).execute()
        for pos in poss:
            row = journal_row(plan, conn, pos)
            if not row:
                continue
            # never over a purpose the member set themselves (a duplicate is ignored, not overwritten)
            supabase.table("trade_plans").upsert(row, on_conflict="user_id,connection_id,position_id", ignore_duplicates=True).execute()
        n += 1
    for plan in [p for p in plans if p.get("status") == "prepared"]:    # nobody opened it: expired after its window
        made = _when(plan.get("created_at"))
        if made and now - made > (LINK_DAYS if plan.get("style") == "long" else LINK_SWING) and plan["id"] not in {p["id"] for p, _ in got}:
            supabase.table("trade_ticket_plans").update({"status": "expired"}).eq("id", plan["id"]).eq("status", "prepared").execute()
    return n


def due(rows: list[dict], have: set[str], sent: set[str], now: datetime) -> list[dict]:
    """Positions that need the one reminder. Pure (tested on its own)."""
    return [r for r in rows if str(r.get("position_id")) not in have and str(r.get("position_id")) not in sent
            and not r.get("copied") and _when(r.get("opened_at")) and now - _when(r["opened_at"]) <= NUDGE_DAYS]


def nudge(supabase, conn: dict, rows: list[dict], now: datetime) -> int:
    if not rows:
        return 0
    have = {str(r["position_id"]) for r in supabase.table("trade_plans").select("position_id")
            .eq("connection_id", conn["id"]).limit(2000).execute().data or []}
    sent = {str(r["position_id"]) for r in supabase.table("trade_purpose_nudges").select("position_id")
            .eq("connection_id", conn["id"]).limit(5000).execute().data or []}
    n = 0
    for r in due(rows, have, sent, now)[:10]:
        pid = str(r["position_id"])[:40]
        supabase.table("trade_purpose_nudges").insert({"user_id": conn["user_id"], "connection_id": conn["id"],
                                                       "position_id": pid}).execute()
        name = (r.get("name") or r.get("symbol") or "")[:60]
        side = "long" if r.get("direction") == "long" else "short"
        supabase.table("user_notifications").insert({
            "user_id": conn["user_id"], "alert_type": "trade", "asset_name": name,
            "asset_symbol": f"purpose:{conn['id']}:{pid}",
            "message": f"New {side} position in {name} with no purpose. Add one while it's fresh: what it's for, why, "
                       "and your exits."}).execute()
        n += 1
    return n


def after_sync(supabase, conn: dict, rows: list[dict], now: datetime) -> None:
    """Both steps for one connection; never stops the sync. Quietly skipped until the SQL is run."""
    try:
        linked = link_prepared(supabase, conn, rows, now)
        nudged = nudge(supabase, conn, rows, now)
        if linked or nudged:
            print(f"Trade Log purposes: {linked} plan(s) linked, {nudged} reminder(s)")
    except Exception as exc:
        print(f"Trade Log purposes skipped: {type(exc).__name__}")
