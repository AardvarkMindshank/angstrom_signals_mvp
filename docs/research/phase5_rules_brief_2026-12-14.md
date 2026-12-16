# Phase 5: rules brief for the new signals and answers (14 Dec 2026, version 3 from 16 Dec)

Version 2 after the first trader and quant reviews (14 Dec 2026). Nothing is built until both clear it.
Version 3 (16 Dec 2026): C1 rewritten (central-bank table and one rule for rocks); trader and quant cleared it.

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

### C1. Central-bank decision dates, and one rule for all "rocks" (version 3, 16 Dec 2026)
Angus, 15 Dec 2026: "I just want to find a consistent way" for what rocks are, where and when they show. He approved
the rule below after the trader and quant reviews, plus the Bank of Thailand ("Yes") and the dollar index on the Fed
only ("yes").

**The table.** data/central_bank_decisions.json: scheduled decision days 2017 (the Fed: 2015, for the Tides history)
to the latest published, from each
bank's own site, with the local announcement time. Banks: Fed, ECB, Bank of England, Bank of Japan (no fixed time:
when the meeting ends, about midday Tokyo), SNB, Bank of Canada, RBA, RBNZ, Banxico, RBI, Bank of Thailand. The PBoC
has no fixed calendar (USDCNY: Fed only, help says so). Each bank has a `covered_to` date (its last published date).
- Unscheduled meetings are left out (they could not be known ahead); listed in `left_out`. Help says unscheduled
  meetings don't show.
- Moved meetings keep the scheduled date; `moves` holds the actual date and `known_on`, the first day the move was
  public (a move published after a close counts from the next candle). Answers use the scheduled date until
  `known_on`, the actual date after. A postponement with no new date yet reads Unknown until the new date is public.
  Moves: Fed 18 -> 15 Mar 2020; BoE 15 -> 22 Sep 2022 (known 9 Sep); BoJ 19 -> 16 Mar and 28 -> 27 Apr 2020;
  Banxico 26 -> 20 Mar 2020; RBI 3 Apr -> 27 Mar 2020, 5 Jun -> 22 May 2020 (June date itself published 20 Apr 2020),
  1 Oct -> 9 Oct 2020 (postponed 28 Sep, new date 6 Oct); RBNZ 25 -> 16 Mar 2020. Not a move: the Bank of Thailand's
  own table lists both its 20 Mar 2020 special meeting (left out) and the scheduled 25 Mar meeting as held.
- After a bank's `covered_to` (or before 2017), and inside a listed `unknown_windows` span (a date not yet
  published), that bank reads Unknown; never a guessed date. A pair with one bank Unknown still names the known one:
  "Fed in 16 days; RBI: not yet published". For Groups, days_to_decision is Unknown whenever any bank in scope is Unknown (its
  missing date could be earlier); the screen still shows both parts.
- One Fed list for the whole app: the old lists (data/tides_events.csv, tides_history.py FOMC) drop the scheduled
  18 Mar 2020 meeting, which is look-ahead; they are retired in favour of this table. tides.storm's days_to_fed
  reads the table point in time (its CPI and jobs days are unchanged).

**Upkeep.** A weekly job reads each bank's official calendar page, compares it with the table and sends any
difference or missing year to the Claude fix routine (not to Angus). A decision day must be the LAST day written
for its meeting and belong to the right year, so a meeting moved a day later is caught. Each bank's dates must reach
60 days ahead (6 months would cry wolf for banks that publish in the autumn); the RBI names its next meeting in each
decision statement ("The next meeting of the MPC is scheduled during April 3 to 5, 2024", 8 Feb 2024) and publishes
its April-March year in late March (27 Mar 2024), so only its next meeting is needed. Pages that block GitHub's
servers (Bank of Canada, RBNZ) are listed as not read; more than two unread pages fail the run. Reading those two
from the Render data service is a follow-up; until then the fix routine checks them through the browser.

**Rocks: one rule.** A rock is a scheduled, dated event that can move a price sharply. Each asset gets:
- Whole market: Fed, US CPI, US jobs. Every asset.
- The central bank of each currency the asset trades in: a pair gets its two banks (EURJPY: ECB and BoJ); a share
  listed abroad and a foreign stock index their home bank (7203.T and the Nikkei: BoJ; SIE.DE and the DAX:
  ECB); crypto, commodities, US shares and the dollar index trade
  in dollars, so the Fed only. A currency with no bank in the table: Fed only, and help says so.
- A share's own earnings date.
Where they show, the same for every kind:
1. Charts: dashed lines. Pro chart (events switch): the asset's own rocks. Tides waves: whole-market only. Past lines
   may show unscheduled decisions (what happened); warnings and answers use only what was known.
2. "Rocks ahead" warning: shown during the last trading day before the event, so a member can act before that
   close, until the first candle that carries the reaction. A report after Tuesday's close warns through Tuesday and
   clears at Wednesday's open; a report before Monday's open warns on Friday. An event inside the session (the Fed at
   14:00 New York) warns from the previous trading day until the event: a US share on Fed day warns on the day
   before and the Fed day up to 14:00. Crypto, forex and commodities have no exchange close: the app's daily candles for
   them are UTC days (signal_library/market_hours.py; forex and commodities skip Fri 22:00 to Sun 22:00 UTC), so the
   warning runs from 00:00 UTC of the trading day before the event. Built rule (rocks.py, 16 Dec 2026): the warning
   ends at the reaction moment: the event itself when the market is open then, else the next open. So it never runs
   on after an in-session event has happened (Angus, 11 Dec 2026), and an after-close report still warns to the open.
   Whole-market rocks: Tides, briefings, George, as now (shown once, not on every watchlist row). Bank and earnings rocks: the asset's page and beside it in a member's
   watchlist.
3. Earnings also get "Earnings in N days" from 7 days out (as George already does). Only confirmed earnings dates
   raise Rocks ahead; an estimated date draws an "about" line and no warning.
4. Answers for Groups use the same scope, so the app never says two things: days_to_decision counts every bank in
   scope, the Fed included, and names it (both when the same day); days_to_report reads the same stored row as the
   chart line. The existing tides.storm answer ("rocks ahead", counts days) is redefined to the same scope and table.
Not covered yet (help names them as gaps, never implies nothing is due): OPEC+, EIA oil stocks, USDA crop reports for
commodities; crypto options expiry; other countries' own inflation and jobs releases.

- Must-pass: EURUSD 11 Sep 2024: 1 day, ECB. USDJPY 30 Jul 2024: 1 day, Bank of Japan and Fed (both 31 Jul).
  GBPUSD 8 Sep 2022: 7 days, Bank of England (15 Sep, the move not yet known). GBPUSD 13 Sep 2022: 8 days, Fed
  (21 Sep; BoE now 22 Sep). USDINR 10 Mar 2020: 8 days, Fed (18 Mar; its move to 15 Mar not yet known). USDINR 20 Mar 2020: 14 days, RBI
  (3 Apr scheduled; the Fed's next is 29 Apr). USDTHB 1 Aug 2024: 20 days, BoT
  (21 Aug). USDINR 1 Mar 2027: days_to_decision Unknown; screen "Fed in 16 days; RBI:
  not yet published". USDINR 28 Mar 2020: Unknown (RBI unknown window); screen "Fed in 32 days; RBI: not yet published".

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
