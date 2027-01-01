"""
Ready-made funnels (a starting point to copy and change), written from a beta tester's description and a "BTC Hybrid" Pine
script (10 Nov 2026):

* the narrowing stages: EMA 20 above EMA 50 on the daily, then the 12-hour, then the 4-hour (below, for shorts);
* the 1-hour entry check, as his script's entry rules without the parts a scan cannot know (his trade history and
  cool-down after a loss): the 1-hour EMA 20 above EMA 50; the candle pulled back to the EMA 20 and closed above it,
  or crossed back above it; momentum: a higher close than the candle before, or a green candle with a bigger body than
  usual (a Set compares with "at least", so a body exactly average also counts); volume at least 0.7 times its
  20-candle average. Shorts mirror every line.

Descriptions, not forecasts: nobody has tested what followed these answers.
"""

from __future__ import annotations

import copy

import group_library

TIMEFRAMES = ("1D", "12h", "4h")             # crypto: daily, 12-hour, 4-hour
EQUITY_TIMEFRAMES = ("1W", "1D", "4h")        # equities trade 6.5 hours a day, so a 12-hour candle is the daily
LIBRARY_TIMEFRAMES = ("1W", "1D", "12h", "4h")
ENTRY_TIMEFRAME = "1h"
BASE = {"schema": "angstrom.set/1", "lineage_version": 3, "score": None, "market_context": [], "groups": []}


def _item(key: str, label: str, signal: str, timeframe: str, **params) -> dict:
    return {"key": key, "label": label, "role": "condition",
            "ref": {"id": signal, "version": 1, "timeframe": timeframe, "params": params}}


def trend_set(timeframe: str, direction: str) -> dict:
    up = direction == "long"
    word = WORDS[timeframe]
    return {**BASE, "name": f"EMA 20 {'above' if up else 'below'} EMA 50 ({word})",
            "purpose": f"On the {word} candles, the 20-candle EMA is {'above' if up else 'below'} the 50-candle EMA: "
                       f"{'an uptrend' if up else 'a downtrend'} as two averages see it.",
            "standalone": [_item("emas", "EMA 20 vs 50", "ma.pair", timeframe, kind="EMA", fast=20, slow=50)],
            "decision": {"version": 1, "rule": {"member": "emas", "field": "order",
                                                "eq": "fast_above" if up else "fast_below"}}}


TURN_WITHIN = 5          # daily closes
OVERSOLD, OVERBOUGHT = 20, 80


def turn_set(direction: str) -> dict:
    """The daily stage since 10 Nov 2026 (the trend alone let most coins through in a one-way market): the daily trend,
    and daily momentum turning back from an extreme against it in the last few days. Longs: EMA 20 above EMA 50, and
    the Stochastic %K was 20 or lower (oversold) within the last 5 daily closes and is back above 20 now. Shorts mirror
    it (80 or higher, back below 80). The tester's own daily read is momentum turning from oversold or overbought; his
    WaveTrend oscillator is not in the library yet, so the Stochastic stands in."""
    up = direction == "long"
    side = "above" if up else "below"
    extreme = ({"member": "stoch", "field": "k", "lte": OVERSOLD} if up
               else {"member": "stoch", "field": "k", "gte": OVERBOUGHT})
    back = ({"member": "stoch", "field": "k", "gte": OVERSOLD + 0.01} if up
            else {"member": "stoch", "field": "k", "lte": OVERBOUGHT - 0.01})
    return {**BASE, "name": f"Daily {'uptrend, momentum turning up' if up else 'downtrend, momentum turning down'}",
            "purpose": (f"On the daily candles, EMA 20 {side} EMA 50, and the Stochastic %K was "
                        f"{'20 or lower (oversold)' if up else '80 or higher (overbought)'} within the last "
                        f"{TURN_WITHIN} daily closes and is back {'above 20' if up else 'below 80'} now: a pullback "
                        f"inside the trend whose momentum has turned {'up' if up else 'down'} again."),
            "standalone": [_item("emas", "EMA 20 vs 50", "ma.pair", "1D", kind="EMA", fast=20, slow=50),
                           _item("stoch", "Stochastic %K", "stochastic.level", "1D")],
            "decision": {"version": 1, "rule": {"all": [
                {"member": "emas", "field": "order", "eq": "fast_above" if up else "fast_below"},
                {"sequence": {"first": extreme, "then": back, "within": TURN_WITHIN}}]}}}


def entry_set(direction: str, timeframe: str = ENTRY_TIMEFRAME, volume: bool = True) -> dict:
    """The 1-hour pullback entry. volume=False for forex (12 Dec 2026): Yahoo reports no volume for currencies, so a
    volume line could never be decided and the stage would answer Unknown for ever."""
    up = direction == "long"
    side = "above" if up else "below"
    body = {**BASE, "name": f"Pullback entry ({'long' if up else 'short'}, 1-hour{'' if volume else ', no volume'})",
            "purpose": (f"On the 1-hour candles: EMA 20 {side} EMA 50; the candle came back to the EMA 20 and closed "
                        f"{side} it, or crossed back {side} it; momentum agrees (a {'higher' if up else 'lower'} close, "
                        f"or a {'green' if up else 'red'} candle at least its usual size)"
                        + ("; volume at least 0.7 times usual." if volume else ". No volume line: currencies have no "
                           "central volume.")),
            "standalone": [
                _item("emas", "EMA 20 vs 50", "ma.pair", timeframe, kind="EMA", fast=20, slow=50),
                _item("ema20", "EMA 20", "ma.line", timeframe, kind="EMA", length=20),
                _item("candle", "Last candle", "candle.shape", timeframe, average=10),
                _item("volume", "Relative volume", "volume.relative", timeframe),
            ],
            "decision": {"version": 1, "rule": {"all": [
                {"member": "emas", "field": "order", "eq": "fast_above" if up else "fast_below"},
                {"any": [{"member": "ema20", "field": "retest_from_above" if up else "retest_from_below", "eq": True},
                         {"member": "ema20", "field": "crossed_up" if up else "crossed_down", "eq": True}]},
                # momentum: a higher close, or a green candle at least its usual size. Written as two "any" lines
                # (higher or green) and (higher or big body), which is the same check in a shape the editor shows.
                {"any": [{"member": "candle", "field": "close_vs_previous", "eq": "higher" if up else "lower"},
                         {"member": "candle", "field": "colour", "eq": "green" if up else "red"}]},
                {"any": [{"member": "candle", "field": "close_vs_previous", "eq": "higher" if up else "lower"},
                         {"member": "candle", "field": "body_vs_average", "gte": 1}]},
                {"member": "volume", "gte": 0.7},
            ]}}}
    if not volume:
        body["standalone"] = [m for m in body["standalone"] if m["key"] != "volume"]
        body["decision"]["rule"]["all"] = [r for r in body["decision"]["rule"]["all"] if r.get("member") != "volume"]
    return body


WORDS = {"1W": "weekly", "1D": "daily", "12h": "12-hour", "4h": "4-hour", "1h": "1-hour"}


