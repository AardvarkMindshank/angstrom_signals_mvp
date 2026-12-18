"""Signal families (18 Nov 2026, agreed in the "Lattice simplified" mockup): family → signal → variant.

The library signals are shown as a few signals in 7 families, headed by the question each family answers. A
signal's variants are library signals in their own right (RSI and Stochastic are variants of Overbought /
oversold), so nothing about how a Group or Set is stored changes: picking a variant adds that library signal.
"""

from __future__ import annotations

from i18n import mark, t

import perspectives
import plans

# (family key, title, question, [(signal name, what it measures, [variant ids, the first is the default])])
FAMILIES = (
    ("trend", mark("Trend"), mark("Which way is it going?"), [
        (mark("Trend direction"), mark("Which way the trend points"),
         ["trend.direction", "mtf.alignment", "ichimoku.position"]),
        (mark("Moving averages"), mark("Price or a fast average against a slow one"),
         ["ma.pair", "ma.line", "ma.position"]),
        # phase 5 (approved by Angus, 14 Dec 2026)
        (mark("Long-term momentum"), mark("Up or down over the past year, and how big that is for this asset"),
         ["momentum.twelve_month"]),
        (mark("Breakouts"), mark("Price closing beyond its recent range"), ["breakout.channel"]),
        (mark("Relative strength"), mark("Doing better or worse than its market"), ["strength.relative"]),
    ]),
    ("momentum", mark("Momentum and stretch"), mark("Has it run too far, or is it turning?"), [
        (mark("Overbought / oversold"), mark("How far price has run"),
         ["rsi.level", "stochastic.level", "bollinger.position", "osc.stoch_rsi"]),
        (mark("MACD"), mark("Momentum from two averages and the gap between them"),
         ["macd.level"]),
        (mark("Price action"), mark("The latest candles and the recent move"),
         ["candle.shape", "price.change", "momentum.direction"]),
        (mark("Divergence"), mark("A new price extreme that momentum doesn't confirm"),
         ["ta.divergence"]),
        (mark("Sonar"), mark("WaveTrend, candle pressure and markers"),
         ["osc.wavetrend", "flow.money", "sonar.markers", "osc.dot_pressure"]),
    ]),
    ("volume", mark("Volume and money flow"), mark("Is real money behind the move?"), [
        (mark("Volume"), mark("Is trading heavier than usual?"), ["volume.relative"]),
        (mark("Money flow"), mark("Whether volume backs the rises or the falls"), ["obv.balance", "volume.cmf", "volume.mfi", "volume.heavy_candle"]),
    ]),
    ("structure", mark("Structure"), mark("Where are the price levels that matter?"), [
        (mark("Support and resistance"), mark("Near a level where price turned before"), ["levels.zones"]),
        (mark("Market structure"), mark("Higher highs and lows, or the reverse"), ["structure.swings", "structure.breaks"]),
        (mark("Chart shapes"), mark("Head and shoulders, double tops and more"), ["shape.classic"]),
        (mark("Levels made by trading"), mark("Fair value gaps, anchored VWAP and the volume profile"),
         ["level.fvg", "level.avwap", "level.volume_profile"]),
        # 18 Dec 2026: the day trader's levels, by trading day
        (mark("Session levels"), mark("Yesterday's high, low and close, the gap and the opening range"),
         ["levels.session"]),
    ]),
    ("regime", mark("Regime and sentiment"), mark("What kind of market is it, and what is the news saying?"), [
        (mark("Headline sentiment"), mark("What the news is saying"), ["sentiment.asset", "sentiment.market", "news.asset"]),
        (mark("Regime and volatility"), mark("Trending or ranging, calm or wild"),
         ["regime.state", "volatility.atr_trend"]),
        (mark("Tides"), mark("The macro backdrop: the Tide, one current, or a big release coming"),
         ["tides.tide", "tides.current", "tides.storm"]),
        # 16 Dec 2026 (phase 5, C1): the asset's own central banks, from their published calendars
        (mark("Rate decisions"), mark("The next scheduled interest-rate decision for this asset's currencies"),
         ["dates.rate_decision"]),
        # 13 Dec 2026 (group 4): the time of year is a market condition, not positioning
        (mark("Seasonal tendency"), mark("How this part of the year has usually gone"), ["drivers.seasonal"]),
    ]),
    ("positioning", mark("Positioning and flows"), mark("Where are other traders betting, and where is money moving?"), [
        (mark("Positioning and flows"), mark("Options, leverage and fund flows"),
         ["options.max_pain", "positioning.funding", "positioning.liquidation_levels", "positioning.liquidations", "positioning.liquidation_sweep",
          "positioning.long_short", "positioning.oi_price", "flows.btc_etf", "flows.stablecoin_supply"]),
        (mark("Short interest and crowding"), mark("One-sided bets that can unwind fast"), ["insights.squeeze", "insights.crowding"]),
        # 🧭 commodities and currencies (10 Dec 2026)
        (mark("Commodity and currency drivers"), mark("Speculator positioning, the rate gap and US stocks"),
         ["drivers.positioning", "drivers.rate_gap", "drivers.stocks"]),
    ]),
    # 🏢 The company (6 Dec 2026, Angus): what the people closest to a company are doing. Stocks only.
    ("company", mark("Company"), mark("What are the people closest to the company doing?"), [
        (mark("Analysts"), mark("Whether analysts are turning more positive, and how far the price is from their targets"),
         ["insights.analyst_momentum", "insights.target_room"]),
        (mark("Insiders"), mark("Directors and senior staff buying their own company's shares"), ["insights.insider_buying"]),
        # 16 Dec 2026 (phase 5 C2): "After earnings" became "Earnings": the coming report as well as the move after one
        (mark("Earnings"), mark("When the next report is due, and whether the move after the last one is still running"),
         ["dates.earnings", "insights.earnings_drift"]),
    ]),
)


