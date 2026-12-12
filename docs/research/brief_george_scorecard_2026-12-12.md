# Brief: George's scorecard (weekly review P1, 12 Dec 2026)

Angus and Drew agreed a public scorecard for George; the weekly review of 12 Dec put it first because every later
change to George needs outcomes. This records and scores; it changes nothing George does.

## What is scored

- **Source:** every published run, as saved at publish time in storage `george/history/<time>.json` (point in time:
  the idea, its levels and its time exist before any outcome). Replayed from the first saved run (10 Dec 2026).
- **An idea:** one opportunity that is ready (`almost` false). "Almost ready" ideas are scored separately and reported
  apart, never mixed in.
- **Repeats:** the same market, asset and direction published again while the first is still open (not filled, or
  filled and not resolved) is the same idea, counted once, from its first publish. After it resolves, a new publish is
  a new idea.
- **Fields kept:** publish time, market, asset, direction, setup (dip / trend / top), market state, Tide label, sea
  state, the entry ladder (price and share of each step), average entry, safety exit (`wrong_if`), target 1, reward to
  risk, how many context readings were with and against.

## How each idea is scored

- **Bars:** daily OHLC from the app's own price store, only bars that start after the publish time. Crypto days are
  UTC; stocks, commodities and forex use their session days.
- **Entry:** a ladder step fills when the bar trades through its price (long: low ≤ step; short: high ≥ step); a bar
  that opens beyond a step fills it at the open. The average entry is over the filled steps only.
- **Not filled:** no step filled within the entry window W (below). Reported with what the price did meanwhile.
- **After a fill:** the exit is checked from the bar after the first fill; on the fill bar itself only the safety exit
  is checked (the order within a bar is unknown, so the worse case is taken).
- **Outcomes:** target 1 first · safety exit first · neither after N days (valued at the close of day N). If the exit and
  the target fall in the same bar, the exit counts. A gap through the exit fills at the open.
- **Result in R:** (exit price - average entry) / (average entry - safety exit), signed by direction, after costs:
  eToro spread each way (stocks and funds 0.15%, forex majors 0.02%, commodities 0.05%, crypto 1%) and overnight fees
  per night held (long stocks and funds about 0.02% a night; crypto, forex and commodities by eToro's published rates).
  Also kept: the plain percentage result and the day-N return.
- **Baseline beside each idea:** the same asset, same direction, entered at the first bar's open and held the same
  number of days, after the same costs.

## Windows (to set before the first run)

| Setup | Entry window W | Holding limit N |
| --- | --- | --- |
| dip | 5 trading days | 15 trading days |
| trend | 5 trading days | 20 trading days |
| top | 5 trading days | 10 trading days |

## What is reported

- Per setup, market, market state and sea state: ideas, fill rate, outcome shares, average and median R, the R spread
  (worst and best), and the baseline's average beside it. A hit rate is never shown without the average win and loss.
- No conclusion before a minimum number of resolved ideas per group, set now: 30. Until then the page says "too few to
  judge".
- The scorecard is George's live record. Rule changes trialled against it follow the research rules (R3): their
  tests are fixed before the trial, and no rule is tuned on these results while it is being trialled.

## Build

- `george_score.py`: replay, score, write `george/scorecard.json` in storage (no new database table, no SQL).
- A daily workflow after the last market closes. No AI calls, no data cost.
- Checks: 10 ideas scored by hand against their price charts; a test that no bar before publish is ever read; qa-tester
  before it is called done. Showing it to members is a separate mock-up for Angus.

## Questions for the reviewers

1. Are the windows W and N right for each setup, and is one set for all markets right?
2. Are the cost figures right for eToro?
3. Is "same idea until it resolves" the right way to count repeats?
4. Anything that would let hindsight in?
