# Brief v2: fix the Tide's inputs, the sea state and commodity prices (12 Dec 2026)

From the trader review of the market-reading features (docs/fix_plan.md items 3, 5 and 6). Angus approved doing
these backend fixes ("Please do #2", 12 Dec 2026). No layout change; any wording members see goes to Angus first.
v1 was reviewed by trader-reviewer and quant-reviewer the same night (NO-GO on commodities and the Tide, GO with
changes on the sea state); this v2 takes every change they required.

## 1. Commodity prices: back-adjusted at each contract switch

Why: Yahoo's continuous front-month futures (GC=F, CL=F, …) jump at every contract switch. eToro's commodity CFDs are
adjusted at each switch, so a member's result follows a back-adjusted series, not the raw jumps.

Method (no statistics test):
- Switch dates: found per symbol from Yahoo's own data (the day its front contract changes; the contract calendar as a
  cross-check: CL and NG 12 a year, GC 6, HG 5, SI 5, grains and softs per their months).
- Gap on each switch date = the future's return minus its reference fund's return that day (split-adjusted closes;
  references: GLD gold, SLV silver, CPER copper, USO oil, UNG natural gas, BNO Brent, UGA gasoline; CORN, WEAT, SOYB,
  CANE are rough references only (they hold several months); JO is delisted and is dropped). History before the
  switch is scaled by the gap, so today's price stays exactly as Yahoo shows it.
- April 2020 oil: CL=F closed at -37.63 on 20 Apr; 20 and 21 Apr take USO's returns (no ratio can cross a negative).
- Where no fund exists: the gap is the switch day's open against the previous close, inside the calendar window only.
- Going forward: the job also records the next contract's close each day (e.g. CLF27.NYM), so a live switch gap is
  measured exactly; the fund method is for history only.
- Applied everywhere a commodity price is read: data_fetchers._history_from_yahoo (charts, readings, funnels, alerts,
  ladder) AND tides.fetch_yahoo / tides_history.fetch_yahoo (gold, copper vs gold, oil in the Tide).
- Stored levels (alerts, ladder orders, stops, journal entries) are prices as they were; they are not moved. A level
  set before a switch is shown with a note that the contract has since switched.
Must-pass: every switch date over 5 years has its gap removed and nothing changes on other dates; switches found per
year match the calendar (±1); gap sizes are within normal carry; April 2020 has no negative or broken prices;
causality: a rebuild with an earlier end date matches the full rebuild on the overlap.

## 2. The Tide's inputs

- Total-return prices for every fund ratio (Yahoo adjusted closes), so payouts don't look like falls.
- Credit votes on two things: momentum of HYG against IEI (total return; IEI is about HYG's duration), and the level of
  the high-yield spread (FRED BAMLH0A0HYM2, live) with Moody's Baa spread (FRED BAA10Y, from 1986) for the long
  history, read at fixed levels (to be set from the history and the reviewers' sign-off, checked against 2008, 2011,
  2015-16, 2020, 2022).
- Equities vs bonds (SPY/TLT): removed from the vote and from the equity wind; shown, not voting. The rotation family
  becomes cyclicals against defensives (XLY/XLP, total return) with crypto rotation (ETH/BTC) at half its old weight.
- Rates (both the 2-year and the 10-year): falling yields count as supportive only when credit is not worsening and
  SPY's 30-day change is above -2%; otherwise they vote 0 (a growth scare, not easier money).
- Fear (VIX) by level as well: its contribution is no higher than 0 from a VIX of 25, falling linearly to no higher than
  -0.5 at 30 and above (no cliff).
- History: tides_history START moves to about 2002 so Oct 2008 can be checked; credit before 2012 is marked
  short-history (HYG from Apr 2007); the 2008 reading says it uses a shorter window than production.
Must-pass (point-in-time history, one look at anything after 29 Oct 2024):
- "going out" at some point in Oct 2008, Aug 2011, Aug 2015, Dec 2018, Mar 2020, Mar 2023 (through credit and rates; the
  VIX peaked about 26.5), Aug 2024; and on the falling legs of 2022 (Jan-Jun, Aug-Oct);
- "coming in" at some point in 2013, 2017 and the second half of 2023 (so an always-out Tide fails);
- reported: share of days in, slack and out each year, and how often a reading flips within 10 days.

## 3. Sea state: one for shares, one for crypto, fixed levels

- Shares (VIX close): under 15 calm, 15 to 20 moderate, 20 to 30 rough, 30 and over storm. When the VIX is above its
  3-month future (^VIX3M) and at 20 or more, the reading goes up one band (panic for near-term protection).
- Crypto: Deribit's DVOL (Bitcoin's forward-looking volatility index, free, from 2021) when available, else Bitcoin's
  30-day realised volatility (365-day annualised): under 40% calm, 40 to 60% moderate, 60 to 90% rough, 90%+ storm.
- Commodities and forex members see the shares sea state (macro stress), labelled as such.
Must-pass: shares storm at some point in Oct 2008, Aug 2011, Aug 2015, Feb 2018, Mar 2020; Mar 2023 at least rough
(storm only through the VIX3M step); shares storm on under 5% of days in 2017 and in 2021; crypto storm in Mar 2020;
May 2021 computed and reported (not assumed); storm days per year per market reported. Apr 2025 and today: looked at
once, after the thresholds are fixed.

## Downstream (must change together)
- The single "sea" field feeds george.py, briefing.py (weather), snapshot_view.py, service/snapshot.py, passage.py,
  soundings.py and navigator.py (which prints a 0-100 sea score that fixed levels no longer make): all move to the two
  readings.
- tides.tide and tides.current signals: versions bumped and re-certified; tides.VERSION bumped; tides_history rebuilt
  (new START) and the Soundings grids; tides_daily keeps its old rows for replaying past signals, the new method writes
  a new versioned table.
- Any visible wording ("Shares: rough · Crypto: calm", the credit spread line) goes to Angus as a mock-up first.

## Build order
1. Sea state (GO) — backend and history, then the visible two-reading wording as a mock-up for Angus.
2. Tide inputs — backend, history rebuild, must-pass report to the reviewers, then to Angus.
3. Commodity back-adjustment — backend, must-pass report, then live.
