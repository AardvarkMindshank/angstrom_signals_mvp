# Market crash study

Development window ends 2024-10-29; evaluation after it (one look).

## S&P 500

### Development: 1990-01-02 to 2024-10-29

- Of the 10 best days, 7 came within 10 trading days of one of the 10 worst (random dates would give about 0.1).
- Of the 20 best days, 12 came within 10 trading days of one of the 20 worst (random dates would give about 0.5).

After a big down day (156 days; r <= -2.5 x the usual daily move), from the next close:

| Days later | After big down days | All days | Difference [95% interval] | Share up (after / all) |
| --- | --- | --- | --- | --- |
| 1 | -0.02% | +0.05% | -0.07 [-0.42, +0.29] | 54% / 54% |
| 5 | +0.30% | +0.23% | +0.07 [-0.54, +0.62] | 63% / 58% |
| 20 | +1.15% | +0.92% | +0.23 [-1.07, +1.34] | 67% / 65% |
| 60 | +3.71% | +2.75% | +0.96 [-0.96, +2.49] | 77% / 72% |

Split by where the market stood on the big down day (20 days later, from the next close):

- in a storm: 18 days, 20-day return vs all days -3.88 points [-11.03, +2.07]
- not in a storm: 138 days, 20-day return vs all days +0.77 points [-0.36, +1.75]
- above its 200-day average: 104 days, 20-day return vs all days +0.88 points [-0.35, +1.96]
- below its 200-day average: 52 days, 20-day return vs all days -1.06 points [-4.13, +1.53]

Average size of a daily move over the next 5 days: 1.33% after a big down day, 0.76% on all days.

Falls of 10% or more:

| Peak | Trough | Fall | Days down | Back to the peak | Days to recover | Big down days | First storm day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1990-01-02 | 1990-01-30 | -10.0% | 20 | 1990-05-21 | 77 | 3 | - |
| 1990-07-16 | 1990-10-11 | -19.2% | 62 | 1991-02-11 | 84 | 2 | 1990-08-28 |
| 1997-10-07 | 1997-10-27 | -10.8% | 14 | 1997-12-05 | 28 | 1 | - |
| 1998-07-17 | 1998-08-31 | -19.2% | 31 | 1998-11-23 | 59 | 3 | 1998-08-27 |
| 1999-07-16 | 1999-10-15 | -11.8% | 64 | 1999-11-16 | 22 | 0 | - |
| 2000-03-24 | 2000-04-14 | -11.1% | 15 | 2000-09-01 | 97 | 1 | 2000-04-14 |
| 2000-09-01 | 2002-10-09 | -47.4% | 525 | 2006-10-23 | 1017 | 8 | 2000-12-01 |
| 2007-10-09 | 2009-03-09 | -55.3% | 355 | 2012-04-02 | 774 | 8 | 2007-11-09 |
| 2015-07-20 | 2016-02-11 | -13.0% | 143 | 2016-04-18 | 45 | 6 | 2015-08-25 |
| 2018-01-26 | 2018-02-08 | -10.1% | 9 | 2018-07-25 | 115 | 4 | - |
| 2018-09-20 | 2018-12-24 | -19.4% | 65 | 2019-04-12 | 75 | 4 | 2018-11-02 |
| 2020-02-19 | 2020-03-23 | -33.8% | 23 | 2020-08-10 | 97 | 7 | 2020-03-03 |
| 2022-01-03 | 2022-10-12 | -24.5% | 195 | 2023-12-13 | 294 | 2 | 2022-02-18 |

Portfolio rules:

