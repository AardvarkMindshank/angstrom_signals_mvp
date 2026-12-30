"""🧭 George's page: what the member owns and the case for each holding (docs/design/whole_trade.md; first piece, 30 Dec 2026).

positions(db, uid) → {money, platforms, holdings}: every open position on the connected real accounts, one holding per
platform, asset and side (its parts added up), with how old the platform's figures are. Copied positions are counted in
the money and named apart: they are the copied trader's to manage. No demo money here (agreed 27 Dec).
case(db, key, side, style) → the six questions and the score now (trade_case.py), with the real prices and money flow
its pictures draw. Facts only: nothing here suggests, sizes or places a trade.

Logs print counts only."""
from __future__ import annotations

import math
from datetime import datetime, timezone, timedelta

STYLES = ("swing", "long", "hold")
PURPOSE_STYLE = {"hold": "hold", "swing": "swing", "dip": "swing", "punt": "swing"}     # the Journal's purpose, when it settles it
COLS = ("connection_id,platform,position_id,asset_key,symbol,name,asset_class,direction,opened_at,entry_price,current_price,units,"
        "invested_usd,value_usd,pnl_usd,leverage,copied,stop_loss,take_profit,read_at")
CONN = "id,platform,label,status,cash_usd,portfolio_at,refresh_requested_at,created_at"


def _num(v) -> float | None:
    try:
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _pages(query) -> list:
    out: list = []
    while True:
        got = query().range(len(out), len(out) + 999).execute().data or []
        out += got
        if len(got) < 1000 or len(out) >= 20000:
            return out


def _styles(db, uid: str) -> dict:
    """{(connection, position): style}: the ticket's plan it was opened with, else what the Journal's purpose settles (a
    trend trade or a hedge can be any length: the page asks)."""
    out: dict = {}
    for r in db.table("trade_plans").select("connection_id,position_id,kind").eq("user_id", uid).limit(5000).execute().data or []:
        if r.get("kind") in PURPOSE_STYLE:
            out[(r["connection_id"], str(r["position_id"]))] = PURPOSE_STYLE[r["kind"]]
    for r in db.table("trade_ticket_plans").select("connection_id,style,links").eq("user_id", uid).eq("account", "real").limit(2000).execute().data or []:
        for p in (r.get("links") or {}).get("positions") or []:
            if r.get("style") in STYLES:                   # the ticket suggests "Long hold" for every long-term trade
                out[(r.get("connection_id"), str(p))] = r["style"]
    return out


def _chosen(db, uid: str) -> dict:
    """The member's own answers on this page: {holding: {"s": style, "p": [positions]}} in their settings. They win, for as
    long as one of the positions they were given for is still open. The Journal's purpose is never touched."""
    rows = db.table("user_preferences").select("settings").eq("user_id", uid).limit(1).execute().data or []
    got = ((rows[0] if rows else {}).get("settings") or {}).get("george_styles")
    return got if isinstance(got, dict) else {}


def _add(values: list) -> float | None:
    """A total, or None when any part of it is unknown."""
    return None if any(v is None for v in values) else sum(values)


def _exposure(r: dict) -> float:
    """What a position controls, in dollars at today's price: a long's money in it times its leverage plus its profit; a short's, less its
    profit, since what it owes shrinks as the price falls."""
    value, inv, lev, pnl = _num(r.get("value_usd")) or 0, _num(r.get("invested_usd")), _num(r.get("leverage")) or 1, _num(r.get("pnl_usd")) or 0
    if r.get("direction") == "short":
        return value if inv is None else max(0.0, inv * lev - pnl)
    return value if inv is None or lev <= 1 else inv * lev + pnl


def _is_dollars(rs: list[dict], units: float) -> bool:
    size, price = sum(_exposure(r) for r in rs), _num(rs[0].get("current_price"))
    return not (size and units and price) or 0.95 < size / (units * price) < 1.05


