# Business-cycle study

926 assets with at least 5 years of monthly prices (877 shares, 30 industry funds, 12 commodities). Development before 2013-01-01, evaluation after (one look). Today's index members only, so the list is flattered. Rules fixed before any result was seen (see business_cycle.py).

## A. Long price cycles (1 to 8 years)

Chance level from fat-tailed random walks: 0.80. Cyclic asset-months: 9181 of 265747 scanned (3.5%; chance alone gives about 5%).

| Group | Cyclic asset-months | Assets with any | Typical cycle (months) |
| --- | --- | --- | --- |
| S&P 400 | 3226 | 253 | 29 |
| S&P 500 | 5665 | 373 | 34 |
| commodity | 87 | 9 | 16 |
| crypto | 1 | 1 | 12 |
| forex | 28 | 5 | 19 |
| fund | 174 | 26 | 34 |

| Window | Cyclic asset-months | Buy minus sell, points over the next quarter cycle | Projected move vs outcome (rank correlation) |
| --- | --- | --- | --- |
| Development | 5613 | -4.61 [-12.06, +3.28] | -0.07 [-0.18, +0.04] |
| Evaluation | 3398 | +1.76 [-4.00, +7.97] | +0.05 [-0.05, +0.15] |

## B. Which assets really are cyclical?

### Must-pass: known cyclicals above known defensives (each cyclical fund above both staples and utilities)

- FAIL (same month): cyclical funds median +0.33, staples/utilities XLP +0.08, XLU +0.32; each: SLX +0.60, SMH +0.23, SOXX +0.20, XHB +0.70, ITB +0.67, XLE -1.31, XLB +0.12, XME +0.42
- FAIL (prices 3 months ahead of the economy): cyclical funds median +0.33, staples/utilities XLP -0.09, XLU -0.79; each: SLX -0.04, SMH +0.31, SOXX +0.35, XHB -0.38, ITB -0.34, XLE +0.71, XLB +0.49, XME +0.74

- Does it last (same month)? Rank correlation of the development and evaluation sensitivities across 727 assets: +0.01 (0 = no link, 1 = same order).
- Does it last (prices 3 months ahead)? Rank correlation of the development and evaluation sensitivities across 727 assets: +0.07 (0 = no link, 1 = same order).