| Rule | Growth a year | Worst fall | Longest under water (days) | Worst 12 months | Held on the 10 best days | Average cash |
| --- | --- | --- | --- | --- | --- | --- |
| Hold (100% market) | +10.57% | -55.3% | 1541 | -47.5% | 100.0% | 0.0% |
| Fixed 85/15 | +9.58% | -48.7% | 1515 | -41.4% | 85.0% | 15.0% |
| Storm cash | +9.54% | -40.1% | 1387 | -32.6% | 66.5% | 18.1% |
| Buy the fall | +9.78% | -53.4% | 1513 | -46.5% | 98.0% | 10.5% |
| Storm then redeploy | +9.76% | -43.5% | 1386 | -32.9% | 66.5% | 14.2% |
| Storm, then buy the fall | +9.73% | -53.0% | 1423 | -46.3% | 98.0% | 11.8% |
| Storm with gold (from 2001) | +8.08% | -34.7% | 968 | -28.5% | 57.2% | 19.1% |

### Evaluation: 2024-10-30 to 2026-12-10

- Of the 10 best days, 5 came within 10 trading days of one of the 10 worst (random dates would give about 2.7).
- Of the 20 best days, 12 came within 10 trading days of one of the 20 worst (random dates would give about 7.1).

After a big down day (10 days; r <= -2.5 x the usual daily move), from the next close:

| Days later | After big down days | All days | Difference [95% interval] | Share up (after / all) |
| --- | --- | --- | --- | --- |
| 1 | +0.21% | +0.05% | +0.16 [-0.44, +0.96] | 50% / 55% |
| 5 | +2.49% | +0.26% | +2.23 [+0.86, +3.92] | 100% / 57% |
| 20 | +1.75% | +1.00% | +0.74 [-4.14, +5.20] | 50% / 64% |
| 60 | +9.06% | +3.56% | +5.49 [-2.64, +11.47] | 60% / 74% |

Split by where the market stood on the big down day (20 days later, from the next close):

- in a storm: 0 days, 20-day return vs all days +nan points [+nan, +nan]
- not in a storm: 10 days, 20-day return vs all days +0.74 points [-4.14, +5.20]
- above its 200-day average: 6 days, 20-day return vs all days -0.35 points [-2.42, +2.09]
- below its 200-day average: 4 days, 20-day return vs all days +2.92 points [-11.90, +10.53]

Average size of a daily move over the next 5 days: 1.51% after a big down day, 0.71% on all days.

Falls of 10% or more:

| Peak | Trough | Fall | Days down | Back to the peak | Days to recover | Big down days | First storm day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2025-02-19 | 2025-04-08 | -18.7% | 34 | 2025-06-26 | 54 | 3 | 2025-04-07 |
| 2026-10-06 | 2026-11-20 | -11.5% | 33 | not yet | - | 3 | - |

Portfolio rules:

| Rule | Growth a year | Worst fall | Longest under water (days) | Worst 12 months | Held on the 10 best days | Average cash |
| --- | --- | --- | --- | --- | --- | --- |
| Hold (100% market) | +10.91% | -18.7% | 87 | 4.2% | 100.0% | 0.0% |
| Fixed 85/15 | +10.05% | -16.0% | 85 | 4.3% | 85.0% | 15.0% |
| Storm cash | +9.17% | -16.0% | 91 | 4.3% | 81.0% | 15.9% |
| Buy the fall | +10.21% | -16.5% | 85 | 4.3% | 87.0% | 14.6% |
| Storm then redeploy | +9.17% | -16.0% | 91 | 4.3% | 81.0% | 15.9% |
| Storm, then buy the fall | +9.82% | -16.5% | 87 | 4.3% | 85.5% | 14.9% |
| Storm with gold | +8.84% | -16.0% | 92 | 4.3% | 79.0% | 15.9% |

## Nasdaq

### Development: 1990-01-02 to 2024-10-29

- Of the 10 best days, 5 came within 10 trading days of one of the 10 worst (random dates would give about 0.2).
- Of the 20 best days, 11 came within 10 trading days of one of the 20 worst (random dates would give about 0.6).

After a big down day (143 days; r <= -2.5 x the usual daily move), from the next close:

