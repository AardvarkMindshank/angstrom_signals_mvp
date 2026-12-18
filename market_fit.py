"""
Which Sets can work for a funnel's market (12 Dec 2026, Angus: grey out Sets that can't work for the pool, refuse the
drop, and offer a fix when the pool's market changes; docs/design/style_guide.md, "Not available here").

Facts from the signal coverage check of 12 Dec 2026 (signal_coverage.py, every signal on three assets per market):
- Forex has no volume in our prices (Yahoo reports 0 for currencies): relative volume, heavy-volume candle, Chaikin
  money flow, on-balance volume and the volume profile can't be worked out, and VWAP quietly becomes a plain average.
- Liquidations, funding, open interest, long/short ratio and crowding exist for crypto only.
- Analyst momentum, earnings drift, insider buying, short interest and target room are for shares only.
- The macro drivers (positioning, rate gap, stocks) are for commodities and currencies only.
Sonar candle pressure is worked out from price alone, so it works everywhere.

A Set that can't work for a market gets one reason, worded the same everywhere it is shown.
"""

from __future__ import annotations

from i18n import t

MARKETS = ("crypto", "equity", "commodity", "forex")
MARKET_WORDS = {"crypto": "Crypto", "equity": "Equities", "commodity": "Commodities", "forex": "Forex"}
# 19 Dec 2026 (settings model): each provided Set says which markets it can read, and commodities and forex have
# their own provided funnels, so no market is limited to one funnel any more.
TREND_ONLY: tuple[str, ...] = ()


def markets_open(stages: list[dict]) -> tuple[str, ...]:
    """Markets a funnel with these stages may use."""
    return MARKETS


def leaves_trend(key: str) -> bool:
    """A provided Set that belongs to another provided funnel than "Follow the trend" (picking it makes the funnel
    that kind: funnel_templates.kind_of)."""
    import funnel_templates as ft

    return str(key).startswith("fast:") or str(key) in set(ft.TRADER_KEYS.values())


def trend_only_words() -> str:
    return t("Commodities and Forex: the Trend funnel only, for now")

NEEDS_VOLUME = {"volume.relative", "volume.cmf", "volume.heavy_candle", "obv.balance", "level.volume_profile",
                "level.avwap", "volume.mfi"}
# Phase 5 (14 Dec 2026): Unknown on commodities until futures rolls are smoothed (continuous prices jump at each roll)
NOT_YET_COMMODITIES = {"volume.mfi", "momentum.twelve_month", "breakout.channel"}
NOT_FOR_FOREX = {"strength.relative"}           # shares against the S&P 500, coins against Bitcoin


def _crypto_only() -> set[str]:
    """Signals the library itself marks as crypto-only: derivatives data for coins, and the crypto-wide flows (Bitcoin
    ETF, stablecoin supply). Read from the library so a crypto-only signal added later is caught too."""
    from signal_library.core import REGISTRY, SCOPE_CRYPTO_ASSET, SCOPE_MARKET_BTC, SCOPE_MARKET_CRYPTO

    return {d.id for d in REGISTRY.latest() if d.scope in (SCOPE_CRYPTO_ASSET, SCOPE_MARKET_BTC, SCOPE_MARKET_CRYPTO)}


try:
    import signal_library  # noqa: F401  (registers every signal)

    CRYPTO_ONLY = _crypto_only()
except Exception:                          # the library failed to load: the list from the coverage check
    import logging

    logging.getLogger(__name__).warning("market_fit: signal library failed to load; using the fixed crypto-only list")
    CRYPTO_ONLY = set()
CRYPTO_ONLY |= {"positioning.funding", "positioning.liquidation_levels", "positioning.liquidation_sweep",
                "positioning.liquidations", "positioning.long_short", "positioning.oi_price", "insights.crowding"}
STOCKS_ONLY = {"dates.earnings", "insights.analyst_momentum", "insights.earnings_drift", "insights.insider_buying", "insights.squeeze",
               "insights.target_room"}
CF_ONLY = {"drivers.positioning", "drivers.rate_gap", "drivers.stocks"}

