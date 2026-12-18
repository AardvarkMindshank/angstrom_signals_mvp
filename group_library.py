"""The provided Groups agreed on 18 Dec 2026 (docs/design/drafts/provided_groups_v4.md, reviewed by the trader and
quant reviewers; Angus approved the list, its rules and the three proposed Groups on 18 Dec 2026). Rules are frozen:
every Set test depends on them, so a change is a new version, never an edit.

prism.provided_groups() lists every provided Group; this module builds the new ones and the clearer labels for the
kept event Groups. funnel_templates builds the bodies the provided Sets embed (the event Groups and the WaveTrend
divergence Groups), so a provided Set and the provided Group it uses are always the same document.
"""

from __future__ import annotations

import copy

G = "angstrom.group/1"
LATEST = {"dates.earnings": 2, "tides.storm": 2}       # pinned signal versions (quant review: v1 has known faults)


def ref(sid: str, tf: str, **params) -> dict:
    return {"id": sid, "version": LATEST.get(sid, 1), "timeframe": tf, "params": params}


def cond(key: str, label: str, r: dict) -> dict:
    return {"key": key, "label": label, "role": "condition", "ref": r}


def f(member: str, field: str, **cmp) -> dict:
    """A field rule. Numbers are written as the Groups editor writes them (floats), so a copy saves identical."""
    out = {"member": member}
    if field:
        out["field"] = field
    out.update({k: float(v) if isinstance(v, int) and not isinstance(v, bool) and k in ("gte", "lte") else v
                for k, v in cmp.items()})
    return out


def ev(member: str, **filt) -> dict:
    return {"member": member, "events": filt}


def ALL(*x):
    return {"all": list(x)}


def ANY(*x):
    return {"any": list(x)}


def outcomes(rules: list, other_id: str, other_label: str) -> dict:
    return {"version": 1, "rules": [{"id": i, "label": label, "when": when} for i, label, when in rules],
            "otherwise": {"id": other_id, "label": other_label}}


def body(name: str, question: str, members: list, out: dict, purpose: str) -> dict:
    return {"schema": G, "name": name, "lineage_version": 3, "question": question, "purpose": purpose,
            "members": members, "conditions": [], "outcomes": out}


# ----------------------------------------------------------------------------------------------- kept, clearer labels

def event_labels(signal_id: str, direction: str, member: str, within: int) -> dict:
    """Labels for a one-direction event Group: CHoCH ("Turned up") before BOS ("Broke up") for structure breaks,
    Regular before Hidden for divergences."""
    if signal_id == "structure.breaks":
        word = "up" if direction == "bullish" else "down"
        return outcomes([(f"turned_{word}", f"Turned {word}",
                          ev(member, direction=direction, kind_in=["CHoCH"], within_candles=within)),
                         (f"broke_{word}", f"Broke {word}", ev(member, direction=direction, within_candles=within))],
                        "none", "None")
    return outcomes([("regular", "Regular", ev(member, type_in=[f"regular_{direction}"], within_candles=within)),
                     ("hidden", "Hidden", ev(member, type_in=[f"hidden_{direction}"], within_candles=within))],
                    "none", "None")


def breakout_labels(member: str = "breaks", within: int = 3) -> dict:
    """Recent structure break, both ways."""
    up, down = "bullish", "bearish"
    return outcomes([
        ("both", "Both ways", ALL(ev(member, direction=up, within_candles=within),
                                  ev(member, direction=down, within_candles=within))),
        ("turned_up", "Turned up", ev(member, direction=up, kind_in=["CHoCH"], within_candles=within)),
        ("broke_up", "Broke up", ev(member, direction=up, within_candles=within)),
        ("turned_down", "Turned down", ev(member, direction=down, kind_in=["CHoCH"], within_candles=within)),
        ("broke_down", "Broke down", ev(member, direction=down, within_candles=within)),
    ], "none", "No break")


# ----------------------------------------------------------------------------------------------- new

def trend_on(timeframe: str, word: str) -> dict:
    """Trend's own three parts on another timeframe, same weights and thresholds (one meaning of Trend)."""
    import prism
    doc = copy.deepcopy(prism.labelled_starter("starter:trend"))
    doc["name"] = f"Trend ({word})"
    for m in doc["members"]:
        m["ref"]["timeframe"] = timeframe
        m["key"] = f"{m['key']}_{timeframe.lower()}"
    doc["purpose"] = (f"Trend's own three parts on {word} candles, with the same weights and thresholds. Checked on "
                      "crypto: its spread matches the daily within about 10%.")
    doc["score"]["meaning"] = doc["score"]["meaning"].replace("Trend (weeks to months)", f"Trend ({word} candles)")
    return doc


