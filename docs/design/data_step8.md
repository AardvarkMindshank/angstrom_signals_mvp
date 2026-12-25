# Data review step 8, the last: the certified files, one certification run

25 Dec 2026. For the architecture reviewer (all of it) and the trader and quant reviewers (part 5). Only part 1 is written.

1. **Early closes and holiday weeks (W8).** `chart_data.candle_end` gives New York's real close. Written, with a whole-path test.
2. **Same coin (R6, W9).** The live crypto path falls back to Yahoo with no check that it is the same coin, and a coin missing from
   the list can take its symbol from a label. Use the stored path's check (price against CoinGecko's) in `chart_data`; when it
   can't be confirmed, no candles, with a plain reason, never another coin's.
3. **`liquidation_history`.** Nobody reads it: stop writing it (`liquidation_levels.py`). The table stays.
4. **Coinalyze.** At the rate limit wait and ask again within the job's time, instead of giving up.
5. **Dividends (R5): a decision.** Stored share prices (`asset_market`: tables, alerts, Snapshot) are dividend-adjusted. Charts, funnels
   and scans use prices as traded (splits applied). So a table and a chart can read the same share differently. Proposal: readings
   and levels everywhere use prices as traded; research returns keep dividends. Questions: which is right for the signals, how
   many of the 104 stored shares change Trend, Stretch or Flow today, and by how much at worst (high-yield shares, long averages)?

## Proposed to drop from the review's step 8
- **Charts reading the saved file.** A chart needs today's moving candle, so it asks Yahoo anyway. It would save almost nothing, and
  a second source inside one chart is a new way for two bars not to match.
- **The futures and currencies file.** Its readers would be funnels over 16 assets each, which Yahoo answers without trouble. With charts
  staying live, nothing else reads it.

## Proof
Same-coin check run over every listed coin before switching: which would lose their fallback and why. Certification: one run, by
certify.yml on work/certify, after all reviews.
