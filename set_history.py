"""
A Set's answer on every past day, as coloured bands behind the price chart (agreed plan, Stage B).

For each finished daily bar the Set is evaluated exactly as the dashboard would have evaluated it at that close
(group_readings.stored_context cuts the bars at that moment, so nothing later is seen). Consecutive days with the
same answer are joined into spans: [first day, last day, answer]. Spans are small however long the history, so they
are stored once per Set definition and asset (table set_history, shared by every account that looks) and only the
new days are worked out afterwards.

Bands cover the whole saved history, including the protected test period from 30 Oct 2024 (the owner's choice:
viewing only). Outcome studies, which measure, use only days before it (research rules).
"""

from __future__ import annotations

from i18n import t

import pandas as pd

import group_readings as gr
import price_basis

ANSWERS = ("yes", "no", "unknown")
COLOURS = {"yes": "rgba(34,197,94,0.22)", "unknown": "rgba(245,158,11,0.22)", "no": None}
COLOURS_WITH_NO = {**COLOURS, "no": "rgba(239,68,68,0.10)"}


def _with_weekly(ctx, done: pd.DataFrame):
    """Weekly candles built from the finished days (Monday to Sunday), so weekly members answer too."""
    loader = ctx._candle_loader

    own = ctx.asset_id

    def load(kind, asset, tf):
        if tf != "1W" or asset != own:              # another asset's weeks are never this asset's (22 Dec 2026)
            return loader(kind, asset, tf)
        from scoring import calculate_indicators

        raw = done[["open", "high", "low", "close", "volume"]]
        weekly = raw.resample("W-SUN", label="left", closed="left").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
        # The weekly readings need their indicator columns, as every other candle loader gives them; without them
        # weekly members (such as the weekly Trend) could never be read. The week holding the last day is still
        # forming unless that day is its Sunday, as in the live app.
        frame = calculate_indicators(weekly) if len(weekly) else weekly
        forming = pd.Series(False, index=frame.index)
        if len(frame) and pd.Timestamp(done.index[-1]).dayofweek != 6:
            forming.iloc[-1] = True
        frame = frame.assign(forming=forming)
        return {"frame": frame, "session": None, "source": "stored (weekly from daily)"}

    ctx._candle_loader = load
    return ctx


def context_at(frame: pd.DataFrame, kind: str, day: pd.Timestamp, asset_id: str, history=None, others=None):
    """The engine context at the close of `day` (its bar is finished, nothing later is seen). history: saved daily
    positioning for studies (study_history.SavedHistory), cut at the same day; asset_id is then its saved symbol.
    others: {asset id: daily frame with indicators}, e.g. the benchmark for relative strength ("SPY", "bitcoin" or
    "BTC-USD"), each cut at the same day so nothing later is seen."""
    now = pd.Timestamp(day) + pd.Timedelta(days=1, minutes=10)
    if now.tzinfo is None:
        now = now.tz_localize("UTC")

    def other(_k, a, tf):
        f = (others or {}).get(a)
        if f is None or tf != "1D":
            return {"error": f"No saved daily history for {a}."}
        cut = pd.Timestamp(day)
        if f.index.tz is None and cut.tzinfo is not None:
            cut = cut.tz_localize(None)
        elif f.index.tz is not None and cut.tzinfo is None:
            cut = cut.tz_localize(f.index.tz)
        f = f.loc[:cut]
        return {"frame": f.assign(forming=False), "session": None, "source": "stored"} if len(f) else {"error": "none"}

    ctx, last = gr.stored_context(frame.loc[:pd.Timestamp(day)], kind, now, asset_id=asset_id, others=other)
    if history is not None:
        ctx._derivatives_loader = history.derivatives_at(asset_id, last)
    done = frame.loc[:last]
    return _with_weekly(ctx, done), last


