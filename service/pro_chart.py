"""The Pro chart for the new app: the classic chart's data (lw_chart.build_payload), built the same way the classic
app builds it (_tv_candles and _tv_chart in app.py), without Streamlit. The browser draws it with a port of
lw_chart.js and lw_draw.js (web/src/pages/asset/pro/).

options(): what the chart controls can offer for one asset (candle sizes, ranges, indicators, Sonar markers, Sets).
payload(): the chart itself for one choice of candle size, range and indicators.
"""
from __future__ import annotations

import threading
import time

import pandas as pd

import chart_candles
import chart_data
import chart_plan
import i18n
import lw_chart

LIQ_KEY, FVG_KEY, SP_KEY, SENT_KEY = "liq", "fvg", "single_prints", "sentiment"
SP_INTERVALS = ("5m", "15m", "30m", "1h", "4h")
ICONS = {"sma200": "📏", "ichimoku": "☁️", "cipher": "📡", "sonar_marks": "🛰️", "shapes": "📐", "rsi": "🌡️",
         "macd": "〰️", "stoch": "🎚️", "stochrsi": "🎛️", "adx": "🧭", "obv": "📊"}
SONAR_LABELS = {"trend_turn_up": "🔺 Trend turn up", "trend_turn_down": "🔻 Trend turn down", "long_cross": "🟢 Green dot",
                "short_cross": "🔴 Red dot", "red_cross": "❌ Red cross", "red_diamond": "♦️ Red diamond",
                "blood_diamond": "🩸 Blood diamond", "yellow_cross": "⚠️ Yellow cross", "strength_candle": "🔶 Strength"}

_frames: dict = {}
_lock = threading.Lock()
FRAME_TTL = 60          # seconds: candles with indicators, shared by everyone looking at the same chart


def _kind(asset_type: str) -> str:
    return "crypto" if asset_type == "Crypto" else "equity"


def _stored_daily(db, asset_type: str, aid: str):
    """The shared daily prices (asset_market), for coins neither Binance nor Yahoo has candles for."""
    import market_store

    key = market_store.asset_market_key(asset_type, aid)
    try:
        return market_store.frame_from_row(market_store.load_shared_market(db, [key]).get(key))
    except Exception:
        return None


def _brief(error: str) -> bool:
    """The source didn't answer this time (as against: it has no candles for this asset)."""
    return error.startswith(("Could not load", "Binance sent no", "Binance did not", "Yahoo Finance returned no"))


def _plain_error(error: str) -> str:
    """What a member reads when candles fail (25 Dec 2026): never a raw error or a source's own code. The details stay in
    the log. Any other sentence (a range too long for a size) is already written for members."""
    if _brief(error):
        return i18n.t("The chart couldn't load just now. Please try again.")
    if error.startswith(("Neither Binance", "Yahoo Finance's")) or error.endswith(" in this range."):
        return i18n.t("No candles of this size for this asset. Try the daily chart.")
    return error


def candles_with_indicators(db, asset_type: str, aid: str, interval: str, range_key: str) -> dict:
    """{frame, start, session, source} or {error}. As app._tv_candles, cached for a minute across members."""
    from chart_indicators import add_chart_only
    from scoring import calculate_indicators

    token = (asset_type, aid, interval, range_key)
    with _lock:
        hit = _frames.get(token)
        if hit and time.time() - hit[0] < FRAME_TTL:
            return hit[1]
    kind = _kind(asset_type)
    loaded = chart_candles.load_candles(kind, aid, interval, range_key)
    if loaded["error"]:
        print(f"chart {asset_type}|{aid} {interval}: {str(loaded['error'])[:200]}", flush=True)
    if loaded["error"] and interval in ("1D", "1W", "1Mo") and chart_candles.availability(interval, range_key)[0]:
        daily = _stored_daily(db, asset_type, aid)
        if daily is not None and not daily.empty:
            base = daily[["open", "high", "low", "close", "volume"]]
            candles = (chart_data.group_daily(base) if interval == "1D" else chart_data.group_weekly(base)
                       if interval == "1W" else chart_candles.group_monthly(base))
            if len(candles) >= chart_data.MIN_CANDLES:
                candles = (chart_candles.mark_forming(candles) if interval == "1Mo"
                           else chart_data.mark_forming(candles, interval, kind))
                days = chart_data.RANGE_DAYS[range_key]
                start = candles.index[0] if days is None else max(
                    candles.index[0], pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days))
                loaded = {"candles": candles, "start": start, "session": None, "error": None,
                          "source": (i18n.t("Saved daily prices (the live candles couldn't load just now)")
                                      if asset_type != "Crypto" or _brief(loaded["error"]) else
                                      i18n.t("Shared daily prices (neither Binance nor Yahoo has candles for this coin)"))
                          + (i18n.t(", grouped into weeks") if interval == "1W" else
                             i18n.t(", grouped into months") if interval == "1Mo" else "")}
    if loaded["error"]:
        return {"error": _plain_error(loaded["error"])}
    candles = loaded["candles"]
    frame = calculate_indicators(candles[["open", "high", "low", "close", "volume"]])
    frame["forming"] = candles["forming"]
    frame = add_chart_only(frame)
    out = {"frame": frame, "start": loaded.get("start"), "session": loaded.get("session"),
           "source": loaded.get("source") or ""}
    with _lock:
        if len(_frames) > 200:
            _frames.clear()
        _frames[token] = (time.time(), out)
    return out


