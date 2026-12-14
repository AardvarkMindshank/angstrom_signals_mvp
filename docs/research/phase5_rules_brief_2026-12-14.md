# Phase 5: rules brief for the new signals and answers (14 Dec 2026, version 2)

Version 2 after the first trader and quant reviews (14 Dec 2026). Nothing is built until both clear it.

## 0. What Angus asked for (his words)
- 13 Dec 2026: "I remember the trader agent saying there were some basic and well researched signs missing. I'm very
  keen to understand what they are, why we've missed them after a month on this task, and where they would slot into
  our existing signal categories."
- While flying, 13-14 Dec: "I do want to see the detailed proposal for the new signals, how the data will be sourced
  (ideally free), how they will be categorized, if any new artwork is needed etc."
- 14 Dec, on the proposal: he approved the list and placements, the two recorders and the three tiles, and a licensed
  earnings-date source going into the data-licence review ("Sure of course"). Commodities wait for roll adjustment
  ("Yea I agree we should wait and fix it first").
- Standing rules: one answer, one signal; free or legally usable data for now; shorts supported for every asset.
- The proposal: Claude Docs, "Phase 5: the missing basic signals" (https://claude.ai/artifact/TbXuwGirXYA8kTjfTZVTgA).

## 1. Rules for everything below
- **Native units, no scores.** No new signal gets a -100..+100 score: a Group turns values into a score (both reviewers
  agree). George reads `standard_score` and will ignore these until a Group maps them; fine while George is paused.
- **Closed candles only.** Every answer names the candle it is about and when it could first be known.
- **Prices.** The signals read the app's own candles: Yahoo with splits adjusted and dividends not (auto_adjust=False),
  the same convention TradingView shows by default. Relative strength divides two prices of that same convention (SPY
  likewise), so dividends are left out on both sides; that understates a high-dividend share by about its extra yield,
  and help says so. The certification files are dividend-adjusted (downloaded 31 Oct 2026), so a return over a window
  that spans ex-dividend dates is a total return there and a price return in the app. The must-pass cases below are
  safe: coins pay nothing, NVDA's yield (about 0.05%) is far inside the tolerance, and the JPM cases are within one
  candle or windows with no ex-date. NVDA against SPY is computed with both sides unadjusted.
- **Periods are calendar dates, not candle counts.** "12 months ago" means the close on or before the same calendar
  date 12 months earlier (likewise 1, 3, 6 months), for every asset class: shares, crypto (every day) and forex (about
  260 candles a year) then all mean the same span. Candle-count settings (Donchian N, ATR, MFI) stay in candles.
- **ATR.** Wilder ATR(14) of the candle before the one being judged, everywhere it is used.
- **`*_ago` fields.** The library's convention (ta_core.candles_ago): candles since the last occurrence, 0 = the latest
  closed candle; when there is none within the lookback the answer is None (Unknown), not the lookback length. The
  existing candles_ago helper returns the lookback; the new fields wrap it to give None, and help says "not within N".
- **TradingView maths in ta_core.** New calculations (DMI, MFI, Donchian, month-end) go into ta_core, one copy each.
- **Development data only** (to 29 Oct 2024) for must-pass cases and any study. The hold-out stays unread.
- **Commodities.** On continuous futures the roll days make fake gaps. Every new answer here that reads candles (DMI,
  MFI, candle patterns, momentum, breakouts) answers Unknown for commodities until roll back-adjustment is built.

## 2. No new data needed

### A1. Regime (ADX): +DI, -DI and their direction (new fields on regime.state)
- Computed in ta_core (TradingView ta.dmi(14, 14)): up move = high - previous high, down move = previous low - low; +DM
  = up move when it is larger than the down move and positive, else 0; -DM likewise; when they are equal neither
  counts. +DI = 100 x Wilder(+DM, 14) / Wilder ATR(14); -DI likewise. The existing ADX moves to the same code (today it
  comes from pandas_ta, which is not pinned and switches maths if TA-Lib is installed); re-certified.
- plus_di, minus_di; di_direction: up when +DI exceeds -DI by more than 0.5, down when -DI exceeds +DI by more than 0.5,
  otherwise level. Help: direction alone whipsaws; it is usually read only when ADX is 20-25 or higher (ADX is on the
  same signal).
- Wilder smoothing needs time to settle: the new DI fields are Unknown under 100 closed candles; the existing ADX
  state keeps its 30-candle minimum (so weekly ADX doesn't vanish for newer coins). Moving ADX to ta_core can shift
  some existing regime states: re-certification lists every state that changes on development data, and Angus is told
  before it ships. On commodities the DI fields are Unknown (see 1); the existing ADX state still shows there, roll
  days included, as today.
- Must-pass (daily; tolerance 0.5 on each DI):
  - BTC-USD 12 Mar 2020: +DI 7.6, -DI 61.2, down.
  - BTC-USD 16 Dec 2020: +DI 39.4, -DI 14.0, up.
  - NVDA 13 Jun 2022: +DI 15.5, -DI 31.8, down.
  - NVDA 16 Dec 2020: +DI 20.38, -DI 21.23, down (a near miss: 0.85 apart, just above the 0.5 band; tolerance 0.1
    on each DI for this case).
  - A synthetic series with +DI = -DI: level.

### A2. Money Flow Index (new signal: Volume and money flow family, Money flow sub-family, existing tile)
- mfi: TradingView ta.mfi(hlc3, 14). Typical price = (high + low + close) / 3; money flow = typical price x volume.
  Positive when the typical price rose from the previous candle, negative when it fell, neither when unchanged.
  MFI = 100 - 100 / (1 + positive sum / negative sum) over 14 candles. Negative sum 0 and positive sum above 0: 100
  (certification confirms TradingView does the same, and follows it if not). Both sums 0: Unknown.
- zone: overbought at or above the upper level, oversold at or below the lower; levels are settings, 80 and 20 by
  default. Help: "overbought" is not "sell"; in strong trends (often crypto) MFI can stay overbought for weeks.
- Timeframes: all. Unknown when any of the 14 candles has no volume (forex; some indices), under 15 candles, and for
  commodities (see 1).
- Note: Yahoo's crypto volume is in dollars, so the money flow counts price twice; the zones still work, but the value
  won't match TradingView exactly on coins.
- Must-pass (daily; tolerance 1.0): BTC-USD 17 Jun 2022: 12.0, oversold. BTC-USD 15 Oct 2021: 92.1, overbought.
  NVDA 24 Dec 2018: 11.5, oversold.

### A3. Candle: engulfing and pin bar (new fields on the Candle signal)
- engulfing: up when the previous candle closed down and this one closed up, this candle's real body covers the
  previous one (open at or below the previous close, close at or above the previous open) and is strictly larger, and
  this body is at least the average body of the 10 candles before it (not counting this candle; the existing
  candle.shape average includes the current candle, so the two are stated separately).
  down is the mirror. Otherwise none. One rule for every market: on crypto and forex the open is usually close to the
  previous close, which makes small engulfings common; the body-size rule removes most of them (BTC daily: about 15 a
  year each way instead of about 24).
- engulfing_body_ratio: this body divided by that 10-candle average, so a Group can ask for more.
- pin_bar: up when the lower wick is at least two thirds of the candle's range and the range is at least one ATR;
  down when the upper wick is. Otherwise none.
- engulfing_up_ago, engulfing_down_ago, pin_up_ago, pin_down_ago: within the last 20 candles (None when none).
- Help: these are triggers to time an entry inside a setup another signal finds; on their own they have little or no
  edge. A pin bar at support is a Group (pin bar + a level signal). Earnings gaps distort them on shares. The crypto
  daily candle closes at 00:00 UTC, an arbitrary cut, and the pattern depends on it.
- Must-pass (daily):
  - JPM 2 Apr 2020: engulfing up (body 1.43 times the average). JPM 5 May 2020: engulfing down (1.80; it would be
    1.59 if the candle were counted in its own average).
  - JPM 30 Mar 2020: none (it would be an engulfing up, but its body is 0.89 of the average: tests the size rule).
  - JPM 19 Mar 2021: pin bar up (lower wick 0.83, range 1.24 ATR). JPM 26 Nov 2021: pin bar up (0.81, 1.30 ATR).
  - JPM 12 Mar 2020: pin bar down (upper wick 0.69, close to the 2/3 line; range 1.95 ATR).

### A4. 200-candle average quick pick (editor only)
- In Moving averages (ma.position), a "200 average" choice that fills SMA 200, named "200-day average" on daily candles
  and "200-candle average" on others. Same signal, nothing new.

### A5. Rate gap: wording only (no new field)
- The rate-gap signal already answers the gap itself (`gap`). Version 1 of this brief misdescribed it; corrected here:
  the Fed and ECB rates stored are policy rates, the others are the OECD 3-month interbank rate, monthly and published
  weeks late; Unknown after 120 days, as the signal does today.
- Changes: the help text calls it "the interest gap in your favour (+) or against you (-) when holding the pair", says
  that the others are interbank rates, and that eToro's overnight fee is separate and usually still a charge; the
  forex momentum and breakout help says spot prices leave out this carry.
- Separate, for the backlog (not phase 5): the monthly values are dated the 1st of their month although they describe
  the whole month; a study must date them at the end of the month plus the publication lag.

## 3. New price signals (daily candles already loaded)

### B1. 12-month momentum (new signal: Trend family, new sub-family "Long-term momentum", new tile)
- return_pct: close at the skip date / close 12 months before the judged candle - 1, in %. skip = 1 month for shares
  (12-1: the latest month is left out, as in Jegadeesh-Titman; help says a share can read down after a strong last
  month), 0 for crypto and forex (time-series momentum, Moskowitz-Ooi-Pedersen 2012).
- direction: up when return_pct > 0, down when < 0.
- move_in_volatility (risk-adjusted; "the move in its own volatility units"): L / (s x square root of k), where
  L = ln(close at the skip date / close 12 months before the judged candle), and s and k are the standard deviation
  and the number of the daily log returns between those same two closes. It is how many typical moves of that span
  the asset travelled; s is the sample standard deviation (ddof 1); no annualising, so skip = 0 and skip = 1 are on
  the same scale. Log returns keep coins from
  swamping everything (BTC's +822% is a log return of about 2.2). A Group should map from this, not from
  return_pct.
- month_end_above_10m_average: the last completed month-end close against the average of the last 10 month-end closes
  including that one (Faber 2007): yes/no, with the month-end used. A month still in progress never counts as a
  month-end. Month-end: the last trading day's close for shares and forex; the last UTC calendar day's close for
  crypto. It can first be known after that close.
- Daily candles only. Unknown when the history does not reach 12 months back (or 10 month-ends), and for commodities.
- Must-pass (tolerance 1 percentage point; computed on calendar dates):
  - BTC-USD 15 Dec 2018, skip 0: -81.7%, down. BTC-USD 14 Apr 2021, skip 0: +822.3%, up.
  - NVDA 21 Nov 2022, skip 1: -62.2%, down. NVDA 20 Oct 2023, skip 1: +246.6%, up.
  - move_in_volatility (tolerance 0.05): BTC-USD 15 Dec 2018 -1.99 (k 365); BTC-USD 14 Apr 2021 3.38 (k 365);
    NVDA 21 Nov 2022 -1.61 (k 231); NVDA 20 Oct 2023 2.44 (k 229).
  - NVDA month-end Apr 2022: below its 10-month average by 24.3% (Mar 2022: 10.8% above). Month-end Jan 2023: above by
    20.4% (Dec 2022: 14.0% below).

### B2. Breakout (Donchian) (new signal: Trend family, new sub-family "Breakouts", new tile)
- The channel: the highest high and the lowest low of the N closed candles before the judged one (the judged candle
  is not in its own channel). N = 20 by default; 55 and 252 as settings. Help suggests 55 for trend Groups on crypto
  and forex, where 20 chops.
- breakout_today: up when the close is above the channel high, down when below the channel low, otherwise none.
  Close-based, so a wick through the level is not a breakout.
- last_breakout: up or down, the most recent breakout either way within the last 250 candles; "none" when there was
  none in 250 candles, Unknown when the history is too short to tell (implementation review, 14 Dec 2026): the
  trend-follower's position state, which stays "up" between breakouts.
- first_break_up_ago, first_break_down_ago: candles since the last first break each way (a breakout_today up whose
  previous candle was not up), within 250 (None when none). A run of closes above the channel counts once.
- to_high_pct, to_low_pct: (channel high / close - 1) and (channel low / close - 1) in %; to_high_atr, to_low_atr: the
  same distances in ATR. Help: to_high_pct is negative after an upside breakout (the close is above the old high).
- from_52w_high_pct: close / highest high of the 12 calendar months up to and including the judged candle - 1, in %
  (0 at a new high, negative below). Daily only.
- Timeframes: all (from_52w_high_pct daily only). Unknown under N + 1 candles, and for commodities.
- Must-pass (daily, N = 20; margins on the certification data):
  - BTC-USD 12 Mar 2020: down (close 35.0% below the channel low). NVDA 12 Mar 2020: down (9.2% below).
  - NVDA 19 Jan 2022: down (2.3% below).
  - BTC-USD 6 Jan 2020: up (1.5% above the channel high). NVDA 9 Jan 2020: up (0.4% above: the close case).

### B3. Relative strength (new signal: Trend family, new sub-family "Relative strength", new tile)
- ratio = asset close / benchmark close on dates both have. Shares against SPY; coins against BTC-USD. Same price
  convention on both sides (see 1).
- change_1m, change_3m, change_6m, change_12m: the ratio's change since the shared date on or before the same calendar
  date 1, 3, 6, 12 months earlier, in %.
- above_200_average: the ratio against its own 200-shared-date simple average (yes/no).
- Help: "stronger than SPY" can mean falling less than SPY. Shares listed outside the US are measured against SPY too
  for now (a local or sector benchmark is for later).
- Daily candles only. Unknown for SPY and Bitcoin themselves, when the shared history does not reach back, and when
  the benchmark's newest close is older than the asset's (a late benchmark is never used as if current).
- The benchmark is named the way the asset is: the app names coins by CoinGecko id ("bitcoin"), research and
  certification data by Yahoo ticker ("BTC-USD").
- Commodities and forex: not now (a rank among peers, at the Sets step).
- SPY is added to the certification price data (to 29 Oct 2024 only) in the app's convention before certification.
- Must-pass (tolerance 1 pp): ETH-USD 12 May 2021: change_6m +171.9%. ETH-USD 1 Sep 2019: change_6m -50.2%.
  NVDA against SPY (both unadjusted, fetched 15 Dec 2026, cut at 29 Oct 2024): 20 Oct 2023 change_12m +194.5%, above
  its 200 average; 14 Oct 2022 change_12m -36.1%, below it.

## 4. Dates

### C1. Central-bank decision dates (Rocks ahead, Tides)
- A hand-kept table of scheduled decision dates from each bank's official calendar: Fed (already), ECB, Bank of
  England, Bank of Japan, Bank of Canada, RBA, SNB, RBNZ, plus Banxico and RBI for the pairs the app shows. The PBoC has
  no fixed decision calendar and is left out; so is the Bank of Thailand (no THB pair). The monthly checker flags a
  bank whose next 6 months are missing.
- Each date is stored with the local announcement time and whether it lands before or after the New York close
  (shown on the asset page; days_to_decision counts calendar days only). A pair whose second bank isn't in the table
  (e.g. USDCNY) reads the Fed only, and help says so.
- days_to_decision: calendar days from the judged day to the decision (0 = today). For a forex pair, the sooner of its
  two banks; when both decide on the same day, both are named. Other assets: the Fed, as now.
- Past dates for studies come from each year's schedule as published (schedules are set about a year ahead).
  Unscheduled meetings (Fed 3 and 15 Mar 2020; Bank of England, RBA and Bank of Canada in Mar 2020) are left out:
  they could not have been known ahead. Help says unscheduled meetings don't show.
- 2024 dates are filled in before certification (the table holds Fed 2026-27 only today).
- Must-pass: EURUSD on 11 Sep 2024: 1 day, ECB. USDJPY on 30 Jul 2024: 1 day, Bank of Japan and Fed (both 31 Jul).

### C2. Earnings date (Company family; the "After earnings" sub-family becomes "Earnings")
- days_to_report: calendar days to the first candle that carries the reaction (a report after the close on day D
  counts to D + 1; before the open or unknown time counts to D), for shares, from the newest earnings_dates_seen row,
  with report_time and state (confirmed, estimated). Help: "Earnings in X days: the price can open well past a stop."
- Studies (quant's answer, stricter than the trader's 14 days): an SEC 8-K item 2.02 date is never treated as known in
  advance, since which dates moved is itself information. Before the recorder (Dec 2026), the point-in-time estimate is
  the same quarter's report a year earlier plus 364 days, with last year's report time, marked estimated; the 8-K
  date is used only afterwards, as the actual date. Help says "about X days" when the date is estimated.
- Must-pass for the estimate rule (dates checked against the SEC filings at certification): JPM reported 13 Oct 2023,
  so on 1 Oct 2024 the estimate is 11 Oct 2024 (its actual date). NVDA reported 23 Aug 2023, so on 1 Aug 2024 the
  estimate is 21 Aug 2024 (actual 28 Aug: a week off, the typical error). Live answers: from the first recorded
  days.

## 5. Later (commodities, after roll back-adjustment)
Momentum, breakouts, MFI, DMI and candle patterns for commodities, the roll-day flag and the futures curve. The curve
can't be studied before 2027 (its history starts with the recorder, 14 Dec 2026).

## 6. Not in this phase
Momentum rank within a market and currency strength (Sets step). VIX term structure (licence).

## 7. Checks before each part goes live
Second trader + quant review of this version; ta_core implementation; certification with the must-pass cases above
(development data only); a redundancy check against existing signals (development data); translations; qa and ui
review for anything visible.
