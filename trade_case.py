"""
🧭 The case for a trade: six questions, each answered by the signals we have, and one score (agreed 29 Dec 2026).

The rules are docs/design/whole_trade.md, sections B (the questions), D (chart shapes) and F (the score). They are data
here (QUESTIONS): each vote is one certified signal with a rule For and a rule Against, in the same words Groups use
(signal_groups/rules.py), so George, the Flotilla ticket and Canvas read the same signals the same way.

The score says how far the signals agree. It is never a chance of winning, and on its own it never closes, sizes or moves
anything. An unknown signal counts nothing for or against and is always shown as unknown.
"""
from __future__ import annotations

from signal_groups import rules
from signal_groups.transforms import UNKNOWN, resolve

F, A, M, U = "F", "A", "M", "U"                # For, Against, Mixed (neither way), Unknown
VERSION = 1
ORDER = ("trend", "stage", "money", "crowd", "reason", "context")

_gte = lambda field, x: {"field": field, "gte": x}               # noqa: E731
_lte = lambda field, x: {"field": field, "lte": x}               # noqa: E731
_is = lambda field, x: {"field": field, "eq": x}                 # noqa: E731
_isnt = lambda field, x: {"not": [_is(field, x)]}                # noqa: E731


def _v(name, signal, up, down, *, params=None, weekly=None, only=None, held=None, daily=False, long=True, short=True, need=None, silent=None):
    """One vote. up/down: the rules for a rising and a falling price (a short reads them the other way round). weekly:
    other parameters on the 1W chart. only: the kinds of asset it is asked of. held: why it can't vote yet. daily: read on
    1D whatever the style. long/short False: not asked for that side. silent: the reading that means there is nothing to go on (Unknown)."""
    return {"name": name, "signal": signal, "up": up, "down": down, "params": params or {}, "weekly": weekly, "only": only,
            "held": held, "daily": daily, "long": long, "short": short, "need": need, "silent": silent}