# Provided Sets with a version made for a market: (provided key, market) -> the key to use instead. (The versions
# made for forex and stocks also work elsewhere, so they are never marked and need no way back.)
ALTERNATIVES = {(f"demo:entry_{d}_1h", "forex"): f"demo:entry_{d}_1h_novol" for d in ("long", "short")}
ALTERNATIVES.update({(f"demo:div_or_{s}_4h", "equity"): f"demo:div_or_{s}_4h_eq" for s in ("w", "m")})


def refs(doc: dict) -> list[dict]:
    """Every signal reading in a Set: its own members and its Groups' members."""
    out = [m.get("ref") or {} for m in doc.get("standalone") or []]
    for g in doc.get("groups") or []:
        out += [m.get("ref") or {} for m in (g.get("snapshot") or {}).get("members") or []]
    return [r for r in out if r.get("id")]


def signal_ids(doc: dict) -> list[str]:
    return [r["id"] for r in refs(doc)]


def _reads_12h(ref: dict) -> bool:
    """A reading on 12-hour candles (13 Dec 2026: divergence across timeframes is now a Group whose crypto members
    read 12-hour candles themselves)."""
    return ref.get("timeframe") == "12h"


def reason(signal_id: str, market: str) -> str | None:
    """Why this signal can't work for this market, or None when it can."""
    if signal_id in NEEDS_VOLUME and market == "forex":
        return t("Not for Forex: needs volume")
    if signal_id in CRYPTO_ONLY and market != "crypto":
        return t("Crypto only")
    if signal_id in STOCKS_ONLY and market != "equity":
        return t("Equities only")
    if signal_id in CF_ONLY and market not in ("commodity", "forex"):
        return t("Commodities and Forex only")
    if signal_id in NOT_YET_COMMODITIES and market == "commodity":
        return t("Not for Commodities yet: futures rolls are not smoothed")
    if signal_id in NOT_FOR_FOREX and market in ("commodity", "forex"):
        return t("Equities and crypto only")
    return None


def member_reason(signal_id: str, params: dict | None, timeframe: str, market: str) -> str | None:
    """Why this member can't be used in this market (18 Dec 2026, F7), or None. It depends on the member and the
    market alone, so it is decided when a Group or Set is built: such a member is skipped, not Unknown."""
    why = reason(signal_id, market)
    if why:
        return why
    if market == "equity" and timeframe == "12h":       # a share's 12-hour candle is its day
        return t("Equities: no 12-hour candles")
    p = params or {}
    intraday = timeframe in ("15m", "30m", "1h") or (timeframe == "4h" and market == "crypto")
    if signal_id == "levels.session":
        if not intraday:
            return t("Session levels: 1 hour or less (4-hour for crypto only)")
        step = {"15m": 15, "30m": 30, "1h": 60}.get(timeframe)    # crypto 4h: prior-day levels only, no range
        if step and int(p.get("opening_minutes", 30)) % step:
            return t("Session levels: the opening range must be a whole number of candles")
    if signal_id == "level.avwap" and p.get("anchor") == "day" and not intraday:
        return t("The day anchor is for intraday candles (4-hour for crypto only)")
    if signal_id == "volume.relative" and p.get("compare", "recent") != "recent":
        if timeframe not in ("15m", "30m", "1h"):
            return t("Time-of-day volume: 15-minute to 1-hour candles only")
        if market == "commodity":
            return t("Not for Commodities yet: futures rolls are not smoothed")
    if signal_id == "breakout.channel" and p.get("length") == "52w" and timeframe not in ("1D", "1W"):
        return t("The 52-week channel is for daily and weekly candles")
    return None




def asset_reason(signal_id: str, kind: str, asset_id: str) -> str | None:
    """Why this signal can't be used for this one asset, decided by the asset alone (18 Dec 2026), or None: relative
    strength on its own benchmark, and earnings dates on a share the SEC earnings history doesn't cover (funds,
    shares outside the S&P 500). Skipped like a member that doesn't fit the market, never Unknown."""
    a = str(asset_id or "")
    if signal_id == "strength.relative":
        from signal_library.signals_trend import BITCOIN_IDS, SP500_TRACKERS     # one list, shared with the signal
        if (kind == "crypto" and a.lower() in BITCOIN_IDS) or (kind != "crypto" and a.lower() in SP500_TRACKERS):
            return t("It is the benchmark: relative strength has nothing to compare it with")
    if signal_id == "dates.earnings" and kind == "equity":
        import earnings_dates
        if not earnings_dates.covered(a):
            return t("Earnings dates cover S&P 500 shares only")
    return None