def wave_turn_set(direction: str) -> dict:
    """The daily stage since 11 Nov 2026: the daily trend, and the tester's own daily read, WaveTrend turning back from an
    extreme in the last few days (his yellow arrows; it replaces the Stochastic stand-in). Longs: EMA 20 above EMA 50,
    WaveTrend crossed up while oversold within the last 5 daily closes, and the wave is still rising. Shorts mirror it
    (crossed down while overbought, still falling)."""
    up = direction == "long"
    side = "above" if up else "below"
    return {**BASE, "name": f"Daily {'uptrend, WaveTrend turned up' if up else 'downtrend, WaveTrend turned down'}",
            "purpose": (f"On the daily candles, EMA 20 {side} EMA 50, and WaveTrend turned "
                        f"{'up from oversold' if up else 'down from overbought'} within the last {TURN_WITHIN} daily "
                        f"closes and is still {'rising' if up else 'falling'}: a pullback inside the trend whose "
                        "momentum wave has turned back (the 📡 Sonar waves)."),
            "standalone": [_item("emas", "EMA 20 vs 50", "ma.pair", "1D", kind="EMA", fast=20, slow=50),
                           _item("wave", "WaveTrend", "osc.wavetrend", "1D")],
            "decision": {"version": 1, "rule": {"all": [
                {"member": "emas", "field": "order", "eq": "fast_above" if up else "fast_below"},
                {"sequence": {"first": {"member": "wave", "field": "turned_up_from_oversold_ago" if up
                                        else "turned_down_from_overbought_ago", "lte": 0},
                              "then": {"member": "wave", "field": "direction", "eq": "rising" if up else "falling"},
                              "within": TURN_WITHIN}}]}}}


TF_WORDS = {"1W": "weekly", "1D": "daily", "12h": "12-hour", "4h": "4-hour", "1h": "1-hour", "30m": "30-minute",
            "15m": "15-minute"}


WT_WITHIN = {"1D": 5}          # a daily divergence counts for 5 candles, the rest for 10 (trader review, 18 Dec 2026)
WT_TIMEFRAMES = ("1D", "12h", "4h", "1h")


def wavetrend_group(direction: str) -> dict:
    """The merged WaveTrend divergence Group (18 Dec 2026, replaces the six "... on any of / 2+ of ..." Groups): the
    Divergence signal (WaveTrend, swings 5/5, gaps 5..60) on the daily, 12-hour, 4-hour and 1-hour charts, labelled
    by how many show a recent divergence that way: 2+ timeframes, 1 timeframe, None. Shares count 3 (no 12-hour
    candles: that member is skipped). Weekly is left out: it needs 18 months of history."""
    import signal_groups as sg

    word = "bullish" if direction == "long" else "bearish"
    members = []
    for tf in WT_TIMEFRAMES:
        within = WT_WITHIN.get(tf, 10)
        params = {"oscillator": "wavetrend", "left": 5, "right": 5, "min_gap": 5, "max_gap": 60, "active_bars": within}
        members.append({"key": f"div_{tf.lower()}", "label": f"Divergence (WaveTrend, {TF_WORDS[tf]})", "role": "score",
                        "category": "momentum", "ref": {"id": "ta.divergence", "version": 2, "timeframe": tf,
                                                        "params": params},
                        "weight": 1, "when_unavailable": "exclude",
                        "transform": {"kind": "events", "version": 1, "within_candles": within,
                                      "up_types": ["regular_bullish", "hidden_bullish"],
                                      "down_types": ["regular_bearish", "hidden_bearish"]}})
    hits = [{"member": m["key"], "events": {"type_in": [f"regular_{word}", f"hidden_{word}"],
                                            "within_candles": m["transform"]["within_candles"]}} for m in members]
    body = {
        "schema": "angstrom.group/1", "name": f"{word.title()} WaveTrend divergence", "lineage_version": 3,
        "question": f"On how many of the daily, 12-hour, 4-hour and 1-hour charts is there a recent {word} "
                    "WaveTrend divergence?",
        "purpose": "Regular or hidden divergence, confirmed within the last 5 daily or 10 shorter candles and not "
                   "broken since. 1-hour and 4-hour often see the same swing: 2+ is agreement, not independent proof.",
        "score": {"method": "weighted_mean", "range": [-1, 1], "min_coverage": {"num": 1, "den": len(members)},
                  "meaning": "+1: only bullish divergences recently; -1: only bearish; 0: none or both."},
        "members": members, "conditions": [],
        "outcomes": {"version": 1, "rules": [
            {"id": "two_plus", "label": "2+ timeframes", "when": {"count_at_least": 2, "of": hits}},
            {"id": "one", "label": "1 timeframe", "when": {"any": hits}}],
            "otherwise": {"id": "none", "label": "None"}},
    }
    return {"key": "recent", "snapshot": body,
            "provenance": {"source_config": "provided", "note": f"{word} WaveTrend divergence across timeframes",
                           "content_sha256": sg.content_sha256(body)}}


def wavetrend_rule(at_least: int) -> list[dict]:
    """The Set lines reading the merged Group, to be joined with "any": 2+ timeframes, or (at least 1) either label.
    Plain "is" lines, so the Set opens in the editor."""
    labels = ["two_plus"] if at_least >= 2 else ["one", "two_plus"]
    return [{"group": "recent", "outcome": {"eq": x}} for x in labels]


def divergence_set(direction: str, at_least: int = 2) -> dict:
    up = direction == "long"
    word = "bullish" if up else "bearish"
    return {**BASE, "name": f"{word.title()} divergence on {at_least}+ timeframes",
            "purpose": (f"Regular or hidden {word} divergence between price swings and WaveTrend on at least "
                        f"{at_least} of the daily, 12-hour, 4-hour and 1-hour timeframes at once (shares have no "
                        "12-hour candles, so they count 3)."),
            "groups": [wavetrend_group(direction)], "standalone": [],
            "decision": {"version": 1, "rule": (lambda r: r[0] if len(r) == 1 else {"any": r})(wavetrend_rule(at_least))}}


def library_key(timeframe: str | None, direction: str) -> str:
    """The provided-library key of a funnel stage's Set (prism.library_sets embeds exactly these bodies)."""
    if timeframe == "wave":
        return f"demo:wave_turn_{'up' if direction == 'long' else 'down'}_1d"
    if timeframe == "divergence":
        return f"demo:divergence_{'bullish' if direction == 'long' else 'bearish'}_mtf"
    if timeframe == "turn":
        return f"demo:turn_{'up' if direction == 'long' else 'down'}_1d"
    if timeframe is None:
        return f"demo:entry_{direction}_1h"
    if timeframe == "entry_novol":
        return f"demo:entry_{direction}_1h_novol"
    return f"demo:ema_{'up' if direction == 'long' else 'down'}_{timeframe.lower()}"


