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
| R1 | Certified chart_data.py changed (retry edit, 24 Dec) broke certification; replays answer Unknown | done 24 Dec | chart_data.py restored | existing certification test | admin_watch CERTIFICATION line; daily healer reads Tests failures |
| R2 | Funnel candle loads from Yahoo throttled; failures swallowed (funnel_runner._quiet) and cached as Unknown | partly done 24 Dec: a failed load is "Not evaluated" (counted, never stored), answer-store errors logged, shares 3 at a time. Open: the one candle store and loader (R10) | funnel_runner | tests/test_silent_failures.py | admin_watch FUNNEL STAGES line; daily healer runs funnel-audit |
| R3 | cf_drivers parts missing, only logged: GBP stale since 1 Jan 2026 (left out since 10 Dec), INR HTTP error, EIA stocks 403 | done 24 Dec: rates 11 of 11 (UK IRSTCI01GBM156N, India INDIR3TIB01STM, each currency an ordered list); oil and gas stocks from the EIA data service (key EIA_API_KEY), history files as backup; 0 problems | cf_drivers.py | tests/test_silent_failures.py | the file's problems list; admin_watch DRIVERS line |
| R4 | equity_universe save fails on NaN, job still green (18, 19, 23, 24 Dec 02:54 runs) | done 24 Dec: blanks saved empty, a failed save fails the job | equity_universe.py | tests/test_silent_failures.py | the job fails (healer reads failed runs) |
| R5 | Stored vs live share prices on different bases (adjusted vs unadjusted); research adjusted | open: design to architecture-reviewer, decision to Angus | data_fetchers, chart_data, research prices | — | — |
| R6 | Live crypto path falls back to Yahoo without the same-coin check | fixed 25 Dec (step 8): every road to a coin's price uses one check against CoinGecko; a guessed ticker needs confirming; no shared day means not the same coin. Arbitrum's and Jupiter's tickers were other coins and are corrected | chart_data, binance_data, data_fetchers, crypto_universe, set_history, chart_candles | tests/test_step8.py | admin_watch coin lines; the coin list job re-checks daily |
| R7 | 5-minute worker downloads ~2 years per asset each pass to add the newest bar | recurred: 29 Nov and 10 Dec fixes reduced database reads and writes, never the download | shared_refresh.py | to add (a pass must not ask for more than a few days) | — |
| R8 | Backup provider chains written separately in several places (Bitcoin hourly: Coinbase in breaking_news, special_video, breaking_study; options in four modules). Backups are by design; the fault is the separate copies | open: one loader with ordered providers and one reconciliation | see review | — | — |
| R9 | Feeds and jobs with no freshness check (funnel/scan Unknown rates, certification, drivers, derivatives coverage, options snapshots, capital flows, universe saves, set studies, spread sampler, insiders, workflow failures) | open: the system map's health rules | admin_watch, price_health | — | — |
| R11 | The driver signals (rate gap, speculator positioning, stocks) have no replay certification, so in every funnel check they answer "Not certified for replay": the forex trend funnel's rates stage and the commodity speculators stage can never decide | done 24 Dec: one drivers() way in for every context; replays read the history cut at T (own asset only; a missing history is an explicit error; research says not replayable); certified with a synthetic drivers dataset and four leak poisons, nothing else lost certification | context, signals_drivers, replay, certify, signal_groups/replay | tests/test_silent_failures.py; certification suite | admin_watch FUNNEL STAGES; CERTIFICATION |
| R10 | One store and loader for all funnel and scan assets (the stored history holds only the 68 watched assets) | open: design to architecture-reviewer first | — | — | — |

| R12 | cf_drivers history matched on (date, reading), so a value that changed A to B and back to A on the same date never recorded the return to A | fixed 25 Dec (step 8): compares with the newest entry | cf_drivers.merge_history | tests/test_step8.py | CAPITAL FLOWS line |

## From the daily self-healing check, 25 Dec 2026

