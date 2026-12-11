# Crash playbook study

Development before 2019-01-01; evaluation from 2019-01-01 (looked at once). Rules fixed before any result was seen (see crash_playbook.py).

## Which playbook

Score: growth a year divided by the worst fall (higher is better), minus Hold's, median across the asset classes in development.

| Playbook | Median score vs Hold (dev) | Beat Hold (dev) | Median score vs Hold (eval) | Beat Hold (eval) | Switches a year (dev) |
| --- | --- | --- | --- | --- | --- |
| fast fall -> above 50-day **(chosen)** | +0.072 | 8 of 13 | -0.036 | 5 of 14 | 8.9 |
| fast fall -> 20-day breakout | +0.045 | 9 of 13 | -0.030 | 6 of 14 | 5.9 |
| below 200-day -> above 200-day | +0.034 | 9 of 13 | -0.058 | 5 of 14 | 7.1 |
| fast fall -> above 200-day | +0.034 | 8 of 13 | -0.112 | 4 of 14 | 8.6 |
| below 200-day -> above 50-day | +0.018 | 9 of 13 | -0.082 | 4 of 14 | 6.9 |
| below 200-day -> 20-day breakout | +0.017 | 8 of 13 | -0.065 | 4 of 14 | 4.5 |
| storm -> above 200-day | +0.009 | 9 of 13 | +0.007 | 8 of 14 | 2.4 |
| storm -> above 50-day | +0.007 | 7 of 13 | -0.021 | 5 of 14 | 2.6 |
| storm -> 20-day breakout | -0.003 | 5 of 13 | -0.029 | 4 of 14 | 1.9 |
| below 200-day -> a third back | -0.017 | 5 of 13 | -0.085 | 3 of 14 | 7.0 |
| fast fall -> a third back | -0.028 | 5 of 13 | -0.066 | 2 of 14 | 10.8 |
| storm -> a third back | -0.036 | 3 of 13 | -0.016 | 7 of 14 | 2.1 |

## US stocks (S&P 500 TR)

### Development: 1989-03-28 to 2018-12-31

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +9.8% | -55.3% | -47.5% | 1541 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +8.3% | -32.3% | -23.1% | 1351 | 81.3% | 5.2 |
| below 200-day -> above 200-day | +8.5% | -23.3% | -18.2% | 1061 | 77.9% | 6.1 |
| below 200-day -> above 50-day | +7.7% | -52.1% | -28.0% | 3184 | 84.5% | 5.9 |
| below 200-day -> 20-day breakout | +7.4% | -48.4% | -36.0% | 3453 | 81.8% | 3.8 |
| below 200-day -> a third back | +6.7% | -60.9% | -51.4% | 3620 | 89.5% | 7.0 |
| storm -> above 200-day | +8.2% | -44.1% | -29.1% | 1865 | 84.3% | 2.7 |
| storm -> above 50-day | +7.6% | -64.1% | -43.6% | 3587 | 91.5% | 2.8 |
| storm -> 20-day breakout | +7.7% | -58.8% | -43.2% | 3606 | 90.1% | 1.9 |
| storm -> a third back | +6.0% | -67.1% | -51.4% | 4653 | 94.2% | 3.7 |
| fast fall -> above 200-day | +9.1% | -19.9% | -16.4% | 974 | 79.9% | 6.0 |
| fast fall -> 20-day breakout | +8.1% | -38.8% | -30.1% | 1375 | 79.6% | 3.9 |
| fast fall -> a third back | +7.5% | -57.4% | -53.7% | 1674 | 88.0% | 8.0 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 1990-07-16 | 1990-10-11 | -19.2% | 55.7% | 32.8% | 8 | 1991-02-11 |
| 1998-07-17 | 1998-08-31 | -19.2% | 56.7% | 54.2% | 33 | 1998-11-23 |
| 2000-09-01 | 2002-10-09 | -47.4% | 57.6% | 60.2% | 5 | 2006-10-23 |
| 2007-10-09 | 2009-03-09 | -55.3% | 56.5% | 58.1% | 11 | 2012-04-02 |
| 2018-09-20 | 2018-12-24 | -19.4% | 63.2% | 0.0% | not yet | not yet |

### Evaluation: 2019-01-02 to 2026-12-10

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +15.7% | -33.8% | -19.7% | 488 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +11.0% | -24.3% | -20.6% | 626 | 85.1% | 5.4 |
| below 200-day -> above 200-day | +9.4% | -23.5% | -18.5% | 554 | 81.5% | 5.7 |
| below 200-day -> above 50-day | +11.0% | -21.5% | -18.1% | 607 | 85.2% | 6.2 |
| below 200-day -> 20-day breakout | +13.8% | -14.5% | -4.8% | 215 | 84.1% | 3.4 |
| below 200-day -> a third back | +12.3% | -26.6% | -19.7% | 593 | 91.9% | 7.9 |
| storm -> above 200-day | +11.9% | -18.4% | -14.5% | 480 | 84.4% | 2.5 |
| storm -> above 50-day | +14.0% | -20.2% | -17.6% | 488 | 89.8% | 4.8 |
| storm -> 20-day breakout | +16.9% | -18.0% | -3.2% | 216 | 89.1% | 2.0 |
| storm -> a third back | +16.2% | -21.7% | -13.6% | 380 | 94.0% | 5.0 |
| fast fall -> above 200-day | +9.3% | -27.7% | -25.2% | 626 | 83.3% | 5.3 |
| fast fall -> 20-day breakout | +12.4% | -17.8% | -15.9% | 545 | 84.4% | 3.7 |
| fast fall -> a third back | +11.3% | -29.5% | -25.9% | 615 | 92.3% | 8.1 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2020-02-19 | 2020-03-23 | -33.8% | 79.9% | 31.2% | 19 | 2020-08-10 |
| 2022-01-03 | 2022-10-12 | -24.5% | 36.0% | 8.5% | 13 | 2023-12-13 |
| 2025-02-19 | 2025-04-08 | -18.7% | 53.4% | 37.4% | 17 | 2025-06-26 |

## Nasdaq