def daily_answers(doc: dict, frame: pd.DataFrame, kind: str, asset_id: str, *, start=None,
                  subjects: dict | None = None, warmup: int = 60, history=None,
                  direction: str = "long", others: dict | None = None) -> list[tuple[str, str]]:
    """[(YYYY-MM-DD, answer)] for every finished day from `start` (default: after `warmup` bars).
    frame: daily bars with indicators (scoring.calculate_indicators). subjects: (kind, id) -> such a frame, for
    lines pinned to another asset."""
    import prism
    import signal_groups as sg

    subjects = subjects or {}
    if others is None:              # a benchmark among the subjects (subject_frames) is read by relative strength
        others = {i: f for (k, i), f in subjects.items() if k == kind and i != asset_id}
    doc = sg.settings.plain_for_asset(doc, "set", kind, asset_id, direction=direction)   # default chart (19 Dec 2026)
    index = frame.index
    first = index[min(warmup, len(index) - 1)] if start is None else pd.Timestamp(start)
    if first.tzinfo is None and index.tz is not None:
        first = first.tz_localize(index.tz)
    out = []
    cache: dict = {}           # sequences: each earlier close is read once, however many later days look back to it

    def subject_at(day):
        def subject(k, i):
            other = subjects.get((k, i))
            if other is None:
                raise ValueError(t('No saved daily history for {i}.', i=i))
            return context_at(other, k, day, i, others=others if k == kind else None)[0]
        return subject

    def earlier(day):
        return context_at(frame, kind, day, asset_id, history, others)[0], subject_at(day)

    for day in index[index >= first]:
        ctx, last = context_at(frame, kind, day, asset_id, history, others)
        if pd.Timestamp(last) != pd.Timestamp(day):
            continue
        if len(cache) > 64:
            for old in sorted(cache)[:-32]:
                del cache[old]
        try:
            result = sg.evaluate_set(doc, ctx, subject_context=subject_at(day), earlier=earlier, earlier_cache=cache)
            answer = prism.row("", result, "")["answer"]
        except Exception:
            answer = "unknown"
        out.append((pd.Timestamp(day).strftime("%Y-%m-%d"), answer if answer in ANSWERS else "unknown"))
    return out


def spans(days: list[tuple[str, str]], existing: list | None = None) -> list[list[str]]:
    """Join consecutive days with the same answer: [[first, last, answer], ...]. New days extend `existing`."""
    out = [list(s) for s in (existing or [])]
    for day, answer in days:
        if out and out[-1][2] == answer:
            out[-1][1] = day
        else:
            out.append([day, day, answer])
    return out


def through(span_list: list) -> str | None:
    return span_list[-1][1] if span_list else None


def answer_on(span_list: list, day: str) -> str | None:
    """The answer at the close of the latest worked-out day on or before `day` (YYYY-MM-DD)."""
    found = None
    for first, last, answer in span_list:
        if first > day:
            break
        found = answer if day <= last else answer
    return found


def colours_for(times_days: list[str], span_list: list, show_no: bool = False) -> list:
    """One colour (or None) per chart bar, from the answer that held on that bar's day."""
    palette = COLOURS_WITH_NO if show_no else COLOURS
    out, i = [], 0
    for day in times_days:
        while i + 1 < len(span_list) and span_list[i + 1][0] <= day:
            i += 1
        if not span_list or span_list[0][0] > day:
            out.append(None)
            continue
        out.append(palette[span_list[i][2]])
    return out


def answers_for(times_days: list[str], span_list: list) -> list:
    """One answer (or None) per chart bar."""
    out, i = [], 0
    for day in times_days:
        while i + 1 < len(span_list) and span_list[i + 1][0] <= day:
            i += 1
        out.append(None if not span_list or span_list[0][0] > day else span_list[i][2])
    return out


def summary(span_list: list) -> dict:
    """Days and episodes per answer, for the legend."""
    days = {a: 0 for a in ANSWERS}
    episodes = {a: 0 for a in ANSWERS}
    for first, last, answer in span_list:
        days[answer] += (pd.Timestamp(last) - pd.Timestamp(first)).days + 1
        episodes[answer] += 1
    return {"days": days, "episodes": episodes}


# ----------------------------------------------------------------------------------------------- stored spans

def asset_key(kind: str, asset_id: str) -> str:
    return f"{'crypto' if kind == 'crypto' else 'equity'}:{asset_id if kind == 'crypto' else str(asset_id).upper()}"