def all_ids() -> list[str]:
    return [i for _k, _t, _q, sigs in FAMILIES for _n, _w, ids in sigs for i in ids]


def build(catalogue: list[dict], user_plan: str, display: str) -> list[dict]:
    """The families for the editors' lists: [{key, title, question, signals: [{name, what, variants: [{id, name,
    plan, locked, tag, tag_colour, tag_hover}], plan, locked, tag...}]}]. Variants the plan doesn't include are left
    out when display is "hide", or marked locked for "grey"; a signal with no variant left is left out."""
    import canvas_tiles

    have = {s["id"]: s for s in catalogue}
    out = []
    for key, title, question, sigs in FAMILIES:
        signals = []
        for name, what, ids in sigs:
            variants = []
            for vid in ids:
                s = have.get(vid)
                if not s:
                    continue
                need = plans.signal_plan(vid)
                locked = not plans.includes(user_plan, need)
                if locked and display == "hide":
                    continue
                variants.append({"id": vid, "name": s["name"], "plan": need, "locked": locked,
                                 "tag": t(plans.LABEL[need]) if locked else "",
                                 "tag_colour": plans.COLOUR.get(need, ""),
                                 "tag_hover": t(plans.WHY.get(need, "")) if locked else ""})
            if not variants:
                continue
            seen = {perspectives.CATEGORY.get(have[v["id"]].get("category")) for v in variants} - {None}
            icons = [{"key": k, "icon": i, "hover": t(h)} for k, i, h in perspectives.ICONS if k in seen]
            best = min((v["plan"] for v in variants), key=lambda p: plans.RANK[p])
            locked = not plans.includes(user_plan, best)
            signals.append({"name": t(name), "what": t(what), "variants": variants, "plan": best, "locked": locked,
                            "tile": canvas_tiles.tile_of(ids[0]),   # its picture, by signal ID (canvas_tiles.py)
                            "icons": icons,
                            "tag": t(plans.LABEL[best]) if locked else "", "tag_colour": plans.COLOUR.get(best, ""),
                            "tag_hover": t(plans.WHY.get(best, "")) if locked else ""})
        if signals:
            out.append({"key": key, "title": t(title), "question": t(question), "signals": signals})
    return out