| Days later | After big down days | All days | Difference [95% interval] | Share up (after / all) |
| --- | --- | --- | --- | --- |
| 1 | -0.10% | +0.05% | -0.15 [-0.58, +0.25] | 55% / 55% |
| 5 | +0.25% | +0.26% | -0.01 [-0.61, +0.53] | 59% / 58% |
| 20 | +0.69% | +1.06% | -0.36 [-1.64, +0.77] | 64% / 63% |
| 60 | +4.16% | +3.25% | +0.92 [-1.31, +2.91] | 72% / 68% |

Split by where the market stood on the big down day (20 days later, from the next close):

- in a storm: 16 days, 20-day return vs all days -1.41 points [-8.31, +4.11]
- not in a storm: 127 days, 20-day return vs all days -0.23 points [-1.49, +0.85]
- above its 200-day average: 98 days, 20-day return vs all days -0.17 points [-1.60, +1.11]
- below its 200-day average: 45 days, 20-day return vs all days -0.78 points [-3.65, +1.83]

Average size of a daily move over the next 5 days: 1.40% after a big down day, 0.99% on all days.

Falls of 10% or more:

| Peak | Trough | Fall | Days down | Back to the peak | Days to recover | Big down days | First storm day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1990-01-03 | 1990-01-30 | -10.9% | 19 | 1990-06-01 | 85 | 3 | 1990-01-15 |
| 1990-07-16 | 1990-10-16 | -30.7% | 65 | 1991-03-05 | 96 | 4 | 1990-08-06 |
| 1992-02-12 | 1992-06-26 | -15.1% | 94 | 1992-11-24 | 105 | 2 | - |
| 1994-03-18 | 1994-06-24 | -13.7% | 67 | 1995-03-14 | 181 | 2 | 1994-04-26 |
| 1996-06-05 | 1996-07-24 | -16.6% | 34 | 1996-10-07 | 52 | 4 | 1996-07-15 |
| 1997-01-22 | 1997-04-02 | -13.5% | 48 | 1997-05-23 | 37 | 0 | 1997-03-31 |
| 1997-10-09 | 1997-12-24 | -14.1% | 53 | 1998-02-23 | 39 | 1 | - |
| 1998-04-22 | 1998-06-15 | -10.5% | 37 | 1998-07-08 | 16 | 1 | - |
| 1998-07-20 | 1998-10-08 | -29.5% | 57 | 1998-11-27 | 35 | 3 | 1998-08-27 |
| 1999-02-01 | 1999-02-17 | -10.4% | 11 | 1999-04-05 | 32 | 0 | - |
| 1999-04-26 | 1999-05-25 | -10.2% | 21 | 1999-06-30 | 25 | 0 | - |
| 1999-07-16 | 1999-08-10 | -13.1% | 17 | 1999-09-10 | 22 | 0 | - |
| 2000-03-10 | 2002-10-09 | -77.9% | 647 | 2015-04-23 | 3155 | 4 | 2000-04-14 |
| 2015-07-20 | 2016-02-11 | -18.2% | 143 | 2016-08-05 | 122 | 5 | 2015-08-27 |
| 2018-08-29 | 2018-12-24 | -23.6% | 80 | 2019-04-23 | 81 | 3 | 2018-10-25 |
| 2019-05-03 | 2019-06-03 | -10.2% | 20 | 2019-07-03 | 22 | 2 | - |
| 2020-02-19 | 2020-03-23 | -30.1% | 23 | 2020-06-08 | 53 | 6 | 2020-03-09 |
| 2020-09-02 | 2020-09-23 | -11.8% | 14 | 2020-11-25 | 45 | 2 | - |
| 2021-02-12 | 2021-03-08 | -10.5% | 15 | 2021-04-26 | 34 | 2 | - |
| 2021-11-19 | 2022-12-28 | -36.4% | 277 | 2024-02-29 | 293 | 3 | 2022-02-01 |
| 2024-07-10 | 2024-08-07 | -13.1% | 20 | 2024-10-29 | 58 | 3 | - |

