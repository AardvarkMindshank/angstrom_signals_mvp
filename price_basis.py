"""Which prices the app's share readings are worked out on (R5; Angus agreed 25 Dec 2026).

Prices as traded: share splits applied, dividends not, the same as every chart, order and stop. Before SINCE the stored
share prices were also lowered for every later dividend, by a library default nobody chose. What an owner earned
(evidence cards' returns) still counts dividends, from Yahoo's adjusted close.

Anything saved for a share before SINCE is on the old prices and is worked out again, never joined to new ones. SINCE is
set about an hour after the release, so the old code can't leave anything behind that looks new. Coins, futures and
currencies pay no dividends, so theirs is unchanged.
"""
from __future__ import annotations

from datetime import datetime, timezone

SINCE = datetime(2026, 12, 27, 6, 0, tzinfo=timezone.utc)
BASIS = "traded"                       # the marker on records that can carry one
LAST_OLD_DAY = "2026-12-24"            # the last finished New York day whose saved readings were on the old prices


def is_share(asset_key: str) -> bool:
    """A share or fund, by either way of writing its key ("Stock|AAPL", "equity:AAPL"); not a future or a currency."""
    kind, _, name = str(asset_key or "").replace("|", ":", 1).partition(":")
    if kind.lower() not in ("stock", "equity") or not name:
        return False
    import cf_markets

    return cf_markets.market_of(name) == "equity"


def saved_before(stamp) -> bool:
    """Was this saved before the switch? No time at all counts as before."""
    try:
        at = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return True
    return (at if at.tzinfo else at.replace(tzinfo=timezone.utc)) < SINCE


def old(asset_key: str, stamp) -> bool:
    return is_share(asset_key) and saved_before(stamp)


def across(asset_key: str, day_before) -> bool:
    """Comparing a share's reading now with the one saved for this day would compare the two kinds of price."""
    return is_share(asset_key) and str(day_before or "")[:10] <= LAST_OLD_DAY
