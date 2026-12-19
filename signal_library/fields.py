"""Field descriptions (docs/design/lattice_prism.md §4.3, extension E3).

For each described signal (id@version): every readable field path of its value, its type, its unit and, where the
calculation fixes it, its range. A path of "" means the value itself. A list index is written "*"
("support.*.distance_atr" describes "support.0.distance_atr").

This table documents existing outputs. No calculation reads it, so it is kept outside the certified calculation
files: changing it never changes a signal's result. The Group and Set validator uses it to refuse comparisons that
cannot make sense (a yes/no field against a number, a threshold outside a fixed range, a field that does not exist).
Signals not described here are checked structurally only, as before.
"""

from __future__ import annotations

NUMBER, LABEL, YESNO, EVENTS, OTHER = "number", "label", "yes/no", "events", "other"
TYPES = (NUMBER, LABEL, YESNO, EVENTS, OTHER)


def num(unit: str, low=None, high=None) -> dict:
    return {"type": NUMBER, "unit": unit, "range": [low, high]}


def label(*labels: str) -> dict:
    return {"type": LABEL, "unit": "label", "labels": list(labels)}


CANDLES_AGO = "candles ago"   # 0 = on the last closed candle; the editor offers "in the last N candles"
YES_NO = {"type": YESNO, "unit": "yes/no"}
EVENT_LIST = {"type": EVENTS, "unit": "events"}
STANDARD = num("standard score", -1, 1)
DIRECTION = label("up", "down", "mixed")


def _other(unit: str) -> dict:
    return {"type": OTHER, "unit": unit}