def load(supabase, hashes: list[str], keys: list[str], doc: dict | None = None) -> dict:
    """(def hash, asset key) -> {"through", "spans"}; {} when the table is missing or unreadable."""
    if supabase is None or not hashes or not keys:
        return {}
    try:
        rows = (supabase.table("set_history").select("def_hash, asset_key, through, spans, computed_at")
                .in_("def_hash", hashes).in_("asset_key", keys).execute().data or [])
    except Exception:
        return {}
    pinned = any(price_basis.is_share(asset_key(k, i)) for k, i in subjects_of(doc or {}))     # a coin's Set can read a share
    return {(r["def_hash"], r["asset_key"]): {"through": str(r["through"]), "spans": r.get("spans") or []}
            for r in rows if not _out_of_date(r, pinned)}


# Built with another coin's prices until 25 Dec 2026 (their Yahoo tickers were wrong).
WRONG_COIN = {"crypto:arbitrum", "crypto:jupiter-exchange-solana", "crypto:ARB-USD", "crypto:JUP-USD"}


def _out_of_date(row: dict, reads_a_share: bool = False) -> bool:
    """Saved on prices the app no longer uses, so worked out again from the start and saved over: shares from before
    the switch to prices as traded (price_basis.py), and two coins that had another coin's prices."""
    stamp = row.get("computed_at")
    return price_basis.saved_before(stamp) and (reads_a_share or price_basis.is_share(row["asset_key"])
                                                or row["asset_key"] in WRONG_COIN)


def save(supabase, def_hash: str, key: str, span_list: list) -> bool:
    if supabase is None or not span_list:
        return False
    try:
        from market_store import MINIMAL

        supabase.table("set_history").upsert(
            {"def_hash": def_hash, "asset_key": key, "through": through(span_list), "spans": span_list,
             "computed_at": pd.Timestamp.now(tz="UTC").isoformat()},
            on_conflict="def_hash,asset_key", returning=MINIMAL).execute()
        return True
    except Exception:
        return False


def subjects_of(doc: dict) -> list[tuple[str, str]]:
    """Other assets the Set's lines are pinned to."""
    out = []
    for item in (doc.get("groups") or []) + (doc.get("standalone") or []):
        sub = item.get("subject")
        if sub and (sub.get("kind"), sub.get("id")) not in out:
            out.append((sub.get("kind"), sub.get("id")))
    return out


def subject_frames(doc: dict, kind: str, asset_id: str, frames) -> dict:
    """{(kind, id): daily frame} for the Set's pinned lines, plus the asset's benchmark (SPY or Bitcoin) when a line
    reads relative strength, so it is measured against the benchmark and not read as Unknown (22 Dec 2026)."""
    import json as _json
    from types import SimpleNamespace

    wanted = list(subjects_of(doc))
    if "strength.relative" in _json.dumps(doc, default=str):
        from signal_library.signals_trend import _market, benchmark_id

        probe = SimpleNamespace(kind=kind, asset_id=asset_id)
        bench = benchmark_id(probe, _market(probe))
        if bench and (kind, bench) not in wanted:
            wanted.append((kind, bench))
    out = {}
    for sk, sid in wanted:
        try:
            f = frames(sk, sid)
        except Exception:
            f = None
        if f is not None:
            out[(sk, sid)] = f
    return out


def bring_up_to_date(doc: dict, frame: pd.DataFrame, kind: str, asset_id: str, stored: dict | None,
                     subjects: dict | None = None) -> tuple[list, bool]:
    """(spans through the frame's last day, changed?). Only days after the stored ones are worked out."""
    span_list = list((stored or {}).get("spans") or [])
    last = pd.Timestamp(frame.index[-1]).strftime("%Y-%m-%d")
    done = through(span_list)
    if done and done >= last:
        return span_list, False
    start = None if not done else pd.Timestamp(done) + pd.Timedelta(days=1)
    new = daily_answers(doc, frame, kind, asset_id, start=start, subjects=subjects)
    return spans(new, span_list), bool(new)


# ----------------------------------------------------------------------------------------------- whole histories

_FRAMES: dict = {}


