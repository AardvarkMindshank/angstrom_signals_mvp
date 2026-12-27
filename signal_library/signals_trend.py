"""Phase 5 (approved by Angus, 14 Dec 2026): long-term momentum and breakouts. Rules: docs/research/
phase5_rules_brief_2026-12-14.md (B1, B2), cleared by the trader and quant reviewers.

Look-backs in months are calendar dates ("the close on or before the same date 12 months earlier"), so shares,
crypto (every day) and forex (about 260 candles a year) cover the same span. Commodities answer Unknown until futures
rolls are smoothed (their continuous prices jump at each roll).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

import ta_core

from .core import CONFIRMED, INSUFFICIENT, OBSERVATION, OK, SCOPE_ASSET, TIMEFRAMES, Param, SignalResult, signal
from .signals_basic import CONTRACT_HISTORY, YAHOO, _num, keep, bar_times, closed_candles, is_commodity, joined_error, joined_from

MONTHS = 12
FABER_MONTHS = 10
BREAKOUT_LOOKBACK = 250


def _ok(ctx, loaded, timeframe, frame, value, evidence, notes=None):
    observed, available = bar_times(ctx, loaded, timeframe, frame.index[-1])
    return SignalResult(ref={}, subject=ctx.subject, status=OK, confirmation=CONFIRMED, value=value,
                        observed_at=observed, available_at=available, evidence=evidence,
                        provenance=[loaded.get("source") or YAHOO], **({"notes": notes} if notes else {}))


def _unknown(ctx, note):
    return SignalResult(ref={}, subject=ctx.subject, status=INSUFFICIENT, notes=[note])


def _r(x, digits=4):
    x = _num(x)
    return None if x is None else keep(x, digits)


def _market(ctx) -> str:
    """'crypto', 'forex', 'commodity' or 'equity' (shares). Yahoo's own suffixes decide for tickers not on the list."""
    if ctx.kind == "crypto":
        return "crypto"
    ticker = str(ctx.asset_id).upper()
    if ticker.endswith("=X"):
        return "forex"
    if ticker.endswith("=F"):
        return "commodity"
    try:
        import cf_markets
        return cf_markets.market_of(ctx.asset_id)
    except Exception:
        return "equity"


def _naive(index) -> pd.DatetimeIndex:
    idx = pd.DatetimeIndex(index)
    return idx.tz_convert(None) if idx.tz is not None else idx


# ----------------------------------------------------------------------------------------------- 12-month momentum

def momentum(close: pd.Series, skip_months: int) -> dict | None:
    """return_pct, move_in_volatility and the dates used, for the last close (calendar-date windows)."""
    close = close.dropna()
    if close.empty:
        return None
    s = pd.Series(close.to_numpy(dtype=float), index=_naive(close.index))
    judged = s.index[-1]
    start_at, start = ta_core.close_on_or_before(s, judged - pd.DateOffset(months=MONTHS))
    if start is None or start_at < judged - pd.DateOffset(months=MONTHS) - pd.Timedelta(days=7):
        return None                                   # the history doesn't reach 12 months back
    end_at, end = (judged, float(s.iloc[-1])) if not skip_months else \
        ta_core.close_on_or_before(s, judged - pd.DateOffset(months=skip_months))
    if end is None or not start or start <= 0 or end <= 0:
        return None
    window = s[(s.index >= start_at) & (s.index <= end_at)]
    logs = np.log(window).diff().dropna()
    k = len(logs)
    spread = float(logs.std(ddof=1)) if k > 1 else float("nan")
    total = math.log(end / start)
    return {"return_pct": (end / start - 1) * 100,
            "move_in_volatility": total / (spread * math.sqrt(k)) if spread and spread > 0 else None,
            "from": start_at, "to": end_at, "returns": k}


def faber(close: pd.Series, crypto: bool) -> dict | None:
    """The last completed month-end close against the average of the last 10 month-end closes (that one included)."""
    s = pd.Series(close.dropna().to_numpy(dtype=float), index=_naive(close.dropna().index))
    ends = ta_core.month_end_closes(s, crypto)
    if len(ends) < FABER_MONTHS:
        return None
    last10 = ends.iloc[-FABER_MONTHS:]
    average = float(last10.mean())
    return {"above": bool(ends.iloc[-1] > average), "month_end": ends.index[-1], "gap_pct": (ends.iloc[-1] / average - 1) * 100}


