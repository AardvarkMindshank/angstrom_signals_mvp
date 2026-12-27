"""Shared price history and sentiment, written once and read by every account.

The background worker replaces prices on the technical clock and sentiment on
the sentiment clock. A session writes a row only when that asset has none yet.
"""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone

import pandas as pd

import price_basis
from data_fetchers import crypto_ticker, fetch_crypto_data, fetch_stock_data, period_for_days
from market_store import (
    asset_market_key,
    frame_from_row,
    load_market_columns,
    load_market_moods,
    load_shared_market,
    row_timestamp,
    save_market_mood,
    save_price_frame,
    price_payload,
    recent_closes,
    save_price_payloads,
    save_sentiment,
    sentiment_from_row,
    sentiment_refresh_due,
    technical_refresh_due,
)
from sentiment import (
    MACRO_MOODS,
    analyze_market_mood,
    analyze_market_sentiment,
    sentiment_query,
    sentiment_ready,
)

PRICE_HISTORY_CAP = 730
# How many sentiment writes one worker run will start. The oldest go first.
SENTIMENT_BATCH = 4


def canonical_asset_id(kind: str, asset_id: str) -> str:
    """The id stored on the shared row."""
    return asset_market_key(kind, asset_id).split("|", 1)[1]


def next_update(stored_at: float | None, interval: float) -> float | None:
    """When the next shared update is due. None when nothing has been saved yet."""
    if stored_at is None:
        return None
    return float(stored_at) + float(interval)


def slice_history(frame: pd.DataFrame | None, days: int) -> pd.DataFrame:
    """The tail of stored bars this account uses for its own score and chart."""
    if frame is None or frame.empty:
        return pd.DataFrame() if frame is None else frame
    count = max(15, int(days or 200))
    return frame.tail(count)


def symbol_of(label: str | None) -> str | None:
    """The ticker in a watchlist name, "Aptos (APT)" → "APT"; None when there is none."""
    import re

    m = re.search(r"\(([A-Za-z0-9]{1,12})\)\s*$", str(label or ""))
    return m.group(1).upper() if m else None


def with_crypto_sources(supabase, catalog: dict) -> dict:
    """The catalog with each coin's checked price source known before fetching (11 Dec 2026). The crypto universe
    table holds every top coin's Binance pair (or Yahoo ticker) and symbol, but the candle loaders only learned them
    when a funnel happened to load the universe on that pass; otherwise each coin's symbol was asked of CoinGecko, which
    often refuses the worker (429), and the coin went unpriced. Now the universe rows for just the catalog's coins are
    read (a small request), their sources registered, and a symbol added to any coin's name that lacks one ("Stacks"
    -> "Stacks (STX)") so the fetch has it without CoinGecko. Anything going wrong leaves the catalog as it was."""
    try:
        import binance_data as bn

        # Every coin, not only those without a known pair (12 Dec 2026): the funnels load the whole universe earlier in
        # the pass, so most pairs were already known, their symbols were then never added, and with CoinGecko refusing
        # OpenEden went unpriced on every pass.
        ids = sorted({str(a) for k, a in catalog if k == "Crypto"})
        if not ids:
            return catalog
        rows = []
        for i in range(0, len(ids), 200):
            rows += (supabase.table("crypto_universe").select("coin_id, symbol, pair, included, reason")
                     .in_("coin_id", ids[i:i + 200]).execute().data or [])
        import crypto_universe

        crypto_universe.register([r for r in rows if r.get("pair")])           # left off the funnels' list or not
        bn.NOT_ON_BINANCE.update(r["coin_id"] for r in rows if crypto_universe.not_on_binance(r))
        bn.ask_coins(ids)                                                     # the rest, in one request
        symbols = {r["coin_id"]: str(r.get("symbol") or "").upper() for r in rows}
        import data_fetchers

        data_fetchers.COIN_LIST_SYMBOLS.update({c: s for c, s in symbols.items() if s.isalnum() and len(s) <= 12})
        out = dict(catalog)
        for (kind, aid), name in catalog.items():
            sym = symbols.get(str(aid)) if kind == "Crypto" else None
            if sym and sym.isalnum() and len(sym) <= 12 and not symbol_of(name):
                out[(kind, aid)] = f"{name or aid} ({sym})"
        return out
    except Exception as exc:
        print(f"Crypto sources not read: {type(exc).__name__}")
        return catalog


