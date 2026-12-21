"""📣 Share my trades (Angus, 21 Dec 2026; approved mock-up; trader and compliance reviews).

After each trade sync, a member who turned sharing on gets their new opens and closes on that connection posted to
the Social stream as trade posts (sentiment_comments rows with a `trade`, sql/2027-02-10_share_trades.sql). A % only,
never an amount or a price. The rules:
  - only real platforms (this runs from the Trade Log sync; the eToro demo never comes here), never copied trades,
    staking rewards or assets MarketNavi doesn't follow (no asset key: also a floor against tiny coins);
  - nothing opened before sharing was turned on (trade_share_state.since, set by the database from the switch);
  - every open and close once sharing is on: no picking (the page can't delete one post);
  - turned off with "finish them": only the closes of trades already shared still post;
  - several entries in one asset and direction in one sync are one post ("3 parts"); a later entry is "added to";
    part of a position closed while the rest stays open is "trimmed" (with roughly what share); a trade opened and
    closed between two syncs is "opened and closed";
  - each post says when the trade happened (the sync runs daily, so a post can be up to a day late);
  - the result is after costs (eToro's net profit; spot fees are netted when paired), with the price move in the
    trade's direction and the result as a share of the whole account.
Trades placed by MarketNavi itself (the future order service, docs/design/trade.md) must be left out before that
ships (compliance review): docs/backlog.md.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

REAL = ("etoro", "binance", "coinbase", "kraken")
SPOT = ("binance", "coinbase", "kraken")
HOW = {"take_profit": "tp", "stop_loss": "stop", "trailing_stop": "trail"}   # anything else: no label (not "by hand",
# which eToro's own closes would also look like: trader review)
SPOT_DUST = 10.0                          # dollars: less than this left of a coin counts as sold out
OPENS_PER_DAY = 20                        # a flood guard on opens (closes always post)


def _when(v) -> datetime | None:
    if not v:
        return None
    try:
        t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _f(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _minute(v) -> str:
    t = _when(v)
    return t.astimezone(timezone.utc).isoformat()[:16] if t else ""


def position_of(row: dict) -> str:
    """A position's identity: asset, direction and open time. Every piece of an eToro position keeps its open time
    whichever piece gets a new id when part of it is closed (trader review: not yet confirmed which), so the pieces
    are one position here. A spot holding is one position per coin while it is held (its open time moves as the
    oldest coins are sold first); it is retired when sold out, so buying the coin again is a new open."""
    asset, side = row.get("asset_key") or "", row.get("direction") or "long"
    if str(row.get("platform") or "") in SPOT:
        return f"{asset}|{side}|hold"
    return f"{asset}|{side}|{_minute(row.get('opened_at'))}"


open_key = position_of


def share_words(part: float) -> str:
    """Roughly how much of a position was closed, as a ratio (never an amount)."""
    return ("about a quarter" if part < 0.3 else "about a third" if part < 0.42 else "about half" if part < 0.6
            else "about two thirds" if part < 0.8 else "most of it")


def _base(row: dict, platform: str) -> dict:
    return {"key": row.get("asset_key"), "name": str(row.get("name") or row.get("symbol") or "")[:60],
            "symbol": str(row.get("symbol") or "")[:20], "spot": platform in SPOT}


def _hour(v) -> str:
    """When a trade happened, to the hour (security review: an exact time could match a public broker profile)."""
    t = _when(v)
    return t.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0).isoformat() if t else ""


def _body(t: dict) -> str:
    """The post's plain text (search, notifications): one line, under 160 characters."""
    side = "a short" if t["side"] == "short" else "a long"
    plain = t["side"] != "short" and (t.get("spot") or t.get("lev", 1) <= 1)
    name = t["name"]
    if t["action"] in ("open", "add"):
        verb = ("Bought more" if t["action"] == "add" else "Bought") if plain else \
               (f"Added to {side} in" if t["action"] == "add" else f"Opened {side} in")
        return f"{verb} {name}"[:160]
    pct = t["pct"]
    res = "flat" if abs(pct) < 0.05 else f"{'+' if pct >= 0 else '−'}{abs(pct):.1f}%"
    verb = {"trim": "Sold part of" if plain else f"Trimmed {side} in", "rest": "Sold the rest of" if plain else
            f"Closed the rest of {side} in", "roundtrip": "Bought and sold" if plain else
            f"Opened and closed {side} in"}.get(t["action"], "Sold" if plain else f"Closed {side} in")
    return f"{verb} {name}: {res}"[:160]


