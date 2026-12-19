"""
What a Group or Set looks at, as small icons worked out from its ingredients (no hand tagging), plus the plain
explanations and evidence status of the provided Groups and Sets (agreed plan, Stage A).

Every signal has a category; each category maps to one perspective icon. A part pinned to another asset (or a
market-wide reading) adds 🔭. The same rule works for anyone's own Groups and Sets.
"""

from __future__ import annotations

from i18n import t

import signal_library as sl

# (key, icon, hover) in display order.
ICONS = (
    ("trend", "📈", "Looks at trend"),
    ("stretch", "🎯", "Looks at momentum or stretch"),
    ("volume", "🔊", "Looks at volume"),
    ("structure", "🧱", "Looks at support, resistance or structure"),
    ("volatility", "🌊", "Looks at volatility or regime"),
    ("other", "🔭", "Looks at another asset or the wider market"),
    ("sentiment", "💬", "Looks at sentiment: news or analysts"),
    ("positioning", "🏦", "Looks at positioning or fund flows"),
    ("company", "💼", "Looks at the company: insiders or earnings"),
)
ICON = {k: i for k, i, _ in ICONS}
HOVER = {k: h for k, _, h in ICONS}
CATEGORY = {"trend": "trend", "momentum": "stretch", "volume": "volume", "structure": "structure",
            "regime": "volatility", "sentiment": "sentiment", "positioning": "positioning", "flows": "positioning",
            "company": "company"}

EVIDENCE = {
    "untested": ("🔬", "Evidence: not yet studied. It describes conditions; nobody has checked what usually "
                       "followed them."),
}


# Answers that look at a different thing from their signal's category (13 Dec 2026: the Bollinger Bands signal
# also owns band width and the squeeze, which are volatility, not stretch).
FIELD_CATEGORY = {("bollinger.position", f): "regime" for f in ("band_width", "band_width_percentile", "bands")}


def _fields_read(doc: dict, key: str) -> set:
    """The fields a document's rules read from the member `key`."""
    out, stack = set(), [doc]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if node.get("member") == key and node.get("field"):
                out.add(node["field"])
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return out


def _refs(doc: dict):
    """(signal ref, pinned?, fields its rules read) for every ingredient of a Group or Set document."""
    for m in doc.get("members") or []:
        yield m.get("ref") or {}, False, _fields_read(doc, m.get("key"))
    for g in doc.get("groups") or []:
        pinned = bool(g.get("subject"))
        snap = g.get("snapshot") or {}
        for m in snap.get("members") or []:
            yield m.get("ref") or {}, pinned, _fields_read(snap, m.get("key"))
    for s in doc.get("standalone") or []:
        yield s.get("ref") or {}, bool(s.get("subject")), _fields_read(doc, s.get("key"))


def of_doc(doc: dict | None) -> list[str]:
    """The perspective keys a Group or Set uses, in display order."""
    found = set()
    for ref, pinned, fields in _refs(doc or {}):
        try:
            definition = sl.REGISTRY.get(ref["id"], ref.get("version", 1))
        except Exception:
            continue
        special = {FIELD_CATEGORY[(definition.id, f)] for f in fields if (definition.id, f) in FIELD_CATEGORY}
        plain = not fields or any((definition.id, f) not in FIELD_CATEGORY for f in fields)
        for category in special | ({definition.category} if plain else set()):
            if category in CATEGORY:
                found.add(CATEGORY[category])
        if pinned or str(getattr(definition, "scope", "") or "").startswith("market:"):
            found.add("other")
    if (doc or {}).get("market_context"):
        found.add("other")
    return [k for k, _, _ in ICONS if k in found]


def icons(doc: dict | None) -> str:
    return " ".join(ICON[k] for k in of_doc(doc))


# The same areas in one or two words, as the signal list names its categories.
WORD = {"trend": "Trend", "stretch": "Momentum", "volume": "Volume", "structure": "Structure", "volatility": "Regime",
        "other": "Other assets", "sentiment": "Sentiment", "positioning": "Positioning",
        "company": "Company"}