def holdings(rows: list[dict], styles: dict, total: float, chosen: dict | None = None) -> list[dict]:
    """One holding per platform, asset and side. Pure (tested on its own)."""
    from provided import POSITION

    big, too_big = POSITION["share_kept"], POSITION["share_acts"]
    groups: dict = {}
    for r in rows:
        if not r.get("copied"):
            groups.setdefault((r.get("connection_id"), r.get("asset_key") or f"?{r.get('symbol')}", r.get("direction")), []).append(r)
    by_asset, controls = {}, {}
    for r in rows:
        k = r.get("asset_key") or f"?{r.get('symbol')}"
        by_asset[k] = by_asset.get(k, 0) + (_num(r.get("value_usd")) or 0)
        controls[k] = controls.get(k, 0) + _exposure(r)
    out = []
    for (conn, key, side), rs in groups.items():
        units = sum(_num(r.get("units")) or 0 for r in rs)
        costed = [r for r in rs if _num(r.get("entry_price")) and _num(r.get("units"))]
        n = sum(_num(r["units"]) for r in costed)
        entry = sum(_num(r["entry_price"]) * _num(r["units"]) for r in costed) / n if n else None
        value, invested, pnl = (_add([_num(r.get(c)) for r in rs]) for c in ("value_usd", "invested_usd", "pnl_usd"))
        got = {styles.get((conn, str(r["position_id"]))) for r in rs}
        stops = [_num(r.get("stop_loss")) for r in rs]
        have = [s for s in stops if s]
        first = rs[0]
        share = round(by_asset[key] / total * 100, 1) if total > 0 and value is not None else None
        size = controls[key] / total * 100 if total > 0 else 0
        hid = f"{conn}|{key}|{side}"
        own = (chosen or {}).get(hid) or {}
        lev = max((_num(r.get("leverage")) or 1) for r in rs)
        said = own.get("s") if own.get("s") in STYLES and {str(p) for p in own.get("p") or []} & {str(r["position_id"]) for r in rs} else None
        style = said or (next(iter(got)) if len(got) == 1 and None not in got else None)
        borrowed = style == "hold" and (side != "long" or lev > 1)           # HODL is for assets owned without borrowing
        out.append({
            "id": hid, "connection": conn, "platform": first.get("platform"), "key": first.get("asset_key"),
            "name": first.get("name") or first.get("symbol"), "symbol": first.get("symbol"), "class": first.get("asset_class"),
            "side": side, "parts": len(rs), "positions": [str(r["position_id"]) for r in rs], "units": units, "entry": entry, "price": _num(first.get("current_price")),
            "value": None if value is None else round(value, 2), "invested": None if invested is None else round(invested, 2), "pnl": None if pnl is None else round(pnl, 2),
            "pnl_pct": round(pnl / invested * 100, 1) if pnl is not None and invested else None,
            "leverage": lev, "opened_at": min((str(r["opened_at"]) for r in rs if r.get("opened_at")), default=None),
            # one style only when every part agrees; otherwise the page asks
            "style": None if borrowed else style, "borrowed": borrowed,
            # is its price in dollars? Pence, yen and exchange rates are shown without the sign
            "dollars": not str(first.get("asset_key") or "").endswith("=X") and _is_dollars(rs, units),
            "rows": [{"position_id": str(r["position_id"]), "entry": _num(r.get("entry_price")), "units": _num(r.get("units")) or 0, "stop": _num(r.get("stop_loss")) or None,
                      "leverage": _num(r.get("leverage")) or 1, "opened_at": r.get("opened_at"), "value": _num(r.get("value_usd"))} for r in rs],
            "stops": sorted(set(have)), "no_stop": len(rs) - len(have) if first.get("platform") == "etoro" else None,
            "controls": round(sum(_exposure(r) for r in rs), 2), "share": share, "size": "too_big" if size > too_big else "big" if size > big else None,
            "fund": broad_fund(str(first.get("asset_key") or "").partition("|")[2])})
    out.sort(key=lambda h: -(h["value"] or 0))
    return out


def _market(key) -> str:
    from service.signals import market_of_key

    return market_of_key(key) if key else "other"


def _sea(db) -> dict:
    """The live sea and tide (tides.py), for "Within my bands"; an unknown one moves nothing."""
    import tides

    try:
        snap = tides.latest(db) or {}
        sea, tide = snap.get("sea") or {}, snap.get("tide") or {}
        return {"sea": sea.get("state") if sea.get("status") == "ok" else None, "tide": tide.get("label") if tide.get("status") == "ok" else None}
    except Exception:     # noqa: BLE001
        return {"sea": None, "tide": None}


def _releases(now: datetime) -> list[dict]:
    """The Fed, CPI and jobs dates around now: George's settings say what to do near them."""
    import macro_calendar

    return [{"at": e["at"].isoformat(), "name": e["name"]} for e in macro_calendar.upcoming(now - timedelta(hours=2), days=15) if e.get("tier") == 2]


def month_closed(trips: list[dict], now: datetime) -> dict:
    """This month's closed results (UTC), and how many had none."""
    got = [t for t in trips if str(t.get("closed_at") or "").startswith(now.strftime("%Y-%m"))]
    return {"closed": round(sum(_num(t.get("net_result_usd")) or 0 for t in got), 2), "unknown": sum(_num(t.get("net_result_usd")) is None for t in got)}