def month_end_change(close: pd.Series, crypto: bool):
    """The 12-month change read at the same month-end close as the 10-month average (v2, 19 Dec 2026, quant review):
    the last completed month-end close against the month-end close of the same calendar month a year earlier, always
    the full 12 months whatever `skip` says. None when either month is missing."""
    s = pd.Series(close.dropna().to_numpy(dtype=float), index=_naive(close.dropna().index))
    ends = ta_core.month_end_closes(s, crypto)
    if ends.empty:
        return None
    last = ends.index[-1]
    before = ends[(ends.index.year == last.year - 1) & (ends.index.month == last.month)]
    if before.empty:
        return None
    return (float(ends.iloc[-1]) / float(before.iloc[0]) - 1) * 100


@signal(
    id="momentum.twelve_month", version=2, name="12-month momentum", category="trend",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=("1D",), requires=("candles",),
    params={"skip": Param("auto", "choice", choices=("auto", "0", "1"),
                          doc="months left out at the end: auto = 1 for shares (12-1), 0 for crypto and forex")},
    calculation=("Daily closes, calendar-date windows. return_pct = close on or before the skip date / close on or "
                 "before the same date 12 months before the judged candle - 1, in %; skip = 1 month for shares "
                 "(Jegadeesh-Titman 12-1: the latest month is left out), 0 for crypto and forex (time-series "
                 "momentum, Moskowitz-Ooi-Pedersen 2012). direction = up above 0, down below. move_in_volatility = "
                 "ln(end close / start close) / (sample standard deviation of the daily log returns between those "
                 "two closes x the square root of their number): how many typical moves of that span it travelled. "
                 "month_end_above_10m_average = the last completed month-end close against the average of the last "
                 "10 month-end closes, that one included (Faber 2007); a month still in progress never counts (for shares a "
                 "month whose last weekday is a holiday counts from the next month's first candle, one candle late). "
                 "month_end_return_pct (v2) = that same last completed month-end close / the month-end close of the "
                 "same calendar month a year earlier - 1, in %, always the full 12 months whatever skip says; "
                 "month_end_direction = up above 0, down below, flat at 0. Both change only at a month-end, read with "
                 "the 10-month average from the same close (Faber 2007; Moskowitz-Ooi-Pedersen 2012)."),
    interpretation=("Up or down over the past year, and how big that is for this asset. Shares leave out the last "
                    "month (12-1), so a share can read down after a strong month. Compare assets with "
                    "move_in_volatility, not return_pct. The 10-month average changes once a month. Descriptive."),
    limitations=("Momentum is slow: it turns months after a top or a bottom. Prices leave out dividends (shares) and "
                 "the interest carry (forex). Needs 12 months of daily history (10 month-ends for the monthly "
                 "average). Commodities: futures contracts joined one to the next; the older joins of oil, gas and crops are measured "
                 "beside a fund or a later contract, and a reading smaller than twice their likely error is Unknown."),
    polarity="up = higher than 12 months ago",
)
def twelve_month(ctx, timeframe, params):
    frame, loaded, failed = closed_candles(ctx, timeframe, 200)
    if failed:
        return failed
    market = _market(ctx)
    if market == "commodity":
        frame = joined_from(ctx, frame)
        if frame is None:
            return _unknown(ctx, CONTRACT_HISTORY)
        if len(frame) < 200:
            return _unknown(ctx, "Less than 12 months of measured history.")
    skip = (1 if market == "equity" else 0) if params["skip"] == "auto" else int(params["skip"])
    m = momentum(frame["close"], skip)
    if m is None:
        return _unknown(ctx, "Less than 12 months of daily history.")
    f = faber(frame["close"], market == "crypto")
    me = month_end_change(frame["close"], market == "crypto")
    ret = m["return_pct"]
    value = {"return_pct": _r(ret, 2), "direction": "up" if ret > 0 else "down" if ret < 0 else "flat",
             "move_in_volatility": _r(m["move_in_volatility"], 3),
             "month_end_above_10m_average": None if f is None else f["above"],
             "month_end": None if f is None else f["month_end"].date().isoformat(),
             "month_end_return_pct": None if me is None else _r(me, 2),
             "month_end_direction": None if me is None else ("up" if me > 0 else "down" if me < 0 else "flat")}
    notes = None
    if market == "commodity":
        notes = _too_small(ctx, value, m, f)
    return _ok(ctx, loaded, timeframe, frame, value,
               {"skip_months": skip, "from": m["from"].date().isoformat(), "to": m["to"].date().isoformat(),
                "daily_returns": m["returns"], "month_end_gap_pct": None if f is None else _r(f["gap_pct"], 2), **({"return_pct": _r(ret, 2)} if notes else {})},
               notes=notes)