def fit_reason(signal_id: str, params: dict | None, timeframe: str, market: str, kind: str, asset_id: str) -> str | None:
    """member_reason (the market) and then asset_reason (this asset)."""
    return member_reason(signal_id, params, timeframe, market) or asset_reason(signal_id, kind, asset_id)


MARKETS = ("crypto", "equity", "commodity", "forex")


def group_fit(doc: dict) -> list:
    """Per market (crypto, equity, commodity, forex): why this Group can't be used there, or None (18 Dec 2026). A
    member that doesn't fit is skipped, so the Group only fails where none of its members fit."""
    refs_ = [m.get("ref") or {} for m in (doc or {}).get("members") or []]
    refs_ = [r for r in refs_ if r.get("id")]
    out = []
    for m in MARKETS:
        whys = [member_reason(r["id"], r.get("params") or {}, r.get("timeframe") or "", m) for r in refs_]
        out.append(whys[0] if whys and all(whys) else None)
    return out


def set_fit(doc: dict) -> list:
    """Per market (crypto, equity, commodity, forex): why this Set can't be used there, or None (19 Dec 2026)."""
    return [misfit(doc, m) for m in MARKETS]


def misfit(doc: dict | None, market: str) -> str | None:
    """The first reason this Set can't work for the market, or None. A Set item that doesn't fit stops the Set; a
    Group member that doesn't fit is only skipped (F7, 18 Dec 2026), so a Group stops the Set only when none of its
    members fit."""
    m = market or "crypto"
    doc = doc or {}

    def why_ref(ref):
        return member_reason(ref["id"], ref.get("params") or {}, ref.get("timeframe") or "", m)
    for item in doc.get("standalone") or []:
        ref = item.get("ref") or {}
        if ref.get("id"):
            why = why_ref(ref)
            if why:
                return why
    for g in doc.get("groups") or []:
        members = [x.get("ref") or {} for x in (g.get("snapshot") or {}).get("members") or []]
        whys = [why_ref(r) for r in members if r.get("id")]
        if whys and all(whys):
            return whys[0]
    if any((g.get("subject") or {}).get("benchmark") for g in doc.get("groups") or []):
        from signal_groups import settings as st
        if m not in st.BENCHMARKS:              # M1 reads the market's benchmark: none for commodities and forex
            return t(st.NO_BENCHMARK)
    return None


def stage_misfit(stage: dict, market: str) -> str | None:
    """Why a stage can't work for the market: its Set, or a 12-hour check on stocks (a 12-hour candle is the day)."""
    why = misfit(stage.get("set_body"), market)
    if why:
        return why
    if (market or "crypto") == "equity" and stage.get("timeframe") == "12h":
        return t("Equities: no 12-hour candles")
    from signal_groups import settings as st
    doc = stage.get("set_body") or {}
    if st.has_settings(doc, "set"):            # 19 Dec 2026: a chart the Set isn't offered on, or no benchmark here
        try:
            st.settle_set(doc, stage.get("timeframe"), "long", market or "crypto")
        except st.SettleError as e:
            return t(str(e))
    return None


def back_from(stage: dict, market: str) -> str | None:
    """The full provided Set to go back to when a stage holds a market version (no volume, equities) and the funnel
    moves to a market that doesn't need it: a crypto funnel shouldn't quietly lose its volume check."""
    key = str((stage.get("set_source") or {}).get("provided") or "")
    for (base, m), alt in ALTERNATIVES.items():
        if alt == key and m != (market or "crypto"):
            return base
    return None


def alternative(stage: dict, market: str) -> str | None:
    """The provided Set to use instead, when the stage's provided Set has a version for this market."""
    key = str((stage.get("set_source") or {}).get("provided") or "")
    return ALTERNATIVES.get((key, market or "crypto"))
