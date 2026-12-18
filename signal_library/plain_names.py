"""Plain names for every signal reading and label value the editors show (18 Dec 2026, approved with the Groups page
changes): "To opening range high (%)" for to_or_high_pct, "Market closed" for between_sessions. Word rules cover
most names; OVERRIDES name the ones the rules can't say well. Display only: rules and saved Groups keep the codes.
"""

from __future__ import annotations

import re

# whole-field names that the word rules can't say well (signal id, field) or field alone
OVERRIDES = {
    ("levels.session", "open"): "Today's open",
    ("levels.session", "prior_high"): "Prior day's high",
    ("levels.session", "prior_low"): "Prior day's low",
    ("levels.session", "prior_close"): "Prior day's close",
    ("levels.session", "gap_pct"): "Gap (%)",
    ("levels.session", "gap_atr"): "Gap (daily moves)",
    ("levels.session", "position_prior"): "Close vs prior day's range",
    ("levels.session", "or_state"): "Opening range state",
    ("levels.session", "or_break"): "Opening range break",
    ("levels.session", "to_prior_close_pct"): "To prior close (%)",
    ("levels.session", "to_prior_close_atr"): "To prior close (moves)",
    ("breakout.channel", "to_high_pct"): "To channel high (%)",
    ("breakout.channel", "to_low_pct"): "To channel low (%)",
    ("breakout.channel", "to_high_atr"): "To channel high (moves)",
    ("breakout.channel", "to_low_atr"): "To channel low (moves)",
    ("breakout.channel", "fresh_break_up"): "Fresh break up",
    ("breakout.channel", "fresh_break_down"): "Fresh break down",
    ("ichimoku.position", "tenkan"): "Tenkan (conversion line)",
    ("ichimoku.position", "kijun"): "Kijun (base line)",
    ("ichimoku.position", "span_a"): "Cloud span A",
    ("ichimoku.position", "span_b"): "Cloud span B",
    ("osc.wavetrend", "wt1"): "WaveTrend fast line",
    ("osc.wavetrend", "wt2"): "WaveTrend slow line",
    ("osc.stoch_rsi", "k"): "%K line",
    ("osc.stoch_rsi", "d"): "%D line",
    ("stochastic.level", "k"): "%K line",
    ("stochastic.level", "d"): "%D line",
    ("regime.state", "di_direction"): "DI direction",
    ("level.volume_profile", "poc"): "Point of control",
    ("level.volume_profile", "at_poc"): "At the point of control",
    ("level.volume_profile", "poc_side"): "Side of the point of control",
    ("mtf.alignment", "timeframes.0.trend"): "Trend on the first timeframe",
    ("mtf.alignment", "timeframes.0.momentum"): "Momentum on the first timeframe",
    ("mtf.alignment", "trend_counts.up"): "Timeframes trending up",
    ("mtf.alignment", "trend_counts.down"): "Timeframes trending down",
    ("mtf.alignment", "trend_counts.mixed"): "Timeframes mixed",
    ("levels.session", "or_break_ago"): "Opening range break: how long ago",
    "standard_score": "Standard score",
    "atr": "ATR (average move)", "atr_pct": "ATR (% of price)", "atr_pct_percentile": "ATR percentile",
    "change_1m": "1-month change (%)", "change_3m": "3-month change (%)", "change_6m": "6-month change (%)",
    "change_12m": "12-month change (%)", "change_7d": "7-day change", "above_200_average": "Above its 200-day average",
    "age_days": "Age (days)", "age_hours": "Age (hours)", "window_hours": "Window (hours)",
    "histogram_quarter_atr": "Histogram (quarter moves)", "tenkan_kijun_gap_atr": "Tenkan–Kijun gap (moves)",
    "adx_change_5": "ADX change over 5 candles", "long_short_ratio": "Long/short ratio",
    "long_short_ratio_change": "Long/short ratio change", "put_call_ratio": "Put/call ratio",
    "vs_normal_pct": "Against normal (%)", "obv_average_20": "OBV 20-candle average",
    "crossed_up_recent": "Crossed up recently", "crossed_down_recent": "Crossed down recently",
    "move_x_usual": "Move (times the usual)",
    "": "Value",
}

# word by word: codes and short forms in plain words
WORDS = {
    "pct": "(%)", "atr": "(moves)", "usd": "(US$)", "oi": "of open interest", "vs": "vs", "or": "opening range",
    "52w": "52-week", "10m": "10-month", "1m": "1-month", "3m": "3-month", "6m": "6-month", "12m": "12-month",
    "7d": "7-day", "adx": "ADX", "di": "DI", "mfi": "MFI", "obv": "OBV", "rsi": "RSI", "vwap": "VWAP", "poc": "point of control",
    "cpi": "CPI", "fed": "Fed", "macd": "MACD", "wt1": "WaveTrend fast line", "wt2": "WaveTrend slow line",
    "k": "%K", "d": "%D", "fvg": "fair value gap",
}
UNITS = {"(%)", "(moves)", "(US$)"}

# label values: (signal id, field, value) or (field, value) or value
LABEL_OVERRIDES = {
    ("levels.session", "or_state", "between_sessions"): "Market closed",
    ("levels.session", "or_state", "none"): "No range here",
    ("levels.session", "or_state", "ready"): "Formed",
    ("levels.session", "or_state", "not_started"): "Not started yet",
    "above_value": "Above the value area", "below_value": "Below the value area", "in_value": "In the value area",
    "fast_above": "Fast above slow", "fast_below": "Fast below slow",
    "before_open": "Before the open", "after_close": "After the close", "during_session": "During the session",
    "very_high": "Very high", "very_low": "Very low",
    "regular_bullish": "Regular bullish", "regular_bearish": "Regular bearish",
    "hidden_bullish": "Hidden bullish", "hidden_bearish": "Hidden bearish",
    "choch_up": "CHoCH up", "choch_down": "CHoCH down", "bos_up": "BOS up", "bos_down": "BOS down",
    "cpi": "CPI", "fed": "Fed", "jobs": "Jobs report",
}


def field_name(signal_id: str, field: str) -> str:
    """The plain name of one reading of a signal."""
    for key in ((signal_id, field), field):
        if key in OVERRIDES:
            return OVERRIDES[key]
    path = field.removesuffix("_ago")
    head = ""
    m = re.match(r"^(\w+)\.(?:\*|0)\.(.+)$", path)    # a list: "support.0.distance_pct" = the nearest support
    if m:
        head, path = m.group(1), m.group(2)
    words = path.replace(".", "_").split("_")
    to = words[:1] == ["to"]
    out, units = [], []
    for w in words[1:] if to else words:
        word = WORDS.get(w, w)
        (units if word in UNITS else out).append(word)
    text = " ".join(out + units).replace("head shoulders", "head and shoulders").replace("Head shoulders", "Head and shoulders")
    if to:
        text = "To " + text
    if head:
        text = f"Nearest {head}: {text}"
    return text[:1].upper() + text[1:]


def label_word(signal_id: str, field: str, value: str) -> str:
    """The plain word for one label value of a reading."""
    for key in ((signal_id, field, value), (field, value), value):
        if key in LABEL_OVERRIDES:
            return LABEL_OVERRIDES[key]
    text = str(value).replace("_", " ")
    return text[:1].upper() + text[1:]