def fetch_bars(kind: str, asset_id: str, days: int, label: str | None = None):
    """One price download. The same bars are then stored for every account."""
    span = max(15, min(int(days or 200), PRICE_HISTORY_CAP))
    if kind == "Crypto":
        return fetch_crypto_data(asset_id, span, symbol_of(label))
    return fetch_stock_data(asset_id, period=period_for_days(span))


def create_price_row(supabase, kind: str, asset_id: str, days: int):
    """Save the first price history for an asset that has none.

    Returns the bars, an error, and whether the row was stored. The bars are
    still returned when storage is not ready, so this session can score them.
    """
    frame, err = fetch_bars(kind, asset_id, max(int(days or 200), 200))
    if err or frame is None or frame.empty or len(frame) < 15:
        return pd.DataFrame(), err or "No price history.", False
    saved = save_price_frame(supabase, kind, asset_id, frame)
    if not saved:
        print("Shared prices could not be saved. Run the latest supabase_rls.sql.")
    return slice_history(frame, days), None, saved


def read_or_create_bars(supabase, kind: str, asset_id: str, days: int):
    """Stored bars, or one new save when this asset has no price history yet.

    A row that exists is returned as it was saved, even when the next update is due.
    The third value is True only when this call wrote the first row.
    """
    key = asset_market_key(kind, asset_id)
    row = load_shared_market(supabase, [key]).get(key)
    frame = frame_from_row(row)
    if len(frame) >= 15:
        return slice_history(frame, days), None, False
    created, err, saved = create_price_row(supabase, kind, asset_id, days)
    if err:
        return pd.DataFrame(), err, False
    return created, None, saved


def ensure_new_asset(supabase, kind: str, asset_id: str, label: str, days: int) -> None:
    """Write the first sentiment and prices when this asset is not stored yet."""
    key = asset_market_key(kind, asset_id)
    row = load_shared_market(supabase, [key]).get(key) or {}
    if len(frame_from_row(row)) < 15:
        _created, _err, _saved = create_price_row(supabase, kind, asset_id, days)
        row = load_shared_market(supabase, [key]).get(key) or row
    report, _stored_at = sentiment_from_row(row)
    if report and report.get("ok"):
        return
    if not sentiment_ready():
        return
    ticker = crypto_ticker(asset_id) if kind == "Crypto" else asset_id
    report = analyze_market_sentiment(sentiment_query(kind, label, ticker), True)
    if report.get("ok"):
        save_sentiment(supabase, kind, asset_id, report, time.time())


def refresh_price_catalog(supabase, catalog: dict, days: int) -> dict:
    """Replace price history that is missing or older than the technical clock.

    catalog maps (kind, asset_id) to a display label. The returned frames are
    keyed by (kind, canonical id) and still need slicing to one account's history.
    """
    keys = [asset_market_key(kind, asset_id) for kind, asset_id in catalog]
    # Only the save times are read here. A stored history is downloaded only for an asset that isn't refreshed on
    # this pass (StoredFrames, on first use): reading every history every 5 minutes used most of the database's
    # monthly egress allowance.
    # With the save times come the sparkline closes, to tell whether fetched prices differ from the stored ones.
    stamps = load_market_columns(supabase, keys, "prices_updated_at, closes_updated_at, closes") if keys else {}
    now = datetime.now(timezone.utc)
    # (A minute's margin, see below.) Only the coins fetched on this pass have their sources looked up.
    due_now = {ka for ka in catalog if stamps.get(asset_market_key(*ka)) is None
               or technical_refresh_due(row_timestamp(stamps.get(asset_market_key(*ka)), "prices_updated_at"), margin=60)}
    if due_now:
        catalog = {**catalog, **with_crypto_sources(supabase, {ka: catalog[ka] for ka in due_now})}
    touched: list = []
    frames = StoredFrames(supabase)
    refreshed = 0
    batch: list = []
    for kind, asset_id in catalog:
        identity = canonical_asset_id(kind, asset_id)
        row = stamps.get(asset_market_key(kind, asset_id))
        frame = None
        # A minute's margin (29 Nov 2026): the worker starts every 5 minutes but saves partway through a run, so prices
        # were a few seconds short of 5 minutes at the next start, skipped, and read back from the database instead
        # (about 2.5 MB), refreshing only every 10 minutes. Now each pass refreshes them.
        if (kind, asset_id) in due_now:
            try:
                fetched, err = fetch_bars(kind, asset_id, days, catalog.get((kind, asset_id)))
            except Exception as exc:
                print(f"Price refresh failed for {identity}: {exc}")
                fetched, err = None, str(exc)
            if err:
                print(err)
            elif fetched is not None and len(fetched) >= 15:
                payload = price_payload(kind, asset_id, fetched)      # saved together below, a few per request
                if payload and unchanged(row, payload, now):
                    touched.append(payload)
                elif payload:
                    batch.append(payload)
                frame = fetched
        if frame is not None and len(frame) >= 15:
            frames[(kind, identity)] = frame
        else:
            frames.later(kind, identity, asset_market_key(kind, asset_id))
    refreshed += save_price_payloads(supabase, batch)
    import stored_readings

    if touched:
        refreshed += save_price_payloads(supabase, [checked_only(p) for p in touched])
        for p in touched:
            stored_readings.remember_daily(p["asset_key"], p.get("readings"))

    recorded = stored_readings.flush_daily(supabase)
    print(f"Shared prices: {refreshed} refreshed ({len(touched)} unchanged, only marked checked), {len(frames)} fetched, "
          f"{len(frames.pending)} stored if needed; "
          f"{recorded} daily readings offered to the record.")
    return frames