### Development: 1986-03-27 to 2018-12-31

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +9.2% | -77.9% | -62.8% | 3801 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +11.0% | -38.8% | -27.8% | 883 | 73.2% | 6.7 |
| below 200-day -> above 200-day | +8.0% | -54.4% | -43.1% | 3466 | 71.6% | 6.2 |
| below 200-day -> above 50-day | +9.1% | -63.9% | -44.4% | 3842 | 80.1% | 6.3 |
| below 200-day -> 20-day breakout | +9.1% | -65.4% | -45.2% | 4332 | 77.8% | 4.4 |
| below 200-day -> a third back | +6.1% | -82.1% | -66.9% | 4731 | 84.6% | 7.8 |
| storm -> above 200-day | +8.7% | -68.3% | -45.5% | 3354 | 81.7% | 2.7 |
| storm -> above 50-day | +9.6% | -70.8% | -45.5% | 3515 | 89.3% | 3.1 |
| storm -> 20-day breakout | +9.6% | -71.9% | -45.9% | 3467 | 87.8% | 2.3 |
| storm -> a third back | +6.6% | -83.1% | -66.9% | 4731 | 90.8% | 4.1 |
| fast fall -> above 200-day | +7.2% | -45.0% | -31.4% | 2517 | 72.8% | 9.3 |
| fast fall -> 20-day breakout | +10.2% | -35.6% | -26.6% | 957 | 71.4% | 5.5 |
| fast fall -> a third back | +7.4% | -70.1% | -58.7% | 4644 | 81.5% | 10.4 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 1986-07-03 | 1986-09-16 | -16.4% | 75.3% | 42.4% | 33 | 1987-02-13 |
| 1987-08-27 | 1987-10-28 | -36.0% | 83.0% | 64.9% | 38 | 1989-08-03 |
| 1989-10-09 | 1990-10-16 | -33.0% | 76.8% | 68.1% | 20 | 1991-04-02 |
| 1992-02-12 | 1992-06-26 | -15.1% | 29.2% | 23.4% | 12 | 1992-11-24 |
| 1996-06-05 | 1996-07-24 | -16.6% | 56.0% | 49.4% | 22 | 1996-10-07 |
| 1998-07-20 | 1998-10-08 | -29.5% | 66.0% | 48.2% | 10 | 1998-11-27 |
| 2000-03-10 | 2002-10-09 | -77.9% | 73.3% | 67.3% | 5 | 2015-04-23 |
| 2015-07-20 | 2016-02-11 | -18.2% | 11.5% | 5.3% | 13 | 2016-08-05 |
| 2018-08-29 | 2018-12-24 | -23.6% | 62.5% | 0.0% | not yet | not yet |

### Evaluation: 2019-01-02 to 2026-12-10

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +17.1% | -36.4% | -35.3% | 569 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +13.3% | -22.2% | -20.3% | 554 | 83.6% | 4.4 |
| below 200-day -> above 200-day | +15.2% | -19.0% | -9.4% | 389 | 79.3% | 4.9 |
| below 200-day -> above 50-day | +12.5% | -34.3% | -32.6% | 659 | 85.9% | 4.7 |
| below 200-day -> 20-day breakout | +12.9% | -31.8% | -30.6% | 656 | 85.3% | 4.2 |
| below 200-day -> a third back | +13.4% | -40.9% | -39.9% | 870 | 89.8% | 5.8 |
| storm -> above 200-day | +15.7% | -24.3% | -9.4% | 372 | 83.4% | 2.0 |
| storm -> above 50-day | +14.8% | -28.1% | -26.9% | 521 | 90.3% | 2.8 |
| storm -> 20-day breakout | +15.4% | -25.9% | -24.6% | 515 | 90.6% | 2.8 |
| storm -> a third back | +16.9% | -26.9% | -25.6% | 517 | 90.9% | 2.8 |
| fast fall -> above 200-day | +16.4% | -14.2% | -9.4% | 379 | 80.0% | 4.2 |
| fast fall -> 20-day breakout | +14.2% | -17.8% | -16.8% | 392 | 83.1% | 4.2 |
| fast fall -> a third back | +15.6% | -34.4% | -33.6% | 656 | 89.5% | 7.2 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2020-02-19 | 2020-03-23 | -30.1% | 75.1% | 45.4% | 16 | 2020-06-08 |
| 2021-11-19 | 2022-12-28 | -36.4% | 47.0% | 59.0% | 10 | 2024-02-29 |
| 2024-12-16 | 2025-04-08 | -24.3% | 63.0% | 42.4% | 17 | 2025-06-27 |

## Japan (Nikkei)

### Development: 1971-04-08 to 2018-12-28

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +4.5% | -81.9% | -56.6% | 7129 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +5.9% | -40.6% | -32.0% | 2226 | 68.9% | 9.1 |
| below 200-day -> above 200-day | +6.8% | -40.1% | -26.0% | 2286 | 62.9% | 6.1 |
| below 200-day -> above 50-day | +4.5% | -63.4% | -36.8% | 7129 | 76.5% | 6.9 |
| below 200-day -> 20-day breakout | +4.0% | -71.9% | -35.9% | 7129 | 73.4% | 4.9 |
| below 200-day -> a third back | +4.8% | -63.1% | -35.5% | 7129 | 75.9% | 6.9 |
| storm -> above 200-day | +6.2% | -56.6% | -34.1% | 4007 | 79.7% | 1.6 |
| storm -> above 50-day | +4.9% | -78.4% | -47.5% | 7129 | 90.4% | 2.3 |
| storm -> 20-day breakout | +4.2% | -81.2% | -45.5% | 7129 | 90.3% | 1.9 |
| storm -> a third back | +4.7% | -64.6% | -36.2% | 7129 | 84.2% | 1.9 |
| fast fall -> above 200-day | +6.0% | -43.5% | -29.7% | 2474 | 65.1% | 7.3 |
| fast fall -> 20-day breakout | +6.3% | -43.3% | -29.0% | 4355 | 66.8% | 5.6 |
| fast fall -> a third back | +4.8% | -56.5% | -41.5% | 7129 | 73.6% | 10.0 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 1971-08-13 | 1971-08-24 | -20.7% | 31.8% | 68.6% | 56 | 1972-01-05 |
| 1973-01-24 | 1974-10-09 | -37.4% | 43.8% | 39.9% | 25 | 1978-03-28 |
| 1986-08-20 | 1986-10-22 | -16.5% | 24.3% | 44.8% | 15 | 1987-01-06 |
| 1987-10-14 | 1987-11-11 | -21.1% | 54.8% | 66.9% | 36 | 1988-04-07 |
| 1989-12-29 | 2009-03-10 | -81.9% | 96.9% | 21.7% | 6 | not yet |

### Evaluation: 2019-01-04 to 2026-12-11

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +14.6% | -31.3% | -23.5% | 408 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +4.7% | -37.0% | -27.9% | 1198 | 77.1% | 8.2 |
| below 200-day -> above 200-day | +3.2% | -35.5% | -33.0% | 756 | 70.5% | 10.0 |
| below 200-day -> above 50-day | +6.8% | -36.8% | -34.6% | 731 | 77.4% | 10.7 |
| below 200-day -> 20-day breakout | +7.0% | -33.8% | -31.1% | 731 | 71.4% | 6.2 |
| below 200-day -> a third back | +10.0% | -31.9% | -28.7% | 731 | 84.9% | 10.2 |
| storm -> above 200-day | +3.2% | -44.7% | -41.2% | 823 | 85.4% | 3.7 |
| storm -> above 50-day | +5.4% | -45.8% | -41.3% | 451 | 91.6% | 4.7 |
| storm -> 20-day breakout | +5.8% | -46.3% | -41.9% | 455 | 89.7% | 2.6 |
| storm -> a third back | +10.2% | -38.6% | -33.5% | 408 | 95.6% | 3.7 |
| fast fall -> above 200-day | +5.4% | -30.6% | -23.8% | 739 | 75.5% | 6.7 |
| fast fall -> 20-day breakout | +6.1% | -33.9% | -28.2% | 1148 | 74.7% | 5.7 |
| fast fall -> a third back | +11.5% | -35.8% | -28.3% | 1046 | 87.1% | 9.5 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2020-01-20 | 2020-03-19 | -31.3% | 65.3% | 47.1% | 28 | 2020-11-05 |
| 2021-09-14 | 2022-03-09 | -19.4% | 19.5% | -32.5% | 9 | 2023-05-19 |
| 2024-07-11 | 2025-04-07 | -26.3% | 22.2% | 46.9% | 18 | 2025-08-12 |

