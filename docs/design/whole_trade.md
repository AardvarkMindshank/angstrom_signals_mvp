# The whole trade: where all 61 signals work (29 Dec 2026)

**Status: DIRECTION AGREED by Angus, 29 Dec 2026, 00:06 ("I like this direction"). Exact definitions are in section "Exact definitions" below and win over anything above it; they are for him to see, nothing is built.**
00:09-00:12: he asked whether the seven questions were MECE, then left it to us, wanting a "rich" set of opinions from the signals we have. Now six questions; no signal lost. Head trader's design.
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


# Exact definitions (29 Dec 2026, 00:20). Every number is a judgement or a common convention, not a tested result.
Units: daily range = ATR(14) on 1D; weekly range = ATR(14) on 1W; 1R = entry to the original stop (swing 2 daily ranges, long-term 3 weekly). Shorts reverse every test unless said.

## A. Find funnels (stages, all 1D)
| Funnel | Style | Long | Short | Money |
|---|---|---|---|---|
| Crypto breakout | Swing | Strongest fifth of the 100 largest coins over 3 weeks; Fresh breakout | Bitcoin below its 10-month average; weakest fifth; Fresh breakdown | long real, short paper |
| Shares breakout | Long-term | Strongest tenth of the S&P 500 over 12 months without the latest; Fresh breakout; No earnings due | S&P 500 below its 10-month average; weakest tenth; Fresh breakdown; No earnings due | long real, short paper |
| Shares dip | Swing | Sharp drop: over 5 trading days fell at least 4.5 daily ranges, fell more than the S&P 500 over a month, no report in the past 7 days; No earnings due | none | paper |
| Commodities trend | Long-term | Last month-end above its own 10-month average; Fresh breakout | reverse | paper |
| Forex trend | Long-term | Interest rates favour the trade; Fresh breakout | reverse | paper |

## B. The six questions (one Group each with labels, wrapped in one Set; votes use `count_at_least`, which Groups have and Sets don't)
If For and Against both reach the votes, the answer is Mixed. Unknown never lowers the votes needed. Swing on 1D, long-term on 1W unless said. "Not asked" is shown apart from Unknown.
| Question | Looks at | Not for |
|---|---|---|
| 1 Trend: which way has it gone for months? | price, the long view | |
| 2 Stage: how far along is the current move? | price, the last few weeks | |
| 3 Money: is money coming in now? | trading activity | forex |
| 4 Crowd: is everyone already in? | bets already held | shares |
| 5 Reason: is there a reason outside the chart? | this asset only | |
| 6 Context: is the wider market helping? | the same for every asset in its market | commodities, forex, Bitcoin itself |
Trend and Stage both come from price, and Money partly does: they can't be fully separate.

**1 Trend, 4 of 6** (For / Against): ma.line SMA 200 (43 on 1W) above and rising / below and falling; ma.position standard_score >= +0.3 / <= -0.3; ma.pair EMA 20/50 fast_above / fast_below; ichimoku cloud above / below; trend.direction up / down;
mtf.alignment set "all" (1D) trend_counts.up >= 3 / down >= 3.
**2 Stage, first that fits:** Failing = 3 of 5 against; Stretched = RSI(14) >= 70 and Bollinger position >= 1 (shorts <= 30 and <= 0); Starting = 3 of 5 for and macd cross_up_ago <= 5; Under way = 3 of 5 for; otherwise Pausing.
The five: macd histogram > 0 and rising / < 0 and not rising; momentum.direction up / down; osc.wavetrend rising / falling; sonar.markers band_order rising / falling; structure.swings up / down.
| Stage | Breakout | Trend | Dip |
|---|---|---|---|
| Starting, Under way | For | For | For |
| Pausing | Mixed | Mixed | Mixed |
| Stretched | new idea Against, open position Mixed | Mixed | Mixed |
| Failing | Against | Against | Mixed |
**3 Money, 3 of 5 (commodities 3 of 4, no mfi):** flow.money up / down; volume.cmf >= +0.05 / <= -0.05; volume.mfi >= 55 / <= 45; obv.balance >= +0.3 / <= -0.3; volume.heavy_candle >= +0.3 / <= -0.3. volume.relative is shown, no vote (no direction).
**4 Crowd:** crypto 2 of 3: insights.crowding <= -50 / >= +50 (12 large coins); positioning.funding crowded shorts / crowded longs (still held back: its history must pass its checks); positioning.long_short more shorts / more longs than usual.
Commodities and forex: drivers.positioning <= -60 / >= +60. positioning.oi_price shown, no vote.
**5 Reason:** News and Facts each answer first; at least one For and none Against = For; the reverse = Against; otherwise Mixed; both unknown = Unknown.
News, 1 vote and none opposing: news.asset (48 h) good, or bad_news_priced_in / bad, or sell_the_news; sentiment.asset (thin_news = no) >= +30 / <= -30. Facts, shares 2 votes with 3 of 5 known: analyst_momentum >= +20 / <= -20; earnings_drift same;
target_room >= +30 / <= -30; insider_buying >= 30 / never (short: >= 30 Against); squeeze never / >= 50 (short: no vote). Oil, gasoline, gas: drivers.stocks >= +20 / <= -20. Forex: drivers.rate_gap >= +20 / <= -20. Others: news only. Use `exists` so a missing part doesn't make it all Unknown.
**6 Context, both, else Mixed:** the benchmark's trend.direction up / down; tides.tide tailwind / headwind. One vote, never a gate.

