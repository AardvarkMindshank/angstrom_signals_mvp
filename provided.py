"""
MarketNavi's provided Groups, Sets and funnels under the settings model (docs/design/settings_model.md; plan v2.1,
approved by Angus 18 Dec 2026). One place for all of them: 18 Groups, 19 Sets, 11 funnels.

Direction and chart are settings, not copies. Each Group declares its label mirrors; each Set its charts and how its
short rule is written (mirror, explicit or none). Old Groups and Sets are archived, not pinned (RETIRED_*).
"""

from __future__ import annotations

import copy

import group_library as gl
import signal_groups as sg

SET = "angstrom.set/1"
TF_ALL = ["1D", "4h", "1h"]


# ----------------------------------------------------------------------------------------------- Groups

def _mirror(*pairs, same=()):
    out = {}
    for a, b in pairs:
        out[a], out[b] = b, a
    out.update({x: x for x in same})
    return out


def _trend() -> dict:
    import prism
    doc = prism.labelled_starter("starter:trend")
    doc["name"] = "Trend"
    doc["question"] = "Is price above or below its 50- and 200-candle levels, and by how much?"
    doc["charts"] = {"default": "1D", "allowed": ["1D", "1W", "4h", "1h"]}
    doc["mirrors"] = _mirror(("bullish", "bearish"), same=("neutral",))
    return doc


def _named(alias: str, name: str) -> dict:
    import prism
    doc = prism.labelled_starter(alias)
    doc["name"] = name
    return doc


def _structure_break() -> dict:
    """Merged (18 Dec plan): daily and the two 4-hour Groups. 3 candles on every chart; "Both ways" first; the
    one-direction "met" conditions are gone (their labels say the same, plus a break both ways)."""
    import prism
    doc = prism._breakout_group()
    doc["conditions"] = []
    doc["question"] = "Did price close through recent structure in the last 3 candles, and which way?"
    doc["members"][0]["label"] = "Structure breaks"
    doc["charts"] = {"default": "1D", "allowed": TF_ALL}
    doc["mirrors"] = _mirror(("turned_up", "turned_down"), ("broke_up", "broke_down"), same=("both", "none"))
    return doc


def _rsi_divergence() -> dict:
    """Merged: the two 1-hour Groups, labels carrying their direction, "Both ways" first. Held back on every chart
    until ta.divergence is checked on real 4-hour and 1-hour prices (quant v2.1); the daily chart waits for the pivot
    dating fix."""
    m = "ev"
    w = 3
    hit = lambda t: gl.ev(m, type_in=t, within_candles=w)
    doc = gl.body(
        "Recent RSI divergence", "Was there an RSI divergence in the last 3 candles, and which way?",
        [{"key": m, "label": "Divergence (RSI)", "role": "condition",
          "ref": {"id": "ta.divergence", "version": 1, "timeframe": "1h", "params": {"oscillator": "rsi"}}}],
        gl.outcomes([("both", "Both ways", gl.ALL(hit(["regular_bullish", "hidden_bullish"]),
                                                    hit(["regular_bearish", "hidden_bearish"]))),
                     ("regular_bullish", "Regular bullish", hit(["regular_bullish"])),
                     ("hidden_bullish", "Hidden bullish", hit(["hidden_bullish"])),
                     ("regular_bearish", "Regular bearish", hit(["regular_bearish"])),
                     ("hidden_bearish", "Hidden bearish", hit(["hidden_bearish"]))], "none", "None"),
        "Regular: a possible turn. Hidden: the trend going on. Held back until checked on real prices.")
    doc["charts"] = {"default": "1h", "allowed": ["1h", "4h"]}
    doc["mirrors"] = _mirror(("regular_bullish", "regular_bearish"), ("hidden_bullish", "hidden_bearish"),
                             same=("both", "none"))
    return doc


