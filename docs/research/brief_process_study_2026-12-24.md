# Whole-process study: design brief (v2, after quant and trader reviews)

**Status: stopped 24 Dec 2026 (Angus).** Short windows cannot confirm the modest edges the public evidence describes, so this study will not be built or run. The app rests its process on the published trend-following and risk-management evidence; cost checks are done as plain arithmetic; forward evidence comes from George's scorecard and members' journals.

24 Dec 2026 · MarketNavi · nothing has run yet

## Angus's words (24 Dec 2026)

- "since it's a kinda already known fact that signals don't work, and your work has proven that again, I am interested
  in a whole process viewpoint."
- On funnels: "The funnel selects opportunities that conform to the tests at each step. That's it. Nothing guarantees
  trading success of course."
- On data: "The 2021-2024 data isn't used up lol. You can re-use it for this test."

## The question and the decision it serves

Does the app's own process, followed mechanically as one account across crypto and US shares, beat simply holding the
market and beat plain textbook trend following, after every real cost, at matched risk? Which part does the work?

Decision: whether the trend funnels plus the ticket's exits and sizing are shown to members as a tested process (with
its dated result), whether take profit 1 and the trail stay as defaults, the default risk setting, and later whether
George may run it.

## Data (decided by Angus, 24 Dec 2026)

- Main test: crypto 2018 to 29 Oct 2024, shares 2016 to 29 Oct 2024 (2013-15 left out: the shares list was fixed in
  January 2016, so earlier years use stocks only later added). 2021-2024 is re-used: the Set tests read it, but they
  measured single Sets, not this process. It is a fair test of the process only because every rule below is the
  app's existing rule, fixed before any run; nothing is tuned on these years, and every setting is a try in the
  register.
- The protected hold-out (30 Oct 2024 to 31 Dec 2026) is not read. A forward test runs from when the design is frozen.
- What any window can show (quant): the smallest Sharpe difference this test could detect is about 0.8 (shares) to
  1.1 (crypto); real trend-following gains over holding are 0.1-0.4. So it can catch a broken or cost-eaten process;
  it cannot prove a small edge. Results will say so.

## The process, from the code (no new rules)

Rewritten from web/src/lib/ticket.js, service/ticket_watch.py, service/trade_ticket.py and ladder_helper.py, with
line references, before coding. In short:
- Screen: "Trend crypto longs" and "Trend equity longs", daily stages only (the 12h, 4h and 1h stages need hourly data,
  which starts in 2021 for crypto and does not exist for shares). Labelled "daily version of the funnel". The full
  funnel runs as a second, crypto-only check on 2021-2024.
- Entry: the ticket's ladder (3 orders, its spacing); waiting orders cancelled by the app's stale rule (5 days, or a
  close one range past order 1).
- Safety exit: the ladder's stop (deepest order plus stop_beyond, moved to the swing point under the app's 2.5-ATR rule;
  long-term 3 weekly ranges; eToro crypto at least 10% away).
- Swing: a third at 2R; trail 2.5 daily ranges behind the best close only after take profit 1, floor at entry plus
  costs; before take profit 1 only the first stop. Long-term: trail 3 weekly ranges once it clears entry, and exit on a
  weekly close below the 10-month average. The two styles are tested separately. Longs only first; shorts later.
- Sizing and limits (the app's own): 1% risk per trade (0.5% also shown), 5% total open risk, 3% crypto together, 3%
  per sector, 20% largest position, no leverage, one plan per asset, no new entries after a 2% day or 4% week loss, at
  most 8 open positions. When more qualify than fit: random choice with recorded seeds.
- Shares: closed two sessions before earnings (holding through shown as a variant).
- Fills: a ladder order fills when price trades through it; a stop fills at the worse of stop and open after a gap; a
  bar that hits both fill and stop takes the worse order; close-based exits fill at the next open (crypto 00:00 UTC).
- Costs: each platform is its own simulation (eToro, Binance, Coinbase, Kraken from a dated table), with spreads,
  fixed share fees at $10k and $2k accounts, financing where it applies, dividends on both sides, and idle cash at
  T-bill rates and at zero.

## Comparisons

- A1: hold Bitcoin / the S&P 500 and an equal-weight hold of the same universe (total return).
- A3: textbook trend following on the same universe: the 10-month average rule, sized by volatility. The bar to beat.
- A4: the holds scaled to the process's volatility (the rest in cash), so returns compare in money, not just ratios.
- B1 / B2: same process with a random asset on the same day / on random days; 500 seeds each, the process's rank shown.
- C: same entries and sizing, hold 10 days (swing) or 90 (long-term); C2: stop only, no take profit or trail.
- D: equal size at the same average exposure.
- Variant fixed in advance, never tuned: no new longs while the S&P 500 is below its 10-month average (shares) or
  Bitcoin below its 200-day average (crypto).

## Tests fixed before any run

- Primary, one per style: the one-account process against A1 on Sharpe above cash, after market costs; stationary block
  bootstrap (about 20 days), whole dates kept together across assets; Holm across the two styles. Everything else is
  descriptive with intervals; sub-periods check consistency only.
- Also shown: yearly return, worst fall, longest time under water, longest losing streak, win rate, average R per
  trade after costs, time invested, share of ladder orders filled, break-even cost per platform.
- Must-pass: Bitcoin's late-2020 trend caught and held into 2021; March 2020 stops and gap losses; 2018 crypto bear and
  2022 bear mostly flat after first stops; LUNA (May 2022) and FTT (Nov 2022) kept, gap losses counted; the equity
  curve matches the trade list; zero costs matches the gross run; a random screen does not beat B; a planted edge is
  found; 10 trades checked by hand against charts.

## First version

One account, long only, swing style, daily screens, the app's limits, eToro and Binance, crypto 2018-2024 and shares
2016-2024; against A1, A3, A4, B1 (200 seeds) and C; the must-pass cases. Then long-term style, the other platforms,
B2, D and the variant.