def chips(doc: dict | None) -> list[dict]:
    """[{icon, hover, key, word}] for screens that draw each icon with its own hover."""
    return [{"icon": ICON[k], "hover": HOVER[k], "key": k, "word": WORD[k]} for k in of_doc(doc)]


# ----------------------------------------------------------------------------------------------- explanations
# For each provided Group (starter alias) and Set (demo key): one line, then what it measures, why traders watch it,
# and what it does not prove. Plain words for someone new to trading.

EXPLAIN = {
    "starter:trend": (
        "Which way prices have been heading over weeks to months.",
        "Price against its 50- and 200-day averages, the Ichimoku cloud and the MACD line, averaged into one number "
        "from −100 (down) to +100 (up).",
        "Many traders prefer to trade in the direction of the bigger trend rather than against it.",
        "A trend describes the past. It can end at any time, and an up trend is not a forecast of further rises."),
    "starter:stretch": (
        "Extended versus its recent range: how far price has run up or down.",
        "RSI, Stochastic, Bollinger position, the price change over 7 candles and the MACD histogram, from −100 (stretched down) to "
        "+100 (stretched up).",
        "Stretched moves often pause or pull back; traders use it to avoid chasing, or to look for dips.",
        "Stretched up is not a reason to sell: in strong trends prices can stay stretched for a long time."),
    "starter:flow": (
        "Whether volume is backing the moves.",
        "On-balance volume and heavy-volume days, from −100 (volume on down days) to +100 (volume on up days).",
        "A move with heavy volume behind it is often seen as more convincing than one on thin trading.",
        "Volume data differs between sources, and some coins report little or none."),
    "starter:trend-confirmation": (
        "Whether different views of the trend agree with each other.",
        "Trend direction on two timeframes, swing structure, momentum direction and regime, with three rules.",
        "Agreement between views makes a trend reading less likely to be a one-off.",
        "All its parts come from price, so agreement is consistency, not independent proof."),
    "starter:reversal-evidence": (
        "Clues that the current move may be running out of steam.",
        "RSI and MACD divergences, structure breaks, support and resistance and Chaikin Money Flow.",
        "Traders look for several clues together before treating a turn as possible.",
        "These clues arrive late by design and are often wrong in strong trends."),
    "demo:agree": (
        "Trend and Flow both Bullish (a teaching example).",
        "Yes when the daily Trend and Flow are both Bullish.",
        "Shows how a Set combines two Groups.",
        "A teaching example only."),
    "demo:entry": (
        "Trend up, not overstretched, news not negative (a teaching example).",
        "Yes when Trend is Bullish, Stretch is not stretched up, and headline sentiment is above −20.",
        "Shows how a Set mixes Groups with a single signal.",
        "A teaching example only."),
    "demo:pullback": (
        "A dip inside an uptrend.",
        "Yes when the daily Trend is +30 or more and the Stretch is −30 or lower.",
        "Buying dips in an uptrend is one of the most common approaches traders use.",
        "Some dips keep going and turn into downtrends; nothing here says which ones."),
    "demo:rally": (
        "A bounce inside a downtrend.",
        "Yes when the daily Trend is −30 or lower and the Stretch is +30 or more.",
        "Traders treat bounces in downtrends with caution: they often fade.",
        "Some bounces turn into new uptrends; nothing here says which ones."),
    "demo:alignment": (
        "The daily and weekly trends agree.",
        "Yes when the daily and the weekly Trend are both Bullish.",
        "A trend seen on two timeframes is often treated as more established.",
        "Weekly readings change slowly, so this can stay Yes after a turn has started."),
    "demo:breakout": (
        "An upward break in the last 3 days on heavy volume.",
        "Yes when price closed through recent structure upwards in the last 3 daily candles and the latest candle "
        "traded at least 1.5 times its usual volume.",
        "Breakouts with heavy volume are a classic setup: the volume suggests real interest behind the move.",
        "Many breakouts fail and fall back. One heavy-volume day can be news or a one-off."),
    "demo:squeeze": (
        "Unusually quiet trading.",
        "Yes when the Bollinger bands are narrower than on 80% of the last 252 daily candles.",
        "Quiet periods often come before bigger moves, so traders watch for the move that follows.",
        "It says nothing about which way the next move will go, or when."),
    "demo:range_low": (
        "Near the bottom of a sideways market.",
        "Yes when the market is ranging (no clear trend) and RSI is 30 or lower or Stochastic %K is 20 or lower.",
        "In sideways markets, traders look to buy near the bottom of the range and sell near the top.",
        "Ranges break. A ranging reading can change to a downtrend just as price looks cheap."),
    "demo:near_support": (
        "Close to a support level in a sideways market.",
        "Yes when the market is ranging and the nearest support zone is within half a typical daily move.",
        "Support zones are prices where falls have stopped before; traders watch how price behaves there.",
        "Support can break, and the zones are estimated from past swings."),
    "demo:btc_filter": (
        "Bitcoin itself is in an uptrend.",
        "Yes when Bitcoin's own daily Trend is Bullish, whatever asset is being looked at.",
        "Most coins tend to move with Bitcoin, so many crypto traders check Bitcoin first. Copy it into your own Sets "
        "as a market filter.",
        "Some coins move on their own news regardless of Bitcoin."),
    "demo:gold_not_crowded": (
        "An uptrend that the speculators have not already piled into.",
        "Yes when the daily Trend is Bullish and speculator positioning (CFTC, weekly) is +59 or under.",
        "When nearly everyone who wanted to buy has bought, a trend has fewer new buyers left; traders like a trend "
        "with room to run.",
        "Positioning is weekly and a few days old, and a crowded trade can stay crowded for months."),
    "demo:oil_tight_supply": (
        "An uptrend while US stocks are running low.",
        "Yes when the daily Trend is Bullish and US stocks (EIA, weekly) are below the 5-year normal for that week.",
        "Low stocks mean less spare supply, which can support prices; energy traders watch the weekly report.",
        "US stocks are one part of a world market, and a single week's report can swing."),
    "demo:fx_rates_behind": (
        "A currency uptrend with the interest rates moving its way.",
        "Yes when the daily Trend is Bullish and the rate gap between the two currencies has widened in the pair's "
        "favour over 3 months.",
        "Money tends to flow toward the currency that pays more, so many forex traders check that rates agree with "
        "the trend.",
        "Rate expectations move before the rates themselves, and the data is monthly for some currencies."),
    "demo:overextended": (
        "Price has run far up within its recent range.",
        "Yes when the Stretch is +50 or more.",
        "A caution against chasing: buying after a big run often means buying near a short-term top.",
        "It is not a signal to sell; strong trends can stay overextended for weeks."),
    "demo:sonar_long": (
        "A 4-hour checklist for a long, all at once.",
        "Yes when Stoch RSI turned up from oversold in the last 2 candles, WaveTrend turned up from oversold (the big "
        "green Sonar dot) in the last 3, the wave is rising and there was no yellow cross in the last 3.",
        "Several readings agreeing at a turn is what many traders look for by eye; written as a Set it can be tested on "
        "history.",
        "It is one trader's way of reading a chart, built from recreations of a paid indicator. Untested until you "
        "run it on history."),
    "demo:sonar_short": (
        "A 4-hour checklist for a short, all at once.",
        "Yes when Stoch RSI turned down from overbought in the last 2 candles, WaveTrend turned down from overbought "
        "(the big red Sonar dot) in the last 3 and the wave is falling.",
        "The mirror of the long checklist: momentum turning down from a stretched high, confirmed by the wave.",
        "Short setups in a rising market often fail. Untested until you run it on history."),
}


