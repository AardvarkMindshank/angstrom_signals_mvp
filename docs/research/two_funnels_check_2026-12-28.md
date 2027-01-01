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

## Results (GitHub run 52309039780, 28 Dec 2026, 20:53 Bangkok)
```
== Bitcoin: 2018-09-13 to 2024-10-29
rise 2018-12-15 to 2019-06-26 +308%: gone by entry: 28-day ['15%', '15%', '12%', '11%', '15%'], 55-day alone 11%, today's 42%
rise 2019-12-17 to 2020-02-14 +56%: gone by entry: 28-day ['47%', '44%', '37%', '48%', '43%'], 55-day alone 64%, today's 87%
rise 2020-03-12 to 2021-01-08 +745%: gone by entry: 28-day ['17%', '17%', '17%', '17%', '17%'], 55-day alone 29%, today's 29%
rise 2021-01-27 to 2021-04-13 +109%: gone by entry: 28-day ['already in', 'already in', 'already in', 'already in', 'already in'], 55-day alone already in, today's already in
rise 2021-07-20 to 2021-11-08 +127%: gone by entry: 28-day ['43%', '40%', '36%', '49%', '36%'], 55-day alone 40%, today's 40%
rise 2022-11-21 to 2024-03-13 +363%: gone by entry: 28-day ['19%', '19%', '18%', '19%', '18%'], 55-day alone 12%, today's 26%
28-day rule (5 start days pooled, about 31 trades each): trades 156, winners 60%, average win +22.9%, average loss -4.9%, average trade +11.69%, median trade +2.11%, without the best trade +10.49%
   in the market 33% | a year +55% against holding +49% | worst fall -35% against -77% | trades a year 5.1 | worst point inside a trade -20%
   by year: {2018: '+0% / hold -42%', 2019: '+88% / hold +94%', 2020: '+213% / hold +302%', 2021: '+85% / hold +60%', 2022: '-16% / hold -64%', 2023: '+39% / hold +156%', 2024: '+22% / hold +72%'}
Today's breakout (1 start days pooled, about 14 trades each): trades 14, winners 71%, average win +31.6%, average loss -6.8%, average trade +20.63%, median trade +5.95%, without the best trade +11.63%
   in the market 33% | a year +41% against holding +49% | worst fall -38% against -77% | trades a year 2.3 | worst point inside a trade -9%
   by year: {2018: '+0% / hold -42%', 2019: '+63% / hold +94%', 2020: '+94% / hold +302%', 2021: '+23% / hold +60%', 2022: '+0% / hold -64%', 2023: '+45% / hold +156%', 2024: '+43% / hold +72%'}
2018-12-01 to 2019-07-31 ['2019-01-07..2019-01-17 -9.9%', '2019-02-11..2019-02-16 -2.1%', '2019-02-21..2019-03-23 +0.5%', '2019-04-02..2019-06-11 +92.6%', '2019-06-16..2019-07-21 +21.9%']
2020-03-01 to 2020-06-30 ['2020-04-11..2020-04-21 -0.4%', '2020-04-26..2020-05-31 +28.6%']
2021-11-01 to 2022-11-30 ['2022-02-20..2022-02-25 -4.4%', '2022-03-02..2022-03-07 -13.5%', '2022-03-27..2022-04-01 +2.2%', '2022-04-06..2022-04-11 -7.3%', '2022-07-20..2022-07-25 -3.5%', '2022-07-30..2022-08-04 -4.0%', '2022-08-09..2022-08-19 -2.6%']
2023-04-01 to 2023-09-30 ['2023-06-25..2023-07-20 -2.0%']

== Ether: 2018-09-13 to 2024-10-29
rise 2018-12-15 to 2019-01-06 +84%: gone by entry: 28-day ['98%', '82%', '69%', '71%', '50%'], 55-day alone never, today's never
rise 2019-01-29 to 2019-06-26 +225%: gone by entry: 28-day ['12%', '29%', '28%', '27%', '30%'], 55-day alone 20%, today's 50%
rise 2019-12-17 to 2020-02-14 +134%: gone by entry: 28-day ['39%', '42%', '36%', '37%', '35%'], 55-day alone 35%, today's 52%
rise 2020-03-12 to 2020-09-01 +341%: gone by entry: 28-day ['26%', '26%', '25%', '26%', '26%'], 55-day alone 48%, today's 48%
rise 2020-09-23 to 2021-02-19 +510%: gone by entry: 28-day ['13%', '14%', '13%', '14%', '14%'], 55-day alone 19%, today's 19%
rise 2021-02-28 to 2021-05-11 +194%: gone by entry: 28-day ['already in', '38%', '23%', '35%', '28%'], 55-day alone already in, today's already in
rise 2021-07-20 to 2021-09-05 +121%: gone by entry: 28-day ['26%', '71%', '61%', '72%', '43%'], 55-day alone 58%, today's 58%
rise 2021-09-21 to 2021-11-08 +74%: gone by entry: 28-day ['74%', '61%', '74%', '69%', '65%'], 55-day alone 69%, today's 69%
rise 2022-01-22 to 2022-04-03 +46%: gone by entry: 28-day ['never', '85%', '67%', '66%', 'never'], 55-day alone 85%, today's never
rise 2022-06-18 to 2022-08-13 +99%: gone by entry: 28-day ['62%', '67%', '43%', '67%', '64%'], 55-day alone 77%, today's never
rise 2022-11-09 to 2023-04-16 +92%: gone by entry: 28-day ['already in', 'already in', '48%', 'already in', 'already in'], 55-day alone 35%, today's 63%
rise 2023-10-12 to 2024-03-11 +164%: gone by entry: 28-day ['21%', '21%', '33%', '21%', '22%'], 55-day alone 15%, today's 15%
28-day rule (5 start days pooled, about 32 trades each): trades 159, winners 54%, average win +23.0%, average loss -9.6%, average trade +8.05%, median trade +0.70%, without the best trade +7.14%
   in the market 32% | a year +32% against holding +54% | worst fall -52% against -79% | trades a year 5.2 | worst point inside a trade -31%
   by year: {2018: '-20% / hold -28%', 2019: '-20% / hold -2%', 2020: '+210% / hold +470%', 2021: '+185% / hold +399%', 2022: '-15% / hold -67%', 2023: '+8% / hold +91%', 2024: '+7% / hold +16%'}
Today's breakout (1 start days pooled, about 14 trades each): trades 14, winners 64%, average win +48.3%, average loss -7.0%, average trade +28.57%, median trade +14.01%, without the best trade +12.28%
   in the market 31% | a year +51% against holding +54% | worst fall -49% against -79% | trades a year 2.3 | worst point inside a trade -14%
   by year: {2018: '+0% / hold -28%', 2019: '+41% / hold -2%', 2020: '+219% / hold +470%', 2021: '+151% / hold +399%', 2022: '+0% / hold -67%', 2023: '+11% / hold +91%', 2024: '+1% / hold +16%'}

Both coins, 28-day: moves 18; already in 11%, never in 2%, went in during 87%, then 35% of it had gone (median)
Both coins, today: moves 18; already in 11%, never in 17%, went in during 72%, then 48% of it had gone (median)
Both coins, 55-day alone: moves 18; already in 11%, never in 6%, went in during 83%, then 35% of it had gone (median)
Both coins, 28-day: caught +47% of a move on average (slid +31%); made more than 99% of the slides, caught more than 99% of them
Both coins, today: caught +40% of a move on average (slid +31%); made more than 99% of the slides, caught more than 92% of them

clean from: {'BZ=F': '2016-01-04', 'CL=F': '2015-12-28', 'CT=F': '2024-03-07', 'GC=F': '2021-12-27', 'HG=F': '2021-12-27', 'KC=F': '2024-03-19', 'NG=F': '2015-12-30', 'PA=F': '2023-12-27', 'PL=F': '2024-01-29', 'RB=F': '2016-01-04', 'SB=F': '2015-12-28', 'SI=F': '2021-12-30', 'ZC=F': '2015-12-28', 'ZS=F': '2016-01-15', 'ZW=F': '2015-12-28'}
CL=F 2020-2022, two of three: ['2020-01-31..2020-06-26 short +52%', '2020-06-26..2020-09-08 long -1%', '2020-09-08..2020-12-09 short -9%', '2020-12-09..2021-12-21 long +56%', '2021-12-21..2021-12-29 short -10%', '2021-12-29..2022-07-07 long +38%', '2022-07-07..2022-07-14 short +2%', '2022-07-14..2022-08-04 long -3%', '2022-08-04..2022-08-25 short -6%', '2022-08-25..2022-09-01 long -7%', '2022-09-01..2022-10-07 short -0%', '2022-10-07..2022-11-18 long -3%', '2022-11-18..2022-12-27 short +3%', '2022-12-27..2023-01-04 long -3%']
NG=F 2020-2022, two of three: ['2020-08-10..2020-09-22 long -24%', '2020-09-22..2021-02-23 short -1%', '2021-02-23..2021-03-09 long -10%', '2021-03-09..2021-04-21 short -1%', '2021-04-21..2021-05-19 long +7%', '2021-05-19..2021-06-03 short +0%', '2021-06-03..2021-08-20 long +28%', '2021-08-20..2021-08-27 short -10%', '2021-08-27..2021-12-07 long -20%', '2021-12-07..2022-01-12 short -11%', '2022-01-12..2022-07-07 long +43%', '2022-07-07..2022-07-14 short -19%', '2022-07-14..2022-10-14 long +4%', '2022-10-14..2022-11-18 short +11%', '2022-11-18..2022-12-05 long -13%', '2022-12-05..2022-12-12 short -18%', '2022-12-12..2022-12-27 long -26%', '2022-12-27..2023-06-28 short +56%']
markets 11

== Commodities, two of three (5 start days pooled, about 512 trades each)
both ways: trades 2561, winners 34%, average win +10.7%, average loss -4.9%, average trade +0.44%, median trade -1.75%, without the best trade +0.37%
long: trades 1282, winners 32%, average win +13.5%, average loss -4.9%, average trade +0.97%, median trade -1.85%, without the best trade +0.82%
short: trades 1279, winners 36%, average win +8.3%, average loss -4.9%, average trade -0.09%, median trade -1.66%, without the best trade -0.14%
equal-risk book 2016-12-29 to 2024-10-29: a year +1.1%, swings 3.6%, return per unit of risk +0.31 (chance range about +/- 0.71), worst fall -8%
by year: {2016: '-0.0%', 2017: '-2.1%', 2018: '+2.2%', 2019: '-1.6%', 2020: '+5.6%', 2021: '+4.1%', 2022: '+4.3%', 2023: '-4.7%', 2024: '+1.0%'}
markets that made money: 7 of 11

== Commodities, all three (5 start days pooled, about 407 trades each)
both ways: trades 2034, winners 38%, average win +8.1%, average loss -4.2%, average trade +0.51%, median trade -1.25%, without the best trade +0.48%
long: trades 996, winners 41%, average win +8.7%, average loss -3.9%, average trade +1.25%, median trade -1.01%, without the best trade +1.19%
short: trades 1038, winners 36%, average win +7.4%, average loss -4.5%, average trade -0.19%, median trade -1.49%, without the best trade -0.25%
equal-risk book 2016-12-29 to 2024-10-29: a year +1.0%, swings 2.8%, return per unit of risk +0.37 (chance range about +/- 0.71), worst fall -6%
by year: {2016: '-0.0%', 2017: '-1.7%', 2018: '+0.8%', 2019: '-2.4%', 2020: '+6.8%', 2021: '+2.5%', 2022: '+3.7%', 2023: '-2.9%', 2024: '+1.2%'}
markets that made money: 9 of 11

== Commodities, today (1 start days pooled, about 107 trades each)
both ways: trades 107, winners 37%, average win +30.1%, average loss -11.4%, average trade +4.09%, median trade -7.18%, without the best trade +2.61%
long: trades 50, winners 38%, average win +40.3%, average loss -11.3%, average trade +8.33%, median trade -7.25%, without the best trade +5.20%
short: trades 57, winners 37%, average win +20.8%, average loss -11.5%, average trade +0.38%, median trade -6.43%, without the best trade -1.09%
equal-risk book 2016-12-29 to 2024-10-29: a year +1.0%, swings 3.5%, return per unit of risk +0.30 (chance range about +/- 0.71), worst fall -8%
by year: {2016: '+0.0%', 2017: '-1.4%', 2018: '+0.6%', 2019: '-5.2%', 2020: '+3.2%', 2021: '+6.5%', 2022: '+5.1%', 2023: '-2.1%', 2024: '+1.6%'}
markets that made money: 7 of 11

Commodities, two of three: moves 14; already in 1%, never in 0%, went in during 99%, then 17% of it had gone (median)
Commodities, all three: moves 14; already in 0%, never in 14%, went in during 86%, then 25% of it had gone (median)
Commodities, today: moves 14; already in 0%, never in 7%, went in during 93%, then 21% of it had gone (median)
Commodities, two of three: caught +15% of a move on average (slid -12%); made more than 75% of the slides, caught more than 93% of them
Commodities, all three: caught +20% of a move on average (slid -10%); made more than 81% of the slides, caught more than 99% of them
Commodities, today: caught +16% of a move on average (slid -12%); made more than 76% of the slides, caught more than 88% of them
0Z Post job cleanup.
0Z Post job cleanup.
[command]/usr/bin/git version
git version 2.56.1
Temporarily overriding HOME='/home/runner/work/_temp/586aeb2c-1ea9-43ed-9fd1-a0e0064bcb55' before making global git config changes
Adding repository directory to the temporary git global config as a safe directory
[command]/usr/bin/git config --global --add safe.directory /home/runner/work/angstrom_signals_mvp/angstrom_signals_mvp
[command]/usr/bin/git config --local --name-only --get-regexp core\.sshCommand
[command]/usr/bin/git submodule foreach --recursive sh -c "git config --local --name-only --get-regexp 'core\.sshCommand' && git config --local --unset-all 'core.sshCommand' || :"
[command]/usr/bin/git config --local --name-only --get-regexp http\.https\:\/\/github\.com\/\.extraheader
http.https://github.com/.extraheader
[command]/usr/bin/git config --local --unset-all http.https://github.com/.extraheader
[command]/usr/bin/git submodule foreach --recursive sh -c "git config --local --name-only --get-regexp 'http\.https\:\/\/github\.com\/\.extraheader' && git config --local --unset-all 'http.https://github.com/.extraheader' || :"
[command]/usr/bin/git config --local --name-only --get-regexp ^includeIf\.gitdir:
[command]/usr/bin/git submodule foreach --recursive git config --local --show-origin --name-only --get-regexp remote.origin.url
##[warning]Node.js 20 is deprecated. The following actions target Node.js 20 but are being forced to run on Node.js 24: actions/checkout@11d5960a326750d5838078e36cf38b85af677262, actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065. For more information see: https://github.blog/changelog/2025-09-19-deprecation-of-node-20-on-github-actions-runners/
```

**Added after the results above (28 Dec, 20:57), at the head trader's request:** the yearly result, worst fall and 2022 of the breakout *without* the 10-month check. The first run
showed only its timing. It is one more try on the same years, so it is weaker evidence than the rules fixed beforehand. Nothing else is changed or tried.

The result (run 52309414862, 28 Dec 20:55; left out of this page by mistake, added 2 Jan 2027). Breakout, long, before platform fees, to 29 Oct 2024:

| | With the check | Without it |
|---|---|---|
| Bitcoin: a year / worst fall / 2022 / trades | +41% / -38% / 0% / 14 | +49% / -34% / -22% / 17 |
| Ether: a year / worst fall / 2022 / trades | +51% / -49% / 0% / 14 | +55% / -49% / -16% / 17 |

**Decision (Angus, 28 Dec 2026, 21:12):** neither new funnel is built. Crypto breakout's buying side drops the 10-month check; shorts keep it.