**Asked:** Crypto breakout 1-6 (Bitcoin not 6); Shares breakout 1 2 3 5 6; Shares dip 1 2 5; Commodities trend 1-5; Forex trend 1 2 4 5.
**Not enough to judge:** more than half of the asked are Unknown. **Order of new ideas:** fewest Against, then the largest share of asked that are For.

**REMOVED 2 Jan 2027:** the question Groups, the score and the position funnels described in this file were private to George, which breaks the architecture rule in CLAUDE.md. Do not build from B, C or F.

## B2. As built, 30 Dec 2026 (removed 2 Jan 2027)
- **The questions are provided Groups** (provided.case_groups, run by signal_groups): Trend daily and weekly, Stage buying and shorting, Chart shape, Money, Crowd (coins, futures), News, Facts (company buying and shorting, oil, currencies), Market, Tide. trade_case.py reads their labels and does section F's sum; tests/test_trade_case.py fails if George's files name a signal or hold a threshold.
- One engine addition, agreed in E as "is known": the rule word **sure** (an Unknown line counts as not met). Funding stays out of Crowd until its history passes.
- **The ideas row:** george_ideas.py runs two provided funnels as members see them: Equity breakout (Outperforming its market, Fresh breakout, No earnings due) and Crypto breakout (Fresh breakout, Volatility not in its top fifth). No new signal or Set. The "strongest tenth / fifth" in A is not built: Outperforming its market does that job, more loosely. An idea is on the list while every Set says Yes at the newest close.

## C. Position funnels (pool: every open position except core holdings; any one reason fires)
**CLOSE**
| Reason | Which | Test |
|---|---|---|
| Breakout failed | Swing breakout | daily close more than 1 daily range back through the broken 55-day level saved at entry |
| Chart turned | Swing | two finished 4h candles in a row: structure turned or broke down, and Trend group Bearish |
| Not working | Swing breakout | 20 trading days (crypto 28 days) held and profit under 1R |
| Report due | Swing shares | report on or before the next trading day, or overdue |
| Long trend gone | Long-term shares, commodities | weekly close below the 43-week average, after at least one above it since entry |
| Rate gap gone | Forex | gap in the trade's favour below 0 |
| Past its trail | all but dip | the new trailing stop would be at or beyond the price |
**PART CLOSE**
| Reason | Which | Test | Action |
|---|---|---|---|
| Over the size limit | all | above 22% of capital | sell down to 20% |
| Target reached | swing, not dip | profit at least 2R, nothing sold yet | sell a third |
| Tired move | swing, not dip, first third sold | Stage was Stretched, then within 10 daily candles Failing, or a regular divergence against us, or ADX ranging | sell half of what's left, once |
**RAISE THE STOP**
| Reason | Which | New stop |
|---|---|---|
| No stop set | all | 2 daily or 3 weekly ranges from the price |
| First third sold | swing | the better of entry and the trail |
| Trail | swing after the first third, daily close; long-term from entry, weekly close | best close less 3 daily / 3 weekly ranges; only in the trade's favour and by at least a quarter of a range |
**SHARES DIP** only: close at two-thirds of the drop won back, 20 trading days, or report due; stop 2 daily ranges, never trails; plus size limit and no-stop.
**HOLD** = nothing fired. Warnings: news, crowd or context newly Against; case weakened; rough or stormy sea; big release within a day; size between 20% and 22%.
**Case weakened** (warning only): questions known both times, open-position meanings; For to Mixed 1 step, Mixed to Against 1, For to Against 2, improvements subtract; at least 2 net steps down, at least one Against and as many Against as For, on two checks in a row.
**Row order:** no stop set; Close; Part close; Raise the stop; Hold with a warning; Hold. Ties: most money at risk first. One card per position, with every reason.
**Making room for a better idea** sits on the new idea's card, only when cash or risk blocks it: offers the weakest case held at least 10 trading days (changes trade.md, which rotated out of the most stretched). Linked positions over 3% risk: adds blocked, no forced sale.

