# Smart trailing stop study

Development before 2019-01-01; evaluation after (one look). Rules fixed before any result was seen (see trailing_stop.py).

## Which stop

Score: growth a year / worst fall, minus Hold's; median across the asset classes.

| Stop | Score vs Hold (dev) | Beat Hold (dev) | Score vs Hold (eval) | Beat Hold (eval) |
| --- | --- | --- | --- | --- |
| Plain 20%, bounce 5% **(chosen)** | -0.015 | 1 of 13 | -0.005 | 7 of 14 |
| Smart 3x, bounce 0.5x | -0.018 | 4 of 13 | +0.003 | 8 of 14 |
| Smart 3x, bounce 1x | -0.019 | 4 of 13 | +0.004 | 8 of 14 |
| Smart 2x, bounce 0.5x | -0.023 | 1 of 13 | -0.012 | 7 of 14 |
| Smart 1.5x, bounce 0.5x | -0.030 | 1 of 13 | +0.012 | 7 of 14 |
| Plain 10%, bounce 5% | -0.032 | 3 of 13 | -0.009 | 6 of 14 |
| Smart 2x, bounce 1x | -0.032 | 2 of 13 | -0.031 | 4 of 14 |
| Smart 1.5x, bounce 1x | -0.037 | 1 of 13 | +0.028 | 8 of 14 |

## Each asset class: Hold against the chosen stop (Plain 20%, bounce 5%)

| Asset | Window | Growth (hold / stop) | Worst fall (hold / stop) | Worst 12 months (hold / stop) | Invested | Trades a year | Bought back cheaper | Median saving | Median days out |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| US stocks (S&P 500 TR) | dev | +10.0% / +10.3% | -55.3% / -56.7% | -47.5% / -50.3% | 99.4% | 0.5 | 42.9% | -0.8% | 8 |
| US stocks (S&P 500 TR) | eval | +15.7% / +17.7% | -33.8% / -26.6% | -19.7% / -18.3% | 99.7% | 0.5 | 100.0% | +6.7% | 2 |
| Nasdaq | dev | +9.9% / +8.6% | -77.9% / -82.2% | -62.8% / -66.1% | 99.2% | 1.2 | 20.0% | -2.2% | 3 |
| Nasdaq | eval | +17.1% / +17.9% | -36.4% / -37.4% | -35.3% / -36.3% | 99.3% | 1.3 | 60.0% | +0.6% | 3 |
| Japan (Nikkei) | dev | +4.3% / +2.5% | -81.9% / -89.6% | -56.6% / -60.4% | 98.9% | 1.3 | 31.2% | -2.0% | 2 |
| Japan (Nikkei) | eval | +14.6% / +11.9% | -31.3% / -34.1% | -23.5% / -27.3% | 99.3% | 1.0 | 0.0% | -3.0% | 2 |
| UK (FTSE 100) | dev | +5.3% / +5.4% | -52.6% / -53.5% | -42.2% / -44.5% | 99.6% | 0.6 | 30.0% | -1.7% | 3 |
| UK (FTSE 100) | eval | +6.1% / +6.7% | -35.0% / -26.3% | -30.7% / -23.9% | 99.5% | 0.3 | 100.0% | +4.6% | 11 |
| Germany (DAX) | dev | +7.8% / +7.3% | -72.7% / -71.2% | -58.2% / -59.3% | 99.0% | 1.3 | 30.0% | -1.7% | 2 |
| Germany (DAX) | eval | +11.5% / +13.4% | -38.8% / -29.9% | -28.4% / -25.7% | 99.5% | 0.5 | 50.0% | +5.9% | 6 |
| Hong Kong (Hang Seng) | dev | +7.4% / +6.5% | -65.2% / -66.5% | -63.8% / -61.8% | 98.8% | 1.7 | 33.3% | -1.5% | 2 |
| Hong Kong (Hang Seng) | eval | -1.5% / -2.2% | -52.8% / -52.8% | -42.1% / -39.7% | 99.2% | 1.8 | 42.9% | -1.3% | 2 |
| Emerging markets (EEM) | dev | +8.8% / +7.3% | -66.4% / -67.4% | -63.6% / -64.9% | 98.8% | 1.8 | 35.7% | -1.9% | 3 |
| Emerging markets (EEM) | eval | +7.1% / +7.7% | -39.8% / -42.9% | -33.3% / -36.7% | 99.2% | 1.0 | 25.0% | -2.5% | 2 |
| Long Treasuries (VUSTX) | dev | +7.3% / +7.3% | -18.4% / -18.4% | -15.4% / -15.4% | 100.0% | 0.0 | - | - | nan |
| Long Treasuries (VUSTX) | eval | -1.4% / -2.5% | -46.2% / -50.2% | -34.6% / -37.2% | 99.5% | 1.0 | 0.0% | -2.0% | 2 |
| REITs (VGSIX) | dev | +9.4% / +10.1% | -73.1% / -67.5% | -61.9% / -52.2% | 99.0% | 0.9 | 50.0% | -0.6% | 4 |
| REITs (VGSIX) | eval | +7.2% / +10.6% | -42.4% / -34.1% | -31.1% / -26.3% | 99.4% | 1.0 | 100.0% | +0.6% | 2 |
| Gold | dev | +9.0% / +8.5% | -44.4% / -45.0% | -29.1% / -30.4% | 99.7% | 0.6 | 20.0% | -1.4% | 2 |
| Gold | eval | +14.5% / +13.0% | -33.9% / -35.3% | -15.1% / -20.2% | 99.3% | 0.8 | 0.0% | -2.7% | 2 |
| Oil | dev | +1.4% / -0.0% | -82.0% / -83.7% | -65.4% / -64.4% | 96.9% | 3.5 | 29.0% | -1.9% | 3 |
| Oil | eval | +6.7% / -0.5% | -84.9% / -79.0% | -84.8% / -78.2% | 96.4% | 4.5 | 27.8% | -2.8% | 2 |
| Copper | dev | +6.5% / +5.2% | -69.4% / -73.1% | -62.9% / -59.8% | 98.7% | 1.9 | 35.3% | -1.3% | 2 |
| Copper | eval | +9.8% / +8.6% | -34.9% / -35.4% | -28.7% / -29.3% | 99.4% | 1.5 | 16.7% | -1.0% | 2 |
| Bitcoin | dev | +73.3% / +50.8% | -83.4% / -79.4% | -83.3% / -79.3% | 92.4% | 12.1 | 36.0% | -1.5% | 2 |
| Bitcoin | eval | +36.9% / +37.0% | -76.6% / -79.4% | -76.3% / -79.2% | 96.4% | 7.3 | 41.4% | -1.6% | 2 |
| Ether | eval | +34.1% / +46.0% | -79.4% / -70.0% | -76.8% / -67.6% | 94.2% | 10.8 | 58.1% | +0.3% | 2 |

