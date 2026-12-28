# "The breakout failed" as a reason to sell: rough check, 29 Dec 2026
**Question:** sell a crypto swing breakout when a finished daily candle closes more than 1 daily range back past the 55-day level it broke, or leave it to the safety exit (2 daily ranges from the average entry; a third at twice the risk, then exit to entry and trail)?
**Data:** Bitcoin (Bitstamp daily) and 18 other coins (closes only, estimated range), 2017 to 29 Oct 2024. Hold-out not used. By head-trader; re-run and passed by quant-reviewer.

| | Rule fired | Would have ended in profit | Net effect of the rule (R = planned loss) |
|---|---|---|---|
| Long, ladder | 156 | 42 | -104R (-23R without the 10 worst cases) |
| Long, at the market | 126 | 25 | -75R |
| Short, ladder | 216 | 44 | -9R |
| Short, at the market | 234 | 29 | -24R |

**May be said:** in past crypto ladder buys, selling on a failed breakout usually saved a little (114 of 156), but the few big recoveries it missed cost more overall. Most of that cost came from 2020 (-73R of -104R). A rough check on 19 surviving coins, not proof.
**Limits:** coins hand-picked, survivors, and moving together; closes-only data misses some safety exits (flatters "no rule"); the strongest-fifth filter and the swing-point exit weren't applied; shorts are a wash, so nothing is claimed for them.
**Recommendation (waiting for Angus):** a warning, not a sale. "Chart turned" and "Not working" also sell before the safety exit: give them the same check first.
