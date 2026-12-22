"""₿ Crypto Signals and 📈 Equity Signals for the new app: the classic watchlist tables (app.py, style_and_show_table and
_dynamic_view), worked out the same way and returned as data.

build(): one market's table, either the member's own watchlist or a funnel's assets at one stage ("Dynamic funnel"),
with every column: the chosen Signal Groups and Sets (table_columns.py), price, RSI, the period changes, market cap,
ATR, volume, rank, earnings, how many members watch it, the headline sentiment and the crowd, comments and the
30-day line.

columns(): what the column chooser can offer (the starter Groups, provided Sets, and the member's own and shared ones).
"""
from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import i18n

_cells: dict = {}                # (asset key, column fingerprint, stamp) -> evaluated column cells
_fields: dict = {}               # (asset key, stamp) -> readings worked out here
_lock = threading.Lock()
_funnels_seen: dict = {}         # (member, market, what they've seen) -> (time, the funnels with their states), kept briefly
FUNNEL_KEEP = 120                # seconds: switching funnel or stage reuses them instead of reloading every funnel
_pool = ThreadPoolExecutor(max_workers=8)    # the table's database reads, side by side (8 Dec 2026)
KEYS = {"crypto": ("funnel_pick", "funnel_stage", "crypto_table"), "equity": ("eq_funnel_pick", "eq_funnel_stage", "equity_table"),
        "commodity": ("co_funnel_pick", "co_funnel_stage", "commodity_table"), "forex": ("fx_funnel_pick", "fx_funnel_stage", "forex_table")}


def own_for(p: dict, market: str) -> dict:
    """🛢️💱 A market's watchlist (9 Dec 2026). Commodities and Forex are Yahoo tickers kept in the stock watchlist
    (cf_markets.py): the Equities tab leaves them out, their own tabs take only theirs."""
    import cf_markets
    if market == "crypto":
        return p["crypto"]
    return {a: n for a, n in (p["stock"] or {}).items() if cf_markets.market_of(a) == market}


def _num(v):
    try:
        f = float(v)
        return f if f == f else None
    except (TypeError, ValueError):
        return None


def _remember(store: dict, key, value, limit: int = 4000):
    with _lock:
        if len(store) > limit:
            store.clear()
        store[key] = value
    return value


def forget(uid: str) -> None:
    """Drop this member's kept funnel overviews (after they save or delete a funnel)."""
    with _lock:
        for k in [k for k in _funnels_seen if k[0] == uid]:
            _funnels_seen.pop(k, None)


def _both(*calls):
    """Run independent reads at the same time; each answers its value, or its fallback when it fails."""
    futures = [(_pool.submit(fn), fallback) for fn, fallback in calls]
    out = []
    for fut, fallback in futures:
        try:
            out.append(fut.result())
        except Exception:
            out.append(fallback)
    return out


def _prefs(db, uid: str) -> dict:
    rows = (db.table("user_preferences").select("settings, crypto_watchlist, stock_watchlist")
            .eq("user_id", uid).limit(1).execute().data or [])
    r = rows[0] if rows else {}
    return {"settings": r.get("settings") or {}, "crypto": r.get("crypto_watchlist") or {}, "stock": r.get("stock_watchlist") or {}}


def specs_for(db, settings: dict) -> list[dict]:
    """The account's chosen reading columns, resolved (as app._table_column_specs)."""
    import table_columns

    columns = table_columns.chosen(settings)
    saved = []
    if any(k.startswith("saved:") for part in columns.values() for k in part):
        import perspectives
        import signal_groups_inspector as gi

        saved, _ = gi.saved_configs(db)
        try:
            perspectives.load_studies(db)
        except Exception:
            pass
    return table_columns.resolve(columns, saved or [])


def _column_head(spec: dict) -> dict:
    import signals_v2
    import signals_view
    import table_columns

    if spec["cluster"]:
        c = signals_v2.CLUSTERS[spec["cluster"]]
        return {"key": spec["key"], "part": spec["part"], "cluster": spec["cluster"], "icon": c["icon"],
                "name": i18n.t(c["name"]), "hint": signals_view.header_hint(spec["cluster"])}
    return {"key": spec["key"], "part": spec["part"], "cluster": None, "icon": "", "name": spec["name"],
            "hint": table_columns.header(spec), "config": spec.get("config")}


