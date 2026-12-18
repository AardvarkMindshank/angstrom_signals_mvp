"""Draft bodies for the provided Groups v4 (groups_v4.md). Scratch only: nothing here is in the app."""
import copy
import sys

sys.path.insert(0, "/home/claude/angstrom_signals_mvp")
import prism  # noqa: E402

OLD = prism.provided_groups()
G = "angstrom.group/1"


LATEST = {"dates.earnings": 2, "tides.storm": 2}


def ref(sid, tf, **params):
    return {"id": sid, "version": LATEST.get(sid, 1), "timeframe": tf, "params": params}


def ctx(key, label, r):
    return {"key": key, "label": label, "role": "condition", "ref": r}


def ev(key, label, r, within, **kinds):
    t = {"kind": "events", "version": 1, "within_candles": within}
    t.update(kinds)
    return {"key": key, "label": label, "role": "score", "category": "structure", "ref": r, "weight": 1,
            "when_unavailable": "exclude", "transform": t}


def out(rules, other_id, other_label):
    return {"version": 1, "rules": [{"id": i, "label": l, "when": w} for i, l, w in rules],
            "otherwise": {"id": other_id, "label": other_label}}


def f(member, field, **cmp):
    r = {"member": member}
    if field:
        r["field"] = field
    r.update(cmp)
    return r


def e(member, **filt):
    return {"member": member, "events": filt}


ALL = lambda *x: {"all": list(x)}       # noqa: E731
ANY = lambda *x: {"any": list(x)}       # noqa: E731
NOT = lambda x: {"not": [x]}            # noqa: E731


def body(name, question, members, outcomes, score=None, conditions=None):
    d = {"schema": G, "name": name, "lineage_version": 3, "question": question, "members": members,
         "conditions": conditions or [], "outcomes": outcomes}
    if score:
        d["score"] = score
    return d


def with_outcomes(alias, outcomes):
    name, b = OLD[alias]
    b = copy.deepcopy(b)
    b["outcomes"] = outcomes
    return name, b


groups = {}

# ---------------------------------------------------------------- A. kept, clearer labels
UP, DOWN = "bullish", "bearish"
W3 = 3
groups["starter:breakout"] = with_outcomes("starter:breakout", out([
    ("both", "Both ways", ALL(e("breaks", direction=UP, within_candles=W3), e("breaks", direction=DOWN, within_candles=W3))),
    ("turned_up", "Turned up", e("breaks", direction=UP, kind_in=["CHoCH"], within_candles=W3)),
    ("broke_up", "Broke up", e("breaks", direction=UP, within_candles=W3)),
    ("turned_down", "Turned down", e("breaks", direction=DOWN, kind_in=["CHoCH"], within_candles=W3)),
    ("broke_down", "Broke down", e("breaks", direction=DOWN, within_candles=W3)),
], "none", "No break"))
for side, word in ((UP, "up"), (DOWN, "down")):
    alias = f"starter:recent-breaks-4h-{side}"
    groups[alias] = with_outcomes(alias, out([
        (f"turned_{word}", f"Turned {word}", e("ev", direction=side, kind_in=["CHoCH"], within_candles=2)),
        (f"broke_{word}", f"Broke {word}", e("ev", direction=side, within_candles=2)),
    ], "none", "None"))
    alias = f"starter:recent-rsi-1h-{side}"
    groups[alias] = with_outcomes(alias, out([
        ("regular", "Regular", e("ev", type_in=[f"regular_{side}"], within_candles=3)),
        ("hidden", "Hidden", e("ev", type_in=[f"hidden_{side}"], within_candles=3)),
    ], "none", "None"))
for alias in ("starter:trend", "starter:trend-weekly", "starter:stretch", "starter:flow"):
    groups[alias] = OLD[alias]

# ---------------------------------------------------------------- B. WaveTrend merged
WT = dict(oscillator="wavetrend", left=5, right=5, min_gap=5, max_gap=60, active_bars=10)
TFS = [("1d", "1D", "daily"), ("12h", "12h", "12-hour"), ("4h", "4h", "4-hour"), ("1h", "1h", "1-hour")]
for side, Side in ((UP, "Bullish"), (DOWN, "Bearish")):
    win = lambda tf: 5 if tf == "1D" else 10     # noqa: E731  (trader review: a 2-week-old daily hit isn't "recent" beside a 1-hour one)
    mem = [ev(f"div_{k}", f"Divergence (WaveTrend, {w})", ref("ta.divergence", tf, **WT), win(tf),
              up_types=["regular_bullish", "hidden_bullish"], down_types=["regular_bearish", "hidden_bearish"])
           for k, tf, w in TFS]
    for m in mem:
        m["category"] = "momentum"
    hit = [e(m["key"], type_in=[f"regular_{side}", f"hidden_{side}"], within_candles=m["transform"]["within_candles"]) for m in mem]
    groups[f"starter:wavetrend-{side}"] = (f"{Side} WaveTrend divergence", body(
        f"{Side} WaveTrend divergence",
        f"On how many of the daily, 12-hour, 4-hour and 1-hour timeframes is there a recent {side} WaveTrend divergence?",
        mem,
        out([("two_plus", "2+ timeframes", {"count_at_least": 2, "of": hit}),
             ("one", "1 timeframe", ANY(*hit))], "none", "None"),
        score={"method": "weighted_mean", "range": [-1, 1], "min_coverage": {"num": 1, "den": 4},
               "meaning": "+1: only bullish divergences recently; -1: only bearish; 0: none or both."}))

