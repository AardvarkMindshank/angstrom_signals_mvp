# The provided funnels, and what to do with open positions (28 Dec 2026)

The one page on this. Every reviewer checks this text; anything that says otherwise elsewhere is out of date. Angus, 28 Dec, 01:04: "a very useful set of funnels, based on our already
defined signal sets, that will surface good buy opportunities. And I want a robust way of surfacing actions needed on existing positions." 01:07: is a Set's plain yes or no part of the problem?
**Status: REJECTED by Angus, 28 Dec 2026, 01:16 and 01:19.** Kept only until the next version replaces it. Do not build from it.

## 0. What has been agreed, and what is only an idea
**Corrected 28 Dec 2026, 01:31.** This list is not a set of orders. Agreed positions rules live in docs/design/trade.md (section on exits, and the ladder life-cycle) and
docs/research/george_forward_exception_2026-12-26.md; they win over this page. Read both before writing or saying anything about positions, stops or falls. Ideas of Angus's are to be challenged with reasons.
- **Longs and shorts, on every asset** (Dec). Each funnel shows both sides in every table and message, not in a footnote. In a falling market the shorts are the ideas.
- **Day trades are never closed because the day ended** (19 Dec, again 28 Dec). The ticket asks: close it, or turn it into a swing. He usually lets a winner run on a trailing exit.
- **Stops sit on the trading platform and execute there** (agreed 19 Dec, trade.md). The app never tracks a price to a stop; it only asks whether the position should change: at once when an order
  fills, otherwise after the close (the week for long-term). An earlier line here, "positions are watched all day", was wrong.
- **Positions lane:** take profit, trim, add, hold, and rotations, out of one holding into a better idea, with the money flow shown (Dec design). Core holdings are never suggested for sale.
- **How he says he makes money** (25 Dec; his idea, not a rule: agreed 26 Dec that Overreaction is paper only and Panic buying is its own staged pot): buying falls that look temporary in big, well-known companies; buying when there is "blood on the street" and getting out when there is euphoria. 
  A rule that sells every fall works against it.
- **Funnels find different things** (28 Dec); narrowing happens inside the funnel, with Sets; strength is a Set, not a formula added afterwards (27 Dec). Members build whatever they like.
- **Keeping every trade small limits gains** (25 Dec); accepts about a 35% worst case.
- **Cut what isn't working, especially if there is something better;** don't adjust for the sake of it, wait a day when something may be passing (26 Dec).
- Only our Sets; no paper accounts on the page; one row of ideas, positions below, money flow between; works on every connected platform.