def library() -> dict[str, dict]:
    out = {}
    for direction in ("long", "short"):
        for tf in LIBRARY_TIMEFRAMES:
            out[library_key(tf, direction)] = trend_set(tf, direction)
        out[library_key(None, direction)] = entry_set(direction)
        out[library_key("entry_novol", direction)] = entry_set(direction, volume=False)
        out[library_key("turn", direction)] = turn_set(direction)
        out[library_key("wave", direction)] = wave_turn_set(direction)
        out[library_key("divergence", direction)] = divergence_set(direction)
    out.update(trader_library())
    out.update(fast_library())
    return out


def explanations() -> dict[str, tuple[str, str, str, str]]:
    """Perspectives (perspectives.EXPLAIN) for each provided funnel Set: what, the rule, why traders look, caveat."""
    out = {}
    for direction in ("long", "short"):
        up = direction == "long"
        for tf in LIBRARY_TIMEFRAMES:
            out[library_key(tf, direction)] = (
                f"An {'uptrend' if up else 'downtrend'} on the {WORDS[tf]} candles, as two averages see it.",
                f"Yes when the {WORDS[tf]} EMA 20 is {'above' if up else 'below'} the EMA 50.",
                "Many traders only trade in the direction of the trend, checked on several timeframes. It is a stage "
                "of the ready-made trend funnels.",
                "Averages lag: the trend may already be turning when this changes, and in sideways markets it flips "
                "back and forth.")
        out[library_key(None, direction)] = (
            f"A pullback {'buy' if up else 'sell'} setup on the 1-hour candles.",
            f"Yes when the 1-hour EMA 20 is {'above' if up else 'below'} the EMA 50, the candle came back to the EMA 20 "
            f"and closed {'above' if up else 'below'} it (or crossed back), momentum agrees and volume is at least 0.7 "
            "times usual.",
            "Waiting for a pullback to the average in an established trend is a common entry approach; these are the "
            "entry rules of a beta tester's own script. It is the last stage of the ready-made trend funnels.",
            "Pullbacks can turn into reversals, and one hourly candle says little on its own. Nobody has tested what "
            "followed these answers.")
        out[library_key("entry_novol", direction)] = (
            f"A pullback {'buy' if up else 'sell'} setup on the 1-hour candles, without a volume line (for currencies).",
            f"Yes when the 1-hour EMA 20 is {'above' if up else 'below'} the EMA 50, the candle came back to the EMA 20 "
            f"and closed {'above' if up else 'below'} it (or crossed back) and momentum agrees.",
            "The same entry as the ready-made trend funnels' last stage, without volume: currencies trade between "
            "banks, with no central volume to read. It is the last stage of the ready-made forex trend funnels.",
            "Pullbacks can turn into reversals, and one hourly candle says little on its own. Nobody has tested what "
            "followed these answers.")
        out[library_key("turn", direction)] = (
            f"A pullback inside a daily {'uptrend' if up else 'downtrend'} whose momentum has just turned back.",
            f"Yes when the daily EMA 20 is {'above' if up else 'below'} the EMA 50 and the daily Stochastic %K was "
            f"{'20 or lower' if up else '80 or higher'} within the last 5 closes and is back "
            f"{'above 20' if up else 'below 80'} now.",
            "Traders who follow the trend often wait for a pullback and enter when momentum turns back their way. "
            "It is the daily stage of the ready-made trend funnels.",
            "Momentum can turn back and forth several times before a move continues, and a pullback can become a "
            "reversal. Nobody has tested what followed these answers.")
        out[library_key("wave", direction)] = (
            f"A pullback inside a daily {'uptrend' if up else 'downtrend'} whose WaveTrend has just turned back.",
            f"Yes when the daily EMA 20 is {'above' if up else 'below'} the EMA 50 and WaveTrend crossed "
            f"{'up while oversold' if up else 'down while overbought'} within the last 5 closes and is still "
            f"{'rising' if up else 'falling'}.",
            "WaveTrend (the 📡 Sonar momentum wave) turning from an extreme is a common way to time a re-entry "
            "into a trend. It is the daily stage of the ready-made trend funnels.",
            "Oscillators can turn several times before a move continues. Nobody has tested what followed these "
            "answers.")
        out[library_key("divergence", direction)] = (
            f"{'Bullish' if up else 'Bearish'} momentum divergence on several timeframes at once.",
            f"Yes when at least 2 of the daily, 12-hour, 4-hour and 1-hour timeframes show a recent regular or "
            f"hidden {'bullish' if up else 'bearish'} divergence between price swings and WaveTrend.",
            "Divergence that shows up on more than one timeframe is what multi-timeframe traders look for before a "
            "turn (regular) or a continuation (hidden).",
            "Divergences are confirmed late (5 candles) and repeat in strong trends. Nobody has tested what followed "
            "these answers.")
    out.update(trader_explanations())
    out.update(fast_explanations())
    return out


# The check timeframes of earlier provided funnels, so a copy of one is still recognised (and offered Update to the
# latest provided version) after the provided funnel gains or loses a stage.
EARLIER_SHAPES = {"crypto": [("1D", "12h", "4h", "1h")], "equity": [], "commodity": [], "forex": []}


def market_word(market: str) -> str:
    """The market in a provided funnel's name: "Trend crypto longs", "Trend commodity longs", "Trend forex longs"."""
    return market if market in ("equity", "commodity", "forex") else "crypto"


def trend_funnel(direction: str, market: str = "crypto") -> dict:
    """{name, direction, market, stages: [{label, timeframe, set_body, set_source}]} ready for funnel_save.
    Crypto: the daily trend (wide), the daily WaveTrend turn, 12-hour, 4-hour, then the 1-hour entry. Equities: weekly, daily, 4-hour (from the session open),
    then the 1-hour entry."""
    if market == "equity":
        labels, tfs = ("Weekly", "Daily", "Shortlist (4-hour)"), EQUITY_TIMEFRAMES
    else:
        labels, tfs = ("Daily", "12-hour", "Shortlist (4-hour)"), TIMEFRAMES
    stages = [{"label": label, "timeframe": tf, "set_body": trend_set(tf, direction),
               "set_source": {"provided": library_key(tf, direction)}} for label, tf in zip(labels, tfs)]
    for st_ in stages:                     # the daily stage also needs momentum turning: WaveTrend (11 Nov 2026)
        if st_["timeframe"] == "1D":
            st_.update({"label": "Daily (trend + WaveTrend turn)", "set_body": wave_turn_set(direction),
                        "set_source": {"provided": library_key("wave", direction)}})
    if market != "equity":                 # crypto: a wide first stage, the daily trend alone (12 Nov 2026), so
        stages.insert(0, {"label": "Daily trend", "timeframe": "1D",      # coins build towards the WaveTrend turn
                          "set_body": trend_set("1D", direction),        # instead of the funnel being empty most days
                          "set_source": {"provided": library_key("1D", direction)}})
    fx = market == "forex"                 # no volume for currencies (12 Dec 2026)
    stages.append({"label": "Entry (1-hour)", "timeframe": ENTRY_TIMEFRAME, "set_body": entry_set(direction, volume=not fx),
                   "set_source": {"provided": library_key("entry_novol" if fx else None, direction)}})
    arrow = "▲" if direction == "long" else "▼"
    what = market_word(market)
    return {"name": f"Trend {what} {'longs' if direction == 'long' else 'shorts'} {arrow}",
            "direction": direction, "market": market, "stages": stages}