## D. Chart shapes (Angus, 00:15: "commonly used inferences ... included in the best way")
Found today (shape.classic): head and shoulders, its inverse, double top, double bottom; forming, confirmed (close through the neckline) or failed.
- **Case:** inside Stage. A shape confirmed within 10 daily (4 weekly) candles moves the answer one step: with the trade, Mixed to For (Against stays); against it, For to Mixed, Mixed to Against. If a shape each way is confirmed in the window neither counts (30 Dec 2026, was "newest wins": a Group can't compare the two ages); none, forming, failed or too little history changes nothing and is never Unknown.
- **Plan (swing, shape with the trade):** enter after a close through the neckline, at most 1 daily range past it; stop a quarter range beyond the last low if that is 1.5 to 2 ranges from entry, else the normal stop; the measured target is a marker, with a warning if nearer than 2R. Shares dip keeps its own plan.
- **Positions:** forming or confirmed against = warning; confirmed within 10 daily candles after Stretched also counts as a Tired move. Never closes or moves a stop by itself. Entered because of a shape that has `failed` = Close (save the shape at entry).
- **No shape funnel yet:** Lo, Mamaysky and Wang (NBER w7613) find some information; head and shoulders alone made no money in S&P 500 shares (Savin et al.), and worked for two of six currencies, where simpler rules did better (Osler and Chang, NY Fed sr42). Record every shape; decide 30 June.
- **Build next, in order:** triangles, rectangles, flags and pennants, wedges, cup and handle. Skip triple tops, diamonds, rounded tops.

## E. What has to be built (architecture review, 29 Dec 00:14)
Works today: vote counting in Group labels, the benchmark's trend for shares and crypto, 12-month momentum without the latest month. Small: an "is known" test for labels (an early unknown rule ends the answer, `exists` doesn't help); one labelled "case" step that
combines two Groups and counts For and Against; use `tides.tide`'s `wind`. Real work: a nightly ranking table (strongest tenth or fifth; no 3-week change exists); a position runner of its own, keyed by member, connection and position (funnel stages are "and" only and kept per
asset); a record saved at entry (original stop, level broken, shape, the six answers; best close from stored prices). **Biggest risk: stale or missing positions.** Sync is daily, `_save_open` deletes before inserting, and a failure is only printed: make the swap atomic, report
failures, show "can't check" when stale. Binance, Coinbase and Kraken stops are not read today, so "No stop set" can't be judged there. Member rows stay out of the shared answer store and public logs.
Order: 1. safe sync and entry record; 2. "is known" and the case step; 3. ranking table and find funnels; 4. position runner, warnings only; 5. making room.
Drawing: docs/design/drafts/george_positions (invented positions).