Portfolio rules:

| Rule | Growth a year | Worst fall | Longest under water (days) | Worst 12 months | Held on the 10 best days | Average cash |
| --- | --- | --- | --- | --- | --- | --- |
| Hold (100% market) | +11.23% | -77.9% | 3801 | -62.9% | 100.0% | 0.0% |
| Fixed 85/15 | +10.28% | -71.0% | 3597 | -56.0% | 85.0% | 15.0% |
| Storm cash | +10.45% | -67.5% | 3399 | -49.4% | 69.0% | 18.5% |
| Buy the fall | +10.49% | -76.8% | 3721 | -62.9% | 98.5% | 7.1% |
| Storm then redeploy | +10.88% | -68.4% | 3352 | -49.4% | 76.0% | 11.2% |
| Storm, then buy the fall | +10.28% | -76.7% | 3753 | -62.7% | 98.5% | 7.7% |

### Evaluation: 2024-10-30 to 2026-12-10

- Of the 10 best days, 5 came within 10 trading days of one of the 10 worst (random dates would give about 3.0).
- Of the 20 best days, 13 came within 10 trading days of one of the 20 worst (random dates would give about 7.5).

After a big down day (10 days; r <= -2.5 x the usual daily move), from the next close:

| Days later | After big down days | All days | Difference [95% interval] | Share up (after / all) |
| --- | --- | --- | --- | --- |
| 1 | +0.00% | +0.06% | -0.05 [-0.89, +1.00] | 50% / 55% |
| 5 | +2.67% | +0.29% | +2.38 [+0.58, +4.55] | 90% / 56% |
| 20 | +1.59% | +1.13% | +0.45 [-5.67, +6.05] | 40% / 60% |
| 60 | +8.06% | +4.11% | +3.96 [-9.84, +14.16] | 50% / 66% |

Split by where the market stood on the big down day (20 days later, from the next close):

- in a storm: 0 days, 20-day return vs all days +nan points [+nan, +nan]
- not in a storm: 10 days, 20-day return vs all days +0.45 points [-5.67, +6.05]
- above its 200-day average: 5 days, 20-day return vs all days -0.75 points [-3.90, +2.02]
- below its 200-day average: 5 days, 20-day return vs all days +1.95 points [-13.69, +12.60]

Average size of a daily move over the next 5 days: 1.99% after a big down day, 1.00% on all days.

Falls of 10% or more:

| Peak | Trough | Fall | Days down | Back to the peak | Days to recover | Big down days | First storm day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2024-12-16 | 2025-04-08 | -24.3% | 76 | 2025-06-27 | 55 | 5 | - |
| 2025-10-29 | 2026-03-30 | -13.2% | 103 | 2026-04-15 | 11 | 0 | - |
| 2026-10-06 | 2026-11-20 | -18.1% | 33 | not yet | - | 3 | - |

Portfolio rules:

| Rule | Growth a year | Worst fall | Longest under water (days) | Worst 12 months | Held on the 10 best days | Average cash |
| --- | --- | --- | --- | --- | --- | --- |
| Hold (100% market) | +11.32% | -24.3% | 130 | -1.0% | 100.0% | 0.0% |
| Fixed 85/15 | +10.55% | -20.8% | 129 | -0.0% | 85.0% | 15.0% |
| Storm cash | +9.32% | -20.8% | 134 | -0.0% | 82.0% | 15.9% |
| Buy the fall | +10.68% | -21.5% | 129 | 0.0% | 88.5% | 14.2% |
| Storm then redeploy | +9.32% | -20.8% | 134 | -0.0% | 82.0% | 15.9% |
| Storm, then buy the fall | +10.84% | -21.5% | 129 | 0.3% | 88.5% | 14.2% |

## Bitcoin

### Development: 2015-01-01 to 2024-10-29

