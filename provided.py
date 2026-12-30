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
    """Merged: the two 1-hour Groups, labels carrying their direction, "Both ways" first. ta.divergence v2 passed
    every check on real daily, 4-hour and 1-hour prices (19 Dec 2026, quant GO), so all three charts are offered."""
    m = "ev"
    w = 3
    hit = lambda t: gl.ev(m, type_in=t, within_candles=w)
    doc = gl.body(
        "Recent RSI divergence", "Was there an RSI divergence in the last 3 candles, and which way?",
        [{"key": m, "label": "Divergence (RSI)", "role": "condition",
          "ref": {"id": "ta.divergence", "version": 2, "timeframe": "1h", "params": {"oscillator": "rsi"}}}],
        gl.outcomes([("both", "Both ways", gl.ALL(hit(["regular_bullish", "hidden_bullish"]),
                                                    hit(["regular_bearish", "hidden_bearish"]))),
                     ("regular_bullish", "Regular bullish", hit(["regular_bullish"])),
                     ("hidden_bullish", "Hidden bullish", hit(["hidden_bullish"])),
                     ("regular_bearish", "Regular bearish", hit(["regular_bearish"])),
                     ("hidden_bearish", "Hidden bearish", hit(["hidden_bearish"]))], "none", "None"),
        "Regular: a possible turn. Hidden: the trend going on.")
    doc["charts"] = {"default": "1h", "allowed": ["1h", "4h", "1D"]}      # 1D back: v2 fixed the dating (quant GO)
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
# 19 Dec 2026: divergence v2 passed every check on real prices (daily, 4-hour, 1-hour; quant GO), so none is held back
HELD_BACK_GROUPS: dict = {}


# ---------------------------------------------------------------------------- the six questions about a trade (George)
# docs/design/whole_trade.md B, agreed 29 Dec 2026; as Groups since 30 Dec 2026 (Angus: always the standard architecture).
# Each signal has a line for a rising and one for a falling price; the label needs a number of them to agree. An Unknown
# signal counts as neither and never lowers the number needed ("sure"). The labels are about the price (Up, Down), so one Group
# serves a long and a short; Stage names the side it reads. They answer; how the answers make a score is trade_case.py.

def _yes(*lines):                                   # one signal's line, met for certain
    return {"sure": gl.ALL(*lines) if len(lines) > 1 else lines[0]}


def _known(up, down):                               # the signal could be judged at all
    return {"any": [up, {"sure": {"not": up["sure"]}}] if up else [down, {"sure": {"not": down["sure"]}}]}


def _at_least(n: int, lines: list) -> dict:
    lines = [x for x in lines if x]
    return {"count_at_least": n, "of": lines} if len(lines) > 1 else lines[0]


def _question(name: str, question: str, votes: list, need: int, known: int | None = None, charts: str = "1D", purpose: str = "") -> dict:
    """votes: [(key, name, signal, params, chart or None for the Group's, up line, down line)]"""
    members = [_item(k, label, sid, tf or charts, _LATEST.get(sid, 1), **params) for k, label, sid, params, tf, _u, _d in votes]
    ups, downs = [v[5] for v in votes], [v[6] for v in votes]
    up, down = _at_least(need, ups), _at_least(need, downs)
    enough = _at_least(known or need, [_known(u, d) for u, d in zip(ups, downs)])
    rules = [("too_few", "Too few known", {"not": enough})] if known else []
    rules += [("both", "Both ways", gl.ALL(up, down))] if 2 * need <= len(votes) else []
    rules += [("up", "Up", up), ("down", "Down", down), ("mixed", "Mixed", enough)]
    return gl.body(name, question, members, gl.outcomes(rules, "not_enough", "Not enough known"), purpose)


_LATEST = gl.LATEST
_f = gl.f


def _std(key):
    return _yes(_f(key, "standard_score", gte=0.3)), _yes(_f(key, "standard_score", lte=-0.3))


def _score(key, x, up=True, down=True):
    return _yes(_f(key, "score", gte=x)) if up else None, _yes(_f(key, "score", lte=-x)) if down else None


def _trend_question(chart: str) -> dict:
    n = 43 if chart == "1W" else 200
    is_ = lambda k, field, v: _yes(_f(k, field, eq=v))                        # noqa: E731
    return _question(f"Trend question ({'weekly' if chart == '1W' else 'daily'})", "Which way has it gone for months?", [
        ("sma", "200-day average", "ma.line", {"kind": "SMA", "length": n}, None, _yes(_f("sma", "position", eq="above"), _f("sma", "slope", eq="up")),
         _yes(_f("sma", "position", eq="below"), _f("sma", "slope", eq="down"))),
        ("mas", "50 and 200 averages", "ma.position", {}, None, *_std("mas")),
        ("pair", "20 and 50 averages", "ma.pair", {}, None, is_("pair", "order", "fast_above"), is_("pair", "order", "fast_below")),
        ("cloud", "Ichimoku cloud", "ichimoku.position", {}, None, is_("cloud", "cloud", "above"), is_("cloud", "cloud", "below")),
        ("dir", "Trend direction", "trend.direction", {}, None, is_("dir", None, "up"), is_("dir", None, "down")),
        ("mtf", "Several charts agree", "mtf.alignment", {"set": "all"}, "1D", _yes(_f("mtf", "trend_counts.up", gte=3)), _yes(_f("mtf", "trend_counts.down", gte=3)))],
        4, charts=chart, purpose="Six long views of the price; the label needs four of them.")


def _stage_question(side: str) -> dict:
    is_ = lambda k, field, v: _yes(_f(k, field, eq=v))                        # noqa: E731
    pairs = [("macd", "MACD", "macd.level", _yes(_f("macd", "histogram", gte=1e-12), _f("macd", "histogram_rising", eq=True)),
              _yes(_f("macd", "histogram", lte=-1e-12), _f("macd", "histogram_rising", eq=False))),
             ("mom", "Momentum direction", "momentum.direction", is_("mom", None, "up"), is_("mom", None, "down")),
             ("wave", "WaveTrend", "osc.wavetrend", is_("wave", "direction", "rising"), is_("wave", "direction", "falling")),
             ("sonar", "Sonar markers", "sonar.markers", is_("sonar", "band_order", "rising"), is_("sonar", "band_order", "falling")),
             ("swings", "Market structure", "structure.swings", is_("swings", "structure", "up"), is_("swings", "structure", "down"))]
    ups, downs = [p[3] for p in pairs], [p[4] for p in pairs]
    long = side == "long"
    with_, against = (ups, downs) if long else (downs, ups)
    far = [_f("rsi", "rsi", gte=70), _f("bands", "position", gte=1)] if long else [_f("rsi", "rsi", lte=30), _f("bands", "position", lte=0)]
    crossed = _yes(_f("macd", "cross_up_ago" if long else "cross_down_ago", lte=5))
    members = [_item(k, label, sid, "1D", _LATEST.get(sid, 1)) for k, label, sid, _u, _d in pairs]
    members += [_item("rsi", "RSI", "rsi.level", "1D", _LATEST.get("rsi.level", 1)), _item("bands", "Bollinger Bands", "bollinger.position", "1D", _LATEST.get("bollinger.position", 1))]
    doc = gl.body(f"Stage question ({'buying' if long else 'shorting'})", "How far along is the current move?", members, gl.outcomes([
        ("failing", "Failing", _at_least(3, against)), ("stretched", "Stretched", _yes(*far)), ("starting", "Starting", gl.ALL(_at_least(3, with_), crossed)),
        ("under_way", "Under way", _at_least(3, with_)), ("pausing", "Pausing", _at_least(3, [_known(u, d) for u, d in zip(ups, downs)]))],
        "not_enough", "Not enough known"), "Five readings of momentum, and whether the price has run a long way fast.")
    doc["charts"] = {"default": "1D", "allowed": ["1D", "1W"]}
    return doc


