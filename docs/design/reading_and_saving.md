# One way to read, one way to save, one place for each fact (1 Jan 2027)

Agreed by Angus 1 Jan 2027, 07:56: "make sure in any changes you make that we are not creating elaborate fixes instead of fixing the underlying architecture. We must keep the architecture of signals, groups, set and
funnels clean." Source: the app test (docs/test_wave1/2/3_2027-01-01.md). Nothing here changes a signal, Group, Set or funnel rule.

## Why the same faults kept coming back
1. Each page reads the database itself and decides for itself what an error means: most treat it as "nothing there".
2. Each page saves the whole record it loaded earlier, so an old copy overwrites newer work.
3. The same fact is worked out in two places (earnings date, price figures, which market an asset is in, the Tide's direction).

## Rules
**Read.** `lib/store.js read(query)` is the only way the web app takes an answer from the database: it returns the rows or throws (kind, status). The client has a time limit. A page uses `useRead(fn, deps)`:
`{data, error, loading, again}`. It reads again when the connection returns. A failure is drawn by `components/Failed.jsx` (moved out of George's page, same words). A page may only say "none" when a read succeeded.
An extra that isn't the page's subject (a logo, a count) may be left out on failure, marked `extra()`, which says so in the console.

**Save.** `lib/store.js change(table, key, fn)`: read the row as it is now, apply the member's change to THAT row, write only the columns that changed. If the read fails nothing is saved and the page says so. Journal days,
chart drawings, settings lists, profile and trade notes use it. Funnels are saved by the service, which refuses when the funnel changed since it was opened, as Groups and Sets already do.
A failed save always says so and puts the control back (`saveChoice`).

**Facts.** One function per fact, used by every page: price figures, market of an asset (`cf_markets`), next earnings date, the confirmed Tide, an asset's name.

**Checks.** A test fails when a page reads the database outside `read`, swallows a failed read without `extra`, or saves outside `change`. So the rule is kept by the tests, not by memory.

## Not in scope
Signals, Groups, Sets, funnel stages and their certified files. No new table, job or data source.