def plan(platform: str, sharing: bool, finishing: bool, since: datetime, open_rows: list[dict], trips: list[dict],
         log: list[dict], purposes: dict, account: float, now: datetime, opens_today: int = 0
         ) -> tuple[list[dict], list[dict], int, list[str]]:
    """What to post for one connection. Pure (tested on its own).
    Returns (posts, log rows, shared positions still open, spot positions sold out). A post is
    {asset_key, trade, keys: [(key, event)]}; each close is its own post (trader review: never blend a loss into a win)."""
    if platform not in REAL or not (sharing or finishing) or since is None:
        return [], [], 0, []
    opened_log = {r["position_key"]: r for r in log if r.get("event") == "open"}
    closed_log = [r for r in log if r.get("event") == "close"]
    closed_keys = {r["position_key"] for r in closed_log}
    live = [r for r in open_rows if not r.get("copied") and r.get("asset_key")]
    if platform in SPOT:                                     # a few dollars left after fees is not a holding (trader review)
        live = [r for r in live if _f(r.get("value_usd")) >= SPOT_DUST]
    live_pos: dict[str, list[dict]] = {}
    for r in live:
        live_pos.setdefault(position_of(r), []).append(r)
    posts, rows, retire = [], [], []

    # opens: new positions since sharing began, one post per asset and direction; more coins of a held spot coin
    if sharing:
        groups: dict[tuple, list] = {}
        for k, parts in live_pos.items():
            first = min(parts, key=lambda p: _when(p.get("opened_at")) or now)
            t = _when(first.get("opened_at"))
            # a spot holding's size is its cost from buys: coins moved in from a wallet carry none, so they are not
            # "bought" (trader review)
            units = sum(_f(p.get("invested_usd")) for p in parts) if platform in SPOT else sum(_f(p.get("units")) for p in parts)
            if k in opened_log:
                old = _f(opened_log[k].get("units"))
                if platform in SPOT and old > 0 and units > old * 1.05:      # bought more of a shared holding
                    groups.setdefault((first["asset_key"], first.get("direction") or "long", "add"), []).append((k, parts, units))
                continue
            if not t or t < since:
                continue
            groups.setdefault((first["asset_key"], first.get("direction") or "long", ""), []).append((k, parts, units))
        for (asset, side, more), items in groups.items():
            if opens_today >= OPENS_PER_DAY:
                break                                        # a flood guard (security review); closes always post
            parts = [p for _, ps, _ in items for p in ps]
            already = more or any(v.get("asset_key") == asset and v.get("direction") == side and k in live_pos
                                  for k, v in opened_log.items())
            lev = max(_f(p.get("leverage")) or 1 for p in parts)
            first = min(parts, key=lambda p: _when(p.get("opened_at")) or now)
            pur = next((purposes[str(p["position_id"])] for p in parts if str(p.get("position_id")) in purposes), None)
            trade = {**_base(first, platform), "action": "add" if already else "open", "side": side,
                     "lev": round(lev, 2), "at": _hour(now if more else first.get("opened_at"))}
            if len(items) > 1:
                trade["parts"] = len(items)
            if platform not in SPOT:                         # spot platforms don't tell us about stops
                trade["stop"] = all(p.get("stop_loss") for p in parts)
            if pur and pur.get("kind"):
                trade["purpose"] = {"kind": pur["kind"], "out": pur.get("out_days")}
            opens_today += 1
            posts.append({"asset_key": asset, "trade": trade, "keys": [(k, "open") for k, _, _ in items]})
            rows += [{"position_key": k, "event": "open", "asset_key": asset, "direction": side, "units": u,
                      "opened_at": (_when(min(ps, key=lambda p: _when(p.get("opened_at")) or now).get("opened_at")) or now).isoformat(),
                      "update": bool(more)} for k, ps, u in items]

    # closes: each closed piece is its own post, linked to its shared position by asset, direction and open time
    for t in sorted(trips, key=lambda x: _when(x.get("closed_at")) or now):
        closed, opened = _when(t.get("closed_at")), _when(t.get("opened_at"))
        if not closed or closed < since or t.get("copied") or t.get("reward") or not t.get("asset_key"):
            continue
        ckey = f"{t.get('position_id')}|{_minute(closed)}"
        if ckey in closed_keys:
            continue
        pkey = position_of(t)
        side = t.get("direction") or "long"
        linked = pkey in opened_log
        if not linked and (finishing or not sharing or not opened or opened < since):
            continue                                         # not shared when it opened: never shared at all
        inv, net = _f(t.get("invested_usd")), _f(t.get("net_result_usd"))
        # eToro folds a closed piece back into its position when both are read in one sync: take off what was
        # already posted for that position, so nothing is counted twice (trader review)
        earlier = [r for r in closed_log if r.get("position") == pkey] if int(t.get("parts") or 1) > 1 else []
        inv -= sum(_f(r.get("invested")) for r in earlier)
        net -= sum(_f(r.get("net")) for r in earlier)
        if inv <= 0:
            continue
        rest = live_pos.get(pkey, [])                        # the same position, still partly open
        if not linked:
            action = "roundtrip"
        elif rest:
            action = "trim"
        else:
            action = "rest" if any(r.get("position") == pkey for r in closed_log) or earlier else "close"
        entry, exit_ = _f(t.get("entry_price")), _f(t.get("exit_price"))
        sign = -1 if side == "short" else 1
        held = closed - opened if opened else timedelta(0)
        base = account - net                                 # the account before this result (trader review)
        trade = {**_base(t, platform), "action": action, "side": side, "lev": round(_f(t.get("leverage")) or 1, 2),
                 "pct": round(net / inv * 100, 1), "move": round(sign * (exit_ - entry) / entry * 100, 1) if entry > 0 and exit_ > 0 else 0.0,
                 "acct": round(net / base * 100, 1) if base > 0 else None, "at": _hour(closed)}
        if held < timedelta(days=1):
            trade["hours"] = max(1, round(held.total_seconds() / 3600))
        else:
            trade["days"] = round(held.total_seconds() / 86400)
        if platform not in SPOT and t.get("exit_kind") in HOW:
            trade["how"] = HOW[t["exit_kind"]]
        if action == "trim":
            left = sum(_f(r.get("invested_usd")) for r in rest)
            trade["share"] = share_words(inv / (inv + left) if inv + left else 1)
        posts.append({"asset_key": t["asset_key"], "trade": trade, "keys": [(ckey, "close")]})
        rows.append({"position_key": ckey, "event": "close", "asset_key": t["asset_key"], "direction": side,
                     "opened_at": opened.isoformat() if opened else None, "position": pkey, "net": net, "invested": inv})
        closed_log.append(rows[-1])
        if platform in SPOT and not rest and pkey in opened_log:
            retire.append(pkey)
        if platform in SPOT and rest and pkey in opened_log:  # what is left, so buying back reads as bought more
            rows.append({"position_key": pkey, "event": "open", "units": sum(_f(x.get("invested_usd")) for x in rest),
                         "update": True})
    if platform in SPOT:                                     # moved out to a wallet: no longer shared (no post)
        retire += [k for k in opened_log if k not in live_pos and k not in retire]
    for p in posts:
        p["trade"]["body"] = _body(p["trade"])
    posts.sort(key=lambda p: p["trade"]["at"])
    shared_live = {k for k in live_pos if k in opened_log} | {r["position_key"] for r in rows
                                                              if r["event"] == "open" and r["position_key"] in live_pos}
    return posts, rows, len(shared_live), sorted(set(retire))