def unchanged(stored: dict | None, payload: dict, now: datetime) -> bool:
    """Are freshly fetched prices the same as the stored ones? (10 Dec 2026: Supabase warned the Disk IO budget was
    running low. Every 5 minutes the worker rewrote each asset's whole history, about 500 bars, though for a stock
    outside its session and at weekends nothing had changed; those rewrites were most of the database's writing.)
    The stored sparkline closes stand for the stored prices only when both were saved in the same write (the app saves
    closes on their own, at another time); the newest close moves with almost any trade. Once an hour, in the first
    few minutes, every history is saved in full anyway, so nothing a closes match could miss stays for long."""
    if not stored or now.minute < 5:
        return False
    saved = stored.get("prices_updated_at")
    if price_basis.old(stored.get("asset_key"), saved):      # older days are on the old share prices; the closes can't tell
        return False
    if not saved or stored.get("closes_updated_at") != saved:
        return False
    stored_closes = recent_closes(stored.get("closes") or [])
    return len(stored_closes) >= 2 and stored_closes == payload.get("closes")


def checked_only(payload: dict) -> dict:
    """The small write for unchanged prices: only the save times move, so the stored history isn't rewritten."""
    return {key: payload[key] for key in ("asset_key", "kind", "asset_id", "prices_updated_at", "closes_updated_at")}


class StoredFrames(dict):
    """Price frames by (kind, id): the ones fetched on this pass, and the stored history of the others, read from
    the database only when something asks for it (then kept for the rest of the pass)."""

    def __init__(self, supabase):
        super().__init__()
        self.supabase = supabase
        self.pending: dict = {}

    def later(self, kind, identity, key) -> None:
        self.pending[(kind, identity)] = key

    def get(self, item, default=None):
        if item in self:
            return self[item]
        if item not in self.pending:
            return default
        # The first one asked for brings every waiting asset with it, in one request (29 Nov 2026: one request per
        # asset, about 40 a pass, each a line in the database's logs). The same rows, read once.
        waiting = dict(self.pending)
        self.pending.clear()
        try:
            rows = load_shared_market(self.supabase, list(waiting.values()))
        except Exception:
            rows = {}
        for it, key in waiting.items():
            frame = frame_from_row(rows.get(key))
            if frame is not None and len(frame) >= 15:
                self[it] = frame
        return self[item] if item in self else default


def _force_market_mood() -> bool:
    """True only when this worker run was started to rewrite both market reports."""
    return os.getenv("FORCE_MARKET_MOOD", "").strip().lower() in {"1", "true", "yes"}


def _previous_report(row) -> dict | None:
    """The stored report on a shared row, so known articles keep their scores."""
    report = (row or {}).get("sentiment_report") if isinstance(row, dict) else None
    return report if isinstance(report, dict) and report.get("ok") else None