## UK (FTSE 100)

### Development: 1985-03-25 to 2018-12-31

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +5.0% | -52.6% | -42.2% | 3826 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +2.9% | -43.7% | -30.7% | 4924 | 74.1% | 8.6 |
| below 200-day -> above 200-day | +2.3% | -36.6% | -27.4% | 2200 | 67.4% | 9.6 |
| below 200-day -> above 50-day | +1.7% | -59.5% | -31.4% | 4924 | 77.1% | 8.4 |
| below 200-day -> 20-day breakout | +1.3% | -62.7% | -35.9% | 4924 | 74.2% | 5.9 |
| below 200-day -> a third back | +1.0% | -60.2% | -39.1% | 5166 | 81.7% | 10.3 |
| storm -> above 200-day | +4.7% | -44.1% | -24.5% | 2965 | 81.2% | 2.4 |
| storm -> above 50-day | +3.5% | -64.3% | -45.3% | 4800 | 91.6% | 2.4 |
| storm -> 20-day breakout | +3.3% | -64.9% | -43.4% | 4800 | 90.5% | 2.0 |
| storm -> a third back | +2.6% | -66.5% | -41.6% | 5166 | 91.7% | 3.1 |
| fast fall -> above 200-day | +2.6% | -35.4% | -26.8% | 2917 | 70.7% | 8.6 |
| fast fall -> 20-day breakout | +2.5% | -51.3% | -30.6% | 4924 | 71.2% | 5.5 |
| fast fall -> a third back | +2.4% | -55.4% | -35.9% | 5166 | 80.6% | 11.3 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 1987-07-16 | 1987-11-09 | -35.9% | 21.5% | 57.3% | 31 | 1990-01-03 |
| 1990-01-03 | 1990-09-28 | -19.2% | 57.0% | 48.5% | 7 | 1991-03-14 |
| 1992-05-11 | 1992-08-25 | -16.7% | 63.3% | 39.9% | 14 | 1992-11-27 |
| 1994-02-02 | 1994-06-24 | -18.3% | 74.2% | 22.0% | 15 | 1995-08-21 |
| 1998-07-20 | 1998-10-05 | -24.8% | 65.1% | 62.9% | 12 | 1999-02-24 |
| 1999-12-30 | 2003-03-12 | -52.6% | 36.3% | 38.4% | 4 | 2015-02-24 |
| 2015-04-27 | 2016-02-11 | -22.1% | 27.1% | 22.6% | 5 | 2016-12-28 |
| 2018-05-22 | 2018-12-27 | -16.4% | 58.5% | 0.0% | not yet | not yet |

### Evaluation: 2019-01-02 to 2026-12-11

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +6.1% | -35.0% | -30.7% | 867 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | -2.5% | -32.7% | -20.8% | 1930 | 77.7% | 9.1 |
| below 200-day -> above 200-day | -2.1% | -31.9% | -24.6% | 1863 | 73.2% | 10.8 |
| below 200-day -> above 50-day | -1.2% | -29.1% | -23.8% | 1930 | 80.9% | 10.1 |
| below 200-day -> 20-day breakout | +1.1% | -19.8% | -17.9% | 1012 | 76.7% | 6.0 |
| below 200-day -> a third back | +1.8% | -21.7% | -19.7% | 1012 | 88.5% | 9.8 |
| storm -> above 200-day | +4.2% | -22.0% | -16.8% | 754 | 89.3% | 1.8 |
| storm -> above 50-day | +4.1% | -23.3% | -18.3% | 933 | 94.9% | 2.0 |
| storm -> 20-day breakout | +3.6% | -24.8% | -19.9% | 936 | 93.7% | 1.5 |
| storm -> a third back | +4.5% | -22.6% | -17.5% | 769 | 95.1% | 1.8 |
| fast fall -> above 200-day | -1.2% | -31.7% | -19.8% | 1863 | 76.5% | 9.3 |
| fast fall -> 20-day breakout | -2.7% | -33.7% | -20.2% | 1863 | 74.2% | 6.3 |
| fast fall -> a third back | -1.3% | -30.9% | -20.2% | 1863 | 86.1% | 12.6 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2019-07-29 | 2020-03-23 | -35.0% | 54.6% | 11.6% | 26 | 2023-01-06 |

## Germany (DAX)

### Development: 1989-03-29 to 2018-12-28

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +7.3% | -72.7% | -58.2% | 1852 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +7.2% | -41.7% | -26.7% | 1248 | 73.3% | 8.5 |
| below 200-day -> above 200-day | +7.8% | -44.8% | -38.0% | 1782 | 68.4% | 5.3 |
| below 200-day -> above 50-day | +5.6% | -51.4% | -34.7% | 1914 | 80.9% | 6.8 |
| below 200-day -> 20-day breakout | +7.0% | -52.2% | -38.0% | 1589 | 78.1% | 4.1 |
| below 200-day -> a third back | +6.5% | -55.9% | -50.1% | 1878 | 84.2% | 6.4 |
| storm -> above 200-day | +7.4% | -47.0% | -38.0% | 1917 | 82.1% | 1.7 |
| storm -> above 50-day | +7.2% | -65.6% | -44.6% | 1807 | 91.8% | 2.6 |
| storm -> 20-day breakout | +7.1% | -69.2% | -49.1% | 3305 | 91.6% | 1.6 |
| storm -> a third back | +7.6% | -49.7% | -40.3% | 1611 | 88.4% | 1.9 |
| fast fall -> above 200-day | +8.2% | -44.0% | -40.0% | 1381 | 70.2% | 8.2 |
| fast fall -> 20-day breakout | +7.4% | -44.9% | -34.7% | 1364 | 70.9% | 5.4 |
| fast fall -> a third back | +6.8% | -51.9% | -43.5% | 1899 | 81.2% | 11.1 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 1989-09-08 | 1989-10-16 | -16.2% | -0.0% | 70.5% | 0 | 1989-12-07 |
| 1990-03-30 | 1991-01-15 | -33.0% | 46.1% | 53.2% | 15 | 1993-10-05 |
| 1994-01-03 | 1995-03-28 | -16.0% | -61.0% | 69.1% | 20 | 1995-09-13 |
| 1997-07-30 | 1997-10-28 | -18.2% | 11.3% | 46.3% | 25 | 1998-02-02 |
| 1998-07-20 | 1998-10-08 | -37.6% | 70.6% | 14.2% | 14 | 1999-12-14 |
| 2000-03-07 | 2003-03-12 | -72.7% | 57.6% | 83.3% | 8 | 2007-06-20 |
| 2007-07-16 | 2009-03-06 | -54.8% | 57.9% | 52.4% | 12 | 2013-05-03 |
| 2015-04-10 | 2016-02-11 | -29.3% | 44.8% | 18.1% | 15 | 2017-04-24 |
| 2018-01-23 | 2018-12-27 | -23.4% | 68.8% | 0.0% | not yet | not yet |