def _funnel_explanations():
    import funnel_templates

    return funnel_templates.explanations()


EXPLAIN.update(_funnel_explanations())


# ----------------------------------------------------------------------------------------------- what followed
# Results of the "What followed" study (what_followed.py, run in CI on saved prices before the hold-out). A result
# counts only for the exact Set it was worked out for: change the Set and it goes back to "not yet studied".

RESULTS_FILE = "data/what_followed.json"
VERDICT_MARK = {
    "Too few to judge": ("🔬", "What followed: too few past Yes moments to judge."),
    "No clear difference": ("⚖️", "What followed: no clear difference from comparable days."),
    "Some difference, not established": ("〰️", "What followed: some difference from comparable days, not "
                                                "established."),
    "Consistent difference": ("🧭", "What followed: a consistent difference from comparable days, in the past. "
                                    "Not a forecast."),
}
FILTER_MARK = ("🔗", "A filter for other Sets: it is not studied on its own.")
TYPICAL = ("A typical move is the asset's average daily range over the 20 candles before the Yes, so Bitcoin and "
           "Apple can be compared.")
_results: dict = {}


def results() -> dict:
    if "data" not in _results:
        import json
        from pathlib import Path

        try:
            _results["data"] = json.loads((Path(__file__).resolve().parent / RESULTS_FILE).read_text())
        except Exception:
            _results["data"] = {}
    return _results["data"]