# ---------------------------------------------------------------------------------------------------- the funnel view

def funnel_view(db, uid: str, market: str, settings: dict, pick: str | None, stage: str | None) -> dict:
    """As app._dynamic_view: the market's funnels (with their stage chips), the chosen one and stage, and the assets
    at that stage (largest first, at most funnel_view.SHOW_LIMIT)."""
    import funnel_rows
    import funnel_runner
    import funnel_view as fv
    import snapshot_view as sv

    out = {"funnels": [], "picked": None, "stage": None, "choices": [], "assets": {}, "states": {}, "f": None}
    baseline = settings.get("funnel_seen") if isinstance(settings.get("funnel_seen"), dict) else {}
    memo_key = (uid, market, json.dumps(baseline, sort_keys=True, default=str))
    kept = _funnels_seen.get(memo_key)
    if kept and time.time() - kept[0] < FUNNEL_KEEP:
        funnels, universe, pool, rows, all_states = kept[1]
    else:
        funnels, universe = _both((lambda: [f for f in fv.load_funnels(db, uid) if (f.get("market") or "crypto") == market], []),
                                  (lambda: fv.load_universe(db, market), {}))
        if not funnels:
            return out
        pool = sum(1 for u in universe.values() if u.get("included"))
        loaded = _both(*[((lambda f=f: (fv.load_coins(db, f["id"]), fv.last_runs(db, f["id"], len(f["stages"])))), None)
                         for f in funnels])
        rows, all_states = [], {}
        for f, got in zip(funnels, loaded):
            if got is None:
                continue
            coins, runs = got
            states = fv.states(f, coins)
            all_states[f["id"]] = (states, runs)
            before = baseline.get(str(f["id"])) if str(f["id"]) in baseline else None
            new, _ = sv.candidate_changes(before, fv.coins_for("candidate", states))
            rows.append({"id": f["id"], "name": f["name"], "direction": f["direction"],
                         "dir_icon": fv.fn.DIRECTION_ICONS.get(f["direction"], ""), "paused": bool(f.get("paused")),
                         "checked": funnel_rows.status(f, runs), "line": fv.counts_line(f, states, pool),
                         "chips": funnel_rows.chips(f, states, len(new), funnel_runner.hover(f))})
        rows = funnel_rows.order(rows)
        _remember(_funnels_seen, memo_key, (time.time(), (funnels, universe, pool, rows, all_states)), limit=400)
    if not funnels:
        return out
    out["funnels"] = rows
    if not rows:
        return out
    ids = [r["id"] for r in rows]
    if pick not in ids:
        pick, stage = funnel_rows.default_pick(rows)
    f = next(x for x in funnels if x["id"] == pick)
    states, runs = all_states[f["id"]]
    choices = fv.picks(f, states, pool)
    if stage not in [k for k, _ in choices]:
        stage = "candidate" if fv.coins_for("candidate", states) else f"stage:{len(f['stages']) - 2}"
    shown = sorted(fv.coins_for(stage, states),
                   key=lambda c: (-fv.fn.place(states[c])["depth"], (universe.get(c) or {}).get("rank") or 10**6))
    out.update({"picked": pick, "stage": stage, "choices": [[k, v] for k, v in choices], "f": f, "states": states,
                "universe": universe, "line": fv.counts_line(f, states, pool), "health": fv.health(runs, f, states=states),
                "count": len(shown), "more": max(0, len(shown) - fv.SHOW_LIMIT),
                "assets": {c: (universe.get(c) or {}).get("name") or c for c in shown[:fv.SHOW_LIMIT]}})
    return out


# ----------------------------------------------------------------------------------------------------- the positions

PLATFORM_NAMES = {"etoro": "eToro", "binance": "Binance", "coinbase": "Coinbase"}


