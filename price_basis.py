"""Which prices the app's share readings are worked out on (R5; Angus agreed 25 Dec 2026).

Prices as traded: share splits applied, dividends not, the same as every chart, order and stop. Before SINCE the stored
share prices were also lowered for every later dividend, by a library default nobody chose. What an owner earned
(evidence cards' returns) still counts dividends, from Yahoo's adjusted close.

Anything saved for a share before SINCE is on the old prices and is worked out again, never joined to new ones. SINCE is
set about an hour after the release, so the old code can't leave anything behind that looks new. Coins and futures pay
no dividends, so theirs is unchanged.

Currency pairs changed on their own, later the same day: every daily close had been the evening before's
(data_fetchers.currency_days; fixes register V8). CURRENCY_SINCE is their switch, and works the same way.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

SINCE = datetime(2026, 12, 27, 6, 0, tzinfo=timezone.utc)
BASIS = "traded"                       # the marker on records that can carry one
LAST_OLD_DAY = "2026-12-27"            # no saved share reading up to this day is compared with a later one
CURRENCY_SINCE = datetime(2026, 12, 27, 10, 45, tzinfo=timezone.utc)
CURRENCY_BASIS = "own-day"             # the marker on currency records that can carry one
# Commodities the next day: each daily change is one contract's own, without the jump to the next (futures_rolls.py).
COMMODITY_SINCE = datetime(2026, 12, 28, 0, 30, tzinfo=timezone.utc)
COMMODITY_BASIS = "one-contract"
LAST_OLD_COMMODITY_DAY = "2026-12-28"


def is_share(asset_key: str) -> bool:
    """A share or fund, by either way of writing its key ("Stock|AAPL", "equity:AAPL"); not a future or a currency."""
    kind, _, name = str(asset_key or "").replace("|", ":", 1).partition(":")
    if kind.lower() not in ("stock", "equity") or not name:
        return False
    import cf_markets

    return cf_markets.market_of(name) == "equity"


def is_currency(asset_key: str) -> bool:
    """A currency pair ("Stock|EURUSD=X", "equity:EURUSD=X"); not the dollar index, which was right all along."""
    return str(asset_key or "").upper().endswith("=X")


def is_commodity(asset_key: str) -> bool:
    """A commodity future the app lists ("Stock|GC=F", "equity:GC=F", "GC=F")."""
    import futures_rolls

    return futures_rolls.covers(str(asset_key or "").replace("|", ":", 1).split(":")[-1])


def since(asset_key: str) -> datetime | None:
    """When this asset's stored prices changed, or None when they never did."""
    return CURRENCY_SINCE if is_currency(asset_key) else COMMODITY_SINCE if is_commodity(asset_key) else SINCE if is_share(asset_key) else None


def basis(market: str) -> str:
    return {"forex": CURRENCY_BASIS, "commodity": COMMODITY_BASIS}.get(market, BASIS)


def own_basis(asset_key: str) -> str | None:
    """The marker of the two markets whose prices changed on their own, or None."""
    return CURRENCY_BASIS if is_currency(asset_key) else COMMODITY_BASIS if is_commodity(asset_key) else None


def latest_switch(asset_keys) -> datetime | None:
    """The last of these currencies' and commodities' own switches, or None when there are none among them."""
    return max((since(k) for k in asset_keys if own_basis(k)), default=None)


def saved_before(stamp, switch: datetime | None = None) -> bool:
    """Was this saved before the switch? No time at all counts as before."""
    try:
        at = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return True
    return (at if at.tzinfo else at.replace(tzinfo=timezone.utc)) < (switch or SINCE)


def old(asset_key: str, stamp) -> bool:
    switch = since(asset_key)
    return switch is not None and saved_before(stamp, switch)


CATCH_UP = timedelta(days=3)           # how long after SINCE the worker looks for shares still to be downloaded again


def still_old(supabase, now: datetime | None = None, limit: int = 40) -> dict:
    """{("Stock", ticker): ticker} of stored shares not downloaded since the switch. The worker only keeps watched ones
    fresh, but the others are still read (an asset page, a portfolio's past days), so each is downloaded once more."""
    now = now or datetime.now(timezone.utc)
    if not SINCE <= now < SINCE + CATCH_UP:
        return {}
    rows = (supabase.table("asset_market").select("asset_key, asset_id").eq("kind", "Stock")
            .lt("prices_updated_at", SINCE.isoformat()).order("prices_updated_at", desc=True).limit(limit + 40).execute().data or [])
    return dict([(("Stock", str(r["asset_id"])), str(r["asset_id"])) for r in rows if is_share(r["asset_key"])][:limit])


def waiting(supabase, asset_keys, now: datetime | None = None) -> bool:
    """Is any of these shares' or currencies' stored prices still from before its switch (and may still be replaced)?"""
    now = now or datetime.now(timezone.utc)
    keys = [k for k in asset_keys if since(k) and now < since(k) + CATCH_UP]
    if not keys:
        return False
    rows = []
    for i in range(0, len(keys), 100):
        rows += (supabase.table("asset_market").select("asset_key, prices_updated_at").in_("asset_key", keys[i:i + 100])
                 .not_.is_("prices_updated_at", "null").execute().data or [])
    return any(old(r["asset_key"], r.get("prices_updated_at")) for r in rows)


def across(asset_key: str, day_before) -> bool:
    """Comparing a share's reading now with the one saved for this day would compare the two kinds of price."""
    last = LAST_OLD_COMMODITY_DAY if is_commodity(asset_key) else LAST_OLD_DAY
    return since(asset_key) is not None and str(day_before or "")[:10] <= last
