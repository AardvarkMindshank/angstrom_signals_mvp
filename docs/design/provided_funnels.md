# The provided swing and long-term funnels (28 Dec 2026)

**Status: the funnel list alone was REJECTED by Angus, 28 Dec 2026, 23:54 ("very immature": 41 of 61 signals ignored). Now one part of docs/design/whole_trade.md. Nothing built.** By the head trader, corrected once after Claude's objections. Day funnels are parked until last.
These are screens for candidates. In our own tests no Set predicted returns, and those tests could not have detected a modest edge, so they are no reason to keep or drop anything.

| Funnel | Long | Short | Change | Evidence |
|---|---|---|---|---|
| Crypto breakout | Set A, Fresh breakout | Bitcoin below its 10-month average, Set A, Fresh breakdown | narrowed; volatility check dropped | long mixed, short weak |
| Shares breakout (was Shares 52-week high) | Set A, Fresh breakout, No earnings due | S&P 500 below its 10-month average, Set A, Fresh breakdown, No earnings due | acts on a new high or low, not for weeks near one | long mixed, short weak |
| Shares dip (was Shares pullback) | Set B, No earnings due | none | looks for a real drop | idea mixed, exact rule untested |
| Commodities trend | Set C, Fresh breakout | Set C, Fresh breakdown | simpler, closer to what was checked | long mixed, short weak |
| Forex trend | Interest rates favour the trade, Fresh breakout | the reverse of both | a breakout replaces the slow trend check | weak |

All daily. **Dropped:** Crypto trend follower, Crypto pullback, Shares market leaders.
**Paper only:** everything except the longs of Crypto breakout and Shares breakout.

**New Sets**
- **A. Strongest (weakest for shorts).** Shares: top or bottom tenth of the S&P 500 over 12 months, leaving out the latest month. Crypto: top or bottom fifth of the 100 largest coins over 3 weeks.
- **B. Sharp drop.** An S&P 500 share that fell at least 4.5 times its usual daily range over 5 trading days, fell more than the S&P 500 over the past month, and had no earnings report in the past 7 days.
- **C. Own 10-month average.** Last month-end price above it for longs, below it for shorts.

**Exits.** Crypto: stop 2 usual daily ranges away; a third sold at twice the amount risked; the rest trailed by 3 daily ranges. Shares breakout (both sides), commodities, forex: trailed by 3 usual weekly
ranges, no target. Shares dip: stop 2.5 daily ranges away; out when half the drop is won back, after 20 trading days, or the day before earnings.

**Known weak points.** Shares dip can't tell a temporary drop from lasting bad news except for earnings; it needs a news check before buying. No individual trades were followed through (no dated share prices).
The Bitcoin and Ether check says nothing about smaller coins or the narrowed crypto funnel. Share shorts switch on after market falls, which is when sharp rebounds are most common.

## Added 28 Dec 2026, 23:50 (head trader; proposed, not agreed)
**Lock.** Once built this is version 1. It changes only for a fault, or at one review on 30 June 2027, which asks whether each funnel finds too many, too few or the same assets. Not judged on profit then: six
months is too short. Reason: our tests can't rank funnels, so every new opinion produced a new list (7, then 11, then 9, then 4, then 5 in December).
**News on the asset** goes into Shares dip as a warning (the stories to read), never an automatic block. It looks back 48 hours.

**Signals in no funnel today: 41 of 61** (counted from signal_map.py).
- Repeat a question already asked (18): Candle, Candle pressure, Momentum direction, Sonar dot build-up, Sonar markers, Stoch RSI, WaveTrend momentum, Market structure, Multi-timeframe alignment, Trend
  direction, Two moving averages, Chaikin Money Flow, Money Flow Index, Divergence, Stochastic, Regime (ADX), On-balance volume, Volume-backed candle.
- Help place a trade (7): Liquidation levels, Options max pain, Chart shapes, Fair value gaps, Support and resistance zones, Volume profile, Room to target.
- Background (9): Crowding, Liquidations, Long/short account ratio, Open interest and price, Funding rate, Tides (two), Seasonal tendency, Stocks against normal.
- Could help find trades (7): Price change (goes into Sharp drop), News on the asset (above); not used: Asset headline sentiment (same problem as news, watchlist only), Analyst momentum (turns negative after a
  fall), Short interest (about two weeks late), Insider buying (our records only began this month; first candidate for the review), Earnings drift (Shares dip avoids recent reports).