def _too_small(ctx, value: dict, m: dict, f: dict | None) -> list[str] | None:
    """A commodity's readings that its joined history can't settle, set to Unknown with their numbers (joined_error)."""
    out = []
    err = joined_error(ctx, m["from"], m["to"])
    if abs(m["return_pct"]) <= err * 100:
        value.update(direction=None, return_pct=None, move_in_volatility=None)
        out.append(f"The 12-month change ({m['return_pct']:+.1f}%) is within the likely error of joining the contracts ({err * 100:.1f}%).")
    if f is not None:
        end = pd.Timestamp(f["month_end"])
        if abs(f["gap_pct"]) <= joined_error(ctx, end - pd.DateOffset(months=10), end) * 100:
            value["month_end_above_10m_average"] = None
            out.append("The gap to the 10-month average is within the likely error of joining the contracts.")
        if value["month_end_return_pct"] is not None and abs(value["month_end_return_pct"]) <= joined_error(ctx, end - pd.DateOffset(months=13), end) * 100:
            value.update(month_end_direction=None, month_end_return_pct=None)
    return out or None


# ----------------------------------------------------------------------------------------------- breakouts (Donchian)

def calendar_channel(frame: pd.DataFrame) -> pd.DataFrame:
    """The 52-week channel by calendar (18 Dec 2026): for each candle, the highest high and lowest low of the closed
    candles that opened after (that candle - 1 calendar year) and before it. NaN until the history reaches back a
    full year before the candle, so a young asset never reports its all-time high as a 52-week high."""
    idx = _naive(frame.index)
    highs, lows = frame["high"].to_numpy(dtype=float), frame["low"].to_numpy(dtype=float)
    hi, lo = np.full(len(frame), np.nan), np.full(len(frame), np.nan)
    if len(idx) == 0:
        return pd.DataFrame({"high": hi, "low": lo}, index=frame.index)
    starts = idx - pd.DateOffset(years=1)                     # one calendar year back, for every candle at once
    first = np.searchsorted(idx.values, starts.values, side="right")
    for i in np.flatnonzero((starts >= idx[0]) & (first < np.arange(len(idx)))):
        hi[i], lo[i] = np.nanmax(highs[first[i]:i]), np.nanmin(lows[first[i]:i])
    return pd.DataFrame({"high": hi, "low": lo}, index=frame.index)


def breakout_flags(frame: pd.DataFrame, length) -> pd.DataFrame:
    """Per candle: the channel, and whether the close broke above its high (up) or below its low (down). `length` is a
    number of candles, or "52w" (the 52-week channel by calendar on daily candles; the prior 52 closed weeks on 1W)."""
    ch = calendar_channel(frame) if length == "52w" else ta_core.donchian(frame, int(length))
    up = frame["close"] > ch["high"]
    down = frame["close"] < ch["low"]
    return pd.DataFrame({"high": ch["high"], "low": ch["low"], "up": up, "down": down,
                         "first_up": up & ~up.shift(1, fill_value=False),
                         "first_down": down & ~down.shift(1, fill_value=False)}, index=frame.index)


def _ago(flags: pd.Series, lookback: int):
    n = ta_core.candles_ago(flags, lookback)
    return None if n >= lookback else n


LISTING_MIN_DAYS = 90   # a high since listing means something only after about 3 months (quant review, 18 Dec 2026)
FRESH_GAP = 20      # a fresh break: the first close beyond the channel after 20 candles without one that way