def after_sync(supabase, conn: dict, now: datetime | None = None) -> int:
    """Post this connection's new opens and closes for a member who shares. Only after a sync that saved what is open
    now (trader review: stale open positions would mislabel closes). Never stops the sync; quietly skipped until the
    SQL is run. Counts only in the log (the repository is public)."""
    now = now or datetime.now(timezone.utc)
    try:
        if conn.get("platform") not in REAL:
            return 0
        uid, cid = conn["user_id"], conn["id"]
        st = supabase.table("trade_share_state").select("since,sharing,finishing,open_by").eq("user_id", uid) \
            .limit(1).execute().data or []
        if not st or not (st[0].get("sharing") or st[0].get("finishing")):
            return 0
        since = _when(st[0].get("since"))
        open_rows = supabase.table("trade_open_positions").select("*").eq("connection_id", cid).limit(2000).execute().data or []
        trips = supabase.table("trade_round_trips").select("*").eq("connection_id", cid) \
            .gte("closed_at", since.isoformat()).limit(2000).execute().data or []
        log = supabase.table("trade_share_log").select("position_key,event,asset_key,direction,opened_at,position,net,invested,units") \
            .eq("connection_id", cid).limit(5000).execute().data or []
        purposes = {str(r["position_id"]): r for r in supabase.table("trade_plans").select("position_id,kind,out_days")
                    .eq("connection_id", cid).limit(2000).execute().data or []}
        got = supabase.table("trade_connections").select("cash_usd").eq("id", cid).limit(1).execute().data or []
        account = _f(got[0].get("cash_usd") if got else 0) + sum(_f(r.get("value_usd")) for r in open_rows)
        day = supabase.table("trade_share_log").select("position_key").eq("user_id", uid).eq("event", "open") \
            .gte("posted_at", (now - timedelta(days=1)).isoformat()).limit(100).execute().data or []
        posts, rows, open_now, retire = plan(conn["platform"], bool(st[0].get("sharing")), bool(st[0].get("finishing")),
                                             since, open_rows, trips, log, purposes, account, now, len(day))
        by_key = {}
        for r in rows:
            by_key.setdefault((r["position_key"], r["event"]), r)
        n = 0
        for i, p in enumerate(posts):
            # claim the log rows first, so an overlapping sync can't post the same trade twice (security review)
            fresh = []
            for k, ev in p["keys"]:
                r = {key: v for key, v in by_key[(k, ev)].items() if key != "update"}
                row = {**r, "user_id": uid, "connection_id": cid, "posted_at": now.isoformat()}
                if by_key[(k, ev)].get("update"):                # more coins of a shared holding: claimed by its new size
                    got = supabase.table("trade_share_log").update({"units": r.get("units"), "posted_at": now.isoformat()}) \
                        .eq("connection_id", cid).eq("position_key", k).eq("event", ev).lt("units", r.get("units")).execute().data or []
                    if got:
                        fresh.append(k)
                    continue
                made = supabase.table("trade_share_log").upsert(row, on_conflict="connection_id,position_key,event",
                                                                ignore_duplicates=True).execute().data or []
                if made:
                    fresh.append(k)
            if not fresh:
                continue
            again = supabase.table("trade_share_state").select("sharing,finishing").eq("user_id", uid).limit(1).execute().data or []
            if not again or not (again[0].get("sharing") or again[0].get("finishing")):
                for k in fresh:                                  # turned off (or hidden) meanwhile: nothing more
                    supabase.table("trade_share_log").delete().eq("connection_id", cid).eq("position_key", k).is_("comment_id", "null").execute()
                break
            t = p["trade"]
            body = t.pop("body")
            try:
                got = supabase.table("sentiment_comments").insert({
                "user_id": uid, "asset_key": p["asset_key"], "body": body, "trade": t,
                # a trade post isn't about a news reading; its own time keeps it apart from the member's comments
                "sentiment_at": (now + timedelta(microseconds=i + 1)).isoformat()}).execute().data or []
            except Exception:
                got = []
            if not got:                                          # not posted: free the claims so the next sync tries again
                for k, ev in p["keys"]:
                    if not by_key[(k, ev)].get("update"):
                        supabase.table("trade_share_log").delete().eq("connection_id", cid).eq("position_key", k) \
                            .eq("event", ev).is_("comment_id", "null").execute()
                continue
            if got:
                for k in fresh:
                    supabase.table("trade_share_log").update({"comment_id": got[0].get("id")}).eq("connection_id", cid) \
                        .eq("position_key", k).execute()
                n += 1
        for r in rows:                                            # a spot holding's new size after part of it was sold
            if r.get("update") and not any(p["keys"] == [(r["position_key"], "open")] for p in posts):
                supabase.table("trade_share_log").update({"units": r.get("units")}).eq("connection_id", cid) \
                    .eq("position_key", r["position_key"]).eq("event", "open").execute()
        for k in retire:                                          # a spot holding sold out: buying again is a new open
            supabase.table("trade_share_log").delete().eq("connection_id", cid).eq("position_key", k).eq("event", "open").execute()
        by = dict(st[0].get("open_by") or {})
        by[str(cid)] = open_now                                   # each connection's count; the card shows the total
        upd = {"open_by": by, "open_now": sum(int(v or 0) for v in by.values()), "updated_at": now.isoformat()}
        if st[0].get("finishing") and not st[0].get("sharing") and upd["open_now"] == 0:
            upd["finishing"] = False                               # the last shared trade has closed
        supabase.table("trade_share_state").update(upd).eq("user_id", uid).execute()
        if n:
            print(f"Shared trades: {n} post(s)")
        return n
    except Exception as exc:
        print(f"Shared trades skipped: {type(exc).__name__}")
        return 0