def full_daily(kind: str, asset_id: str) -> pd.DataFrame | None:
    """The asset's whole daily history with indicators, finished days only (Yahoo, "max"). Kept in memory for the
    day, shared by every account in this process."""
    import data_fetchers
    import signals_v2
    from scoring import calculate_indicators

    key = (kind, str(asset_id), pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d"))
    if key in _FRAMES:
        return _FRAMES[key]
    if kind == "crypto":             # a Yahoo pair such as BTC-USD (a bare "BTC" or "LINK" is a share, not the coin)
        coin = data_fetchers.resolve_crypto_id(asset_id)
        ticker = data_fetchers.YAHOO_TICKER_BY_ID.get(coin) or data_fetchers.YF_BY_COINGECKO_ID.get(coin)
        import binance_data as bn

        if ticker is None and bn.KNOWN_PAIRS.get(str(asset_id)):
            pass                                  # a checked Binance pair: use it (a guessed Yahoo ticker can be
        elif ticker is None:                      # another coin with the same symbol)
            try:
                symbol = data_fetchers._coingecko_symbol(coin)
                ticker = f"{symbol}-USD" if symbol else None
            except Exception:
                ticker = None
    else:
        ticker = str(asset_id).upper()
    frame = None
    known = kind != "crypto" or ticker in (data_fetchers.YAHOO_TICKER_BY_ID.get(coin), data_fetchers.YF_BY_COINGECKO_ID.get(coin))
    if ticker:
        raw = data_fetchers._history_from_yahoo(ticker, "max")
        if kind == "crypto" and raw is not None and len(raw):         # the same coin? (R6: this path guessed)
            same = bn.same_coin(coin, float(raw["close"].dropna().iloc[-1]))
            if same is False or (same is None and not known):
                raw = None
        if raw is not None and len(raw) >= 80:
            raw.index = pd.to_datetime(raw.index, utc=True).normalize()
            raw = raw[~raw.index.duplicated(keep="last")]
            pos = signals_v2.last_completed_position(raw.index, kind)
            if pos is not None:
                frame = calculate_indicators(raw.iloc[: pos + 1])
    if frame is None and kind == "crypto":       # no Yahoo history: Binance spot's daily candles (since 2017)
        try:
            import binance_data as bn

            pair = bn.checked_pair(str(asset_id), ticker if known else None)
            raw = bn.klines(pair, "1D", None) if pair else None
            if raw is not None and len(raw) >= 80:
                pos = signals_v2.last_completed_position(raw.index, kind)
                if pos is not None:
                    frame = calculate_indicators(raw.iloc[: pos + 1])
        except Exception:
            frame = None
    while len(_FRAMES) >= 64:                 # the oldest goes, not all of them (a big Set refilled them all)
        try:
            _FRAMES.pop(next(iter(_FRAMES)), None)
        except (RuntimeError, StopIteration):    # another download thread changed it meanwhile
            break
    _FRAMES[key] = frame
    return frame


def history_for(supabase, doc: dict, kind: str, asset_id: str, frames=full_daily) -> list | None:
    """The Set's spans on one asset through its last finished day: stored ones brought up to date and saved."""
    from column_answers import def_hash

    frame = frames(kind, asset_id)
    if frame is None or frame.empty:
        return None
    h, key = def_hash(doc), asset_key(kind, asset_id)
    stored = load(supabase, [h], [key], doc).get((h, key))
    subjects = subject_frames(doc, kind, asset_id, frames)
    span_list, changed = bring_up_to_date(doc, frame, kind, asset_id, stored, subjects)
    if changed:
        save(supabase, h, key, span_list)
    return span_list


def recent_spans(supabase, doc: dict, kind: str, asset_id: str, start, frames=full_daily) -> list:
    """The Set's spans from `start` on, quickly (5 Dec 2026, the asset page's last 30 days and the funnel view's
    charts): a saved history is brought up to date and used; without one only the days from `start` are worked out
    (a few dozen, not the whole history, which took minutes) and nothing is saved, since it is not whole."""
    from column_answers import def_hash

    frame = frames(kind, asset_id)
    if frame is None or frame.empty:
        return []
    start = pd.Timestamp(start)
    if start.tzinfo is None and frame.index.tz is not None:
        start = start.tz_localize(frame.index.tz)
    subjects = subject_frames(doc, kind, asset_id, frames)
    h, key = def_hash(doc), asset_key(kind, asset_id)
    stored = load(supabase, [h], [key], doc).get((h, key))
    if stored:
        span_list, changed = bring_up_to_date(doc, frame, kind, asset_id, stored, subjects)
        if changed:
            save(supabase, h, key, span_list)
    else:
        span_list = spans(daily_answers(doc, frame, kind, asset_id, start=start, subjects=subjects))
    first = start.strftime("%Y-%m-%d")
    return [s for s in span_list if s[1] >= first]


def strip_rows(supabase, doc: dict, assets: list[tuple[str, str, str]], progress=None, frames=full_daily) -> dict:
    """Visualize History: one row per asset, {"rows": [{key, kind, id, name, spans}], "start", "end"}."""
    rows = []
    for n, (kind, asset_id, name) in enumerate(assets):
        if progress:
            progress(n, len(assets), name)
        try:
            span_list = history_for(supabase, doc, kind, asset_id, frames)
        except Exception:
            span_list = None
        rows.append({"key": asset_key(kind, asset_id), "kind": kind, "id": asset_id, "name": name,
                     "spans": span_list or []})
    firsts = [r["spans"][0][0] for r in rows if r["spans"]]
    lasts = [r["spans"][-1][1] for r in rows if r["spans"]]
    return {"rows": rows, "start": min(firsts) if firsts else None, "end": max(lasts) if lasts else None}


# ----------------------------------------------------------------------------------------------- quick first look

QUICK_DAYS = 400       # the last year, plus a little: the chart can open on 1Y while older years are worked out


STEPS = (3, 10)            # Visualize History fills in older years in these steps (then all), for every asset in turn


FIRST_BATCH = 12          # assets downloaded before the first look when there's a time budget


def bounds(strip: dict) -> dict:
    firsts = [r["spans"][0][0] for r in strip["rows"] if r["spans"]]
    lasts = [r["spans"][-1][1] for r in strip["rows"] if r["spans"]]
    strip["start"] = min(firsts) if firsts else None
    strip["end"] = max(lasts) if lasts else None
    strip["pending"] = sum(1 for r in strip["rows"] if not r.get("full"))
    # How many years every asset has worked out so far (0 = all of them): a Years button opens once it is covered.
    open_rows = [r.get("years") or 1 for r in strip["rows"] if not r.get("full") and not r.get("todo")]
    strip["covered"] = 0 if not open_rows else min(open_rows)
    return strip


def covers(strip: dict, years: int) -> bool:
    """Can the chart show `years` (0 = all) for every asset yet?"""
    covered = strip.get("covered", 0 if not strip.get("pending") else 1)
    return covered == 0 or (years != 0 and years <= covered)


def prefetch(frames, pairs, workers: int = 6) -> None:
    """Download the assets' daily histories side by side instead of one after another (28 Nov 2026: a 28-asset
    Visualize History waited about a minute for its first year, almost all of it downloads). Each lands in the
    day's memory, so the steps after this read them at once."""
    if frames is not full_daily or len(pairs) < 2:
        return
    from concurrent.futures import ThreadPoolExecutor

    def one(pair):
        try:
            frames(*pair)
        except Exception:
            pass
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one, list(dict.fromkeys(pairs))))