Crashes (falls of at least a normal year's swing, and 15%), chosen stop:

| Window | Crashes | Median share of the fall dodged | Median share of the climb back caught | Median days after the low, back in |
| --- | --- | --- | --- | --- |
| dev | 72 | 0.0% | 100.0% | 0 |
| eval | 32 | 1.6% | 100.0% | 0 |

## Today's S&P 500 shares (breadth check; 503 listed)

| Window | Stop | Shares | Better score than holding | Smaller worst fall | Median growth (hold / stop) | Bought back cheaper |
| --- | --- | --- | --- | --- | --- | --- |
| dev | Smart 1.5x, bounce 0.5x | 468 | 79 | 214 | +12.6% / +9.8% | 31.8% |
| dev | Smart 1.5x, bounce 1x | 468 | 101 | 236 | +12.6% / +9.7% | 28.2% |
| dev | Smart 2x, bounce 0.5x | 468 | 106 | 193 | +12.6% / +10.7% | 31.8% |
| dev | Smart 2x, bounce 1x | 468 | 91 | 186 | +12.6% / +10.4% | 28.3% |
| dev | Smart 3x, bounce 0.5x | 468 | 122 | 183 | +12.6% / +11.6% | 31.9% |
| dev | Smart 3x, bounce 1x | 468 | 112 | 167 | +12.6% / +11.4% | 26.7% |
| dev | Plain 10%, bounce 5% | 468 | 88 | 247 | +12.6% / +9.1% | 32.5% |
| dev | Plain 20%, bounce 5% **(chosen)** | 468 | 137 | 215 | +12.6% / +11.3% | 33.3% |
| eval | Smart 1.5x, bounce 0.5x | 498 | 260 | 308 | +12.4% / +12.5% | 35.0% |
| eval | Smart 1.5x, bounce 1x | 498 | 224 | 301 | +12.4% / +12.1% | 31.7% |
| eval | Smart 2x, bounce 0.5x | 498 | 281 | 320 | +12.4% / +13.0% | 35.3% |
| eval | Smart 2x, bounce 1x | 498 | 252 | 309 | +12.4% / +12.8% | 31.2% |
| eval | Smart 3x, bounce 0.5x | 498 | 276 | 273 | +12.4% / +12.9% | 37.5% |
| eval | Smart 3x, bounce 1x | 498 | 236 | 262 | +12.4% / +12.5% | 33.3% |
| eval | Plain 10%, bounce 5% | 498 | 186 | 295 | +12.4% / +10.5% | 33.3% |
| eval | Plain 20%, bounce 5% **(chosen)** | 498 | 293 | 295 | +12.4% / +13.2% | 36.4% |