def _earnings(db, aid: str):
    """(past report days, next report day or None) for a stock."""
    import market_store

    past, nxt = [], None
    try:
        past = list(market_store.held_report_dates(market_store.load_earnings_history(db, aid.upper())))
    except Exception:
        past = []
    try:
        key = market_store.asset_market_key("Stock", aid.upper())
        nxt = market_store.earnings_from_rows(market_store.load_shared_market(db, [key])).get(aid.upper())
    except Exception:
        nxt = None
    return past, nxt


def _liquidation(db, aid: str):
    import market_store

    try:
        rows = (db.table("asset_market").select("liq_levels, liq_updated_at")
                .eq("asset_key", market_store.asset_market_key("Crypto", aid)).limit(1).execute().data or [])
    except Exception:
        return None
    if not rows or not isinstance(rows[0].get("liq_levels"), dict):
        return None
    record = dict(rows[0]["liq_levels"])
    record["updated_at"] = rows[0].get("liq_updated_at")
    return record


def _events(asset_type: str = "", aid: str = ""):
    """Fed, CPI and jobs for every asset, plus the decisions of the asset's own central bank(s) (16 Dec 2026, phase 5
    C1: "the bank of each currency it trades in"). Lines show decisions as they happened, moves included."""
    import macro_calendar as mc

    out = [e for e in mc.events() if e.get("kind") in ("fomc", "cpi", "jobs")]
    try:
        import central_banks as cb

        kind = "crypto" if asset_type == "Crypto" else "equity"
        tab = cb.table()
        by_day: dict = {}
        for bank in cb.banks_for(aid, kind):
            if bank == "Fed":
                continue
            moved = {m["scheduled"]: m["actual"] for m in tab["moves"] if m["bank"] == bank}
            for s in tab["banks"][bank]["dates"]:
                by_day.setdefault(moved.get(s, s), []).append(bank)
        for day, banks in by_day.items():    # two banks the same day (EURGBP, 16 Dec 2027): one line, both names
            on = cb.date.fromisoformat(day)
            out.append({"kind": "bank", "short": " · ".join(banks), "name": " and ".join(cb.name(b) for b in banks),
                        "at": min(cb.decision_time_utc(b, on) for b in banks)})
    except Exception as exc:                     # noqa: BLE001  (the chart still draws without the bank lines)
        print(f"pro_chart: bank lines skipped: {type(exc).__name__}: {exc}", flush=True)
    return out


def _single_prints(asset_type: str, aid: str, frame) -> list:
    try:
        import single_prints

        loaded = chart_candles.load_candles(_kind(asset_type), aid, "30m", "1M")
        if loaded.get("error"):
            return []
        return single_prints.payload(single_prints.zones(loaded["candles"], loaded.get("session")), frame.index)
    except Exception:
        return []


def set_options(db, owner_id: str) -> dict:
    """key -> (name, document) for Sets that can be drawn as bands: the provided ones and the member's own that read
    daily or weekly candles only (as app._chart_set_options)."""
    import column_answers
    import perspectives
    import signal_groups_inspector as gi
    import table_columns

    def named(doc: dict, name: str, tail: str = "") -> str:
        icons = perspectives.icons(doc)
        return f"{name} {icons}{tail}".replace("  ", " ") if icons else f"{name}{tail}"

    out = {}
    for key, doc in table_columns.provided_sets().items():
        if not doc["name"].endswith("(demo)"):
            out[key] = (named(doc, doc["name"], " (provided)"), doc)
    try:
        saved, _ = gi.saved_configs(db)
    except Exception:
        saved = []
    for c in saved or []:
        if c.get("kind") != "set" or not c.get("versions"):
            continue
        doc = c["versions"][-1].get("body") or {}
        if doc.get("decision") and set(column_answers.timeframes(doc)) <= {"1D", "1W"}:
            out[f"saved:{c['id']}"] = (named(doc, c["name"]), doc)
    return out