def positions(db, uid: str, now: datetime | None = None) -> dict:
    import position_runner
    import provided
    import tradelog_sync
    from service import george_settings
    from service.trade_ticket import PLATFORMS

    now, chosen = now or datetime.now(timezone.utc), george_settings.load(db, uid)
    conns = db.table("trade_connections").select(CONN).eq("user_id", uid).execute().data or []
    read = lambda: _pages(lambda: db.table("trade_open_positions").select(COLS).eq("user_id", uid).order("id"))     # noqa: E731
    rows = read()
    half = lambda: any(str(r.get("read_at") or "") > str(at.get(r["connection_id"]) or "9") for r in rows)     # noqa: E731  caught mid-save
    at = {c["id"]: c.get("portfolio_at") for c in conns}
    if half():
        rows = read()
        conns = db.table("trade_connections").select(CONN).eq("user_id", uid).execute().data or []
        at = {c["id"]: c.get("portfolio_at") for c in conns}
    ids = {c["id"] for c in conns}
    rows = [r for r in rows if r["connection_id"] in ids]
    cash = sum(_num(c.get("cash_usd")) or 0 for c in conns)
    value = sum(_num(r.get("value_usd")) or 0 for r in rows)
    copied = [r for r in rows if r.get("copied")]
    mine_, lines = holdings(rows, _styles(db, uid), cash + value, _chosen(db, uid)), {"exits": 0.0, "crypto": 0.0, "held": 0.0, "unread": 0.0}
    for h in mine_:
        h["risk"] = position_runner.at_risk(h, None, cash + value)
        lines[h["risk"]["line"]] += h["risk"]["now"]
        if h["risk"]["line"] == "exits" and str(h["key"]).startswith("Crypto|"):
            lines["crypto"] += h["risk"]["now"]
    limits = {k: round((cash + value) * v / 100, 2) for k, v in george_settings.limits(chosen).items()}
    # trades opened this month (UTC) and still held: their profit or loss belongs to the month too; a HODL's doesn't
    holds, month = {(h["connection"], p) for h in mine_ if h["style"] == "hold" for p in h["positions"]}, now.strftime("%Y-%m")
    open_month = sum(_num(r.get("pnl_usd")) or 0 for r in rows if not r.get("copied") and str(r.get("opened_at") or "").startswith(month) and (r["connection_id"], str(r["position_id"])) not in holds)
    copied_in = {}
    for r in copied:                                                       # {market: [what it controls, what it is worth]}; a broad fund held without borrowing has no market limit
        box = copied_in.setdefault("fund" if broad_fund(str(r.get("asset_key") or "").partition("|")[2]) and not (_num(r.get("leverage")) or 1) > 1 else _market(r.get("asset_key")), [0, 0])
        box[0], box[1] = round(box[0] + _exposure(r), 2), round(box[1] + (_num(r.get("value_usd")) or 0), 2)
    return {"ok": True, "settings": chosen, "board": provided.GEORGE, "sea": _sea(db), "releases": _releases(now), "copied_in": copied_in, "month_open": round(open_month, 2), "copied_rows": copied, "risk": {**{k: round(v, 2) for k, v in lines.items()}, "limit": limits["total_risk"], "crypto_limit": limits["crypto_risk"]}, "money": {"total": round(cash + value, 2), "cash": round(cash, 2), "invested": round(value, 2),
                                  "copied": round(sum(_num(r.get("value_usd")) or 0 for r in copied), 2), "copied_n": len(copied),
                                  # a value or a cash balance we don't have: the totals are too low, and the page says so
                                  "partial": any(_num(r.get("value_usd")) is None for r in rows) or any(_num(c.get("cash_usd")) is None for c in conns)},
            "platforms": [{"id": c["id"], "platform": c["platform"], "trades": sorted((PLATFORMS.get(c["platform"]) or {}).get("kinds") or ()), "label": c.get("label"), "created_at": c.get("created_at"), "status": c.get("status"), "at": c.get("portfolio_at"),
                           "cash": _num(c.get("cash_usd")), "state": tradelog_sync.positions_state(c, now), "reading": bool(c.get("refresh_requested_at"))}
                          for c in conns],
            "holdings": mine_, "updating": half(), "at": now.isoformat()}


def _closed(frame):
    return frame[~frame["forming"].astype(bool)] if "forming" in frame else frame