def market_of_key(asset_key: str | None) -> str | None:
    """Which Signals market an asset key ("Crypto|bitcoin", "Stock|NVDA", "Stock|GC=F") belongs to."""
    import cf_markets

    kind, _, aid = str(asset_key or "").partition("|")
    if not aid:
        return None
    return "crypto" if kind == "Crypto" else cf_markets.market_of(aid) if kind == "Stock" else None


def positions_for(db, uid: str, market: str) -> dict:
    """💼 The member's open positions in one market, from their connected platforms' last sync (trade_open_positions),
    one entry per asset: side, profit or loss on the full size after fees, what every stop hit would cost the whole
    account from today's price, the nearest stop's distance (in % now; in daily ranges once the row's ATR is known),
    and which platforms hold it. Positions the app can't match to an asset it tracks (no asset key) are left out of
    the table and counted. Trader review, 20 Dec 2026."""
    out = {"assets": {}, "pos": {}, "held": {}, "unmatched": 0, "at": None, "count_all": 0}
    try:
        cols = "asset_key,name,symbol,direction,entry_price,current_price,units,invested_usd,value_usd,pnl_usd,leverage,stop_loss,platform"
        opened, conns = _both((lambda: db.table("trade_open_positions").select(cols).eq("user_id", uid).execute().data or [], []),
                              (lambda: db.table("trade_connections").select("cash_usd,portfolio_at").eq("user_id", uid).execute().data or [], []))
    except Exception as exc:          # noqa: BLE001  (the table never fails over positions)
        print(f"positions: not read ({type(exc).__name__})", flush=True)
        return out
    out["at"] = max((c["portfolio_at"] for c in conns if c.get("portfolio_at")), default=None)
    account = sum(_num(c.get("cash_usd")) or 0 for c in conns) + sum(_num(p.get("value_usd")) or 0 for p in opened)
    by: dict = {}
    for p in opened:
        if market_of_key(p.get("asset_key")) == market:
            by.setdefault(p["asset_key"].partition("|")[2], []).append(p)
        elif not p.get("asset_key"):
            out["unmatched"] += 1
    for aid, ps in by.items():
        sides = {p.get("direction") for p in ps}
        inv = sum(_num(p.get("invested_usd")) or 0 for p in ps)
        val = sum(_num(p.get("value_usd")) or 0 for p in ps)
        risk, stops, locks, no_stop, past, no_price = 0.0, [], 0, 0, 0, 0
        for p in ps:
            cur, stop, entry = _num(p.get("current_price")), _num(p.get("stop_loss")), _num(p.get("entry_price"))
            if not stop:
                no_stop += 1
                continue
            if not cur:
                no_price += 1
                continue
            short = p.get("direction") == "short"
            move = (stop - cur) / cur if short else (cur - stop) / cur        # the fall (or rise, short) to the stop
            if move < 0:                     # the price is already past the stop (a gap, or a stop not yet filled)
                past += 1
                continue
            size = (_num(p.get("units")) or 0) * cur or (_num(p.get("invested_usd")) or 0) * (_num(p.get("leverage")) or 1)
            risk += size * move
            stops.append(move * 100)
            if entry and ((stop > entry) if not short else (stop < entry)):
                locks += 1
        out["pos"][aid] = {"side": sides.pop() if len(sides) == 1 else "mixed", "count": len(ps),
                           "pnl_pct": round((val - inv) / inv * 100, 2) if inv else None,
                           # what the stops that can still be hit would give back or lose, from today's price
                           "risk_pct": round(risk / account * 100, 2) if account and stops else None,
                           "locks": bool(stops) and locks == len(stops), "stop_pct": round(min(stops), 2) if stops else None,
                           "no_stop": no_stop, "past": past, "no_price": no_price}
        out["assets"][aid] = next((p.get("name") for p in ps if p.get("name")), aid)
        out["held"][aid] = ", ".join(sorted({PLATFORM_NAMES.get(p.get("platform"), str(p.get("platform") or "").title()) for p in ps}))
    return out