def fresh_recent(side: pd.Series, valid: pd.Series, recent: int, gap: int = FRESH_GAP):
    """Whether one of the last `recent` candles made a fresh break (18 Dec 2026): a close beyond the channel with none
    that way in the `gap` candles before, so a dip just inside and straight back out is not a new break. None (can't
    tell) when the channel didn't exist for `gap` candles before each of them."""
    hit = side.fillna(False).astype(bool).to_numpy()
    ok = valid.to_numpy(dtype=bool)
    n = len(hit)
    if n < recent + gap or not ok[n - recent - gap:].all():
        return None
    return any(hit[i] and not hit[i - gap:i].any() for i in range(n - recent, n))


@signal(
    id="breakout.channel", version=1, name="Breakout (Donchian channel)", category="trend",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=TIMEFRAMES, requires=("candles",),
    params={"length": Param(20, "choice", choices=(20, 55, 252, "52w"),
                            doc="candles in the channel (20, 55 or 252), or 52w: the last 52 weeks by calendar"),
            "recent": Param(3, "int", 1, 20, added_later=True,
                            doc="fresh_break_up / fresh_break_down look at the last this many candles")},
    calculation=("The channel = the highest high and the lowest low of the `length` closed candles before the judged "
                 "one (the judged candle is not in its own channel). breakout_today = up when the close is above the "
                 "channel high, down when below the channel low, otherwise none (close-based: a wick through the level "
                 "doesn't count). last_breakout = up or down, the most recent breakout either way within 250 candles "
                 "(the trend-follower's position, which stays up between breakouts; none when there was none). first_break_up_ago / "
                 "first_break_down_ago = candles since the last first break each way (a run of closes beyond the "
                 "channel counts once), within 250. fresh_break_up / fresh_break_down = yes when one of the last "
                 "`recent` candles (default 3) made a fresh break: a close beyond the channel with no close beyond it "
                 "that way in the 20 candles before (a dip just inside and back out is not new); Unknown only when the "
                 "channel hasn't existed for those candles. to_high_pct / to_low_pct = channel high / close - 1 and channel "
                 "low / close - 1, in %; to_high_atr / to_low_atr = the same distances in ATR(14) of the candle "
                 "before. With length 52w the channel is the 12 calendar months before the judged candle (so 365 days of crypto, about 252 trading days of shares, 260 of forex; the prior 52 closed weeks on weekly candles), and it reads Unknown until the history reaches back a full year (18 Dec 2026), except for a share or coin listed within the last 12 months, which uses its high and low since listing (since_listing = yes) once it has 90 days of history (listed = the first candle in our data: for crypto usually its Binance listing, so a coin that traded elsewhere first can show a high since listing below its real 52-week high). from_52w_high_pct (daily only) = close / the highest high of the 12 calendar months up to "
                 "and including the judged candle - 1, in % (0 at a new high)."),
    interpretation=("Whether price closed beyond its recent range, which way the last breakout went, and how far it "
                    "is from the edges. Breakouts often fail; on crypto and forex 55 candles chops less than 20. After "
                    "an upside breakout to_high_pct is negative. from_52w_high_pct: daily only. Descriptive."),
    limitations=("Breakouts often fail, especially from narrow ranges and on 20 candles. Earnings gaps on shares "
                 "jump the channel. Commodities (daily and weekly candles only): futures contracts joined one to the next; "
                 "Unknown when the close is nearer an edge than twice the likely error of the joins since that edge."),
    polarity="up = closed above the channel",
)
def channel(ctx, timeframe, params):
    weeks52 = params["length"] == "52w"
    if weeks52 and timeframe not in ("1D", "1W"):
        return _unknown(ctx, "The 52-week channel is for daily and weekly candles.")
    n = 52 if weeks52 and timeframe == "1W" else (None if weeks52 else int(params["length"]))
    frame, loaded, failed = closed_candles(ctx, timeframe, (n or 30) + 1)
    if failed:
        return failed
    if is_commodity(ctx):
        if timeframe not in ("1D", "1W"):
            return _unknown(ctx, "For commodities the channel is for daily and weekly candles.")
        frame = joined_from(ctx, frame)
        if frame is None:
            return _unknown(ctx, CONTRACT_HISTORY)
        if len(frame) < (n or 252) + 1:
            return _unknown(ctx, "Not enough measured history for this channel.")
    f = breakout_flags(frame, n if n else "52w")
    since_listing = False
    if weeks52 and timeframe == "1D" and np.isnan(f["high"].iloc[-1]) and _market(ctx) in ("equity", "crypto"):
        # a share or coin listed within the last 12 months: its high and low since listing (the first candle we have
        # comes after the start of the 12-month window), flagged. Crypto too since 18 Dec 2026 (young coins are a large
        # share of the crypto list).
        ch = pd.DataFrame({"high": frame["high"].expanding().max().shift(1),
                           "low": frame["low"].expanding().min().shift(1)}, index=frame.index)
        up, down = frame["close"] > ch["high"], frame["close"] < ch["low"]
        f = pd.DataFrame({"high": ch["high"], "low": ch["low"], "up": up, "down": down,
                          "first_up": up & ~up.shift(1, fill_value=False),
                          "first_down": down & ~down.shift(1, fill_value=False)}, index=frame.index)
        since_listing = True
        if (_naive(frame.index)[-1] - _naive(frame.index)[0]).days < LISTING_MIN_DAYS:
            return _unknown(ctx, f"Listed less than {LISTING_MIN_DAYS} days ago (in our data): too young for a "
                                 "high since listing to mean much.")
    last, close = f.iloc[-1], float(frame["close"].iloc[-1])
    hi, lo = _num(last["high"]), _num(last["low"])
    if hi is None or lo is None or not close:
        return _unknown(ctx, "The channel is not ready yet.")
    unclear = _edges_unclear(ctx, frame, f, n, BREAKOUT_LOOKBACK) if is_commodity(ctx) else None
    if unclear is not None and unclear.iloc[-1].any():
        return _unknown(ctx, "The close is nearer the channel's edge than the likely error of joining the contracts.")
    atr = _num(ta_core.atr(frame, 14).iloc[-2]) if len(frame) > 15 else None
    if n:
        enough = len(frame) >= n + BREAKOUT_LOOKBACK + 1    # else "none within 250" can't be told
    else:                                                   # 52w: a full channel on the candle 250 back
        enough = len(frame) > BREAKOUT_LOOKBACK and not np.isnan(f["high"].iloc[-BREAKOUT_LOOKBACK - 1])
    recent = f.iloc[-BREAKOUT_LOOKBACK:]
    hits = recent.index[recent["up"] | recent["down"]]
    last_breakout = ("up" if recent.loc[hits[-1], "up"] else "down") if len(hits) else None
    value = {
        "breakout_today": "up" if last["up"] else "down" if last["down"] else "none",
        "last_breakout": last_breakout or ("none" if enough else None),
        "first_break_up_ago": _ago(f["first_up"], BREAKOUT_LOOKBACK) if enough else None,
        "first_break_down_ago": _ago(f["first_down"], BREAKOUT_LOOKBACK) if enough else None,
        "fresh_break_up": fresh_recent(f["up"], f["high"].notna(), int(params.get("recent", 3))),
        "fresh_break_down": fresh_recent(f["down"], f["low"].notna(), int(params.get("recent", 3))),
        "to_high_pct": _r((hi / close - 1) * 100, 3), "to_low_pct": _r((lo / close - 1) * 100, 3),
        "to_high_atr": _r((hi - close) / atr, 3) if atr else None,
        "to_low_atr": _r((lo - close) / atr, 3) if atr else None,
        "from_52w_high_pct": _from_52w_high(frame) if timeframe == "1D" else None,
    }
    if weeks52:
        value["since_listing"] = since_listing
    if unclear is not None and unclear.to_numpy().any():
        _leave_out_unclear(value, unclear, hits, frame.index, int(params.get("recent", 3)))
    return _ok(ctx, loaded, timeframe, frame, value, {"length": params["length"], "channel_high": hi, "channel_low": lo, "atr": atr})