def _wavetrend() -> dict:
    """Merged: bullish and bearish. The count follows the Set's direction (follows_direction); with no direction the
    Groups page and asset page show both counts. Same charts, recency and pivot settings both ways."""
    import funnel_templates as ft
    doc = copy.deepcopy(ft.wavetrend_group("long")["snapshot"])
    doc["name"] = "WaveTrend divergence"
    doc["question"] = ("On how many of the daily, 12-hour, 4-hour and 1-hour charts is there a recent WaveTrend "
                       "divergence in the trade's direction?")
    doc["follows_direction"] = True       # the labels are written for long; short swaps bullish ↔ bearish
    doc["mirrors"] = _mirror(same=("two_plus", "one", "none"))
    return doc


def groups() -> dict[str, tuple[str, dict]]:
    """alias -> (name, stored body). Aliases of kept Groups are unchanged."""
    new = gl.new_groups()
    g = {k: copy.deepcopy(v[1]) for k, v in new.items()}
    g["starter:long-term-trend"]["mirrors"] = _mirror(("uptrend", "downtrend"), ("recovering", "weakening"),
                                                      same=("flat",))
    g["starter:pullback-rsi2"]["mirrors"] = _mirror(("dip_up", "pop_down"), same=("none",))
    g["starter:volatility"]["mirrors"] = _mirror(same=("expanded", "squeeze", "normal"))
    g["starter:highs-lows"]["mirrors"] = {**_mirror(("listing_high", "listing_low"), ("new_52w_high", "new_52w_low"),
                                                    ("new_55d_high", "new_55d_low"), same=("none",)),
                                          "near_52w_high": None}
    g["starter:relative-strength"]["mirrors"] = _mirror(("stronger", "weaker"), same=("mixed",))
    g["starter:earnings-risk"]["mirrors"] = _mirror(same=("due", "just_out", "clear"))
    g["starter:event-risk"]["mirrors"] = _mirror(same=("today", "tomorrow", "clear"))
    g["starter:crypto-flush"]["mirrors"] = _mirror(("longs_held", "shorts_faded"), ("longs", "shorts"), same=("both", "none"))
    g["starter:session-vwap"]["mirrors"] = _mirror(("reclaimed", "lost"), ("above", "below"),
                                                   same=("crossed_both", "at", "none"))
    g["starter:opening-range"]["mirrors"] = _mirror(("failed_up", "failed_down"), ("up", "down"),
                                                    same=("no_range", "inside"))
    g["starter:gap-prior-day"]["mirrors"] = _mirror(("gap_up_above", "gap_down_below"), ("above", "below"),
                                                    same=("inside",))
    adx = g["starter:trending-ranging"]
    adx["mirrors"] = _mirror(("trend_up", "trend_down"), same=("trending", "ranging", "changing"))
    adx["charts"] = {"default": "1D", "allowed": TF_ALL}
    adx["question"] = "Is this price trending or moving sideways (ADX)?"
    stretch = _named("starter:stretch", "Stretch")
    stretch["mirrors"] = _mirror(("stretched_up", "stretched_down"), same=("normal",))
    flow = _named("starter:flow", "Flow")
    flow["mirrors"] = _mirror(("bullish", "bearish"), same=("neutral",))
    bodies = {
        "starter:trend": _trend(),
        "starter:long-term-trend": g["starter:long-term-trend"],
        "starter:stretch": stretch,
        "starter:flow": flow,
        "starter:breakout": _structure_break(),
        "starter:recent-rsi": _rsi_divergence(),
        "starter:wavetrend": _wavetrend(),
        **{k: g[k] for k in ("starter:pullback-rsi2", "starter:volatility", "starter:highs-lows",
                             "starter:relative-strength", "starter:earnings-risk", "starter:event-risk",
                             "starter:crypto-flush", "starter:session-vwap", "starter:opening-range",
                             "starter:gap-prior-day", "starter:trending-ranging")},
    }
    return {k: (b["name"], b) for k, b in bodies.items()}