# ---------------------------------------------------------------- C. new
for tf, word in (("4h", "4-hour"), ("1h", "1-hour")):
    name, b = copy.deepcopy(OLD["starter:trend"])
    b["name"] = f"Trend ({word})"
    for m in b["members"]:
        m["ref"]["timeframe"] = tf
        m["key"] += f"_{tf}"
    b["purpose"] = f"Trend's own three parts on {word} candles, with the same weights and thresholds."
    b["score"]["meaning"] = b["score"]["meaning"].replace("Trend (weeks to months)", f"Trend ({word} candles)")
    groups[f"starter:trend-{tf}"] = (f"Trend ({word})", b)

groups["starter:pullback-rsi2"] = ("Short-term pullback (RSI 2)", body(
    "Short-term pullback (RSI 2)", "Has price dipped hard for a day or two inside a long-term uptrend (or popped inside a downtrend)?",
    [ctx("rsi2", "RSI (2)", ref("rsi.level", "1D", length=2)),
     ctx("sma200", "200-day average (SMA)", ref("ma.line", "1D", kind="SMA", length=200))],
    out([("dip_up", "Short dip in uptrend", ALL(f("rsi2", "rsi", lte=10), f("sma200", "position", eq="above"))),
         ("pop_down", "Short pop in downtrend", ALL(f("rsi2", "rsi", gte=90), f("sma200", "position", eq="below")))],
        "none", "None")))

groups["starter:volatility"] = ("Volatility state", body(
    "Volatility state", "Is volatility unusually high, or squeezed unusually tight?",
    [ctx("bands", "Bollinger band width (20, 2)", ref("bollinger.position", "1D")),
     ctx("atr", "ATR against its recent range", ref("volatility.atr_trend", "1D"))],
    out([("expanded", "Expanded", f("atr", "atr_pct_percentile", gte=80)),
         ("squeeze", "Squeeze", f("bands", "bands", eq="compressed"))], "normal", "Normal")))

groups["starter:highs-lows"] = ("New highs and lows", body(
    "New highs and lows", "Has price just made a genuinely new 52-week or 55-day high or low, or is it close to its 52-week high?",
    [ctx("w52", "52-week channel", ref("breakout.channel", "1D", length="52w")),
     ctx("d55", "55-day channel", ref("breakout.channel", "1D", length=55))],
    out([("listing_high", "New high since listing", ALL(f("w52", "fresh_break_up", eq=True), f("w52", "since_listing", eq=True))),
         ("new_52w_high", "New 52-week high", f("w52", "fresh_break_up", eq=True)),
         ("new_52w_low", "New 52-week low", f("w52", "fresh_break_down", eq=True)),
         ("new_55d_high", "New 55-day high", f("d55", "fresh_break_up", eq=True)),
         ("new_55d_low", "New 55-day low", f("d55", "fresh_break_down", eq=True)),
         ("near_52w_high", "Near 52-week high", f("w52", "to_high_atr", lte=3))], "none", "None")))

groups["starter:relative-strength"] = ("Relative strength", body(
    "Relative strength", "Is it beating its benchmark (S&P 500 for shares, Bitcoin for crypto) over 6 months and the long run?",
    [ctx("rs", "Relative strength", ref("strength.relative", "1D"))],
    out([("stronger", "Stronger", ALL(f("rs", "change_6m", gte=0.0001), f("rs", "above_200_average", eq=True))),
         ("weaker", "Weaker", ALL(f("rs", "change_6m", lte=-0.0001), f("rs", "above_200_average", eq=False)))],
        "mixed", "Mixed")))

groups["starter:earnings-risk"] = ("Earnings risk", body(
    "Earnings risk", "Is an earnings report close enough to hit a swing trade (or overdue)?",
    [ctx("earnings", "Earnings date", ref("dates.earnings", "1D"))],
    out([("due", "Earnings due", ANY(f("earnings", "days_to_report", lte=10), f("earnings", "overdue", eq=True))),
         ("just_out", "Just reported", f("earnings", "days_since_report", lte=1))], "clear", "Clear")))