STANDARD = (_gte("standard_score", 0.3), _lte("standard_score", -0.3))
QUESTIONS = {
    "trend": {"need": 4, "votes": [
        _v("200-day average", "ma.line", {"all": [_is("position", "above"), _is("slope", "up")]},
           {"all": [_is("position", "below"), _is("slope", "down")]}, params={"kind": "SMA", "length": 200}, weekly={"kind": "SMA", "length": 43}),
        _v("50 and 200 averages", "ma.position", *STANDARD),
        _v("20 and 50 averages", "ma.pair", _is("order", "fast_above"), _is("order", "fast_below")),
        _v("Ichimoku cloud", "ichimoku.position", _is("cloud", "above"), _is("cloud", "below")),
        _v("Trend direction", "trend.direction", _is(None, "up"), _is(None, "down")),
        _v("Several charts agree", "mtf.alignment", _gte("trend_counts.up", 3), _gte("trend_counts.down", 3), params={"set": "all"}, daily=True)]},
    "stage": {"need": 3, "votes": [
        _v("MACD", "macd.level", {"all": [{"field": "histogram", "gte": 1e-12}, _is("histogram_rising", True)]},
           {"all": [{"field": "histogram", "lte": -1e-12}, _is("histogram_rising", False)]}),
        _v("Momentum direction", "momentum.direction", _is(None, "up"), _is(None, "down")),
        _v("WaveTrend", "osc.wavetrend", _is("direction", "rising"), _is("direction", "falling")),
        _v("Sonar markers", "sonar.markers", _is("band_order", "rising"), _is("band_order", "falling")),
        _v("Market structure", "structure.swings", _is("structure", "up"), _is("structure", "down"))]},
    "money": {"need": 3, "votes": [
        _v("Candle pressure", "flow.money", _is("direction", "up"), _is("direction", "down")),
        _v("Chaikin Money Flow", "volume.cmf", _gte(None, 0.05), _lte(None, -0.05)),
        _v("Money Flow Index", "volume.mfi", _gte("mfi", 55), _lte("mfi", 45), only=("crypto", "equity")),
        _v("On-balance volume", "obv.balance", *STANDARD),
        _v("Volume-backed candle", "volume.heavy_candle", *STANDARD)]},
    # Everyone already long is against a long: "up" is the crowd being short
    "crowd": {"need": 2, "votes": [
        _v("Crowding", "insights.crowding", _lte("score", -50), _gte("score", 50), only=("crypto",), daily=True),
        _v("Funding rate", "positioning.funding", _is("reading", "crowded shorts"), _is("reading", "crowded longs"), only=("crypto",),
           daily=True, held="Its history is still being checked"),
        _v("Long/short accounts", "positioning.long_short", _is("reading", "more shorts than usual"), _is("reading", "more longs than usual"),
           only=("crypto",), daily=True),
        _v("Speculator positioning", "drivers.positioning", _lte("score", -60), _gte("score", 60), only=("commodity", "forex"), daily=True)]},
    "reason": {"parts": {"news": {"need": 1, "clean": True}, "facts": {"need": {"equity": 2}, "known": {"equity": 3}}}, "votes": [
        # "Selling on good news" and "bad news already priced in" win over the news itself: they only show after it lands
        _v("News on the asset", "news.asset", {"any": [_is("bad_news_priced_in", "showing"), {"all": [_is("news_side", "good"), _isnt("sell_the_news", "showing")]}]},
           {"any": [_is("sell_the_news", "showing"), {"all": [_is("news_side", "bad"), _isnt("bad_news_priced_in", "showing")]}]}, params={"hours": 48}, daily=True,
           need="news", silent={"all": [_is("news_side", "none"), _isnt("sell_the_news", "showing"), _isnt("bad_news_priced_in", "showing")]}),
        _v("Headline sentiment", "sentiment.asset", {"all": [_is("thin_news", False), _gte("score", 30)]},
           {"all": [_is("thin_news", False), _lte("score", -30)]}, daily=True, need="news", silent=_is("thin_news", True)),
        _v("Analyst momentum", "insights.analyst_momentum", _gte("score", 20), _lte("score", -20), only=("equity",), daily=True, need="facts"),
        _v("Earnings drift", "insights.earnings_drift", _gte("score", 20), _lte("score", -20), only=("equity",), daily=True, need="facts"),
        _v("Room to target", "insights.target_room", _gte("score", 30), _lte("score", -30), only=("equity",), daily=True, need="facts"),
        _v("Insider buying", "insights.insider_buying", _gte("score", 30), None, only=("equity",), daily=True, need="facts"),
        _v("Short interest", "insights.squeeze", None, _gte("score", 50), only=("equity",), daily=True, need="facts", short=False),
        _v("Stocks against normal", "drivers.stocks", _gte("score", 20), _lte("score", -20), only=("oil",), daily=True, need="facts"),
        _v("Rate gap trend", "drivers.rate_gap", _gte("score", 20), _lte("score", -20), only=("forex",), daily=True, need="facts")]},
    "context": {"need": 2, "votes": [
        _v("Its market's trend", "trend.direction", _is(None, "up"), _is(None, "down")),
        _v("Tide", "tides.tide", _is("wind", "tailwind"), _is("wind", "headwind"), daily=True)]},
}
# Stage's word → answer. "breakout" for a new idea, "open" for one already held, "trend" and "dip" as named.
STAGE = {"Starting": (F, F, F, F), "Under way": (F, F, F, F), "Pausing": (M, M, M, M), "Stretched": (A, M, M, M), "Failing": (A, A, A, M)}
TRADES = ("breakout", "open", "trend", "dip")
BULL_SHAPES, BEAR_SHAPES = ("inverse_head_shoulders", "double_bottom"), ("head_shoulders", "double_top")
SHAPE_NAMES = {"inverse_head_shoulders": "Inverse head and shoulders", "double_bottom": "Double bottom",
               "head_shoulders": "Head and shoulders", "double_top": "Double top"}
BANDS = ((50, "Strong case"), (20, "Fair case"), (-19, "Split"), (-49, "Weak case"), (-101, "Case against"))
THE_MARKET = {"SPY", "VOO", "IVV", "VUSA.L", "CSPX.L"}
OIL = {"CL=F", "BZ=F", "RB=F", "HO=F", "NG=F"}


def asked(kind: str, trade: str, aid: str = "", fund: bool = False) -> tuple:
    """Which questions fit this asset and trade. A broad fund has no crowd, and no reason of its own."""
    if trade == "dip":
        return ("trend", "stage", "reason")
    out = {"crypto": ORDER if aid != "bitcoin" else ORDER[:-1], "equity": ("trend", "stage", "money", "reason", "context"),
           "commodity": ORDER[:-1], "forex": ("trend", "stage", "crowd", "reason")}[kind]
    # A fund that is the market itself isn't judged against it, as Bitcoin isn't (head-trader, 30 Dec 2026)
    return tuple(q for q in out if not (fund and q in ("crowd", "reason")) and not (q == "context" and aid.upper() in THE_MARKET))


def _rule(rule: dict | None, value):
    """A vote's rule on the signal's own answer: True, False or UNKNOWN."""
    if rule is None:
        return False
    for combo in ("all", "any", "not"):
        if combo in rule:
            return rules.combine(combo, [_rule(r, value) for r in rule[combo]])
    found, x = resolve(value, rule.get("field"))
    return rules._compare(rule, x if found else None)