def price_alerts_for(db, uid: str, kind: str) -> dict:
    """🔔 The member's active price alerts in this kind of asset, by asset key: the bells on the rows (gold when set)."""
    try:
        rows = (db.table("price_alerts").select("id,asset_key,kind,level,direction,move_pct,repeat,note,set_price,created_at")
                .eq("user_id", uid).eq("active", True).like("asset_key", f"{kind}|%").execute().data or [])
    except Exception:                # noqa: BLE001  (not installed yet: no bells set)
        return {}
    return {r["asset_key"]: {"id": r["id"], "kind": r["kind"], "level": _num(r.get("level")), "dir": r.get("direction"),
                             "move": _num(r.get("move_pct")), "repeat": r.get("repeat"), "note": r.get("note") or "",
                             "set_price": _num(r.get("set_price")), "created_at": r.get("created_at")} for r in rows}


# ---------------------------------------------------------------------------------------------------------- the rows

def _others(db):
    """Another asset's stored daily bars for a context (a benchmark: SPY for shares, Bitcoin for coins), loaded once per
    request: relative strength reads its benchmark through it (22 Dec 2026)."""
    import market_store as ms
    from scoring import calculate_indicators
    memo: dict = {}

    def load(engine_kind, asset_id, timeframe):
        if timeframe != "1D":
            return {"error": f"Stored bars are daily; {timeframe} is not stored."}
        if (engine_kind, asset_id) not in memo:
            kind = "Crypto" if engine_kind == "crypto" else "Stock"
            key = ms.asset_market_key(kind, asset_id)
            from group_readings import finished_bars
            frame = finished_bars(ms.frame_from_row(ms.load_shared_market(db, [key]).get(key)), engine_kind)
            memo[(engine_kind, asset_id)] = ({"frame": calculate_indicators(frame).assign(forming=False), "session": None,
                                              "source": "stored"} if frame is not None and len(frame) >= 15
                                             else {"error": f"No stored daily bars for {asset_id}."})
        return memo[(engine_kind, asset_id)]
    return load


def _subject(db):
    """A Set line pinned to another asset (for example Bitcoin): that asset's stored daily bars."""
    import market_store as ms
    from group_readings import stored_context
    from scoring import calculate_indicators

    others = _others(db)

    def ctx(engine_kind, subject_id):
        kind = "Crypto" if engine_kind == "crypto" else "Stock"
        key = ms.asset_market_key(kind, subject_id)
        frame = ms.frame_from_row(ms.load_shared_market(db, [key]).get(key))
        if frame is None or len(frame) < 15:
            raise ValueError(i18n.t("No stored daily bars for {subject_id}.", subject_id=subject_id))
        return stored_context(calculate_indicators(frame), kind, asset_id=subject_id, others=others)[0]
    return ctx


def _cell_out(spec: dict, cell: dict | None) -> dict | None:
    """One Group or Set cell with its hover words, as the classic cells word them."""
    import perspectives
    import table_columns as tc

    if cell is None and not tc.daily_only(spec.get("doc")):
        tfs = ", ".join(sorted(set(tc._timeframes(spec["doc"])) - {"1D"}))
        return {"waiting": True, "tip": f"{spec['name']}: reads {tfs} candles, so it is worked out in the background "
                                        "at each close; the first answer appears within the hour."}
    cell = cell or {}
    when, stale = tc.freshness(spec, cell)
    if spec["part"] == "groups":
        value, label = _num(cell.get("value")), cell.get("label")
        tip = f"{spec['name']}: " + ("no reading" if value is None else f"{value:+.0f}") + (f" · {label}" if label else "")
        if cell.get("why"):
            tip += f" · {cell['why']}"
        if cell.get("error"):
            tip += i18n.t(" · could not be worked out ({cell_error})", cell_error=cell["error"])
        return {"value": value, "label": label, "stale": stale, "tip": tip + (f" · {when}" if when else "")}
    answer = cell.get("answer") if cell.get("answer") in tc.ANSWER_MARK else "unknown"
    tip = f"{spec['name']}: {tc.ANSWER_HOVER[answer]}" + (f" · {cell['why']}" if cell.get("why") else "")
    if cell.get("available"):
        tip += " · " + " ".join(perspectives.data_mark(cell["available"]))
    tip += " · " + " ".join(perspectives.evidence(spec.get("doc"), spec.get("key")))
    if cell.get("error"):
        tip += i18n.t(" · could not be worked out ({cell_error})", cell_error=cell["error"])
    return {"answer": answer, "stale": stale, "tip": tip + (f" · {when}" if when else "")}


