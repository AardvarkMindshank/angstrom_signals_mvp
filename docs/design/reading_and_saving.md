# One way to read, one way to save, one place for each fact (1 Jan 2027)

Agreed by Angus 1 Jan 2027, 07:56: "make sure in any changes you make that we are not creating elaborate fixes instead of fixing the underlying architecture. We must keep the architecture of signals, groups, set and
funnels clean." Source: the app test (docs/test_wave1/2/3_2027-01-01.md). Nothing here changes a signal, Group, Set or funnel rule.

## Why the same faults kept coming back
1. Each page reads the database itself and decides for itself what an error means: most treat it as "nothing there".
2. Each page saves the whole record it loaded earlier, so an old copy overwrites newer work.
3. The same fact is worked out in two places (earnings date, price figures, which market an asset is in, the Tide's direction).

## Rules
**Read.** `lib/store.js read(query)` (and `rows`, `one`) is the only way the web app takes an answer from the database: the answer, or a thrown ReadError with its status. Every database request has a 30-second limit.
A page uses `useRead(fn, deps)` or its own load with `whyFailed`; `components/Failed.jsx` draws the failure with Try again. A page may only say "none" when a read succeeded. An extra that isn't the page's subject
(a logo, a count) may be left out on failure, marked `extra()`.

**Save.** `lib/store.js save(table, key, before, after)`: reads the row as it is now, puts only what the member changed into it (`merged`: lists item by item), and writes only if the row's `updated_at` is still the one read; else it
reads again (four tries). "before" is always **what this page showed**, never a newer copy from elsewhere: a page with its own copy of a list passes it (`saveSettings(updates, shown)`), a form keeps the member's edits on top of the
stored row (the Journal check-in), and the chart keeps the list its drawings were made from. A failed save says so and puts the control back.
- Settings: `settings_put` in the database (sql/2027-02-16) changes only the settings named, only if still as read. The web, the service and the background jobs (`member_settings.change`) all use it.
- Your funnels: `funnel_save_opened` refuses a save when the funnel changed after it was opened, and the page offers the newer one or saving yours as a copy.
- Unsaved work kept in the browser carries the member's id (`mineKey`), so the next person to sign in there never sees it.

**Checks.** tests/test_web_store.py fails when a page takes an answer without its error, turns a failed read into nothing, or writes a member's row outside the store.

## One source for each fact (step 2)
| Fact | Worked out once in | Used wrongly today in |
|---|---|---|
| Price | `signals_view.row_fields`, full figures kept, rounded only when drawn | the watchlist's rounding (currencies show 1.17 for 1.1732) |
| Which market an asset is in | `cf_markets.market_of`, web `marketOfKey` | snapshot "extremes" and lists, run_alerts, Radar |
| The Tide | `tides.latest()["tide"]["label"]` | TidesHero's arrow (raw score) |
| Each current's push on the Tide | `tides_view.pull_of`, stored with the snapshot | the help text's own ±0.2 |
| Asset name | `crypto_universe.coin_label`, `cf_markets.display_name`, `equity_universe.name`, through one `assetName(key)` | several pages |
| Next earnings | `earnings_dates.answer(rules=2)`, stored by `market_extras.refresh_due`; the US date everywhere, local time as an extra | rocks.py, InsightsHead, Asset (one day out: the time zone) |
| An asset nobody watches | `shared_refresh.refresh_price_catalog` for that one asset when opened, through one service call; until then the last price with its date, never "today" | asset pages |

## Not in scope
Signals, Groups, Sets, funnel stages and their certified files. Two small database functions are added (sql/2027-02-16); no new table or job. Step 2 adds one on-demand price refresh, entered in ops/data_map.json in the same commit.