_shared: dict = {"rows": {}, "at": 0.0}
STUDY_TTL = 300


def load_studies(supabase, force: bool = False) -> None:
    """Finished studies of people's own Sets (table set_studies), shared by Set logic and kept for 5 minutes."""
    import time

    if not force and time.time() - _shared["at"] < STUDY_TTL:
        return
    _shared["at"] = time.time()
    try:
        rows = (supabase.table("set_studies").select("set_hash, result").eq("status", "done").limit(2000)
                .execute().data or [])
    except Exception:
        return
    out = {}
    for r in rows:
        res = r.get("result") or {}
        s = (res.get("sets") or {}).get(r["set_hash"])
        if s:
            out[r["set_hash"]] = dict(s, start=res.get("start"), through=res.get("through"))
    _shared["rows"] = out


def study_for(doc: dict | None, key: str | None = None, direction: str = "long", chart: str | None = None) -> dict | None:
    """The study of this exact Set, or None (not studied, or the Set changed since). A Set with settings is looked up
    by its settled document for the side and chart (a short never shows the long side's study; code review,
    19 Dec 2026)."""
    if not doc:
        return None
    import what_followed
    from signal_groups import settings as st

    try:
        if st.has_settings(doc, "set"):
            if direction not in st.DIRECTIONS:
                return None
            doc = st.settle_set(doc, chart, direction, "crypto" if not any(
                (g.get("subject") or {}).get("benchmark") for g in doc.get("groups") or []) else "equity")
        h = what_followed.logic_hash(doc)
    except Exception:
        return None
    sets = results().get("sets") or {}
    if key and key in sets and sets[key].get("hash") == h:
        return sets[key]
    found = next((s for s in sets.values() if s.get("hash") == h), None)
    return found or _shared["rows"].get(h)


def evidence(doc: dict | None, key: str | None = None, direction: str = "long", chart: str | None = None) -> tuple[str, str]:
    s = study_for(doc, key, direction, chart)
    if s is None:
        return EVIDENCE["untested"]
    if s.get("type") == "filter":
        return FILTER_MARK
    return VERDICT_MARK.get(s.get("verdict"), EVIDENCE["untested"])


def _month(day: str) -> str:
    import pandas as pd

    return pd.Timestamp(day).strftime("%b %Y")


def _signed(v: float) -> str:
    return f"{v:+.1f}"