def _leave_out_unclear(value: dict, unclear: pd.DataFrame, hits, index, recent: int) -> None:
    """Earlier breakouts are Unknown when a candle since then came too near an edge to tell."""
    if unclear.loc[hits[-1] if len(hits) else index[-min(BREAKOUT_LOOKBACK, len(index))]:].to_numpy().any():
        value["last_breakout"] = None
    for side in ("up", "down"):
        seen = unclear[side].to_numpy()
        ago = value[f"first_break_{side}_ago"]
        if ago is None or seen[len(seen) - 1 - ago:].any():
            value[f"first_break_{side}_ago"] = None
        if seen[-(recent + FRESH_GAP):].any():
            value[f"fresh_break_{side}"] = None


def _edges_unclear(ctx, frame: pd.DataFrame, f: pd.DataFrame, n: int | None, count: int) -> pd.DataFrame:
    """Per candle, for the last `count`: is the close nearer the channel's high (up) or low (down) than the joins between contracts can
    settle? Every earlier high counts with its own error, so an older one just below the top is not forgotten."""
    import futures_rolls

    days = _naive(frame.index)
    h, l, c = (frame[k].to_numpy(dtype=float) for k in ("high", "low", "close"))
    up, down = np.zeros(len(frame), bool), np.zeros(len(frame), bool)
    for i in range(max(1, len(frame) - count), len(frame)):
        a = max(0, i - n) if n else int(np.searchsorted(days.values, (days[i] - pd.DateOffset(years=1)).to_datetime64(), side="right"))
        if a >= i:
            continue
        e = np.minimum(2 * futures_rolls.errors_since(ctx.asset_id, days[a:i], days[i]), 1.0)
        if not e.any():
            continue
        up[i] = (h[a:i] * (1 - e)).max() <= c[i] <= (h[a:i] * (1 + e)).max()
        down[i] = (l[a:i] * (1 - e)).min() <= c[i] <= (l[a:i] * (1 + e)).min()
    return pd.DataFrame({"up": up, "down": down}, index=frame.index)