### Evaluation: 2019-01-02 to 2026-12-11

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +11.6% | -38.8% | -28.4% | 350 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +5.8% | -21.5% | -19.4% | 567 | 83.8% | 5.8 |
| below 200-day -> above 200-day | +5.6% | -23.3% | -19.5% | 435 | 78.0% | 8.1 |
| below 200-day -> above 50-day | +3.3% | -31.7% | -29.9% | 848 | 84.0% | 7.1 |
| below 200-day -> 20-day breakout | +2.5% | -30.2% | -28.4% | 700 | 82.4% | 4.9 |
| below 200-day -> a third back | +7.2% | -32.5% | -29.2% | 660 | 89.4% | 7.1 |
| storm -> above 200-day | +9.7% | -32.3% | -28.0% | 741 | 86.3% | 3.3 |
| storm -> above 50-day | +9.1% | -29.4% | -20.6% | 450 | 93.4% | 3.5 |
| storm -> 20-day breakout | +7.6% | -27.3% | -18.3% | 450 | 92.6% | 2.0 |
| storm -> a third back | +10.4% | -24.8% | -18.3% | 282 | 95.5% | 3.3 |
| fast fall -> above 200-day | +7.0% | -17.4% | -13.3% | 299 | 80.9% | 5.0 |
| fast fall -> 20-day breakout | +5.1% | -19.2% | -17.9% | 450 | 82.2% | 4.3 |
| fast fall -> a third back | +9.3% | -23.7% | -19.0% | 433 | 89.0% | 6.0 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2020-02-19 | 2020-03-18 | -38.8% | 84.4% | 20.6% | 28 | 2020-12-28 |
| 2022-01-05 | 2022-09-29 | -26.4% | 29.3% | 69.3% | 18 | 2023-05-19 |
| 2025-03-06 | 2025-04-09 | -16.0% | 3.5% | 30.2% | 11 | 2025-05-09 |

## Hong Kong (Hang Seng)

### Development: 1988-04-12 to 2018-12-31

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +7.7% | -65.2% | -63.8% | 2516 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +9.6% | -39.7% | -30.8% | 2005 | 69.3% | 8.6 |
| below 200-day -> above 200-day | +7.8% | -43.7% | -37.1% | 2752 | 65.9% | 6.2 |
| below 200-day -> above 50-day | +7.0% | -61.0% | -55.6% | 1961 | 78.5% | 6.9 |
| below 200-day -> 20-day breakout | +6.2% | -72.4% | -68.6% | 2433 | 76.4% | 4.4 |
| below 200-day -> a third back | +6.8% | -65.9% | -61.8% | 2752 | 80.6% | 6.4 |
| storm -> above 200-day | +7.3% | -58.4% | -48.2% | 1833 | 84.5% | 1.5 |
| storm -> above 50-day | +8.2% | -58.2% | -51.6% | 1624 | 92.2% | 2.0 |
| storm -> 20-day breakout | +7.3% | -64.9% | -60.0% | 2334 | 91.4% | 1.5 |
| storm -> a third back | +6.4% | -65.9% | -61.8% | 2508 | 86.5% | 2.4 |
| fast fall -> above 200-day | +5.9% | -46.3% | -43.0% | 2752 | 67.4% | 11.0 |
| fast fall -> 20-day breakout | +8.6% | -41.4% | -36.6% | 1732 | 66.6% | 5.9 |
| fast fall -> a third back | +8.5% | -61.2% | -58.1% | 2752 | 76.4% | 10.2 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 1989-05-15 | 1989-06-05 | -36.7% | 83.4% | 44.7% | 38 | 1990-07-02 |
| 1990-07-23 | 1990-09-28 | -22.5% | 45.4% | 44.6% | 15 | 1991-03-04 |
| 1992-11-12 | 1992-12-03 | -22.8% | 38.7% | 35.7% | 28 | 1993-03-04 |
| 1994-01-04 | 1995-01-23 | -42.9% | 73.1% | 38.8% | 9 | 1996-10-09 |
| 1997-08-07 | 1998-08-13 | -60.1% | 73.1% | 58.0% | 18 | 1999-12-24 |
| 2000-03-28 | 2003-04-25 | -54.1% | 39.0% | 81.2% | 6 | 2006-10-26 |
| 2007-10-30 | 2008-10-27 | -65.2% | 78.0% | 44.4% | 31 | 2018-01-16 |
| 2018-01-26 | 2018-10-30 | -25.8% | 31.5% | -83.2% | 15 | not yet |

### Evaluation: 2019-01-02 to 2026-12-11

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | -1.5% | -52.8% | -42.1% | 1431 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | -3.2% | -40.7% | -26.3% | 1890 | 54.3% | 13.0 |
| below 200-day -> above 200-day | +0.0% | -34.0% | -24.3% | 1582 | 46.5% | 10.2 |
| below 200-day -> above 50-day | -5.8% | -50.4% | -33.0% | 1890 | 65.1% | 12.2 |
| below 200-day -> 20-day breakout | -5.1% | -52.9% | -34.8% | 1431 | 63.4% | 7.2 |
| below 200-day -> a third back | -3.5% | -47.5% | -44.0% | 1431 | 62.8% | 11.0 |
| storm -> above 200-day | -0.1% | -37.5% | -32.1% | 1452 | 73.1% | 1.8 |
| storm -> above 50-day | -2.8% | -45.4% | -32.1% | 1431 | 88.1% | 4.0 |
| storm -> 20-day breakout | -3.7% | -50.7% | -35.5% | 1431 | 88.7% | 2.0 |
| storm -> a third back | -0.7% | -40.1% | -32.1% | 1674 | 79.0% | 1.8 |
| fast fall -> above 200-day | -1.9% | -42.7% | -26.2% | 1890 | 49.1% | 13.2 |
| fast fall -> 20-day breakout | -2.2% | -36.8% | -23.8% | 1890 | 52.1% | 8.7 |
| fast fall -> a third back | -5.1% | -53.9% | -36.4% | 1890 | 67.5% | 15.5 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2019-04-09 | 2020-03-23 | -28.1% | 25.8% | 15.6% | 26 | 2021-01-25 |
| 2021-02-17 | 2022-10-31 | -52.8% | 61.1% | 18.6% | 10 | not yet |

## Emerging markets (EEM)

### Development: 2004-07-09 to 2018-12-31

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +7.7% | -66.4% | -63.6% | 2486 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +4.5% | -41.8% | -31.1% | 1699 | 72.0% | 9.3 |
| below 200-day -> above 200-day | +6.9% | -39.2% | -25.2% | 1933 | 65.9% | 9.7 |
| below 200-day -> above 50-day | +7.4% | -36.4% | -23.1% | 1682 | 76.2% | 8.7 |
| below 200-day -> 20-day breakout | +7.6% | -34.9% | -21.0% | 1933 | 72.5% | 5.5 |
| below 200-day -> a third back | +5.4% | -60.0% | -53.3% | 2810 | 79.7% | 8.8 |
| storm -> above 200-day | +4.5% | -46.1% | -46.0% | 2810 | 85.0% | 3.1 |
| storm -> above 50-day | +5.3% | -54.1% | -44.5% | 1933 | 92.3% | 3.5 |
| storm -> 20-day breakout | +5.9% | -52.8% | -43.0% | 1933 | 89.6% | 2.5 |
| storm -> a third back | +3.5% | -71.1% | -66.3% | 2810 | 90.5% | 4.1 |
| fast fall -> above 200-day | +6.1% | -34.3% | -30.3% | 1692 | 68.8% | 8.4 |
| fast fall -> 20-day breakout | +7.5% | -34.0% | -29.3% | 1944 | 68.0% | 5.3 |
| fast fall -> a third back | +2.0% | -61.4% | -55.0% | 2810 | 80.5% | 12.6 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2006-05-09 | 2006-06-13 | -26.2% | 55.1% | 40.3% | 26 | 2006-12-04 |
| 2007-10-31 | 2008-11-20 | -66.4% | 65.9% | 41.1% | 14 | 2017-09-18 |
| 2018-01-26 | 2018-10-29 | -26.6% | 27.7% | -248.0% | 8 | not yet |