def _shape_question(within: int) -> dict:
    bull, bear = ("inverse_head_shoulders", "double_bottom"), ("head_shoulders", "double_top")
    seen = lambda k: _yes(_f("shape", f"{k}_stage", eq="confirmed"), _f("shape", f"{k}_ago", lte=within))     # noqa: E731
    up, down = gl.ANY(*map(seen, bull)), gl.ANY(*map(seen, bear))
    chart = "1W" if within < 10 else "1D"
    return gl.body(f"Chart shape confirmed ({'weekly' if chart == '1W' else 'daily'})", "Was a chart shape confirmed lately, and which way does it point?",
                   [_item("shape", "Chart shapes", "shape.classic", chart, _LATEST.get("shape.classic", 1))],
                   gl.outcomes([("both", "Both ways", gl.ALL(up, down)), ("up", "Up", up), ("down", "Down", down)], "none", "None"),
                   f"Double tops and bottoms, head and shoulders and its inverse, confirmed in the last {within} candles or so.")


def case_groups() -> dict[str, dict]:
    """alias → plain or chart-settled Group: every question George asks (trade_case.py picks which apply)."""
    is_ = lambda k, field, v: _yes(_f(k, field, eq=v))                        # noqa: E731
    not_showing = lambda k, field: {"not": _f(k, field, eq="showing")}        # noqa: E731
    money = _question("Money question", "Is money coming in now?", [
        ("candles", "Candle pressure", "flow.money", {}, None, is_("candles", "direction", "up"), is_("candles", "direction", "down")),
        ("cmf", "Chaikin Money Flow", "volume.cmf", {}, None, _yes(_f("cmf", None, gte=0.05)), _yes(_f("cmf", None, lte=-0.05))),
        ("mfi", "Money Flow Index", "volume.mfi", {}, None, _yes(_f("mfi", "mfi", gte=55)), _yes(_f("mfi", "mfi", lte=45))),
        ("obv", "On-balance volume", "obv.balance", {}, None, *_std("obv")),
        ("heavy", "Volume-backed candle", "volume.heavy_candle", {}, None, *_std("heavy"))], 3, purpose="Five readings of buying and selling; the label needs three.")
    money["charts"] = {"default": "1D", "allowed": ["1D", "1W"]}
    # Everyone already long is a reason against a long: "Up" means the crowd is short
    crowd = _question("Crowd question (coins)", "Is everyone already in?", [
        ("crowding", "Crowding", "insights.crowding", {}, None, _yes(_f("crowding", "score", lte=-50)), _yes(_f("crowding", "score", gte=50))),
        ("accounts", "Long/short accounts", "positioning.long_short", {}, None, is_("accounts", "reading", "more shorts than usual"), is_("accounts", "reading", "more longs than usual"))],
        2, purpose="Up: the crowd is short. Down: the crowd is long. The funding rate joins when its history has passed its checks.")
    futures = _question("Crowd question (futures)", "Is everyone already in?", [
        ("bets", "Speculator positioning", "drivers.positioning", {}, None, _yes(_f("bets", "score", lte=-60)), _yes(_f("bets", "score", gte=60)))], 1,
        purpose="Up: big speculators are short. Down: they are long.")
    # "Selling on good news" and "bad news already priced in" win over the news itself: they only show after it lands
    news_up = _yes(gl.ANY(_f("news", "bad_news_priced_in", eq="showing"), gl.ALL(_f("news", "news_side", eq="good"), not_showing("news", "sell_the_news"))))
    news_down = _yes(gl.ANY(_f("news", "sell_the_news", eq="showing"), gl.ALL(_f("news", "news_side", eq="bad"), not_showing("news", "bad_news_priced_in"))))
    mood_up, mood_down = _yes(_f("mood", "thin_news", eq=False), _f("mood", "score", gte=30)), _yes(_f("mood", "thin_news", eq=False), _f("mood", "score", lte=-30))
    something = gl.ANY(_yes({"member": "news", "field": "news_side", "in": ["good", "bad", "mixed"]}), _yes(_f("news", "sell_the_news", eq="showing")), _yes(_f("news", "bad_news_priced_in", eq="showing")),
                       _yes(_f("mood", "thin_news", eq=False)))
    news = gl.body("News question", "Is there news behind it?", [
        _item("news", "News on the asset", "news.asset", "1h", _LATEST.get("news.asset", 1), hours=48), _item("mood", "Headline sentiment", "sentiment.asset", "1D", _LATEST.get("sentiment.asset", 1))],
        gl.outcomes([("both", "Both ways", gl.ALL(gl.ANY(news_up, mood_up), gl.ANY(news_down, mood_down))), ("up", "Up", gl.ANY(news_up, mood_up)), ("down", "Down", gl.ANY(news_down, mood_down)),
                     ("mixed", "Mixed", something)], "not_enough", "Nothing recent"), "Good or bad, and none pointing the other way.")
    company = [("analysts", "Analyst momentum", "insights.analyst_momentum", {}, None, *_score("analysts", 20)), ("drift", "Earnings drift", "insights.earnings_drift", {}, None, *_score("drift", 20)),
               ("target", "Room to target", "insights.target_room", {}, None, *_score("target", 30)), ("insiders", "Insider buying", "insights.insider_buying", {}, None, *_score("insiders", 30, down=False))]
    squeeze = ("shorts", "Short interest", "insights.squeeze", {}, None, None, _yes(_f("shorts", "score", gte=50)))
    other = lambda k, label, sid: _question(f"Facts question ({label.lower()})", "Is there a reason outside the chart?", [(k, label, sid, {}, None, *_score(k, 20))], 1)   # noqa: E731
    one = lambda name, q, k, label, sid, field, up, down: _question(name, q, [(k, label, sid, {}, None, is_(k, field, up), is_(k, field, down))], 1)       # noqa: E731
    market = one("Market question", "Is its market helping?", "market", "Its market's trend", "trend.direction", None, "up", "down")
    market["charts"] = {"default": "1D", "allowed": ["1D", "1W"]}
    out = {"trend_1D": _trend_question("1D"), "trend_1W": _trend_question("1W"), "stage_long": _stage_question("long"), "stage_short": _stage_question("short"),
           "shape_1D": _shape_question(10), "shape_1W": _shape_question(4), "money": money, "crowd_coins": crowd, "crowd_futures": futures, "news": news,
           "facts_long": _question("Facts question (company, buying)", "Is there a reason outside the chart?", [*company, squeeze], 2, 3),
           "facts_short": _question("Facts question (company, shorting)", "Is there a reason outside the chart?", company, 2, 3),
           "facts_oil": other("stocks", "Stocks against normal", "drivers.stocks"), "facts_forex": other("rates", "Rate gap trend", "drivers.rate_gap"),
           "market": market, "tide": one("Tide question", "Is money flowing in or out of risk?", "tide", "Tide", "tides.tide", "wind", "tailwind", "headwind")}
    return {f"case:{k}": v for k, v in out.items()}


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
         direction="mirror", short=None, display=None, holds=None) -> dict:
    doc = {"schema": SET, "lineage_version": 3, "score": None, "market_context": [], "name": name,
           "question": question, "purpose": purpose, "job": job, "groups": list(groups_),
           "standalone": list(standalone), "charts": {"default": charts[0], "allowed": charts[1]},
           "direction": {"mode": direction} if short is None else {"mode": "explicit", "short": short},
           "decision": {"version": 1, "rule": rule}}
    if holds:
        doc["holds"] = {"closes": holds}  # in a funnel, a Yes lasts its episode: until this many No closes in a row
    if display:
        doc["display"] = display          # how a Radar cell shows direction Both (trader, v2.1)
    return doc


