# Business-cycle study

919 assets with at least 5 years of monthly prices (877 shares, 30 industry funds, 12 commodities). Development before 2013-01-01, evaluation after (one look). Today's index members only, so the list is flattered. Rules fixed before any result was seen (see business_cycle.py).

## A. Long price cycles (1 to 8 years)

Chance level from random walks: 0.80; each asset must also beat its own shuffled moves. Cyclic asset-months: 7684 of about 305652 (2.5%; chance alone gives about 5%).

| Group | Cyclic asset-months | Assets with any | Typical cycle (months) |
| --- | --- | --- | --- |
| S&P 400 | 2748 | 238 | 34 |
| S&P 500 | 4731 | 358 | 34 |
| commodity | 61 | 8 | 12 |
| fund | 144 | 24 | 36 |

| Window | Cyclic asset-months | Buy minus sell, points over the next quarter cycle | Projected move vs outcome (rank correlation) |
| --- | --- | --- | --- |
| Development | 4732 | -4.27 [-9.42, +0.76] | -0.06 [-0.14, +0.01] |
| Evaluation | 2820 | +2.06 [-2.89, +7.22] | +0.07 [-0.01, +0.15] |

## B. Which assets really are cyclical?

Cycle sensitivity = extra monthly return against the list for each 1-point change in CFNAIMA3. Assets with both windows: 721. Does it last? Rank correlation between the windows: +0.01 (0 = no link, 1 = the same order).

By sector (shares, average of both windows, percentage points per point of CFNAIMA3):

| Sector | Shares | Sensitivity, dev | Sensitivity, eval |
| --- | --- | --- | --- |
| Consumer Discretionary | 75 | +4.14 | -0.07 |
| Materials | 43 | +2.17 | +0.22 |
| Information Technology | 84 | +2.25 | +0.07 |
| Communication Services | 17 | +1.73 | +0.11 |
| Real Estate | 48 | +0.58 | +0.27 |
| Industrials | 132 | +0.33 | +0.21 |
| Financials | 113 | +0.42 | +0.00 |
| Consumer Staples | 36 | -2.26 | +0.29 |
| Health Care | 71 | -1.89 | -0.20 |
| Utilities | 40 | -4.12 | +0.40 |
| Energy | 23 | -3.48 | -1.39 |

Industry funds and commodities:

| Asset | Sensitivity, dev | Sensitivity, eval |
| --- | --- | --- |
| Steel (SLX) | +6.82 | +0.43 |
| Banks (KBE) | +7.41 | -0.44 |
| Metals & mining (XME) | +6.23 | +0.26 |
| Homebuilders (XHB) | +4.42 | +0.60 |
| Financials (XLF) | +3.69 | +0.08 |
| Home construction (ITB) | +3.11 | +0.60 |
| Building & construction (PKB) | +1.73 | +0.49 |
| Property (REITs) (VNQ) | +1.52 | +0.34 |
| Semiconductors (iShares) (SOXX) | +1.71 | +0.14 |
| Retail (XRT) | +1.41 | +0.31 |
| Basic materials (IYM) | +1.02 | +0.14 |
| Materials (XLB) | +0.59 | +0.10 |
| Consumer discretionary (XLY) | +0.50 | -0.03 |
| Semiconductors (SMH) | +0.14 | +0.24 |
| Oil (CL=F) | -0.98 | +1.20 |
| Transport (IYT) | -0.69 | +0.48 |
| Industrials (XLI) | -1.42 | +0.21 |
| Regional banks (KRE) | -0.84 | -0.51 |
| Technology (XLK) | -2.56 | +0.11 |
| Copper (HG=F) | -3.21 | +0.37 |
| Oil services (OIH) | -2.75 | -0.17 |
| Cattle (LE=F) | -3.37 | +0.39 |
| Silver (SI=F) | -5.90 | +2.75 |
| Health care (XLV) | -3.67 | -0.20 |
| Utilities (XLU) | -5.03 | +0.57 |
| Coffee (KC=F) | -6.15 | +1.67 |
| Natural resources (IGE) | -4.18 | -0.57 |
| Consumer staples (XLP) | -5.43 | +0.33 |
| Sugar (SB=F) | -5.32 | +0.06 |
| Cotton (CT=F) | -5.05 | -0.47 |
| Oil & gas producers (XOP) | -4.05 | -2.01 |
| Biotech (IBB) | -5.29 | -0.78 |
| Energy (XLE) | -5.16 | -1.14 |
| Wheat (ZW=F) | -6.65 | -0.26 |
| Corn (ZC=F) | -5.81 | -1.58 |
| Gold (GC=F) | -9.16 | +0.79 |
| Soybeans (ZS=F) | -9.33 | -0.56 |
| Gold miners (GDX) | -13.16 | +0.22 |
| Natural gas (NG=F) | -13.21 | -1.80 |