def quick_rows(supabase, doc: dict, assets: list[tuple[str, str, str]], progress=None, frames=full_daily,
               budget: float | None = None) -> dict:
    """Visualize History, first look: assets whose history is saved come back whole (brought up to date with the new
    days); the others get just their last year, marked not "full" (complete_row does the rest, one at a time).
    With a budget (seconds), assets not reached in time are left to do ("todo") and complete_row starts them first
    (10 Dec 2026: a new 46-asset scan's first year took longer than the web's 100-second limit, so the page said
    "That didn't work")."""
    import time

    from column_answers import def_hash

    t0 = time.monotonic()
    h = def_hash(doc)
    keys = [asset_key(k, i) for k, i, _ in assets]
    stored = load(supabase, [h], keys, doc)
    first = assets if budget is None else assets[:FIRST_BATCH]
    prefetch(frames, [(k, i) for k, i, _ in first] + list(subjects_of(doc)))
    rows = []
    for n, (kind, asset_id, name) in enumerate(assets):
        if progress:
            progress(n, len(assets), name)
        key = asset_key(kind, asset_id)
        row = {"key": key, "kind": kind, "id": asset_id, "name": name, "spans": [], "full": True}
        if budget is not None and rows and time.monotonic() - t0 > budget and (h, key) not in stored:
            rows.append({**row, "full": False, "todo": True})
            continue
        try:
            frame = frames(kind, asset_id)
            if frame is None or frame.empty:
                rows.append(row)
                continue
            subjects = subject_frames(doc, kind, asset_id, frames)
            if (h, key) in stored:
                row["spans"], changed = bring_up_to_date(doc, frame, kind, asset_id, stored[(h, key)], subjects)
                if changed:
                    save(supabase, h, key, row["spans"])
            else:
                start = frame.index[-1] - pd.Timedelta(days=QUICK_DAYS)
                row["spans"] = spans(daily_answers(doc, frame, kind, asset_id, start=start, subjects=subjects))
                row["full"] = False
                row["years"] = 1
        except Exception:
            pass
        rows.append(row)
    return bounds({"rows": rows})