### Evaluation: 2019-01-02 to 2026-12-10

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +7.1% | -39.8% | -33.3% | 1148 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +2.7% | -35.0% | -28.4% | 1309 | 69.9% | 8.9 |
| below 200-day -> above 200-day | +4.6% | -23.6% | -19.4% | 1160 | 66.4% | 8.2 |
| below 200-day -> above 50-day | +4.2% | -42.5% | -35.0% | 1309 | 75.3% | 8.4 |
| below 200-day -> 20-day breakout | +4.1% | -34.9% | -28.9% | 1296 | 71.0% | 6.2 |
| below 200-day -> a third back | +4.5% | -44.6% | -36.5% | 1309 | 83.0% | 10.6 |
| storm -> above 200-day | +5.4% | -26.9% | -21.6% | 1111 | 84.3% | 2.4 |
| storm -> above 50-day | +6.1% | -40.2% | -33.7% | 1224 | 92.3% | 3.1 |
| storm -> 20-day breakout | +5.5% | -36.6% | -29.6% | 1178 | 91.3% | 2.4 |
| storm -> a third back | +6.8% | -28.1% | -21.6% | 1145 | 87.3% | 2.3 |
| fast fall -> above 200-day | +4.0% | -22.6% | -19.6% | 911 | 68.6% | 9.2 |
| fast fall -> 20-day breakout | +4.5% | -30.0% | -21.0% | 1257 | 67.9% | 6.9 |
| fast fall -> a third back | +5.5% | -35.4% | -25.4% | 1240 | 79.7% | 12.1 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2020-01-13 | 2020-03-23 | -33.9% | 64.9% | 49.5% | 27 | 2020-10-12 |
| 2021-02-17 | 2022-10-24 | -39.8% | 21.7% | 34.9% | 12 | 2025-09-15 |
| 2026-06-22 | 2026-11-20 | -24.4% | 19.1% | 0.0% | not yet | not yet |

## Long Treasuries (VUSTX)

### Development: 1987-08-24 to 2018-12-31

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +7.7% | -18.4% | -15.4% | 624 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +4.7% | -22.1% | -17.3% | 986 | 73.4% | 10.7 |
| below 200-day -> above 200-day | +5.2% | -29.5% | -24.9% | 986 | 72.6% | 8.0 |
| below 200-day -> above 50-day | +6.3% | -21.6% | -17.7% | 978 | 81.8% | 7.7 |
| below 200-day -> 20-day breakout | +6.1% | -19.3% | -16.9% | 660 | 77.6% | 4.5 |
| below 200-day -> a third back | +5.6% | -23.7% | -21.2% | 986 | 78.8% | 7.0 |
| storm -> above 200-day | +6.1% | -21.5% | -21.2% | 682 | 90.8% | 2.7 |
| storm -> above 50-day | +6.7% | -18.4% | -15.4% | 624 | 94.1% | 2.6 |
| storm -> 20-day breakout | +6.4% | -18.4% | -16.7% | 624 | 92.2% | 1.8 |
| storm -> a third back | +6.5% | -18.4% | -17.1% | 624 | 91.9% | 2.0 |
| fast fall -> above 200-day | +5.1% | -28.9% | -23.9% | 1505 | 73.7% | 11.9 |
| fast fall -> 20-day breakout | +5.2% | -18.3% | -15.0% | 986 | 68.1% | 6.3 |
| fast fall -> a third back | +4.8% | -20.7% | -16.4% | 825 | 76.1% | 10.7 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2008-12-18 | 2009-06-10 | -17.3% | 45.1% | 34.3% | 13 | 2010-08-16 |
| 2012-07-25 | 2013-08-21 | -18.4% | 30.7% | 53.7% | 23 | 2014-11-28 |
| 2016-07-08 | 2016-12-14 | -17.1% | 54.1% | -15.6% | 15 | not yet |

### Evaluation: 2019-01-02 to 2026-12-10

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | -1.4% | -46.2% | -34.6% | 1596 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | -1.0% | -34.9% | -18.9% | 1699 | 59.1% | 14.4 |
| below 200-day -> above 200-day | -2.0% | -42.6% | -20.2% | 1596 | 51.3% | 14.5 |
| below 200-day -> above 50-day | +1.0% | -27.0% | -16.0% | 1596 | 62.3% | 12.6 |
| below 200-day -> 20-day breakout | +2.7% | -17.6% | -15.8% | 839 | 57.7% | 6.8 |
| below 200-day -> a third back | -1.1% | -38.4% | -19.3% | 1596 | 67.6% | 14.9 |
| storm -> above 200-day | -0.7% | -38.1% | -25.9% | 1596 | 79.1% | 1.5 |
| storm -> above 50-day | +1.2% | -29.4% | -18.0% | 1596 | 87.9% | 2.5 |
| storm -> 20-day breakout | +1.0% | -29.5% | -21.6% | 1596 | 87.9% | 1.8 |
| storm -> a third back | -0.1% | -35.0% | -22.7% | 1596 | 84.2% | 2.0 |
| fast fall -> above 200-day | -1.7% | -38.8% | -15.5% | 1699 | 55.5% | 16.3 |
| fast fall -> 20-day breakout | -2.6% | -39.7% | -21.2% | 1699 | 51.4% | 8.9 |
| fast fall -> a third back | -2.5% | -40.6% | -18.9% | 1699 | 63.4% | 15.1 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2020-08-04 | 2023-10-19 | -46.2% | 62.5% | -54.0% | 15 | not yet |

## REITs (VGSIX)