def pictures(ctx, weekly: bool, every_day: bool = False) -> dict:
    """The real numbers the pictures draw: a year's closes with their 200-day average, three months for the card, and the
    last 16 candles' buying or selling (where each closed in its range, times its volume; the biggest is 1)."""
    daily = (ctx.candles("1D") or {}).get("frame")
    if daily is None or not len(daily):
        return {}
    c = daily["close"].dropna()
    avg = c.rolling(200).mean()
    a_year, a_quarter = (365, 91) if every_day else (252, 63)          # crypto trades every day, markets don't
    year = list(range(max(0, len(c) - a_year), len(c), 5))
    if year and year[-1] != len(c) - 1:
        year.append(len(c) - 1)
    r = lambda v: None if v != v else float(f"{v:.6g}")                    # noqa: E731
    span = lambda idx: (idx[-1] - idx[0]).days if len(idx) > 1 else 0        # noqa: E731  a new asset has less than the label says
    out = {"price": r(c.iloc[-1]), "three_months": [r(v) for v in c.iloc[-a_quarter:]], "three_months_days": span(c.index[-a_quarter:]),
           "year": [[r(c.iloc[i]), r(avg.iloc[i])] for i in year], "year_days": span(c.index[year]) if year else 0}
    f = (ctx.candles("1W") or {}).get("frame") if weekly else daily
    if weekly and f is not None and len(f):                                  # the average the weekly signals use
        w = f["close"].dropna()
        slow = w.rolling(43).mean()
        out["year"] = [[r(w.iloc[i]), r(slow.iloc[i])] for i in range(max(0, len(w) - 53), len(w))]
        out["year_days"] = span(w.index[-53:])
    f = _closed(f).tail(16) if f is not None else None
    if f is not None and len(f) and float(f["volume"].fillna(0).sum()) > 0:
        span = (f["high"] - f["low"]).where(lambda s: s > 0)
        flow = (((f["close"] - f["low"]) - (f["high"] - f["close"])) / span * f["volume"]).fillna(0)
        top = float(flow.abs().max())
        out["flow"] = [round(float(v) / top, 2) for v in flow] if top > 0 else None
    return out


def case(db, key: str, side: str, style: str | None, trade: str = "open", candles=None, readings: bool = False):
    """trade: "open" for a holding, "breakout" for a new idea (george_ideas.py): the same questions, but a stretched move
    counts against buying and not against holding. candles: the job's own loader; the page reads the stored prices. readings: also what the position funnels
    need of the asset (position_runner.read), the same for everyone who holds it → (case, readings)."""
    import position_runner
    import cf_markets
    import signal_library as sl
    import trade_case
    from signal_library import loaders

    head, _, aid = key.partition("|")
    ctx_kind = "crypto" if head == "Crypto" else "equity"
    kind = "crypto" if ctx_kind == "crypto" else cf_markets.market_of(aid) or "equity"
    weekly = style in ("long", "hold")
    stored = candles or loaders.stored_candle_loader(db)
    make = lambda a: sl.DataContext(ctx_kind, a, candle_loader=stored, derivatives_loader=loaders.derivatives_loader(db), news_loader=loaders.news_loader(db),      # noqa: E731
                                    sentiment_loader=loaders.sentiment_loader(db), options_loader=loaders.options_loader(db))
    ctx = make(aid)
    market = make("bitcoin" if kind == "crypto" else "SPY") if kind in ("crypto", "equity") else None
    trade = "trend" if kind in ("commodity", "forex") else trade
    if style is None:                              # never guessed: the page asks how it's held; the pictures need no style
        shown = {"ok": True, "key": key, "style": None, "case": None, "pictures": pictures(ctx, False, kind == "crypto"), "at": datetime.now(timezone.utc).isoformat()}
        return (shown, position_runner.read(ctx, kind, side, "hold", None)) if readings else shown
    out = trade_case.build(ctx, side, trade, kind, market_ctx=market, fund=broad_fund(aid) if kind == "equity" else False, weekly=weekly)
    shown = {"ok": True, "key": key, "style": style, "trade": trade, "case": out, "market": "Bitcoin" if kind == "crypto" else "S&P 500", "pictures": pictures(ctx, weekly, kind == "crypto"), "at": datetime.now(timezone.utc).isoformat()}
    return (shown, position_runner.read(ctx, kind, side, style, out)) if readings else shown


# Funds that hold a whole market: no crowd of their own to read and no single company's news or facts
BROAD = {"SPY", "VOO", "IVV", "VTI", "QQQ", "DIA", "IWM", "VT", "VWRL.L", "VWRA.L", "VUSA.L", "CSPX.L", "IWDA.L", "ACWI", "URTH", "EFA", "EEM", "VEA", "VWO", "RSP"}


def broad_fund(aid: str) -> bool:
    return aid.upper() in BROAD


# ---- new ideas (george_ideas.py writes them after each daily close; no member data in the file)
def ideas(db, now: datetime | None = None) -> dict:
    """The newest ideas, each market with its close and whether a newer one is due."""
    import george_ideas
    import price_health

    now = now or datetime.now(timezone.utc)
    doc = george_ideas.read(db)
    out = {}
    for market in ("equity", "crypto"):
        block = doc["markets"].get(market) or {"market": market, "status": "never", "ideas": [], "counts": {}}
        want = price_health.last_finished("Crypto" if market == "crypto" else "Stock", now).isoformat()
        day = (datetime.fromisoformat(block["as_of"]) - timedelta(seconds=1)).date().isoformat() if block.get("as_of") else None      # a coin's day closes at 00:00 the next
        out[market] = {**block, "ideas": block.get("ideas") or [], "day": day, "late": day != want or block.get("status") == "failed", "want": want}
    return {"ok": True, "markets": out, "min_score": george_ideas.MIN_SCORE}


