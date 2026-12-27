# Signal catalogue

Generated from the registry (`signal_library.REGISTRY.catalogue()`) by `signal_catalogue_doc.py`. Regenerate after any definition change.

### Earnings — `dates.earnings@2`

- **Category:** company · **Output:** observation · **Unit:** days · **Scope:** asset
- **Timeframes:** 1D · **Data:** candles
- **Calculation:** Version 2 (16 Dec 2026): as version 1, but the SEC report history is kept current by two reads a weekday, a confirmed date is kept through its own reaction day (never "due any day" on the day it lands), and when the share's SEC read failed, days since the last report is unknown and an overdue answer says it couldn't be checked. Calendar days from the last closed daily candle to the first session that carries the next earnings report's reaction (a report after the close counts to the next trading day, so a Friday evening report counts to Monday; before the open or at an unknown time, to the report day), and days since the last report's reaction (0 = the reaction day). Before 14 Dec 2026 the next date is estimated as last year's same-quarter report + 364 days (SEC 8-K filings), and a report counts as known only once it was filed; from 14 Dec 2026 the date the company or Yahoo shows that day (confirmed or estimated). US shares in the S&P 500.
- **Interpretation:** How close the next earnings report is. A report can move the price well past a stop overnight. Overdue means the report is late against last year's timing: it could come any day, which is the highest risk of a gap, not an absence of risk.
- **Limitations:** Estimated dates are typically within a week of the actual one. Shares outside the S&P 500, funds, crypto, forex and commodities have no answer.

### Earnings drift — `insights.earnings_drift@1`

