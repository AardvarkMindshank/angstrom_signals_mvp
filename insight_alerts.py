"""🔔 Alerts from the asset insights (6 Dec 2026, mock-ups 10 and 12 of "New asset insights"), for the assets on a
member's watchlists and in their open positions:

- analyst:  an upgrade or downgrade in the last 2 days, or three or more price-target changes the same way in a week
            (Settings → Alerts → Company events; on unless switched off);
- insider:  a cluster buy, two or more insiders buying on the open market within 14 days, the newest in the last 10
            days (on unless switched off);
- crowding: a coin's futures crowd strongly one-sided, the Crowding reading at +60 or above (longs crowded) or −60
            or below (shorts crowded) (off unless switched on; the stored row runs the other way, see service/crowding.py);
- split:    a share split or reverse split in the last 3 days, so a jump in the price isn't mistaken for a move (always;
            the "moved with no news" alert skips those days).

At most one of each kind per asset a day (the key holds the asset and the day). Facts from asset_insights and
crowding_hourly, never advice. Prints counts only.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import i18n
from i18n import t

TYPES = ("analyst", "insider", "crowding", "split")


def prefs(settings) -> dict:
    s = settings if isinstance(settings, dict) else {}
    return {"analyst": s.get("analyst_alerts") is not False, "insider": s.get("insider_alerts") is not False,
            "crowding": s.get("crowding_alerts") is True, "split": True}


def _d(v) -> date | None:
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def analyst_news(ins: dict, today: date) -> dict | None:
    a = (ins or {}).get("analysts") or {}
    acts = [x for x in a.get("actions") or [] if _d(x.get("date"))]
    recent = [x for x in acts if (today - _d(x["date"])).days <= 2 and x.get("action") in ("up", "down")]
    week = [x for x in acts if (today - _d(x["date"])).days <= 7]
    moves = [(x["pt"] / x["prior_pt"] - 1) * 100 for x in week if x.get("pt") and x.get("prior_pt")]
    ups, downs = sum(1 for m in moves if m > 0), sum(1 for m in moves if m < 0)
    avg = sum(moves) / len(moves) if moves else None
    tgt, price = (a.get("target") or {}).get("mean"), ((ins or {}).get("range52") or {}).get("price")
    room = (tgt / price - 1) * 100 if tgt and price else None
    if recent:
        newest = max(recent, key=lambda x: x["date"])
        return {"way": newest["action"], "to": newest.get("to"), "count": sum(1 for x in week if x.get("action") == newest["action"]),
                "avg": avg, "target": tgt, "room": room, "day": newest["date"]}
    if max(ups, downs) >= 3 and avg is not None and abs(avg) >= 3:
        return {"way": "targets_up" if ups > downs else "targets_down", "count": max(ups, downs), "avg": avg, "target": tgt,
                "room": room, "day": max(x["date"] for x in week)}
    return None


def analyst_message(sym: str, n: dict, momentum) -> str:
    tail = ""
    if n.get("avg") is not None and n.get("target"):
        tail = " " + t("The average target moved {chg} to ${tgt} ({room} from here).", chg=f"{n['avg']:+.1f}%",
                       tgt=f"{n['target']:,.2f}", room=f"{n['room']:+.0f}%" if n.get("room") is not None else "—")
    if momentum is not None:
        tail += " " + t("Analyst momentum {v}.", v=f"{momentum:+d}")
    if n["way"] in ("up", "down") and n.get("to"):
        msg = (t("{sym}: upgraded to {to}; {n} upgrades this week.", sym=sym, to=n["to"], n=n["count"]) if n["way"] == "up"
               else t("{sym}: downgraded to {to}; {n} downgrades this week.", sym=sym, to=n["to"], n=n["count"]))
    elif n["way"] == "up":
        msg = t("{sym}: upgraded; {n} upgrades this week.", sym=sym, n=n["count"])
    elif n["way"] == "down":
        msg = t("{sym}: downgraded; {n} downgrades this week.", sym=sym, n=n["count"])
    elif n["way"] == "targets_up":
        msg = t("{sym}: {n} analysts raised their price targets this week.", sym=sym, n=n["count"])
    else:
        msg = t("{sym}: {n} analysts cut their price targets this week.", sym=sym, n=n["count"])
    return msg + tail


def cluster(insiders: list, today: date) -> dict | None:
    """The newest cluster buy (two or more insiders within 14 days), if its last buy is in the last 10 days."""
    buys = sorted((i for i in insiders or [] if i.get("kind") == "buy" and _d(i.get("date"))), key=lambda i: i["date"], reverse=True)
    if not buys or (today - _d(buys[0]["date"])).days > 10:
        return None
    end = _d(buys[0]["date"])
    run = [b for b in buys if 0 <= (end - _d(b["date"])).days <= 14]
    people = {b.get("name") for b in run}
    if len(people) < 2:
        return None
    since = end - timedelta(days=730)
    before = [b for b in buys if _d(b["date"]) < end - timedelta(days=14) and _d(b["date"]) >= since]
    return {"people": len(people), "value": sum(b.get("value") or 0 for b in run), "day": end.isoformat(),
            "days": (end - min(_d(b["date"]) for b in run)).days + 1, "rare": not before}


def insider_message(sym: str, c: dict) -> str:
    money = f"${c['value'] / 1e6:.1f}M" if c["value"] >= 1e6 else f"${c['value'] / 1e3:.0f}K"
    msg = t("{sym}: {n} insiders bought {v} on the open market in {d} days.", sym=sym, n=c["people"], v=money, d=c["days"])
    return msg + (" " + t("Insiders hadn't bought this stock in 2 years.") if c["rare"] else "")


def recent_split(ins: dict, today: date) -> dict | None:
    for s in reversed((ins or {}).get("splits") or []):
        d = _d(s.get("date"))
        if d and 0 <= (today - d).days <= 3 and s.get("ratio"):
            return {"day": d.isoformat(), "ratio": float(s["ratio"])}
    return None


def split_words(ratio: float) -> str:
    if ratio >= 1:
        return t("{a}-for-1 split", a=f"{ratio:g}")
    return t("1-for-{b} reverse split", b=f"{1 / ratio:g}")


def split_message(sym: str, s: dict) -> str:
    if s["ratio"] >= 1:
        return t("{sym}: a {what}. Each share became {a}, so the price fell to about 1/{a} of what it was, because of the "
                 "split, not trading.", sym=sym, what=split_words(s["ratio"]), a=f"{s['ratio']:g}")
    return t("{sym}: a {what}. Every {b} shares became one, so the price rose about {b}-fold, because of the split, not "
             "trading.", sym=sym, what=split_words(s["ratio"]), b=f"{1 / s['ratio']:g}")


def crowd_message(sym: str, row: dict) -> str:
    p = round(float(row["all_long"]) * 100)
    tp = row.get("top_position_long")
    q = round(float(tp) * 100) if tp is not None else None
    v = -int(row["crowding"])                   # shown as the signal reads it: + = longs crowded (13 Dec 2026)
    if v >= 0:
        msg = (t("{sym}: longs crowded. {p}% of futures accounts are long while top traders' money is {q}% long.", sym=sym, p=p, q=q)
               if q is not None else t("{sym}: longs crowded. {p}% of futures accounts are long.", sym=sym, p=p))
    else:
        msg = (t("{sym}: shorts crowded. Only {p}% of futures accounts are long while top traders' money is {q}% long.", sym=sym, p=p, q=q)
               if q is not None else t("{sym}: shorts crowded. Only {p}% of futures accounts are long.", sym=sym, p=p))
    return msg + " " + t("Crowding {v}.", v=f"{v:+d}".replace("-", "−"))   # a true minus sign, as on the card


def run(db, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    today = now.date()
    users = db.table("user_preferences").select("user_id,settings,stock_watchlist,crypto_watchlist").execute().data or []
    held: dict[str, set] = {}
    try:
        for p in db.table("trade_open_positions").select("user_id,asset_key,copied").execute().data or []:
            if not p.get("copied") and p.get("asset_key"):
                held.setdefault(str(p["user_id"]), set()).add(str(p["asset_key"]))
    except Exception:
        pass
    wanted: dict[str, set] = {}
    for u in users:
        uid = str(u["user_id"])
        keys = {f"Stock|{str(x).upper()}" for x in (u.get("stock_watchlist") or {})} | \
               {f"Crypto|{str(x).lower()}" for x in (u.get("crypto_watchlist") or {})} | held.get(uid, set())
        if keys:
            wanted[uid] = keys
    every = sorted(set().union(*wanted.values())) if wanted else []
    if not every:
        return "no watched assets"
    ins: dict[str, dict] = {}
    for i in range(0, len(every), 100):
        for r in (db.table("asset_insights").select("asset_key,data").in_("asset_key", every[i:i + 100]).execute().data or []):
            ins[r["asset_key"]] = r.get("data") or {}
    found: dict[str, list] = {}          # asset key -> [(kind, key, message builder)]
    for k, d in ins.items():
        sym = k.split("|", 1)[1]
        if k.startswith("Stock|"):
            n = analyst_news(d, today)
            if n:
                found.setdefault(k, []).append(("analyst", f"analyst:{sym}:{n['day']}", lambda s=sym, n=n, d=d:
                                                analyst_message(s, n, (d.get("readings") or {}).get("analyst_momentum"))))
            c = cluster(d.get("insiders") or [], today)
            if c:
                found.setdefault(k, []).append(("insider", f"insider:{sym}:{c['day']}", lambda s=sym, c=c: insider_message(s, c)))
            s = recent_split(d, today)
            if s:
                found.setdefault(k, []).append(("split", f"split:{sym}:{s['day']}", lambda s_=sym, s=s: split_message(s_, s)))
    coins = [k for k in every if k.startswith("Crypto|")]
    if coins:
        from service.crowding import COINS
        for k in coins:
            cid = k.split("|", 1)[1]
            symbol = COINS.get(cid)
            if not symbol:
                continue
            try:
                row = (db.table("crowding_hourly").select("*").eq("symbol", symbol).order("at", desc=True).limit(1).execute().data or [None])[0]
            except Exception:
                row = None
            if row and row.get("crowding") is not None and abs(int(row["crowding"])) >= 60 and row.get("all_long") is not None:
                sym = symbol.removesuffix("USDT")
                found.setdefault(k, []).append(("crowding", f"crowd:{sym}:{today.isoformat()}", lambda s=sym, r=row: crowd_message(s, r)))
    if not found:
        return f"{len(ins)} assets checked; nothing to alert"
    keys = [x[1] for v in found.values() for x in v]
    sent = set()
    for i in range(0, len(keys), 100):
        for r in (db.table("user_notifications").select("user_id,asset_symbol").in_("alert_type", list(TYPES))
                  .in_("asset_symbol", keys[i:i + 100]).execute().data or []):
            sent.add((str(r["user_id"]), r["asset_symbol"]))
    count = 0
    by_user = {str(u["user_id"]): u for u in users}
    for uid, mine in wanted.items():
        on = prefs(by_user[uid].get("settings"))
        rows = []
        i18n.set_language(i18n.account_language(by_user[uid].get("settings") or {}))
        try:
            for k in sorted(mine & set(found)):
                for kind, key, msg in found[k]:
                    if on[kind] and (uid, key) not in sent:
                        rows.append({"user_id": uid, "alert_type": kind, "asset_name": k.split("|", 1)[1], "asset_symbol": key, "message": msg()})
        finally:
            i18n.set_language(None)
        if rows:
            try:
                db.table("user_notifications").insert(rows).execute()
                count += len(rows)
            except Exception as exc:
                print(f"Insight alerts: one member skipped ({type(exc).__name__})")
    return f"{len(ins)} assets checked; {sum(len(v) for v in found.values())} events; {count} alerts sent"
