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
LATEST = {"dates.earnings": 2, "tides.storm": 3, "dates.rate_decision": 2, "momentum.twelve_month": 2}       # pinned signal versions (quant review: v1 has known faults)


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
    doc["question"] = candle_question(word)
    return doc


def candle_question(word: str) -> str:
    """Trend's question on other candles: its averages are 50 and 200 candles, not days (18 Dec 2026, UI review)."""
    return f"On {word} candles, is price above or below its 50- and 200-candle levels, and by how much?"


def new_groups() -> dict[str, tuple[str, dict]]:
    out = {}
    for tf, word in (("4h", "4-hour"), ("1h", "1-hour")):
        b = trend_on(tf, word)
        out[f"starter:trend-{tf}"] = (b["name"], b)

    # 19 Dec 2026 (settings model, approved): the 10-month trend, read at the month-end close (Faber 2007 with the
    # 12-month change from the same close, Moskowitz-Ooi-Pedersen 2012). "Weakening" is its own rule, not the catch-all.
    out["starter:long-term-trend"] = ("Long-term trend (10-month)", body(
        "Long-term trend (10-month)",
        "At the last month-end, was price up over 12 months, and above its 10-month average?",
        [cond("ltm", "12-month momentum", ref("momentum.twelve_month", "1D", skip="0"))],
        outcomes([("uptrend", "Uptrend", ALL(f("ltm", "month_end_direction", eq="up"),
                                             f("ltm", "month_end_above_10m_average", eq=True))),
                  ("downtrend", "Downtrend", ALL(f("ltm", "month_end_direction", eq="down"),
                                                 f("ltm", "month_end_above_10m_average", eq=False))),
                  ("recovering", "Recovering", ALL(f("ltm", "month_end_direction", eq="down"),
                                                   f("ltm", "month_end_above_10m_average", eq=True))),
                  ("weakening", "Weakening", ALL(f("ltm", "month_end_direction", eq="up"),
                                                 f("ltm", "month_end_above_10m_average", eq=False)))],
                 "flat", "Flat"),
        "The trend followers' monthly check. It changes only at a month-end, so it is slow by design."))

    out["starter:pullback-rsi2"] = ("Short-term pullback (RSI 2)", body(
        "Short-term pullback (RSI 2)",
        "Has price dipped hard for a day or two inside a long-term uptrend (or popped inside a downtrend)?",
        [cond("rsi2", "RSI (2)", ref("rsi.level", "1D", length=2)),
         cond("sma200", "200-day average (SMA)", ref("ma.line", "1D", kind="SMA", length=200))],
        outcomes([("dip_up", "Dip in an uptrend", ALL(f("rsi2", "rsi", lte=10), f("sma200", "position", eq="above"))),
                  ("pop_down", "Bounce in a downtrend",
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
        [cond("w52", "52-week", ref("breakout.channel", "1D", length="52w")),
         cond("d55", "55-day", ref("breakout.channel", "1D", length=55))],
        # 19 Dec 2026 (settings model, quant review): "New low since listing" added so every low mirrors its high
        outcomes([("listing_high", "New high since listing",
                   ALL(f("w52", "fresh_break_up", eq=True), f("w52", "since_listing", eq=True))),
                  ("listing_low", "New low since listing",
                   ALL(f("w52", "fresh_break_down", eq=True), f("w52", "since_listing", eq=True))),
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
        # 18 Dec 2026 (trader review, Angus agreed): a rate decision on its day joins "today", and rate decisions are
        # warned of the day before like CPI and jobs (2 days was on a third of weekdays and hid a closer CPI)
        outcomes([("today", "Event today",
                   ANY(f("macro", "released_today", eq=True), f("rates", "days_to_decision", lte=0))),
                  ("tomorrow", "Event tomorrow",
                   ANY(f("macro", "days_to_cpi", lte=1), f("macro", "days_to_jobs", lte=1),
                       f("rates", "days_to_decision", lte=1)))], "clear", "Clear"),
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
        # 19 Dec 2026 (settings model): "Crossed both ways" first and "Below VWAP" an explicit rule, so the labels
        # mirror exactly and the catch-all is never a mirror
        outcomes([("crossed_both", "Crossed both ways",
                   ALL(f("vwap", "crossed_up_recent", eq=True), f("vwap", "crossed_down_recent", eq=True))),
                  ("reclaimed", "Reclaimed VWAP", f("vwap", "crossed_up_recent", eq=True)),
                  ("lost", "Lost VWAP", f("vwap", "crossed_down_recent", eq=True)),
                  ("at", "At VWAP", ALL(f("vwap", "distance_atr", gte=-0.25), f("vwap", "distance_atr", lte=0.25))),
                  ("above", "Above VWAP", f("vwap", "position", eq="above")),
                  ("below", "Below VWAP", f("vwap", "position", eq="below"))], "none", "None"),
        "The intraday reference big traders use. Not for forex (no volume)."))

    out["starter:opening-range"] = ("Opening range breakout", body(
        "Opening range breakout", "Has price closed outside the first 30 minutes' range today, and has the break held?",
        [cond("orb", "Session levels", ref("levels.session", "15m"))],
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


# ----------------------------------------------------------------------------------------------- About this Group

def about(doc: dict) -> dict:
    """What the Groups page shows above the editor for a provided Group (18 Dec 2026, approved page): its question,
    where it works, its labels in order, the provided Sets that use it, and why it's provided."""
    import lattice_editor as le
    import market_fit
    import prism
    import signal_groups as sg

    # matched by content without the name: the Open list shows a provided Group under its short name ("Trend"),
    # the Sets embed it under its full one ("Trend (with labels)")
    same = lambda body: sg.content_sha256({**body, "name": ""})
    sha = same(doc)
    # [name, key]: each opens that Set in Canvas (20 Dec 2026, Angus: "make these links")
    feeds = sorted({(body["name"], key) for key, body in prism.demo_sets().items()
                    for g in body.get("groups") or [] if same(g.get("snapshot") or {}) == sha})
    alias = next((a for a, (_n, b) in prism.provided_groups().items() if same(b) == sha), None)
    style, rules, why, note = ABOUT.get(alias, ("", None, doc.get("purpose") or "", ""))
    if rules is None:                       # not one of the 24 (an older starter): its rules as the editor says them
        model, _ = le.from_document(doc)
        rules = [r["label"] for r in (model or {}).get("rules") or []]
    return {"question": doc.get("question") or "", "fit": market_fit.group_fit(doc), "rules": list(rules),
            "feeds": [list(f) for f in feeds], "why": why, "note": note, "style": style}


def group_key(snapshot: dict) -> str | None:
    """The Canvas key that opens a provided Group (as the Open list has it), matched by content without the name;
    None for a Group that isn't one of MarketNavi's."""
    import lattice_view as lv
    import signal_groups as sg

    sha = sg.content_sha256({**(snapshot or {}), "name": ""})
    return next((f"starter:{alias}" for alias, _n, doc in lv.provided_groups()
                 if sg.content_sha256({**doc, "name": ""}) == sha), None)


# The approved About texts (mock-up v7, 18 Dec 2026): alias -> (style, labels in plain words, why, note)
ABOUT = {
    'starter:trend': ('Swing', ['Bullish: score +30 or more', 'Bearish: score −30 or less', 'Otherwise Neutral'],
        'The medium trend that swing trades sit inside. One Group for every chart since 19 Dec 2026: daily by default, also weekly, 4-hour and 1-hour (the chart is a setting).',
        'Calls a bear-market rally Bullish for a few weeks (SPY, November 2022). Said in its description.'),
    'starter:trend-weekly': ('Position', ['Bullish: score +30 or more', 'Bearish: score −30 or less', 'Otherwise Neutral'],
        'The slow trend for position trades. Unchanged.',
        ''),
    'starter:stretch': ('Swing', ['Stretched up: score +50 or more', 'Stretched down: score −50 or less', 'Otherwise Normal'],
        'The 1 to 4 week stretch. Unchanged, as agreed.',
        'Reads Stretched up on about a third of share days, too often for the word. A recalibration is recommended, only if you agree.'),
    'starter:flow': ('Swing', ['Buying: score +30 or more', 'Selling: score −30 or less', 'Otherwise Neutral'],
        'Volume behind the move. Unchanged, name kept.',
        ''),
    'starter:breakout': ('Swing', ['Both ways: an up and a down break', 'Turned up: a CHoCH up (first break against the trend)', 'Broke up: a BOS up (with the trend)', 'Turned down', 'Broke down', 'Otherwise No break'],
        '“Has structure just changed?” A reversal Set wants Turned up; a continuation Set wants Broke up. Daily by default, also 4-hour and 1-hour, always the last 3 candles.',
        ''),
    'starter:recent-breaks-4h-bullish': ('Day', ['Turned up (CHoCH)', 'Broke up (BOS)', 'Otherwise None'],
        'The same question for day traders.',
        'On shares the two 4-hour candles of a day are unequal (4 h and 2.5 h).'),
    'starter:recent-breaks-4h-bearish': ('Day', ['Turned down (CHoCH)', 'Broke down (BOS)', 'Otherwise None'],
        'The mirror of the one above.',
        ''),
    'starter:recent-rsi-1h-bullish': ('Day', ['Regular (a possible turn)', 'Hidden (the trend going on)', 'Otherwise None'],
        'Regular and hidden mean opposite things, so they get their own labels.',
        ''),
    'starter:recent-rsi-1h-bearish': ('Day', ['Regular', 'Hidden', 'Otherwise None'],
        'The mirror of the one above.',
        ''),
    'starter:wavetrend-bullish': ('Day', ['2+ timeframes', '1 timeframe', 'Otherwise None'],
        "Replaces three of today's six. Shares count 3 charts (they have no 12-hour candles), the rest 4.",
        'Weekly left out: it needs 18 months of history, so every younger asset would read Unknown. 1-hour and 4-hour often see the same swing.'),
    'starter:wavetrend-bearish': ('Day', ['2+ timeframes', '1 timeframe', 'Otherwise None'],
        'Replaces the other three.',
        ''),
    'starter:trend-4h': ('Day', ['Bullish: score +30 or more', 'Bearish: score −30 or less', 'Otherwise Neutral'],
        'Day traders trade with the intraday trend. One recipe, so “Trend” means the same everywhere.',
        "Checked on crypto: its spread matches the daily within about 10%. Shares, forex and commodities can't be checked before 2027 (no intraday history before the hold-out). On shares it is close to the daily Trend."),
    'starter:trend-1h': ('Day', ['Bullish: score +30 or more', 'Bearish: score −30 or less', 'Otherwise Neutral'],
        'The fastest trend view.',
        'Checked on crypto only, as above.'),
    'starter:pullback-rsi2': ('Swing', ['Dip in an uptrend: RSI(2) 10 or less, close above the 200-day', 'Bounce in a downtrend: RSI(2) 90 or more, close below it', 'Otherwise None'],
        'The classic 2 to 5 day entry (Connors). Fires on 3 to 8% of days.',
        'The short side has little edge in shares: it is tested like the long side and provided only where it holds up after costs.'),
    'starter:volatility': ('Swing', ['Expanded: daily move at its 80th percentile or above', 'Squeeze: band width compressed (below its 20th percentile)', 'Otherwise Normal'],
        'Breakouts from quiet markets work better; Expanded warns to cut size. Read Expanded in March 2020, June 2022 and August 2024.',
        ''),
    'starter:highs-lows': ('Position', ['New high since listing (under a year old)', 'New low since listing', 'New 52-week high: the first close above it after 20 days without one, in the last 3 days', 'New 52-week low', 'New 55-day high', 'New 55-day low', 'Near 52-week high: within 3 daily moves', 'Otherwise None'],
        "The momentum trader's levels. Re-breaks no longer count: SPY makes 1 to 3 fresh 52-week highs a year, not 20.",
        ''),
    'starter:relative-strength': ('Position', ['Stronger: both up', 'Weaker: both down', 'Otherwise Mixed'],
        'Leaders tend to keep leading.',
        'Bitcoin, SPY and the S&P 500 funds are skipped (they are the benchmark), never Unknown.'),
    'starter:earnings-risk': ('Swing', ['Earnings due: within 10 days, or overdue', 'Just reported: today or yesterday', 'Otherwise Clear'],
        "“Don't open a swing trade into earnings.” Past estimates were within a week 94% of the time; 10 days covers them.",
        'Split from Event risk: one label hid the other. Funds and shares outside the S&P 500 are skipped.'),
    'starter:event-risk': ('Day', ['Event today: a release or rate decision', 'Event tomorrow', 'Otherwise Clear'],
        "“Don't trade into CPI, the jobs report or a rate decision.”",
        "Today and tomorrow are the New York day for US shares, the exchange's day for shares listed abroad, and the "
        "UTC day for crypto, forex and commodities. "
        "CPI and jobs come out at 08:30 New York, the Fed decides at 14:00 New York. "
        'Nothing yet for oil reports, OPEC or crop reports, or non-US inflation.'),
    'starter:crypto-flush': ('Day', ['Both sides flushed', 'Longs flushed, held (price back above)', 'Longs flushed', 'Shorts squeezed, faded', 'Shorts squeezed', 'Otherwise None'],
        "The crypto day trader's reversal after a cascade.",
        "Our liquidation records start this month, so it can't be tested yet."),
    'starter:session-vwap': ('Day', ['Crossed both ways: up and down in the last 2 candles', 'Reclaimed VWAP: crossed up in the last 2 candles', 'Lost VWAP', 'At VWAP: within a quarter of a move', 'Above VWAP', 'Below VWAP', 'Otherwise None'],
        'The intraday reference big traders use.',
        ''),
    'starter:opening-range': ('Day', ['No opening range (not formed yet, market closed, or none here)', 'Failed up: broke up, now back inside', 'Broke up', 'Failed down', 'Broke down', 'Otherwise Inside range'],
        'The classic day-trading entry, and its failed version, a setup in its own right.',
        'Gold and silver: range from 08:30 New York (their opens fall between candles). Crypto: from 00:00 UTC, a convention. Volume is checked in the Set, not here.'),
    'starter:gap-prior-day': ('Day', ['Gap up, above range: gap of half a daily move or more', 'Gap down, below range', 'Above prior range', 'Below prior range', 'Otherwise Inside prior range'],
        "A day trader's first question each morning (trader review).",
        ''),
    'starter:long-term-trend': ('Position', ['Uptrend: up over 12 months and above its 10-month average, at the last month-end', 'Downtrend: down over 12 months and below it', 'Recovering: down over 12 months, back above it', 'Weakening: up over 12 months, now below it', 'Otherwise Flat'],
        "The trend followers' monthly check (Faber; Moskowitz, Ooi and Pedersen). Both parts read the same month-end close.",
        'Changes only at a month-end, so it is slow by design. Commodities: not enough data yet (futures rolls).'),
    'starter:recent-rsi': ('Day', ['Both ways', 'Regular bullish (a possible turn up)', 'Hidden bullish (the uptrend going on)', 'Regular bearish', 'Hidden bearish', 'Otherwise None'],
        'Regular and hidden mean opposite things, so they get their own labels. 1-hour by default, also 4-hour and daily.',
        'Checked on real prices on every chart (19 Dec 2026). A divergence is a reading, not a forecast.'),
    'starter:wavetrend': ('Day', ['2+ charts', '1 chart', 'Otherwise None'],
        "Counts the daily, 12-hour, 4-hour and 1-hour charts in the trade's direction (shares count 3: no 12-hour candles). Without a direction, both counts are shown.",
        '1-hour and 4-hour often see the same swing: 2+ is agreement, not independent proof.'),
    'starter:trending-ranging': ('Swing', ['Trending up', 'Trending down', 'Trending', 'Ranging', 'Otherwise Changing'],
        'Tells a member when to use pullback and VWAP fades and when to use breakouts (trader review). Forex majors range most of the time.',
        ''),
}