FIELDS: dict[str, dict[str, dict]] = {
    # ---- the ten dashboard components (library_completion.md §2)
    # ---- candle-level building blocks with settings (signals_candles.py)
    "ma.line@1": {
        "average": num("price", 0), "close": num("price", 0), "position": label("above", "below", "on"),
        "distance_pct": num("% from the average", -100), "distance_atr": num("ATRs from the average"),
        "retest_from_above": YES_NO, "retest_from_below": YES_NO, "crossed_up": YES_NO, "crossed_down": YES_NO,
        "slope": label("up", "down", "flat"),
    },
    "ma.pair@1": {"fast": num("price", 0), "slow": num("price", 0), "order": label("fast_above", "fast_below"),
                  "gap_pct": num("% fast above slow"), "cross": label("up", "down", "none"),
                  "cross_up_ago": num(CANDLES_AGO, 0), "cross_down_ago": num(CANDLES_AGO, 0)},
    "candle.shape@1": {"colour": label("green", "red", "flat"), "close_vs_previous": label("higher", "lower", "same"),
                       "body_vs_average": num("times the average body", 0),
                       "body_share_of_range": num("share of the candle's range", 0, 1),
                       "engulfing": label("up", "down", "none"),
                       "engulfing_body_ratio": num("times the average body before it", 0),
                       "pin_bar": label("up", "down", "none"),
                       **{f"{name}_ago": num(CANDLES_AGO, 0, 19)
                          for name in ("engulfing_up", "engulfing_down", "pin_up", "pin_down")}},
    "volatility.atr_trend@1": {"atr": num("price", 0), "atr_pct": num("% of price", 0),
                               "atr_pct_percentile": num("percentile", 0, 100),
                               "ratio": num("times its average ATR", 0), "expanding": YES_NO},
    # ---- 📡 Sonar oscillators (signals_oscillators.py)
    "osc.wavetrend@1": {"wt1": num("WaveTrend points"), "wt2": num("WaveTrend points"),
                        "zone": label("overbought", "oversold", "neutral"), "cross": label("up", "down", "none"),
                        "direction": label("rising", "falling", "flat"),
                        **{f"{name}_ago": num(CANDLES_AGO, 0) for name in (
                            "cross_up", "cross_down", "turned_up_from_oversold", "turned_down_from_overbought",
                            "snake_eyes_up", "snake_eyes_down")}},
    "flow.money@1": {"value": num("candle-pressure points"), "direction": label("up", "down", "flat"), "rising": YES_NO},
    # ---- 🛰️ Sonar markers and the Stoch RSI pair (signals_sonar.py): "candles ago" fields read as "in the last N"
    "sonar.markers@1": {**{f"{name}_ago": num(CANDLES_AGO, 0) for name in (
        "red_diamond", "blood_diamond", "yellow_cross", "strength_candle")},
        "band": label("above", "inside", "below"), "band_order": label("rising", "falling", "mixed")},
    # ---- price levels made by trading (signals_levels.py, 20 Nov 2026)
    "level.fvg@1": {
        "close": num("price", 0), "below_count": num("open gaps", 0), "above_count": num("open gaps", 0),
        "nearest_below_top": num("price", 0), "nearest_below_bottom": num("price", 0),
        "nearest_below_distance_pct": num("% below the close", 0), "nearest_below_distance_atr": num("ATRs below the close", 0),
        "nearest_above_bottom": num("price", 0), "nearest_above_top": num("price", 0),
        "nearest_above_distance_pct": num("% above the close", 0), "nearest_above_distance_atr": num("ATRs above the close", 0),
        **{f"{what}_{kind}_ago": num(CANDLES_AGO, 0) for what in ("new", "test", "filled") for kind in ("up", "down")},
    },
    "level.avwap@1": {
        "vwap": num("price", 0), "close": num("price", 0), "position": label("above", "below", "on"),
        "distance_pct": num("% from the VWAP", -100), "distance_atr": num("ATRs from the VWAP"),
        "crossed_up": YES_NO, "crossed_down": YES_NO, "retest_from_above": YES_NO, "retest_from_below": YES_NO,
        "anchor_ago": num("candles", 0), "anchor_price": num("price", 0),
        "crossed_up_recent": YES_NO, "crossed_down_recent": YES_NO,
    },
    "levels.session@1": {         # 18 Dec 2026: Session levels (signals_levels.py)
        "prior_high": num("price", 0), "prior_low": num("price", 0), "prior_close": num("price", 0),
        "open": num("price", 0), "gap_pct": num("% gap from the prior close"), "gap_atr": num("ATRs gap from the prior close"),
        "or_high": num("price", 0), "or_low": num("price", 0), "or_break": label("up", "down", "none"),
        "or_break_ago": num(CANDLES_AGO, 0), "position_prior": label("above", "inside", "below"),
        "or_state": label("ready", "not_started", "forming", "none", "between_sessions"),
        **{f"to_{lvl}_{u}": num("% from the close" if u == "pct" else "ATRs from the close")
           for lvl in ("prior_high", "prior_low", "prior_close", "or_high", "or_low") for u in ("pct", "atr")},
    },
    "level.volume_profile@1": {
        "poc": num("price", 0), "value_high": num("price", 0), "value_low": num("price", 0), "close": num("price", 0),
        "position": label("above_value", "in_value", "below_value"), "poc_side": label("above", "below", "on"),
        "poc_distance_pct": num("% from the busiest price", -100), "poc_distance_atr": num("ATRs from the busiest price"),
        "at_poc": YES_NO,
    },
    "shape.classic@1": {**{f"{kind}_{part}": desc for kind in (
        "head_shoulders", "inverse_head_shoulders", "double_top", "double_bottom") for part, desc in (
        ("stage", label("forming", "confirmed", "failed", "none")), ("ago", num(CANDLES_AGO, 0)),
        ("neckline", num("price", 0)), ("target", num("price", 0)))}},
    "osc.dot_pressure@1": {"red_pressure": num("0 to 100", 0, 100), "green_pressure": num("0 to 100", 0, 100),
                           "red_change": num("points", -100, 100), "green_change": num("points", -100, 100),
                           "building": label("red", "green", "none"), "building_candles": num("candles", 0)},
    "osc.stoch_rsi@1": {"k": num("%K", 0, 100), "d": num("%D", 0, 100), "zone": label("overbought", "oversold", "neutral"),
                        "cross": label("up", "down", "none"), "cross_up_ago": num(CANDLES_AGO, 0),
                        "cross_down_ago": num(CANDLES_AGO, 0), "turned_up_from_oversold_ago": num(CANDLES_AGO, 0),
                        "turned_down_from_overbought_ago": num(CANDLES_AGO, 0)},
    "ma.position@1": {"standard_score": STANDARD},
    "ichimoku.position@1": {
        "cloud": label("above", "inside", "below"), "outside_cloud_atr": num("ATRs outside the cloud"),
        "tenkan_kijun_gap_atr": num("ATRs"), "span_a": num("price", 0), "span_b": num("price", 0),
        "tenkan": num("price", 0), "kijun": num("price", 0), "close": num("price", 0), "standard_score": STANDARD,
    },
    "macd.level@1": {"line": num("price"), "signal": num("price"), "histogram": num("price"),
                     "line_atr": num("ATRs"), "histogram_quarter_atr": num("quarter-ATRs"),
                     "cross": label("up", "down", "none"), "cross_up_ago": num(CANDLES_AGO, 0),
                     "cross_down_ago": num(CANDLES_AGO, 0), "zero_cross": label("up", "down", "none"),
                     "histogram_rising": YES_NO, "line_score": STANDARD, "histogram_score": STANDARD},
    "price.change@1": {"change_pct": num("% change", -100), "expected_move_pct": num("% of price", 0),
                       "move_in_expected_units": num("expected moves"), "standard_score": STANDARD},
    "rsi.level@1": {"rsi": num("RSI", 0, 100), "standard_score": STANDARD},
    "stochastic.level@1": {"k": num("%K", 0, 100), "d": num("%D", 0, 100),
                           "zone": label("overbought", "oversold", "neutral"), "cross": label("up", "down", "none"),
                           "cross_up_ago": num(CANDLES_AGO, 0), "cross_down_ago": num(CANDLES_AGO, 0),
                           "turned_up_from_oversold_ago": num(CANDLES_AGO, 0),
                           "turned_down_from_overbought_ago": num(CANDLES_AGO, 0), "standard_score": STANDARD},
    "bollinger.position@1": {"position": num("0 = lower band, 1 = upper band"), "upper": num("price"),
                             "lower": num("price"), "close": num("price", 0), "standard_score": STANDARD,
                             "band_width": num("ratio", 0), "band_width_percentile": num("percentile", 0, 100),
                             "bands": label("compressed", "normal", "expanded")},
    "obv.balance@1": {"obv": num("volume"), "obv_average_20": num("volume"), "has_volume": YES_NO,
                      "balance_in_scaled_volumes": num("scaled volumes"), "standard_score": STANDARD},
    "volume.heavy_candle@1": {"standard_score": STANDARD},
    # ---- members of the other starters and the design examples
    "trend.direction@1": {"": DIRECTION},
    "momentum.direction@1": {"": DIRECTION},
    "volume.cmf@1": {"": num("Chaikin money flow", -1, 1)},
    "volume.mfi@1": {"mfi": num("Money Flow Index", 0, 100), "zone": label("overbought", "oversold", "neutral")},
    # ---- phase 5: long-term momentum, breakouts, relative strength (signals_trend.py)
    "momentum.twelve_month@2": {"return_pct": num("% over 12 months", -100), "direction": label("up", "down", "flat"),
                                "move_in_volatility": num("typical moves (volatility units)"),
                                "month_end_above_10m_average": YES_NO, "month_end": _other("date"),
                                "month_end_return_pct": num("% over 12 months, at the month-end", -100),
                                "month_end_direction": label("up", "down", "flat")},
    "breakout.channel@1": {"breakout_today": label("up", "down", "none"), "last_breakout": label("up", "down", "none"),
                           "first_break_up_ago": num(CANDLES_AGO, 0, 249), "first_break_down_ago": num(CANDLES_AGO, 0, 249),
                           "fresh_break_up": YES_NO, "fresh_break_down": YES_NO,
                           "to_high_pct": num("% from the close"), "to_low_pct": num("% from the close"),
                           "to_high_atr": num("ATRs from the close"), "to_low_atr": num("ATRs from the close"),
                           "from_52w_high_pct": num("% from the 52-week high (0 at a new high; daily only)", None, 0),
                           "since_listing": YES_NO},
    "dates.rate_decision@2": {"days_to_decision": num("days to the next rate decision", 0),
                              "banks": _other("bank names"), "both_same_day": YES_NO},
    "dates.earnings@1": {"days_to_report": num("days to the next report", 1), "days_since_report": num("days since the last report", 0),
                         "report_time": label("before_open", "during_session", "after_close", "unknown"),
                         "estimated": YES_NO, "overdue": YES_NO},
    "dates.earnings@2": {"days_to_report": num("days to the next report", 1), "days_since_report": num("days since the last report", 0),
                         "report_time": label("before_open", "during_session", "after_close", "unknown"),
                         "estimated": YES_NO, "overdue": YES_NO, "checked": YES_NO},
    "strength.relative@1": {**{f"change_{m}m": num("% against the benchmark", -100) for m in (1, 3, 6, 12)},
                            "above_200_average": YES_NO},
    "structure.swings@1": {"structure": DIRECTION, "swings": _other("list of swings"), "tentative": _other("swing"),
                           "last_swing_high": num("price", 0), "last_swing_low": num("price", 0), "close": num("price", 0),
                           "below_last_high_pct": num("% below the last swing high"),
                           "below_last_high_atr": num("ATRs below the last swing high"),
                           "above_last_low_pct": num("% above the last swing low"),
                           "above_last_low_atr": num("ATRs above the last swing low")},
    "mtf.alignment@1": {
        "timeframes.*.trend": DIRECTION, "timeframes.*.momentum": DIRECTION, "timeframes.*.timeframe": _other("timeframe"),
        "timeframes.*.status": _other("status"), "trend_counts.up": num("timeframes", 0),
        "trend_counts.down": num("timeframes", 0), "trend_counts.mixed": num("timeframes", 0),
        "conflicts": _other("list"), "momentum_against_trend": _other("list"), "summary": _other("text"),
    },
    "structure.breaks@1": {"": EVENT_LIST},
    "ta.divergence@2": {"": EVENT_LIST, **{f"{k}_ago": num(CANDLES_AGO, 0) for k in (
        "bullish", "bearish", "regular_bullish", "hidden_bullish", "regular_bearish", "hidden_bearish")}},
    "levels.zones@1": {
        "close": num("price", 0), "atr": num("price", 0),
        "support.*.distance_atr": num("ATRs from price", 0), "resistance.*.distance_atr": num("ATRs from price", 0),
        "support.*.distance_pct": num("% from price", 0), "resistance.*.distance_pct": num("% from price", 0),
        "support.*.touches": num("touches", 0), "resistance.*.touches": num("touches", 0),
        "support.*.mid": num("price", 0), "resistance.*.mid": num("price", 0),
    },
    # ---- whole-value readings used by the provided library (agreed plan, Stage A)
    "regime.state@1": {"state": label("trending", "ranging", "transitional"), "change_pending": YES_NO,
                       "adx": num("ADX", 0, 100), "adx_change_5": num("ADX points"),
                       "candles_in_state": num("candles", 0), "straightness": num("0 = choppy, 1 = straight", 0, 1),
                       "plus_di": num("+DI", 0, 100), "minus_di": num("-DI", 0, 100),
                       "di_direction": label("up", "down", "level")},
    # ---- daily positioning (crypto; Coinalyze daily series)
    # ---- hourly positioning (crypto; Coinalyze hourly series and the liquidation-level estimate, 7 Dec 2026)
    "positioning.liquidations@1": {
        "longs_pct_oi": num("% of open interest", 0), "shorts_pct_oi": num("% of open interest", 0),
        "total_pct_oi": num("% of open interest", 0),
        "longs_vs_usual": num("times usual (1 = usual)", 0), "shorts_vs_usual": num("times usual (1 = usual)", 0),
        "total_vs_usual": num("times usual (1 = usual)", 0),
        "longs_usd": num("US$", 0), "shorts_usd": num("US$", 0), "total_usd": num("US$", 0),
        "longs_share_pct": num("% of the total", 0, 100), "largest_hour_usd": num("US$", 0),
        "window_hours": num("hours", 1, 160)},
    "positioning.liquidation_sweep@1": {
        "long_swept": YES_NO, "long_swept_usd": num("US$ (estimate)", 0), "long_swept_share_pct": num("% of that side's estimated book", 0, 100),
        "long_sweep_price": num("price", 0), "long_sweep_ago": num("hours ago", 0), "long_confirmed": YES_NO,
        "long_reclaimed": YES_NO, "long_reported_vs_usual": num("times the usual hour", 0),
        "short_swept": YES_NO, "short_swept_usd": num("US$ (estimate)", 0), "short_swept_share_pct": num("% of that side's estimated book", 0, 100),
        "short_sweep_price": num("price", 0), "short_sweep_ago": num("hours ago", 0), "short_confirmed": YES_NO,
        "short_reclaimed": YES_NO, "short_reported_vs_usual": num("times the usual hour", 0),
        "window_hours": num("hours", 1, 48)},
    # ---- news on the asset (Ripples' news wire; signals_news.py, 7 Dec 2026)
    "news.asset@1": {
        "news_side": label("good", "bad", "mixed", "none"), "mood_recent": num("mood, -1 to +1", -1, 1),
        "mood_swing": num("mood points", -2, 2), "stories_recent": num("events", 0),
        "coverage_vs_usual": num("times usual (1 = usual)", 0), "outlets_recent": num("outlets", 0),
        "market_shock": YES_NO, "market_shock_side": label("good", "bad", "mixed", "none"),
        "quiet_move": YES_NO, "move_x_usual": num("usual moves"),
        "sell_the_news": label("none", "watch", "showing"), "bad_news_priced_in": label("none", "watch", "showing"),
        "event_in_days": num("days", 0), "mood_before": num("mood, -1 to +1", -1, 1),
        "top_story": _other("story"), "landed": _other("story"), "window_hours": num("hours", 1, 48)},
    # 13 Dec 2026 (group 4): usable in rules. Funding and the long/short ratio are their own signals' answers.
    "positioning.oi_price@1": {
        "open_interest_change_pct": num("% change in US$"), "open_interest_coins_change_pct": num("% change in coins"),
        "price_change_pct": num("% change"),
        # hourly; the daily Funding rate and Long/short ratio signals read the finished days
        "funding_latest": num("% per funding interval"), "funding_average": num("% per funding interval"),
        "long_short_ratio": num("long accounts ÷ short accounts", 0), "long_short_ratio_change": num("ratio points"),
        # inferred from open interest in coins and price, not observed trades
        "positioning_reading": label("long build-up", "short build-up", "short covering", "long unwinding")},
    "positioning.liquidation_levels@1": {
        "nearest_long_price": num("price", 0), "nearest_long_distance_pct": num("% below price", 0),
        "nearest_short_price": num("price", 0), "nearest_short_distance_pct": num("% above price", 0),
        "levels_below": num("estimated levels", 0), "levels_above": num("estimated levels", 0)},
    "positioning.funding@1": {
        "funding_latest": num("% per funding interval"), "funding_average": num("% per funding interval"),
        "average_rank": num("rank in the lookback, 0 to 100", 0, 100),
        "reading": label("crowded longs", "crowded shorts", "neutral"), "days": num("days", 1, 60)},
    "positioning.long_short@1": {
        "ratio_latest": num("longs per short", 0), "ratio_change": num("longs per short"),
        "ratio_rank": num("rank in the lookback, 0 to 100", 0, 100),
        "reading": label("more longs than usual", "more shorts than usual", "usual"), "days": num("days", 1, 60)},
    "volume.relative@1": {"": num("times the usual volume", 0)},
    # ---- options max pain (signals_options.py)
    "options.max_pain@1": {"max_pain": num("price", 0), "price": num("price", 0),
                           "distance_pct": num("% price above max pain", -100),
                           "side": label("above", "below", "at"), "days_to_expiry": num("days", 0),
                           "expiry_week": YES_NO, "monthly_expiry": YES_NO,
                           "put_call_ratio": num("puts per call (open interest)", 0),
                           "call_open_interest": num("contracts", 0), "put_open_interest": num("contracts", 0),
                           "expiry": _other("date label"),
                           "recorded_at": _other("time"), "age_hours": num("hours", 0),
                           "subject_key": _other("key"), "source": _other("text")},
    # ---- sentiment (library_completion.md §4) and flows
    "sentiment.market@1": {"score": num("sentiment, −100 to +100", -100, 100), "change_7d": num("sentiment points", -200, 200),
                           "age_hours": num("hours", 0), "thin_news": YES_NO, "coverage": _other("label")},
    "sentiment.asset@1": {"score": num("sentiment, −100 to +100", -100, 100), "change_7d": num("sentiment points", -200, 200),
                          "age_hours": num("hours", 0), "thin_news": YES_NO, "coverage": _other("label")},
    "flows.btc_etf@1": {"latest_net_flow_usd": num("US$"), "sum_5_sessions_usd": num("US$"),
                        "sum_20_sessions_usd": num("US$"), "change_in_5_session_sum_usd": num("US$"),
                        "sessions_in_window": num("sessions", 0)},
    # ---- 🌊 Tides (signals_tides.py): market-wide, the same for every asset of a market on a day
    "tides.tide@1": {"tide": label("in", "slack", "out"), "tide_score": num("Tide score", -100, 100),
                     "days_since_turn": num("days since the Tide turned", 0), "sea": label("calm", "moderate", "rough", "storm"),
                     "sea_score": num("sea-state score", 0, 100), "wind": label("tailwind", "neither", "headwind"),
                     "wind_score": num("wind score", -100, 100), "tide_unconfirmed": _other("label"),
                     "turned_on": _other("date"), "market": _other("label"), "as_of": _other("date")},
    "tides.current@1": {"direction": label("rising", "flat", "falling"),
                        "level": label("very_low", "low", "normal", "high", "very_high"),
                        "level_score": num("level against its own 5 years", 0, 100),
                        "effect": label("helping", "neutral", "hurting"), "push": num("push on risk", -100, 100),
                        "value": num("the current's own units"), "current": _other("label"), "as_of": _other("date")},
    "tides.storm@3": {"warning": YES_NO, "days_to_next": num("days to the next major release", 0),
                      "next": label("fed", "cpi", "jobs"), "days_to_fed": num("days", 0), "days_to_cpi": num("days", 0),
                      "days_to_jobs": num("days", 0), "released_today": YES_NO, "today": _other("label")},
    # ---- 🔎 asset insights (signals_insights.py, 6 Dec 2026)
    **{f"insights.{k}@1": {"score": num(u, lo, hi), "change_7d": num("points", -200, 200), "age_days": num("days", 0),
                           "day": _other("date")}
       for k, u, lo, hi in (("analyst_momentum", "score, −100 to +100", -100, 100), ("target_room", "score, −100 to +100", -100, 100),
                            ("insider_buying", "score, 0 to 100", 0, 100), ("squeeze", "score, 0 to 100", 0, 100),
                            ("earnings_drift", "score, −100 to +100", -100, 100), ("crowding", "score, −100 to +100", -100, 100))},
    # ---- 🧭 commodity and currency drivers (signals_drivers.py, 10 Dec 2026)
    "drivers.positioning@1": {"score": num("score, −100 (most short) to +100 (most long)", -100, 100),
                              "percentile": num("percentile of 3 years", 0, 100), "long_pct": num("% of speculators' contracts long", 0, 100),
                              "age_days": num("days", 0), "day": _other("date")},
    "drivers.rate_gap@1": {"score": num("score, −100 to +100", -100, 100),
                           "gap": num("percentage points"), "change_3m": num("percentage points"), "age_days": num("days", 0), "day": _other("date")},
    "drivers.stocks@1": {"score": num("score, −100 to +100", -100, 100),
                         "vs_normal_pct": num("% against the 5-year normal"), "age_days": num("days", 0), "day": _other("date")},
    "drivers.seasonal@1": {"score": num("score, −100 to +100", -100, 100),
                           "years": num("years", 0), "rose": num("years it rose", 0), "middle_pct": num("%")},
}