def vote(spec: dict, result, side: str) -> str:
    """For, Against, Mixed or Unknown, from one signal's result, facing the trade."""
    if spec["held"] or result is None or getattr(result, "status", None) != "ok":
        return U
    if spec["silent"] is not None and _rule(spec["silent"], result.value) is True:
        return U
    up, down = _rule(spec["up"], result.value), _rule(spec["down"], result.value)
    if up is True and down is True:
        return M
    if up is True or down is True:
        return F if (up is True) == (side == "long") else A
    return U if UNKNOWN in (up, down) else M


def _why(spec: dict, result, v: str) -> dict:
    """An unknown vote says why, so a failure is never mistaken for silence."""
    if v != U:
        return {}
    if spec["held"]:
        return {"why": spec["held"], "status": "held"}
    status = getattr(result, "status", None) or "not_read"
    if status == "ok":
        return {"why": "Nothing recent to go on", "status": "silent"}
    return {"why": str((result.notes or [""])[0])[:140] if result is not None else "", "status": status}


def _count(votes: list[str]) -> tuple[int, int, int]:
    return votes.count(F), votes.count(A), sum(v != U for v in votes)


def _answer(votes: list[str], need: int) -> str:
    """An unknown signal never lowers the number needed."""
    f, a, known = _count(votes)
    if f >= need and a >= need:
        return M
    return F if f >= need else A if a >= need else U if known < need else M


def strength(votes: list[str]) -> float:
    f, a, _known = _count(votes)
    return (f - a) / max(2, len(votes)) if votes else 0.0


def stage_word(votes: list[str], side: str, crossed_ago, rsi, band) -> str | None:
    """Failing, Stretched, Starting, Under way or Pausing: the first that fits. None when too few signals are known."""
    f, a, known = _count(votes)
    if a >= 3:
        return "Failing"
    if rsi is not None and band is not None and ((rsi >= 70 and band >= 1) if side == "long" else (rsi <= 30 and band <= 0)):
        return "Stretched"
    if f >= 3:
        return "Starting" if crossed_ago is not None and crossed_ago <= 5 else "Under way"
    return "Pausing" if known >= 3 else None


def shape_now(value, side: str, within: int) -> dict | None:
    """The newest chart shape confirmed within `within` candles, and whether it points the trade's way. A tie is none."""
    if not isinstance(value, dict):
        return None
    got = [(value.get(f"{s}_ago"), s) for s in (*BULL_SHAPES, *BEAR_SHAPES)
           if value.get(f"{s}_stage") == "confirmed" and isinstance(value.get(f"{s}_ago"), (int, float)) and value[f"{s}_ago"] <= within]
    if not got:
        return None
    first = min(a for a, _s in got)
    newest = [s for a, s in got if a == first]
    if len({s in BULL_SHAPES for s in newest}) > 1:
        return None
    s = newest[0]
    return {"shape": s, "name": SHAPE_NAMES[s], "with": (s in BULL_SHAPES) == (side == "long"), "ago": int(first)}


_STEP = {True: {M: F, A: A, F: F, U: U}, False: {F: M, M: A, A: A, U: U}}