# ------------------------------------------------------------------------------------- a trader's dip entry and top
# warning (19 Nov 2026), from a beta tester's description of his own process: money flow and the higher timeframes
# set the direction; momentum at an extreme on the 4-hour; then the 1-hour confluence (a big Sonar dot, the Stoch RSI
# pair crossing back from an extreme, a candle that closes the right way). The warning is the mirror at the top: daily
# momentum high, bearish divergence or a double top on the 4-hour, then the 1-hour top confluence. Shorts (and the
# "bottom warning") mirror every line.
# Tested 19 Nov 2026 on hourly candles of 30 coins (2021 to Oct 2024): as fixed rules these confluences were not
# followed by better moves than an ordinary hour. They find where the conditions line up, for a trader to look at.

def money_flow_set(direction: str, timeframe: str = "1D") -> dict:
    up = direction == "long"
    word = WORDS[timeframe]
    return {**BASE, "name": f"Money flowing {'in' if up else 'out'} ({word})",
            "purpose": f"On the {word} candles, the Sonar money flow is {'above' if up else 'below'} zero: more money "
                       f"{'coming in than going out' if up else 'going out than coming in'}, as the green and red "
                       "money-flow area shows it.",
            "standalone": [_item("flow", "Money flow", "flow.money", timeframe)],
            "decision": {"version": 1, "rule": {"member": "flow", "field": "value",
                                                **({"gte": 0.01} if up else {"lte": -0.01})}}}


def htf_agree_set(direction: str) -> dict:
    up = direction == "long"
    return {**BASE, "name": f"Higher timeframes agree ({'up' if up else 'down'})",
            "purpose": f"The trend points {'up' if up else 'down'} on at least 2 of the 4-hour, daily and weekly "
                       "timeframes: most of the bigger picture agrees, without needing every one.",
            "standalone": [_item("mtf", "Timeframes agreeing", "mtf.alignment", "1D", set="position")],
            "decision": {"version": 1, "rule": {"member": "mtf", "field": f"trend_counts.{'up' if up else 'down'}",
                                                "gte": 2}}}


def momentum_extreme_set(direction: str, timeframe: str) -> dict:
    """long: momentum low (the dip); short: momentum high (the top)."""
    low = direction == "long"
    word = WORDS[timeframe]
    return {**BASE, "name": f"Momentum {'low' if low else 'high'} ({word})",
            "purpose": (f"On the {word} candles, momentum is at the {'bottom' if low else 'top'} of its range: the "
                        f"Stoch RSI curves are both {'low (20 or under)' if low else 'high (80 or over)'} or crossed "
                        f"{'up from oversold' if low else 'down from overbought'} in the last 3 candles, or the Sonar "
                        f"wave is {'oversold' if low else 'overbought'}."),
            "standalone": [_item("srsi", "Stoch RSI", "osc.stoch_rsi", timeframe),
                           _item("wave", "WaveTrend", "osc.wavetrend", timeframe)],
            "decision": {"version": 1, "rule": {"any": [
                {"member": "srsi", "field": "zone", "eq": "oversold" if low else "overbought"},
                {"member": "srsi", "field": "turned_up_from_oversold_ago" if low else "turned_down_from_overbought_ago", "lte": 2},
                {"member": "wave", "field": "zone", "eq": "oversold" if low else "overbought"}]}}}


def confluence_set(direction: str, timeframe: str = "1h") -> dict:
    """long: the bottom confluence; short: the top confluence."""
    low = direction == "long"
    word = WORDS[timeframe]
    return {**BASE, "name": f"{'Bottom' if low else 'Top'} confluence ({word})",
            "purpose": (f"On the {word} candles: WaveTrend turned {'up from oversold' if low else 'down from overbought'} (the big {'green' if low else 'red'} Sonar dot) in the last 3 candles, the "
                        f"Stoch RSI turned {'up from oversold' if low else 'down from overbought'} in the last "
                        f"3, and the last candle closed {'green' if low else 'red'}. A trader's "
                        f"{'bottoming' if low else 'topping'} checklist; it finds the setup, it doesn't forecast it."),
            "standalone": [_item("wave", "WaveTrend", "osc.wavetrend", timeframe),
                           _item("srsi", "Stoch RSI", "osc.stoch_rsi", timeframe),
                           _item("candle", "Last candle", "candle.shape", timeframe, average=10)],
            "decision": {"version": 1, "rule": {"all": [
                {"member": "wave", "field": "turned_up_from_oversold_ago" if low else "turned_down_from_overbought_ago",
                 "lte": 2},
                {"member": "srsi", "field": "turned_up_from_oversold_ago" if low else "turned_down_from_overbought_ago", "lte": 2},
                {"member": "candle", "field": "colour", "eq": "green" if low else "red"}]}}}


def turn_shape_set(direction: str, timeframe: str = "4h", market: str = "crypto") -> dict:
    """long: bullish divergence or a double bottom (W); short: bearish divergence or a double top (M). Equities read
    divergence on the weekly, daily, 4-hour and 1-hour (12 Dec 2026: the crypto set's 12-hour candle is just the
    daily one for a share)."""
    low = direction == "long"
    word = WORDS[timeframe]
    shape = "double_bottom" if low else "double_top"
    eq = market == "equity"
    return {**BASE, "name": f"{'Bullish divergence or double bottom' if low else 'Bearish divergence or double top'}",
            "purpose": (f"A {'bullish' if low else 'bearish'} divergence between price and WaveTrend on at least one of "
                        f"the {'daily' if eq else 'daily, 12-hour'}, 4-hour and 1-hour timeframes, or a "
                        f"{'double bottom (W)' if low else 'double top (M)'} confirmed on the {word} candles in the "
                        "last 10 candles: signs a move is running out of steam."),
            "groups": [wavetrend_group(direction)],
            "standalone": [_item("shape", "Chart shapes", "shape.classic", timeframe)],
            "decision": {"version": 1, "rule": {"any": [
                *wavetrend_rule(1), {"member": "shape", "field": f"{shape}_ago", "lte": 9}]}}}


TRADER_KEYS = {
    ("flow", "long"): "demo:flow_in_1d", ("flow", "short"): "demo:flow_out_1d",
    ("htf", "long"): "demo:htf_up", ("htf", "short"): "demo:htf_down",
    ("extreme_1D", "long"): "demo:mom_low_1d", ("extreme_1D", "short"): "demo:mom_high_1d",
    ("extreme_4h", "long"): "demo:mom_low_4h", ("extreme_4h", "short"): "demo:mom_high_4h",
    ("confluence", "long"): "demo:bottom_1h", ("confluence", "short"): "demo:top_1h",
    ("shape", "long"): "demo:div_or_w_4h", ("shape", "short"): "demo:div_or_m_4h",
    ("shape_eq", "long"): "demo:div_or_w_4h_eq", ("shape_eq", "short"): "demo:div_or_m_4h_eq",
}


