# The whole trade: where all 61 signals work (29 Dec 2026)

**Status: DRAFT, shown to Angus 29 Dec 2026, just after midnight. Not agreed, nothing built.** Head trader's design.
**Angus, 28 Dec 23:54:** doesn't accept 41 of 61 signals being ignored. **23:57:** funnels that take the open positions as input, with Sets that decide hold, close or partly close; an add "should be found as a
new opportunity really". Both accepted by the trader and Claude. The fault in our earlier answer: only finding a trade had been designed, one step of five.

## Five steps, each signal counted once at its main job (8 + 32 + 7 + 4 + 4 + 6 = 61)
- **Find (8):** Breakout (Donchian), 12-month momentum, Price change, Relative strength, Rate gap trend, Earnings; Session levels, Liquidation sweep (day trades, parked).
- **Judge (32), seven questions, one answer each:**
  - Is the wider trend with us? Moving average; Moving averages (50, 200); Two moving averages; Ichimoku; Trend direction; Multi-timeframe alignment
  - Is the price turning our way? MACD; Momentum direction; WaveTrend momentum; Sonar markers; Market structure
  - Has it gone too far already? RSI; Bollinger Bands
  - Is real buying behind it? Candle pressure; Chaikin Money Flow; Money Flow Index; On-balance volume; Relative volume; Volume-backed candle
  - Does news explain the move? News on the asset; Asset headline sentiment
  - Do the facts support it? Analyst momentum; Insider buying; Earnings drift; Room to target; Short interest; Stocks against normal
  - Is everyone already in? Crowding; Funding rate; Long/short account ratio; Open interest and price; Speculator positioning
- **Plan (7):** Volatility (ATR); Support and resistance zones; Volume profile; Anchored VWAP; Fair value gaps; Chart shapes; Liquidation levels.
- **Manage (4 of their own, plus trend, stretched, news and crowding again):** Structure breaks; Divergence; Regime (ADX); Next rate decision.
- **Size and context (4):** Tide and sea state; One current; Rocks ahead; Liquidations.
- **Charts only (6):** Stochastic, Stoch RSI (repeat RSI); Candle; Sonar dot build-up; Seasonal tendency (at most 15 years); Options max pain.

## Judge
Each question: for, against, mixed or unknown. Two-thirds of its signals agreeing is the answer, otherwise mixed; so six trend signals get one vote. Unknown is shown, never counted as good; more than three unknown = "not
enough to judge", last. Order: fewest against, then most for ("fewest objections", not "most likely to rise"). Answers are counted; readings are still never added into one score. Questions must suit the funnel: a dip always looks
weak on momentum. Judgement, not proven: every case is recorded, taken or not.

## Position funnels: the pool is the open positions (core holdings left out)
A position is never filtered out: each funnel asks for one action, and none firing means "Hold: nothing to do".
| Funnel | Swing | Long-term |
|---|---|---|
| Close (any one) | Structure broken against you and Trend agrees; time limit reached; share earnings next day | Weekly close below its 10-month average, if above it since entry |
| Take part profit | Twice the risk gained: sell a third. Then only if Stretched and either Divergence or a sideways market agrees | Never |
| Protect | No stop set, or it can rise to 3 daily ranges below the best close | Same, 3 weekly ranges |
Shorts mirror. Shares dip uses its own exit and the no-stop warning. News, crowding, rough seas and big releases are warnings only.
**Add:** a find-funnel hit on something already held, labelled so; only if in profit and within the size limit, or a planned ladder step.
**Position facts needed:** style and funnel, entry, original stop, current stop, profit against risk, days held, best close, part already sold.
**Clashes:** Close, then Take part profit, then Protect; one message with every reason. **Flicker:** targets, missing stops and news show at once; swing chart reasons need two finished 4-hour candles; long-term ones the
weekly close. Advice stays until acted on, dismissed, or its reason has been gone a full day. Never closed because a day trade's day ended.
**New in the engine:** "My open positions" as a pool (today: a market, narrowed by size, trading volume or watchlist), funnels where any one stage is enough, and the position facts as conditions.

## Shares dip exit, corrected
Stop 2 daily ranges away; sell when two-thirds of the drop is won back; 20 trading days and the earnings limit stay; skipped if the gain is under 1.5 times the risk.

## Still open
Length of the swing time limit; asking the style of positions opened elsewhere; which questions suit which funnel.