# ---- one position through the position funnels (position_runner.py), and what the member decided about it
def mine(db, uid: str, now: datetime | None = None) -> dict:
    """What every position of this member's needs: the page's own reading plus sales, plans and decisions. Kept a minute per member (service/app.py)."""
    now = now or datetime.now(timezone.utc)
    d = positions(db, uid, now)
    trips = _pages(lambda: db.table("trade_round_trips").select("connection_id,asset_key,direction,units,closed_at,net_result_usd").eq("user_id", uid).eq("copied", False).order("id"))
    plans = db.table("trade_ticket_plans").select("connection_id,links,plan").eq("user_id", uid).eq("account", "real").limit(2000).execute().data or []
    asset = {}
    for h in d["holdings"]:
        asset[h["key"]] = asset.get(h["key"], 0) + (h["controls"] or 0)
    for r in d.pop("copied_rows", []):
        asset[r.get("asset_key")] = asset.get(r.get("asset_key"), 0) + _exposure(r)
    d["month"] = month_closed(trips, now)
    return {"positions": d, "trips": trips, "plans": plans, "asset": asset, "decisions": decisions(db, uid)}


def _sold(h: dict, trips: list[dict], made: list[dict]) -> float | None:
    """Units of this holding sold at a profit since it opened, or None when no closed trade of this connection has been read."""
    ours = [t for t in trips if t["connection_id"] == h["connection"]]
    since = str(h.get("opened_at") or "9")
    got = sum(_num(t.get("units")) or 0 for t in ours if t.get("asset_key") == h["key"] and t.get("direction") == h["side"] 
              and str(t.get("closed_at") or "") > since and (_num(t.get("net_result_usd")) or 0) > 0)
    # a sale made from this page shows in the units half an hour later, and in the closed trades within a day
    for x in made:
        if x["subject"] == "position" and x["what"] == "acted" and x.get("action") == "part" and x.get("done_at") and x["asset_key"] == h["key"] and x["side"] == h["side"] and x.get("connection_id") == h["connection"] \
                and set(x.get("position_ids") or []) & set(h["positions"]) and str(x["done_at"]) > since:
            got = max(got, (_num(x.get("units_before")) or 0) - (h.get("units") or 0))
    return got if ours or got else None


def position(have: dict, hid: str, base: dict, shown: dict, now: datetime | None = None) -> dict | None:
    """One holding's answer: what the funnels say now, and whether the member has snoozed or dismissed it."""
    import position_runner as pr

    now, d = now or datetime.now(timezone.utc), have["positions"]
    h = next((x for x in d["holdings"] if x["id"] == hid), None)
    if h is None:
        return None
    p = next((x for x in d["platforms"] if x["id"] == h["connection"]), {})
    planned, then, ways = {}, None, []
    for x in have["plans"]:
        orders, page = (x.get("plan") or {}).get("orders") or [], (x.get("plan") or {}).get("page") or {}
        for pid in (x.get("links") or {}).get("positions") or []:
            if x.get("connection_id") == h["connection"] and str(pid) in h["positions"] and orders:
                stops = [_num(o.get("stop")) for o in orders if _num(o.get("stop"))]
                if stops:
                    planned[str(pid)] = min(stops) if h["side"] == "long" else max(stops)
                ways.append({"tp": True, "trail": True, **(page.get("exits") if isinstance(page.get("exits"), dict) else {})})
                then = (page.get("george") or {}).get("score", then) if isinstance(page.get("george"), dict) else then
    money, controls = d["money"]["total"], have["asset"].get(h["key"], h["controls"])
    # the same asset on several platforms: the excess is sold once, from the largest holding first
    from provided import POSITION

    over, excess = max(0.0, controls - POSITION["share_kept"] / 100 * money), 0.0
    for y in sorted((y for y in d["holdings"] if y["key"] == h["key"]), key=lambda y: -(y["controls"] or 0)):
        take = min(over, y["controls"] or 0)
        excess, over = take if y["id"] == hid else excess, over - take
    since = datetime.fromisoformat(str(p["created_at"]).replace("Z", "+00:00")) if p.get("created_at") else None
    # how a swing is sold is settled when it is bought; one bought without a plan follows the settings now
    h = {**h, "kind": base["kind"], "way": ways[-1] if ways else (d.get("settings") or {}).get("ladder")}
    got = pr.facts(h, h["rows"], base, money=money, controls=controls, sold=_sold(h, have["trips"], have["decisions"]), planned=planned, score_then=then, excess=excess, since=since, now=now)
    advice = pr.run(h, got, base, money=money, controls=controls, excess=excess)
    said = [x for x in have["decisions"] if x["subject"] == "position" and x["asset_key"] == h["key"] and x["side"] == h["side"] and x.get("connection_id") == h["connection"]
            and not x.get("undone_at") and set(x.get("position_ids") or []) & set(h["positions"])]
    state = standing(advice, said, h, now)
    chart = _chart(base, h, d)
    day = base["daily"][-1] if base["daily"] else None
    return {**shown, "id": hid, "day_range": round(day[5] / day[4] * 100, 2) if day and day[5] and day[4] else None, "advice": advice, "standing": state, "chart": chart, "score_then": then, "read_at": p.get("at"),
            "risk": pr.at_risk(h, None if state else advice, money)}