def _save_mood(supabase, spec: dict, force: bool = False, previous: dict | None = None, stories=None) -> bool:
    report = analyze_market_mood(spec["key"], spec["label"], spec["query"], True, force=force or bool(stories),
                                 previous=None if force else previous, stories=stories)
    if report.get("ok"):
        save_market_mood(supabase, spec["key"], spec["query"], report, time.time())
        groups = report.get("gauges") or []
        readings = sum(len(group.get("items") or []) for group in groups)
        sources = sorted({
            str(item.get("source"))
            for group in groups
            for item in (group.get("items") or [])
            if item.get("source")
        })
        tail = f" ({', '.join(sources)})" if sources else ""
        cover = report.get("coverage") or {}
        print(f"Saved {spec['label']} sentiment with {readings} readings{tail}; news: {cover.get('events')} "
              f"stories from {cover.get('sources')} publishers ({cover.get('level')}), model {report.get('model')}.")
        return True
    print(f"Sentiment skipped for {spec['label']}: {report.get('reason') or 'not saved'}")
    return False


def refresh_market_moods(supabase, max_age_hours: float | None = None) -> int:
    """Rewrite the crypto and stock Market sentiment cards (the same code and data as refresh_due_sentiment) when
    older than max_age_hours (None: always). Used just before each Morning Outlook edition (run_briefings.py) and
    the daily video, so both tell that morning's news and match each other; the 12-hour clock restarts from here.
    (2 Dec 2026: only the video refreshed, so the Asia & Europe Outlook, made first, repeated the night before's.)
    Returns how many were rewritten."""
    try:                    # ETF flows, funding, open interest, liquidations and stablecoins come from the database: without
        import market_gauges            # this the Outlook's and the video's jobs scored the card without them (27 Dec 2026)

        market_gauges.configure(supabase)
    except Exception as exc:
        print(f"Market sentiment: the database readings are left out ({type(exc).__name__})")
    try:
        import ai_providers
        import sentiment as _sentiment

        _sentiment.set_provider(ai_providers.app_choice(supabase, "sentiment"))
    except Exception as exc:
        print(f"Sentiment AI choice not read: {exc}")
    if not sentiment_ready():
        print("Market sentiment refresh skipped: no sentiment AI key.")
        return 0
    moods = load_market_moods(supabase) or {}
    done = 0
    for spec in MACRO_MOODS:
        row = moods.get(spec["key"]) if isinstance(moods, dict) else None
        stored = row_timestamp(row, "sentiment_updated_at")
        if max_age_hours is not None and stored is not None and time.time() - stored < max_age_hours * 3600:
            print(f"Market sentiment for {spec['label']} is {(time.time() - stored) / 60:.0f} minutes old: kept.")
            continue
        try:
            _save_mood(supabase, spec, previous=_previous_report(row))
            done += 1
        except Exception as exc:
            print(f"Market sentiment refresh failed for {spec['label']}: {str(exc)[:160]}")
    return done


def _save_asset_sentiment(supabase, kind: str, asset_id: str, label: str, previous: dict | None = None, stories=None) -> bool:
    ticker = crypto_ticker(asset_id) if kind == "Crypto" else asset_id
    report = analyze_market_sentiment(sentiment_query(kind, label, ticker), True, force=bool(stories), previous=previous,
                                      stories=stories)
    if report.get("ok"):
        save_sentiment(supabase, kind, asset_id, report, time.time())
        cover = report.get("coverage") or {}
        how = "reused (same articles)" if report.get("reused_report") else f"{report.get('reused_articles', 0)} article scores reused"
        print(f"Saved sentiment for {label or asset_id}: {cover.get('events')} events from {cover.get('sources')} "
              f"sources ({cover.get('level')}); {how}.")
        return True
    print(f"Sentiment skipped for {label or asset_id}: {report.get('reason') or 'not saved'}")
    remember_no_news(supabase, asset_market_key(kind, asset_id), report.get("reason"))
    return False


NO_NEWS_KEY = "sentiment_no_news"                       # app_settings: {no_news_id(asset key): when to look again (seconds)}
NO_NEWS_WAIT = {"no_headlines": 3 * 3600, "headlines_error": 1800}