def rows_for(db, kind: str, watch: dict, specs: list[dict], fview: dict | None, own: dict) -> list[dict]:
    import cf_markets
    import column_answers
    import funnel_view as fv
    import market_store as ms
    import signals_view
    import stored_readings
    import table_columns as tc
    from group_readings import stored_context
    from scoring import calculate_indicators

    keys = [ms.asset_market_key(kind, aid) for aid in watch]
    extra = [c for c in specs if not c["cluster"]]
    fp = tc.fingerprint(specs)
    engine = "crypto" if kind == "Crypto" else "equity"
    later = [c for c in extra if c["doc"] is not None and not tc.daily_only(c["doc"])]
    # The five reads don't depend on each other: run them side by side (8 Dec 2026, they ran one after another).
    shared, counts, crowd, comments, intraday = _both(
        (lambda: ms.load_shared_market(db, keys), {}),
        (lambda: ms.holder_counts(db), {}),
        (lambda: ms.sentiment_crowd(db, keys), {}),
        (lambda: ms.sentiment_comment_lists(db, keys), {}),
        (lambda: column_answers.load(db, sorted({column_answers.def_hash(c["doc"]) for c in later}),
                                     [f"{engine}:{a if kind == 'Crypto' else str(a).upper()}" for a in watch]) if later else {}, {}))
    subject = _subject(db)
    others = _others(db)
    hour = datetime.now(timezone.utc).strftime("%Y-%m-%d %H")
    # 📈 The price line over the last 24 hours (crypto) or the latest session (shares), as on Snapshot, for a
    # watchlist-sized list (11 Dec 2026: the table only had the 30-day line). Kept 5 minutes, fetched side by side.
    lines = {}
    if len(watch) <= LINE_ROWS:
        from concurrent.futures import ThreadPoolExecutor
        from service.snapshot import recent_line
        line_ids = [a for a in watch if not (kind == "Stock" and cf_markets.assets().get(str(a).upper()))]
        try:
            with ThreadPoolExecutor(max_workers=8) as pool:
                got = list(pool.map(lambda a: recent_line("crypto" if kind == "Crypto" else "equity", a), line_ids))
            lines = dict(zip(line_ids, got))
        except Exception:
            lines = {}
    out = []
    if kind != "Crypto":               # 🪨 every share's report date in one database call, not one per row
        try:
            import earnings_dates as _ed
            from datetime import datetime as _dt, timedelta as _td
            from zoneinfo import ZoneInfo as _Z
            _d = _dt.now(_Z("America/New_York")).date()
            _ed.prefetch_live([a for a in watch if not str(a).upper().endswith(("=X", "=F")) and not str(a).startswith("^")],
                              [_d - _td(days=i) for i in range(7)])
        except Exception:              # noqa: BLE001
            pass
    for aid, name in watch.items():
        key = ms.asset_market_key(kind, aid)
        row = shared.get(key) or {}
        frame = ms.frame_from_row(row)
        symbol = (name if isinstance(name, str) else aid) if kind == "Crypto" else f"{name if isinstance(name, str) else aid} ({aid})"
        cf = cf_markets.assets().get(str(aid).upper()) if kind == "Stock" else None
        if cf:                         # 🛢️💱 "Gold (XAU)", "EUR/USD": the list's own names, never Yahoo's tickers
            # the code only where it says something the name doesn't: "Gold (XAU)", "Copper (HG)", but "Cotton"
            # and "Natural gas", not "Cotton (COTTON)" (9 Dec 2026: the repeat cut the names short on a phone)
            plain = cf["market"] == "forex" or cf["symbol"].lower()[:3] == cf["name"].lower()[:3]
            symbol = cf["name"] if plain else f"{cf['name']} ({cf['symbol']})"
        r = {"key": f"{kind}|{aid}", "id": aid, "symbol": symbol, "logo": "" if cf else (row.get("logo_url") or ""),
             **({"cf": {k: cf.get(k) for k in ("market", "group", "icon", "unit", "decimals")}} if cf else {}),
             "own": aid in own or str(aid).upper() in own, "cells": {}, "clusters": {}}
        try:                           # 🪨 the asset's own central bank decides within the next trading day (16 Dec 2026)
            import rocks

            rock = rocks.watch_rock(str(aid), "crypto" if kind == "Crypto" else "equity")
            if rock:
                r["rock"] = rock
        except Exception:              # noqa: BLE001  (a row never fails over its rock)
            pass
        if frame is not None and len(frame) >= 15:
            stamp = (len(frame), float(frame["close"].iloc[-1]), hour)
            fields = stored_readings.use(row, frame)
            if fields is None:
                hit = _fields.get((key, stamp))
                fields = hit if hit is not None else _remember(_fields, (key, stamp),
                                                                 signals_view.row_fields(calculate_indicators(frame), engine))
            clusters = ((fields.get("signals") or {}).get("clusters") or {})
            for c in ("trend", "stretch", "flow"):
                r["clusters"][c] = {"value": _num(fields.get(c)), "tip": signals_view.cluster_hint(c, clusters.get(c))}
            for k in ("rsi", "change_1d", "change_7d", "change_30d", "atr_pct", "volume_ratio"):
                r[k] = _num(fields.get(k))
            r["price"] = _num(fields.get("latest_price"))
            r["prev_close"] = float(frame["close"].iloc[-2])     # the big-move alert's starting point (its chart band)
            r["price_at"] = row.get("prices_updated_at")
            r["closes"] = [float(x) for x in (signals_view.closes_since(frame, 30) or frame["close"].tail(30).tolist())]
            ln = lines.get(aid) or {}
            if ln.get("closes"):
                r["line"], r["line_span"], r["line_at"] = ln["closes"], ln.get("span"), ln.get("at")
            if extra:
                hit = _cells.get((key, fp, stamp))
                if hit is None:
                    try:
                        ctx, last = stored_context(calculate_indicators(frame), kind, asset_id=aid, others=others)
                        as_of = f"{last:%-d %b %Y}"
                        hit = tc.evaluate(specs, ctx, subject_context=subject, as_of=as_of)
                    except Exception as exc:
                        hit = {c["key"]: {"error": str(exc)[:160]} for c in extra}
                    _remember(_cells, (key, fp, stamp), hit)
                cells = dict(hit)
                for c in later:
                    got = intraday.get((column_answers.def_hash(c["doc"]), f"{engine}:{aid if kind == 'Crypto' else str(aid).upper()}"))
                    if got is not None:
                        cells[c["key"]] = got
                r["cells"] = {c["key"]: _cell_out(c, cells.get(c["key"])) for c in extra}
        else:
            r["problem"] = i18n.t("Shared prices are not ready yet.")
        r["rank"] = row.get("market_rank") if kind == "Crypto" else None
        r["market_cap"] = _num(row.get("market_cap"))
        r["next_earnings"] = str(row.get("next_earnings") or "")[:10] if kind == "Stock" else ""
        from score_colours import sentiment_shown, sentiment_spread   # stored 0..100, shown -100..+100
        report, _ = ms.sentiment_from_row(row)
        r["mood"] = sentiment_shown((report or {}).get("score"))
        v = crowd.get(key) or {}
        r["crowd"] = {"up": v.get("up", 0), "down": v.get("down", 0), "alt_count": v.get("alt_count", 0),
                      "alt_avg": sentiment_shown(v.get("alt_avg")) if v.get("alt_avg") is not None else None,
                      "alt_spread": sentiment_spread(v.get("alt_spread")) if v.get("alt_spread") is not None else None}
        r["comments"] = len(comments.get(key) or [])
        r["holders"] = counts.get(key, 0)
        if fview and fview.get("f") is not None:
            st_ = fview["states"].get(str(aid) if kind == "Crypto" else str(aid).upper())
            if st_ is not None:
                info = fview["universe"].get(str(aid) if kind == "Crypto" else str(aid).upper()) or {}
                icon, hover, sort = fv.stage_cell(fview["f"], st_, info.get("pair") if kind == "Crypto" else "yahoo:" + str(aid).upper(),
                                                  earnings=info.get("next_earnings") if kind == "Stock" else None)
                r["stage"] = {"icon": icon, "tip": hover, "sort": sort}
        out.append(r)
    out.sort(key=lambda x: -((x["clusters"].get("trend") or {}).get("value") if (x["clusters"].get("trend") or {}).get("value") is not None else -1e9))
    return out