def _from_52w_high(frame: pd.DataFrame):
    idx = _naive(frame.index)
    judged = idx[-1]
    if idx[0] > judged - pd.DateOffset(months=MONTHS):
        return None                                           # less than 12 months of history
    highs = pd.Series(frame["high"].to_numpy(dtype=float), index=idx)
    top = float(highs[highs.index > judged - pd.DateOffset(months=MONTHS)].max())
    return _r((float(frame["close"].iloc[-1]) / top - 1) * 100, 3) if top else None


# ----------------------------------------------------------------------------------------------- relative strength

BITCOIN_IDS = {"bitcoin", "btc-usd", "btc", "btcusdt", "wrapped-bitcoin", "wbtc", "wbtc-usd"}
# the S&P 500 itself and the funds that track it: against SPY their ratio is flat, so there is nothing to measure
SP500_TRACKERS = {"spy", "ivv", "voo", "splg", "^gspc", "^spx"}


def benchmark_id(ctx, market: str) -> str | None:
    """The benchmark in the same naming as the asset: the app names coins by CoinGecko id ("bitcoin"), the research
    and certification data by Yahoo ticker ("BTC-USD"). Shares: SPY. None for Bitcoin and the S&P 500 and its tracking funds themselves (the one list market_fit skips by)."""
    own = str(ctx.asset_id).lower()
    if market == "crypto":
        return None if own in BITCOIN_IDS else ("BTC-USD" if own.endswith("-usd") else "bitcoin")
    if market == "equity":
        return None if own in SP500_TRACKERS else "SPY"
    return None
RS_MONTHS = (1, 3, 6, 12)
RS_AVERAGE = 200


def relative_strength(asset: pd.Series, bench: pd.Series) -> dict | None:
    """The ratio asset / benchmark on the dates both have: its change over 1, 3, 6 and 12 calendar months and whether
    it is above its own 200-date average."""
    a = pd.Series(asset.dropna().to_numpy(dtype=float), index=_naive(asset.dropna().index).normalize())
    b = pd.Series(bench.dropna().to_numpy(dtype=float), index=_naive(bench.dropna().index).normalize())
    a, b = a[~a.index.duplicated(keep="last")], b[~b.index.duplicated(keep="last")]
    ratio = (a / b).dropna()
    ratio = ratio[(ratio > 0) & np.isfinite(ratio)]
    if len(ratio) < 30:
        return None
    judged, now = ratio.index[-1], float(ratio.iloc[-1])
    out = {"date": judged}
    for months in RS_MONTHS:
        then = judged - pd.DateOffset(months=months)
        at, old = ta_core.close_on_or_before(ratio, then)
        ok = old is not None and at >= then - pd.Timedelta(days=7)
        out[f"change_{months}m"] = (now / old - 1) * 100 if ok else None
    out["above_200_average"] = bool(now > ratio.iloc[-RS_AVERAGE:].mean()) if len(ratio) >= RS_AVERAGE else None
    return out