def judge(results: dict, side: str, kind: str, trade: str, aid: str = "", fund: bool = False, weekly: bool = False, extra: dict | None = None) -> dict:
    """The whole case from the signals' results. results: {(question, vote name): SignalResult or None}; extra: {"rsi",
    "bands", "shape", "relative"} results for Stage's word, the chart shape and the lines shown without a vote. Pure."""
    extra = extra or {}
    got = lambda k: (r.value if (r := extra.get(k)) is not None and r.status == "ok" else None)     # noqa: E731
    out, scores = {}, []
    ask = asked(kind, trade, aid, fund)
    for q in ask:
        specs = votes_for(q, side, kind, aid)
        votes = [vote(s, results.get((q, s["name"])), side) for s in specs]
        row = {"votes": [{"name": s["name"], "vote": v, **_why(s, results.get((q, s["name"])), v)} for s, v in zip(specs, votes)]}
        if q == "stage":
            cross = results.get((q, "MACD"))
            ago = cross.value.get("cross_up_ago" if side == "long" else "cross_down_ago") if cross is not None and cross.status == "ok" else None
            rsi, band = (got("rsi") or {}).get("rsi"), (got("bands") or {}).get("position")
            word = stage_word(votes, side, ago, rsi, band)
            answer = STAGE[word][TRADES.index(trade)] if word else U
            s = strength(votes)
            if word == "Stretched":
                s = -0.5 if trade == "breakout" else 0.0
            if trade == "dip":
                s = max(0.0, s)
            shape = shape_now(got("shape"), side, 4 if weekly else 10)
            if shape and answer != U:
                before, answer = answer, _STEP[shape["with"]][answer]
                s += 0.5 if shape["with"] and before != A else -0.5 if not shape["with"] else 0.0
            row.update(word=word, rsi=None if rsi is None else round(rsi), shape=shape)
            s = max(-1.0, min(1.0, s))
        elif q == "reason":
            parts = {}
            for part in ("news", "facts"):
                mine = [v for spec, v in zip(specs, votes) if spec["need"] == part]
                if not mine:
                    continue
                f, a, known = _count(mine)
                if part == "news":
                    parts[part] = (U if not known else F if f and not a else A if a and not f else M, strength(mine))
                else:
                    need, least = (2, 3) if kind == "equity" else (1, 1)
                    parts[part] = (U if known < least else _answer(mine, need), strength(mine))
            known_parts = [p for p in parts.values() if p[0] != U]
            has = {p[0] for p in known_parts}
            answer = U if not known_parts else F if F in has and A not in has else A if A in has and F not in has else M
            s = sum(p[1] for p in known_parts) / len(known_parts) if known_parts else 0.0
            row["parts"] = {k: {"answer": a, "strength": round(x, 2)} for k, (a, x) in parts.items()}
        else:
            need = 1 if q == "crowd" and kind in ("commodity", "forex") else QUESTIONS[q]["need"]
            answer, s = _answer(votes, need), strength(votes)
        if answer == U:
            s = 0.0
        out[q] = {**row, "answer": answer, "strength": round(s, 2)}
        scores.append(s)
    known = sum(out[q]["answer"] != U for q in ask)
    enough = known * 2 >= len(ask)                          # more than half unknown: not enough to judge
    score = round(sum(scores) / len(ask) * 100) if enough else None
    faults = sum(v.get("status") in ("error", "not_read") for q in ask for v in out[q]["votes"])
    return {"v": VERSION, "faults": faults, "side": side, "kind": kind, "trade": trade, "weekly": weekly, "questions": out, "asked": len(ask), "known": known,
            "score": score, "band": None if score is None else next(w for low, w in BANDS if score >= low)}


def votes_for(q: str, side: str, kind: str, aid: str = "") -> list[dict]:
    kinds = {kind} | ({"oil"} if aid in OIL else set())
    return [s for s in QUESTIONS[q]["votes"] if (not s["only"] or kinds & set(s["only"])) and s[side]]


def refs(kind: str, trade: str, aid: str, fund: bool, weekly: bool) -> dict:
    """{(question, vote name): SignalRef} for one asset, both sides (the same readings serve a long and a short)."""
    import signal_library as sl

    out = {}
    for q in asked(kind, trade, aid, fund):
        for s in {x["name"]: x for side in ("long", "short") for x in votes_for(q, side, kind, aid)}.values():
            if s["held"]:
                continue
            d = newest(s["signal"])
            on_week = weekly and not s["daily"]
            tf = "1W" if on_week else "1D"
            params = s["weekly"] if on_week and s["weekly"] else s["params"]
            out[(q, s["name"])] = sl.SignalRef.make(d, tf if tf in d.timeframes else d.timeframes[0], **params)
    return out


def newest(signal_id: str):
    from signal_library.core import REGISTRY

    return REGISTRY.get(signal_id)


def build(ctx, side: str, trade: str, kind: str, *, market_ctx=None, fund: bool = False, weekly: bool = False) -> dict:
    """The case for one asset now. ctx: its DataContext; market_ctx: its market's own (S&P 500 or Bitcoin) for Context."""
    import signal_library as sl
    from signal_library import engine

    want = refs(kind, trade, ctx.asset_id, fund, weekly)
    results = {}
    for (q, name), ref in want.items():
        where = market_ctx if (q, name) == ("context", "Its market's trend") else ctx
        results[(q, name)] = engine.evaluate_one(ref, where) if where is not None else None
    tf = "1W" if weekly else "1D"
    extra = {k: engine.evaluate_one(sl.SignalRef.make(newest(i), tf), ctx) for k, i in
             (("rsi", "rsi.level"), ("bands", "bollinger.position"), ("shape", "shape.classic"), ("relative", "volume.relative"))}
    out = judge(results, side, kind, trade, ctx.asset_id, fund, weekly, extra)
    if "money" in out["questions"] and extra["relative"].status == "ok":
        out["questions"]["money"]["relative_volume"] = round(float(extra["relative"].value), 1)
    return out