- **Category:** company · **Output:** observation · **Unit:** score · **Scope:** asset
- **Timeframes:** 1D · **Data:** candles, insights
- **Parameters:** `recorded_only` = False (only days recorded on the day, never days rebuilt from a feed's history (for studies))
- **Calculation:** After the latest report, when the earnings surprise and the next-day move agree: 5 points per 1% surprise plus 8 per 1% move (at most 100), signed by the move, fading to 0 over 60 days; 0 when they disagree. Stocks only.
- **Interpretation:** Prices often keep drifting the way of a clear surprise for weeks after a report.
- **Limitations:** New in December 2026 and descriptive: recorded daily from then (some rebuilt from the feed's own history); not yet tested for what followed it. Missing when the asset hasn't been looked up.

### Insider buying — `insights.insider_buying@1`

- **Category:** company · **Output:** observation · **Unit:** score · **Scope:** asset
- **Timeframes:** 1D · **Data:** candles, insights
- **Parameters:** `recorded_only` = False (only days recorded on the day, never days rebuilt from a feed's history (for studies))
- **Calculation:** Open-market purchases by insiders in the last 90 days: 30 points for each insider buying outside their usual pattern, plus up to 40 for their money (10 per tenfold above $10,000); 0..100. Insiders who bought in the same month in each of the three years before (routine buyers) add only 5 points each, and their money is not counted (if the SEC filing history cannot be read, every buy counts in full). Selling never counts. US stocks.
- **Interpretation:** Insiders buying their own company's shares with their own money. Higher is more and bigger buying.
- **Limitations:** New in December 2026 and descriptive: recorded daily from then (some rebuilt from the feed's own history); not yet tested for what followed it. Missing when the asset hasn't been looked up.

### Bitcoin spot ETF net flows — `flows.btc_etf@1`

- **Category:** flows · **Output:** observation · **Unit:** USD · **Scope:** market:bitcoin
- **Timeframes:** 1D · **Data:** capital_flows
- **Parameters:** `point_in_time` = False (ignore backfilled history (for research replays))
- **Calculation:** From stored daily observations (TFTC tracker): the latest session's total net flow; sums over the last 5 and 20 sessions; the previous 5-session sum and the change between them (acceleration); and each fund's latest flow. Each day uses its latest revision; first_seen and backfill are kept.
- **Interpretation:** Net creations minus redemptions across US spot Bitcoin ETFs: observed money moving into or out of the funds. Market context for Bitcoin; it is not a forecast.
- **Limitations:** Published after the US session (at least one day late) and the newest day can be revised. US trading days only. Values before Angstrom started collecting are a backfill: when they were really published is not known.

### Stablecoin supply change — `flows.stablecoin_supply@1`

- **Category:** flows · **Output:** observation · **Unit:** USD · **Scope:** market:crypto
- **Timeframes:** 1D · **Data:** capital_flows
- **Parameters:** `point_in_time` = False (ignore backfilled history (for research replays))
- **Calculation:** From stored daily totals (DefiLlama, all stablecoins): latest supply; change over 7 and 30 calendar days in US$ and %; the 7-day change before that and the difference between them (acceleration).
- **Interpretation:** Net issuance of stablecoins: more dollars available on crypto rails. It is not evidence that money entered Bitcoin or any particular coin.
- **Limitations:** A daily total; issuer mints and burns can be lumpy. The newest day can be revised. History loaded on the first run is a backfill.

### Bollinger Bands (20, 2) — `bollinger.position@1`

- **Category:** momentum · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Calculation:** Where the close sits between the 20-candle Bollinger bands (2 standard deviations): 0 = lower band, 1 = upper band. Band width = (upper - lower) / middle, and its percentile among up to 252 earlier candles (earlier candles only, ties count half, at least 60); bands = compressed below the 20th percentile (the squeeze), expanded above the 80th, else normal. standard_score is this candle's Bollinger Bands (20, 2) part of the Stretch reading, on -1..+1 (positive = up or stretched up), computed by signals_v2.component_bollinger (definitions fingerprint recorded in the evidence).
- **Interpretation:** Near 1: at the upper band. A compressed band (the squeeze) means unusually quiet trading; it says nothing about which way a later move goes. Standard score (Stretch reading): tanh(2 x (position - 0.5)). Descriptive; not a forecast.
- **Limitations:** Bands widen in volatile periods, so the same position means a different move. The percentile needs 60 earlier candles. Band width uses closes only; overnight gaps count only through the close, so it can read calm while ATR reads high. On timeframes other than 1D the standard score is daily-derived scaling.

### Candle (colour, close vs previous, body size) — `candle.shape@1`

- **Category:** momentum · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `average` = 10 (candles in the average body size)
- **Calculation:** On the last closed candle: colour = green when close > open, red when close < open; close_vs_previous = higher or lower than the previous candle's close (how far: Price change, 1 candle); body = |close - open|; body_vs_average = body / the average body of the last `average` candles (this one included, as TradingView's ta.sma); body_share_of_range = body / (high - low). Patterns (phase 5): engulfing = up when the previous candle closed down, this one closed up, its body covers the previous body (open at or below the previous close, close at or above the previous open), is strictly larger, and is at least the average body of the `average` candles before it (this one not counted); down is the mirror; engulfing_body_ratio = this body / that average, on an engulfing candle only. pin_bar = up when the lower wick is at least two thirds of the range and the range is at least one ATR(14) of the candle before; down when the upper wick is. *_ago = candles since the last one within 20 (0 = this candle; empty when none in 20).
- **Interpretation:** What the last candle did, and whether it is an engulfing candle or a pin bar. Patterns time an entry inside a setup other signals find; on their own they have little or no edge (a pin bar at support is a Group: pin bar + a level signal). A strong green candle has body_vs_average above 1. Descriptive.
- **Limitations:** One candle is noisy, and gaps between sessions (shares) make the previous close less comparable; earnings gaps distort patterns on shares. The crypto daily candle closes at 00:00 UTC, an arbitrary cut, and the patterns depend on it.

### Candle pressure (Sonar) — `flow.money@1`

- **Category:** momentum · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `period` = 60 (candles averaged); `multiplier` = 150 (scale (default 150))
- **Calculation:** On the last closed candle: value = the simple average over `period` candles of ((close - open) / (high - low)) x multiplier, less 2.5 (the published open-source money-flow area). direction = up when the value is above zero, down when below. rising = higher than one candle before.
- **Interpretation:** Whether candles have, on balance, been closing above their opens (up, green) or below (down, red), and whether that is growing: the Sonar's "money flow" area, though it uses no volume. Agreement or disagreement across timeframes is how it is usually read. Descriptive.
- **Limitations:** Built from candle shapes only: no volume, no order flow. The built-in 2.5 offset puts zero at an average body of about +1.7% of the candles' range (at the default scale of 150), so an evenly balanced market reads slightly below zero (down). A doji (open = close) counts as nothing. Slow by design (60 candles).

### Momentum direction — `momentum.direction@1`

- **Category:** momentum · **Output:** direction · **Unit:** label · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Calculation:** On the last closed candle: up when the MACD(12,26,9) histogram is above 0 and RSI(14) is above 50; down when the histogram is below 0 and RSI below 50; otherwise mixed. The histogram's change over the last 3 candles is shown as evidence (rising/falling).
- **Interpretation:** Which way short-term momentum points on this timeframe, separate from the moving-average trend.
- **Limitations:** Momentum turns early and often; in ranges it flips back and forth.

### Sonar dot build-up (experimental) — `osc.dot_pressure@1`

- **Category:** momentum · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `start` = 30 (how far from zero the blue wave must be before any build-up shows); `gap_scale` = 15 (the gap between the two waves that counts as far apart (0 closeness)); `level` = 60 (pressure at or above this counts as building)
- **Calculation:** Closed candles. WaveTrend (9, 12, 3) as the Sonar strip: WT1 (light-blue) and WT2 (blue). Red pressure = 100 × depth × closeness × narrowing, where depth = (WT2 − start) / (53 − start) clipped to 0..1, closeness = 1 − (WT1 − WT2) / gap_scale clipped to 0..1 (0 when WT1 is not above WT2), narrowing = 1 when WT1 − WT2 is smaller than on the candle before, else 0.6. Green mirrors it: depth = (−WT2 − start) / (53 − start), closeness from WT2 − WT1. Each candle uses only its own and earlier candles. building = red or green when that pressure is at or above `level` (the stronger one), else none; building_candles = how many candles in a row it has been so; red_change and green_change = the change since the candle before.
- **Interpretation:** How close the wave is to printing a big Sonar dot right now: deep in the overbought (or oversold) zone with the two waves converging. A strong build-up often comes before a big dot, but the wave can turn away without one. Descriptive; not a forecast.
- **Limitations:** Experimental: a home-made reading, not a published indicator. It scores how close WaveTrend is to printing a big dot, using simple weights that were not fitted to outcomes or tested on history. Needs about 40 closed candles.

### Stoch RSI (OHLC4) — `osc.stoch_rsi@1`

- **Category:** momentum · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `rsi_length` = 14 (RSI length); `stoch_length` = 14 (candles in the RSI's high-low range); `smooth_k` = 3 (smoothing of %K); `smooth_d` = 3 (%D: the average of %K); `overbought` = 80 (both curves at or above this: overbought); `oversold` = 20 (both curves at or below this: oversold); `lookback` = 50 (candles searched for each marker; one not found reads this number)
- **Calculation:** RSI (Wilder) of OHLC4 = (open + high + low + close) / 4; its position in its own range over stoch_length candles, 0 to 100, smoothed into %K (SMA smooth_k) and %D (SMA of %K, smooth_d). zone = overbought when %K and %D are both at or above `overbought`, oversold when both at or below `oversold`, else neutral. cross = %K crossing %D on the last closed candle. Candles ago (0 = the last closed candle, `lookback` = none in the window) for: any cross up, any cross down, turned_up_from_oversold = a cross up while both were oversold (on the cross candle or the one before), turned_down_from_overbought = a cross down while both were overbought.
- **Interpretation:** Where the two Stoch RSI curves sit and when they last crossed, the way many traders read them: a turn up from oversold, or down from overbought, then a look up the chart for a printed dot. Descriptive; not a forecast.
- **Limitations:** Pinned near 0 or 100 in strong trends, where crosses repeat. Needs about 40 closed candles.

### WaveTrend momentum (Sonar) — `osc.wavetrend@1`

- **Category:** momentum · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `channel` = 9 (channel length (the EMA of price and of its distance)); `average` = 12 (average length (smooths the wave, WT1)); `signal` = 3 (signal line length (WT2 = simple average of WT1)); `overbought` = 53 (overbought line (default 53; a stronger line at 60)); `oversold` = -53 (oversold line (default -53; a stronger line at -60)); `lookback` = 50 (candles searched for each turn; none found reads this number); `snake_gap` = 4 (snake eyes: the second turn comes at most this many candles after the first); `snake_zone` = any (snake eyes: any two turns, or only turns beyond the overbought / oversold lines)
- **Calculation:** LazyBear's WaveTrend on the last closed candle: ap = (high + low + close) / 3; esa = EMA(ap, channel); d = EMA(|ap - esa|, channel); ci = (ap - esa) / (0.015 x d); WT1 = EMA(ci, average); WT2 = SMA(WT1, signal). zone = overbought when WT2 is at or above the overbought line, oversold at or below the oversold line, else neutral. cross = up when WT1 moved above WT2 on this candle, down when below. Candles ago (0 = on the last closed candle, `lookback` = none in the last `lookback` candles): cross_up_ago / cross_down_ago for each cross (the Sonar strip's small dots); turned_up_from_oversold_ago = a cross up while WT2 is at or below the oversold line (the big green dot); turned_down_from_overbought_ago the mirror (the big red dot); snake_eyes_up_ago / snake_eyes_down_ago = a cross at most snake_gap candles after the previous one of the same direction (both beyond the lines when snake_zone is extreme). Defaults are the published open-source ones.
- **Interpretation:** Where the momentum wave is and whether it just turned. A turn up from oversold is what many traders mark as a possible bounce point, to be read with the trend and other timeframes. Descriptive; not a forecast.
- **Limitations:** Oscillators stay overbought or oversold for long stretches in strong trends, and turns repeat. Needs about 50 closed candles. Settings change the readings; the defaults follow the published open-source recreation, not any one trader's chart.

### Price change (N candles) — `price.change@1`

- **Category:** momentum · **Output:** observation · **Unit:** % and expected moves · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `candles` = 7 (candles back to compare the close with)
- **Calculation:** On the last closed candle: change_pct = close-to-close change over N candles; expected_move_pct = ATR(14) as % of the close x sqrt(N); move_in_expected_units = change / expected; standard_score = tanh(change / expected) (with N = 7 this is the Stretch reading's 7-candle move part).
- **Interpretation:** How large the recent move is for this asset, in its own typical moves: about 1 is ordinary, 2 or more is large, 3 or more is extreme. Descriptive; not a forecast.
- **Limitations:** N daily candles is N trading days on shares (about N/5 weeks) and N calendar days on crypto. On other timeframes it is N of those candles.

### RSI — `rsi.level@1`

- **Category:** momentum · **Output:** observation · **Unit:** 0-100 · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `length` = 14 (candles in the RSI (14 is the usual; 2 or 3 for short pullbacks))
- **Calculation:** Relative Strength Index over `length` candles (Wilder's averages, as TradingView's ta.rsi); 14 by default. The standard score is given for length 14 only (the Stretch reading uses 14). standard_score is this candle's RSI part of the Stretch reading, on -1..+1 (positive = up or stretched up), computed by signals_v2.component_rsi (definitions fingerprint recorded in the evidence).
- **Interpretation:** How strongly recent closes have risen versus fallen. With 14, 70 and 30 are the usual overbought and oversold lines; with a short length (2 or 3) the practice is 90 and 10 (95 and 5), used inside a longer trend, to find short pullbacks. Standard score (Stretch reading, length 14 only): (RSI - 50) / 30, clipped to -1..+1 (80 = +1, 20 = -1). Descriptive; not a forecast.
- **Limitations:** Stays stretched for long periods in strong trends; a short length swings between the extremes often. On timeframes other than 1D the standard score is daily-derived scaling.

### Sonar markers — `sonar.markers@1`

- **Category:** momentum · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `lookback` = 50 (candles searched for each marker; one not found reads this number)
- **Calculation:** Closed candles. Band: exponential averages of the close over 5, 11, 15, 18, 21, 24, 28 and 34 candles. Markers (the published open-source formulas): red diamond = WaveTrend (9, 13, 3) WT1 crosses below WT2; blood diamond = a red diamond and a red cross (EMA 5 crossing below EMA 11) on the same candle; yellow cross = a red diamond with WT2 between −80 and 45, RSI 14 between 15 and 30 and candle pressure (SMA 60 of (close − open) / range × 150) below −5; strength candle = open above EMA 11 and EMA 34, this and the previous candle green, no red diamond or red cross. Each reads candles ago: 0 = on the last closed candle, `lookback` = not in the last `lookback` candles. band = above when the close is above every average, below when below every one, else inside; band_order = rising when each average is above the next slower one, falling when below, else mixed. The chart's other Sonar symbols are other signals' answers: the average crosses (trend turn, green and red dot, red cross) are Two moving averages (EMA 11/15, 11/34, 5/11); the big dots and snake eyes are WaveTrend's.
- **Interpretation:** Which of the Sonar's own chart symbols were printed, and how recently, so a rule can say "a yellow cross in the last 3 candles". A yellow cross marks the wave turning down while RSI is already low (15 to 30) and candle pressure is clearly negative: selling still has the upper hand. A caution against buying the dip, not a forecast. Descriptive.
- **Limitations:** Recreations of a paid, closed indicator: they may differ from it on some candles. The diamonds use WaveTrend (9, 13, 3) as the original does, so they can disagree with WaveTrend's (9, 12, 3) turns. Needs about 70 closed candles.

### Stochastic (14, 3, 3) — `stochastic.level@1`

- **Category:** momentum · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `price` = close (price used: the close (standard), or OHLC4 = (open + high + low + close) / 4); `length` = 14 (candles in the high-low range); `smooth_k` = 3 (smoothing of %K); `smooth_d` = 3 (%D: the average of %K); `overbought` = 80 (overbought line); `oversold` = 20 (oversold line); `lookback` = 50 (candles searched for a cross or turn; none found reads this number)
- **Calculation:** On the last closed candle, with price = the close (or OHLC4): %K = SMA(100 x (price - lowest low) / (highest high - lowest low), smooth_k) over `length` candles, %D = SMA(%K, smooth_d) (TradingView's slow Stochastic). zone = overbought at or above the overbought line, oversold at or below the oversold line, else neutral. cross = %K crossing %D on this candle; cross_up_ago / cross_down_ago = candles since the last cross; turned_up_from_oversold_ago = candles since %K last crossed up through %D with %D at or below the oversold line (mirror for overbought). standard_score = (%K - 50) / 50, clipped to -1..+1; with the standard settings (close, 14, 3, 3) this is the Stretch reading's Stochastic part, otherwise the same formula on this %K.
- **Interpretation:** Where price sits in its recent high-low range, smoothed, and whether it just turned. Near 100: closing near recent highs. Descriptive; not a forecast.
- **Limitations:** Stays pinned near 0 or 100 in strong trends; turns repeat in sideways markets. OHLC4 includes the open, so on shares that gap overnight it reads differently from the close. No value while the range is zero.

### Divergence — `ta.divergence@2`

- **Category:** momentum · **Output:** events · **Unit:** events · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `left` = 5 (bars before a swing point that must be lower (highs) / higher (lows)); `right` = 5 (bars after it needed to confirm it; this is the confirmation delay); `min_gap` = 5 (fewest bars between the two swings); `max_gap` = 60 (most bars between the two swings); `lookback` = 150 (candles back to report confirmed divergences); `active_bars` = 30 (candles a confirmed divergence stays active before it expires); `oscillator` = rsi (the momentum line compared with price swings: RSI(14), the MACD(12,26,9) histogram or line, or the Sonar's WaveTrend)
- **Calculation:** Confirmed swing lows/highs (pivot rule, left/right bars). For consecutive swings of the same kind, min_gap..max_gap bars apart, take the oscillator's lowest/highest value within 2 bars of each swing (never past the confirmation bar). The oscillator is RSI(14) (default), the MACD(12,26,9) histogram or line, or WaveTrend's slow line (WT2). Regular bullish: lower price low, higher oscillator low. Hidden bullish: higher price low, lower oscillator low. Regular bearish: higher price high, lower oscillator high. Hidden bearish: lower price high, higher oscillator high. Confirmed when the second swing is confirmed; invalidated by a close beyond the second swing's price within the next active_bars candles, otherwise expired after active_bars candles (active until then). bullish_ago / bearish_ago (and each of regular_bullish_ago, hidden_bullish_ago, regular_bearish_ago, hidden_bearish_ago) = candles since the latest such divergence still standing was confirmed; `lookback` when there is none. Needs 60 closed candles (80 with WaveTrend, which takes about 30 to settle). Several timeframes at once: a Group of this signal on each timeframe. v2 (19 Dec 2026): the oscillator is worked out from the last W closed candles only (W = 300 for RSI and MACD, 150 for WaveTrend, plus lookback + max_gap + left + right + 2, at most 500; all of the history when there is less), and its values are rounded to 9 significant figures before the swings are picked, so the same moment always gives the same swings.
- **Interpretation:** Regular divergence: price makes a new extreme the indicator does not confirm (possible exhaustion). Hidden divergence: price holds a higher low / lower high while the indicator overshoots (possible continuation). Each event lists the price and indicator swing points, when it was confirmed, the confirmation delay and the price that invalidates it. Not a trade signal by itself.
- **Limitations:** Confirmation needs `right` closed candles after the swing, so events arrive late by design. In strong trends regular divergences can repeat many times before any turn. Swing settings change what counts.

### News on the asset — `news.asset@1`

- **Category:** news · **Output:** observation · **Unit:** counts, mood and labels · **Scope:** asset
- **Timeframes:** 1h · **Data:** news, candles
- **Parameters:** `hours` = 6 (the recent window, in hours)
- **Calculation:** From the news wire's events about this asset that two or more outlets carried, as known at the time: how many events and outlets in the last `hours`, against the asset's usual (the 7 days before); their outlet-weighted mood (-1 to +1) and its swing from the `hours` before; whether a market-wide shock broke (a story 10 or more outlets carried within 3 hours, in the last `hours`, clearly good or bad); the price move over `hours` in usual moves (the mean hourly move of the last 30 days, scaled by the square root of the hours), and a quiet move: 2 or more usual moves with no event behind it. Sell the news: an event that was expected (tagged so, or in the news for 2 days or more) landed in the last day with clearly good news carried by 4 or more outlets, after the 7 days before it rose 1.5 or more usual weekly moves ('watch'), and the price is now below where it was when the news landed ('showing'). Bad news priced in mirrors it. Also: days to the next scheduled event a headline named for this asset.
- **Interpretation:** How much news there is on the asset, which way it reads, and whether the price agrees. A quiet move is a price move with no story behind it (a flush or squeeze rather than news). Sell the news: good news that was already expected and already in the price can mark a top; bad news priced in can mark a bottom.
- **Limitations:** AI-tagged headlines, not articles; tags can be wrong. Ripples' history starts on 3 Dec 2026 and outlets have been stamped with when the wire found them since 7 Dec 2026, so replays before then count fewer outlets. Small assets often have no news at all ('none'), which says nothing either way. Not tested for what followed.

### Speculator positioning — `drivers.positioning@1`

- **Category:** positioning · **Output:** observation · **Unit:** score · **Scope:** asset
- **Timeframes:** 1D · **Data:** drivers
- **Calculation:** Big speculators' net position (long minus short contracts, CFTC Commitments of Traders) as a percentile of its last 3 years, turned into −100 (most short) .. +100 (most long). Weekly, as of Tuesday. For a pair quoted against the dollar the other way round (USD/JPY), the future is read upside down.
- **Interpretation:** How one-sided speculators are. Near +100 or −100 is often read as a crowded trade.
- **Limitations:** New in December 2026: each value counts from when it was first seen, recorded daily from 13 Dec 2026; not yet tested for what followed it. Commodities and currencies only.

### Rate gap trend — `drivers.rate_gap@1`

- **Category:** positioning · **Output:** observation · **Unit:** score · **Scope:** asset
- **Timeframes:** 1D · **Data:** drivers
- **Calculation:** The interest-rate gap between a pair's two currencies (base minus quote: the Fed's target, the ECB's deposit rate, others the 3-month interbank rate, from FRED) and its change over 3 months: one point of widening = +100, narrowing = −100.
- **Interpretation:** gap: the interest gap in your favour (+) or against you (−) when holding the pair (buying the first currency); reversed for a short. change_3m: whether it is moving in the pair's favour (+) or against it (−). eToro's overnight fee is set by eToro and is usually still a charge even when the gap is in your favour. Price trends on currency pairs leave this carry out. Currency pairs only.
- **Limitations:** New in December 2026: each value counts from when it was first seen, recorded daily from 13 Dec 2026; not yet tested for what followed it. Commodities and currencies only. Only the Fed and ECB rates are policy rates; the others are the 3-month interbank rate (OECD, monthly, published weeks late). Unknown after 120 days without a new value.

### Stocks against normal — `drivers.stocks@1`

- **Category:** positioning · **Output:** observation · **Unit:** score · **Scope:** asset
- **Timeframes:** 1D · **Data:** drivers
- **Calculation:** US crude, gasoline or natural gas stocks (EIA, weekly) against the same week of the 5 years before: 10% above normal = −100, 10% below = +100.
- **Interpretation:** Comfortable supply (−) or tight supply (+). Oil, gasoline and natural gas only.
- **Limitations:** New in December 2026: each value counts from when it was first seen, recorded daily from 13 Dec 2026; not yet tested for what followed it. Commodities and currencies only.

### Crowding — `insights.crowding@1`

- **Category:** positioning · **Output:** observation · **Unit:** score · **Scope:** crypto_asset
- **Timeframes:** 1D · **Data:** candles, insights
- **Parameters:** `recorded_only` = False (only days recorded on the day, never days rebuilt from a feed's history (for studies))
- **Calculation:** From Binance futures each hour: the share of all accounts long, the gap to the top traders' money, funding and aggressive buying and selling, combined to +100 (longs crowded) … −100 (shorts crowded); the day's latest. Twelve large coins. (The stored reading runs the other way; since 13 Dec 2026 the signal turns it round, so high means longs crowded, as for Funding and Speculator positioning.)
- **Interpretation:** How one-sided the futures crowd is. Strongly positive warns that longs are crowded.
- **Limitations:** New in December 2026 and descriptive: recorded daily from then (some rebuilt from the feed's own history); not yet tested for what followed it. Missing when the asset hasn't been looked up.

### Short interest — `insights.squeeze@1`

- **Category:** positioning · **Output:** observation · **Unit:** score · **Scope:** asset
- **Timeframes:** 1D · **Data:** candles, insights
- **Parameters:** `recorded_only` = False (only days recorded on the day, never days rebuilt from a feed's history (for studies))
- **Calculation:** 3 points per 1% of the free shares sold short, 5 per day to cover, 5 per 10% rise in short interest since the month before; 0..100. Short interest is published twice a month, about 2 weeks late.
- **Interpretation:** How much of the stock is sold short, how long it would take to cover, and whether short interest has risen since last month. High short interest can fuel a sharp rise if price turns up, but in published research on US stocks it has, on average, come before weaker returns.
- **Limitations:** New in December 2026 and descriptive: recorded daily from then (some rebuilt from the feed's own history); not yet tested for what followed it. Missing when the asset hasn't been looked up.

### Options max pain — `options.max_pain@1`

- **Category:** positioning · **Output:** observation · **Unit:** % from max pain · **Scope:** asset
- **Timeframes:** 1D, 4h · **Data:** options
- **Parameters:** `min_days` = 0 (skip expiries closer than this many days (0 = the nearest expiry)); `monthly` = False (monthly expiries only (equities: third Friday; crypto: last Friday)); `near_pct` = 2.0 (within this % of max pain counts as at max pain)
- **Calculation:** From the newest stored options snapshot at or before the evaluation time: the first expiry still ahead that is at least min_days away (monthly expiries only if monthly is on). max_pain = the strike at which that expiry's open calls and puts would be worth the least. distance_pct = (price - max_pain) / max_pain x 100, with price the underlying price recorded with the snapshot. side = at when |distance_pct| <= near_pct, else above or below. days_to_expiry = time to settlement (Deribit 08:00 UTC; US options 16:00 New York) in days. expiry_week = 7 days or fewer. put_call_ratio = put / call open interest. Stale after 12 hours (crypto) or 96 hours (equities).
- **Interpretation:** How far price is from the strike where options would expire cheapest, and how soon. Some traders expect price to drift towards max pain into expiry; treat it as context.
- **Limitations:** Max pain is a description of where open options would expire cheapest, not a price target; the evidence that price is drawn to it is thin and mixed. Crypto covers Bitcoin and Ethereum only (Deribit). Equities need a listed options chain. History starts when the snapshots began (November 2026) and is replayable only from when each snapshot first reached the database.

### Funding rate (daily) — `positioning.funding@1`

- **Category:** positioning · **Output:** observation · **Unit:** % per funding interval · **Scope:** crypto_asset
- **Timeframes:** 1D · **Data:** derivatives
- **Parameters:** `days` = 7 (days averaged or compared); `lookback` = 365 (days of history the reading is ranked against)
- **Calculation:** From the stored daily funding rate of the coin's main perpetual market (the close of each finished UTC day): the latest day, the average over the last `days` days, and where that average ranks among every `days`-day average in the last `lookback` days (0 to 100). Crowded longs when it ranks 90 or more and is positive; crowded shorts when it ranks 10 or less and is negative; otherwise neutral.
- **Interpretation:** Funding is what traders betting on a rise pay those betting on a fall (or the other way round when negative) to keep their futures open. Unusually high funding means many are betting the same way; crowded markets can unwind sharply. It is a reading of positioning, not a forecast.
- **Limitations:** One market (the coin's largest stablecoin perpetual on Binance, Bybit or OKX), not every venue. Rates are per funding interval, usually 8 hours, as the exchange reports them. History before Angstrom collected it was filled in from Coinalyze's daily record.

### Liquidation levels (estimate) — `positioning.liquidation_levels@1`

- **Category:** positioning · **Output:** levels · **Unit:** price · **Scope:** crypto_asset
- **Timeframes:** 1h · **Data:** derivatives
- **Calculation:** From the stored liquidation-level estimate (open interest added over the last 7 days, spread over a typical leverage mix): the nearest and the largest estimated long-liquidation level below price and short-liquidation level above, with their distance from price in % and their estimated US$. For rules: nearest_long_price / nearest_long_distance_pct (% below price) and nearest_short_price / nearest_short_distance_pct (% above price), both positive.
- **Interpretation:** Where leveraged positions would be forced closed if price got there, by estimate.
- **Limitations:** An estimate from public open interest, not exchange order data: actual leverage and stops are unknown. Not a liquidation heatmap.

### Liquidation sweep — `positioning.liquidation_sweep@1`

- **Category:** positioning · **Output:** observation · **Unit:** labels and US$ · **Scope:** crypto_asset
- **Timeframes:** 1h · **Data:** derivatives
- **Parameters:** `hours` = 6 (how far back a sweep counts, in hours); `confirm` = 2.0 (reported liquidations in the sweep hour, times the usual hour)
- **Calculation:** From the liquidation-level estimate rebuilt each hour: the biggest hour in the window in which the price traded through estimated long levels (below) or short levels (above), how much the estimate held there (US$, and as a share of that side's whole estimated book just before), and its money-weighted price. Confirmed when the liquidations actually reported in that hour were at least `confirm` times the coin's usual hour and open interest fell in that hour (positions really closed); Unknown when that hour's reported liquidations or open interest are missing (18 Dec 2026). Reclaimed when the last close is back above the swept long level (below the swept short level).
- **Interpretation:** A long sweep that is confirmed and reclaimed is the classic flush: leveraged longs forced out, sellers exhausted, price back above. The mirror for shorts is a squeeze.
- **Limitations:** The levels are an estimate from public open interest and an assumed leverage mix, not exchange order data. Hourly: a sweep inside an hour is seen at that hour's close. Needs the record kept since 7 Dec 2026 (sweeps and the usual hour); older records give no answer.

### Liquidations — `positioning.liquidations@1`

- **Category:** positioning · **Output:** observation · **Unit:** USD · **Scope:** crypto_asset
- **Timeframes:** 1h · **Data:** derivatives
- **Parameters:** `hours` = 24 (window in hours)
- **Calculation:** Sum of reported long and short liquidations (US$) over the window across the coin's markets, the longs' share of the total, and the largest single hour. Since 7 Dec 2026 also the same amounts as a share of the open interest at the start of the window (the same scale for Bitcoin and a small coin), and compared with the coin's usual window of that length over the last 30 days (1 = usual, 3 = three times usual), from the hourly archive.
- **Interpretation:** Which side has been forced out recently, and how much, against the coin's own size and its usual. Reported data.
- **Limitations:** Exchanges under-report liquidations; totals are a floor, not the full amount. 'Compared with usual' needs 3 days of archived hours for the coin, and is empty until then.

### Long/short account ratio (daily) — `positioning.long_short@1`

- **Category:** positioning · **Output:** observation · **Unit:** longs per short · **Scope:** crypto_asset
- **Timeframes:** 1D · **Data:** derivatives
- **Parameters:** `days` = 7 (days averaged or compared); `lookback` = 365 (days of history the reading is ranked against)
- **Calculation:** From the stored daily long/short account ratio (accounts betting on a rise per account betting on a fall, the close of each finished UTC day): the latest day, its change over `days` days, and where the latest ranks among the last `lookback` days (0 to 100). More longs than usual when it ranks 90 or more; more shorts than usual when 10 or less; otherwise usual.
- **Interpretation:** Counts accounts, not money: many small accounts betting one way can sit against a few large ones. Traders often read an unusually long-heavy crowd as a sign of fragile positioning.
- **Limitations:** One exchange's accounts (the market Coinalyze reports a ratio for). History before Angstrom collected it was filled in from Coinalyze's daily record.

### Open interest and price — `positioning.oi_price@1`

- **Category:** positioning · **Output:** observation · **Unit:** % and labels · **Scope:** crypto_asset
- **Timeframes:** 1h · **Data:** derivatives
- **Parameters:** `hours` = 24 (window in hours)
- **Calculation:** From the stored hourly series: open interest (US$, summed across the coin's main perpetual markets) and price now versus `hours` ago, as % changes; open interest in coins (US$ / price) and its % change; the inferred positioning reading from the coins change with the price change (US$ open interest rises with price alone, so it is not used for the reading); latest and average funding over the window; long/short account ratio now and its change.
- **Interpretation:** Rising open interest with rising price suggests new longs (build-up); with falling price, new shorts. Falling open interest with rising price suggests shorts closing; with falling price, longs closing (unwinding). These readings are inferences from two reported numbers, not observed trades.
- **Limitations:** Covers the markets Coinalyze reports for the coin, not every venue. Open interest in US$ also moves with price itself, so the reading uses open interest in coins. Funding is shown as reported per funding interval.

### Next rate decision — `dates.rate_decision@2`

- **Category:** regime · **Output:** observation · **Unit:** days · **Scope:** asset
- **Timeframes:** 1D · **Data:** clock
- **Calculation:** Calendar days from today (the New York day for US shares, the exchange's day for shares listed abroad, the UTC day for crypto, forex and commodities) to the next scheduled rate decision of the banks that set this asset's interest rates: the Fed for every asset, plus the central bank of each currency the asset trades in (a currency pair's two banks; a share listed abroad, its home bank). 0 = a decision today. Dates are each bank's published schedule; a meeting moved later counts only from the day the move was announced; unscheduled meetings don't count. Unknown when a bank in scope has not yet published its next date.
- **Interpretation:** How close the next scheduled interest-rate decision is for this asset. Prices, and currency pairs most of all, can move sharply on the day. It says nothing about what the bank will decide.
- **Limitations:** Unscheduled (emergency) meetings are not included: they cannot be known ahead. A currency with no bank in the table (the Chinese yuan) counts the Fed only.

### Seasonal tendency — `drivers.seasonal@1`

- **Category:** regime · **Output:** observation · **Unit:** score · **Scope:** asset
- **Timeframes:** 1D · **Data:** candles
- **Calculation:** From the asset's own weekly closes: in each of the years before this one, did this calendar month end higher than it began? The share of years it rose, as −100 (fell every year) .. +100 (rose every year). At least 5 years needed; up to the last 15 are used.
- **Interpretation:** A tendency for this time of year, not a rule. Best as context beside a trend reading.
- **Limitations:** Months with very few years of history read Insufficient. Past seasons can change.

### Regime (ADX) — `regime.state@1`

- **Category:** regime · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `confirm` = 3 (closed candles a new state must hold before it is accepted)
- **Calculation:** ADX(14) >= 25 trending, < 20 ranging, otherwise transitional; a new state is accepted after it holds for `confirm` closed candles in a row (state). change_pending = yes when the latest ADX already falls in a different band (trending >= 25, transitional 20-25, ranging < 20) from the confirmed state but has not yet held `confirm` candles; it often flips back: a heads-up, not a change. adx and its change over 5 candles; candles_in_state = closed candles since the state was confirmed, counted within the last 120 (120 means at least that long); straightness = Kaufman's efficiency ratio over 20 candles (net move / the sum of every candle's move: 0 = choppy, 1 = a straight line). plus_di and minus_di: TradingView's ta.dmi(14, 14) (+DI, -DI); di_direction = up when +DI exceeds -DI by more than 0.5, down when -DI exceeds +DI by more than 0.5, otherwise level; the DI fields need 100 closed candles (Wilder smoothing settles slowly). The asset page's Regime box reads this signal.
- **Interpretation:** Trending or ranging on this timeframe, and how cleanly. di_direction: which side has pushed harder; read it only when ADX is 20-25 or higher (on its own it flips often). Which way it trends is Trend direction. ADX can still read strong after a sharp V-shaped turn while straightness reads choppy. Descriptive.
- **Limitations:** ADX thresholds are conventions; ADX says how strong a move is, not which way. ADX lags: it rises late and stays high after a move ends.

### Tides: one current — `tides.current@1`

- **Category:** regime · **Output:** observation · **Unit:** label · **Scope:** asset
- **Timeframes:** 1D · **Data:** tides
- **Parameters:** `current` = dollar (Which of the twelve currents to read)
- **Calculation:** One current from the day's Tides record: its direction (the 30-day change over its typical size in the past 5 years: rising above +0.5, falling below -0.5, else flat), its level against its own last 5 years of daily readings (0-100: very low under 20, low, normal, high, very high from 80), its push on risk (sign x tanh of that momentum, -100..+100; helping above +20, hurting below -20) and its latest value.
- **Interpretation:** Which way one macro input is moving and how unusual its level is. Descriptive.
- **Limitations:** Market-wide, not about this asset. Daily: reflects the previous US close. The history to Oct 2024 is reconstructed from data that is not revised later (closes, yields, unadjusted CPI), each value dated when it was first known; afterwards each day is recorded as it happens. The Tide's rules are fixed in advance, not fitted to returns. Few Tide turns per year, so studies of it rest on few spells.

### Tides: rocks ahead — `tides.storm@3`

- **Category:** regime · **Output:** observation · **Unit:** days · **Scope:** asset
- **Timeframes:** 1D · **Data:** tides
- **Parameters:** `days` = 2 (A warning when a major release is this many days away or fewer)
- **Calculation:** Days from today to the next scheduled major release (Fed rate decision, CPI inflation, jobs report), for each kind and the nearest, and a warning when the nearest is within the chosen number of days. Today is the current day: the New York day for US shares, the exchange's day for shares listed abroad, the UTC day for crypto, forex and commodities; a release later today counts as today from midnight, before and after it is published. Fed days come from the central-bank table as they were known on the day: a meeting moved later counts from the day after the move was announced, and the answer is Unknown where the Fed's next date was not yet published. CPI and jobs days are the dates the BLS actually released them (a release moved at short notice, as in the 2013 shutdown, shows its actual date, not the one expected beforehand).
- **Interpretation:** That a scheduled market-moving release is close, or today. It says nothing about what it will show.
- **Limitations:** Market-wide, not about this asset. Daily: reflects the previous US close. The history to Oct 2024 is reconstructed from data that is not revised later (closes, yields, unadjusted CPI), each value dated when it was first known; afterwards each day is recorded as it happens. The Tide's rules are fixed in advance, not fitted to returns. Few Tide turns per year, so studies of it rest on few spells.

### Tides: tide and sea state — `tides.tide@1`

- **Category:** regime · **Output:** observation · **Unit:** label · **Scope:** asset
- **Timeframes:** 1D · **Data:** tides
- **Calculation:** The day's Tides record (tides.py rules): the Tide (coming in above +0.20, going out below -0.20, else slack; a new label counts after 5 closes), its score on -100..+100, days since it last turned, the sea state (calm, moderate, rough, storm: VIX and Bitcoin volatility against their 5 years), and the wind for this asset's market (crypto or equity: the average push of the currents declared for it; tailwind above +20, headwind below -20; none for commodities or forex yet).
- **Interpretation:** Whether broad conditions support risk-taking, how turbulent they are, and whether they push for or against this market. Descriptive; it does not forecast.
- **Limitations:** Market-wide, not about this asset. Daily: reflects the previous US close. The history to Oct 2024 is reconstructed from data that is not revised later (closes, yields, unadjusted CPI), each value dated when it was first known; afterwards each day is recorded as it happens. The Tide's rules are fixed in advance, not fitted to returns. Few Tide turns per year, so studies of it rest on few spells.

### Volatility vs its average (ATR) — `volatility.atr_trend@1`

- **Category:** regime · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `length` = 14 (candles in the ATR (Wilder's average of the true range)); `average` = 20 (candles in the average ATR it is compared with)
- **Calculation:** On the last closed candle: atr = ATR(`length`) as TradingView's ta.atr (Wilder's average of the true range); atr_pct = ATR as % of the close; atr_pct_percentile = where atr_pct sits among up to 252 earlier candles (earlier candles only, ties count half, at least 60); ratio = ATR / its simple average over `average` candles; expanding = yes when the ratio is above 1 (ATR above its average).
- **Interpretation:** Whether the asset is moving more than usual: the percentile compares with up to the last 252 candles (about a year of stock trading days, 8 months of crypto days), the ratio with the last few weeks. The asset page's volatility box reads the percentile. Descriptive.
- **Limitations:** A single large candle lifts ATR for a while; ratios near 1 flip back and forth. On stocks an earnings gap lifts ATR, and its percentile, for about 14 candles.

### Analyst momentum — `insights.analyst_momentum@1`

- **Category:** sentiment · **Output:** observation · **Unit:** score · **Scope:** asset
- **Timeframes:** 1D · **Data:** candles, insights
- **Parameters:** `recorded_only` = False (only days recorded on the day, never days rebuilt from a feed's history (for studies))
- **Calculation:** Over the last 30 days: 20 points for each upgrade less each downgrade (at most ±60), plus 5 points per 1% average change in the price targets set (at most ±40); −100..+100. Stocks only.
- **Interpretation:** Whether analysts' views are improving (+) or souring (−). Rising views, not high views.
- **Limitations:** New in December 2026 and descriptive: recorded daily from then (some rebuilt from the feed's own history); not yet tested for what followed it. Missing when the asset hasn't been looked up.

### Room to target — `insights.target_room@1`

- **Category:** sentiment · **Output:** observation · **Unit:** score · **Scope:** asset
- **Timeframes:** 1D · **Data:** candles, insights
- **Parameters:** `recorded_only` = False (only days recorded on the day, never days rebuilt from a feed's history (for studies))
- **Calculation:** The average analyst price target against the price, in the stock's usual daily moves (30-day standard deviation of daily returns), 10 points each; −100..+100. Stocks only.
- **Interpretation:** How far the price sits below (+) or above (−) the average target. Context more than a trigger.
- **Limitations:** New in December 2026 and descriptive: recorded daily from then (some rebuilt from the feed's own history); not yet tested for what followed it. Missing when the asset hasn't been looked up.

### Asset headline sentiment — `sentiment.asset@1`

- **Category:** sentiment · **Output:** observation · **Unit:** -100..+100 · **Scope:** asset
- **Timeframes:** 1D · **Data:** sentiment
- **Calculation:** The latest stored headline-sentiment score for this asset, on -100..+100 (stored 0..100), with its time, coverage (thin or ok), model, the change from the newest score at least 7 days before the evaluation time, and the last 10 scores. Stale after 36 hours.
- **Interpretation:** Whether recent headlines about this asset read positive or negative. Descriptive.
- **Limitations:** AI-scored headlines, not validated as predictive. Days with thin news can swing the score. History starts on 3 Nov 2026 and is replayable only from when each score first reached the database.

### Market headline sentiment — `sentiment.market@1`

- **Category:** sentiment · **Output:** observation · **Unit:** -100..+100 · **Scope:** market:crypto|stocks
- **Timeframes:** 1D · **Data:** sentiment
- **Calculation:** The latest stored headline-sentiment score for the whole crypto market (subject market:crypto) or stock market (market:stocks), on -100..+100 (stored 0..100; shown = 2 x stored - 100), with its time, coverage (thin or ok), model, the change from the newest score at least 7 days before the evaluation time, and the last 10 scores. Stale after 36 hours.
- **Interpretation:** Whether recent market headlines read positive or negative. Descriptive.
- **Limitations:** AI-scored headlines, not validated as predictive. Days with thin news can swing the score. History starts on 3 Nov 2026 and is replayable only from when each score first reached the database.

### Anchored VWAP — `level.avwap@1`

- **Category:** structure · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `anchor` = swing_low (where the average starts: the last swing low or high, the start of the trading day (intraday candles), or the start of the week, month or year); `swing` = 5 (candles each side that make a swing low or high); `recent` = 2 (crossed_up_recent / crossed_down_recent look at the last this many candles)
- **Calculation:** From the anchor candle to the last closed candle: VWAP = sum of typical price ((high + low + close) / 3) x volume over the sum of volume. Anchors: swing_low / swing_high = the last swing low / high confirmed by `swing` candles each side (as the structure signals); day = the first candle of the judged candle's trading day (signal_library/sessions.py: the UTC day for crypto, the regular session for US shares, the day ending 17:00 New York for forex and CME futures; intraday candles only, 4-hour for crypto only); week, month, year = the first candle of the current calendar week (Monday), month or year, UTC. On the last closed candle: position = the close above or below the VWAP; distance in % and in ATR(14); crossed_up = the previous close was below its VWAP and this one is above (from the second candle after the anchor), crossed_down the reverse; crossed_up_recent / crossed_down_recent = yes when such a cross happened on one of the last `recent` candles (default 2), counting from the second candle after the anchor (the line on the anchor candle is its own typical price); retest_from_above = the low reached the VWAP and the close finished above it, retest_from_below the reverse; anchor_ago = candles since the anchor; anchor_price = the swing's price (swing anchors) or the anchor candle's open. The chart's ⚓ drawing tool uses the same formula from a candle you tap.
- **Interpretation:** The average price paid, weighted by volume, by everyone who traded since a moment that mattered. Above it, buyers since then are on average in profit; traders watch a pullback that holds the VWAP as a sign buyers are defending it. Descriptive; not a forecast.
- **Limitations:** Without volume (forex in our prices) it answers Unknown. Depends on the anchor: a different swing gives a different line. Swing anchors are known `swing` candles late. Volume differs between exchanges and data sources; a period with little volume moves the line little.

### Fair value gaps — `level.fvg@1`

- **Category:** structure · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `min_size_pct` = 0.15 (smallest gap counted, as % of the price); `lookback` = 100 (candles searched for gaps)
- **Calculation:** Over the last `lookback` closed candles: an up gap forms when a candle's low is above the high of the candle two before it, a down gap when its high is below that candle's low, each at least `min_size_pct` % of the price. A later candle trading into a gap shrinks it to the part not yet traded; one trading right through fills it. A test = a candle entering an open gap and closing back on its near side (an up gap: the close stays above the gap's bottom). On the last closed candle: below_count / above_count = open gaps under / over the close; nearest_below_* and nearest_above_* = the closest one's edges and its distance from the close (to its near edge) in % and in ATR(14); new_up_ago, test_up_ago, filled_up_ago (and _down_) = candles since a gap of that kind formed, was tested or was filled (0 = the last closed candle, `lookback` = not in the window). The same rule as the chart's fair value gaps.
- **Interpretation:** Gaps left by fast moves that price has not gone back to. Traders watch an open gap under the price as a place price may come back to and find buyers, and one over it as a place sellers may wait. Descriptive; not a forecast.
- **Limitations:** Many small gaps form in fast markets; min_size_pct keeps the noise down. Gaps between sessions in shares count too. A gap is a price area, not a promise that price returns to it.

### Volume profile — `level.volume_profile@1`

- **Category:** structure · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `lookback` = 30 (candles in the profile (the last closed one included)); `rows` = 24 (price rows the range is cut into); `value_area` = 70 (% of the volume the value area holds)
- **Calculation:** Over the last `lookback` closed candles, the range from the lowest low to the highest high is cut into `rows` price rows; each candle's volume is spread evenly over the rows its high-low covers. poc (point of control) = the middle of the busiest row; the value area = the busiest row plus neighbouring rows, adding the busier side first, until it holds `value_area` % of the volume; value_low / value_high = its edges. On the last close: position = above_value, in_value or below_value; poc_side = the close above or below the poc; poc_distance_pct and poc_distance_atr = from the poc to the close (ATR 14); at_poc = the close within one row of the poc. The chart's 📊 drawing tool uses the same rule over a range you drag.
- **Interpretation:** Where most trading happened lately. Traders read the busiest price as fair value that price is drawn back to, and a close outside the value area as price leaving that range. Descriptive; not a forecast.
- **Limitations:** Built from candles, not trades: volume inside a candle is assumed spread evenly across its range, so it is an estimate. Daily candles give a rough profile; shorter candles a finer one. Volume differs between data sources.

### Session levels — `levels.session@1`

- **Category:** structure · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h · **Data:** candles
- **Parameters:** `opening_minutes` = 30 (length of the opening range from the main session open)
- **Calculation:** On intraday candles, by trading day (signal_library/sessions.py: crypto the UTC day; US shares 09:30-16:00 New York; forex and CME energy and metals the day ending 17:00 New York; grains 13:20 Chicago; softs per product; holidays and early closes from the exchange calendars). Today = the trading day of the judged candle; once that day's last candle has closed it becomes the prior day and today's fields are Unknown. prior_high, prior_low, prior_close: the last complete trading day (shares: the official close, from the daily candle, once it has closed). open: today's first candle's open; gap_pct = open / prior_close - 1 (and gap_atr in the ATR(14) of whole trading days up to the prior day, built from these candles; Unknown with fewer than 15 days). or_high, or_low: the high and low of the first `opening_minutes` from the main session open (the share open, 08:00 London for forex, each futures product's day-session open, 00:00 UTC for crypto as a convention), Unknown until that window has closed, and Unknown when the open isn't on a candle boundary or the window isn't a whole number of candles. or_break: the first close beyond the opening range after it closed (up, down or none; the first only); or_break_ago: candles since it (0 = the last closed candle). or_state: ready (the range is set), not_started (today's session began but the range hasn't), forming (it hasn't closed yet), none (no range here: the open isn't on a candle boundary for this timeframe), between_sessions (today's session hasn't started), or Unknown when candles are missing inside it. Metals' range starts at 08:30 New York, a convention (their opens are 08:10-08:25). position_prior: the close above, inside or below the prior day's range. Distances from the close to each level in % and ATR(14). A trading day the calendar expects but the prices lack makes it Unknown.
- **Interpretation:** The levels day traders watch: yesterday's high, low and close, today's gap, and the opening range and its first break. Descriptive; not a forecast.
- **Limitations:** Intraday only. 4-hour candles: crypto only (elsewhere they cross the trading day). Forex and commodity days end 17:00 New York, so prior_* differ from the app's UTC daily candle. Metals' opens (08:10-08:25) fall on no candle boundary, so their range starts at 08:30 New York. Free intraday history starts inside the protected period, so it is certified on synthetic prices only.

### Support and resistance zones — `levels.zones@1`

- **Category:** structure · **Output:** levels · **Unit:** price · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `left` = 5 (bars before a swing point that must be lower (highs) / higher (lows)); `right` = 5 (bars after it needed to confirm it; this is the confirmation delay); `lookback` = 300 (candles back to collect swing points); `width_atr` = 0.5 (swings within this many ATRs of each other form one zone); `min_touches` = 2 (fewest swing points for a zone); `per_side` = 3 (most zones kept above and below price); `max_width_mult` = 2.0 (a zone spans at most this many grouping widths (convention, not tuned))
- **Calculation:** Confirmed swing points from the lookback are sorted by price and grouped while neighbours are within width_atr x ATR(14), and no group grows wider than max_width_mult times that (default 2, a convention). Each group with at least min_touches swings is a zone spanning their prices. The strongest per_side zones above (resistance) and below (support) the last close are kept: most touches first, then most recent. Each zone gives its distance from price in price, % and ATRs, the latest close through it and any retest after that. Swings in groups below min_touches and zones beyond per_side are kept in the evidence (ungrouped_swings, other_zones), not discarded.
- **Interpretation:** Price areas where swings have repeatedly turned. Values are real prices, not scores. For levels built from traded volume, see Levels made by trading (volume profile, anchored VWAP).
- **Limitations:** Zones from few touches are weak; they are dropped below min_touches. No volume information (see Levels made by trading). A zone far from price may be irrelevant for the current trade.

### Chart shapes — `shape.classic@1`

- **Category:** structure · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `left` = 5 (candles before a swing point that must be lower (peaks) / higher (troughs)); `right` = 5 (candles after it needed to confirm it; this is the confirmation delay); `tolerance_atr` = 1.0 (how far apart the shoulders may be, in ATRs (tops: half this)); `max_span` = 120 (most candles from the first swing of a shape to its last); `wait` = 30 (candles a shape stays forming without a break before it lapses); `lookback` = 50 (candles searched; a shape not confirmed in them reads this number)
- **Calculation:** Confirmed swing points (left/right candles, as the structure signals), kept alternating peak and trough. Head and shoulders: peak, trough, higher peak (the head, at least 0.5 ATR above both shoulders), trough, peak, the shoulders within tolerance_atr of each other and above both troughs; the neckline joins the two troughs. Inverse: the mirror. Double top: two peaks within half of tolerance_atr, at least 2 x right candles apart, at least 1 ATR above the trough between them, which is the level neckline; double bottom: the mirror. A shape must span at most max_span candles. From the candle its last swing is confirmed, candle by candle: a close through the neckline within `wait` candles confirms it; a close beyond the head (or the tops) fails it, before or after the break; with neither within `wait` candles it lapses. For each kind, the latest shape found in the last `lookback` candles gives stage (forming, confirmed, failed, or none), neckline and target (the head's distance from the neckline, from the break); confirmed_ago = candles since one of that kind was last confirmed (0 = the last closed candle, `lookback` = none in the window). ATR = Wilder's 14. The golden and death crosses are Two moving averages' answers (SMA 50 against SMA 200).
- **Interpretation:** Which classic chart shapes are on this timeframe and where they stand. Traders read a confirmed head and shoulders or double top as a possible turn down, the inverse and the double bottom as a possible turn up, with the measured move as a rough first target. Descriptive; not a forecast.
- **Limitations:** Shapes are a matter of judgement: the rules here are one fixed reading of them, and two traders draw them differently. Swings are known `right` candles late, so a shape is found late. Many shapes fail. Needs about 60 closed candles.

### Structure breaks (BOS / CHoCH) — `structure.breaks@1`

- **Category:** structure · **Output:** events · **Unit:** events · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `left` = 5 (bars before a swing point that must be lower (highs) / higher (lows)); `right` = 5 (bars after it needed to confirm it; this is the confirmation delay); `lookback` = 150 (candles back to report breaks)
- **Calculation:** Walking forward candle by candle with only the swings confirmed before that candle: a close above the latest swing high is a bullish break, a close below the latest swing low a bearish break. It is a break of structure (BOS) when it continues the existing structure, and a potential change of character (CHoCH) when it goes against it. Each swing level counts once.
- **Interpretation:** Where price closed through recent structure, and whether that continued or challenged it.
- **Limitations:** A CHoCH is only a potential change; many fail. Wicks through a level without a close do not count.

### Market structure — `structure.swings@1`

- **Category:** structure · **Output:** observation · **Unit:** price · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `left` = 5 (bars before a swing point that must be lower (highs) / higher (lows)); `right` = 5 (bars after it needed to confirm it; this is the confirmation delay); `count` = 6 (recent confirmed swings to list)
- **Calculation:** Confirmed swing highs and lows (pivot rule). Each is labelled against the previous swing of the same kind: HH/LH for highs, HL/LL for lows (EH/EL when equal). Structure is up when the latest high is HH and the latest low HL, down for LH and LL, otherwise mixed. The current unconfirmed extremes are listed separately as tentative swings. below_last_high_pct = (last swing high − close) / last swing high × 100 (negative: above it); above_last_low_pct = (close − last swing low) / last swing low × 100 (negative: below it); the _atr answers are the same distances in ATR(14) (Wilder).
- **Interpretation:** The sequence of confirmed swing points and what they say about structure on this timeframe.
- **Limitations:** Swings are confirmed `right` candles late. Small swing settings give noisy structure on low timeframes.

### Breakout (Donchian channel) — `breakout.channel@1`

- **Category:** trend · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `length` = 20 (candles in the channel (20, 55 or 252), or 52w: the last 52 weeks by calendar); `recent` = 3 (fresh_break_up / fresh_break_down look at the last this many candles)
- **Calculation:** The channel = the highest high and the lowest low of the `length` closed candles before the judged one (the judged candle is not in its own channel). breakout_today = up when the close is above the channel high, down when below the channel low, otherwise none (close-based: a wick through the level doesn't count). last_breakout = up or down, the most recent breakout either way within 250 candles (the trend-follower's position, which stays up between breakouts; none when there was none). first_break_up_ago / first_break_down_ago = candles since the last first break each way (a run of closes beyond the channel counts once), within 250. fresh_break_up / fresh_break_down = yes when one of the last `recent` candles (default 3) made a fresh break: a close beyond the channel with no close beyond it that way in the 20 candles before (a dip just inside and back out is not new); Unknown only when the channel hasn't existed for those candles. to_high_pct / to_low_pct = channel high / close - 1 and channel low / close - 1, in %; to_high_atr / to_low_atr = the same distances in ATR(14) of the candle before. With length 52w the channel is the 12 calendar months before the judged candle (so 365 days of crypto, about 252 trading days of shares, 260 of forex; the prior 52 closed weeks on weekly candles), and it reads Unknown until the history reaches back a full year (18 Dec 2026), except for a share or coin listed within the last 12 months, which uses its high and low since listing (since_listing = yes) once it has 90 days of history (listed = the first candle in our data: for crypto usually its Binance listing, so a coin that traded elsewhere first can show a high since listing below its real 52-week high). from_52w_high_pct (daily only) = close / the highest high of the 12 calendar months up to and including the judged candle - 1, in % (0 at a new high).
- **Interpretation:** Whether price closed beyond its recent range, which way the last breakout went, and how far it is from the edges. Breakouts often fail; on crypto and forex 55 candles chops less than 20. After an upside breakout to_high_pct is negative. from_52w_high_pct: daily only. Descriptive.
- **Limitations:** Breakouts often fail, especially from narrow ranges and on 20 candles. Earnings gaps on shares jump the channel. Commodities (daily and weekly candles only): futures contracts joined one to the next; Unknown when the close is nearer an edge than twice the likely error of the joins since that edge.

### Ichimoku cloud position — `ichimoku.position@1`

- **Category:** trend · **Output:** observation · **Unit:** label and ATRs · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Calculation:** Close above, inside or below the Ichimoku cloud; the distance outside it and the Tenkan-Kijun gap, in ATR(14). standard_score is this candle's Ichimoku cloud position part of the Trend reading, on -1..+1 (positive = up or stretched up), computed by signals_v2.component_ichimoku (definitions fingerprint recorded in the evidence).
- **Interpretation:** Where price sits relative to the cloud. The standard score (Trend reading) is 0 inside the cloud and grows with distance outside it, averaged with the Tenkan-Kijun gap (both scaled by 3 ATRs). Descriptive; not a forecast.
- **Limitations:** The cloud is plotted 26 candles ahead from past prices; it needs about 78 candles of history. On timeframes other than 1D the standard score is daily-derived scaling.

### Moving average (EMA or SMA, any length) — `ma.line@1`

- **Category:** trend · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `kind` = EMA (exponential (EMA) or simple (SMA) average); `length` = 20 (candles averaged)
- **Calculation:** On the last closed candle, with the average of closes over `length` candles (EMA as TradingView's ta.ema, SMA as ta.sma): position = above or below the close; distance in % and in ATR(14); retest_from_above = the low reached the average and the close finished above it; retest_from_below = the high reached it and the close finished below; crossed_up = the previous close was below the average and this close is above it; crossed_down the reverse; slope = the average higher or lower than one candle before.
- **Interpretation:** Where price sits against one moving average, and whether this candle pulled back to it and held (a retest) or crossed it. Descriptive; not a forecast.
- **Limitations:** Averages lag. A retest on one candle is common in choppy markets; pair it with a trend reading. An EMA needs about three lengths of history to settle, so new listings say not enough data.

### Two moving averages (fast vs slow) — `ma.pair@1`

- **Category:** trend · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `kind` = EMA (exponential (EMA) or simple (SMA) averages); `fast` = 20 (candles in the fast average); `slow` = 50 (candles in the slow average); `lookback` = 50 (candles searched for a cross; none found reads this number)
- **Calculation:** On the last closed candle: order = fast_above when the fast average is above the slow one, fast_below when under; gap_pct = (fast - slow) / slow x 100; cross = up when the fast average moved above the slow one on this candle, down when it moved below, none otherwise; cross_up_ago / cross_down_ago = candles since the last such cross (0 = on the last closed candle, `lookback` = none in the last `lookback` candles; no answer while there is too little history to search the whole window). The golden cross is SMA 50 crossing above SMA 200 (the death cross below); the Sonar's trend turn is EMA 11 over 15, its long and short crosses EMA 11 and 34, its red cross EMA 5 below 11.
- **Interpretation:** The trend as two averages see it, such as EMA 20 over EMA 50 for an uptrend, and how recently they crossed. Descriptive.
- **Limitations:** Both averages lag; crosses come late and repeat in sideways markets.

### Moving averages (50, 200) — `ma.position@1`

- **Category:** trend · **Output:** observation · **Unit:** score -1..+1 · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Calculation:** How far the close sits from its 50- and 200-candle simple moving averages, as one score: the average of tanh(distance / (ATR(14) x 0.5 x sqrt(length))) over the two. The distances themselves (in % and ATRs) are Moving average (EMA or SMA, any length)'s answers; they are shown here as explanation. standard_score is this candle's Moving averages (50, 200) part of the Trend reading, on -1..+1 (positive = up or stretched up), computed by signals_v2.component_moving_averages (definitions fingerprint recorded in the evidence).
- **Interpretation:** Near +1: price well above both longer averages for this asset; near -1: well below. It is the Trend reading's moving-average part. Descriptive; not a forecast.
- **Limitations:** Averages lag. Without 200 candles of history only the 50 is used. On timeframes other than 1D the standard score is daily-derived scaling.

### MACD (12, 26, 9) — `macd.level@1`

- **Category:** trend · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `lookback` = 50 (candles searched for a cross; none found reads this number)
- **Calculation:** On the last closed candle: line = EMA(12) - EMA(26) of the close; signal = EMA(9) of the line; histogram = line - signal (TradingView's EMA); each also in ATR(14) units (line_atr; histogram_quarter_atr in quarter-ATRs). cross = the line crossing its signal on this candle; cross_up_ago / cross_down_ago = candles since the last such cross; zero_cross = the line crossing 0 on this candle; histogram_rising = higher than one candle before. line_score = tanh(line / ATR) (the Trend reading's MACD part); histogram_score = tanh(histogram / (ATR/4)) (the Stretch reading's MACD part).
- **Interpretation:** Line above 0: the 12-candle average is above the 26-candle one (trend up); histogram above 0 and rising: momentum speeding up. The cross of the line through its signal is the most-used MACD trigger. Descriptive; not a forecast.
- **Limitations:** Built from averages, so it lags; crosses repeat often in ranges. EMAs depend slightly on how much history was loaded (about 150 candles settle them).

### 12-month momentum — `momentum.twelve_month@2`

- **Category:** trend · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 1D · **Data:** candles
- **Parameters:** `skip` = auto (months left out at the end: auto = 1 for shares (12-1), 0 for crypto and forex)
- **Calculation:** Daily closes, calendar-date windows. return_pct = close on or before the skip date / close on or before the same date 12 months before the judged candle - 1, in %; skip = 1 month for shares (Jegadeesh-Titman 12-1: the latest month is left out), 0 for crypto and forex (time-series momentum, Moskowitz-Ooi-Pedersen 2012). direction = up above 0, down below. move_in_volatility = ln(end close / start close) / (sample standard deviation of the daily log returns between those two closes x the square root of their number): how many typical moves of that span it travelled. month_end_above_10m_average = the last completed month-end close against the average of the last 10 month-end closes, that one included (Faber 2007); a month still in progress never counts (for shares a month whose last weekday is a holiday counts from the next month's first candle, one candle late). month_end_return_pct (v2) = that same last completed month-end close / the month-end close of the same calendar month a year earlier - 1, in %, always the full 12 months whatever skip says; month_end_direction = up above 0, down below, flat at 0. Both change only at a month-end, read with the 10-month average from the same close (Faber 2007; Moskowitz-Ooi-Pedersen 2012).
- **Interpretation:** Up or down over the past year, and how big that is for this asset. Shares leave out the last month (12-1), so a share can read down after a strong month. Compare assets with move_in_volatility, not return_pct. The 10-month average changes once a month. Descriptive.
- **Limitations:** Momentum is slow: it turns months after a top or a bottom. Prices leave out dividends (shares) and the interest carry (forex). Needs 12 months of daily history (10 month-ends for the monthly average). Commodities: futures contracts joined one to the next; the older joins of oil, gas and crops are measured beside a fund or a later contract, and a reading smaller than twice their likely error is Unknown.

### Multi-timeframe alignment — `mtf.alignment@1`

- **Category:** trend · **Output:** observation · **Unit:** per-timeframe labels · **Scope:** asset
- **Timeframes:** 1D · **Data:** candles, signals
- **Parameters:** `set` = all (which timeframes to compare)
- **Calculation:** Evaluates trend.direction@1 and momentum.direction@1 on each timeframe of the chosen set and lists them side by side, with counts of up/down/mixed, the timeframes whose trend disagrees with the next larger one, and the timeframes where momentum opposes trend (possible transition).
- **Interpretation:** Shows where timeframes agree and where they conflict. There is deliberately no single alignment score: agreement is descriptive, not evidence of a future move.
- **Limitations:** Intraday candles come from Yahoo (15m: about 60 days, 1h/4h: about 2 years). A timeframe that cannot be loaded is listed as missing, not dropped silently. Trend and momentum share price inputs, so they are not independent confirmations.

### Relative strength (vs S&P 500 or Bitcoin) — `strength.relative@1`

- **Category:** trend · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 1D · **Data:** candles
- **Calculation:** ratio = the asset's daily close / the benchmark's daily close on the dates both have: shares against the S&P 500 (SPY, the fund that tracks it), coins against BTC-USD, both in the same price convention (splits adjusted, dividends left out on both sides). change_1m, change_3m, change_6m, change_12m = the ratio's change since the shared date on or before the same calendar date 1, 3, 6 and 12 months earlier, in %. above_200_average = the ratio above its own simple average of the last 200 shared dates.
- **Interpretation:** Whether the asset has been doing better (+) or worse (-) than its market. Stronger than the S&P 500 can mean falling less than the S&P 500. Descriptive.
- **Limitations:** Price only: a share paying a high dividend reads weaker by about its extra yield. Shares listed outside the US are measured against the S&P 500 too, for now, on the last day both have closed (until New York closes, that is the day before). Unknown for the S&P 500, the funds that track it (SPY, IVV, VOO, SPLG) and Bitcoin themselves, commodities and forex.

### Trend direction — `trend.direction@1`

- **Category:** trend · **Output:** direction · **Unit:** label · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Calculation:** On the last closed candle: up when close > SMA 50 > SMA 200, down when close < SMA 50 < SMA 200, otherwise mixed. Without SMA 200 yet, close against SMA 50 decides. The asset page's Regime box reads this direction.
- **Interpretation:** Which way the moving-average stack points on this timeframe: up when price is above its 50 average and the 50 above the 200, down when both are the other way round, otherwise mixed (for example price above the 50 while the 50 is still below the 200). Descriptive.
- **Limitations:** Moving averages lag; after a sharp reversal this stays on the old direction for a while. Whether the averages are rising is not checked. With fewer than 200 candles, price against the 50 average only.

### On-balance volume balance — `obv.balance@1`

- **Category:** volume · **Output:** observation · **Unit:** scaled volumes · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Calculation:** On-balance volume minus its 20-candle average, in average-candle volumes x sqrt(20). standard_score is this candle's On-balance volume balance part of the Flow reading, on -1..+1 (positive = up or stretched up), computed by signals_v2.component_obv (definitions fingerprint recorded in the evidence).
- **Interpretation:** Whether volume has recently come on up-candles or down-candles. Standard score (Flow reading): tanh(balance). Descriptive; not a forecast.
- **Limitations:** Needs a source with real volume; crypto volume differs by venue. On timeframes other than 1D the standard score is daily-derived scaling.

### Chaikin Money Flow — `volume.cmf@1`

- **Category:** volume · **Output:** numeric · **Unit:** ratio (-1..+1) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `length` = 20 (candles summed)
- **Calculation:** CMF(length) = sum of ((close-low)-(high-close))/(high-low) x volume over `length` closed candles, divided by the sum of volume. Above 0: closes tend to sit near the highs on volume.
- **Interpretation:** Where candles close within their range, weighted by volume. Unlike OBV (whole-candle direction) it uses the close's position in the range, so it can differ from price direction. The coverage audit found it more distinct from the existing readings than OBV; predictive value is unproven.
- **Limitations:** Gaps between candles are ignored. Crypto volume differs by venue; zero-volume candles are skipped.

### Volume-backed candle — `volume.heavy_candle@1`

- **Category:** volume · **Output:** observation · **Unit:** score -1..+1 · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Calculation:** The last candle's direction weighted by how heavy its volume was: standard_score = heaviness x signed body share, clipped to -1..+1, where heaviness = volume / its 20-candle average - 1, kept between 0 and 1 (average volume or less counts 0; 2x or more counts fully), and signed body share = (close - open) / (high - low). The volume ratio is Relative volume's answer and the body Candle's; they are shown as explanation. standard_score is this candle's Volume-backed candle part of the Flow reading, on -1..+1 (positive = up or stretched up), computed by signals_v2.component_heavy_volume (definitions fingerprint recorded in the evidence).
- **Interpretation:** Which way the last candle moved from open to close, weighted by how far its volume was above usual: near +1, a big up candle on heavy volume; near -1, a big down candle on heavy volume; near 0, ordinary volume or a small body. It is the Flow reading's second part (with On-balance volume). Descriptive; not a forecast.
- **Limitations:** One candle only, so one odd day (earnings, a liquidation wick, a thin weekend) moves it a lot. On shares the open-to-close body ignores the overnight gap: a gap up that fades on heavy volume reads as selling. Needs real volume. On timeframes other than 1D the standard score is daily-derived scaling.

### Money Flow Index — `volume.mfi@1`

- **Category:** volume · **Output:** observation · **Unit:** mixed (labelled fields) · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `length` = 14 (candles summed); `upper` = 80 (overbought at or above); `lower` = 20 (oversold at or below)
- **Calculation:** TradingView's ta.mfi(hlc3, length) on closed candles: typical price = (high + low + close) / 3; money flow = typical price x volume, positive when the typical price rose from the candle before, negative when it fell, neither when unchanged; mfi = 100 - 100 / (1 + positive sum / negative sum) over `length` candles (100 when nothing fell). zone = overbought at or above `upper`, oversold at or below `lower`, otherwise neutral.
- **Interpretation:** A volume-weighted RSI: whether money has been flowing in on rising candles or out on falling ones. Overbought is not a sell signal: in strong trends (often crypto) it can stay overbought for weeks. Descriptive.
- **Limitations:** Needs volume on every candle: Unknown for forex and for any window with a candle without volume. Yahoo's crypto volume is in dollars, so price counts twice: the zones still work, but the value won't match TradingView exactly on coins. Unknown on commodities: trading moves from one futures contract to the next.

### Relative volume — `volume.relative@1`

- **Category:** volume · **Output:** numeric · **Unit:** x average · **Scope:** asset
- **Timeframes:** 15m, 30m, 1h, 4h, 12h, 1D, 1W · **Data:** candles
- **Parameters:** `compare` = recent (recent: the last 20 candles; time_of_day: the same time on recent trading days; cumulative: today's volume so far against the usual by this time)
- **Calculation:** recent (default): volume of the last closed candle divided by the 20-candle average volume (the existing volume_ratio). time_of_day (intraday only): the last candle's volume divided by the median volume of the candle at the same time of the trading day (counted from the session open, local exchange time; signal_library/sessions.py) on the prior 20 trading days. cumulative (intraday only): today's volume up to and including the last candle divided by the median of the same running total at the same time on the prior 20 trading days. Today and early-close days are left out; crypto compares weekdays with weekdays and weekends with weekends; at least 10 such days are needed (6 for crypto weekends).
- **Interpretation:** How busy trading is compared with usual. 2.0 = twice the normal volume. On intraday candles the time-of-day comparisons stop the busy open and close looking like surges; day traders use the running total (cumulative).
- **Limitations:** recent on intraday share candles is high at the open on most days. Crypto volume varies by data venue. The time-of-day comparisons are Unknown on commodities (trading moves from one futures contract to the next) and on forex (no volume).