@signal(
    id="strength.relative", version=1, name="Relative strength (vs S&P 500 or Bitcoin)", category="trend",
    output=OBSERVATION, unit="mixed (labelled fields)", scope=SCOPE_ASSET, timeframes=("1D",), requires=("candles",),
    calculation=("ratio = the asset's daily close / the benchmark's daily close on the dates both have: shares against "
                 "the S&P 500 (SPY, the fund that tracks it), coins against BTC-USD, both in the same price convention (splits adjusted, dividends "
                 "left out on both sides). change_1m, change_3m, change_6m, change_12m = the ratio's change since the "
                 "shared date on or before the same calendar date 1, 3, 6 and 12 months earlier, in %. "
                 "above_200_average = the ratio above its own simple average of the last 200 shared dates."),
    interpretation=("Whether the asset has been doing better (+) or worse (-) than its market. Stronger than the S&P 500 can "
                    "mean falling less than the S&P 500. Descriptive."),
    limitations=("Price only: a share paying a high dividend reads weaker by about its extra yield. Shares listed "
                 "outside the US are measured against the S&P 500 too, for now, on the last day both have closed (until New York "
                 "closes, that is the day before). Unknown for the S&P 500, the funds that track it (SPY, IVV, VOO, SPLG) and Bitcoin themselves, "
                 "commodities and forex."),
    polarity="up = stronger than the benchmark",
)
def relative(ctx, timeframe, params):
    frame, loaded, failed = closed_candles(ctx, timeframe, 30)
    if failed:
        return failed
    market = _market(ctx)
    bench = benchmark_id(ctx, market)
    if bench is None:
        return _unknown(ctx, "Relative strength is for shares (against the S&P 500) and coins (against Bitcoin), "
                             "not the S&P 500 fund or Bitcoin themselves.")
    other = ctx.candles_of(bench, timeframe)
    if other.get("error") or other.get("frame") is None:
        return _unknown(ctx, other.get("error") or f"No {bench} candles.")
    from .context import confirmed_frame
    bframe = confirmed_frame(other)
    if bframe is None or bframe.empty:
        return _unknown(ctx, f"No closed {bench} candles.")
    behind = _naive(bframe.index)[-1].normalize() < _naive(frame.index)[-1].normalize()
    abroad = market == "equity" and "." in str(ctx.asset_id)       # e.g. 7203.T, SHEL.L: their close comes before SPY's
    if behind and not abroad:
        return _unknown(ctx, "The benchmark's newest close is older than the asset's: not comparable yet.")
    if behind:            # a share listed abroad: judged on the last day both have closed, and labelled with that day
        shared = _naive(frame.index).normalize().isin(_naive(bframe.index).normalize())
        frame = frame[shared]
        if frame.empty:
            return _unknown(ctx, "No day closed by both the share and the S&P 500.")
    rs = relative_strength(frame["close"], bframe["close"])
    if rs is None:
        return _unknown(ctx, "Too little shared history with the benchmark.")
    value = {f"change_{m}m": _r(rs[f"change_{m}m"], 2) for m in RS_MONTHS}
    value["above_200_average"] = rs["above_200_average"]
    result = _ok(ctx, loaded, timeframe, frame, value, {"benchmark": bench, "ratio_date": rs["date"].date().isoformat()})
    # known only once both closes are in: the later of the asset's close and the benchmark's on that day
    same_day = bframe.index[_naive(bframe.index).normalize() == rs["date"]]
    if len(same_day):
        import chart_data
        from .core import iso
        bench_end = chart_data.candle_end(pd.Timestamp(same_day[-1]), timeframe,
                                          "crypto" if ctx.kind == "crypto" else "equity", other.get("session"))
        if iso(bench_end) > result.available_at:
            result.available_at = iso(bench_end)
    return result