The 30 most cyclical (both windows averaged):

| Asset | Group | Sector | Dev | Eval |
| --- | --- | --- | --- | --- |
| JAZZ | S&P 400 | Health Care | +52.48 | -1.00 |
| CROX | S&P 400 | Consumer Discretionary | +33.61 | -0.92 |
| CELH | S&P 400 | Consumer Staples | +21.67 | +1.70 |
| CNO | S&P 400 | Financials | +22.80 | -0.32 |
| SIRI | S&P 400 | Communication Services | +21.52 | -0.61 |
| NXST | S&P 400 | Communication Services | +18.38 | +0.15 |
| SKYD | S&P 500 | Communication Services | +17.71 | +0.35 |
| LVS | S&P 500 | Consumer Discretionary | +18.67 | -1.17 |
| LAD | S&P 400 | Consumer Discretionary | +15.34 | +2.09 |
| LULU | S&P 500 | Consumer Discretionary | +16.52 | +0.46 |
| TNL | S&P 400 | Consumer Discretionary | +17.68 | -0.93 |
| BC | S&P 400 | Consumer Discretionary | +16.71 | -0.06 |
| WYNN | S&P 500 | Consumer Discretionary | +18.61 | -2.01 |
| FITB | S&P 500 | Financials | +17.04 | -0.54 |
| DAL | S&P 500 | Industrials | +15.63 | +0.49 |
| RCL | S&P 500 | Consumer Discretionary | +17.32 | -1.36 |
| URI | S&P 500 | Industrials | +15.98 | -0.62 |
| JBL | S&P 500 | Information Technology | +14.31 | +0.55 |
| BX | S&P 500 | Financials | +14.67 | -0.64 |
| PPC | S&P 400 | Consumer Staples | +15.88 | -2.05 |
| BYD | S&P 400 | Consumer Discretionary | +13.48 | +0.35 |
| ON | S&P 500 | Information Technology | +13.86 | -0.11 |
| ISRG | S&P 500 | Health Care | +12.55 | +1.12 |
| AAL | S&P 400 | Industrials | +13.27 | +0.16 |
| AVNT | S&P 400 | Materials | +14.42 | -1.17 |
| CAR | S&P 400 | Industrials | +11.61 | +1.62 |
| CBRE | S&P 500 | Real Estate | +13.59 | -0.53 |
| TEX | S&P 400 | Industrials | +12.17 | +0.83 |
| TTMI | S&P 400 | Information Technology | +12.88 | +0.10 |
| ASH | S&P 400 | Materials | +12.56 | +0.33 |

## C. Can the economy's phase time them?

Each month, the most cyclical fifth (by the last 10 years) minus the least cyclical fifth: average spread over the next 3 months, in percentage points, by the phase known at the time.

| Phase | Months (dev / eval) | Spread next 3 months, dev | Spread next 3 months, eval |
| --- | --- | --- | --- |
| recovery | 28 / 35 | +2.86 [+1.57, +4.30] | -0.09 [-1.63, +1.27] |
| expansion | 41 / 42 | +0.20 [-1.04, +1.19] | -1.45 [-3.05, -0.11] |
| slowdown | 19 / 29 | -0.33 [-2.61, +1.56] | -1.34 [-2.74, +0.05] |
| contraction | 68 / 59 | +1.52 [-1.05, +4.74] | -0.47 [-1.36, +0.44] |
| Yield curve steepening: yes | 70 / 79 | +1.28 [-0.71, +3.43] | -0.74 [-1.96, +0.37] |
| Yield curve steepening: no | 86 / 86 | +1.11 [-0.30, +2.61] | -0.84 [-1.80, +0.19] |
| Copper/gold above its 12-month average: yes | 51 / 58 | +0.58 [-0.75, +1.74] | -0.73 [-1.96, +0.52] |
| Copper/gold above its 12-month average: no | 76 / 83 | +1.53 [-0.18, +3.50] | -1.02 [-1.89, -0.18] |

Rule: cyclical basket in recovery and expansion, defensive basket otherwise; against holding both equally (monthly).

| Window | Growth a year (rule / both) | Worst fall (rule / both) |
| --- | --- | --- |
| Development | +10.1% / +9.4% | -52.0% / -56.7% |
| Evaluation | +13.9% / +12.7% | -29.5% / -29.9% |

## D. Today

Phase (CFNAIMA3 for Oct 2026: +0.01, 3-month change -0.01): **slowdown**.