# Retired 19 Dec 2026 (merged into the Groups above): archived, copyable, marked untested
RETIRED_GROUPS = ("starter:trend-weekly", "starter:trend-4h", "starter:trend-1h",
                  "starter:recent-breaks-4h-bullish", "starter:recent-breaks-4h-bearish",
                  "starter:recent-rsi-1h-bullish", "starter:recent-rsi-1h-bearish",
                  "starter:wavetrend-bullish", "starter:wavetrend-bearish")
HELD_BACK_GROUPS = {"starter:recent-rsi": "Being checked on real prices",
                    "starter:wavetrend": "Being checked on real prices"}


# ----------------------------------------------------------------------------------------------- Sets

def _g(key: str, alias: str, follow: bool = False, **extra) -> dict:
    body = groups()[alias][1]
    out = {"key": key, "snapshot": body,
           "provenance": {"source_config": alias, "note": "a provided Group", "content_sha256": sg.content_sha256(body)}}
    if follow:
        out["chart"] = "set"
    out.update(extra)
    return out


def _item(key: str, label: str, signal: str, tf: str = "1D", version: int = 1, **params) -> dict:
    return {"key": key, "label": label, "role": "condition",
            "ref": {"id": signal, "version": version, "timeframe": tf, "params": params}}


def _out(gkey, *ids):
    return {"group": gkey, "outcome": {"eq": ids[0]} if len(ids) == 1 else {"in": list(ids)}}


def _set(job: str, name: str, question: str, purpose: str, groups_, rule, *, standalone=(), charts=("1D", ["1D"]),
         direction="mirror", short=None, display=None) -> dict:
    doc = {"schema": SET, "lineage_version": 3, "score": None, "market_context": [], "name": name,
           "question": question, "purpose": purpose, "job": job, "groups": list(groups_),
           "standalone": list(standalone), "charts": {"default": charts[0], "allowed": charts[1]},
           "direction": {"mode": direction} if short is None else {"mode": "explicit", "short": short},
           "decision": {"version": 1, "rule": rule}}
    if display:
        doc["display"] = display          # how a Radar cell shows direction Both (trader, v2.1)
    return doc


# The name a directional Set shows when it runs short (pairs as in the trader's draft v2, 18 Dec 2026)
SHORT_NAMES = {'pv:M1': 'Market below its 10-month average',
               'pv:B1': 'Long-term downtrend',
               'pv:B2': 'Trend down',
               'pv:B5': 'Underperforming its market',
               'pv:B6': 'Near its 52-week low',
               'pv:C1': 'Brief bounce in a downtrend',
               'pv:C2': 'Fresh breakdown',
               'pv:C3': 'Breakdown after a squeeze',
               'pv:C4': 'Structure turn',
               'pv:D1': 'Opening range breakdown, in play',
               'pv:D2': 'VWAP lost',
               'pv:D3': 'Crypto squeeze, failed',
               'pv:E4': 'Futures crowd not short',
               'pv:F1': 'Interest rates favour it',
               'pv:F2': 'Speculators not crowded short',
               'pv:F3': 'Oil supply looser than normal'}


def sets() -> dict[str, dict]:
    """key -> stored Set. Keys are new (pv:<id>); names are the approved ones."""
    out = _sets()
    for k, name in SHORT_NAMES.items():
        out[k]["short_name"] = name
    return out


