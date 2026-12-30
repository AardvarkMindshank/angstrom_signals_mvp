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
BIG, TOO_BIG = 20.0, 22.0                      # % of all the money in one asset (whole_trade.md C)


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
    """What a position controls: the money in it times its leverage, and its profit or loss."""
    value, inv, lev = _num(r.get("value_usd")) or 0, _num(r.get("invested_usd")), _num(r.get("leverage")) or 1
    return value if inv is None or lev <= 1 else inv * lev + (_num(r.get("pnl_usd")) or 0)


def holdings(rows: list[dict], styles: dict, total: float, chosen: dict | None = None) -> list[dict]:
    """One holding per platform, asset and side. Pure (tested on its own)."""
    groups: dict = {}
    for r in rows:
        if not r.get("copied"):
            groups.setdefault((r["connection_id"], r.get("asset_key") or f"?{r.get('symbol')}", r.get("direction")), []).append(r)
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
        said = own.get("s") if own.get("s") in STYLES and {str(p) for p in own.get("p") or []} & {str(r["position_id"]) for r in rs} else None
        out.append({
            "id": hid, "connection": conn, "platform": first.get("platform"), "key": first.get("asset_key"),
            "name": first.get("name") or first.get("symbol"), "symbol": first.get("symbol"), "class": first.get("asset_class"),
            "side": side, "parts": len(rs), "positions": [str(r["position_id"]) for r in rs], "units": units, "entry": entry, "price": _num(first.get("current_price")),
            "value": None if value is None else round(value, 2), "invested": None if invested is None else round(invested, 2), "pnl": None if pnl is None else round(pnl, 2),
            "pnl_pct": round(pnl / invested * 100, 1) if pnl is not None and invested else None,
            "leverage": max((_num(r.get("leverage")) or 1) for r in rs), "opened_at": min((str(r["opened_at"]) for r in rs if r.get("opened_at")), default=None),
            # one style only when every part agrees; otherwise the page asks
            "style": said or (next(iter(got)) if len(got) == 1 and None not in got else None),
            "stops": sorted(set(have)), "no_stop": len(rs) - len(have) if first.get("platform") == "etoro" else None,
            "share": share, "size": "too_big" if size > TOO_BIG else "big" if size > BIG else None,
            "fund": broad_fund(str(first.get("asset_key") or "").partition("|")[2])})
    out.sort(key=lambda h: -(h["value"] or 0))
    return out


def positions(db, uid: str, now: datetime | None = None) -> dict:
    import tradelog_sync

    now = now or datetime.now(timezone.utc)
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
    return {"ok": True, "money": {"total": round(cash + value, 2), "cash": round(cash, 2), "invested": round(value, 2),
                                  "copied": round(sum(_num(r.get("value_usd")) or 0 for r in copied), 2), "copied_n": len(copied),
                                  # a value or a cash balance we don't have: the totals are too low, and the page says so
                                  "partial": any(_num(r.get("value_usd")) is None for r in rows) or any(_num(c.get("cash_usd")) is None for c in conns)},
            "platforms": [{"id": c["id"], "platform": c["platform"], "label": c.get("label"), "created_at": c.get("created_at"), "status": c.get("status"), "at": c.get("portfolio_at"),
                           "cash": _num(c.get("cash_usd")), "state": tradelog_sync.positions_state(c, now), "reading": bool(c.get("refresh_requested_at"))}
                          for c in conns],
            "holdings": holdings(rows, _styles(db, uid), cash + value, _chosen(db, uid)), "updating": half(), "at": now.isoformat()}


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


def case(db, key: str, side: str, style: str | None, trade: str = "open", candles=None) -> dict:
    """trade: "open" for a holding, "breakout" for a new idea (george_ideas.py): the same questions, but a stretched move
    counts against buying and not against holding. candles: the job's own loader; the page reads the stored prices."""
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
        return {"ok": True, "key": key, "style": None, "case": None, "pictures": pictures(ctx, False, kind == "crypto"), "at": datetime.now(timezone.utc).isoformat()}
    out = trade_case.build(ctx, side, trade, kind, market_ctx=market, fund=broad_fund(aid) if kind == "equity" else False, weekly=weekly)
    return {"ok": True, "key": key, "style": style, "trade": trade, "case": out, "market": "Bitcoin" if kind == "crypto" else "S&P 500", "pictures": pictures(ctx, weekly, kind == "crypto"), "at": datetime.now(timezone.utc).isoformat()}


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