def trader_library() -> dict[str, dict]:
    out = {}
    for direction in ("long", "short"):
        out[TRADER_KEYS[("flow", direction)]] = money_flow_set(direction)
        out[TRADER_KEYS[("htf", direction)]] = htf_agree_set(direction)
        out[TRADER_KEYS[("extreme_1D", direction)]] = momentum_extreme_set(direction, "1D")
        out[TRADER_KEYS[("extreme_4h", direction)]] = momentum_extreme_set(direction, "4h")
        out[TRADER_KEYS[("confluence", direction)]] = confluence_set(direction)
        out[TRADER_KEYS[("shape", direction)]] = turn_shape_set(direction)
        out[TRADER_KEYS[("shape_eq", direction)]] = turn_shape_set(direction, market="equity")
    return out


def _stage(label: str, timeframe: str, kind: str, direction: str) -> dict:
    key = TRADER_KEYS[(kind, direction)]
    return {"label": label, "timeframe": timeframe, "set_body": trader_library()[key], "set_source": {"provided": key}}


def dip_funnel(direction: str, market: str = "crypto") -> dict:
    """Dip entry (long) / rally entry (short): daily money flow, the higher timeframes agreeing, 4-hour momentum at
    the extreme against the trend, then the 1-hour confluence."""
    up = direction == "long"
    stages = [_stage(f"Money {'in' if up else 'out'} (daily)", "1D", "flow", direction),
              _stage("Higher timeframes agree", "1D", "htf", direction),
              _stage(f"4-hour {'dip' if up else 'rally'}", "4h", "extreme_4h", direction),
              _stage("Entry (1-hour confluence)", "1h", "confluence", direction)]
    what = market_word(market)
    return {"name": f"{'Dip' if up else 'Rally'} entry {what} {'▲' if up else '▼'}", "direction": direction,
            "market": market, "stages": stages}


def top_funnel(direction: str, market: str = "crypto") -> dict:
    """Top warning (short) / bottom warning (long): daily momentum at the extreme, divergence or a double top/bottom,
    then the 1-hour confluence. For holders, a nudge to tighten a stop or take some profit; for the other side, a
    possible entry."""
    top = direction == "short"
    stages = [_stage(f"Daily momentum {'high' if top else 'low'}", "1D", "extreme_1D", direction),
              _stage(f"Divergence or {'M' if top else 'W'} shape", "4h", "shape_eq" if market == "equity" else "shape",
                     direction),
              _stage(f"{'Top' if top else 'Bottom'} confluence (1-hour)", "1h", "confluence", direction)]
    what = market_word(market)
    return {"name": f"{'Top' if top else 'Bottom'} warning {what} {'▼' if top else '▲'}", "direction": direction,
            "market": market, "stages": stages}


# ------------------------------------------------------------------------------------------------ the fast funnels
# For day traders (7 Dec 2026, agreed with Angus): they react within the hour, in both directions, on the 4-hour,
# 1-hour and 15-minute candles (the daily chart is context, never a gate), checked every 15 minutes on the top 100
# coins. Built only from library signals. News from Ripples is shown beside each candidate as a light (news.asset), not
# used as a gate. The flush funnel is crypto only (liquidations).
FAST_WORDS = {"15m": "15-minute", "1h": "1-hour", "4h": "4-hour"}
FAST_KINDS = ("breakout", "capitulation", "flush", "pullback")
FAST_POOL = {"top": 100}


def _rule(member, field=None, **op):
    return {"member": member, **({"field": field} if field else {}), **op}


def _recent_events_group(signal_id: str, label: str, timeframe: str, direction: str, within: int) -> dict:
    """A Group whose condition 'recent' is met when the signal printed a bullish (bearish) event in the last `within`
    candles. Set rules can't say "within N candles" yet, so the recency lives in a Group condition (as prism's
    "Breakout with volume")."""
    import signal_groups as sg

    word = FAST_WORDS.get(timeframe, timeframe)
    thing = label[0].lower() + label[1:] if not label[:3].isupper() else label     # "structure break", "RSI divergence"
    if signal_id == "structure.breaks":            # break events carry a kind and a direction
        ways = {"up_kinds": ["BOS", "CHoCH", "break"], "down_kinds": ["BOS", "CHoCH", "break"]}
        pick = {"direction": direction}
    else:                                          # divergence events carry a type (regular/hidden, bullish/bearish)
        ways = {"up_types": ["regular_bullish", "hidden_bullish"], "down_types": ["regular_bearish", "hidden_bearish"]}
        pick = {"type_in": [f"regular_{direction}", f"hidden_{direction}"]}
    body = {
        "schema": "angstrom.group/1", "name": f"Recent {direction} {thing} ({word})", "lineage_version": 3,
        "question": f"Was there a {direction} {thing} within the last {within} candles ({word})?",
        "score": {"method": "weighted_mean", "range": [-1, 1], "min_coverage": {"num": 1, "den": 1},
                  "meaning": f"+1: only upward events in the last {within} candles; -1: only downward; 0: none or both."},
        "members": [{"key": "ev", "label": (f"Divergence (RSI, {word})" if signal_id == "ta.divergence"
                                            else f"{word.capitalize()} {thing}"), "role": "score", "category": "structure",
                     "ref": {"id": signal_id, "version": 2 if signal_id == "ta.divergence" else 1, "timeframe": timeframe,
                             "params": {"oscillator": "rsi"} if signal_id == "ta.divergence" else {}},
                     "weight": 1, "when_unavailable": "exclude",
                     "transform": {"kind": "events", "version": 1, "within_candles": within, **ways}}],
        "conditions": [{"key": "recent", "label": f"A {direction} {thing} within the last {within} candles ({word})",
                        "kind": "confirmation", "rule": {"member": "ev", "events": {**pick, "within_candles": within}}}],
        # 18 Dec 2026 (provided Groups v4): clearer labels, CHoCH / BOS or Regular / Hidden; the condition is unchanged
        "outcomes": group_library.event_labels(signal_id, direction, "ev", within),
    }
    return {"key": "recent", "snapshot": body,
            "provenance": {"source_config": "provided", "note": f"a recent {direction} {thing}",
                           "content_sha256": sg.content_sha256(body)}}


RECENT = {"group": "recent", "condition": "recent", "state": {"eq": "met"}}


