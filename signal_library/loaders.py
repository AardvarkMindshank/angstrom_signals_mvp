"""
Supabase-backed loaders for a DataContext (stored data only; no new tables, no extra API calls).

- derivatives: the coin's stored Leverage & liquidations record in asset_market.liq_levels
  (Coinalyze, refreshed about hourly by the worker; about 7 days of hourly series).
- capital flows: capital_flow_observations (append-only; first-seen times; backfill flag).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

FLOW_DAYS = 120   # days of flow history read; enough for 20-session and 30-day windows


def derivatives_loader(supabase):
    from market_store import asset_market_key

    def load(kind: str, asset_id: str) -> dict:
        if kind != "crypto":
            return {"error": "Derivatives data covers crypto only."}
        rows = (supabase.table("asset_market").select("liq_levels, liq_updated_at")
                .eq("asset_key", asset_market_key("Crypto", asset_id)).limit(1).execute().data or [])
        if not rows or not isinstance(rows[0].get("liq_levels"), dict):
            return {"error": "No stored derivatives record for this coin yet (made about hourly for watched coins)."}
        record = dict(rows[0]["liq_levels"])
        record["updated_at"] = rows[0].get("liq_updated_at")
        return record
    return load


def flows_loader(supabase):
    def load(source: str, series: str, subject: str) -> dict:
        since = (datetime.now(timezone.utc) - timedelta(days=FLOW_DAYS)).date().isoformat()
        query = (supabase.table("capital_flow_observations")
                 .select("subject, observed_date, value, fetched_at, backfilled")
                 .eq("source", source).eq("series", series).gte("observed_date", since))
        query = query.like("subject", subject.replace("*", "%")) if "*" in subject else query.eq("subject", subject)
        rows = query.order("observed_date").limit(20000).execute().data or []
        if not rows:
            return {"error": f"No stored {series} observations from {source}."}
        return {"rows": rows}
    return load


SENTIMENT_ROWS = 400     # newest observations read per subject (about 6 months at two a day)


def sentiment_loader(supabase):
    """sentiment_history rows for one subject (crypto, stock, or an asset key such as Crypto|sui), oldest first.
    first_seen_at is included once the column exists (sql/2026-11-05_sentiment_first_seen.sql)."""
    def load(subject_key: str) -> dict:
        columns = "score, recorded_at, model, coverage, events, sources"
        rows = None
        for cols in (columns + ", first_seen_at", columns):
            try:
                rows = (supabase.table("sentiment_history").select(cols).eq("subject_key", subject_key)
                        .order("recorded_at", desc=True).limit(SENTIMENT_ROWS).execute().data or [])
                break
            except Exception:
                continue
        if rows is None:
            return {"error": "Sentiment history could not be read."}
        if not rows:
            return {"error": f"No stored sentiment for {subject_key}."}
        return {"rows": list(reversed(rows))}
    return load


OPTIONS_DAYS = 10        # days of options snapshots read per subject (the signal uses the newest one)
OPTIONS_COLUMNS = "recorded_at, expiry, spot, max_pain, call_oi, put_oi, source, first_seen_at"


def options_loader(supabase):
    """options_pain rows for one subject (Crypto|bitcoin, Stock|AAPL), oldest first."""
    def load(subject_key: str) -> dict:
        since = (datetime.now(timezone.utc) - timedelta(days=OPTIONS_DAYS)).isoformat()
        try:
            rows = (supabase.table("options_pain").select(OPTIONS_COLUMNS).eq("asset_key", subject_key)
                    .gte("recorded_at", since).order("recorded_at").limit(2000).execute().data or [])
        except Exception:
            return {"error": "Options snapshots could not be read (run sql/2026-11-21_options_pain.sql)."}
        if not rows:
            return {"error": f"No options snapshots stored for {subject_key.split('|', 1)[-1]} yet."}
        return {"rows": rows}
    return load


def stored_candle_loader(supabase, fallback=None):
    """🗄️ Daily bars from the app's own store (asset_market.prices, refreshed by the worker), cut at the last finished
    day as the asset pages cut them: the same prices every page reads, so a reading worked out here matches the app
    (29 Nov 2026: the AI Navigator's look-ups fetched fresh prices from the exchanges, slow and sometimes a step apart).
    Other timeframes, or an asset the app doesn't store, go to `fallback` (the live loader by default)."""
    from signal_library.context import default_candle_loader

    live = fallback or default_candle_loader
    memo: dict = {}

    def load(kind: str, asset_id: str, timeframe: str) -> dict:
        if timeframe != "1D" or kind not in ("crypto", "equity"):
            return live(kind, asset_id, timeframe)
        key = f"Crypto|{str(asset_id).lower()}" if kind == "crypto" else f"Stock|{str(asset_id).upper()}"
        if key not in memo:
            memo[key] = _stored_daily(supabase, key, kind)
        return memo[key] or live(kind, asset_id, timeframe)

    return load


def _stored_daily(supabase, key: str, kind: str):
    try:
        import signals_v2 as v2
        from market_store import frame_from_records
        from scoring import calculate_indicators

        rows = supabase.table("asset_market").select("prices").eq("asset_key", key).limit(1).execute().data or []
        frame = frame_from_records((rows[0] or {}).get("prices") if rows else None)
        if frame is None or len(frame) < 60:
            return None
        pos = v2.last_completed_position(frame.index, kind)
        if pos is None:
            return None
        done = frame.iloc[: pos + 1]
        out = calculate_indicators(done[["open", "high", "low", "close", "volume"]])
        out["forming"] = False
        return {"frame": out, "session": None, "source": "stored"}
    except Exception:
        return None



NEWS_DAYS = 10           # days of an asset's stories read (the week before the recent window, and the run-up)
NEWS_COLUMNS = "id, title, first_seen, tagged_at, assets, sentiment, thread, topics, outlets, sources, rail"
NEWS_SHOCK_OUTLETS = 10


def news_ticker(kind: str, asset_id: str) -> str | None:
    """The ticker Ripples' AI tags stories with (BTC, ETH, AAPL)."""
    if kind == "equity":
        return str(asset_id).upper()
    try:
        from data_fetchers import crypto_ticker

        return (crypto_ticker(asset_id) or "").upper() or None
    except Exception:
        return None


def news_loader(supabase):
    """The asset's tagged stories from the last NEWS_DAYS before `as_of` (now when None), and the widely carried
    market stories of the last 2 days for its market. 7 Dec 2026, for news.asset."""
    def load(kind: str, asset_id: str, as_of=None) -> dict:
        ticker = news_ticker(kind, asset_id)
        if not ticker:
            return {"error": "No news ticker for this asset."}
        end = (as_of if as_of is not None else datetime.now(timezone.utc))
        end = end.isoformat() if hasattr(end, "isoformat") else str(end)
        start = (datetime.fromisoformat(end.replace("Z", "+00:00")) - timedelta(days=NEWS_DAYS)).isoformat()
        rails = ["crypto", "macro"] if kind == "crypto" else ["stocks", "macro"]
        for cols in (NEWS_COLUMNS + ", expected, event_on", NEWS_COLUMNS):
            try:
                asset = (supabase.table("news_stories").select(cols).contains("assets", [ticker])
                         .gte("first_seen", start).lte("first_seen", end).order("first_seen").limit(1000)
                         .execute().data or [])
                market = (supabase.table("news_stories").select(cols).in_("rail", rails)
                          .gte("outlets", NEWS_SHOCK_OUTLETS)
                          .gte("first_seen", (datetime.fromisoformat(end.replace("Z", "+00:00")) - timedelta(days=2)).isoformat())
                          .lte("first_seen", end).limit(300).execute().data or [])
                return {"asset": asset, "market": market, "ticker": ticker}
            except Exception:
                continue
        return {"error": "The news wire could not be read."}
    return load