def new_groups() -> dict[str, tuple[str, dict]]:
    out = {}
    for tf, word in (("4h", "4-hour"), ("1h", "1-hour")):
        b = trend_on(tf, word)
        out[f"starter:trend-{tf}"] = (b["name"], b)

    out["starter:pullback-rsi2"] = ("Short-term pullback (RSI 2)", body(
        "Short-term pullback (RSI 2)",
        "Has price dipped hard for a day or two inside a long-term uptrend (or popped inside a downtrend)?",
        [cond("rsi2", "RSI (2)", ref("rsi.level", "1D", length=2)),
         cond("sma200", "200-day average (SMA)", ref("ma.line", "1D", kind="SMA", length=200))],
        outcomes([("dip_up", "Short dip in uptrend", ALL(f("rsi2", "rsi", lte=10), f("sma200", "position", eq="above"))),
                  ("pop_down", "Short pop in downtrend",
                   ALL(f("rsi2", "rsi", gte=90), f("sma200", "position", eq="below")))], "none", "None"),
        "The classic 2 to 5 day entry (Connors): RSI(2) at an extreme against the 200-day trend."))

    out["starter:volatility"] = ("Volatility state", body(
        "Volatility state", "Is volatility unusually high, or squeezed unusually tight?",
        [cond("bands", "Bollinger band width (20, 2)", ref("bollinger.position", "1D")),
         cond("atr", "ATR against its recent range", ref("volatility.atr_trend", "1D"))],
        outcomes([("expanded", "Expanded", f("atr", "atr_pct_percentile", gte=80)),
                  ("squeeze", "Squeeze", f("bands", "bands", eq="compressed"))], "normal", "Normal"),
        "Breakouts from quiet markets work better; Expanded warns to cut size. Expanded is checked first."))

    out["starter:highs-lows"] = ("New highs and lows", body(
        "New highs and lows",
        "Has price just made a genuinely new 52-week or 55-day high or low, or is it close to its 52-week high?",
        [cond("w52", "52-week channel", ref("breakout.channel", "1D", length="52w")),
         cond("d55", "55-day channel", ref("breakout.channel", "1D", length=55))],
        outcomes([("listing_high", "New high since listing",
                   ALL(f("w52", "fresh_break_up", eq=True), f("w52", "since_listing", eq=True))),
                  ("new_52w_high", "New 52-week high", f("w52", "fresh_break_up", eq=True)),
                  ("new_52w_low", "New 52-week low", f("w52", "fresh_break_down", eq=True)),
                  ("new_55d_high", "New 55-day high", f("d55", "fresh_break_up", eq=True)),
                  ("new_55d_low", "New 55-day low", f("d55", "fresh_break_down", eq=True)),
                  ("near_52w_high", "Near 52-week high", f("w52", "to_high_atr", lte=3))], "none", "None"),
        "The momentum trader's levels. Only fresh breaks count (no close beyond in the 20 candles before)."))

    out["starter:relative-strength"] = ("Relative strength", body(
        "Relative strength",
        "Is it beating its benchmark (S&P 500 for shares, Bitcoin for crypto) over 6 months and the long run?",
        [cond("rs", "Relative strength", ref("strength.relative", "1D"))],
        outcomes([("stronger", "Stronger", ALL(f("rs", "change_6m", gte=0.0001), f("rs", "above_200_average", eq=True))),
                  ("weaker", "Weaker", ALL(f("rs", "change_6m", lte=-0.0001), f("rs", "above_200_average", eq=False)))],
                 "mixed", "Mixed"),
        "Leaders tend to keep leading. The benchmark itself is skipped, never Unknown."))

    out["starter:earnings-risk"] = ("Earnings risk", body(
        "Earnings risk", "Is an earnings report close enough to hit a swing trade (or overdue)?",
        [cond("earnings", "Earnings date", ref("dates.earnings", "1D"))],
        outcomes([("due", "Earnings due", ANY(f("earnings", "days_to_report", lte=10), f("earnings", "overdue", eq=True))),
                  ("just_out", "Just reported", f("earnings", "days_since_report", lte=1))], "clear", "Clear"),
        "Don't open a swing trade into earnings. 10 days covers the estimated dates (within a week 94% of the time)."))

    out["starter:event-risk"] = ("Event risk", body(
        "Event risk", "Is a market-wide event due: a rate decision, or US CPI or jobs figures?",
        [cond("rates", "Next rate decision", ref("dates.rate_decision", "1D")),
         cond("macro", "Major releases", ref("tides.storm", "1D"))],
        outcomes([("today", "Release today", f("macro", "released_today", eq=True)),
                  ("rate_decision_due", "Rate decision due", f("rates", "days_to_decision", lte=2)),
                  ("macro_due", "Release tomorrow",
                   ANY(f("macro", "days_to_cpi", lte=1), f("macro", "days_to_jobs", lte=1)))], "clear", "Clear"),
        "Don't trade into CPI, the jobs report or a rate decision. Nothing yet for oil or crop reports."))

    out["starter:crypto-flush"] = ("Crypto flush", body(
        "Crypto flush", "Has a wave of forced selling or buying just cleared out one side in the last 6 hours?",
        [cond("sweep", "Liquidation sweep (6 hours)", ref("positioning.liquidation_sweep", "1h"))],
        outcomes([("both", "Both sides flushed",
                   ALL(f("sweep", "long_confirmed", eq=True), f("sweep", "short_confirmed", eq=True))),
                  ("longs_held", "Longs flushed, held",
                   ALL(f("sweep", "long_confirmed", eq=True), f("sweep", "long_reclaimed", eq=True))),
                  ("longs", "Longs flushed", f("sweep", "long_confirmed", eq=True)),
                  ("shorts_faded", "Shorts squeezed, faded",
                   ALL(f("sweep", "short_confirmed", eq=True), f("sweep", "short_reclaimed", eq=True))),
                  ("shorts", "Shorts squeezed", f("sweep", "short_confirmed", eq=True))], "none", "None"),
        "The crypto day trader's reversal after a liquidation cascade. Can't be tested yet (records start Dec 2026)."))

    out["starter:session-vwap"] = ("Session VWAP position", body(
        "Session VWAP position", "Where is price against today's volume-weighted average price?",
        [cond("vwap", "VWAP from the day's open", ref("level.avwap", "15m", anchor="day"))],
        outcomes([("reclaimed", "Reclaimed VWAP", f("vwap", "crossed_up_recent", eq=True)),
                  ("lost", "Lost VWAP", f("vwap", "crossed_down_recent", eq=True)),
                  ("at", "At VWAP", ALL(f("vwap", "distance_atr", gte=-0.25), f("vwap", "distance_atr", lte=0.25))),
                  ("above", "Above VWAP", f("vwap", "position", eq="above"))], "below", "Below VWAP"),
        "The intraday reference big traders use. Not for forex (no volume)."))

    out["starter:opening-range"] = ("Opening range breakout", body(
        "Opening range breakout", "Has price closed outside the first 30 minutes' range today, and has the break held?",
        [cond("orb", "Session levels (30-minute opening range)", ref("levels.session", "15m"))],
        outcomes([("no_range", "No opening range",
                   ANY(*[f("orb", "or_state", eq=v) for v in ("not_started", "forming", "none", "between_sessions")])),
                  ("failed_up", "Failed up", ALL(f("orb", "or_break", eq="up"), f("orb", "to_or_high_pct", gte=0))),
                  ("up", "Broke up", f("orb", "or_break", eq="up")),
                  ("failed_down", "Failed down", ALL(f("orb", "or_break", eq="down"), f("orb", "to_or_low_pct", lte=0))),
                  ("down", "Broke down", f("orb", "or_break", eq="down"))], "inside", "Inside range"),
        "The classic day-trading entry, and its failed version. Volume is checked in the Set, not here."))

    out["starter:gap-prior-day"] = ("Gap and prior day", body(
        "Gap and prior day", "Did today open with a gap, and is price above, inside or below yesterday's range?",
        [cond("sess", "Session levels", ref("levels.session", "15m"))],
        outcomes([("gap_up_above", "Gap up, above range",
                   ALL(f("sess", "gap_atr", gte=0.5), f("sess", "position_prior", eq="above"))),
                  ("gap_down_below", "Gap down, below range",
                   ALL(f("sess", "gap_atr", lte=-0.5), f("sess", "position_prior", eq="below"))),
                  ("above", "Above prior range", f("sess", "position_prior", eq="above")),
                  ("below", "Below prior range", f("sess", "position_prior", eq="below"))], "inside", "Inside prior range"),
        "A day trader's first question each morning. The gap is measured in whole-day moves."))

    out["starter:trending-ranging"] = ("Trending or ranging (ADX)", body(
        "Trending or ranging (ADX)", "Is this price trending or moving sideways (ADX, daily)?",
        [cond("adx", "Regime (ADX)", ref("regime.state", "1D"))],
        outcomes([("trend_up", "Trending up", ALL(f("adx", "state", eq="trending"), f("adx", "di_direction", eq="up"))),
                  ("trend_down", "Trending down",
                   ALL(f("adx", "state", eq="trending"), f("adx", "di_direction", eq="down"))),
                  ("trending", "Trending", f("adx", "state", eq="trending")),
                  ("ranging", "Ranging", f("adx", "state", eq="ranging"))], "changing", "Changing"),
        "Tells a member when pullback and VWAP Sets fit, and when breakout Sets do."))
    return out