## 0b. WITHDRAWN 28 Dec 2026, 01:51: signed by the trader who has been retired; not agreed, do not build from it
1. Each Set answers yes, no or unknown, and will also show its reading ("No earnings due": yes, 23 days away). Unknown never counts as yes. To be built: strength, the 6-month move adjusted for volatility, shown as a place among all shares or coins we cover. Readings from different Sets are never added into one score.
2. Too many candidates: make a Set stricter inside the funnel ("strongest 10% of all shares we cover", not of today's candidates). The cut-off is a choice, not a proven number. Some days a funnel finds nothing.
3. Four funnels feed George: Shares breakout, Shares dip (long only), Crypto breakout and Crypto dip (long only). Share and crypto longs need their market (S&P 500 or Bitcoin) above its 10-month average at the last month-end; shorts need it below then and still below now. Crypto breakout shorts also need a connected futures account. Commodities trend joins, long and short, once its price history passes our checks. Forex trend and Crypto dip shorts are paper only. Three day-trading funnels stay in the app but don't feed George. Crypto trend follower, Shares market leaders and Shares 52-week high would be retired. No Set has been shown to predict profits; funnels find setups that fit the rules, and many will lose.
4. George doesn't rank a dip against a currency trend. He shows each funnel's best idea, if it has one. Risk appetite sets size. If a price jump could lose more than about 1.5 times the chosen risk, the trade is shrunk or greyed with the reason, as is anything over a limit. Total open risk is at most 5%, and at most 3% in crypto, one sector or dollar pairs. At 1% a trade that is five full-risk trades, three in one group. Angus chooses. No ranking by lowest risk. Page layout stays; ideas row and positions check redrawn.

Sorting: dips measure strength up to the day before the dip; crypto uses each coin's own move; shorts weakest first, breakdowns only, liquid and borrowable names.
Forex: the pair's own trend plus a rate gap of at least 1 point. Every entry also cancels if the signal flips or price runs one range away. Swing exit = stop 1.5-2 daily ranges or past the swing point, a third off at 2R, then stop to entry and trail 2.5-3 ranges.

| Funnel | Long | Short |
|---|---|---|
| Shares breakout | Close at a new 55-day or 52-week high; exit on a weekly close below the 10-month average, wider stop on platform; expires 2-4 weeks | New low; swing exit, out before earnings; 3-5 days |
| Shares dip | Sharp 1-2 day drop above the 200-day average; swing exit, out before earnings; 3-5 days | None |
| Crypto breakout | New high, volatility not in top fifth; swing exit; 3-5 days | New low, same volatility rule; swing exit, 1x; 3-5 days |
| Crypto dip | Dip above the 200-day, then 4-hour turn up; swing exit; 3-5 days | Paper: mirror |
| Commodities trend | Uptrend, new high, speculators not crowded; 3 weekly ranges, trailing; 2-4 weeks | Mirror |
| Forex trend (paper) | Uptrend, new high (short: new low; added 28 Dec 01:44), rate gap in favour, volatility not in top fifth; swing stop, fixed take-profits (levels to be agreed); 3-5 days | Mirror |

Below is the rejected text.

## 1. The rule for a provided funnel (members build whatever they like)
Four steps, always in this order, from the Sets we have:
1. **Backdrop:** is the big picture on our side?
2. **Quality:** is it stronger than its market, or backed by interest rates, or not crowded?
3. **Trigger:** what happened today, or in the last few days? This is what makes one funnel different from another. Never left out.
4. **Safety:** is there a reason to stay out today?
Backdrop, Quality or Safety may be left out; the funnel's card says why. No new Sets, no ranking step, no count limits.

Why the trigger is compulsory: without one, a funnel lists a state that lasts for weeks. Counted on stored daily answers, Jan 2021 to Oct 2024, 161 large US shares and 300 coins, answers only, no returns:
Shares market leaders and Shares 52-week high found the same share within five days 81-82% of the time, and each listed about 50 of 161 on a normal day. The new Shares breakout and Shares dip
find the same share 6-14% of the time. About 20 combinations were counted, none on returns. The overlap justifies dropping Shares 52-week high; the other changes are design choices.

## 2. The funnels: 9 instead of 11
| Funnel | Style | Backdrop | Quality | Trigger | Safety | Change |
|---|---|---|---|---|---|---|
| **Shares breakout** | Long-term | Market above its 10-month average | Outperforming its market | Fresh breakout | No earnings due | Replaces Shares 52-week high |
| **Shares dip** | Swing | Market above its 10-month average | Outperforming its market | Brief dip in an uptrend | No earnings due | Shares pullback, now only shares beating the market; Shares market leaders goes |
| **Shares day** | Day | Trend up 1D | Trend up 1h | Opening range breakout, in play 15m | No market event today 15m | The last step moves to the 15-minute chart |
| **Crypto breakout** | Swing | Market above its 10-month average | Outperforming its market | Fresh breakout | Volatility not in its top fifth | Quality added; Crypto trend follower goes |
| **Crypto dip** | Swing | Market above its 10-month average | Outperforming its market | Brief dip in an uptrend, then Structure turned up 4h | left out: volatility usually jumps in a dip | Was Crypto pullback; Quality added |
| **Crypto flush** | Day | Trend up 1D | left out: the forced selling is the idea | Crypto flush, held 1h | left out: volatility jumps in a flush | Unchanged |
| **Crypto day** | Day | Trend up 1D | Trend up 1h | VWAP reclaimed 15m | left out: the day's costs decide | Unchanged |
| **Forex trend** | Long-term | Long-term uptrend | Interest rates favour the trade | Fresh breakout | Volatility not in its top fifth | Trigger added |
| **Commodities trend** | Long-term | Long-term uptrend | Speculators not crowded long | Fresh breakout | Volatility not in its top fifth | Safety added; works once joined prices are live |

Shorts mirror them as today; Shares dip is long only. Four Sets are in no provided funnel and stay in the library: Near its 52-week high (81% the same as Outperforming), Breakout after a squeeze
(always also a Fresh breakout), Supply tighter than normal (three commodities; shown on the idea), Crypto futures not crowded long (held back until its funding history passes its checks).

**New ideas a week while the market is up,** scaled to the live lists: Shares breakout about 16, Shares dip about 43 (bunched on days the market falls), Crypto breakout about 3, Crypto dip about 10 before its
4-hour step. Weeks with none, in the sample: shares 6% and 2%, Crypto breakout about 20%. When the market is below its average (22% of days for shares, 28% for coins) these show no longs: that is their job.
Forex and commodities were not counted. Counts include the 5-close and 2-close rule below.

**Running them:** one app-owned account runs every provided funnel, both directions; George reads only that. A dip counts until 5 closes in a row say No, a breakout in the middle of a funnel until 2; George
takes only new Candidates.

## 3. A Set gives back its reading as well as Yes or No
The engine already works out the numbers behind every answer; a funnel then keeps only Yes, No or Unknown. From now on it also keeps **one named reading per Set**, chosen once for each Set from the signals inside it:
Outperforming its market = 6-month change against its market; Fresh breakout = daily moves above the old high; Brief dip = RSI(2); No earnings due = days to the report; and so on.
- **Yes or No still decides** who passes. A funnel is a series of gates (Angus, 12 Dec).
- **The reading is for showing:** why an idea is here ("beat the S&P 500 by 18% in 6 months"), near misses ("1 daily move below a breakout"), and on a holding, a trend that is fading before it turns.
- **Never added up into one score.** A dip's RSI and a gap in interest rates are different things, and any weights would be invented. This is what "Set scores: deferred" (D7) becomes.
- **Kept in** new nullable `set_answers` columns (reading, unit) and in `funnel_coins.state`. The choice of reading sits outside the Set's body, so its `logic_hash` and stored history stay valid. Older answers and
  members' own Sets show no reading. The positions module runs these Sets for holdings itself.

## 4. From funnels to George's top row
Steps 2 to 4 and section 5 are for Angus's account only, enforced on the server; off for everyone else, beta testers included.
1. **Same asset twice?** One card, naming both funnels. Opposite directions: neither is shown.
2. **Can it be done?** Dropped if no connected platform offers it, there isn't the cash, or it breaks a limit (one position 20% of capital, all open risk 5%, things that move together 3%), or if its
   trend is against it now (long-term: last weekly close below its 10-month average; swing: Trend down 1D; mirrored for shorts).
3. **Risk:** the loss if the price jumps past the safety exit in a bad gap, against the planned loss: Low up to 1.25 times, Medium up to 1.5, High above. The risk setting sets the planned loss (0.5, 1 or 2% of
   capital) and Cautious hides High.
4. **Order:** funnels take turns in the table's order, starting one place later each day. Within a funnel, the highest 12-month move for its own volatility first (lowest for shorts); no reading goes last. This is a
   tie-break, not a forecast. At most five, and fewer when fewer pass.
Day funnels are listed on the funnel page but do not feed George's top row.

## 5. Open positions: one check, one answer
After each daily close every open position goes down this list. **The first that is true is its action; anything else that is true is listed under it.** If none is: "Nothing to do". Fixed rules decide; the AI only
words them. Copied positions and holdings marked as core are left out of Close and Trim.
| | What is checked | Action |
|---|---|---|
| 1 | It closed past its safety exit and is still open | **Close it** |
| 2 | Its trend has turned since entry. Long-term: a weekly close below its 10-month average. Swing: Trend down 1D. (Mirrored for shorts; if the entry date is unknown, whether it is true now) | **Close it** |
| 3 | A day trade still open after its day | **Close it** |
| 4 | A swing with earnings in the next 3 trading days | **Close it** before the report |
| 5 | No safety exit | **Set a safety exit**, at the ticket's level |
| 6 | Over a limit: 20% of capital in one holding, 5% total risk, 3% in things that move together | **Trim** to the limit; the largest risk first |
| 7 | A swing open 10 daily closes that never closed halfway to take profit 1 and never reached it | **Close it**; "Keep as long-term" is offered only if it is in profit and in a Long-term uptrend, with size and exit reworked |
| 8 | A swing reached take profit 1 and it wasn't taken | **Take profit 1**: close a third and move the safety exit to entry plus costs |
| 9 | The trailing exit has moved: 3 weekly moves behind the best close (long-term, once a week), 2.5 daily moves (swing after take profit 1) | **Raise the safety exit** |
**The trigger is never checked again:** a breakout or a dip is over in days, and that says nothing about the holding.

**What can't be checked is shown as "Not checked" with the reason, counted, and never called "Nothing to do":**
- Safety exits can be read on eToro only. Elsewhere the plan's is used, marked "not confirmed on the platform"; with none, "we can't see one" (check 5 can save one in the app: "Not on the platform: you must close it yourself").
- Cost and open date are missing for coins deposited, so 7, 8 and 9 can't run. Take profit 1 comes from a ticket or Journal plan. Earnings: S&P 500 shares. "Move together" means crypto, one share sector, or dollar pairs.
- Day trades: only once the ticket plan can save the style "day".
- Style: the ticket's plan, then the Journal's purpose, then long-term. Moves are ATR(14), daily or weekly.
**One module,** extended from `ticket_watch.py`, serves the pages, the alerts and George, with a daily freshness check and a data map entry. Each action is logged once, at that close.

## 6. What we can and can't say
These are screens for well-known ways of entering a trend. In our own tests no Set predicted returns (24 Dec 2026), so no funnel is called good, proven or tested to make money. What limits the damage is the exit, the
size and the limits. George's top row is one strategy, one version, frozen with its benchmark, costs, agreed fall and pass mark before its first trade; funnel results are descriptive; any later change is a new version.

**Before members:** they see facts against their own plan, never an action ("No safety exit set", "Closed below your safety exit", "Daily trend is now down"), and the same list for everyone, unfiltered by cash, holdings or
risk setting. No member release, even of that, without written sign-off from a lawyer for each country served; opt-in and disclaimers do not replace a licence. This replaces the 7 Dec rule "never sell or close" for Angus's account only.