## F. The score (Angus, 29 Dec 00:19: strength from the coherence of the signals, added into one score; trader agrees and withdraws "never one score")
**Strength** = (For votes - Against votes) / votes asked in that market, dividing by at least 2; -1 to +1; Unknown signal counts 0. Votes face the trade, so shorts use the same sum. Reason = average of its known parts (News, Facts). Unknown question = 0.
**Stage:** its five votes; if Stretched, -0.5 for a new breakout idea, else 0; on a dip any negative becomes 0; confirmed shape with the trade +0.5 unless the answer is Against, against it -0.5; keep within -1 and +1.
**Score** = average of the asked questions x 100, equal weights, whole number, shown with "5 of 6 known". Bands: +50 Strong case; +20 Fair case; -19 to +19 Split; -20 Weak case; -50 Case against (judgement).
**Used for:** order of new ideas (highest first; below +20 George doesn't put it forward, but it stays in the funnel), and position warnings. **Never** closes, part closes, moves a stop, sets size or is shown as a chance of winning. More than half Unknown: no score, listed last.
**Replaces** the "fewest Against" order and the step-count test in C: **Case weakened** = down at least 30 points since entry and below +20 on two checks in a row, comparing only questions known both times.
Agreement isn't proof: Trend's six signals all read price and nearly always agree. Dips answer three questions, so their scores swing more. Angus, 00:21: test it going forward, and backtest some of it where that can tell us something. Save every vote, strength and score from day one.

## The Trade page's tabs (AGREED, Angus 29 Dec 01:21; matches the ways of sailing agreed 21 Dec, Trade.jsx MODES)
- **Bareboat:** own trades, every number typed, nothing suggested. **Flotilla:** the member's OWN ideas: search any asset or arrive from an asset page, watchlist or the Pro chart; the ticket has a plan filled in and George advises at the side. Today's Trade page, with search, open positions and saved plans.
- **Autopilot = the page in G below.** George steers new ideas and existing positions; the captain decides each one. **No search and no own ideas here.** Never call this page Flotilla. **FFS:** later.
- Trade links from elsewhere open the ticket in Flotilla (or Bareboat, whichever of the two was used last), never Autopilot. George's idea list moves from today's Trade page to Autopilot.
- Proposed 29 Dec, not yet confirmed: Autopilot covers every open position, however it was opened (one pot of money, one risk limit); positions opened in Flotilla or Bareboat are marked "Your idea". The Flotilla ticket shows the six questions and score, and cash left and total risk after the trade.

## George's view on the Flotilla ticket (drawn 29 Dec 01:22 at Angus's request; head-trader and ui-reviewer changes in; AGREED, Angus 29 Dec 01:33)
- Drawing: Flotilla tab, own.jsx, on the app's real TradeTicket. The ticket is unchanged. In the side panel George's view (score, six icons, verdict, why not on his list, research and news) replaces the Trend, Stretch and Flow lines; order: Check first, George's view, The plan, next event. On phones it sits under Check first with its height fixed, so Style and Side don't jump.
- Same asset, side, style and kind of trade (breakout or dip), checked at the same time = same score in both tabs. Dip scoring only for an equity long that passes the sharp-drop test. "Not asked" and "Unknown" are shown apart; more than half unknown = no score.
- Judges the asset and direction, so it changes with Side and Style, never when a price is dragged. Never blocks Review, changes size, side, levels or purpose, or fills in "How sure?". Below +20: "I wouldn't put this forward ... Your call"; no extra confirmation. Trend against but Stage for = say "early, trend not turned yet".
- News and sentiment only behind a tap (agreed 19 Dec: no live headlines at the click). Save the score and answers with the trade. Bareboat shows none of it.
- Later: the Manage view gets the same panel for a holding: score now, and when bought for trades opened after this is built; same suggested step as Autopilot; ask the style once for positions opened elsewhere.

## The swing safety exit on the ticket and the Pro chart ladder (AGREED, Angus 29 Dec 01:33; exact rule by head-trader)
A = daily range; average and deepest from the order prices, as if all fill; a short is the mirror. One rule for every way of placing orders: `safetyExit` in web Ladder.jsx, `safety_exit` in ladder_helper.py.
- **Exit = 2 A from the average entry**, or further if needed to stay **half an A past the deepest order**.
- **Last daily swing point instead** (a quarter of an A past it) only when that exit lands 1.5 to 2 A from the average and still clears the orders by half an A.
- Dragging an order works it out again. A price the member sets is never moved. Unfilled orders: the exit stays put. Long-term (3 weekly ranges) and open positions: unchanged.
- Known effects: same planned loss, smaller position; take profit 1 (twice the risk) sits further away, so it is reached less often. The distances are judgement, not tested.

**"Count it in the money flow" (AGREED, Angus 29 Dec 01:36; was "In the plan"):** a what-if tick. It adds the idea to the money flow, cash left and total risk; it sends nothing, and Execute works without it. George's starting ticks: highest score first, each idea that still fits the cash (planned sales included) and the 5% risk limit.

## No more "core" holdings (AGREED, Angus 29 Dec 09:55, "Ok to all", with "a failed breakout is a warning only"; the style is called HODL on screen)
Leaving "core" out was Claude's over-reading of "core holdings are never suggested for sale". Every position is assessed.
- **New style "Hold for years":** scored on the long view (a broad fund skips Crowd and Reason); no profit-taking, trailing or missing-safety-exit reminders; a broken long trend is a warning, never Close. 20% limit applies to a single coin or equity, not a broad fund without leverage. Its risk is on its own line, outside the 5% trading limit (half its value for a fund, 80% for a coin): changes trade.md section 7. Opened outside the app: ask the style once; until then facts only, counted in full. Switching style later needs a reason, which is logged.
- **Snooze (the whole asset, for a time):** swing up to 7 days; longer styles 1 week, 1 month, 3 months. Breaks through once for: safety exit gone or passed, over 22% of the money, the platform's forced close near, an earnings report due on an equity swing, or a fall since the snooze of 2 daily ranges (swing) or 3 weekly (longer). Still counts in risk and cash; not offered to make room. Ends early on an add, a sale or a change of style. **Dismiss** = no to one suggestion, with a reason.

## G. George's whole page (Angus, 29 Dec 00:32 to 00:39: "I like it"; drawing in drafts/george_positions)
- **Top:** new ideas from the find funnels, highest score first. **Middle:** the money flow, pale = planned, solid = done; it changes with every idea or sale ticked, executed, dismissed or resized. **Below:** positions. A small 3-month chart on every asset.
- **Execute** on every card, always with a confirmation. A buy that needs a sale first says so ("First sell Solana") and stays off until the sale is done. FFS executes by itself: later.
- **Research** opens the asset page; **In the news** opens Ripples on that asset. Going back returns to the same place on George.
- **Dismiss** asks why: one tap from a short list, or typed; required. Can be undone. A dismissed idea returns only on a new breakout; dismissed advice only when a new reason appears.
- **Journal, automatic:** every execution goes in by itself, with the plan, score, six answers and the quick questions. Buys use the ticket's own PurposeBox (what's it for, out by, how sure, why); sales and stop moves ask "Do you agree with George's reason?" (yes, partly, no) and a note; all optional.
  Dismissals go to the Journal as trades not taken, with price, score and reason, so they can be compared later with the trades taken. New store needed for dismissals: architecture-reviewer first.