def followed_card(doc: dict | None, key: str | None = None) -> dict | None:
    """{title, lines, verdict, note} in plain words, or None when this Set has not been studied."""
    s = study_for(doc, key)
    if s is None:
        return None
    if s.get("type") == "filter":
        return {"title": "What followed", "lines": [], "verdict": None, "note": FILTER_MARK[1]}
    data = results()
    title = "What followed"
    lines = []
    if s.get("episodes"):
        start = s.get("start") or data.get("start") or s["first"]
        through = s.get("through") or data.get("through") or s["last"]
        title += f" · {_month(start)} to {_month(through)}"
        if s.get("coin_assets") is not None:
            lines.append(t('Studied on {s_coin_assets} major coins and {s_share_assets} large US equities.', s_coin_assets=s['coin_assets'], s_share_assets=s['share_assets']))
        sp = s.get("spread") or {}
        if sp.get("days"):
            lines.append(f"Turned Yes {s['episodes']:,} separate times, on {sp['days']:,} different days in "
                         f"{s['weeks']:,} different weeks"
                         + (f"; the busiest week holds {sp['top_week_share']:.0%} of them." if sp.get("top_week_share", 0)
                            >= 0.05 else "."))
        else:
            lines.append(t('Turned Yes {s_episodes:,} separate times, in {s_weeks:,} different weeks.', s_episodes=s['episodes'], s_weeks=s['weeks']))
        n = s["plain"]
        if s["type"] == "neutral":
            lines.append(t('Size of the move after 10 daily candles, either way: {n_size:.1f} typical moves on average (comparable days {n_size_usual:.1f}).', n_size=n['size'], n_size_usual=n['size_usual']))
        else:
            lines.append(t('Rose a typical move before falling one: {n_gain_first:.0%} of the time (comparable days {n_gain_first_usual:.0%}); fell one first: {n_loss_first:.0%} ({n_loss_first_usual:.0%}).', n_gain_first=n['gain_first'], n_gain_first_usual=n['gain_first_usual'], n_loss_first=n['loss_first'], n_loss_first_usual=n['loss_first_usual']))
            lines.append(t('After 10 daily candles: {signed_n_move} typical moves on average (comparable days {signed_n_move_usual}); finished higher {n_higher:.0%} of the time ({n_higher_usual:.0%}).', signed_n_move=_signed(n['move']), signed_n_move_usual=_signed(n['move_usual']), n_higher=n['higher'], n_higher_usual=n['higher_usual']))
        top = s.get("top_assets") or []
        if top and top[0][1] >= 0.1:
            lines.append(f"From {s['coins']:,} coin and {s['shares']:,} equity episodes; most from "
                         + ", ".join(f"{a.replace('-USD', '')} {v:.0%}" for a, v in top) + ".")
        else:
            lines.append(t('From {s_coins:,} coin and {s_shares:,} equity episodes, spread across assets (none above {max_v_for_v_in_top_or_0:.0%}).', s_coins=s['coins'], s_shares=s['shares'], max_v_for_v_in_top_or_0=max([v for _, v in top] or [0])))
        m = s.get("rests_on")
        test = ((s.get("tests") or {}).get(m) or {}) if m else {}
        cons = test.get("consistency") or {}
        if m and test.get("estimate") is not None:
            better = test["estimate"] > 0
            if m == "size":
                short = "bigger" if better else "smaller"
                lines.insert(0, f"In short: after it turned Yes, moves were a little {short} than on comparable days.")
            else:
                short = "better" if better else "worse"
                lines.insert(0, f"In short: after it turned Yes, price did a little {short} than on comparable days.")
        if m and cons.get("checked"):
            periods = [c for c in cons["checked"] if c not in ("coins", "shares")]
            same = [c for c in cons["same_way"] if c in periods]
            markets = [c for c in ("coins", "shares") if c in cons["checked"]]
            both = all(c in cons["same_way"] for c in markets)
            lines.append(f"That difference pointed the same way in {len(same)} of {len(periods)} periods"
                         + (", and in both coins and equities." if markets and both else
                            ", but not in both coins and equities." if markets else "."))
    else:
        lines.append(t("It has not turned Yes often enough in the saved history to study."))
    out = {"title": title, "lines": lines, "verdict": s.get("verdict"),
           "note": "Past patterns, measured from the close after each Yes, before costs. Not a forecast. " + TYPICAL}
    out.update(breakdown(s))
    return out


PART_NAMES = {"coins": "🪙 Coins", "equities": "🏛️ Equities"}


def _numbers(n: dict | None, kind: str) -> str:
    """The plain numbers in one short line."""
    if not n:
        return "too few to compare"
    if kind == "neutral":
        return f"moved {n['size']:.1f} typical moves either way (usual {n['size_usual']:.1f})"
    return (f"rose first {n['gain_first']:.0%} (usual {n['gain_first_usual']:.0%}), fell first {n['loss_first']:.0%} "
            f"({n['loss_first_usual']:.0%}), after 10 candles {_signed(n['move'])} ({_signed(n['move_usual'])})")


