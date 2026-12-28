# Two proposed funnels, followed through real past prices: rules fixed before any result (28 Dec 2026)

**Asked by Angus** (28 Dec, 20:46): "go ahead then and check these 2 new funnel candidates. Although I'm not sure why we're testing these when we've
tested the previous ones and they don't work." And (01:48): "a lot of the funnels find positions too late, that are already past their prime."

**What this can answer:** when each rule gets in and out, how much of a move has gone by then, against today's funnel for the same market; what a trade
made before platform fees; the cost at which it stops being worth it; the worst fall.
**What it can't:** prove an edge. The crypto study's years (2014-2023) overlap ours and its rule was chosen as the best of several, so agreeing with it is
not a second confirmation. Bitcoin and Ether move together: about one and a half assets, a handful of big moves. The commodity curve has no history here
(recorded since this month), so half of the second funnel can't be checked at all.

**Prices:** Binance daily (UTC) for Bitcoin and Ether, Aug 2017 on; our joined commodity histories (cocoa left out: from Apr 2025 only). Everything after
29 Oct 2024 is cut off as it is loaded. Percentages and dates only in the log.

**Rules (no others will be tried)**
1. *Crypto early trend, long only.* 28-day change in the top third of that coin's own 28-day changes so far (at least 365 of them). Checked every
   5 days, in at the next day's open, out at the next check where it no longer holds. Averaged over the five possible start days.
2. *Commodities trend, long and short.* At least two of the 1-, 3- and 12-month changes (21, 63, 252 sessions) agree. NOTE: three signs always give a
   majority, so without the curve this is always in the market. Second version, fixed now: all three agree, otherwise out. Checked every 5 sessions, in at the
   next session's open.
3. *Today's funnels, for the timing comparison:* market (for a commodity, itself) above/below its 10-month average at the last month-end, and a close beyond the prior
   55-day high/low. Also the 55-day high alone, to see what the 10-month check costs.

**A move:** closes, low to high (or high to low), ended by a turn of at least the threshold. Crypto: rises of at least 40% ended by a fall of at least 25%.
Commodities: 4 times that market's usual monthly move, either way. "Gone by entry" = share of the move (in log terms) passed at the first entry; 0 if already in; "missed" if never in.

**Reported whatever they show:** moves, share caught and missed, median share gone; trades, winners, average win and loss, average trade (= break-even round-trip cost);
growth and worst fall against holding; commodities as an equal-risk book by year. Trades in four windows chosen now: Bitcoin Dec 2018-Jul 2019, Mar-Jun 2020,
Nov 2021-Nov 2022, Apr-Sep 2023; oil and natural gas 2020-2022.

**Luck check:** the same positions slid to 2,000 other dates (all markets together), keeping time in the market, trade lengths and direction. On random
prices the 28-day rule also gets in earlier than today's funnel (44% of a move gone against 77%, tried before any real price), so "earlier" is a property of a faster
rule, not a sign that it works.

**Changed after both reviews, before any real price was read (28 Dec):**
- The measure that decides is the *share of each move caught, less what was lost on the wrong side of it*, against today's funnel and against the slides. "Share gone by
  entry" is shown beside it, with "already in" and "never in" counted apart: an always-in rule is often on the right side by luck.
- Commodities: "two of three", always in, is the version that decides (the head trader's rule without its curve). "All three" is shown for information.
- Today's funnels are followed with a simplified exit: a trail of 3 daily ranges (crypto) or 3 weekly ranges (commodities) from the best close; the third taken off is not modelled.
- Finished moves only. Each commodity only from the day its history has no contract jumps. No stop is modelled in the new rules; the worst point inside a trade is shown.
- The slides move every market by the same count within its own dates.

**Reading it:** a funnel is dropped if it catches no more of a move than today's, if its average trade before fees is zero or less, or if it made more than fewer than half of the
slides. Between half and 90%: unproven, paper only. Above 90%: still paper first. If the commodity trend half passes, it is followed as "Commodities trend", without "curve", while the
curve's history builds.
