# Data review step 7: futures and currencies in the saved prices, and one loader each for FRED and Fear & Greed

25 Dec 2026. Status: for the architecture reviewer; nothing built. Coins are left out (Angus, 25 Dec: they work as they are).

## What is saved
`prices/daily/cf-<id>.csv.gz` + `cf.json`, by `price_store.save(db, "cf", ...)`: the 32 commodities and currencies in
cf_assets.json, DX-Y.NYB, and the daily Yahoo symbols Tides asks for (`tides.symbols_needed()`). 5 years (Tides needs its own
YEARS + 1: check). Unadjusted, raw front-contract rolls; smoothing is a later, separate file.

## When a day is finished (the part most likely to be wrong)
- Futures: the bar dated D is final at 17:00 New York on D, plus Yahoo's delay (up to 30 minutes seen).
- Currencies: Yahoo's bar dated D runs midnight to midnight London, so it is not final at 23:41 UTC in winter.
- CME holidays are not New York share holidays: some days have a short session, some none.
- So `finished(kind)` is per group (share, futures, currency). `current()` compares each asset with its own group's last day;
  an asset with no bar on a weekday holiday counts as current when most of its group has none either.
- The bar still trading is never saved.

## Who writes it
Not a new job: a step in futures-recorder (23:41 UTC weekdays) for futures, and the same step on the 00:30 UTC pass that already
retries the share list, for currencies. Question: is one step at 00:30 to 04:30 UTC, tried again until complete, simpler?

## Who reads it, one at a time, each compared with today's result before it switches
1. `tides.fetch_yahoo` (one read a day)
2. `evidence.fetch_long_history` for futures, currencies and shares (one read a day)
3. `asset_insights` 3-year daily history
4. `market_overview`: the 6 of 14 that are stored need TODAY's moving price too, so the store gives the history and the
   5-minute worker's row (asset_market) gives today. The 8 indices stay on Yahoo.
5. Funnels' daily commodity and currency stages, through `price_store.Reader`, as shares do

Not copied: Tides and evidence get missing symbols by one live download, counted, as funnels do.

## One FRED client, one Fear & Greed loader
- `fred.py`: `series(id, start)`: the official service with the key, then the public CSV. Used by cf_drivers, tides,
  tides_history, market_gauges, credit_levels. Research jobs (business_cycle) keep their frozen files.
- `fear_greed.py`: one alternative.me read, kept an hour. Used by market_overview, market_gauges, tradelog_sync.

## One health record
Table `data_health` (kind, asked, answered, newest, provider, at): one upsert per kind per run, from the server key only. admin_watch
prints every kind under 98% or past its age limit from ops/data_map.json. Needs one SQL file (applied by the sql job).

## Proof before the switch
Each reader: old and new side by side on the real data for three days, counts of differences in the log, no prices printed.
Not certified code, so no certification run.