- Of the 10 best days, 3 came within 10 trading days of one of the 10 worst (random dates would give about 0.5).
- Of the 20 best days, 5 came within 10 trading days of one of the 20 worst (random dates would give about 2.0).

After a big down day (64 days; r <= -2.5 x the usual daily move), from the next close:

| Days later | After big down days | All days | Difference [95% interval] | Share up (after / all) |
| --- | --- | --- | --- | --- |
| 1 | +0.85% | +0.22% | +0.63 [-0.57, +1.93] | 53% / 53% |
| 5 | -0.20% | +1.10% | -1.30 [-3.94, +1.42] | 50% / 55% |
| 20 | +4.43% | +4.80% | -0.37 [-5.27, +4.73] | 66% / 58% |
| 60 | +18.82% | +16.14% | +2.67 [-7.00, +13.09] | 61% / 61% |

Split by where the market stood on the big down day (20 days later, from the next close):

- in a storm: 0 days, 20-day return vs all days +nan points [+nan, +nan]
- not in a storm: 64 days, 20-day return vs all days -0.37 points [-5.27, +4.73]
- above its 200-day average: 34 days, 20-day return vs all days +3.89 points [-1.86, +10.47]
- below its 200-day average: 26 days, 20-day return vs all days -6.17 points [-13.52, +1.61]

Average size of a daily move over the next 5 days: 3.62% after a big down day, 2.39% on all days.

Falls of 10% or more:

| Peak | Trough | Fall | Days down | Back to the peak | Days to recover | Big down days | First storm day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2015-01-02 | 2015-01-14 | -43.5% | 12 | 2015-10-30 | 289 | 3 | - |
| 2015-11-04 | 2015-11-11 | -24.4% | 7 | 2015-12-08 | 27 | 1 | - |
| 2015-12-15 | 2016-01-15 | -21.7% | 31 | 2016-04-26 | 102 | 1 | - |
| 2016-06-16 | 2016-08-02 | -28.6% | 47 | 2016-12-02 | 122 | 3 | - |
| 2017-01-04 | 2017-01-11 | -32.6% | 7 | 2017-02-23 | 43 | 3 | - |
| 2017-03-03 | 2017-03-24 | -26.5% | 21 | 2017-04-26 | 33 | 3 | - |
| 2017-05-24 | 2017-05-27 | -16.6% | 3 | 2017-06-02 | 6 | 1 | - |
| 2017-06-11 | 2017-07-16 | -34.8% | 35 | 2017-08-05 | 20 | 2 | - |
| 2017-09-01 | 2017-09-14 | -35.5% | 13 | 2017-10-12 | 28 | 1 | - |
| 2017-11-08 | 2017-11-12 | -20.2% | 4 | 2017-11-16 | 4 | 0 | - |
| 2017-12-07 | 2017-12-09 | -15.2% | 2 | 2017-12-16 | 7 | 0 | - |
| 2017-12-16 | 2018-12-15 | -83.4% | 364 | 2020-11-30 | 716 | 7 | 2018-02-05 |
| 2021-01-08 | 2021-01-27 | -25.4% | 19 | 2021-02-08 | 12 | 1 | - |
| 2021-02-21 | 2021-02-28 | -21.6% | 7 | 2021-03-11 | 11 | 0 | - |
| 2021-03-13 | 2021-03-25 | -15.6% | 12 | 2021-04-13 | 19 | 0 | - |
| 2021-04-13 | 2021-07-20 | -53.1% | 98 | 2021-10-19 | 91 | 2 | 2021-06-10 |
| 2021-10-20 | 2021-10-27 | -11.4% | 7 | 2021-11-08 | 12 | 0 | - |
| 2021-11-08 | 2022-11-21 | -76.6% | 378 | 2024-03-04 | 469 | 10 | - |
| 2024-03-13 | 2024-09-06 | -26.2% | 177 | not yet | - | 3 | - |