def _pattern(path: str | None) -> str:
    return ".".join("*" if part.isdigit() else part for part in str(path or "").split(".")) if path else ""


def described(signal_key: str) -> bool:
    return signal_key in FIELDS


def field(signal_key: str, path: str | None) -> dict | None:
    """The description of one field, or None when the signal is not described or the path does not exist."""
    table = FIELDS.get(signal_key)
    if table is None:
        return None
    return table.get(_pattern(path))


def in_range(description: dict, value) -> bool:
    low, high = (description.get("range") or [None, None])
    return (low is None or value >= low) and (high is None or value <= high)


def scale_text(description: dict) -> str:
    """Plain words for the editor: "RSI (14), 0 to 100"."""
    if description["type"] != NUMBER:
        return description["unit"]
    low, high = description["range"]
    num = lambda x: f"{x:g}".replace("-", "−")          # a true minus, as in "−100 to +100"
    if low is not None and high is not None:
        return f"{description['unit']}, {num(low)} to {num(high)}"
    if low is not None:
        return f"{description['unit']}, at least {num(low)}"
    return description["unit"]


# ----------------------------------------------------------------------------------------------- opposites (settings model)
# A field's opposite, for writing a Set's short rule from its long one (docs/design/settings_model.md, 19 Dec 2026):
# {signal@version: {field: {"field": opposite field, "flip": numbers change sign}}}. Label values (up/down,
# above/below, bullish/bearish) swap by themselves; only fields whose opposite is another field, or whose numbers
# change sign, are declared here.
MIRRORS: dict[str, dict[str, dict]] = {
    "breakout.channel@1": {"to_high_atr": {"field": "to_low_atr", "flip": True},
                           "to_low_atr": {"field": "to_high_atr", "flip": True},
                           "to_high_pct": {"field": "to_low_pct", "flip": True},
                           "to_low_pct": {"field": "to_high_pct", "flip": True},
                           "fresh_break_up": {"field": "fresh_break_down"},
                           "fresh_break_down": {"field": "fresh_break_up"},
                           "first_break_up_ago": {"field": "first_break_down_ago"},
                           "first_break_down_ago": {"field": "first_break_up_ago"}},
    "momentum.twelve_month@2": {"return_pct": {"field": "return_pct", "flip": True},
                                "month_end_return_pct": {"field": "month_end_return_pct", "flip": True}},
    "strength.relative@1": {"change_6m": {"field": "change_6m", "flip": True}},
}


def mirrors_for(signal_id: str, version: int) -> dict[str, dict]:
    return MIRRORS.get(f"{signal_id}@{version}", {})
