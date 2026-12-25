# Data review step 7: one loader each for FRED and Fear & Greed, and the missing daily checks

25 Dec 2026. The first plan also moved futures, currencies, Tides, evidence, insights and the strip to the saved prices. The
architecture reviewer cut it: together those save about 650 of 47,000 Yahoo requests a day, and moving Tides would have
brought back the 25 Nov fault (the 21:30 UTC Outlook runs hours before the night's file exists).

## Built
- `fred.py`: the service with our key, then the public CSV. Errors never carry the address (it holds the key). Read by
  tides, tides_history, cf_drivers and market_gauges (by-hand research scripts such as credit_levels.py keep their own). First-release (ALFRED) reads stay in tides_history.
- `fear_greed.py`: read by the gauges, the strip and the trade log. A trade's snapshot is made once, so when Fear & Greed or the
  VIX can't be read the trade waits for the next pass; it used to be saved without its reading for good.
- Tides: the snapshot lists what was missing; each reading carries the day of its last real value, not today's; a source
  silent for over 10 days (inflation: 75) stops counting. The permanent daily record waits 12 hours before accepting an
  input that came back empty.
- On purpose: if the VIX and Bitcoin are both missing the day is not saved at all until one returns; TIDES DAILY then says STALE.
- admin_watch: TIDES (and when FRED's backup answered), TIDES DAILY, OPTIONS (shares, coins), CAPITAL FLOWS (each source), DERIVATIVES,
  JOURNAL READINGS. A trade waits at most 3 days for its reading.

## Left for step 8, with the charts and funnels that would read it: futures and currencies in `price_store`
- A bar is final for futures and the dollar index after midnight New York (the market reopens at 18:00 on the same date, and
  yfinance may then keep the evening row), and for currencies after midnight London. Set per asset. One step in
  equity-universe.yml on its existing retries, with its own "already done" check; never inside futures_recorder.
- A bar is required on every weekday but New York holidays (`price_health.trading_day`). Never "most of the group has none": a
  Yahoo failure would read as a holiday.
- 98% of 32 assets is all 32: name each missing asset instead. `merged()` refuses a history under 80% as long as the saved one, so
  cocoa (Yahoo gives 1 row, rebuilt to 601) would stop updating: append new days when the overlap agrees.

## Not doing: a data_health table (admin_watch reads what each feed already saves). Later: one option-chain loader; the Coinbase copies
and special_video.py, with the candle loader in step 8.