### Development: 1997-08-25 to 2018-12-31

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +8.5% | -73.1% | -61.9% | 1411 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +7.9% | -46.3% | -32.7% | 990 | 71.4% | 8.9 |
| below 200-day -> above 200-day | +5.8% | -42.9% | -30.0% | 990 | 70.8% | 7.4 |
| below 200-day -> above 50-day | +7.3% | -54.3% | -48.9% | 990 | 79.4% | 8.2 |
| below 200-day -> 20-day breakout | +7.9% | -59.2% | -52.4% | 990 | 76.4% | 4.5 |
| below 200-day -> a third back | +7.0% | -69.5% | -49.8% | 1548 | 84.0% | 8.7 |
| storm -> above 200-day | +7.0% | -42.9% | -30.0% | 990 | 82.3% | 4.2 |
| storm -> above 50-day | +7.9% | -54.3% | -48.9% | 975 | 90.2% | 5.1 |
| storm -> 20-day breakout | +7.5% | -59.2% | -52.4% | 990 | 88.1% | 3.2 |
| storm -> a third back | +6.7% | -69.5% | -49.8% | 1498 | 92.3% | 5.0 |
| fast fall -> above 200-day | +4.3% | -40.4% | -28.7% | 952 | 72.0% | 12.2 |
| fast fall -> 20-day breakout | +8.5% | -38.7% | -24.6% | 990 | 68.6% | 5.9 |
| fast fall -> a third back | +6.1% | -69.3% | -53.3% | 1821 | 78.9% | 11.8 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 1997-10-06 | 1999-12-15 | -26.4% | 55.9% | 68.8% | 7 | 2000-12-19 |
| 2002-04-12 | 2002-10-09 | -17.7% | 35.3% | 57.9% | 27 | 2003-05-12 |
| 2004-04-01 | 2004-05-10 | -18.3% | 63.0% | 54.2% | 13 | 2004-08-30 |
| 2007-02-07 | 2009-03-06 | -73.1% | 65.5% | 60.5% | 21 | 2012-09-13 |
| 2013-05-21 | 2013-08-19 | -18.0% | 40.7% | 37.4% | 22 | 2014-06-05 |
| 2015-01-26 | 2015-09-04 | -17.4% | 4.3% | 48.7% | 19 | 2016-05-05 |

### Evaluation: 2019-01-02 to 2026-12-10

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +7.2% | -42.4% | -31.1% | 1123 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +2.0% | -26.6% | -21.4% | 1240 | 76.6% | 9.1 |
| below 200-day -> above 200-day | -0.1% | -32.0% | -27.4% | 1240 | 66.6% | 12.1 |
| below 200-day -> above 50-day | +1.5% | -30.9% | -27.2% | 1240 | 76.6% | 11.1 |
| below 200-day -> 20-day breakout | +1.8% | -29.2% | -28.3% | 1240 | 70.5% | 7.2 |
| below 200-day -> a third back | +1.1% | -39.8% | -33.3% | 1240 | 84.2% | 12.9 |
| storm -> above 200-day | +3.9% | -29.5% | -24.3% | 677 | 79.0% | 3.5 |
| storm -> above 50-day | +5.7% | -36.6% | -28.6% | 1240 | 89.7% | 3.8 |
| storm -> 20-day breakout | +3.4% | -36.6% | -28.6% | 1240 | 86.2% | 3.0 |
| storm -> a third back | +5.1% | -43.8% | -36.8% | 1240 | 92.8% | 3.8 |
| fast fall -> above 200-day | +1.7% | -32.5% | -27.7% | 1240 | 72.1% | 8.1 |
| fast fall -> 20-day breakout | +2.8% | -23.2% | -17.7% | 1240 | 73.5% | 5.9 |
| fast fall -> a third back | +3.3% | -31.9% | -25.8% | 1240 | 85.0% | 10.3 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2020-02-14 | 2020-03-23 | -42.4% | 58.4% | 26.1% | 34 | 2021-04-15 |
| 2021-12-31 | 2023-10-25 | -34.6% | 49.2% | 8.1% | 8 | 2026-06-26 |

## Gold

### Development: 2001-11-30 to 2018-12-31

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +9.4% | -44.4% | -29.1% | 1848 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +4.4% | -45.8% | -35.2% | 1848 | 69.0% | 11.5 |
| below 200-day -> above 200-day | +6.8% | -35.0% | -18.9% | 1848 | 68.8% | 7.5 |
| below 200-day -> above 50-day | +8.5% | -34.4% | -17.4% | 1848 | 78.3% | 6.7 |
| below 200-day -> 20-day breakout | +9.1% | -27.5% | -14.1% | 1848 | 76.0% | 4.1 |
| below 200-day -> a third back | +7.6% | -43.9% | -23.3% | 1848 | 77.7% | 6.4 |
| storm -> above 200-day | +8.0% | -41.6% | -19.0% | 1848 | 90.6% | 2.5 |
| storm -> above 50-day | +8.5% | -42.9% | -23.0% | 1848 | 94.0% | 2.5 |
| storm -> 20-day breakout | +8.6% | -42.8% | -23.1% | 1848 | 93.7% | 1.4 |
| storm -> a third back | +8.1% | -46.0% | -27.5% | 1848 | 93.4% | 2.1 |
| fast fall -> above 200-day | +5.2% | -42.1% | -25.8% | 1848 | 69.5% | 11.4 |
| fast fall -> 20-day breakout | +6.5% | -38.0% | -23.1% | 1848 | 64.8% | 6.4 |
| fast fall -> a third back | +5.0% | -47.3% | -32.6% | 1848 | 73.0% | 11.9 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2003-02-04 | 2003-04-07 | -15.2% | 62.3% | 22.2% | 17 | 2003-09-09 |
| 2006-05-11 | 2006-10-04 | -21.9% | -12.6% | 62.9% | 18 | 2007-09-19 |
| 2008-03-18 | 2008-11-13 | -29.7% | -27.8% | 42.6% | 8 | 2009-09-11 |
| 2011-08-22 | 2015-12-17 | -44.4% | 17.1% | 46.8% | 13 | not yet |

### Evaluation: 2019-01-02 to 2026-12-11

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +14.5% | -33.9% | -15.1% | 836 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +12.5% | -26.2% | -17.4% | 922 | 72.4% | 6.7 |
| below 200-day -> above 200-day | +11.3% | -30.5% | -19.8% | 1057 | 76.9% | 7.4 |
| below 200-day -> above 50-day | +11.8% | -32.6% | -18.7% | 1040 | 80.4% | 7.9 |
| below 200-day -> 20-day breakout | +12.7% | -26.8% | -15.0% | 1037 | 76.7% | 4.7 |
| below 200-day -> a third back | +10.6% | -34.2% | -19.8% | 1056 | 82.6% | 7.8 |
| storm -> above 200-day | +13.7% | -27.7% | -20.5% | 919 | 89.2% | 3.1 |
| storm -> above 50-day | +12.4% | -34.1% | -18.8% | 901 | 90.1% | 3.7 |
| storm -> 20-day breakout | +15.4% | -22.7% | -15.5% | 903 | 88.2% | 1.9 |
| storm -> a third back | +12.6% | -34.4% | -15.9% | 898 | 89.1% | 2.4 |
| fast fall -> above 200-day | +9.5% | -32.8% | -23.8% | 1058 | 78.0% | 12.5 |
| fast fall -> 20-day breakout | +11.0% | -23.0% | -16.7% | 921 | 70.1% | 5.7 |
| fast fall -> a third back | +9.7% | -31.6% | -17.7% | 928 | 78.7% | 9.4 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2020-08-06 | 2022-11-03 | -21.2% | 1.2% | 55.6% | 4 | 2023-12-01 |
| 2026-01-29 | 2026-11-20 | -33.9% | 54.5% | 0.0% | not yet | not yet |

## Oil