- Only real-money ideas are on this page; paper funnels are named but not listed.
- **Settled 29 Dec:** the ticket's ladder uses the same safety exit as this page (see above). An add must be sized so the whole holding stays within 20%.
- **The six icons (Angus, 00:41: "excellent"):** hover or tap opens one small picture per question (price line, wave, flow bars, people, balance, boat), one plain sentence, and every signal's vote; on a phone it is a sheet from the bottom, and the other questions are one tap away.
- **Look (00:40):** modern, clean, clear, no Streamlit-style coloured boxes. Colour only where it means something.
- **Voice (00:46):** Dismiss and the sale confirmation use the app's own "Why?" box with the microphone (components/Mic.jsx), exactly as on the ticket.
- **Words:** as in docs/words.md. "Safety exit" was settled on 11 and 20 Dec for the whole app; this page and drawing had wrongly gone back to "stop" (corrected 29 Dec). Wherever this page says "stop" or "Shares ...", the screen says "safety exit" and "Equity ...".
- **Fix in the app's TicketChart too:** when two price labels sit close together, dragging one can move the other (UI review, 29 Dec).
- **Confirmation (Angus, 00:48):** never a text list of ladder orders. It shows the ticket's own draggable ladder chart (the position's chart, with a draggable stop, for sales and stop moves); the total, average and loss change as you drag. The 27 Dec design already asked for this; Execute on a card had skipped it.

## H. Safety exit: what is agreed and what is only proposed (Angus asked, 29 Dec 01:05)
**Agreed 19 Dec (trade.md section 4), unchanged here:** swing 1.5 to 2 daily ranges (this page uses 2) or just past the swing point; a third sold at twice the risk, then the exit moves to entry and trails 2.5 to 3 ranges (this page 3), once a day; long-term 3 weekly ranges and a weekly close below the 10-month average.
**Proposed, not agreed one by one:** closing a swing for breakout failed, chart turned, not working after 20 trading (28) days, chart shape failed; closing forex when the rate gap goes; selling half on a tired move (19 Dec made "tired" advice to tighten only); the equity dip's own exit; the 22% size trigger; the
quarter-range minimum move; replacing the weakest case, not the most stretched. The outline was shown at 00:00, the numbers only in the drawing's tabs. None is to be called a rule until he agrees it.

**Sections (Angus, 29 Dec 01:08, and before):** New ideas, How the money moves, Your positions and the Journal line each fold on their own, so one can be worked through at a time. Folded, each still says what matters: every idea or position with its state, money value (amount to buy; value and gain for a holding), small chart and score (tapping one opens the section on it); selling, buying, cash left and progress. First visit: only New ideas is open. The choice is remembered per member.