# The name a directional Set shows when it runs short (pairs as in the trader's draft v2, 18 Dec 2026)
SHORT_NAMES = {'pv:M1': 'Market below its 10-month average (month-end)',
               'pv:B1': 'Long-term downtrend',
               'pv:B2': 'Trend down',
               'pv:B5': 'Underperforming its market',
               'pv:B6': 'Near its 52-week low',
               'pv:C1': 'Brief bounce in a downtrend',
               'pv:C2': 'Fresh breakdown',
               'pv:C3': 'Breakdown after a squeeze',
               'pv:C4': 'Structure turned down',
               'pv:D1': 'Opening range breakdown, in play',
               'pv:D2': 'VWAP lost',
               'pv:D3': 'Crypto squeeze, faded',
               'pv:E4': 'Crypto futures not crowded short',
               'pv:F1': 'Interest rates favour the trade',
               'pv:F2': 'Speculators not crowded short',
               'pv:F3': 'Supply looser than normal'}


def sets() -> dict[str, dict]:
    """key -> stored Set. Keys are new (pv:<id>); names are the approved ones."""
    out = _sets()
    for k, name in SHORT_NAMES.items():
        out[k]["short_name"] = name
    return out


def _sets() -> dict[str, dict]:
    w52 = _item("w52", "52-week channel", "breakout.channel", length="52w")
    return {
        "pv:M1": _set("market", "Market above its 10-month average (month-end)",
                      "At the last month-end, was the market above its 10-month average? (The S&P 500 for shares, "
                      "Bitcoin for crypto.)",
                      "The market's own Long-term trend, read on its benchmark at the month-end.",
                      [_g("mkt", "starter:long-term-trend", subject={"benchmark": True})],
                      _out("mkt", "uptrend", "recovering")),
        "pv:B1": _set("trend", "Long-term uptrend", "Is it up over 12 months and above its 10-month average?",
                      "Long-term trend is Uptrend.", [_g("ltt", "starter:long-term-trend")], _out("ltt", "uptrend")),
        "pv:B2": _set("trend", "Trend up", "Is the trend up on this chart?", "Trend is Bullish on the chosen chart.",
                      [_g("trend", "starter:trend", follow=True)], _out("trend", "bullish"), charts=("1D", TF_ALL)),
        "pv:B5": _set("trend", "Outperforming its market",
                      "Is it beating its market (the S&P 500 for shares, Bitcoin for crypto) over 6 months and the long run?", "Relative strength is Stronger.",
                      [_g("rs", "starter:relative-strength")], _out("rs", "stronger")),
        "pv:B6": _set("trend", "Near its 52-week high", "Is it within 3 daily moves of its 52-week high, or past it?",
                      "Reads the number, not a label: within 3 daily moves (ATR) of the 52-week high. In a narrow "
                      "52-week range it can be near both ends; the scan then shows Tight range.",
                      [], {"member": "w52", "field": "to_high_atr", "lte": 3.0}, standalone=[w52],
                      short={"member": "w52", "field": "to_low_atr", "gte": -3.0},
                      display={"both_yes": "tight_range"}),
        "pv:C1": _set("timing", "Brief dip in an uptrend", "Has it dropped hard for a day or two while above its "
                      "200-day average?", "Short-term pullback is Dip in an uptrend.",
                      [_g("pb", "starter:pullback-rsi2")], _out("pb", "dip_up"), holds=5),
        "pv:C2": _set("timing", "Fresh breakout", "Has it just closed at a new 55-day, 52-week or all-time high?",
                      "New highs and lows is a new high since listing, a new 52-week high or a new 55-day high.",
                      [_g("hl", "starter:highs-lows")], _out("hl", "listing_high", "new_52w_high", "new_55d_high")),
        "pv:C3": _set("timing", "Breakout after a squeeze", "Did a quiet spell come first, then the breakout?",
                      "Volatility state was Squeeze, then within 10 daily closes a fresh high (Fresh breakout's rule).",
                      [_g("vol", "starter:volatility"), _g("hl", "starter:highs-lows")],
                      {"sequence": {"first": _out("vol", "squeeze"),
                                    "then": _out("hl", "listing_high", "new_52w_high", "new_55d_high"), "within": 10}}),
        "pv:C4": _set("timing", "Structure turned up", "Has the chart just turned: its first break against the trend?",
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
        "pv:D2": _set("timing", "VWAP reclaimed", "Has price just crossed back above today's VWAP?",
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
        "pv:E4": _set("caution", "Crypto futures not crowded long",
                      "Are crypto futures traders not already crowded on this side?",
                      "Funding isn't crowded long (for long trades) or crowded short (for short trades).", [],
                      {"not": {"any": [{"member": "fund", "field": "reading", "eq": "crowded longs"}]}},
                      standalone=[_item("fund", "Funding rate", "positioning.funding")],
                      short={"not": {"any": [{"member": "fund", "field": "reading", "eq": "crowded shorts"}]}},
                      display={"filter": True}),
        "pv:F1": _set("driver", "Interest rates favour the trade",
                      "Is the interest gap at least 1 point in the trade's favour?",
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
        "pv:F3": _set("driver", "Supply tighter than normal",
                      "Is the US stored supply of this commodity (oil, gasoline or natural gas) below its usual level "
                      "for this week of the year, judged against the past 5 years?",
                      "Inventory score at least +20 (long) or at most −20 (short).", [],
                      {"member": "stocks", "field": "score", "gte": 20.0},
                      standalone=[_item("stocks", "Stocks against normal", "drivers.stocks")],
                      short={"member": "stocks", "field": "score", "lte": -20.0}),
    }


JOBS = {"market": "Market filter", "trend": "Trend filter", "timing": "Timing", "caution": "Caution",
        "driver": "Driver"}
HELD_BACK_SETS = {"pv:E4": "Waits until our funding history passes its checks",
                  "pv:F1": "We don't have forex history yet", "pv:F2": "We don't have futures history yet",
                  "pv:F3": "We don't have futures history yet"}
FORWARD_ONLY_SETS = {"pv:D1", "pv:D2", "pv:D3"}

# name, style, market, [(Set key, chart)], note
FUNNELS = [
    ("Crypto trend follower", "Position", "crypto", [("pv:M1", "1D"), ("pv:B1", "1D"), ("pv:B5", "1D")], ""),
    ("Crypto breakout", "Swing", "crypto", [("pv:M1", "1D"), ("pv:C2", "1D"), ("pv:E3", "1D")],
     "Buying doesn't wait for Bitcoin to be above its 10-month average; shorting still waits for it to be below"),
    ("Crypto pullback", "Swing", "crypto", [("pv:M1", "1D"), ("pv:C1", "1D"), ("pv:C4", "4h")], ""),
    ("Crypto day", "Day", "crypto", [("pv:B2", "1D"), ("pv:B2", "1h"), ("pv:D2", "15m")],
     "Forward only. eToro charges 1% each way on crypto; most moves over a few hours are smaller than that"),
    ("Crypto flush", "Day", "crypto", [("pv:B2", "1D"), ("pv:D3", "1h")],
     "Forward only. eToro charges 1% each way on crypto; most moves over a few hours are smaller than that"),
    ("Shares market leaders", "Position", "equity", [("pv:M1", "1D"), ("pv:B5", "1D"), ("pv:E1", "1D")], ""),
    ("Shares pullback", "Swing", "equity", [("pv:M1", "1D"), ("pv:C1", "1D"), ("pv:E1", "1D")], ""),
    ("Shares 52-week high", "Position", "equity", [("pv:M1", "1D"), ("pv:B6", "1D"), ("pv:E1", "1D")], ""),
    ("Equity breakout", "Position", "equity", [("pv:B5", "1D"), ("pv:C2", "1D"), ("pv:E1", "1D")], ""),
    ("Shares day", "Day", "equity", [("pv:B2", "1D"), ("pv:B2", "1h"), ("pv:D1", "15m"), ("pv:E2", "1D")],
     "Forward only"),
    ("Forex trend", "Position", "forex", [("pv:B1", "1D"), ("pv:F1", "1D"), ("pv:E3", "1D")],
     "Held back: we don't have forex history yet"),
    ("Commodities trend", "Position", "commodity", [("pv:B1", "1D"), ("pv:C2", "1D"), ("pv:F2", "1D")],
     "Held back: we don't have futures history yet"),
]
# Sets a funnel uses only when it runs short (Angus, 28 Dec 2026: "checking the market is above its 10 month average for longs doesn't make
# sense to me"). Followed through Bitcoin and Ether, 2018 to 2024, the check made this funnel buy later or not at all in 8 of 18 big rises; without
# it the funnel also buys in falling markets (docs/research/two_funnels_check_2026-12-28.md).
FUNNEL_SHORT_ONLY_SETS = {"Crypto breakout": ("pv:M1",)}


def funnel_stages(name: str, direction: str) -> list[tuple[str, str]]:
    """A provided funnel's (Set key, chart) stages for a direction."""
    stages = next(s for n, _st, _m, s, _no in FUNNELS if n == name)
    skip = FUNNEL_SHORT_ONLY_SETS.get(name, ()) if direction == "long" else ()
    return [(k, ch) for k, ch in stages if k not in skip]


# The name a funnel shows when it runs short, where "<name> ▼" would mislead (trader and quant, 19 Dec 2026)
FUNNEL_SHORT_NAMES = {"Crypto breakout": "Crypto breakdown", "Crypto pullback": "Crypto bounce fade",
                      "Crypto flush": "Crypto squeeze", "Shares market leaders": "Shares market laggards",
                      "Equity breakout": "Equity breakdown",
                      "Shares 52-week high": "Shares 52-week low"}
# Provided funnels offered long only, with why (C1 short on shares failed before; trader and quant, 19 Dec 2026)
FUNNEL_LONG_ONLY = {"Shares pullback": "Long only until shorting bounces in shares tests as holding up after costs"}
# One line every card shares: what "holds up" means (quant, 19 Dec 2026)
CARD_RULE = ("Holds up after costs means two things: it beats its comparison, and its own average return after "
             "eToro's costs (1% each way plus spread on crypto, overnight fees on shorts) is above zero.")


# What each Set claims and the status of each combination (approved proposal page, 19 Dec 2026). A status changes
# only when a test reports; "Untested" until then. "result": what the test showed and what it doesn't show (the single
# confirmation run, 24 Dec 2026: no Set showed an edge; docs/research/set_tests_plan_2026-12-21.md, tries register).
CARDS = {
 "pv:M1": {"style": "Swing, Position",
  "claim": "Long: holding the market only while Yes cuts its worst fall, at a cost of at most 2 points a year in return for shares and 10 points for crypto (the same share of each market's yearly swings). Short: shorting the market only while Yes beats holding cash, after costs and overnight fees. It changes only at a month-end, so mid-month it can still read Yes during a fall. Some of the years kept back for checking were seen in earlier work, so a pass here counts for less.",
  "combos": [["1D ▲ crypto", "Not enough data · too few market phases in four years"], ["1D ▼ crypto", "Not enough data · too few market phases in four years"], ["1D ▲ shares", "Not enough data · too few market phases in four years"], ["1D ▼ shares", "Not enough data · too few market phases in four years"]],
  "result": "Not judged (24 Dec 2026): 2021 to 2024 had only 1 to 5 market phases and the test needs at least 8, so this window is too short. For shares the 10-month average rule's published record covers decades; four years can't add to it. Crypto has no such history."},
 "pv:B1": {"style": "Position",
  "claim": "Return in the trend's direction, after costs and measured in its usual daily moves, over the next 20 trading days (28 for crypto) beats the days when No.",
  "combos": [["1D ▲ crypto", "Tested, no edge found"], ["1D ▼ crypto", "Tested, no edge found"], ["1D ▲ shares", "Tested, no edge found"], ["1D ▼ shares", "Tested, no edge found"], ["forex", "Not enough data · we don't have enough history for these markets yet"], ["commodities", "Not enough data · we don't have enough history for these markets yet"]],
  "result": "Tested once on 24 Dec 2026, on 1 Jan 2021 to 29 Oct 2024, with the rules fixed beforehand; after market spread, before platform fees: no edge found in crypto or shares, long or short. Crypto longs made money, and so did trades on the No days: crypto rose over the period. Measured fairly, in each coin's usual daily moves, the gap between them was small enough to be chance. It does not show that the Set predicts returns, and it does not prove there is no edge: four years can only reveal a large one. Use it to describe what a chart is doing, not as a buy or sell signal."},
 "pv:B2": {"style": "Swing, Day",
  "claim": "Daily: adding Trend to Long-term trend, both in the trade's direction, improves the 10-day return (14 for crypto). 4-hour and 1-hour: return in the trend's direction over the next 10 candles beats random entries at the same time of day. Judged after eToro's costs. On shares the two 4-hour candles of a day are unequal.",
  "combos": [["1D ▲▼ crypto, shares", "Tested, no edge found"], ["4h ▲▼ crypto", "Tested, no edge found"], ["1h ▲▼ crypto", "Untested · not run: the same result is expected"], ["4h ▲▼ shares", "Forward only · no past intraday data"], ["1h ▲▼ shares", "Forward only · no past intraday data"], ["commodities, forex", "Not enough data · we don't have enough history for these markets yet"]],
  "result": "Tested once on 24 Dec 2026, on 1 Jan 2021 to 29 Oct 2024, with the rules fixed beforehand; after market spread, before platform fees: no edge found on daily charts (crypto and shares) or 4-hour charts (crypto only, from 2023). The crypto longs came closest, and even on their own their results could be chance. It does not show that the Set predicts returns, and it does not prove there is no edge: four years can only reveal a large one. Use it to describe what a chart is doing, not as a buy or sell signal."},
 "pv:B5": {"style": "Position",
  "claim": "Over the next 60 trading days (84 for crypto), it beats its market (lags it, for shorts) by more than the assets showing No. Short crypto on eToro is a CFD and isn't offered everywhere.",
  "combos": [["1D ▲▼ crypto", "Tested, no edge found"], ["1D ▲▼ shares", "Untested · its comparison was biased, so a result would mislead"]],
  "result": "Tested once on 24 Dec 2026, on 1 Jan 2021 to 29 Oct 2024, with the rules fixed beforehand; after market spread, before platform fees: crypto: no edge found; it did worse than its comparison, long and short (not a reason to trade the opposite). Shares: not tested (its comparison was biased). It does not show that the Set predicts returns, and it does not prove there is no edge: four years can only reveal a large one. Use it to describe what a chart is doing, not as a buy or sell signal."},
 "pv:B6": {"style": "Position",
  "claim": "Over the next 60 trading days (84 for crypto), it beats the other S&P 500 shares (the other top-100 coins, for crypto), and lags them for shorts, measured in daily moves. Adapted from a 2004 study of shares near their 52-week high by the economists George and Hwang (no link to MarketNavi's George). When price is within 3 daily moves of both its 52-week high and its 52-week low, a scan shows Tight range instead of an arrow.",
  "combos": [["1D ▲ crypto", "Tested, no edge found"], ["1D ▼ crypto", "Not enough data · too few independent periods"], ["1D ▲▼ shares", "Untested · its comparison was biased, so a result would mislead"], ["commodities, forex", "Not enough data · we don't have enough history for these markets yet"]],
  "result": "Tested once on 24 Dec 2026, on 1 Jan 2021 to 29 Oct 2024, with the rules fixed beforehand; after market spread, before platform fees: crypto long: no edge found, and its worst trades lost much more than the comparison's. Crypto short: not enough data. Shares: not tested (its comparison was biased). It does not show that the Set predicts returns, and it does not prove there is no edge: four years can only reveal a large one. Use it to describe what a chart is doing, not as a buy or sell signal."},
 "pv:C1": {"style": "Swing",
  "claim": "After costs, it beats random entries on the same side of the 200-day average over 5 trading days (7 for crypto). An earlier version of this idea failed its test; this is a changed second version. Shorting bounces in shares failed before, so we expect little edge there. In a funnel, a Yes lasts until 5 No closes in a row.",
  "combos": [["1D ▲▼ crypto", "Tested, no edge found"], ["1D ▲▼ shares", "Tested, no edge found"], ["commodities, forex", "Not enough data · we don't have enough history for these markets yet"]],
  "result": "Tested once on 24 Dec 2026, on 1 Jan 2021 to 29 Oct 2024, with the rules fixed beforehand; after market spread, before platform fees: no edge found in crypto or shares, long or short: flat everywhere. It does not show that the Set predicts returns, and it does not prove there is no edge: four years can only reveal a large one. Use it to describe what a chart is doing, not as a buy or sell signal."},
 "pv:C2": {"style": "Swing, Position",
  "claim": "Return in the break's direction, after costs and measured in its usual daily moves, over 20 trading days (28 for crypto) beats random days on the same asset with the same Long-term trend. Expect under half to win: the claim is the size of the wins. An earlier version of this idea failed its test; this is a changed second version.",
  "combos": [["1D ▲▼ crypto", "Tested, no edge found"], ["1D ▲▼ shares", "Tested, no edge found"], ["commodities, forex", "Not enough data · we don't have enough history for these markets yet"]],
  "result": "Tested once on 24 Dec 2026, on 1 Jan 2021 to 29 Oct 2024, with the rules fixed beforehand; after market spread, before platform fees: no edge found in crypto or shares, long or short. It does not show that the Set predicts returns, and it does not prove there is no edge: four years can only reveal a large one. Use it to describe what a chart is doing, not as a buy or sell signal."},
 "pv:C3": {"style": "Swing",
  "claim": "Over 10 trading days (14 for crypto), it beats Fresh breakouts (Fresh breakdowns, for shorts) that had no squeeze first. If it doesn't, it is withdrawn. The first move out of a squeeze is often a fake.",
  "combos": [["1D ▲▼ crypto", "Tested, no edge found"], ["1D ▲▼ shares", "Tested, no edge found"], ["commodities, forex", "Not enough data · we don't have enough history for these markets yet"]],
  "result": "Tested once on 24 Dec 2026, on 1 Jan 2021 to 29 Oct 2024, with the rules fixed beforehand; after market spread, before platform fees: no edge found in crypto or shares, long or short. The crypto short came closest, and it faded in 2023 to 2024. It does not show that the Set predicts returns, and it does not prove there is no edge: four years can only reveal a large one. Use it to describe what a chart is doing, not as a buy or sell signal."},
 "pv:C4": {"style": "Swing",
  "claim": "After a dip or a breakout on the daily chart, waiting for this chart to turn your way beats buying (or selling) at the next daily open, counting the trades the wait makes you miss.",
  "combos": [["4h ▲▼ crypto", "Tested, no edge found"], ["1D ▲▼ crypto, shares", "Untested · not run: the same result is expected"], ["commodities, forex", "Not enough data · we don't have enough history for these markets yet"]],
  "result": "Tested once on 24 Dec 2026, on 1 Jan 2023 to 29 Oct 2024 4-hour crypto charts, with the rules fixed beforehand; after market spread, before platform fees: no edge found, long or short. Its losses test was withdrawn: it counted the trades it skipped (about 11 in 12) as no loss. It does not show that the Set predicts returns, and it does not prove there is no edge: under two years can only reveal a large one. Use it to describe what a chart is doing, not as a buy or sell signal."},
 "pv:D1": {"style": "Day",
  "claim": "Return in the trade's direction to the session close, after costs, beats random entries at the same time of day. In play means unusual volume today, so traders are watching it.",
  "combos": [["15m ▲▼ shares", "Forward only · no past intraday data"]]},
 "pv:D2": {"style": "Day",
  "claim": "Return in the trade's direction after costs, to the session close (shares) or over the next 8 hours (crypto), beats random entries at the same time of day. For crypto, today starts at 00:00 UTC.",
  "combos": [["15m ▲▼ crypto, shares", "Forward only · no past 15-minute data"]]},
 "pv:D3": {"style": "Day",
  "claim": "Return in the trade's direction over the next 8 hours, after eToro's 1% crypto fee each way, beats random entries at the same time of day. Every flush counts, including ones too fast to act on.",
  "combos": [["1h ▲▼ crypto", "Forward only · judged on new data only"]]},
 "pv:E1": {"style": "Swing, Position",
  "claim": "Trades opened outside the 10 days before a report have a smaller worst 5% of 10-day returns, in each direction. For position trades it doesn't avoid the next report during a 60-day hold. In the test, past report dates are estimated, so some are a few days off.",
  "combos": [["1D shares, for ▲ trades", "Tested, no edge found"], ["1D shares, for ▼ trades", "Tested, no edge found"]],
  "result": "Tested once on 24 Dec 2026, on 1 Jan 2021 to 29 Oct 2024, with the rules fixed beforehand; after market spread, before platform fees: long: no difference shown. Short: trades held into a report had bigger worst losses, in each of the three time slices tested. That is unlikely to be chance alone, but not strong enough once 42 tests are allowed for. Closing shorts before a report is still sensible risk practice; this test neither proves nor rules it out."},
 "pv:E2": {"style": "Day",
  "claim": "Checks our event dates first: event days must show wider ranges. Then: day trades on event days do worse than on other days. CPI and jobs figures come out at 08:30 New York, before the share market opens; rate decisions land at 14:00, mid-session.",
  "combos": [["1D crypto, shares", "Untested · not run: the same result is expected"]]},
 "pv:E3": {"style": "Swing, Position",
  "claim": "Breakouts on calmer days (volatility not in its top fifth) do better than breakouts on Expanded days, in each direction. On Expanded days a trader would cut size rather than stop.",
  "combos": [["1D, for ▲▼ trades · crypto, shares", "Tested, no edge found"], ["forex", "Not enough data · we don't have enough history for these markets yet"], ["commodities", "Not enough data · we don't have enough history for these markets yet"]],
  "result": "Tested once on 24 Dec 2026, on 1 Jan 2021 to 29 Oct 2024, with the rules fixed beforehand; after market spread, before platform fees: no edge found in crypto or shares, long or short; crypto longs had too few trades to judge losses. It does not show that the Set predicts returns, and it does not prove there is no edge: four years can only reveal a large one. Use it to describe what a chart is doing, not as a buy or sell signal."},
 "pv:E4": {"style": "Swing, Day",
  "claim": "Over 7 days, a smaller worst move against the trade than when the crowd is on the same side. Waits until our funding history passes its checks.",
  "combos": [["1D crypto, for ▲ trades", "Held back · our funding history hasn't passed its checks"], ["1D crypto, for ▼ trades", "Held back · our funding history hasn't passed its checks"]]},
 "pv:F1": {"style": "Position",
  "claim": "Inside a Long-term trend in the trade's direction, the 60-day price return after eToro's overnight fees is better when the interest gap agrees. eToro doesn't pay you the gap; big money follows it.",
  "combos": [["1D ▲▼ forex", "Held back · we don't have forex history yet"]]},
 "pv:F2": {"style": "Position",
  "claim": "Inside a Long-term trend in the trade's direction, the 60-day return after costs is better when speculators are not crowded on the same side. The figures are published 3 days late; the test uses release dates.",
  "combos": [["1D commodities, for ▲ trades", "Held back · we don't have futures history yet"], ["1D commodities, for ▼ trades", "Held back · we don't have futures history yet"]]},
 "pv:F3": {"style": "Position",
  "claim": "Inside a Long-term trend in the trade's direction, the 60-day return after costs is better when supply agrees.",
  "combos": [["1D ▲▼ oil, gasoline, natural gas", "Held back · we don't have futures history yet"]]}
}


# ----------------------------------------------------------------------------------------------- status per combination
# The six statuses (approved 18 Dec 2026), weakest first. A funnel shows its weakest stage's status and names that
# stage. Read from each Set's card: the first combination line that fits the chart, side and market.
STATUSES = ("Tested, no edge found", "Not enough data", "Held back", "Forward only", "Untested",
            "Tested, holds up after costs")
_MARKET_WORDS = {"crypto": ("crypto",), "equity": ("shares",), "commodity": ("commodities", "oil", "gasoline", "gas"),
                 "forex": ("forex",)}
_CHARTS = ("1W", "1D", "12h", "4h", "1h", "15m")


def status_of(key: str, chart: str | None, direction: str, market: str) -> str:
    """The status of one combination of a provided Set: chart, side ('long' or 'short') and market."""
    arrow = "▲" if direction == "long" else "▼"
    for what, status in (CARDS.get(key) or {}).get("combos", []):
        words = what.replace(",", " ").split()
        charts = [w for w in words if w in _CHARTS]
        if charts and chart not in charts:
            continue
        if ("▲" in what or "▼" in what) and arrow not in what:
            continue
        named = [m for m, ws in _MARKET_WORDS.items() if any(w in words for w in ws)]
        if named and market not in named:
            continue
        return status.split(" · ")[0]
    if key in HELD_BACK_SETS:
        return "Held back"
    if key in FORWARD_ONLY_SETS:
        return "Forward only"
    return "Untested"


def funnel_status(stages: list[tuple[str, str]], direction: str, market: str) -> tuple[str, int | None]:
    """(weakest status, index of the stage that has it) for a funnel's (Set key, chart) stages; None: none provided."""
    found = [(STATUSES.index(status_of(k, ch, direction, market)), i) for i, (k, ch) in enumerate(stages) if k in CARDS]
    if not found:
        return "Untested", None
    rank, i = min(found)
    return STATUSES[rank], i


# ----------------------------------------------------------------------------------------------- Position funnels
# The funnels every open position goes through on George's page (docs/design/whole_trade.md C; head-trader, 30 Dec 2026). Each asks for
# one action; any one reason is enough, and Unknown never fires. Closing before the safety exit is only for what was agreed on
# 19 Dec; every other early sale is a warning (Angus, 29 Dec, of the failed breakout). Rules read position facts (position_runner.py),
# the provided Groups' labels and existing signals, and are run by the Sets' own decision engine.

POSITION = {
    "exit_ranges": {"swing": 2.0, "long": 3.0},          # a new safety exit: daily (swing) or weekly (long) ranges from the price
    "trail_ranges": {"swing": 3.0, "long": 3.0},         # behind the best close; swing only once its first third is sold
    "hold_exit_ranges": 3.0,                              # what Snooze watches for a HODL
    "share_acts": 22.0,                                   # and what sets a sale off
    "share_kept": 20.0,                                   # % of all the money in one asset, after selling down
    "third": 3,                                           # the first sale at the target: a third of what was bought
    "part_sold_from": 0.25,                               # sold at a profit since it opened, as a share of what was bought: counts as the first third
    "acts_from": "2026-12-30",                            # a trail crossed before George watched it is a warning, not a sale
    "entry_slack": 0.02,                                  # an entry this far outside its own day's candle isn't on our price scale
    "breakout_channel": 55, "breakout_within": 3,         # the level broken, and how fresh the break was at the entry
    "venue_min": {("etoro", "crypto"): 0.10},             # the closest safety exit the platform allows (unconfirmed)
    "fall_if_held": {"fund": 0.5, "other": 0.8},          # a HODL's own line: what a bad fall could take
    # Snooze wakes once for a fall since it was set of this many ranges, or this many more % of the money in the asset; dismissed advice
    # comes back for a new reason, or for the same one as `again` says (never: not at all)
    "waits_days": 3,                                      # how long a change the member went ahead with is waited for
    "wakes": {"swing": 2.0, "long": 3.0, "hold": 3.0}, "share_step": 3.0,
    "again": {"trend_gone": "cross", "past_trail": "cross", "report_due": "report", "too_big": "share", "target": "never", "trail": "range", "first_third": "range"},
    "total_risk": 5.0, "crypto_risk": 3.0,                # % of all the money, if every safety exit is hit (trade.md section 7)
}


# 🎛️ George's settings: the board Angus agreed (docs/design/agreed/george_settings, 10-11 Dec 2026), with the head-trader's rules for what it left open
# (30 Dec 2026). The server and the page both read this; neither holds a number of its own.
GEORGE = {
    "risk": {      # per: lost if one idea goes wrong; total: at risk at once; med, high: most money in ideas of that risk; market: in one market; brake: down this month
        "cautious": {"per": 0.5, "total": 3, "med": 30, "high": 0, "open": 3, "day": 1, "market": 35, "brake": 4},
        "balanced": {"per": 1, "total": 6, "med": 35, "high": 15, "open": 5, "day": 2, "market": 50, "brake": 8},
        "bold": {"per": 2, "total": 10, "med": 40, "high": 30, "open": 8, "day": 3, "market": 70, "brake": 15}},
    # step, least, most. An idea never loses more than 2% nor all of them more than 10% (Angus, 30 Dec 2026)
    "range": {"per": [0.25, 0.25, 2], "total": [1, 1, 10], "med": [5, 0, 60], "high": [5, 0, 50], "open": [1, 1, 15], "day": [1, 1, 5], "market": [5, 20, 100], "brake": [1, 2, 25]},
    "crypto_of_total": 0.5,                                 # coins fall together: they may risk half the total
    "mix": {"patient": {"day": 0, "swing": 30, "long": 50}, "balanced": {"day": 10, "swing": 45, "long": 30}, "active": {"day": 25, "swing": 45, "long": 20}},      # cash is the rest
    "band": {"day": [None, 5], "swing": [10, 5], "long": [5, 10], "cash": [0, 10]},                    # points below and above a share (None: from nothing)
    # points the sea and the tide take off swing's upper band; half of them go on the least cash
    "sea": {"calm": {"in": 0, "slack": 0, "out": 2}, "moderate": {"in": 0, "slack": 2, "out": 3}, "rough": {"in": 3, "slack": 4, "out": 5}, "storm": {"in": 5, "slack": 5, "out": 5}},
    "rating": {"med": 2.0, "high": 6.0},                    # an idea's risk: its usual day as % of its price; a coin is never low
    "release_hours": [24, 1],                               # before and after a Fed decision, CPI or jobs
}


def position_readings(kind: str, side: str, style: str) -> dict:
    """What the position funnels read besides the case: {"signals": {key: (id, chart, params)}, "groups": {key: (alias, chart)}}."""
    signals: dict = {"average": ("ma.line", "1W", {"kind": "SMA", "length": 43})} if style in ("long", "hold") else {}
    out: dict = {"signals": signals, "groups": {}}
    if style == "swing":
        signals.update(divergence=("ta.divergence", "1D", {}), regime=("regime.state", "1D", {}))
        out["groups"].update(break4h=("starter:breakout", "4h"), trend=("starter:trend", "1D"))
        if kind == "equity":
            signals["earnings"] = ("dates.earnings", "1D", {})
    if kind == "forex":
        signals["rates"] = ("drivers.rate_gap", "1D", {})
    return out


def position_funnels(side: str = "long") -> list[dict]:
    """[{key, name, reasons: [{key, name, styles, kinds?, rule}]}] in the order they are acted on."""
    is_ = lambda k, v=True, field=None: {"member": k, **({"field": field} if field else {}), "eq": v}      # noqa: E731
    at_least, at_most = (lambda k, x, field=None: {"member": k, **({"field": field} if field else {}), "gte": x}), (lambda k, x, field=None: {"member": k, **({"field": field} if field else {}), "lte": x})      # noqa: E731
    group = lambda k, *ids: {"group": k, "outcome": {"in": list(ids)}}                                       # noqa: E731
    long = side == "long"
    trend_gone = {"all": [is_("average", "below" if long else "above", "position"), is_("was_past_average")]}
    third_sold, takes, trails = is_("part_sold", "yes"), is_("takes_profit"), is_("trails")          # the member's own way out of a swing (George's settings)
    S, L, H = "swing", "long", "hold"
    limit = POSITION["share_acts"]
    return [
        {"key": "close", "name": "Close", "reasons": [
            {"key": "exit_passed", "name": "Safety exit passed", "styles": (S, L), "rule": at_least("parts_past_exit", 1)},
            {"key": "report_due", "name": "Report due", "styles": (S,), "kinds": ("equity",),
             "rule": {"all": [is_("earnings", False, "estimated"), {"member": "sessions_to_report", "between": [1, 2]}]}},
            {"key": "trend_gone", "name": "Long trend gone", "styles": (L,), "rule": trend_gone},
            {"key": "past_trail", "name": "Past its trail", "styles": (S, L), "rule": {"all": [is_("closed_past_trail"), trails]}},
            {"key": "second_target", "name": "Four times the risk reached", "styles": (S,), "rule": {"all": [at_least("profit_r", 4), third_sold, takes, {"not": trails}]}}]},
        {"key": "part", "name": "Part close", "reasons": [
            {"key": "too_big", "name": "Over the size limit", "styles": (S, L, H), "rule": {"all": [at_least("share_pct", limit), is_("sells_here")]}},
            {"key": "target", "name": "Target reached", "styles": (S,), "rule": {"all": [at_least("profit_r", 2), is_("part_sold", "no"), takes]}}]},
        {"key": "raise", "name": "Raise the safety exit", "reasons": [
            {"key": "no_exit", "name": "No safety exit set", "styles": (S, L), "rule": at_least("parts_without_exit", 1)},
            {"key": "first_third", "name": "First third sold", "styles": (S,), "rule": {"all": [third_sold, takes, is_("exit_worse_than_entry"), at_least("exit_gain", 0.25)]}},
            {"key": "trail", "name": "Trail", "styles": (S, L), "rule": {"all": [at_least("exit_gain", 0.25), trails]}}]},
        {"key": "warn", "name": "Warnings", "reasons": [
            {"key": "forced_close", "name": "Forced close is near", "styles": (S, L, H, None), "rule": {"any": [at_most("forced_close_ranges", 2), is_("forced_before_exit")]}},
            {"key": "exit_unread", "name": "Safety exit can't be read", "styles": (S, L), "rule": is_("exits_unread")},
            {"key": "trail_passed", "name": "Already past its trail", "styles": (S, L), "rule": is_("closed_past_trail_before")},
            {"key": "breakout_failed", "name": "Breakout has failed", "styles": (S,), "rule": at_least("below_break_ranges", 1)},
            {"key": "chart_turned", "name": "Chart has turned", "styles": (S,),
             "rule": {"all": [group("break4h", *(("turned_down", "broke_down") if long else ("turned_up", "broke_up"))), group("trend", "bearish" if long else "bullish")]}},
            {"key": "not_working", "name": "Not working yet", "styles": (S,), "kinds": ("equity", "commodity", "forex"),
             "rule": {"all": [at_least("days_held", 20), at_most("profit_r", 0.999), {"not": third_sold}]}},
            {"key": "not_working", "name": "Not working yet", "styles": (S,), "kinds": ("crypto",),
             "rule": {"all": [at_least("days_held", 28), at_most("profit_r", 0.999), {"not": third_sold}]}},
            {"key": "tired", "name": "Move looks tired", "styles": (S,),
             "rule": {"all": [third_sold, {"any": [at_most("divergence", 10, "regular_bearish_ago" if long else "regular_bullish_ago"), is_("regime", "ranging", "state"), is_("stage", "failing")]}]}},
            {"key": "rates_gone", "name": "Interest rates no longer help", "styles": (S, L, H), "kinds": ("forex",), "rule": at_most("rates", -1e-9, "gap") if long else at_least("rates", 1e-9, "gap")},
            {"key": "shape_against", "name": "Chart shape against you", "styles": (S, L, H), "rule": is_("shape", "against")},
            {"key": "trend_gone", "name": "Long trend gone", "styles": (H,), "rule": trend_gone},
            {"key": "target", "name": "Twice the risk reached", "styles": (S,), "rule": {"all": [at_least("profit_r", 2), {"any": [{"all": [is_("part_sold", "unknown"), takes]}, {"all": [{"not": takes}, {"not": trails}]}]}]}},
            {"key": "report_maybe", "name": "Report may be due", "styles": (S,), "kinds": ("equity",),
             "rule": {"any": [is_("earnings", True, "overdue"), {"all": [is_("earnings", True, "estimated"), at_most("earnings", 7, "days_to_report")]}]}},
            {"key": "reason_against", "name": "Reason is against it", "styles": (S, L, H), "rule": is_("reason", "A")},
            {"key": "crowd_against", "name": "Crowd is against it", "styles": (S, L, H), "rule": is_("crowd", "A")},
            {"key": "context_against", "name": "Context is against it", "styles": (S, L, H), "rule": is_("context", "A")},
            {"key": "case_weaker", "name": "Case weakened", "styles": (S, L, H), "rule": {"all": [at_least("score_drop", 30), at_most("score", 19)]}},
            {"key": "nearly_big", "name": "Nearly too big", "styles": (S, L, H, None), "rule": {"member": "share_pct", "between": [POSITION["share_kept"] + 0.001, POSITION["share_acts"] - 0.001]}},
            {"key": "too_big", "name": "Over the size limit", "styles": (None,), "rule": at_least("share_pct", limit)},
            {"key": "too_big_elsewhere", "name": "Over the size limit elsewhere", "styles": (S, L, H), "rule": {"all": [at_least("share_pct", limit), is_("sells_here", False)]}},
            {"key": "no_exit", "name": "No safety exit set", "styles": (None,), "rule": at_least("parts_without_exit", 1)}]},
    ]