### Development: 2001-11-21 to 2018-12-31

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +5.2% | -82.0% | -65.4% | 2639 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +10.4% | -42.6% | -30.0% | 1744 | 74.0% | 8.8 |
| below 200-day -> above 200-day | +3.0% | -53.1% | -46.6% | 1928 | 64.1% | 9.5 |
| below 200-day -> above 50-day | +6.4% | -60.6% | -43.9% | 1928 | 75.3% | 8.8 |
| below 200-day -> 20-day breakout | +1.2% | -71.8% | -46.4% | 1928 | 71.0% | 6.5 |
| below 200-day -> a third back | +6.8% | -46.6% | -31.8% | 1928 | 67.7% | 8.6 |
| storm -> above 200-day | +6.2% | -58.0% | -40.6% | 1928 | 84.0% | 1.2 |
| storm -> above 50-day | +9.0% | -63.6% | -53.0% | 1928 | 92.8% | 2.7 |
| storm -> 20-day breakout | +8.8% | -61.8% | -48.2% | 1928 | 92.1% | 1.9 |
| storm -> a third back | +6.0% | -60.9% | -40.6% | 1928 | 80.5% | 1.5 |
| fast fall -> above 200-day | +4.9% | -50.3% | -43.4% | 2639 | 67.0% | 8.1 |
| fast fall -> 20-day breakout | +5.5% | -50.6% | -37.7% | 2238 | 70.0% | 6.3 |
| fast fall -> a third back | +6.4% | -49.2% | -30.9% | 2639 | 68.4% | 8.1 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2003-03-12 | 2003-04-29 | -33.3% | 31.0% | 41.1% | 16 | 2004-03-17 |
| 2006-07-14 | 2007-01-18 | -34.5% | 42.3% | 39.5% | 12 | 2007-07-31 |
| 2008-07-03 | 2016-02-11 | -82.0% | 88.0% | 107.2% | 10 | not yet |

### Evaluation: 2019-01-02 to 2026-12-11

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +6.6% | -84.9% | -84.8% | 1198 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +2.3% | -66.5% | -46.2% | 1198 | 61.3% | 13.0 |
| below 200-day -> above 200-day | -2.4% | -52.4% | -36.5% | 1198 | 45.9% | 11.7 |
| below 200-day -> above 50-day | +1.6% | -67.2% | -53.4% | 1198 | 65.6% | 12.7 |
| below 200-day -> 20-day breakout | +2.9% | -65.8% | -54.4% | 1198 | 60.1% | 7.9 |
| below 200-day -> a third back | -1.4% | -69.8% | -46.1% | 1198 | 72.8% | 14.0 |
| storm -> above 200-day | -0.2% | -57.2% | -51.7% | 1022 | 76.3% | 2.0 |
| storm -> above 50-day | +4.4% | -56.4% | -48.6% | 1198 | 92.7% | 1.8 |
| storm -> 20-day breakout | +3.8% | -59.2% | -48.2% | 1198 | 90.9% | 2.0 |
| storm -> a third back | +2.0% | -58.0% | -48.6% | 1198 | 83.9% | 1.8 |
| fast fall -> above 200-day | -1.6% | -54.7% | -36.6% | 1198 | 49.8% | 8.9 |
| fast fall -> 20-day breakout | +5.4% | -65.1% | -39.1% | 1198 | 55.0% | 7.4 |
| fast fall -> a third back | +0.8% | -69.1% | -44.7% | 1198 | 72.2% | 15.0 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2019-04-23 | 2020-04-21 | -84.9% | 74.7% | 51.2% | 16 | 2021-05-27 |
| 2022-03-08 | 2025-12-16 | -55.3% | -29.9% | -13.6% | 17 | not yet |

## Copper

### Development: 2001-11-29 to 2018-12-31

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +7.9% | -69.4% | -62.9% | 1979 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +6.0% | -64.2% | -29.0% | 1979 | 68.0% | 11.8 |
| below 200-day -> above 200-day | +8.5% | -57.2% | -29.9% | 1979 | 59.6% | 7.1 |
| below 200-day -> above 50-day | +13.6% | -49.1% | -25.3% | 1979 | 74.2% | 7.5 |
| below 200-day -> 20-day breakout | +12.4% | -45.1% | -21.7% | 1979 | 70.9% | 4.7 |
| below 200-day -> a third back | +12.4% | -39.4% | -22.8% | 1979 | 72.8% | 6.8 |
| storm -> above 200-day | +4.6% | -67.9% | -41.9% | 3172 | 86.6% | 1.7 |
| storm -> above 50-day | +9.2% | -59.3% | -36.9% | 1979 | 94.4% | 2.6 |
| storm -> 20-day breakout | +8.5% | -56.7% | -36.9% | 1979 | 93.3% | 1.6 |
| storm -> a third back | +5.7% | -55.2% | -44.1% | 1979 | 83.9% | 1.4 |
| fast fall -> above 200-day | +5.8% | -60.4% | -28.1% | 1979 | 61.8% | 8.0 |
| fast fall -> 20-day breakout | +4.7% | -57.3% | -26.3% | 1979 | 62.6% | 6.7 |
| fast fall -> a third back | +4.5% | -65.7% | -33.4% | 1979 | 70.4% | 12.1 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2006-05-23 | 2007-02-05 | -41.0% | 12.0% | 35.6% | 13 | 2008-07-02 |
| 2008-07-02 | 2008-12-24 | -69.4% | 83.6% | 72.1% | 8 | 2010-12-08 |
| 2011-02-14 | 2016-01-15 | -58.0% | 6.8% | 20.3% | 8 | not yet |

### Evaluation: 2019-01-02 to 2026-12-11

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +9.9% | -34.9% | -28.7% | 551 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +6.0% | -43.7% | -30.5% | 1407 | 67.0% | 11.0 |
| below 200-day -> above 200-day | +1.5% | -47.4% | -27.3% | 1407 | 62.7% | 9.4 |
| below 200-day -> above 50-day | +5.7% | -38.4% | -27.2% | 1407 | 74.2% | 8.7 |
| below 200-day -> 20-day breakout | +4.8% | -41.1% | -27.9% | 1407 | 70.7% | 6.9 |
| below 200-day -> a third back | +5.3% | -38.3% | -27.5% | 1407 | 77.3% | 8.9 |
| storm -> above 200-day | +1.6% | -40.0% | -30.2% | 1407 | 85.4% | 4.0 |
| storm -> above 50-day | +3.9% | -39.6% | -34.1% | 1272 | 89.3% | 3.3 |
| storm -> 20-day breakout | +3.2% | -39.4% | -31.6% | 1407 | 89.8% | 3.0 |
| storm -> a third back | +3.2% | -35.7% | -30.6% | 1407 | 89.4% | 3.0 |
| fast fall -> above 200-day | +4.8% | -39.4% | -24.9% | 1407 | 65.5% | 12.0 |
| fast fall -> 20-day breakout | +6.2% | -43.8% | -35.0% | 1407 | 64.2% | 6.9 |
| fast fall -> a third back | +6.3% | -43.1% | -28.8% | 1407 | 74.2% | 13.0 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2019-04-17 | 2020-03-23 | -28.8% | 102.0% | 66.6% | 32 | 2020-08-19 |
| 2022-03-04 | 2022-07-14 | -34.9% | 49.5% | 22.6% | 27 | 2024-05-14 |
| 2024-05-21 | 2024-08-07 | -23.1% | 54.4% | 84.3% | 28 | 2025-03-25 |

## Bitcoin

