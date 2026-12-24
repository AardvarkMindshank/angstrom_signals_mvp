# Fixes register

One row per fault reported or fixed since Nov 2026. Read by the development session and the daily self-healing check
before any fix (docs/workstreams/architecture.md; .claude/agents/architecture-reviewer.md).

A fault is **done** only with all three: every code path that handles the same data fixed; a test that reproduces the
fault and fails if it returns; a daily check that would catch it. A fault that comes back after a fix is marked
**recurred**, with the path the earlier fix missed.

Status: open · in progress (who) · done · recurred · expected (by design, with the reason).

## From the whole-system review, 24 Dec 2026

| # | Fault | Status | Paths | Test | Daily check |
|---|---|---|---|---|---|
| R1 | Certified chart_data.py changed (retry edit, 24 Dec) broke certification; replays answer Unknown | done: file restored 24 Dec; Tests green | chart_data.py | existing certification test | to add: certification status and Tests failures in admin_watch (in progress, development session) |
| R2 | Funnel candle loads from Yahoo throttled; failures swallowed (funnel_runner._quiet) and cached as Unknown | in progress (development session) | funnel_runner, replay_display, chart_data | to add | to add: per-stage Unknown rate and failed loads |
| R3 | cf_drivers parts missing, only logged: GBP stale since 1 Jan 2026 (left out since 10 Dec), INR HTTP error, EIA stocks 403 | in progress (development session) | cf_drivers.py | to add | to add: each driver part's age |
| R4 | equity_universe save fails on NaN, job still green (18, 19, 23, 24 Dec 02:54 runs) | in progress (development session) | equity_universe.py | to add | job fails loudly |
| R5 | Stored vs live share prices on different bases (adjusted vs unadjusted); research adjusted | open: design to architecture-reviewer, decision to Angus | data_fetchers, chart_data, research prices | — | — |
| R6 | Live crypto path falls back to Yahoo without the same-coin check | recurred: the 12 Dec OpenEden fix covered stored prices only | chart_data (live) | to add | to add |
| R7 | 5-minute worker downloads ~2 years per asset each pass to add the newest bar | recurred: 29 Nov and 10 Dec fixes reduced database reads and writes, never the download | shared_refresh.py | to add (a pass must not ask for more than a few days) | — |
| R8 | Backup provider chains written separately in several places (Bitcoin hourly: Coinbase in breaking_news, special_video, breaking_study; options in four modules). Backups are by design; the fault is the separate copies | open: one loader with ordered providers and one reconciliation | see review | — | — |
| R9 | Feeds and jobs with no freshness check (funnel/scan Unknown rates, certification, drivers, derivatives coverage, options snapshots, capital flows, universe saves, set studies, spread sampler, insiders, workflow failures) | open: the system map's health rules | admin_watch, price_health | — | — |
| R10 | One store and loader for all funnel and scan assets (the stored history holds only the 68 watched assets) | open: design to architecture-reviewer first | — | — | — |

## Earlier fixes to re-check

Every fault reported as fixed since Nov 2026 is being re-checked against the three conditions above (development
session, from 24 Dec 2026). Rows are added here as each is checked.
