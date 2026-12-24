# Whole-process study: design brief for review

24 Dec 2026 · MarketNavi · draft for quant-reviewer and trader-reviewer before anything runs

## Why

The Set tests (confirm run 24 Dec 2026, 2021-01-01 to 2024-10-29) found no Set with an edge on its own. That matches
what practitioners expect: entry labels rarely predict; where trend methods earn, it comes from the whole process
(screening, holding winners, cutting losers, sizing by volatility, spreading across markets) net of costs. Angus
(24 Dec): "I am interested in a whole process viewpoint." The funnels stay as screens: they select what fits each step,
and promise nothing.

## The question (one per market: crypto, US shares)

Does the app's own trading process, followed mechanically, beat simply holding the same market, after realistic costs,
on a risk-adjusted basis? And which part of the process does the work?

## The process, exactly as the app runs it (no new rules invented for the test)

1. **Screen**: a provided trend funnel's stages up to "ready" (the Sets as screens, not predictions).
2. **Entry**: the ticket's ladder (3 orders, the ticket's spacing), only while the screen holds.
3. **Safety exit**: the ticket's stop (swing low / 2.5 ATR rules in web/src/lib/ticket.js), placed with the order.
4. **Take profit 1**: a third at 2R (swing); none for long-term.
5. **Trail**: the automatic trail (service/ticket_watch.py trail_level): 2.5 daily ranges behind the best close for swing,
   3 weekly for long-term, only closer, floor at entry plus costs; close when a close is past it.
6. **Sizing**: risk 1% of equity per trade to the safety exit; at most N open positions and a cap per asset (N to be set
   by the trader review before any run, from the app's defaults).
7. **Costs**: the market's spread plus a dated platform-cost table (eToro, Binance, Coinbase, Kraken), reported per
   platform; financing for leveraged or short positions where it applies.

## Comparisons (to see which part does the work)

- **A. Hold the market**: Bitcoin (crypto) or the S&P 500 (shares), and an equal-weight hold of the same universe.
- **B. Same process, random entries**: entries on random days among the universe at the same rate, same exits and
  sizing. Process minus B = what the screen adds.
- **C. Same entries, simple exit**: hold a fixed number of days, no stop or trail. Process minus C = what the exits add.
- **D. Same process, equal size** instead of risk-based size. Process minus D = what sizing adds.

## Measures (fixed before the run)

Primary: return per unit of risk over the whole period (Sharpe on daily equity) against A, by block bootstrap.
Also shown, not tested: yearly return, worst fall (max drawdown), time under water, number of trades, win rate,
average win / average loss, break-even cost per platform. Results by sub-period (the same three as the Set tests).

## Data and the honesty problem

- Development (design and tuning allowed): shares 2013-2020, crypto 2018-2020, and now also 2021-2024 (its single
  confirmation use was spent on the Set tests on 24 Dec 2026, so any result on it is development, labelled so).
- Confirmation must be on data the design has not seen. Options, for Angus to decide:
  1. **The protected hold-out** (30 Oct 2024 to 31 Dec 2026), read once for this study only. About 2 years.
  2. **The forward window** from the day the design is frozen (from 1 Jan 2027 at the earliest): clean but slow; a
     daily swing process needs about 2 years to judge.
  3. **Both**: hold-out once now, forward test running alongside.
- No parameter is chosen on a confirmation window. Every choice is listed in a tries register.

## Known traps to guard against

- Survivorship (the shares list was fixed in Jan 2016; crypto coins that died must stay in).
- Look-ahead in the screen and in the trail (closes only, decided after the bar).
- Overlap and capacity: positions compete for the same equity; the test must run as one portfolio, not trade by trade.
- Crypto short availability (Binance futures from the month a coin could be shorted).
- Too few independent trends in a short window: report how big an edge the test could have detected.

## Reviewers, please

1. Is the question right, and are A-D the right comparisons?
2. What must be fixed before any run (rules, N and caps, costs, measures)?
3. Which confirmation option do you recommend, and why?
4. One small first version worth building and easy to check.