def fast_set(kind: str, step: int, direction: str) -> dict:
    """The Set of one fast funnel's stage (step 1, 2 or 3; 4-hour, 1-hour, 15-minute; the flush funnel: 1-hour,
    1-hour, 15-minute). Long and short mirror each other."""
    up = direction == "long"
    side, other = ("bullish", "bearish") if up else ("bearish", "bullish")
    anchor = "swing_low" if up else "swing_high"
    if kind == "breakout":
        if step == 1:
            return {**BASE, "name": f"4-hour {'breakout' if up else 'breakdown'} on heavy volume",
                    "purpose": f"On the 4-hour candles, a close {'above the last swing high' if up else 'below the last swing low'} "
                               "(a structure break) in the last 2 candles, and the last candle traded at least 1.3 "
                               "times its usual volume.",
                    "groups": [_recent_events_group("structure.breaks", "Structure break", "4h", side, 2)],
                    "standalone": [_item("vol", "Relative volume", "volume.relative", "4h")],
                    "decision": {"version": 1, "rule": {"all": [RECENT, _rule("vol", gte=1.3)]}}}
        if step == 2:
            return {**BASE, "name": f"1-hour follow-through {'above' if up else 'below'} the VWAP",
                    "purpose": f"On the 1-hour candles, the close is {'above' if up else 'below'} the VWAP anchored at "
                               f"the last swing {'low' if up else 'high'}, and the last candle closed "
                               f"{'higher' if up else 'lower'} than the one before: the move is carrying on.",
                    "standalone": [_item("vwap", "Anchored VWAP", "level.avwap", "1h", anchor=anchor),
                                   _item("candle", "Last candle", "candle.shape", "1h", average=10)],
                    "decision": {"version": 1, "rule": {"all": [
                        _rule("vwap", "position", eq="above" if up else "below"),
                        _rule("candle", "close_vs_previous", eq="higher" if up else "lower")]}}}
        return {**BASE, "name": f"15-minute retest {'holds' if up else 'fails'}",
                "purpose": f"On the 15-minute candles, the price came back to the VWAP and closed "
                           f"{'above' if up else 'below'} it, or has just crossed back {'above' if up else 'below'} it, "
                           f"with the last candle {'green' if up else 'red'}.",
                "standalone": [_item("vwap", "Anchored VWAP", "level.avwap", "15m", anchor=anchor),
                               _item("candle", "Last candle", "candle.shape", "15m", average=10)],
                "decision": {"version": 1, "rule": {"all": [
                    {"any": [_rule("vwap", "retest_from_above" if up else "retest_from_below", eq=True),
                             _rule("vwap", "crossed_up" if up else "crossed_down", eq=True)]},
                    _rule("candle", "colour", eq="green" if up else "red")]}}}
    if kind == "capitulation":
        if step == 1:
            return {**BASE, "name": f"4-hour {'capitulation' if up else 'blow-off'}",
                    "purpose": f"On the 4-hour candles, the close is {'at or below the lower' if up else 'at or above the upper'} "
                               f"Bollinger band, the last 7 candles {'fell' if up else 'rose'} at least 2 expected moves, "
                               "and the last candle traded at least 1.5 times its usual volume: a stretched, "
                               f"{'panicky' if up else 'euphoric'} move.",
                    "standalone": [_item("bb", "Bollinger position", "bollinger.position", "4h"),
                                   _item("move", "Price change (7 candles)", "price.change", "4h"),
                                   _item("vol", "Relative volume", "volume.relative", "4h")],
                    "decision": {"version": 1, "rule": {"all": [
                        _rule("bb", "position", **({"lte": 0.05} if up else {"gte": 0.95})),
                        _rule("move", "move_in_expected_units", **({"lte": -2} if up else {"gte": 2})),
                        _rule("vol", gte=1.5)]}}}
        if step == 2:
            dot = "turned_up_from_oversold_ago" if up else "turned_down_from_overbought_ago"
            return {**BASE, "name": f"1-hour {'turn up' if up else 'turn down'}",
                    "purpose": f"On the 1-hour candles, a sign the {'selling' if up else 'buying'} is spent: WaveTrend "
                               f"turned {'up from oversold' if up else 'down from overbought'} (the big "
                               f"{'green' if up else 'red'} Sonar dot) in the last 3 candles, {'green' if up else 'red'} "
                               f"build-up on the experimental Sonar dot build-up, or a {side} RSI divergence in the last "
                               "3 candles.",
                    "groups": [_recent_events_group("ta.divergence", "RSI divergence", "1h", side, 3)],
                    "standalone": [_item("wave", "WaveTrend", "osc.wavetrend", "1h"),
                                   _item("press", "Sonar dot build-up (experimental)", "osc.dot_pressure", "1h")],
                    "decision": {"version": 1, "rule": {"any": [
                        _rule("wave", dot, lte=2), _rule("press", "building", eq="green" if up else "red"), RECENT]}}}
        return {**BASE, "name": f"15-minute VWAP {'reclaim' if up else 'loss'}",
                "purpose": f"On the 15-minute candles, the price has crossed back {'above' if up else 'below'} the VWAP "
                           f"anchored at the last swing {'low' if up else 'high'}, or retested it and held.",
                "standalone": [_item("vwap", "Anchored VWAP", "level.avwap", "15m", anchor=anchor)],
                "decision": {"version": 1, "rule": {"any": [
                    _rule("vwap", "crossed_up" if up else "crossed_down", eq=True),
                    _rule("vwap", "retest_from_above" if up else "retest_from_below", eq=True)]}}}
    if kind == "flush":
        w = "long" if up else "short"
        if step == 1:
            return {**BASE, "name": f"1-hour {'long flush' if up else 'short squeeze'}, confirmed",
                    "purpose": f"In the last 6 hours the price traded through a band of estimated {w} liquidations, "
                               f"and that hour the reported {w} liquidations were at least twice the coin's usual hour "
                               "and open interest fell: leveraged positions were really forced out.",
                    "standalone": [_item("sweep", "Liquidation sweep", "positioning.liquidation_sweep", "1h", hours=6)],
                    "decision": {"version": 1, "rule": {"all": [
                        _rule("sweep", f"{w}_swept", eq=True), _rule("sweep", f"{w}_confirmed", eq=True)]}}}
        if step == 2:
            return {**BASE, "name": f"One-sided {'selling' if up else 'buying'} forced out",
                    "purpose": f"Over the last 6 hours, {'longs' if up else 'shorts'} were at least 65% of the "
                               f"liquidations and the {w} liquidations were at least 3 times the coin's usual for 6 "
                               "hours (as a share of open interest, so the same rule fits every coin).",
                    "standalone": [_item("liq", "Liquidations", "positioning.liquidations", "1h", hours=6)],
                    "decision": {"version": 1, "rule": {"all": [
                        _rule("liq", "longs_share_pct", **({"gte": 65} if up else {"lte": 35})),
                        _rule("liq", f"{'longs' if up else 'shorts'}_vs_usual", gte=3)]}}}
        return {**BASE, "name": f"15-minute {'reclaim' if up else 'rejection'} of the swept level",
                "purpose": f"The price has closed back {'above' if up else 'below'} the swept level, and on the "
                           f"15-minute candles it is {'above' if up else 'below'} the VWAP anchored at the last swing "
                           f"{'low' if up else 'high'}.",
                "standalone": [_item("sweep", "Liquidation sweep", "positioning.liquidation_sweep", "1h", hours=6),
                               _item("vwap", "Anchored VWAP", "level.avwap", "15m", anchor=anchor)],
                "decision": {"version": 1, "rule": {"all": [
                    _rule("sweep", f"{w}_reclaimed", eq=True), _rule("vwap", "position", eq="above" if up else "below")]}}}
    if step == 1:
        return {**BASE, "name": f"4-hour {'uptrend' if up else 'downtrend'}, Sonar band {'rising' if up else 'falling'}",
                "purpose": f"On the 4-hour candles, the EMA 20 is {'above' if up else 'below'} the EMA 50 and the Sonar "
                           f"trend band is {'rising' if up else 'falling'}.",
                "standalone": [_item("emas", "EMA 20 vs 50", "ma.pair", "4h", kind="EMA", fast=20, slow=50),
                               _item("marks", "Sonar markers", "sonar.markers", "4h")],
                "decision": {"version": 1, "rule": {"all": [
                    _rule("emas", "order", eq="fast_above" if up else "fast_below"),
                    _rule("marks", "band_order", eq="rising" if up else "falling")]}}}
    if step == 2:
        return {**BASE, "name": f"1-hour {'pullback' if up else 'rally'}, momentum reset",
                "purpose": f"On the 1-hour candles, the Stoch RSI curves are both {'low' if up else 'high'} or crossed "
                           f"{'up from oversold' if up else 'down from overbought'} in the last 3 candles: a pause inside the "
                           "4-hour trend.",
                "standalone": [_item("srsi", "Stoch RSI", "osc.stoch_rsi", "1h")],
                "decision": {"version": 1, "rule": {"any": [
                    _rule("srsi", "zone", eq="oversold" if up else "overbought"),
                    _rule("srsi", "turned_up_from_oversold_ago" if up else "turned_down_from_overbought_ago", lte=2)]}}}
    return {**BASE, "name": f"15-minute {'push up' if up else 'push down'} on volume",
            "purpose": f"On the 15-minute candles, the last candle closed {'green and higher' if up else 'red and lower'} "
                       "than the one before, on at least its usual volume: the trend is resuming.",
            "standalone": [_item("candle", "Last candle", "candle.shape", "15m", average=10),
                           _item("vol", "Relative volume", "volume.relative", "15m")],
            "decision": {"version": 1, "rule": {"all": [
                _rule("candle", "colour", eq="green" if up else "red"),
                _rule("candle", "close_vs_previous", eq="higher" if up else "lower"), _rule("vol", gte=1.0)]}}}