LINE_ROWS = 60                     # the recent-price line only for a watchlist-sized table


def build(db, uid: str, market: str, lang: str, mode: str | None, pick: str | None, stage: str | None) -> dict:
    started = time.time()
    with i18n.using(lang):
        p = _prefs(db, uid)
        s = p["settings"]
        kind = "Crypto" if market == "crypto" else "Stock"
        own = own_for(p, market)
        pick_key, stage_key, mode_key = KEYS[market]
        mode = mode or (s.get(mode_key) if s.get(mode_key) in ("funnel", "positions") else "watchlist")
        pick = pick or s.get(pick_key)
        stage = stage or s.get(stage_key)
        t1 = time.time()
        # The funnel view is read in every mode (kept 2 minutes), so the Dynamic funnel button can show its count.
        specs, fview, held, alerts = _both((lambda: specs_for(db, s), []),
                                           (lambda: funnel_view(db, uid, market, s, pick, stage), None),
                                           (lambda: positions_for(db, uid, market), {"assets": {}, "pos": {}, "held": {}}),
                                           (lambda: price_alerts_for(db, uid, kind), {}))
        t2 = time.time()
        watch = (fview or {}).get("assets", {}) if mode == "funnel" else held["assets"] if mode == "positions" else own
        rows = rows_for(db, kind, watch, specs, fview if mode == "funnel" else None, own)
        for r in rows:
            aid = r.get("id") or str(r.get("key", "")).partition("|")[2]
            if aid in held["held"]:
                r["held"] = held["held"][aid]
            if mode == "positions" and aid in held["pos"]:
                ps = dict(held["pos"][aid])
                ps["stop_atr"] = round(ps["stop_pct"] / r["atr_pct"], 2) if ps.get("stop_pct") is not None and r.get("atr_pct") else None
                r["pos"] = ps
        out = {"market": market, "mode": mode, "columns": [_column_head(c) for c in specs], "rows": rows,
               # 🔢 how many assets each view holds (Angus, 20 Dec 2026: "Positions (8)")
               "counts": {"watchlist": len(own), "positions": len(held["assets"]), "funnel": (fview or {}).get("count", 0)},
               "positions_at": held.get("at"), "unmatched": held.get("unmatched", 0), "price_alerts": alerts,
               "flags": {"period": s.get("show_period_changes", True) is not False,
                         "extra": s.get("show_extra_metrics", True) is not False}}
        if fview is not None and mode == "funnel":
            out["funnel"] = {k: fview.get(k) for k in ("funnels", "picked", "stage", "choices", "line", "health", "count", "more")}
        print(f"signals: {market} {mode} {len(rows)} rows in {time.time() - started:.1f}s "
              f"(prefs {t1 - started:.1f}s, columns and funnels {t2 - t1:.1f}s, rows {time.time() - t2:.1f}s)", flush=True)
        return out


def column_options(db, uid: str, lang: str) -> dict:
    import signal_groups_inspector as gi
    import table_columns

    with i18n.using(lang):
        p = _prefs(db, uid)
        try:
            saved, _ = gi.saved_configs(db)
        except Exception:
            saved = []
        groups, sets = table_columns.options(saved or [], uid)
        return {"groups": [[k if k.startswith("saved:") else k, v] for k, v in groups.items()],
                "sets": [[k, v] for k, v in sets.items()], "chosen": table_columns.chosen(p["settings"]),
                "max": table_columns.MAX_EACH}