def breakdown(s: dict) -> dict:
    """The parts of a study under its verdict (decided 10 Nov): coins and equities, the coins-versus-equities
    comparison, the three periods, asset by asset with one luck line, and the study history. Numbers only where a
    verdict is not earned; no marks on single assets."""
    kind = s.get("type") or "directional"
    out: dict = {}
    parts = []
    for name, p in (s.get("parts") or {}).items():
        head = t('{part_names_get_name_name} ({p_get_assets_0} assets): {p_episodes:,} episodes in {p_weeks:,} weeks', part_names_get_name_name=PART_NAMES.get(name, name), p_get_assets_0=p.get('assets', 0), p_episodes=p['episodes'], p_weeks=p['weeks'])
        verdict = p.get("verdict")
        if verdict:
            head += f" · {VERDICT_MARK.get(verdict, ('', ''))[0]} {verdict}".replace("  ", " ")
        parts.append({"name": name, "verdict": verdict, "line": head + ". " + _numbers(p.get("plain"), kind).capitalize()
                      + "."})
    if parts:
        out["parts"] = parts
        c = s.get("compare")
        if c and c.get("differ"):
            if kind == "neutral":
                how = "bigger" if c["estimate"] > 0 else "smaller"
                what = f"moves after coins' Yes were {how} than after equities'"
            else:
                how = "better" if c["estimate"] > 0 else "worse"
                what = f"price did {how} after coins' Yes than after equities'"
            out["compare"] = t('Coins and equities clearly differ here: {what}, by more than luck usually gives.', what=what)
        elif c:
            out["compare"] = t("Coins and equities: no clear difference between them.")
        else:
            out["compare"] = t("Coins and equities can't be compared yet: one has too few weeks of episodes.")
        if not any(p.get("verdict") and p["verdict"] != VERDICTS_FEW for p in parts):
            out["parts_note"] = (t("Same method, fewer episodes each. A part can look different by luck, so these are "
                                 "numbers to read, not verdicts."))
    if s.get("periods"):
        out["periods"] = [{"Period": p["name"], "Episodes": p["episodes"], "What followed": _numbers(p.get("plain"),
                                                                                                    kind)}
                          for p in s["periods"]]
    rows = s.get("per_asset") or []
    if rows:
        table = [{"Asset": r["asset"].replace("-USD", ""), "Episodes": r["episodes"],
                  "What followed": _numbers(r.get("plain"), kind)} for r in rows]
        lk = s.get("luck")
        if lk:
            line = (f"{lk['unusual']} of the {lk['checked']} assets with enough episodes look unusual for this Set; "
                    f"luck alone typically makes about {lk['chance']} look this way (up to {lk['chance_high']}).")
        else:
            line = t("Too few assets have enough episodes for a luck check.")
        out["assets"] = {"line": line, "rows": table,
                         "note": (t("A guide only, in name order. An asset that looks unusual is a place to look closer, "
                                  "not proof that the Set works on it: with many assets, some always look unusual."))}
    if s.get("episodes"):
        out["history"] = (t("Studied once, on every studied asset and year. Choosing assets or years isn't offered, so "
                          "a lucky slice can't be picked out."))
    return out


VERDICTS_FEW = "Too few to judge"


def explain(key: str) -> dict | None:
    """{line, measures, why, not_proven, evidence: (icon, words)} for a provided Group or Set, else None."""
    if key not in EXPLAIN:
        return None
    line, measures, why, not_proven = EXPLAIN[key]
    return {"line": line, "measures": measures, "why": why, "not_proven": not_proven,
            "evidence": EVIDENCE["untested"]}


# ----------------------------------------------------------------------------------------------- data completeness

DATA = {"Complete": ("●", "Data complete"), "Partial": ("◐", "Some data missing"), "None": ("○", "No data")}


def data_mark(available: str | None) -> tuple[str, str]:
    """(icon, words) for a Prism row's availability ("Complete", "Partial…", "None…")."""
    word = str(available or "")
    for k, v in DATA.items():
        if word.startswith(k):
            return v
    return ("◐", word or t("Data completeness unknown"))