def _bands(db, owner_id: str, asset_type: str, aid: str, band: str, show_no: bool, frame) -> dict | None:
    import column_answers  # noqa: F401  (set_history needs it loaded)
    import set_history

    found = set_options(db, owner_id).get(band)
    if not found:
        return None
    doc = found[1]
    kind = _kind(asset_type)
    span_list = set_history.history_for(db, doc, kind, aid if kind == "crypto" else aid.upper())
    if not span_list:
        return {"none": i18n.t("No long daily history is available for this asset, so the Set can't be shown on the chart.")}
    days = [pd.Timestamp(x).strftime("%Y-%m-%d") for x in frame.index]
    stats = set_history.summary(span_list)
    return {"colors": set_history.colours_for(days, span_list, show_no),
            "answers": set_history.answers_for(days, span_list), "name": doc.get("name") or "Set",
            "legend": (i18n.t("{name}: green = Yes ({n} times since {year}), amber = Unknown", name=doc.get("name"),
                              n=stats["episodes"]["yes"], year=span_list[0][0][:4])
                       + (i18n.t(", red = No") if show_no else ""))}


def options(db, owner_id: str, asset_type: str, lang: str) -> dict:
    with i18n.using(lang):
        sets = [{"key": k, "name": v[0]} for k, v in set_options(db, owner_id).items()]
        return {
            "intervals": list(chart_candles.INTERVALS),
            "ranges": list(chart_candles.RANGES),
            "indicators": [[k, f"{ICONS.get(k, '')} {i18n.t(v['label'])}".strip()] for k, v in chart_plan.INDICATORS.items()]
                          + ([[LIQ_KEY, i18n.t("🔥 Liquidation levels")]] if asset_type == "Crypto" else [])
                          + [[FVG_KEY, i18n.t("🕳️ Fair value gaps")], [SP_KEY, i18n.t("📍 Single prints")],
                             [SENT_KEY, i18n.t("📰 News sentiment")]],
            "single_print_intervals": list(SP_INTERVALS),
            "sonar_marks": [[k, SONAR_LABELS[k], v[4]] for k, v in lw_chart.SONAR_MARKS.items()],
            "sonar_default": list(lw_chart.SONAR_DEFAULT),
            "sets": sets,
        }


def payload(db, owner_id: str, asset_type: str, aid: str, ask, lang: str, title: str = "") -> dict:
    """The classic chart's data for one choice. `ask` carries interval, range, indicators, overlay, sonar_marks,
    dot_buildup, earnings, events, fvg, single_prints, band, band_no, dark, price_px."""
    with i18n.using(lang):
        usable, reason = chart_candles.availability(ask.interval, ask.range)
        if not usable:
            return {"error": i18n.t(reason), "nearest": chart_candles.nearest_range(ask.interval, ask.range)}
        tv = candles_with_indicators(db, asset_type, aid, ask.interval, ask.range)
        if tv.get("error"):
            return {"error": i18n.t(tv["error"])}
        frame = tv["frame"]
        wanted = set(ask.indicators or [])
        chosen = [k for k in chart_plan.INDICATORS if k in wanted]
        layout = chart_plan.plan(chosen, frame.columns, overlay_curves=bool(ask.overlay))
        layout["sonar_marks"] = [k for k in (ask.sonar_marks or []) if k in lw_chart.SONAR_MARKS] \
            if ask.sonar_marks is not None else None
        layout["dot_buildup"] = bool(ask.dot_buildup)
        past, nxt = (_earnings(db, aid) if asset_type != "Crypto" and ask.earnings else ([], None))
        liq = _liquidation(db, aid) if asset_type == "Crypto" and LIQ_KEY in wanted else None
        data = lw_chart.build_payload(
            frame, layout, kind=_kind(asset_type), interval=ask.interval, range_key=ask.range,
            session=tv.get("session"), range_start=tv.get("start"),
            view_key=f"{asset_type}:{aid}|{ask.interval}|{ask.range}",
            price_px=max(220, min(1100, int(ask.price_px or 460))), dark=bool(ask.dark),
            past_reports=past, next_report=nxt, liquidation=liq, source=tv.get("source") or "", title=title,
            events=_events(asset_type, aid) if ask.events else (),
        )
        data.pop("lib", None)
        data["fvg"] = FVG_KEY in wanted
        data["single_prints"] = _single_prints(asset_type, aid, frame) \
            if SP_KEY in wanted and ask.interval in SP_INTERVALS else []
        note = ""
        if ask.band:
            try:
                bands = _bands(db, owner_id, asset_type, aid, ask.band, bool(ask.band_no), frame)
            except Exception as exc:
                bands = {"none": i18n.t("Could not work out the Set's history: {str_exc_160}", str_exc_160=str(exc)[:160])}
            if bands and bands.get("colors"):
                data["zones"], data["zones_legend"] = bands["colors"], bands["legend"]
                data["zones_answers"], data["zones_name"] = bands["answers"], bands["name"]
            elif bands:
                note = bands.get("none") or ""
        if SENT_KEY in wanted:
            add_sentiment(db, data, frame, asset_type, aid)
        data["skipped"] = layout.get("skipped") or []
        return {"payload": data, "note": note}