def complete_row(supabase, doc: dict, strip: dict, frames=full_daily) -> str | None:
    """One step of filling in older years: the asset with the fewest years so far gets its next step (3 years, then 10,
    then all of them, when it is saved like any whole history), so every asset reaches 3 years before any goes to 10,
    and the chart's 3Y, 10Y and All open one after another. Returns the asset's name (None when all are done)."""
    todo = [r for r in strip["rows"] if r.get("todo")]
    if todo:                                               # not started yet: its last year first, like quick_rows
        row = todo[0]
        row.pop("todo", None)
        row["full"] = True
        try:
            frame = frames(row["kind"], row["id"])
            if frame is not None and not frame.empty:
                subjects = subject_frames(doc, row["kind"], row["id"], frames)
                start = frame.index[-1] - pd.Timedelta(days=QUICK_DAYS)
                row["spans"] = spans(daily_answers(doc, frame, row["kind"], row["id"], start=start, subjects=subjects))
                row["full"], row["years"] = False, 1
        except Exception:
            pass
        bounds(strip)
        return row["name"]
    open_rows = [r for r in strip["rows"] if not r.get("full")]
    if not open_rows:
        return None
    row = min(open_rows, key=lambda r: r.get("years") or 1)
    have = row.get("years") or 1
    nxt = next((y for y in STEPS if y > have), 0)
    try:
        frame = frames(row["kind"], row["id"])
        if frame is None or frame.empty or not row["spans"]:
            raise ValueError("no history")
        if nxt == 0:                                       # the rest: the whole history, saved for next time
            row["spans"] = history_for(supabase, doc, row["kind"], row["id"], frames) or row["spans"]
            row["full"] = True
        else:
            first = pd.Timestamp(row["spans"][0][0])
            first = first.tz_localize(frame.index.tz) if first.tzinfo is None and frame.index.tz is not None else first
            older_frame = frame[frame.index < first]
            start = max(frame.index[-1] - pd.Timedelta(days=365 * nxt + 35),
                        frame.index[min(60, len(frame.index) - 1)])    # daily_answers' warm-up, as a whole history
            subjects = subject_frames(doc, row["kind"], row["id"], frames)
            older = []
            if len(older_frame) and older_frame.index[-1] >= start:
                older = daily_answers(doc, older_frame, row["kind"], row["id"], start=start, subjects=subjects)
            joined = spans(older)
            for first_day, last_day, answer in row["spans"]:
                if joined and joined[-1][2] == answer:
                    joined[-1][1] = last_day
                else:
                    joined.append([first_day, last_day, answer])
            row["spans"] = joined
            row["years"] = nxt
            if not older:                                  # nothing older than this: the history is whole
                row["full"] = True
                from column_answers import def_hash

                save(supabase, def_hash(doc), row["key"], row["spans"])
    except Exception:
        row["full"] = True                                 # never retry forever on one asset
    bounds(strip)
    return row["name"]