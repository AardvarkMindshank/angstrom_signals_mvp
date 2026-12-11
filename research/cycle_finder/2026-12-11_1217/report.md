# Cycle finder study

85 assets; month-ends from 2003-01-01; development before 2019-01-01, evaluation after (one look). Rules fixed before any result was seen (see cycle_finder.py).

Chance level: a random walk reaches a cycle strength of 0.82 5% of the time (median 0.63). Months above 0.82 count as cyclic.

## How often things look cyclic

| Group | Asset-months | Share cyclic (dev) | Share cyclic (eval) | Share cyclic, own level (dev / eval) | Typical period (days) |
| --- | --- | --- | --- | --- | --- |
| sectors | 3777 | 1% | 0% | 1% / 0% | 137 |
| commodities | 3361 | 4% | 3% | 4% / 3% | 258 |
| cyclical shares | 10938 | 2% | 2% | 2% / 2% | 214 |
| steady shares | 3405 | 2% | 1% | 2% / 1% | 188 |
| growth shares | 2272 | 3% | 2% | 3% / 2% | 228 |

(5% would be expected from chance alone.)

## Does the cycle carry on?

Outcome: return over the next quarter of the cycle, against the whole list. Buy zone = near the bottom of the fitted cycle, sell zone = near the top. Differences are in percentage points; brackets are 95% intervals.

| Window | Months | Buy minus sell (cyclic months) | Buy minus sell (all months) | Projected move vs outcome, rank correlation (cyclic) | Gap below trend vs outcome (cyclic) | Projected move after taking out the gap (cyclic) |
| --- | --- | --- | --- | --- | --- | --- |
| Development | 192 | +0.52 [-3.76, +4.51] | -0.27 [-1.10, +0.60] | -0.12 [-0.28, +0.08] | +0.07 [-0.09, +0.24] | -0.18 [-0.34, +0.00] |
| Evaluation | 94 | +13.56 [+6.82, +20.70] | +0.90 [-0.80, +2.62] | +0.13 [-0.04, +0.32] | +0.36 [+0.08, +0.58] | +0.08 [-0.11, +0.32] |

With each asset's own chance level instead (cyclic-own months):

| Window | Asset-months | Buy minus sell | Projected move vs outcome | Projected move after taking out the gap |
| --- | --- | --- | --- | --- |
| Development | 369 | -0.74 [-4.82, +3.11] | -0.16 [-0.30, +0.04] | -0.20 [-0.34, -0.02] |
| Evaluation | 142 | +12.34 [+6.61, +19.01] | +0.24 [+0.07, +0.39] | +0.21 [-0.01, +0.39] |

By group (cyclic months, buy minus sell, percentage points):

| Group | Development | Evaluation |
| --- | --- | --- |
| sectors | +1.30 (23) | +nan (6) |
| commodities | +6.00 (91) | +20.75 (36) |
| cyclical shares | -0.39 (160) | +13.82 (64) |
| steady shares | +nan (41) | +nan (10) |
| growth shares | -7.86 (40) | +nan (15) |

## Do cycles last?

The 15 assets most often cyclic in development, and how their buy-minus-sell gap did in evaluation.

| Asset | Group | Cyclic (dev) | Cyclic (eval) | Typical period | Buy minus sell, dev | Buy minus sell, eval |
| --- | --- | --- | --- | --- | --- | --- |
| ZC=F | commodities | 16% | 0% | 275 | +nan | +nan |
| LYB | cyclical shares | 9% | 2% | 194 | +nan | +nan |
| TXN | cyclical shares | 6% | 0% | 312 | +nan | +nan |
| WMT | steady shares | 6% | 0% | 260 | +nan | +nan |
| CSX | cyclical shares | 6% | 3% | 312 | +nan | +nan |
| LE=F | commodities | 6% | 4% | 166 | +nan | +nan |
| SB=F | commodities | 6% | 0% | 258 | +nan | +nan |
| AAPL | growth shares | 6% | 4% | 378 | +nan | +nan |
| MOS | cyclical shares | 6% | 2% | 121 | +nan | +nan |
| AA | cyclical shares | 6% | 0% | 333 | +nan | +nan |
| ZS=F | commodities | 6% | 16% | 293 | +nan | +nan |
| CL=F | commodities | 5% | 3% | 235 | +nan | +nan |
| RCL | cyclical shares | 5% | 3% | 182 | +nan | +nan |
| MU | cyclical shares | 5% | 0% | 242 | +nan | +nan |
| NVDA | growth shares | 5% | 5% | 242 | +nan | +nan |

Evaluation, cyclic months, buy minus sell: these 15 +11.47 [+5.93, +21.75]; all others +14.45 [+4.05, +23.20].

## Today (month-end 2026-12-11)

| Asset | Group | Cycle (days) | Strength | Own 95% level | Phase | Zone |
| --- | --- | --- | --- | --- | --- | --- |