def _chart(base: dict, h: dict, _d: dict) -> dict:
    """Closes from before it was opened until now, for the position's own chart."""
    weekly = bool(base["weekly"]) and (not base["daily"] or str(h.get("opened_at") or "9")[:10] < base["daily"][0][0].isoformat())
    bars = base["weekly"] if weekly else base["daily"]
    opened = str(h.get("opened_at") or "")[:10]
    first = next((i for i, b in enumerate(bars) if b[1].isoformat() >= opened), 0) if opened else 0
    cut = bars[max(0, min(first - (8 if weekly else 25), len(bars) - 63)):]
    step = max(1, len(cut) // 260)
    cut = cut[::-1][::step][::-1]
    return {"t": [b[1].isoformat() if not weekly else b[0].isoformat() for b in cut], "c": [float(f"{b[4]:.6g}") for b in cut], "last": base["last"]}


def standing(advice: dict, said: list[dict], h: dict, now: datetime) -> dict | None:
    """The decision that still holds for this advice, or None (whole_trade.md, "Snooze"; head-trader, 30 Dec 2026). said: newest first."""
    from provided import POSITION as P

    f, e = advice["facts"], advice["extra"]
    wide, grown = P["share_acts"], P["share_step"]
    up = 1 if h["side"] == "long" else -1
    for x in said:
        was = x.get("advice") or {}
        f0, e0 = was.get("facts") or {}, was.get("extra") or {}
        out = {"id": x["id"], "what": x["what"], "action": x.get("action"), "reason": x.get("reason"), "at": x["created_at"], "until": x.get("snooze_until"), "done": bool(x.get("done_at")), "exit": was.get("exit"), "units": was.get("units")}
        if x["what"] == "snoozed":
            if datetime.fromisoformat(str(x["snooze_until"]).replace("Z", "+00:00")) <= now or x.get("style") != h.get("style") or set(x["position_ids"]) != set(h["positions"]):
                continue
            fall = e0.get("price") and e.get("price") and e0.get("range") and up * (e0["price"] - e["price"]) >= P["wakes"].get(h.get("style"), P["hold_exit_ranges"]) * e0["range"]
            why = ("exit_gone" if (f.get("parts_without_exit") or 0) > (f0.get("parts_without_exit") or 0) or (f.get("parts_past_exit") or 0) > (f0.get("parts_past_exit") or 0)
                   else "too_big" if (f.get("share_pct") or 0) > ((f0.get("share_pct") or 0) + grown if (f0.get("share_pct") or 0) > wide else wide)
                   else "forced_close" if "forced_close" in advice["warnings"] and "forced_close" not in (was.get("warnings") or [])
                   else "report_due" if "report_due" in advice["reasons"] and "report_due" not in (was.get("reasons") or [])
                   else "fall" if fall else None)
            if why:
                return None if advice["act"] != "hold" else {**out, "broke": why}
            return out
        if x["what"] == "acted":
            waits = datetime.fromisoformat(str(x["created_at"]).replace("Z", "+00:00")) + timedelta(days=P["waits_days"]) > now
            if not x.get("done_at") and waits and (x.get("action") == advice["act"] or advice["act"] == "hold" and x.get("action") == "raise") and set(advice["reasons"]) <= set(was.get("reasons") or []):
                return out                                              # waiting to see it on the platform
            continue
        if x["what"] == "dismissed" and advice["act"] == x.get("action"):
            for r in advice["reasons"]:
                rule = P["again"].get(r)
                if r not in (was.get("reasons") or []):
                    return None                                          # a new reason
                if rule == "report" and e.get("report_day") != e0.get("report_day") or rule == "share" and (f.get("share_pct") or 0) >= (f0.get("share_pct") or 0) + grown:
                    return None
                if rule == "range" and e.get("new_exit") and e0.get("new_exit") and e0.get("range") and up * (e["new_exit"] - e0["new_exit"]) >= e0["range"]:
                    return None
                if rule == "cross" and str(e.get("right_side_trend" if r == "trend_gone" else "right_side_trail") or "") > str(x["created_at"])[:10]:
                    return None
            return out
    return None


# ---- decisions
COLS_D = ("id,subject,what,action,asset_key,symbol,side,style,connection_id,position_ids,plan_id,reason,words,agree,score,advice,price,units_before,breakout_at,snooze_until,created_at,undone_at,done_at")


def decisions(db, uid: str) -> list[dict]:
    try:
        return _decisions(db, uid)
    except Exception as exc:
        if any(w in str(exc) for w in ("PGRST205", "42P01")):              # the table isn't there yet: a release still finishing
            return []
        raise


def _decisions(db, uid: str) -> list[dict]:
    return db.table("george_decisions").select(COLS_D).eq("user_id", uid).order("created_at", desc=True).limit(300).execute().data or []


IDEA_RESTS, IDEA_WAITS, JUST = timedelta(days=10), timedelta(days=14), timedelta(hours=24)


def told(rows: list[dict], now: datetime | None = None) -> list[dict]:
    """The decisions as the page reads them. `stands`: it still counts. A dismissed idea rests past the three closes its breakout stays
    fresh, so only a new breakout (at least 20 candles later) brings it back; a plan is waited for two weeks; a change that has
    happened is drawn as done for a day."""
    now, when = now or datetime.now(timezone.utc), lambda v: datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    out = []
    for x in rows:
        ok = not x.get("undone_at") and (when(x["done_at"]) + JUST > now if x.get("done_at") else when(x["created_at"]) + IDEA_WAITS > now if x["what"] == "acted"
                                         else when(x["snooze_until"]) > now if x["what"] == "snoozed" else x["subject"] == "position" or when(x.get("breakout_at") or x["created_at"]) + IDEA_RESTS > now)
        a = x.get("advice") or {}
        out.append({k: x.get(k) for k in ("id", "subject", "what", "action", "asset_key", "symbol", "side", "style", "connection_id", "reason", "words", "agree", "score", "price", "snooze_until", "created_at", "undone_at", "done_at")}
                   | {"stands": bool(ok), "name": a.get("name") or x.get("symbol"), "usd": a.get("usd"), "loss": a.get("loss"), "rate": a.get("rate") if a.get("rate") in ("low", "med", "high") else None, "units": a.get("units"), "exit": a.get("exit"), "why": a.get("reasons") or [], "dollars": a.get("dollars") is not False})
    return out


def happened(x: dict, holdings: list[dict], read_at: str | None) -> bool:
    """Has the platform shown it since? Judged on what it last told us, never on what was pressed here."""
    if not read_at or str(read_at) <= str(x["created_at"]):
        return False
    h = next((y for y in holdings if y["connection"] == x.get("connection_id") and y["key"] == x["asset_key"] and y["side"] == x["side"]), None)
    before = _num(x.get("units_before")) or 0
    if x["subject"] == "idea":
        return h is not None and h["units"] > before * 1.0001
    was, parts = (x.get("advice") or {}).get("was") or {}, (x.get("advice") or {}).get("parts") or x.get("position_ids") or []
    if x["action"] == "close":
        return h is None or not set(h["positions"]) & set(parts) or (_num((x.get("advice") or {}).get("units")) or before) < before * 0.995 and h["units"] < before * 0.995
    if x["action"] == "part":
        return h is None or h["units"] < before * 0.995
    to = _num((x.get("advice") or {}).get("exit"))
    if h is None or not to or h["no_stop"] or not h["stops"]:
        return False
    if was.get("no_stop"):                                                  # the parts without one have one now
        return True
    return h["stops"][0] >= to * 0.995 if h["side"] == "long" else h["stops"][-1] <= to * 1.005


def settle(uid: str, have: dict) -> int:
    """Marks what the platforms now show as done. → how many"""
    from service import etoro_demo

    d, n = have["positions"], 0
    at = {p["id"]: p["at"] for p in d["platforms"] if p["state"] == "fresh"}
    for x in have["decisions"]:
        if x["what"] == "acted" and not x.get("done_at") and not x.get("undone_at") and happened(x, d["holdings"], at.get(x.get("connection_id"))):
            x["done_at"] = datetime.now(timezone.utc).isoformat()
            etoro_demo._db().table("george_decisions").update({"done_at": x["done_at"]}).eq("id", x["id"]).eq("user_id", uid).is_("done_at", "null").is_("undone_at", "null").execute()
            n += 1
    return n


def decide(uid: str, ask: dict, row: dict) -> dict:
    """Writes one decision. row: what the server itself knows of the idea or position; ask: only the member's own words and choices."""
    from service import etoro_demo

    days = ask.get("days")
    rec = {**row, "request_id": ask["request_id"], "user_id": uid, "what": ask["what"], "reason": ask.get("reason") or "", "words": (ask.get("words") or "")[:1000], "agree": ask.get("agree"),
           "snooze_until": (datetime.now(timezone.utc) + timedelta(days=days)).isoformat() if ask["what"] == "snoozed" else None}
    t = etoro_demo._db().table("george_decisions")
    was = t.select("id").eq("user_id", uid).eq("request_id", ask["request_id"]).limit(1).execute().data or []
    try:
        got = was or t.insert(rec).execute().data
    except Exception:                                                      # the same press twice at the same moment: the first one counts
        got = etoro_demo._db().table("george_decisions").select("id").eq("user_id", uid).eq("request_id", ask["request_id"]).limit(1).execute().data
        if not got:
            raise
    return {"ok": True, "id": got[0]["id"]}


def position_row(h: dict, p: dict, ask: dict) -> dict:
    """What is written about a position: the advice exactly as the server has it now."""
    a = p["advice"]
    act = a["act"] if a["act"] != "hold" else "raise" if ask["what"] == "acted" and ask.get("exit") else None
    if ask["what"] == "acted":
        if act is None:
            raise ValueError("nothing_to_do")
        up, to = 1 if h["side"] == "long" else -1, ask.get("exit") or (a["amount"] or {}).get("exit")
        if act != "close" and to:
            if h["stops"] and up * (to - (h["stops"][0] if h["side"] == "long" else h["stops"][-1])) < 0 and not h["no_stop"]:
                raise ValueError("further_away")
            if h["price"] and up * (h["price"] - to) <= 0:
                raise ValueError("past_price")
        if act == "raise" and not to:
            raise ValueError("no_exit")
    elif ask["what"] == "dismissed" and act is None:
        raise ValueError("nothing_to_do")
    elif ask["what"] == "snoozed" and not ask.get("days"):
        raise ValueError("days")
    if ask["what"] == "snoozed" and h["style"] == "swing" and ask["days"] > 7:
        raise ValueError("days")
    c = p.get("case") or {}
    keep = ("price", "range", "best", "trail", "exit", "new_exit", "one_r", "report_day", "average", "level")
    return {"subject": "position", "action": act if ask["what"] != "snoozed" else None, "asset_key": h["key"], "symbol": str(h.get("symbol") or "")[:60], "side": h["side"], "style": h["style"],
            "connection_id": h["connection"], "position_ids": h["positions"], "score": c.get("score"), "answers": {q: r["answer"] for q, r in (c.get("questions") or {}).items()} or None,
            "advice": {"act": a["act"], "reasons": a["reasons"], "warnings": a["warnings"], "facts": a["facts"], "extra": {k: a["extra"].get(k) for k in keep},
                       "exit": ask.get("exit") or (a["amount"] or {}).get("exit"), "units": (a["amount"] or {}).get("units"), "usd": (a["amount"] or {}).get("usd"), "parts": (a["amount"] or {}).get("parts"), "name": h["name"], "dollars": h.get("dollars"), "was": {"units": h["units"], "stops": h["stops"], "no_stop": h["no_stop"]}},
            "price": h["price"], "units_before": h["units"]}


def idea_row(db, have: dict, ask: dict) -> dict:
    """What is written about a new idea: George's own record of it, not the page's."""
    x, block = next(((i, b) for b in ideas(db)["markets"].values() for i in b["ideas"] if i["key"] == ask.get("key")), (None, None))
    if x is None:
        raise ValueError("no_idea")
    if ask["what"] == "snoozed" or (ask["what"] == "acted" and not (ask.get("plan_id") and ask.get("connection_id"))):
        raise ValueError("plan")
    if ask.get("connection_id") and ask["connection_id"] not in {p["id"] for p in have["positions"]["platforms"]}:
        raise ValueError("connection")
    plan = (db.table("trade_ticket_plans").select("id,plan").eq("id", ask["plan_id"]).eq("asset_key", x["key"]).eq("side", "long").eq("account", "real").eq("connection_id", ask["connection_id"]).limit(1).execute().data or [None])[0] if ask.get("plan_id") else None
    if ask.get("plan_id") and not plan:
        raise ValueError("plan")                                         # read as the member, so only their own plan is found
    c = x.get("case") or {}
    h = next((y for y in have["positions"]["holdings"] if y["key"] == x["key"] and y["side"] == "long" and y["connection"] == ask.get("connection_id")), None)
    return {"subject": "idea", "action": "buy", "asset_key": x["key"], "symbol": str(x.get("symbol") or x["key"].partition("|")[2])[:60], "side": "long", "style": x["style"], "connection_id": ask.get("connection_id"),
            "plan_id": ask.get("plan_id"), "score": c.get("score"), "answers": {q: r["answer"] for q, r in (c.get("questions") or {}).items()} or None,
            "advice": {"rate": ((((plan or {}).get("plan") or {}).get("page") or {}).get("rate")), "funnel": x["funnel"], "stages": x.get("stages"), "name": x["name"], "usd": ((plan or {}).get("plan") or {}).get("total"), "loss": _num((((plan or {}).get("plan") or {}).get("page") or {}).get("loss"))}, "price": (x.get("pictures") or {}).get("price"), "units_before": h["units"] if h else 0, "breakout_at": block["as_of"]}


def undo(uid: str, did: int) -> dict:
    from service import etoro_demo

    got = etoro_demo._db().table("george_decisions").update({"undone_at": datetime.now(timezone.utc).isoformat()}).eq("id", did).eq("user_id", uid).is_("undone_at", "null").is_("done_at", "null").execute().data or []
    return {"ok": bool(got)}
