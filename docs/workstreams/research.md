# Workstream 1: Modelling and research (the quant desk)

Owns: every study that decides how George or the app behaves (crash response, stops, cycles, regimes, signals,
position sizing). Output: a decision George can act on, with evidence that survives prices it has not seen.

The standard: work as a senior quantitative researcher at a systematic fund would. Angus is the product owner, not
the quant. He should never have to correct the framing, the definitions or the method. If he has to, the study failed
review.

## Before any study: the brief (must be written, then reviewed by the quant-reviewer and trader-reviewer agents)

0. Angus's own words, quoted verbatim, kept separate from Claude's interpretation. Reviewers judge the question and the
   interpretation first, and stop at NO-GO if either is wrong (11 Dec 2026: a stop study tested 'buy the same asset
   back cheaper'; Angus meant that a sold asset goes back into the pool and is judged like any other).

1. The trading question in one sentence, and the decision it changes ("George sells / buys back / sizes ...").
2. How practitioners already handle it (literature and industry practice, below). Start from that, don't reinvent.
3. Definitions, in plain words, matching how traders use the terms.
4. Must-pass cases: known events the method has to get right before any result counts (examples below).
5. Data, windows (development / evaluation, evaluation looked at once), costs, and what would count as success.
6. Known traps for this question (survivorship, look-ahead, revised data, overfitting to a few events).

Only then code. After the run: check the must-pass cases first, then report.

## Definitions (use these, as traders do)

- Crash: a fast fall, measured in days to weeks. Shares and indices: at least 15-20% within about 40 trading days of a
  high (1987, Aug 1998, Mar 2020 -34% in 23 days, Dec 2018, Apr 2025). Crypto: at least 40% within about 8 weeks.
  Scale by the asset's own volatility when mixing asset classes.
- Correction: 10-20% fall. Bear market: 20%+ fall, usually over months to years (2000-02, 2007-09, 2022). A crash can
  be the first leg of a bear market (2001, 2008, 2022; Bitcoin 2017-18, 2022). Always report the two separately.
- Cyclical (stock or sector): earnings and price tied to the business cycle: materials, steel, chemicals, energy,
  industrials, semiconductors, homebuilders, autos, airlines, banks, consumer discretionary. Defensive: staples,
  utilities, health care, telecoms. Cycles are irregular in length (roughly 3-10 years) and turn with the economy, rates
  and industry supply (inventory, capacity, chip pricing), not on a clock.
- Regime: the market's state (trend up/down, volatility calm/stressed, economy expanding/contracting).

## Practitioner baseline (what a quant brings to the table)

- Timing tops and bottoms does not work reliably. What does: trend following / time-series momentum (Moskowitz, Ooi,
  Pedersen 2012; Faber's 10-month average 2007), volatility targeting (Moreira and Muir 2017), and trailing stops,
  which mainly cut the size of the worst losses at a modest cost in return (Kaminski and Lo 2014: stops help when
  returns trend, hurt in mean-reverting markets).
- Re-entry after a crash: the first bounce is often a trap in a bear market; staged buying (scale in) and re-buying
  only below the exit price with a time or price safety valve are standard. Daily-close studies miss overnight gaps.
- Sentiment and stress measures for "has fear peaked?": VIX level and its term structure (spot above 3-month =
  panic; flipping back = easing), high-yield credit spreads (FRED BAMLH0A0HYM2), put/call ratio, AAII survey, market
  breadth (share of stocks above the 200-day), crypto funding rates, Crypto Fear & Greed. Bottoms tend to come as
  stress peaks and starts to ease, while the news is still bad.
- Crash that recovers vs crash that becomes a bear: recessions (yield curve inversion, rising unemployment: the Sahm
  rule, falling leading indicators), widening credit spreads and the Fed tightening raise the odds of a bear market.
- Business cycle and sector rotation: the Fidelity / NBER-style phases (early, mid, late, recession); leading
  indicators: ISM new orders, the yield curve, credit spreads, copper/gold, OECD and Conference Board leading indices,
  CFNAI. Cyclicals lead in early cycle, defensives in late cycle and recession.
- Cycles in price: real but irregular; regular sine waves in single shares are mostly noise (random walks look
  cyclic). Use driver-based measures (sensitivity to the economy) and regime models before price-only curve fitting.
  Commodities have true seasonality (harvest, heating demand): test by calendar month.
- Method hygiene: survivorship (today's index members flatter results; say so), look-ahead (use only data published by
  then; revised data like CFNAI is kinder than real time), costs and slippage, many rules tried = some look good by
  luck (choose in development, check once in evaluation), report intervals not just averages, and be honest when an
  idea fails.

## Must-pass cases (examples; extend per study)

- A crash definition must flag 1987, Aug 1998, Dec 2018 and Mar 2020, and must not call 2000-02 or 2008 "a crash" end to
  end. (April 2025 was dropped on 12 Dec 2026: it is inside the protected hold-out.)
- A cyclical measure must rank steel, chips, homebuilders, energy and materials above staples and utilities.
- A regime or stress measure must show stress in Oct 2008, Mar 2020 and Mar 2023 (banks).
- A buy-back rule must be shown on 2008 and 2022 (bear-market bounces), not only on 2020.

## Protected data (Angus, 12 Dec 2026)

- **The hold-out runs from 30 Oct 2024 to 31 Dec 2026 (end date set by Angus, 12 Dec 2026) and stays protected for
  every test.** Data from 1 Jan 2027 is the forward window, sealed in the same way except for its one agreed scoring, and one named
  exception: results of George's strategies and "Your calls", shown and judged only under
  docs/research/george_forward_exception_2026-12-26.md (Angus, 26 Dec 2026), which overrides the R3 bullet below for them alone, so the forward window
  is never claimed unseen for George. No study, must-pass case, check or report reads,
  prints or "looks once" at it, to test or settle anything. Every study's data loader passes through
  research_guard.cut(); a must-pass case is never dated in it.
- **Already seen, so spent for these only:** the Tide and the sea state (check runs printed Apr 2025 and 2025-26 counts),
  and the 11 Dec crash, trailing-stop and cycle studies, whose evaluation windows ran past Oct 2024. Nothing else.
  Never claim the hold-out is untouched for those.
- **The forward window (R3, approved 12 Dec 2026):** opens 1 Jan 2027. Each study fixes its must-pass cases, benchmark
  and evaluation window before its first run, and any re-run says why. The window is scored once, after a minimum
  number of ideas or events agreed in advance, with a list of every rule scored against it. No looking during the
  paper trial.
- **Insight and driver signals (13 Dec 2026, signal fixes group 2):** every reading counts only from when it was known
  (insight_readings.updated_at; drivers first-seen times). Any study of the insights.* signals sets recorded_only=True,
  so days rebuilt from a feed's history never count. An insider-buying study dates buys by the SEC filing date
  (insider_history.py), falling back to trade date + 3 business days only where the SEC hasn't published the quarter.
  All of these readings start inside the hold-out (insights June 2026, drivers 13 Dec 2026), so they can only be
  scored in the forward window.

## Where things live

- Studies: repo root *_study.py / crash_playbook.py / trailing_stop.py / business_cycle.py; workflows in .github/workflows;
  reports saved to the reports branch under research/<study>/<time>/.
- Saved prices: private store (docs/design/private_files.md) data/markets, data/prices. Rules for George: docs/backlog.md ("George").
- Certified files that must not change without re-certification: scoring.py, chart_data.py, signal_library/*,
  signals_v2.py, score_colours.py, regime.py, liquidation_levels.py.