def ladder(db, asset_type: str, aid: str, interval: str, range_key: str) -> dict:
    """🪜 What the ladder helper needs (ladder_helper.py; the plan itself is worked out in the page): the latest daily
    close and ATR 14, this asset's regime (the Market choice starts from it), and the last swing on the chart's candles
    for a long and for a short (the Fibonacci orders are measured on it when no Fibonacci is drawn)."""
    import ladder_helper as lh

    daily = candles_with_indicators(db, asset_type, aid, "1D", "1Y")
    if daily.get("error") or daily["frame"] is None or len(daily["frame"]) < 15:
        return {"ok": False}
    frame = daily["frame"]
    try:
        price, atr = float(frame["close"].iloc[-1]), float(frame["atr"].iloc[-1])
    except (KeyError, TypeError, ValueError):
        return {"ok": False}
    if not (price > 0 and atr > 0):
        return {"ok": False}
    try:
        import regime

        label = (regime.latest_regime(frame) or {}).get("label")
    except Exception:
        label = None
    chart = candles_with_indicators(db, asset_type, aid, interval, range_key) if interval != "1D" or range_key != "1Y" else daily
    def last(frame) -> dict:
        out = {}
        for side in ("long", "short"):
            try:
                out[side] = lh.last_swing(frame, side)
            except Exception:
                out[side] = None
        return out

    swings = last(chart["frame"]) if not chart.get("error") else {}
    exit_swings = last(frame)           # the safety exit's swing point: always the daily chart, never the one on screen
    return {"ok": True, "price": price, "atr": atr, "regime": label,
            "regime_words": {k: i18n.t(v) for k, v in lh.REGIME_WORDS.items()}, "swings": swings, "exit_swings": exit_swings,
            "styles": lh.STYLES, "stop_beyond": lh.STOP_BEYOND, "fib_sets": {str(k): v for k, v in lh.FIB_SETS.items()},
            "fib_stop_beyond": lh.FIB_STOP_BEYOND}


def add_sentiment(db, data: dict, frame, asset_type: str, aid: str) -> None:
    """📰 A pane under the price with the asset's news sentiment and its market's (crypto or stock), -100..+100.
    Each candle shows the latest score known when it closed, so a score holds until the next update."""
    import market_store
    import sentiment_series

    if not len(frame):
        return
    asset = market_store.asset_market_key(asset_type, aid)
    market = "crypto" if asset_type == "Crypto" else "stock"
    stamps = [pd.Timestamp(t).timestamp() for t in frame.index]
    ends = stamps[1:] + [time.time()]               # a candle's close: the next one's open, the newest one now
    found = sentiment_series.history(db, [asset, market], since=stamps[0] - 14 * 86400)
    mine, wide = sentiment_series.step_values(ends, found[asset]), sentiment_series.step_values(ends, found[market])
    if not any(v is not None for v in mine + wide):
        return
    pane = len(data["panes"])
    data["panes"].append({"title": i18n.t("News sentiment"), "height": 140, "fixed": [-100, 100]})
    data["series"].append({"id": "sent_asset", "type": "line", "name": i18n.t("This asset"), "pane": pane, "values": mine,
                           "color": "#c69420", "width": 2, "style": "solid", "scale": None, "legend": True, "alpha": 1.0})
    data["series"].append({"id": "sent_market", "type": "line", "pane": pane, "values": wide, "color": "#5b8def", "width": 1.5,
                           "name": i18n.t("Crypto market") if market == "crypto" else i18n.t("Stock market"),
                           "style": "dashed", "scale": None, "legend": True, "alpha": 1.0})
    data["guides"].append({"series": "sent_asset", "value": 0, "color": "#9ca3af", "style": "dotted"})
