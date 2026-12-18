# Provided Groups v4: exact rules on the fixed signals (18 Dec 2026), for trader and quant review

Scope (Angus, firm): day, swing and position traders; crypto, shares, commodities, forex. A Group is a reading (labels),
not a tested claim; Sets are tested. Names never change. No market-specific engine logic: a member that can't be read
in a market is skipped there (F7) and the market icon greys out. Labels are at most 24 characters. Rules are ordered:
the first that is true wins; Unknown stops the list (the engine's existing rule).

Style tag per Group: Day (15m-4h), Swing (daily), Position (weekly). Shown beside the four market icons.

Agreed direction (Angus, 17 Dec): everything provided today stays, with clearer labels; the six WaveTrend Groups merge
into two now that skipped members work; ten new Groups.

## A. Kept: same calculation, same name, clearer labels

1. Recent structure break (structure.breaks, 1D, last 3 candles). Swing. All markets.
   Labels, in order:
   - Both ways: an up and a down break in the last 3 candles
   - Turned up: a CHoCH up (first break against the prior trend)
   - Broke up: a BOS up (break with the trend) or an unclassified up break
   - Turned down: a CHoCH down
   - Broke down: a BOS down or an unclassified down break
   - otherwise No break
   Why: the swing trader's "has structure just changed?" question. CHoCH vs BOS matters: a reversal Set wants Turned
   up; a continuation Set wants Broke up.

2. Recent bullish structure break (4-hour) (structure.breaks, 4h, last 2 candles). Day. All markets.
   Labels: Turned up (CHoCH), Broke up (BOS), otherwise None.
3. Recent bearish structure break (4-hour): Turned down, Broke down, otherwise None.
   Note: shares have two 4-hour candles a day (09:30-13:30, 13:30-16:00), so "last 2 candles" is one session.

4. Recent bullish RSI divergence (1-hour) (ta.divergence RSI, 1h, last 3 candles). Day. All markets.
   Labels: Regular (reversal signal), Hidden (trend continuation), otherwise None. Regular is checked first.
5. Recent bearish RSI divergence (1-hour): Regular, Hidden, otherwise None.

6. Trend, 7. Trend (weekly), 8. Stretch, 9. Flow: unchanged (calculation, thresholds and labels).

## B. Merged: six WaveTrend Groups become two

10. Bullish WaveTrend divergence. 11. Bearish WaveTrend divergence. Day and swing. All markets.
   Members: ta.divergence WaveTrend (left 5, right 5, gap 5-60, active 10: today's settings) on 1D, 12h, 4h and 1h;
   a member counts when it has a confirmed divergence of that side (regular or hidden) in its last 10 candles.
   Labels: 2+ timeframes (at least 2 members), 1 timeframe, otherwise None.
   The 12-hour member is skipped for shares (no 12-hour candles), so shares count over 3 timeframes, the rest over 4.
   Replaces the six: "... on any of / on 2+ of the daily to 1-hour timeframes" (crypto, bullish and bearish) and
   "... on any of the weekly to 1-hour timeframes" (shares). Provided Sets that used them switch to the merged Group
   with the matching label (any = 1 timeframe or 2+ timeframes; 2+ = 2+ timeframes).
   Weekly is left out on purpose: WaveTrend needs 80 weekly candles (about 18 months), so with weekly in, every asset
   younger than that would read Unknown on both Groups (found on Solana's history). A weekly divergence "recent within
   10 candles" is 10 weeks old, which also doesn't belong in a count beside a 1-hour one. Change to note: shares lose
   the weekly member they have today; crypto is exactly as today.
   Naming: the six old names list timeframes that no longer fit; the two new names are their shared stem. Saved
   copies of the old six keep working.

## C. New Groups

12. Trend (4-hour): Trend's own three parts (moving averages 50/200, Ichimoku, MACD line) on 4-hour candles, same
    weights, same thresholds (Bullish >= +0.3, Bearish <= -0.3, else Neutral). Day. All markets.
13. Trend (1-hour): the same on 1-hour candles. Day. All markets.
    Why: day traders trade with the intraday trend; using Trend's recipe keeps one meaning of "Trend" everywhere.
    Note: on shares, 50 four-hour candles are about 25 sessions, 200 about 100 sessions.

14. Short-term pullback (RSI 2) (rsi.level length 2, 1D; ma.line SMA 200, 1D). Swing. All markets.
    Labels: Dip in uptrend (RSI(2) < 10 and close above the 200-day SMA); Pop in downtrend (RSI(2) > 90 and close
    below the 200-day SMA); otherwise None.
    Why: the classic 2-5 day mean-reversion entry (Connors). Stretch is the 1-4 week view; this is the 2-5 day one.
    Labels deliberately differ from the Sets "Pullback in an uptrend" / "Rally in a downtrend" (Trend + Stretch).

15. Volatility state (bollinger.position band_width_percentile, 1D; volatility.atr_trend atr_pct_percentile, 1D).
    Swing. All markets. Percentiles are over the last 252 candles.
    Labels: Squeeze (band width at or below its 20th percentile); Expanded (ATR at or above its 80th percentile);
    otherwise Normal.
    Why: breakout Sets want a Squeeze before the break; trend-following Sets cut size or skip in Expanded.

16. Breakout (breakout.channel 52w and 55, 1D). Swing / Position. All markets.
    Labels, in order: New 52-week high (first close above the 52-week high in the last 3 candles); New 52-week low;
    New 55-day high (first close above the 55-day channel in the last 3 candles); New 55-day low; Near 52-week high
    (within 5% of it); otherwise None. Young listings use their high since listing (since_listing = yes).
    Why: the 52-week high is the momentum trader's level (George & Hwang); 55-day is the Turtle channel.

17. Relative strength (strength.relative, 1D; shares vs the S&P 500, crypto vs Bitcoin). Swing / Position.
    Crypto and shares only (commodities and forex grey out; Bitcoin itself is skipped).
    Labels: Stronger (6-month change against the benchmark > 0 and the ratio above its 200-day average); Weaker (both
    the other way); otherwise Mixed.

18. Event risk (dates.earnings 1D; dates.rate_decision 1D; tides.storm 1D). Day / Swing. All markets (earnings is
    skipped outside shares; the rate decision is the Fed's, plus both banks of a forex pair).
    Labels, in order: Earnings due (report within 5 days); Rate decision due (within 2 days); Macro release due (US CPI
    or jobs report today or tomorrow); otherwise Clear.
    Why: the usual veto: "don't open a swing trade into earnings", "don't trade the hour before CPI".

19. Crypto flush (positioning.liquidation_sweep, 1h, the last 6 hours). Day. Crypto only.
    Labels: Longs flushed, held (a confirmed long sweep and price reclaimed the sweep level); Longs flushed (a
    confirmed long sweep); Shorts squeezed (a confirmed short sweep); otherwise None.
    Why: the crypto day trader's reversal entry after a liquidation cascade.

20. Session VWAP position (level.avwap anchor = day, 15m). Day. Crypto, shares, commodities; forex greys out (no
    volume). Labels, in order: Reclaimed VWAP (crossed up on the last candle); Lost VWAP (crossed down); At VWAP
    (within 0.25 ATR); Above VWAP; otherwise Below VWAP.
    Why: the intraday institutional reference; above = buyers in control for the session.

21. Opening range breakout (levels.session opening range 30 minutes, 15m). Day. All markets.
    Labels, in order: No opening range (before the range has formed today, or a market with none: metals' opens at
    08:10-08:30 sit on no 15-minute boundary); Broke up (the first close above the range today); Broke down; otherwise
    Inside range. Crypto's range is a convention (from 00:00 UTC), stated in the signal's note.
    Volume is deliberately not in this Group: forex has none and commodity volume isn't comparable across rolls, and a
    skipped member would let an "on volume" label fire with no volume behind it (found in the synthetic check). A Set
    adds Relative volume (time of day) >= 1.5 where volume exists.

## How they build Sets (examples)
- Swing long: Trend Bullish + Short-term pullback Dip in uptrend + Event risk not Earnings due.
- Breakout: Volatility state Squeeze (within 10 days) then Breakout New 55-day high + Flow Buying.
- Position: Trend (weekly) Bullish + Relative strength Stronger + Breakout Near 52-week high.
- Day long: Trend (1-hour) Bullish + Opening range breakout Broke up + Relative volume
  (time of day) >= 1.5 + Session VWAP position Above VWAP +
  Event risk not Macro release due.
- Crypto reversal: Crypto flush Longs flushed, held + Bullish WaveTrend divergence 1 timeframe or more + Trend (4-hour)
  not Bearish.
- Reversal: Recent structure break Turned up + Recent bullish RSI divergence (1-hour) Regular.

## Questions for the reviewers
- Every threshold and window: right as trading practice? (RSI(2) 10/90; 20th/80th percentiles; 5% near the 52-week
  high; 3-candle windows; earnings 5 days; rate decision 2 days; VWAP 0.25 ATR.)
- Label order where two could be true (Squeeze vs Expanded; 52-week vs 55-day; flush with both sides).
- Anything here that no realistic Set uses, or any repeated idea?
- Check the examples on real history (script results attached).