groups["starter:event-risk"] = ("Event risk", body(
    "Event risk", "Is a market-wide event due: a rate decision, or US CPI or jobs figures?",
    [ctx("rates", "Next rate decision", ref("dates.rate_decision", "1D")),
     ctx("macro", "Major releases", ref("tides.storm", "1D"))],
    out([("today", "Release today", f("macro", "released_today", eq=True)),
         ("rate_decision_due", "Rate decision due", f("rates", "days_to_decision", lte=2)),
         ("macro_due", "Release tomorrow", ANY(f("macro", "days_to_cpi", lte=1), f("macro", "days_to_jobs", lte=1)))],
        "clear", "Clear")))

groups["starter:crypto-flush"] = ("Crypto flush", body(
    "Crypto flush", "Has a wave of forced selling or buying just cleared out one side in the last 6 hours?",
    [ctx("sweep", "Liquidation sweep (6 hours)", ref("positioning.liquidation_sweep", "1h"))],
    out([("both", "Both sides flushed", ALL(f("sweep", "long_confirmed", eq=True), f("sweep", "short_confirmed", eq=True))),
         ("longs_held", "Longs flushed, held", ALL(f("sweep", "long_confirmed", eq=True), f("sweep", "long_reclaimed", eq=True))),
         ("longs", "Longs flushed", f("sweep", "long_confirmed", eq=True)),
         ("shorts_faded", "Shorts squeezed, faded", ALL(f("sweep", "short_confirmed", eq=True), f("sweep", "short_reclaimed", eq=True))),
         ("shorts", "Shorts squeezed", f("sweep", "short_confirmed", eq=True))], "none", "None")))

groups["starter:session-vwap"] = ("Session VWAP position", body(
    "Session VWAP position", "Where is price against today's volume-weighted average price?",
    [ctx("vwap", "VWAP from the day's open", ref("level.avwap", "15m", anchor="day"))],
    out([("reclaimed", "Reclaimed VWAP", f("vwap", "crossed_up_recent", eq=True)),
         ("lost", "Lost VWAP", f("vwap", "crossed_down_recent", eq=True)),
         ("at", "At VWAP", ALL(f("vwap", "distance_atr", gte=-0.25), f("vwap", "distance_atr", lte=0.25))),
         ("above", "Above VWAP", f("vwap", "position", eq="above"))], "below", "Below VWAP")))

groups["starter:opening-range"] = ("Opening range breakout", body(
    "Opening range breakout", "Has price closed outside the first 30 minutes' range today, and has the break held?",
    [ctx("orb", "Session levels (30-minute opening range)", ref("levels.session", "15m"))],
    out([("no_range", "No opening range", ANY(*[f("orb", "or_state", eq=v) for v in ("not_started", "forming", "none", "between_sessions")])),
         ("failed_up", "Failed up", ALL(f("orb", "or_break", eq="up"), f("orb", "to_or_high_pct", gte=0))),
         ("up", "Broke up", f("orb", "or_break", eq="up")),
         ("failed_down", "Failed down", ALL(f("orb", "or_break", eq="down"), f("orb", "to_or_low_pct", lte=0))),
         ("down", "Broke down", f("orb", "or_break", eq="down"))], "inside", "Inside range")))

groups["starter:gap-prior-day"] = ("Gap and prior day", body(
    "Gap and prior day", "Did today open with a gap, and is price above, inside or below yesterday's range?",
    [ctx("sess", "Session levels", ref("levels.session", "15m"))],
    out([("gap_up_above", "Gap up, above range", ALL(f("sess", "gap_atr", gte=0.5), f("sess", "position_prior", eq="above"))),
         ("gap_down_below", "Gap down, below range", ALL(f("sess", "gap_atr", lte=-0.5), f("sess", "position_prior", eq="below"))),
         ("above", "Above prior range", f("sess", "position_prior", eq="above")),
         ("below", "Below prior range", f("sess", "position_prior", eq="below"))], "inside", "Inside prior range")))

groups["starter:trending-ranging"] = ("Trending or ranging (ADX)", body(
    "Trending or ranging (ADX)", "Is this price trending or moving sideways (ADX, daily)?",
    [ctx("adx", "Regime (ADX)", ref("regime.state", "1D"))],
    out([("trend_up", "Trending up", ALL(f("adx", "state", eq="trending"), f("adx", "di_direction", eq="up"))),
         ("trend_down", "Trending down", ALL(f("adx", "state", eq="trending"), f("adx", "di_direction", eq="down"))),
         ("trending", "Trending", f("adx", "state", eq="trending")),
         ("ranging", "Ranging", f("adx", "state", eq="ranging"))], "changing", "Changing")))

if __name__ == "__main__":
    from signal_groups import validate_group
    for k, (n, b) in groups.items():
        errs = validate_group(b)
        print(f"{'OK ' if not errs else 'ERR'} {k:34} {n}", "" if not errs else errs)