def _sets() -> dict[str, dict]:
    w52 = _item("w52", "52-week channel", "breakout.channel", length="52w")
    return {
        "pv:M1": _set("market", "Market above its 10-month average",
                      "Is the market in an uptrend: the S&P 500 for shares, Bitcoin for crypto?",
                      "The market's own Long-term trend, read on its benchmark at the month-end.",
                      [_g("mkt", "starter:long-term-trend", subject={"benchmark": True})],
                      _out("mkt", "uptrend", "recovering")),
        "pv:B1": _set("trend", "Long-term uptrend", "Is it up over 12 months and above its 10-month average?",
                      "Long-term trend is Uptrend.", [_g("ltt", "starter:long-term-trend")], _out("ltt", "uptrend")),
        "pv:B2": _set("trend", "Trend up", "Is the trend up on this chart?", "Trend is Bullish on the chosen chart.",
                      [_g("trend", "starter:trend", follow=True)], _out("trend", "bullish"), charts=("1D", TF_ALL)),
        "pv:B5": _set("trend", "Outperforming its market",
                      "Is it beating the S&P 500 (shares) or Bitcoin (coins)?", "Relative strength is Stronger.",
                      [_g("rs", "starter:relative-strength")], _out("rs", "stronger")),
        "pv:B6": _set("trend", "Near its 52-week high", "Is it within 3 daily moves of its 52-week high, or past it?",
                      "Reads the number, not a label: within 3 daily moves (ATR) of the 52-week high. In a narrow "
                      "52-week range it can be near both ends; the scan then shows Tight range.",
                      [], {"member": "w52", "field": "to_high_atr", "lte": 3.0}, standalone=[w52],
                      short={"member": "w52", "field": "to_low_atr", "gte": -3.0},
                      display={"both_yes": "tight_range"}),
        "pv:C1": _set("timing", "Short dip in an uptrend", "Has it dropped hard for a day or two while above its "
                      "200-day average?", "Short-term pullback is Short dip in uptrend.",
                      [_g("pb", "starter:pullback-rsi2")], _out("pb", "dip_up")),
        "pv:C2": _set("timing", "Fresh breakout", "Has it just closed at a new 55-day, 52-week or all-time high?",
                      "New highs and lows is a new high since listing, a new 52-week high or a new 55-day high.",
                      [_g("hl", "starter:highs-lows")], _out("hl", "listing_high", "new_52w_high", "new_55d_high")),
        "pv:C3": _set("timing", "Breakout after a squeeze", "Did a quiet spell come first, then the breakout?",
                      "Volatility state was Squeeze, then within 10 daily closes a fresh high (Fresh breakout's rule).",
                      [_g("vol", "starter:volatility"), _g("hl", "starter:highs-lows")],
                      {"sequence": {"first": _out("vol", "squeeze"),
                                    "then": _out("hl", "listing_high", "new_52w_high", "new_55d_high"), "within": 10}}),
        "pv:C4": _set("timing", "Structure turn", "Has the chart just turned: its first break against the trend?",
                      "Recent structure break is Turned up.", [_g("brk", "starter:breakout", follow=True)],
                      _out("brk", "turned_up"), charts=("4h", ["4h", "1D"])),
        "pv:D1": _set("timing", "Opening range breakout, in play",
                      "Has price closed outside the first 30 minutes' range today, on unusual volume?",
                      "Opening range breakout is Broke up, and today's volume so far is at least 1.5 times usual.",
                      [_g("orb", "starter:opening-range")],
                      {"all": [_out("orb", "up"), {"member": "rvol", "gte": 1.5}]},
                      standalone=[_item("rvol", "Relative volume (so far today)", "volume.relative", "15m")],
                      charts=("15m", ["15m"]),
                      short={"all": [_out("orb", "down"), {"member": "rvol", "gte": 1.5}]}),
        "pv:D2": _set("timing", "VWAP reclaim", "Has price just crossed back above today's VWAP?",
                      "Session VWAP position is Reclaimed VWAP.", [_g("vwap", "starter:session-vwap")],
                      _out("vwap", "reclaimed"), charts=("15m", ["15m"])),
        "pv:D3": _set("timing", "Crypto flush, held",
                      "Were leveraged traders just forced out, and has price won the level back?",
                      "Crypto flush is Longs flushed, held.", [_g("fl", "starter:crypto-flush")],
                      _out("fl", "longs_held"), charts=("1h", ["1h"])),
        "pv:E1": _set("caution", "No earnings due", "Is it clear of an earnings report in the next 10 days?",
                      "Earnings risk is not Earnings due.", [_g("er", "starter:earnings-risk")],
                      {"not": {"any": [_out("er", "due")]}}, direction="none"),
        "pv:E2": _set("caution", "No market event today", "Is today free of CPI, the jobs report and rate decisions?",
                      "Event risk is not Event today.", [_g("ev", "starter:event-risk")],
                      {"not": {"any": [_out("ev", "today")]}}, direction="none"),
        "pv:E3": _set("caution", "Volatility not in its top fifth", "Is volatility below its own top fifth?",
                      "Volatility state is not Expanded.", [_g("vol", "starter:volatility")],
                      {"not": {"any": [_out("vol", "expanded")]}}, direction="none"),
        "pv:E4": _set("caution", "Futures crowd not long", "Are futures traders not already crowded on this side?",
                      "Funding isn't crowded long (for long trades) or crowded short (for short trades).", [],
                      {"not": {"any": [{"member": "fund", "field": "reading", "eq": "crowded longs"}]}},
                      standalone=[_item("fund", "Funding rate", "positioning.funding")],
                      short={"not": {"any": [{"member": "fund", "field": "reading", "eq": "crowded shorts"}]}},
                      display={"filter": True}),
        "pv:F1": _set("driver", "Interest rates favour it", "Does holding the pair earn the interest gap (carry)?",
                      "The rate gap is at least +1 point (long) or at most −1 point (short).", [],
                      {"member": "gap", "field": "gap", "gte": 1.0},
                      standalone=[_item("gap", "Rate gap", "drivers.rate_gap")],
                      short={"member": "gap", "field": "gap", "lte": -1.0}),
        "pv:F2": _set("driver", "Speculators not crowded long",
                      "Are big speculators below the top fifth of their 3-year range?",
                      "Positioning score at most +59 (long trades) or at least −59 (short trades).", [],
                      {"member": "pos", "field": "score", "lte": 59.0},
                      standalone=[_item("pos", "Speculator positioning", "drivers.positioning")],
                      short={"member": "pos", "field": "score", "gte": -59.0},
                      display={"filter": True}),
        "pv:F3": _set("driver", "Oil supply tighter than normal",
                      "Are US oil stocks below their normal level for this week of the year?",
                      "Stocks score at least +20 (long) or at most −20 (short).", [],
                      {"member": "stocks", "field": "score", "gte": 20.0},
                      standalone=[_item("stocks", "Stocks against normal", "drivers.stocks")],
                      short={"member": "stocks", "field": "score", "lte": -20.0}),
    }