FAST_TIMEFRAMES = {"breakout": ("4h", "1h", "15m"), "capitulation": ("4h", "1h", "15m"),
                   "flush": ("1h", "1h", "15m"), "pullback": ("4h", "1h", "15m")}
FAST_LABELS = {
    "breakout": (("4-hour breakout", "4-hour breakdown"), ("1-hour follow-through", "1-hour follow-through"),
                 ("15-minute retest", "15-minute retest")),
    "capitulation": (("4-hour capitulation", "4-hour blow-off"), ("1-hour turn", "1-hour turn"),
                     ("15-minute VWAP reclaim", "15-minute VWAP loss")),
    "flush": (("Long flush (1-hour)", "Short squeeze (1-hour)"), ("Forced selling", "Forced buying"),
              ("15-minute reclaim", "15-minute rejection")),
    "pullback": (("4-hour uptrend", "4-hour downtrend"), ("1-hour pullback", "1-hour rally"),
                 ("15-minute push", "15-minute push")),
}
FAST_NAMES = {"breakout": ("Breakout", "Breakdown"), "capitulation": ("Capitulation bounce", "Blow-off top"),
              "flush": ("Liquidation flush", "Short squeeze"), "pullback": ("Fast trend pullback", "Fast trend rally")}


def fast_key(kind: str, step: int, direction: str) -> str:
    return f"fast:{kind}_{step}_{direction}"


def fast_library() -> dict[str, dict]:
    return {fast_key(k, n, d): fast_set(k, n, d) for k in FAST_KINDS for n in (1, 2, 3) for d in ("long", "short")}


def fast_funnel(kind: str, direction: str, market: str = "crypto") -> dict:
    up = direction == "long"
    market = "crypto" if kind == "flush" else market
    stages = [{"label": FAST_LABELS[kind][n - 1][0 if up else 1], "timeframe": FAST_TIMEFRAMES[kind][n - 1],
               "set_body": fast_set(kind, n, direction), "set_source": {"provided": fast_key(kind, n, direction)}}
              for n in (1, 2, 3)]
    what = market_word(market)
    return {"name": f"{FAST_NAMES[kind][0 if up else 1]} {what} {'▲' if up else '▼'}", "direction": direction,
            "market": market, "stages": stages, "pool": dict(FAST_POOL), "fast": True}


def fast_explanations() -> dict[str, tuple[str, str, str, str]]:
    caveat = ("Tested on hourly history only for the parts that history allows (see the funnel's description). A "
              "fast setup finds charts worth a look within the hour; it is not a forecast.")
    out = {}
    for k in FAST_KINDS:
        for n in (1, 2, 3):
            for d in ("long", "short"):
                doc = fast_set(k, n, d)
                out[fast_key(k, n, d)] = (f"{doc['name']}: a stage of a fast funnel.", doc["purpose"],
                                          "One stage of a fast funnel for day traders: the 4-hour sets the scene, the "
                                          "1-hour confirms, the 15-minute times it.", caveat)
    return out


LEGACY_FUNNELS = {"trend": trend_funnel, "dip": dip_funnel, "top": top_funnel,
                  **{k: (lambda d, m="crypto", k=k: fast_funnel(k, d, m)) for k in FAST_KINDS}}
LEGACY_NAMES = {"trend": "Trend funnel", "dip": "Dip / rally entry funnel", "top": "Top / bottom warning funnel",
                "breakout": "⚡ Breakout / breakdown (fast)", "capitulation": "⚡ Capitulation bounce / blow-off top (fast)",
                "flush": "⚡ Liquidation flush / short squeeze (fast, crypto)",
                "pullback": "⚡ Fast trend pullback / rally"}


def legacy_funnel(kind: str, direction: str, market: str = "crypto") -> dict:
    """The provided funnels before the settings model (George's playbook reads these until George is rebuilt)."""
    return LEGACY_FUNNELS.get(kind, trend_funnel)(direction, market)


# ----------------------------------------------------------------------------------------------- the 11 provided funnels
# 19 Dec 2026 (settings model, approved): built from provided.FUNNELS. Each stage is one stored Set and its chart; the
# funnel's direction is a setting, so the same funnel runs long (▲) or short (▼) without twin Sets.

def _slug(name: str) -> str:
    return name.lower().replace(" ", "-")


def _table() -> dict:
    import provided
    return {_slug(n): (n, style, market, stages, note) for n, style, market, stages, note in provided.FUNNELS}


