# Saved prices: one daily price history for every asset the app checks (DRAFT for review)

24 Dec 2026. Fixes register R2, R5, R6, R7, R10. Status: draft; nothing built.

## The problem
Daily prices reach the app by two code paths. `asset_market` (Supabase) holds daily bars for watched assets only (about
68 refreshed every 5 minutes). Funnels, scans and charts download candles live through `chart_data.load_candles`; for
495 shares Yahoo throttles the burst and most answers are lost. The two paths also differ: stored share prices are
dividend-adjusted, live ones are not; the stored crypto path checks that a Yahoo coin is the same coin, the live one doesn't.

## Facts it rests on
- Provided funnels need: crypto 1D, 4h, 1h, 15m; shares 1D, 1h, 15m; forex and commodities 1D.
- `equity_universe.py` (weekday nights) already downloads 5 years of daily bars for every S&P 500 share, one at a
  time with a pause, uses them for a liquidity check and discards them. Its backup run doubles that.
- `crypto_universe.py` already reads each coin's candles daily. Crypto comes from Binance, which has not throttled us.
- Supabase's monthly egress and disk IO have both been near their limits before (29 Nov, 10 Dec).

## Proposal
1. **Store:** one compressed file per market in Supabase storage (not table rows): `prices/daily/<market>.parquet`,
   about 700 assets x 5 years of open, high, low, close, volume, plus split and dividend columns, source, and the
   time fetched. A manifest gives per asset the newest day, source, and any failure. Written whole, then the manifest
   last, so a reader never sees half a file; a run that lost more than 2% of its assets keeps the previous file.
2. **Writers:** shares from the existing nightly job (no new download); crypto from the daily list job (Binance first,
   then Yahoo with the same-coin check, then CoinGecko); forex and commodities (32) from a small step in the same job.
   Each asset keeps its ordered provider list in the one loader.
3. **Reader:** one loader, `price_store.daily(kind, id)`, used by `live_candles` for 1D and 1W. An asset missing from
   the store falls back to one live download, counted and reported.
4. **Freshness:** a daily check at a close needs that close. If the store's newest day is older than the check's
   close, the loader fetches only the missing days for that asset and never treats old prices as current.
5. **Intraday stays live** (1h, 15m), only for the assets that passed the daily stages, 3 at a time, with retries.
   The shares day funnel's first stage is daily, so it cuts 495 to roughly 100 before any intraday download.
6. **5-minute worker (R7):** asks for the last 5 days and joins them to the stored history; a full re-download only
   nightly, or when a split or dividend changes earlier prices.
7. **Adjusted prices (R5):** the file keeps unadjusted prices and the split and dividend factors, so either basis can be
   produced from the same data. Which basis the signals use is a separate decision for Angus, not made here.
8. **Commodity rolls:** smoothed series are derived files beside the raw ones, never replacing them.
9. **Health:** per market, the share of assets current, failed downloads and live fallbacks; over 2% is a problem.
10. **Certification:** `chart_data.py` and `signal_library/*` are certified, so this ends with one certification run.

## Order
Shares file and loader first (it unblocks the shares funnels); then crypto, forex and commodities; then the 5-minute
worker; charts last. After each step, compare the store with a live download for a sample of assets before switching.

## Open questions for the reviewer
- Storage file per market, or table rows? The file avoids database IO but every reader downloads the whole market.
- Is the 22:41 UTC share run late enough for final closes, given Yahoo has published the last session hours late?
- Should `asset_market` later be fed from this store, so only one daily history exists?