| # | Fault | Status | Paths | Test | Daily check |
|---|---|---|---|---|---|
| H1 | Crypto flush ▲ / squeeze ▼ stage 2 (liquidation sweep, needs derivatives) Unknown for about 45% of coins (60 of 131), in every funnel audit since 24 Dec. The provided funnels run on the whole usable coin list (funnel_templates.provided_funnel "pool": {}, 174 coins), but derivatives are kept for watched coins and the first 100 included coins by rank only (liquidation_levels.TOP_COINS, coins_to_refresh). The old fast funnels' FAST_POOL (top 100) matched; the 19 Dec settings model dropped it | open: architecture-reviewer (25 Dec) advises one shared definition of the covered coins for pool and coverage, and a "not covered" answer distinct from Unknown in the signal (certified files, overlaps R10). Widening coverage (about 74 more Coinalyze calls an hour) is Angus's call; asked 25 Dec | funnel_templates, liquidation_levels, funnel_runner.pool_members, signals_market | — | healer's funnel audit |
| H2 | Forex trend stage 2 (rate gap) Unknown for USD/THB and the Dollar Index: cf_markets lists 16 forex assets, cf_drivers.PAIRS 14 (no Thai rate; the index is not a pair) | open: reviewer advises "not applicable" in drivers.rate_gap, counted apart from Unknown; a Thai rate source is Angus's call; asked 25 Dec | cf_drivers, signals_drivers | — | healer's funnel audit |
| H3 | CoinDesk's own feed refused (HTTP 429) on every news pass since about 5 Dec (worked 4 Dec), seen only in the log line; Google News still carries its stories | open: reviewer advises a per-feed failure count in app_settings read by freshness.watch_problems, then drop the feed or slow it; dropping asked of Angus 25 Dec. A GitHub probe of the feed could not be run from the healer | news_wire, freshness, ops/data_map.json news | — | healer's log scan (alerts "failed:") |
| H4 | Crypto day ▲ / ▼ 15-minute stage: Session VWAP Unknown for a few coins in every audit since 24 Dec (4 of 32 on 26 Dec). Cause found 26 Dec: readings were rounded to 6 decimals, so coins worth a fraction of a cent (Shiba Inu, Pepe, Bonk, Wink, Terra Classic; BitTorrent read 0) kept one or two figures: ATR read 0, distance in ATR came back Unknown, and some readings were wrong (a green candle read flat, a moving-average cross that never happened, ATR trend refused) | done 26 Dec: one rounding helper ta_core.keep (6 decimals and at least 10 significant figures below 1; fewer decimals asked for scale-free values stay as asked); re-certified | signal_library _num and every _r helper, swings zones, sonar band, shapes neckline/target, liquidation_levels, george ATR, scoring / signals_view / briefing latest price and week closes | tests/test_tiny_prices.py (every candle signal reads the same at a billionth of the price) | healer's funnel audit, which now names each Unknown asset and the reading's reason (funnel_audit.py) |
| H5 | futures-recorder log "Failed downloads ... possibly delisted" for this month's and expired contracts (11 on 25 Dec) | expected: the recorder asks every month from the current one and drops contracts with no recent closes as expired (futures_recorder.py STALE_DAYS, rows_for); the job fails if more than 3 commodities fall under 2 contracts | futures_recorder | — | RECORDERS line |
| H7 | Same rounding fault, left open: service/ticket_watch.py rounds live stop levels to 8 decimals (a 3e-7 coin's stop moves about 1%, after the eToro minimum-distance cap); the Pro chart's ladder (web/src/pages/asset/pro/Ladder.jsx) shows 8 decimals below 0.01 | open: orders need security-reviewer (likely the instrument's own price step); the ladder is a UI change for ui-reviewer | service/ticket_watch.py, web Ladder.jsx | — | — |
| H6 | admin_watch FUNNEL STAGES shows 0 stage runs | expected: there are no saved funnels since members' funnels were cleared (13 Dec, sql/2027-01-29_reset_member_configs.sql); the healer's funnel audit checks the provided funnels | — | — | — |

Daily check 26 Dec: no failed runs in 24 hours; admin check all ok; H1 (flush 7 of 12 and 54 of 121 Unknown), H2 (2 of 6), H3 (CoinDesk 429), H5 unchanged and still waiting on Angus's answers of 25 Dec. Crypto trend follower ▼ stage 2 Unknown for 14 of 171 (8%, under the 10% bar): coins with too little history for the long-term trend (ltt: partial).

## From the full data review, 24 Dec 2026 (every source, its use and its waste)

Angus approved all eight steps and the daily check on every feed; Yahoo share prices kept privately during the free
beta, a paid source before charging. Tests: tests/test_data_waste.py, tests/test_reports_scripts.py.

| # | Waste or fault | Status |
|---|---|---|
| W1 | Futures and currencies asked for options, analysts, logos and market caps; every Binance pair asked to use about 16; empty news searches repeated every pass; CoinGecko asked for symbols already known | done 24 Dec |
| W2 | Timed jobs downloaded the whole reports branch (about 10 GB) for a few small files; now .github/scripts/read_reports.sh and save_to_reports.sh. daily-video.yml, checks.yml and the by-hand jobs still fetch it whole | partly done 24 Dec |
| W3 | Outlet lists of all recent stories read four times every 10 minutes; Ripples re-read 6 hours of stories every minute | done 24 Dec |
| W4 | Order book saved every minute to show one in ten; SEC reads run at the other season's hour; liquidation_history written and read by nobody | fixed 24 and 25 Dec (step 8); its old rows are left in place |
| W5 | The 5-minute job downloads about 2 years per asset (R7) | in progress (development session): price_join.py, watched for three days first |
| Steps 7-8 | One saved daily price history and one loader for all 704 assets (R2, R5, R6, R8, R10) | in progress (development session) |
| W6 | Shares (step 6): the nightly job threw away the 5 years it read, and the funnels asked Yahoo for about 500 histories at once. Now saved privately (price_store.py); daily stages wait for them, and later stages at that close with them | done 25 Dec: tests/test_price_store.py, tests/test_funnel_runner.py; daily check SAVED SHARE PRICES |
| W7 | "python job.py \| tee" hid every failure of timed jobs: the share list failed to save on four nights and the runs were green (the path R4's fix missed) | done 25 Dec: tests/test_workflows_parse.py |
| W8 | On an early New York close (24 Dec, 13:00) and in a week with a Friday holiday, the funnels read the candle before; on the first repair the readings still stamped the close 16:00, so every daily share stage came back Unknown | fixed 25 Dec (step 8): one calendar (market_hours.close_of, week_close) and one candle_end for shares at home and abroad; tests/test_early_close.py runs the whole path. Proof on live data: the first weekly stages after 31 Dec 21:00 UTC; next early daily close 26 Nov 2027 |
| W12 | Raw price files from Yahoo and Binance sit on the public reports branch (research folders, a 203 MB download). The two nightly lists stopped on 25 Dec. Moving and deleting the rest needs Angus | open |
| W9 | A coin not on the coin list took its symbol from the watchlist label when CoinGecko refused, with no price check | fixed 25 Dec with R6 |
| W13 | The certification record of 24 Dec was made without the real hourly coin prices (BTC, ETH, SOL), and nothing said so. No signal's status changed. A run missing data the record used is now refused before it starts, and a failed check says what differs; the record was remade with them, same 258 of 266 certified | fixed 25 Dec: replay_certify.py, tests/test_cert_check.py; daily line CERTIFICATION |
| W14 | The five-minute worker counted a test run on a work branch as the real one, so the share prices for 24 Dec were not saved at 22:40 UTC (the 00:30 retry would have caught it). It now counts runs on main only, for every job it starts | fixed 25 Dec: alerts.yml, tests/test_workflows_parse.py; daily line SAVED SHARE PRICES |
| W15 | A Tides source that stopped went on counting as today's, and a failed one was only a log line | fixed 25 Dec: tides.py, tests/test_one_loader.py; daily lines TIDES, TIDES DAILY |
| W16 | A trade snapshotted while Fear & Greed or the VIX couldn't be read was saved without it for good | fixed 25 Dec: tradelog_sync.py waits up to 3 days, tests/test_one_loader.py; daily line JOURNAL READINGS |
| W17 | The Coinalyze key travelled in the address, so an error's text held it, and a coin's error text is saved where signed-in members can read it. 115 stored records checked on 25 Dec: none held any part of it | fixed 25 Dec: derivatives_job.py, tests/test_coinalyze_key.py; liquidation_levels.py the same (step 8) |
| W18 | Each live chart asked Yahoo twice, and the share prices were downloaded a second time for the funnels | fixed 25 Dec (step 8): the first answer's own details are used, and weekly shares come from the saved 10-year file; tests/test_step8.py |
| W19 | Half days on markets abroad were read as full days | fixed 25 Dec (step 8): the session comes from the exchange's own record; tests/test_step8.py |
| W20 | set_history rows for Arbitrum and Jupiter were built with the wrong coins' prices | open: rebuild those rows |
| W21 | A coin priced from Yahoo showed "Binance yahoo:XMR-USD" and "Prices from Binance" on its page, and its hourly chart asked Binance for that code; a failed Pro chart showed the raw error, or said no source had the asset when one had only failed | fixed 25 Dec: web assets.js, Asset.jsx, service/pro_chart.py, tests/test_step8.py |
| W22 | Two shares closing at the same price on the same day could be given each other's Trend, Stretch and Flow (every asset is scored under one name, and answers are kept 15 minutes by last close, day and number of days). Found by a count that couldn't be right | fixed 25 Dec: group_readings.py, tests/test_readings_mixup.py |
| W10 | save_to_reports.sh is in the Set tests' frozen code hash (set_tests.py), so re-running their gate will refuse; the confirm run is done | expected |
| W11 | Ripples, older faults found by the tester: turning a phone sets off false ripples; dragging back after hours open shows an empty stretch | open |

## Earlier fixes to re-check

Every fault reported as fixed since Nov 2026 is being re-checked against the three conditions above (development
session, from 24 Dec 2026). Rows are added here as each is checked.