JOBS = {"market": "Market filter", "trend": "Trend filter", "timing": "Timing", "caution": "Caution",
        "driver": "Driver"}
HELD_BACK_SETS = {"pv:E4": "Waits for a certified funding history", "pv:F1": "No forex history yet",
                  "pv:F2": "No futures history yet", "pv:F3": "No futures history yet"}
FORWARD_ONLY_SETS = {"pv:D1", "pv:D2", "pv:D3"}

# name, style, market, [(Set key, chart)], note
FUNNELS = [
    ("Crypto trend follower", "Position", "crypto", [("pv:M1", "1D"), ("pv:B1", "1D"), ("pv:B5", "1D")], ""),
    ("Crypto breakout", "Swing", "crypto", [("pv:M1", "1D"), ("pv:C2", "1D"), ("pv:E3", "1D")], ""),
    ("Crypto pullback", "Swing", "crypto", [("pv:M1", "1D"), ("pv:B2", "4h"), ("pv:C1", "1D"), ("pv:C4", "4h")], ""),
    ("Crypto day", "Day", "crypto", [("pv:M1", "1D"), ("pv:B2", "1h"), ("pv:D2", "15m")], "Forward only"),
    ("Crypto flush", "Day", "crypto", [("pv:M1", "1D"), ("pv:D3", "1h")], "Forward only"),
    ("Shares market leaders", "Position", "equity", [("pv:M1", "1D"), ("pv:B5", "1D"), ("pv:E1", "1D")], ""),
    ("Shares pullback", "Swing", "equity", [("pv:M1", "1D"), ("pv:C1", "1D"), ("pv:E1", "1D")], ""),
    ("Shares 52-week high", "Position", "equity", [("pv:M1", "1D"), ("pv:B6", "1D"), ("pv:E1", "1D")], ""),
    ("Shares day", "Day", "equity", [("pv:M1", "1D"), ("pv:B2", "1h"), ("pv:D1", "15m"), ("pv:E2", "1D")],
     "Forward only"),
    ("Forex trend", "Position", "forex", [("pv:B1", "1D"), ("pv:F1", "1D"), ("pv:E3", "1D")],
     "Held back: no forex history yet"),
    ("Commodities trend", "Position", "commodity", [("pv:B1", "1D"), ("pv:C2", "1D"), ("pv:F2", "1D")],
     "Held back: no futures history yet"),
]