PROVIDED_FUNNELS = {k: (lambda d, m=None, k=k: provided_funnel(k, d, m)) for k in _table()}
FUNNEL_NAMES = {k: v[0] for k, v in _table().items()}
FUNNEL_STYLE = {k: v[1] for k, v in _table().items()}
FUNNEL_MARKET = {k: v[2] for k, v in _table().items()}
FUNNEL_NOTE = {k: v[4] for k, v in _table().items()}


def long_only(kind: str) -> str | None:
    """Why a provided funnel is offered long only, or None."""
    import provided
    return provided.FUNNEL_LONG_ONLY.get(FUNNEL_NAMES.get(kind, ""))


def running_funnels() -> dict[str, dict]:
    """{provided_key: funnel} of the provided funnels MarketNavi runs for everyone: the swing and long-term ones, long and short. The day
    funnels come last (Angus, 28 Dec 2026); forex and commodities are held back until they have price history."""
    out = {}
    for kind in _table():
        if FUNNEL_STYLE[kind] not in ("Swing", "Position") or FUNNEL_NOTE[kind].startswith("Held back"):
            continue
        for d in ("long",) if long_only(kind) else ("long", "short"):
            out[f"{kind}:{d}"] = provided_funnel(kind, d)
    return out


def provided_funnel(kind: str, direction: str, market: str | None = None) -> dict:
    """One provided funnel for a direction. Its market is its own (a crypto funnel stays crypto)."""
    import provided
    table = _table()
    kind = kind if kind in table else next(iter(table))
    name, _style, own, _stages, _note = table[kind]
    stages = provided.funnel_stages(name, direction)
    sets = provided.sets()
    shown = provided.FUNNEL_SHORT_NAMES.get(name, name) if direction == "short" else name
    return {"name": f"{shown} {'▲' if direction == 'long' else '▼'}", "direction": direction, "market": own,
            "stages": [{"label": (sets[key].get("short_name", sets[key]["name"]) if direction == "short"
                                  else sets[key]["name"])
                        + (f" ({chart})" if sum(k == key for k, _c in stages) > 1 else ""),   # the same Set twice
                        "timeframe": chart, "set_body": copy.deepcopy(sets[key]),
                        "set_source": {"provided": key}} for key, chart in stages],
            "pool": {}}


def kind_of(stages: list[dict]) -> str:
    """Which provided funnel a funnel's stages came from: the one with the same Sets on the same charts, else the one
    sharing most of them (a customised copy), else the first."""
    import provided

    got = [(str((s.get("set_source") or {}).get("provided") or ""), s.get("timeframe")) for s in stages]
    table = _table()
    for k, (n, _s, _m, st, _no) in table.items():
        if got in (list(st), provided.funnel_stages(n, "long")):
            return k
    best = max(table, key=lambda k: len(set(got) & set(table[k][3])))
    return best if set(got) & set(table[best][3]) else next(iter(table))


def legacy_kind_of(stages: list[dict]) -> str:
    """Which provided funnel a funnel's stages came from (by their provided Set keys); trend when none matches."""
    keys = {str((s.get("set_source") or {}).get("provided") or "") for s in stages}
    for k in FAST_KINDS:
        if any(x.startswith(f"fast:{k}_") for x in keys):
            return k
    trader = set(TRADER_KEYS.values())
    if keys & trader:
        top = {TRADER_KEYS[("extreme_1D", d)] for d in ("long", "short")} | \
              {TRADER_KEYS[(k, d)] for k in ("shape", "shape_eq") for d in ("long", "short")}
        return "top" if keys & top else "dip"
    return "trend"


def trader_explanations() -> dict[str, tuple[str, str, str, str]]:
    tested = ("Tested on hourly candles of 30 coins (2021 to Oct 2024): as a fixed rule it was not followed by "
              "better moves than an ordinary hour. Use it to find charts worth a look.")
    out = {}
    for d in ("long", "short"):
        up = d == "long"
        out[TRADER_KEYS[("flow", d)]] = (
            f"Money flowing {'in' if up else 'out'} on the daily candles.",
            f"Yes when the daily Sonar money flow is {'above' if up else 'below'} zero.",
            "Traders who read Market Cipher weigh money flow as much as momentum: strong money flow can keep an "
            "overbought market going.", "Money flow is computed from price and range, not from real order flow.")
        out[TRADER_KEYS[("htf", d)]] = (
            f"Most of the bigger picture points {'up' if up else 'down'}.",
            f"Yes when the trend is {'up' if up else 'down'} on at least 2 of the 4-hour, daily and weekly timeframes.",
            "Many traders want the higher timeframes on their side before looking for an entry, though not "
            "necessarily all of them.", "Trends on different timeframes change at different speeds; this lags turns.")
        for tf in ("1D", "4h"):
            out[TRADER_KEYS[(f"extreme_{tf}", d)]] = (
                f"{WORDS[tf].capitalize()} momentum at the {'bottom' if up else 'top'} of its range.",
                f"Yes when the {WORDS[tf]} Stoch RSI curves are both {'low' if up else 'high'} or crossed back in the "
                f"last 3 candles, or the Sonar wave is {'oversold' if up else 'overbought'}.",
                "Entering when momentum is at an extreme of its range, inside a trend, is a common timing approach.",
                "Momentum can stay at an extreme for a long time when the move is strong.")
        out[TRADER_KEYS[("confluence", d)]] = (
            f"The 1-hour {'bottom' if up else 'top'} checklist: dot, Stoch RSI and candle agree.",
            f"Yes when WaveTrend turned {'up from oversold' if up else 'down from overbought'} (the big {'green' if up else 'red'} Sonar dot) in the last 3 hourly candles, the Stoch RSI "
            f"turned {'up from oversold' if up else 'down from overbought'} in the last 3, and the last candle "
            f"closed {'green' if up else 'red'}.",
            "A beta tester's own confluence for timing entries and exits on the shorter timeframes.", tested)
        out[TRADER_KEYS[("shape", d)]] = (
            f"Signs a {'fall' if up else 'rise'} is running out of steam.",
            f"Yes when {'bullish' if up else 'bearish'} divergence shows on at least one timeframe, or a "
            f"{'double bottom' if up else 'double top'} was confirmed in the last 10 four-hour candles.",
            "Divergence and M or W shapes are classic signs of exhaustion that many traders look for at the edges of "
            "a range.", "Divergence repeats in strong trends, and shapes are confirmed late.")
        out[TRADER_KEYS[("shape_eq", d)]] = (
            f"Signs a {'fall' if up else 'rise'} is running out of steam (shares).",
            f"Yes when {'bullish' if up else 'bearish'} divergence shows on at least one of the weekly, daily, 4-hour "
            f"and 1-hour timeframes, or a {'double bottom' if up else 'double top'} was confirmed in the last 10 "
            "four-hour candles.",
            "Divergence and M or W shapes are classic signs of exhaustion that many traders look for at the edges of "
            "a range.", "Divergence repeats in strong trends, and shapes are confirmed late.")
    return out