Portfolio rules:

| Rule | Growth a year | Worst fall | Longest under water (days) | Worst 12 months | Held on the 10 best days | Average cash |
| --- | --- | --- | --- | --- | --- | --- |
| Hold (100% market) | +74.03% | -83.4% | 1079 | -69.5% | 100.0% | 0.0% |
| Fixed 85/15 | +65.28% | -77.2% | 1066 | -62.8% | 85.0% | 15.0% |
| Storm cash | +63.54% | -76.5% | 1069 | -62.8% | 84.5% | 16.2% |
| Buy the fall | +68.86% | -82.5% | 1069 | -68.5% | 94.5% | 3.3% |
| Storm then redeploy | +70.15% | -79.1% | 1054 | -68.2% | 89.5% | 6.0% |
| Storm, then buy the fall | +67.45% | -82.5% | 1069 | -68.5% | 94.0% | 3.8% |

### Evaluation: 2024-10-30 to 2026-12-11

- Of the 10 best days, 4 came within 10 trading days of one of the 10 worst (random dates would give about 1.7).
- Of the 20 best days, 6 came within 10 trading days of one of the 20 worst (random dates would give about 6.2).

After a big down day (13 days; r <= -2.5 x the usual daily move), from the next close:

| Days later | After big down days | All days | Difference [95% interval] | Share up (after / all) |
| --- | --- | --- | --- | --- |
| 1 | +0.17% | -0.02% | +0.19 [-1.32, +1.71] | 54% / 49% |
| 5 | -3.36% | -0.10% | -3.26 [-7.67, +1.42] | 15% / 49% |
| 20 | -11.71% | -0.41% | -11.30 [-18.94, -3.63] | 8% / 46% |
| 60 | -7.13% | -0.84% | -6.29 [-14.58, +4.09] | 23% / 48% |

Split by where the market stood on the big down day (20 days later, from the next close):

- in a storm: 0 days, 20-day return vs all days +nan points [+nan, +nan]
- not in a storm: 13 days, 20-day return vs all days -11.30 points [-18.94, -3.63]
- above its 200-day average: 4 days, 20-day return vs all days -6.25 points [-18.50, +0.80]
- below its 200-day average: 9 days, 20-day return vs all days -14.19 points [-26.51, -3.75]

Average size of a daily move over the next 5 days: 2.65% after a big down day, 1.67% on all days.

Falls of 10% or more:

| Peak | Trough | Fall | Days down | Back to the peak | Days to recover | Big down days | First storm day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2024-12-17 | 2025-01-09 | -12.9% | 23 | 2025-01-21 | 12 | 0 | - |
| 2025-01-21 | 2025-04-08 | -28.1% | 77 | 2025-05-18 | 40 | 1 | - |
| 2025-08-13 | 2025-08-31 | -12.2% | 18 | 2025-10-05 | 35 | 1 | - |
| 2025-10-06 | 2026-12-05 | -65.5% | 425 | not yet | - | 11 | 2026-02-07 |

Portfolio rules:

| Rule | Growth a year | Worst fall | Longest under water (days) | Worst 12 months | Held on the 10 best days | Average cash |
| --- | --- | --- | --- | --- | --- | --- |
| Hold (100% market) | -18.65% | -65.5% | 430 | -48.3% | 100.0% | 0.0% |
| Fixed 85/15 | -14.90% | -58.8% | 430 | -42.4% | 85.0% | 15.0% |
| Storm cash | -16.34% | -60.0% | 430 | -44.0% | 84.0% | 17.2% |
| Buy the fall | -18.72% | -64.1% | 430 | -46.4% | 95.5% | 6.2% |
| Storm then redeploy | -18.38% | -63.8% | 430 | -46.1% | 96.0% | 6.1% |
| Storm, then buy the fall | -18.89% | -64.1% | 430 | -46.5% | 95.5% | 6.4% |