Sensitivity = extra monthly return against the list, in percentage points, per 1-point change in CFNAIMA3 (the economy's activity index). 'Lead' = the price move 3 months before the economic change.

By sector (shares):

| Sector | Shares | Same month, dev / eval | Lead 3 months, dev / eval |
| --- | --- | --- | --- |
| Energy | 38 | -3.46 / -2.30 | -0.67 / +1.39 |
| Communication Services | 26 | +1.77 / +0.32 | +0.44 / +0.96 |
| Health Care | 92 | -1.86 / -0.53 | -0.65 / +0.88 |
| Information Technology | 122 | +2.28 / -0.12 | +2.31 / +0.27 |
| Materials | 49 | +2.20 / +0.18 | +1.39 / +0.14 |
| Consumer Staples | 45 | -2.23 / +0.17 | -0.58 / +0.15 |
| Industrials | 162 | +0.36 / +0.24 | -0.03 / -0.25 |
| Consumer Discretionary | 102 | +4.17 / -0.22 | +3.30 / -0.43 |
| Financials | 140 | +0.46 / +0.14 | -0.76 / -0.60 |
| Real Estate | 58 | +0.61 / +0.30 | -1.28 / -0.62 |
| Utilities | 43 | -4.09 / +0.22 | -5.07 / -0.57 |

Industries (at least 4 shares), most and least cyclical by the lead measure:

| Industry | Shares | Lead 3 months, whole history |
| --- | --- | --- |
| IT Consulting & Other Services | 5 | +6.77 |
| Oil & Gas Exploration & Production | 17 | +2.57 |
| Systems Software | 11 | +2.27 |
| Biotechnology | 18 | +2.26 |
| Movies & Entertainment | 6 | +1.37 |
| Managed Health Care | 6 | +1.19 |
| Oil & Gas Storage & Transportation | 7 | +1.16 |
| Automotive Retail | 8 | +1.10 |
| Oil & Gas Refining & Marketing | 5 | +1.01 |
| Air Freight & Logistics | 5 | +0.93 |
| Health Care Services | 8 | +0.90 |
| Broadline Retail | 4 | +0.79 |
| Automotive Parts & Equipment | 6 | +0.76 |
| Communications Equipment | 8 | +0.68 |
| Electronic Equipment & Instruments | 8 | +0.68 |
| Oil & Gas Equipment & Services | 6 | -1.11 |
| Multi-Utilities | 14 | -1.12 |
| Health Care REITs | 7 | -1.13 |
| Property & Casualty Insurance | 15 | -1.14 |
| Application Software | 26 | -1.35 |
| Other Specialized REITs | 4 | -1.44 |
| Internet Services & Infrastructure | 4 | -1.74 |
| Passenger Airlines | 5 | -2.15 |
| Restaurants | 10 | -2.90 |
| Financial Exchanges & Data | 10 | -4.61 |

Industry funds and commodities:

| Asset | Same month, whole history | Lead 3 months, whole history |
| --- | --- | --- |
| Natural gas (NG=F) | -2.38 | +4.14 |
| Coffee (KC=F) | +1.22 | +3.14 |
| Copper (HG=F) | +0.17 | +2.07 |
| Gold (GC=F) | +0.24 | +2.03 |
| Oil & gas producers (XOP) | -2.07 | +1.90 |
| Soybeans (ZS=F) | -1.04 | +1.51 |
| Gold miners (GDX) | -0.14 | +1.48 |
| Sugar (SB=F) | -0.23 | +1.38 |
| Biotech (IBB) | -0.97 | +1.00 |
| Wheat (ZW=F) | -0.62 | +0.86 |
| Copper miners (COPX) | +0.39 | +0.74 |
| Metals & mining (XME) | +0.42 | +0.74 |
| Energy (XLE) | -1.31 | +0.71 |
| Cotton (CT=F) | -0.74 | +0.69 |
| Natural resources (IGE) | -0.72 | +0.62 |
| Basic materials (IYM) | +0.18 | +0.55 |
| Health care (XLV) | -0.35 | +0.54 |
| Materials (XLB) | +0.12 | +0.49 |
| Semiconductors (iShares) (SOXX) | +0.20 | +0.35 |
| Semiconductors (SMH) | +0.23 | +0.31 |
| AUD/USD (AUDUSD=X) | +0.15 | +0.27 |
| Consumer discretionary (XLY) | -0.01 | +0.24 |
| Retail (XRT) | +0.34 | +0.18 |
| AUD/JPY (AUDJPY=X) | +0.18 | +0.17 |
| Oil services (OIH) | -0.27 | +0.13 |
| Technology (XLK) | -0.00 | +0.11 |
| USD/CHF (USDCHF=X) | -0.65 | -0.02 |
| NZD/USD (NZDUSD=X) | +0.35 | -0.03 |
| Silver (SI=F) | +2.26 | -0.03 |
| Banks (KBE) | -0.22 | -0.04 |
| Steel (SLX) | +0.60 | -0.04 |
| Consumer staples (XLP) | +0.08 | -0.09 |
| Regional banks (KRE) | -0.52 | -0.13 |
| Financials (XLF) | +0.23 | -0.22 |
| USD/CAD (USDCAD=X) | -0.29 | -0.22 |
| USD/JPY (USDJPY=X) | -0.23 | -0.25 |
| Industrials (XLI) | +0.14 | -0.27 |
| Transport (IYT) | +0.44 | -0.31 |
| Transport (equal weight) (XTN) | +0.15 | -0.32 |
| Home construction (ITB) | +0.67 | -0.34 |
| Homebuilders (XHB) | +0.70 | -0.38 |
| Property (REITs) (VNQ) | +0.37 | -0.40 |
| Building & construction (PKB) | +0.53 | -0.63 |
| Aerospace & defence (XAR) | -0.12 | -0.78 |
| Utilities (XLU) | +0.32 | -0.79 |
| Bitcoin (BTC-USD) | +0.40 | -0.87 |
| Corn (ZC=F) | -1.84 | -0.91 |
| Cattle (LE=F) | +0.17 | -2.81 |
| Oil (CL=F) | +1.07 | -3.39 |

The 30 most cyclical with at least 15 years of prices (lead measure, whole history; research only, not for members):

| Asset | Group | Sector | Industry | Lead 3 months |
| --- | --- | --- | --- | --- |
| EQT | S&P 500 | Energy | Oil & Gas Exploration & Production | +7.46 |
| RRC | S&P 400 | Energy | Oil & Gas Exploration & Production | +6.67 |
| CNX | S&P 400 | Energy | Oil & Gas Exploration & Production | +5.06 |
| ARWR | S&P 400 | Health Care | Biotechnology | +4.18 |
| NG=F | commodity | Natural gas |  | +4.14 |
| PPC | S&P 400 | Consumer Staples | Packaged Foods & Meats | +3.45 |
| GME | S&P 400 | Consumer Discretionary | Computer & Electronics Retail | +3.35 |
| KC=F | commodity | Coffee |  | +3.14 |
| EXEL | S&P 400 | Health Care | Biotechnology | +2.93 |
| INCY | S&P 500 | Health Care | Biotechnology | +2.61 |
| CDE | S&P 400 | Materials | Gold | +2.42 |
| FFIV | S&P 500 | Information Technology | Communications Equipment | +2.12 |
| WMB | S&P 500 | Energy | Oil & Gas Storage & Transportation | +2.11 |
| HG=F | commodity | Copper |  | +2.07 |
| GC=F | commodity | Gold |  | +2.03 |
| DD | S&P 500 | Industrials | Industrial Conglomerates | +2.02 |
| OVV | S&P 400 | Energy | Oil & Gas Exploration & Production | +1.99 |
| XOP | fund | Oil & gas producers |  | +1.90 |
| TKO | S&P 500 | Communication Services | Movies & Entertainment | +1.89 |
| MOH | S&P 400 | Health Care | Managed Health Care | +1.81 |
| LOPE | S&P 400 | Consumer Discretionary | Education Services | +1.73 |
| MRVL | S&P 500 | Information Technology | Semiconductors | +1.72 |
| CMI | S&P 500 | Industrials | Construction Machinery & Heavy Transportation Equipment | +1.72 |
| HUM | S&P 500 | Health Care | Managed Health Care | +1.70 |
| BIO | S&P 400 | Health Care | Life Sciences Tools & Services | +1.66 |
| AN | S&P 400 | Consumer Discretionary | Automotive Retail | +1.66 |
| VLO | S&P 500 | Energy | Oil & Gas Refining & Marketing | +1.64 |
| CGNX | S&P 400 | Information Technology | Electronic Equipment & Instruments | +1.64 |
| ELV | S&P 500 | Health Care | Managed Health Care | +1.64 |
| RGLD | S&P 400 | Materials | Gold | +1.64 |

## C. Can the economy's phase time cyclical industries?

### Must-pass: cyclical industries above defensive ones (Fama-French 49, prices 3 months ahead of the economy)

- PASS: cyclical Steel +0.22, Mines -0.14, Chips +0.01, Autos +0.00, BldMt +0.03, Mach +0.06; defensive Util -0.95, Food -0.02, Smoke -0.14, Beer -0.04, Drugs +0.50

Industries ranked (whole history, lead measure): most cyclical Gold, Fun, Rtail, Rubbr, Oil, LabEq, Coal, Drugs, Meals, Hlth; least cyclical Aero, Util, FabPr, Trans, Other, Agric, Cnstr, Soda, Ships, PerSv.

Phase from CFNAIMA3 one month late, with a dead band (must pass +/-0.2 to change side) and two months running before a switch. With two months late the phase agrees 80% of the time. 146 separate phase spells since 1967. CFNAI is the revised series (a little kinder than what was known at the time).

Each month: the most cyclical fifth of industries (last 10 years, published data only) minus the least cyclical fifth. Average spread over the next 3 months, percentage points, by the phase known then. Development Jun 1972 to Dec 2005, evaluation 2006 on.

| Phase | Months (dev / eval) | Spread next 3 months, dev | Spread next 3 months, eval |
| --- | --- | --- | --- |
| recovery | 55 / 78 | +0.71 [-1.44, +2.80] | +0.39 [-1.42, +2.09] |
| expansion | 114 / 29 | +1.19 [-0.04, +2.39] | +1.91 [-0.07, +3.82] |
| slowdown | 149 / 63 | +0.45 [-0.64, +1.66] | -0.43 [-2.41, +1.33] |
| contraction | 85 / 77 | +1.80 [-0.05, +3.88] | +0.41 [-1.63, +2.41] |
| Yield curve steepening: yes | 133 / 117 | +1.03 [+0.02, +2.08] | +0.82 [-0.67, +2.22] |
| Yield curve steepening: no | 155 / 130 | +0.86 [-0.19, +2.00] | -0.04 [-1.46, +1.44] |
| Copper/gold above its 12-month average: yes | 26 / 81 | +1.21 [-1.32, +4.11] | +1.76 [+0.10, +3.24] |
| Copper/gold above its 12-month average: no | 30 / 129 | +0.49 [-1.92, +3.02] | -0.41 [-1.75, +0.83] |

Rule: hold the cyclical industries in recovery and expansion, the defensive ones otherwise; against simply holding the whole US market. Costs: 0.1% each way on industries that change, 0.2% per switch.

| Window | Growth a year (rule / market) | Worst fall (rule / market) | Switches |
| --- | --- | --- | --- |
| Development | +10.7% / +11.3% | -49.9% / -46.5% | 66 |
| Evaluation | +10.0% / +11.0% | -50.4% / -50.3% | 50 |

## D. Today

CFNAIMA3 for Oct 2026: -0.05 (growth near its normal pace; 0 = normal growth, below -0.7 = recession risk), 3-month change -0.07. The study's confirmed phase (with its dead band and two-month rule, built from the month before): contraction. Data to Nov 2026.