# What each Set claims and the status of each combination (approved proposal page, 19 Dec 2026). A status changes
# only when a test reports; "Untested" until then.
CARDS = {
 "pv:M1": {
  "style": "Swing, Position",
  "claim": "Long: holding the market only while Yes cuts its worst fall, for at most 2 points a year less return. Short, its own claim: shorting only while Yes beats cash after costs and overnight fees. Card note: part of the confirmation years has already been looked at, so a pass here is weaker evidence.",
  "combos": [
   [
    "1D ▲ crypto",
    "Untested"
   ],
   [
    "1D ▼ crypto",
    "Untested"
   ],
   [
    "1D ▲ shares",
    "Untested"
   ],
   [
    "1D ▼ shares",
    "Untested"
   ]
  ]
 },
 "pv:B1": {
  "style": "Position",
  "claim": "Better return (measured in its usual daily moves) over the next 20 trading days (28 days for crypto) than when No, and than random Yes days.",
  "combos": [
   [
    "1D ▲ crypto",
    "Untested"
   ],
   [
    "1D ▼ crypto",
    "Untested"
   ],
   [
    "1D ▲ shares",
    "Untested"
   ],
   [
    "1D ▼ shares",
    "Untested"
   ],
   [
    "forex",
    "Not enough data"
   ],
   [
    "commodities",
    "Not enough data"
   ]
  ]
 },
 "pv:B2": {
  "style": "Swing, Day",
  "claim": "Daily: beats Long-term uptrend alone over 10 days (14 for crypto). 4-hour and 1-hour: return in the trend's direction over 10 candles beats random Yes. The 1-hour claim is judged after eToro's costs too.",
  "combos": [
   [
    "1D ▲▼ crypto, shares",
    "Untested"
   ],
   [
    "4h ▲▼ crypto",
    "Untested"
   ],
   [
    "1h ▲▼ crypto",
    "Untested · later batch"
   ],
   [
    "1h shares",
    "Forward only"
   ],
   [
    "commodities, forex",
    "Not enough data"
   ]
  ]
 },
 "pv:B5": {
  "style": "Position",
  "claim": "Beats its benchmark by more than the assets saying No, over 60 trading days (84 for crypto).",
  "combos": [
   [
    "1D ▲ ▼ crypto",
    "Untested"
   ],
   [
    "1D ▲ ▼ shares",
    "Untested"
   ]
  ]
 },
 "pv:B6": {
  "style": "Position",
  "claim": "Beats the rest of the pool over 60 trading days (84 for crypto). Based on the George-Hwang 52-week-high study, measured in daily moves. In a narrow 52-week range (under 6 daily moves) a scan shows “Tight range”, not an arrow.",
  "combos": [
   [
    "1D ▲ ▼ crypto",
    "Untested"
   ],
   [
    "1D ▲ ▼ shares",
    "Untested"
   ],
   [
    "commodities, forex",
    "Not enough data"
   ]
  ]
 },
 "pv:C1": {
  "style": "Swing (2–5 days)",
  "claim": "Beats random entries on the same side of the 200-day over 5 trading days (7 for crypto). Second try of this idea.",
  "combos": [
   [
    "1D ▲ ▼ crypto",
    "Untested"
   ],
   [
    "1D ▲ ▼ shares",
    "Untested"
   ],
   [
    "commodities, forex",
    "Not enough data"
   ]
  ]
 },
 "pv:C2": {
  "style": "Swing, Position",
  "claim": "Return in the break's direction (measured in its usual daily moves) over 20 trading days (28 for crypto) beats random Yes days. Expect under half to win: the claim is the size of the wins. Second try.",
  "combos": [
   [
    "1D ▲ ▼ crypto",
    "Untested"
   ],
   [
    "1D ▲ ▼ shares",
    "Untested"
   ],
   [
    "commodities, forex",
    "Not enough data"
   ]
  ]
 },
 "pv:C3": {
  "style": "Swing",
  "claim": "Beats Fresh breakouts with no squeeze first, over 10 trading days (14 for crypto). Retired if it doesn't.",
  "combos": [
   [
    "1D ▲ ▼ crypto",
    "Untested"
   ],
   [
    "1D ▲ ▼ shares",
    "Untested"
   ],
   [
    "commodities, forex",
    "Not enough data"
   ]
  ]
 },
 "pv:C4": {
  "style": "Swing trigger",
  "claim": "Inside a dip or breakout, entering on the turn beats entering at the next daily open (skipped trades counted).",
  "combos": [
   [
    "4h ▲ ▼ crypto",
    "Untested"
   ],
   [
    "1D ▲ ▼ crypto, shares",
    "Untested · later batch"
   ],
   [
    "commodities, forex",
    "Not enough data"
   ]
  ]
 },
 "pv:D1": {
  "style": "Day",
  "claim": "Return to the session close beats random entries at the same time of day.",
  "combos": [
   [
    "15m ▲ ▼ shares",
    "Forward only"
   ]
  ]
 },
 "pv:D2": {
  "style": "Day",
  "claim": "As D1 (crypto: over the next 8 hours).",
  "combos": [
   [
    "15m ▲ ▼",
    "Forward only"
   ]
  ]
 },
 "pv:D3": {
  "style": "Day",
  "claim": "Return over the next 8 hours per flush, skipped ones counted.",
  "combos": [
   [
    "1h ▲ ▼ crypto",
    "Forward only"
   ]
  ]
 },
 "pv:E1": {
  "style": "Swing, Position",
  "claim": "Dips and breakouts outside earnings have a smaller worst 5% of 10-day returns, per direction. Past earnings dates are estimates.",
  "combos": [
   [
    "1D, for ▲ trades",
    "Untested"
   ],
   [
    "1D, for ▼ trades",
    "Untested"
   ]
  ]
 },
 "pv:E2": {
  "style": "Day",
  "claim": "No claim: used to check the event dates are right (event days must show wider ranges).",
  "combos": [
   [
    "1D",
    "Untested as a trade filter"
   ]
  ]
 },
 "pv:E3": {
  "style": "Swing, Position",
  "claim": "Breakouts inside E3 beat breakouts on Expanded days, per direction.",
  "combos": [
   [
    "1D, for ▲ ▼ trades · crypto, shares",
    "Untested"
   ]
  ]
 },
 "pv:E4": {
  "style": "Swing, Day",
  "claim": "Smaller worst fall over 7 days than when crowded. Waits for a certified funding history.",
  "combos": [
   [
    "1D, for ▲ trades",
    "Held back"
   ],
   [
    "1D, for ▼ trades",
    "Held back"
   ]
  ]
 },
 "pv:F1": {
  "style": "Position",
  "claim": "Inside a Long-term uptrend, better 60-day return when the carry agrees, on price alone and with interest. eToro doesn't pay carry.",
  "combos": [
   [
    "1D ▲ ▼",
    "Held back"
   ]
  ]
 },
 "pv:F2": {
  "style": "Position",
  "claim": "As F1, per direction.",
  "combos": [
   [
    "1D, for ▲ trades",
    "Held back"
   ],
   [
    "1D, for ▼ trades",
    "Held back"
   ]
  ]
 },
 "pv:F3": {
  "style": "Position",
  "claim": "As F1.",
  "combos": [
   [
    "1D ▲ ▼",
    "Held back"
   ]
  ]
 }
}
