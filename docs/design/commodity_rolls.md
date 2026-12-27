# Commodity prices without contract jumps (27 Dec 2026)

Angus, 27 Dec: yes, build it. Supersedes section 1 of docs/research/brief_tides_sea_commodities_2026-12-12.md (same aim; the method changes because of
what was measured tonight). For the architecture, trader and quant reviewers before any code.

## Measured tonight (work branch probe; contract names, dates and percentages only)
1. Yahoo's daily history of a continuous future (SI=F) holds each contract to its last trading day, then switches. The dates follow the
   exchanges' calendars exactly in every case seen: grains the first session from the 15th; sugar, gasoline and Brent the first session of the
   month; coffee, cotton, crude and natural gas the session after their last trading day; silver, copper, platinum and palladium every month
   (Yahoo includes the thin in-between months); gold Feb, Apr, Jun, Aug, Dec around the month's end.
2. **Yahoo's newest daily row, its quote and its hourly bars follow another contract** (roughly the busiest one). On 24 Dec, 9 of 16 commodities had their
   newest daily row on a different contract from the row before (natural gas: -9.3% left over; coffee -3.3%). Yahoo rewrites that row
   the next day. So today's change is false for days or weeks before every switch. Brent's hourly bars swap back and forth.
3. Yahoo keeps no expired contract, but contracts still trading have 1 to 5 years of daily closes. Against our front series, on
   ordinary days the leftover noise is 0.01-0.3% for metals, 0.3-0.8% for grains, sugar, cotton, 0.5-0.9% coffee, 1.2% cocoa. For energy the funds do better:
   USO 0.4-0.8%, BNO 0.35-0.8%, UGA 0.4-0.8%, UNG 0.9-1.4% (2022-2026).

## As built (28 Dec 2026, after the architecture, trader and quant reviews)
- **One saved history per commodity**, finished and on the scale of the contract used now, in price_store's private file `daily/commodity` (11 years). Its list also holds each
  contract used and from when, the likely error of each old switch, and `clean_from`. Its adj_close column is the price as it traded that day (portfolio values use it).
- **Each weekday night**, in futures-recorder.yml after the recorder: the contract's finished sessions are added and its last five re-read as settled. A later contract that was busier
  on each of three sessions, or the last session allowed (leave_by), changes the contract: history x new close / old close of the same settled session; the next session comes
  from the new one. Finished days are never worked out again, only scaled. Brent goes by date: Yahoo's copy of it is thin.
- **A reader** (stored prices, charts, funnels, Snapshot) takes the saved history and the same contract's newest bars: one request, as before. If either can't be read it raises.
- **Before 24 Dec 2026.** Metals: Yahoo's history creeps up by the cost of carry, 4-5% a year, a little every day, so each day's change is a real contract's (they go back 3 to 5 years).
  Oil, gas, crops: each contract is left when our own rule would leave it; until Yahoo's switch the day's change is that of a yardstick (the next contract itself where Yahoo has it, else
  the quieter of a fund and the nearest later contract, one per calendar year). Cocoa: one contract's own history from Apr 2025, because Yahoo's daily series is broken.
- **Error.** Each measured switch keeps its error (spread of runs of the same length on ordinary days). 12-month momentum, the 10-month average and breakouts are Unknown when the answer is
  within twice the error since then.
- **Alerts:** a level crossed only by a change of contract waits until the price has come back.
- **Not changed:** Tides, crash and cycle studies read Yahoo's raw history. Volume readings over time stay Unknown for commodities. Members' own levels are not moved.

## Results, 12 months to 23 Dec 2026 (percentages; probe on the work branch)
| | Yahoo's history | Joined | Beside it |
|---|---|---|---|
| Gold / silver / copper | -19.7 / -41.2 / -1.2 | -22.7 / -43.3 / -6.2 | contracts held: -22.8 / -43.3 / -6.1 |
| Platinum / palladium | -41.1 / -52.7 | -42.8 / -54.8 | contracts held: -42.8 / -54.6 |
| US oil / Brent / gasoline | +39.2 / +45.3 / +42.1 | +74.6 / +104.7 / +79.8 (error 4.8 / 4.1 / 3.4) | funds: +95.5 and +74.2 / +106.2 / +84.6 |
| Natural gas (3 years) | -19.6 (+35.7) | -17.1 (-49.8), error 4.3 (8.3) | fund: -19.8 (-48.7) |
| Wheat / corn / soybeans | +7.0 / -0.1 / +22.2 | -3.2 / -12.4 / +16.0 (error 1.5 / 1.2 / 2.5) | second yardstick: -3.9 / -12.3 / +15.4 |
| Coffee / sugar / cotton | -14.8 / +16.3 / +39.7 | +5.0 / +7.8 / +17.6 (error 7.8 / 0.8 / 2.9) | sugar, second yardstick: +7.9 |

Exception to the hold-out rule, for this correction only: prices after 30 Oct 2024 were read to join contracts. No signal, Set or return was judged on them.