def no_news_id(key: str) -> str:
    """The asset under a scrambled name: anyone can read app_settings, and which assets are watched is nobody's business."""
    import hashlib
    import hmac
    import os

    return hmac.new(os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").encode(), key.encode(), hashlib.sha256).hexdigest()[:20]


def no_news_until(supabase) -> dict:
    """Assets whose last search found nothing (or was refused), and when each may be searched again. 24 Dec 2026: an
    empty search was never recorded, so the asset stayed due and was searched again on every 5-minute pass, about 950
    a day, which helps get the news wire's own searches refused."""
    try:
        rows = supabase.table("app_settings").select("value").eq("key", NO_NEWS_KEY).limit(1).execute().data or []
        value = rows[0].get("value") if rows else {}
        return {k: float(v) for k, v in value.items()} if isinstance(value, dict) else {}
    except Exception as exc:
        print(f"Sentiment waits not read: {type(exc).__name__}")
        return {}


def remember_no_news(supabase, key: str, reason) -> None:
    wait = NO_NEWS_WAIT.get(str(reason or ""))
    if not wait:
        return
    now = time.time()
    waits = {k: v for k, v in no_news_until(supabase).items() if v > now}
    waits[no_news_id(key)] = now + wait
    try:
        supabase.table("app_settings").upsert({"key": NO_NEWS_KEY, "value": waits}, on_conflict="key").execute()
    except Exception as exc:
        print(f"Sentiment wait not saved: {type(exc).__name__}")


def refresh_due_sentiment(supabase, catalog: dict) -> None:
    """Replace market and asset sentiment that is older than the sentiment clock.

    One run writes at most SENTIMENT_BATCH scores, oldest first, so a large
    watchlist does not hold up the price and alert pass. A run started with
    FORCE_MARKET_MOOD also rewrites the crypto and stock reports immediately.
    """
    try:                                # the admin's choice of AI for the scores (ai_providers.py)
        import ai_providers
        import sentiment as _sentiment

        _sentiment.set_provider(ai_providers.app_choice(supabase, "sentiment"))
    except Exception as exc:
        print(f"Sentiment AI choice not read: {exc}")
    if not sentiment_ready():
        print("Shared sentiment skipped: set the XAI_API_KEY secret (or the chosen AI's key) for the background worker.")
        return
    slots = SENTIMENT_BATCH
    force_moods = _force_market_mood()
    if force_moods:
        print("Shared sentiment: rewriting crypto and stock market sentiment on this run.")
    moods = load_market_moods(supabase) or {}
    for spec in MACRO_MOODS:
        row = moods.get(spec["key"]) if isinstance(moods, dict) else None
        due = sentiment_refresh_due(row_timestamp(row, "sentiment_updated_at"))
        if not due and not force_moods:
            continue
        if due:
            if slots <= 0:
                break
            slots -= 1
        try:
            _save_mood(supabase, spec, force=force_moods, previous=_previous_report(row))
        except Exception as exc:
            print(f"Sentiment failed for {spec['label']}: {exc}")
    if slots <= 0 or not catalog:
        print("Shared sentiment: batch finished.")
        return
    keys = [asset_market_key(kind, asset_id) for kind, asset_id in catalog]
    stored = load_market_columns(supabase, keys, "sentiment_updated_at")     # the times only; reports when due
    now = time.time()
    waits = no_news_until(supabase)
    due = []
    for (kind, asset_id), label in catalog.items():
        if waits.get(no_news_id(asset_market_key(kind, asset_id)), 0) > now:
            continue
        row = stored.get(asset_market_key(kind, asset_id))
        stored_at = row_timestamp(row, "sentiment_updated_at")
        if not sentiment_refresh_due(stored_at):
            continue
        age = now - stored_at if stored_at is not None else 10**12
        due.append((age, kind, asset_id, str(label or asset_id)))
    due.sort(reverse=True)
    for _age, kind, asset_id, label in due[:slots]:
        key = asset_market_key(kind, asset_id)
        try:
            previous = load_market_columns(supabase, [key], "sentiment_report, sentiment_updated_at").get(key)
            _save_asset_sentiment(supabase, kind, asset_id, label, previous=_previous_report(previous))
        except Exception as exc:
            print(f"Sentiment failed for {label}: {exc}")
    print("Shared sentiment: batch finished.")