### Development: 2015-07-25 to 2018-12-31

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +110.8% | -83.4% | -83.3% | 380 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +100.9% | -69.0% | -69.0% | 380 | 70.1% | 10.2 |
| below 200-day -> above 200-day | +153.7% | -64.3% | -59.7% | 380 | 72.1% | 3.8 |
| below 200-day -> above 50-day | +108.2% | -80.2% | -80.2% | 380 | 85.0% | 3.8 |
| below 200-day -> 20-day breakout | +111.6% | -78.4% | -78.4% | 380 | 88.3% | 3.8 |
| below 200-day -> a third back | +107.5% | -80.1% | -80.1% | 380 | 87.7% | 3.8 |
| storm -> above 200-day | +161.5% | -64.3% | -59.7% | 380 | 76.4% | 2.0 |
| storm -> above 50-day | +97.3% | -86.8% | -86.7% | 380 | 95.0% | 1.2 |
| storm -> 20-day breakout | +97.7% | -86.7% | -86.6% | 380 | 96.0% | 1.2 |
| storm -> a third back | +97.7% | -86.7% | -86.6% | 380 | 96.0% | 1.2 |
| fast fall -> above 200-day | +141.2% | -66.6% | -66.5% | 380 | 71.2% | 10.8 |
| fast fall -> 20-day breakout | +90.5% | -66.3% | -66.3% | 380 | 68.8% | 8.4 |
| fast fall -> a third back | +112.3% | -69.5% | -69.2% | 380 | 74.9% | 10.8 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2017-12-16 | 2018-12-15 | -83.4% | 37.2% | 0.0% | not yet | not yet |

### Evaluation: 2019-01-01 to 2026-12-11

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +37.0% | -76.6% | -76.3% | 846 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +47.0% | -69.3% | -69.0% | 841 | 71.6% | 8.7 |
| below 200-day -> above 200-day | +31.8% | -55.7% | -53.9% | 1048 | 57.5% | 7.9 |
| below 200-day -> above 50-day | +39.2% | -73.8% | -70.6% | 1055 | 73.5% | 7.9 |
| below 200-day -> 20-day breakout | +33.0% | -83.9% | -77.3% | 2068 | 74.7% | 6.7 |
| below 200-day -> a third back | +33.6% | -66.9% | -61.2% | 1341 | 69.1% | 7.7 |
| storm -> above 200-day | +18.6% | -80.1% | -76.3% | 1306 | 85.8% | 1.4 |
| storm -> above 50-day | +28.5% | -76.6% | -76.3% | 846 | 94.2% | 1.6 |
| storm -> 20-day breakout | +27.3% | -80.5% | -76.3% | 1307 | 95.1% | 1.6 |
| storm -> a third back | +23.8% | -78.2% | -76.3% | 1064 | 88.4% | 1.9 |
| fast fall -> above 200-day | +41.0% | -50.9% | -47.1% | 730 | 60.5% | 5.2 |
| fast fall -> 20-day breakout | +38.9% | -78.0% | -71.9% | 2068 | 72.1% | 7.2 |
| fast fall -> a third back | +44.8% | -51.9% | -48.0% | 1049 | 63.5% | 4.7 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2019-06-26 | 2020-03-12 | -61.8% | 61.7% | 63.3% | 36 | 2020-10-24 |
| 2021-11-08 | 2022-11-21 | -76.6% | 22.1% | 92.3% | 45 | 2024-03-04 |
| 2025-10-06 | 2026-12-05 | -65.5% | 76.0% | 0.0% | not yet | not yet |

## Ether

### Evaluation: 2019-01-01 to 2026-12-11

| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |
| --- | --- | --- | --- | --- | --- | --- |
| Hold | +34.2% | -79.4% | -76.8% | 1382 | 100.0% | 0.0 |
| fast fall -> above 50-day **(chosen)** | +41.8% | -74.7% | -71.6% | 2040 | 67.4% | 10.5 |
| below 200-day -> above 200-day | +39.1% | -73.9% | -62.8% | 1019 | 54.7% | 5.9 |
| below 200-day -> above 50-day | +43.6% | -75.8% | -63.5% | 792 | 75.6% | 7.2 |
| below 200-day -> 20-day breakout | +52.9% | -70.6% | -52.4% | 1006 | 75.8% | 5.7 |
| below 200-day -> a third back | +42.9% | -70.5% | -61.0% | 1026 | 65.7% | 4.7 |
| storm -> above 200-day | +14.7% | -86.7% | -76.3% | 2040 | 81.1% | 2.3 |
| storm -> above 50-day | +24.0% | -80.6% | -80.2% | 1859 | 93.6% | 2.0 |
| storm -> 20-day breakout | +24.7% | -82.0% | -80.2% | 2040 | 94.1% | 2.0 |
| storm -> a third back | +5.6% | -93.0% | -76.3% | 2040 | 68.6% | 1.8 |
| fast fall -> above 200-day | +23.3% | -76.8% | -68.6% | 2040 | 56.4% | 8.7 |
| fast fall -> 20-day breakout | +49.4% | -66.0% | -65.0% | 1029 | 66.8% | 8.2 |
| fast fall -> a third back | +31.5% | -78.7% | -73.7% | 2040 | 62.6% | 7.4 |

Crashes, with the chosen playbook (fast fall -> above 50-day):

| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |
| --- | --- | --- | --- | --- | --- | --- |
| 2025-08-22 | 2026-12-05 | -72.5% | 64.3% | 0.0% | not yet | not yet |

## Where to shelter

While the chosen playbook (fast fall -> above 50-day) was out of an asset, the average yearly rate earned by each shelter over those days (whole history; crypto cash earns nothing).

| Asset | Days out | Cash (T-bill) | Gold | Long Treasuries |
| --- | --- | --- | --- | --- |
| US stocks (S&P 500 TR) | 1700 | +2.8% | +11.4% | +9.7% |
| Nasdaq | 2538 | +3.4% | +5.8% | +10.2% |
| Japan (Nikkei) | 4100 | +4.0% | +13.8% | +13.5% |
| UK (FTSE 100) | 2659 | +3.2% | +3.9% | +12.6% |
| Germany (DAX) | 2337 | +2.7% | +5.9% | +8.5% |
| Hong Kong (Hang Seng) | 3227 | +2.7% | +3.9% | +9.8% |
| Emerging markets (EEM) | 1624 | +1.5% | +7.2% | +4.6% |
| Long Treasuries (VUSTX) | 2921 | +2.8% | +5.3% | - |
| REITs (VGSIX) | 2004 | +2.5% | +2.8% | +2.0% |
| Gold | 1880 | +1.3% | - | +5.2% |
| Oil | 1891 | +2.0% | +23.3% | +12.3% |
| Copper | 2035 | +1.6% | +16.3% | +6.7% |
| Bitcoin | 1200 | +0.0% | +7.7% | +1.8% |
| Ether | 945 | +0.0% | +12.5% | -5.8% |

## Single shares (breadth check)

30 large US shares that exist today (so the list is flattered), the chosen playbook (fast fall -> above 50-day) against holding.

| Window | Shares | Better score | Smaller worst fall | Median growth a year (hold / playbook) |
| --- | --- | --- | --- | --- |
| Development | 30 | 7 | 19 | +12.6% / +7.6% |
| Evaluation | 30 | 9 | 22 | +13.2% / +8.4% |
