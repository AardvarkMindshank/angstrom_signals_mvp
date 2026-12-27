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

## Added by the architecture review (25 Dec), all built
- Reading Yahoo's session details made yfinance send a second request on every daily and weekly load. Only the fields used are read.
- A funnel check loaded every history twice (its cache held 24, a chunk is 40). The prefetch now hands them over.
- Weekly share stages read the saved file too (they asked Yahoo for about 500 whole histories at once).
- The retry that broke certification on 24 Dec is back: one try for pages, four in batch jobs, three in scheduled scans.
- Yahoo's 13:00 close on an early day would have cut every earlier day's afternoon. New York's usual close is always 16:00 and one calendar
  (market_hours.close_of, week_close) shortens the early days.
- Same coin: one function (binance_data.checked_pair, same_coin) for charts, 5-minute candles, stored prices and Set history. A refusal is
  not an answer: asked again in 10 minutes. Only a price that plainly differs, or a guessed ticker that can't be confirmed, is refused.
- An hour of futures data is "seen" when its answer came. R12 (driver history) included.
- Not cleared: the rows already in liquidation_history (two days of them; nobody reads the table).
- Code review (25 Dec), all built: the Coinalyze key in a header; the nightly coin list keeps each coin's price-matched source even when it leaves the
  coin off; one CoinGecko request a pass; ten years of saved share prices (weekly readings need up to 500 candles); a waiting allowance per job; foreign
  shares' own hours; a benchmark that fails to load is "Not evaluated", not Unknown.
- Dividends (part 5) are a separate change, not certified, after 27 Dec. Trader and quant reviewers: go, prices as traded.

## Proof
Same-coin check run over every listed coin before switching: which would lose their fallback and why. Certification: one run, by
certify.yml on work/certify, after all reviews.

## Dividends: the switch to prices as traded (Angus: yes, 25 Dec 2026)
- **Count first** (.github/scripts/dividend_count.py, run 51730008412, 25 Dec, New York's 24 Dec close; an operational check on readings,
  no returns): 105 shares. Old readings rebuilt match the saved ones 16 of 16; shares with no dividend changed 0 of 24; new readings match
  the chart 105 of 105; no Trend moved two bands; Trend labels changed on 11 (10.5%: go, with the note). The first run showed no change at all,
  which could not be true, and led to W22.
- **Release:** Sunday 27 Dec about 05:00 UTC, New York shut. By 05:45 /health must show the released commit and one worker pass on it must
  have finished; otherwise move price_basis.SINCE later. After any rollback set a new SINCE.
- **After 06:00 UTC:** admin-watch's SHARE PRICE BASIS says ok and its two counts fall; look at one high payer and one ordinary share.
- **Step 5** (price_join) counts its three clean New York sessions from 28 Dec, so it takes over on 31 Dec at the earliest.
- Not decided here: Tides' two ratios (HYG/IEF, SPY/TLT), where counting dividends may be the better basis.
