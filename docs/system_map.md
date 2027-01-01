# Data map

Made from ops/data_map.json by `python data_map.py`. Don't edit this page: edit that file.

Every outside source the app uses: what for, how often, where it is kept, who reads it and what checks it. tests/test_data_map.py fails when the code uses an address, a loader or a timed job that isn't here; docs/system_map.md is made from this file (python data_map.py).

## The rules

1. One loader and one saved copy per kind of data. Backup providers are listed in order inside that loader.
2. Refresh no faster than the data changes or its reader needs.
3. A job never downloads history it already has.
4. Every failure is counted and reported, never turned quietly into 'undecided' or 'skipped'.
5. A new source, loader or timed job goes on this map, with its check, before it ships.

## The data

### Daily prices of assets on a watchlist, with a price alert, or in a saved funnel; plus index funds and Bitcoin

| | |
|---|---|
| How often | Every 5 minutes |
| Why that often | They change all day and drive alerts |
| From, in order | Coins: Binance, Yahoo (same-coin check), CoinGecko. Everything else: Yahoo |
| Kept in | Database: asset_market (last 500 days). Shares as traded: splits applied, dividends not (price_basis.py) |
| Read by | Signals, tables, alerts, trade ticket, Groups and Sets; saved answers made from them: readings_daily, portfolio_daily |
| Checked by | price_health.py twice a day; Admin freshness watch every 15 minutes; admin_watch.py SHARE PRICE BASIS |
| Still to change | Step 5: download only the last 10 days (price_join.py), after three New York sessions without a difference, from 28 Dec 2026 |
| Code | data_fetchers.py, binance_data.py, shared_refresh.py |
| Also read by | price_join.py: step 5's comparison, until three clean New York sessions from 28 Dec 2026 |
| Also read by | price_health.py: the probe that shows what Yahoo returns beside what is stored |

### Daily prices of every asset the funnels cover (shares first)

| | |
|---|---|
| How often | Weekday nights after New York closes, with the share list; tried again every two hours until complete |
| Why that often | A finished day's prices as traded never change, except for splits and corrections; only the dividend-adjusted close kept beside them does |
| From, in order | Shares: Yahoo, in the nightly share-list job. A share missing from the file: one live download, 25 a job at most |
| Kept in | Private storage bucket: prices/daily (10 years, one file per market, and a list of each asset's newest day) |
| Read by | Funnels' daily and weekly share stages, which wait for the night's file; George's new ideas |
| Checked by | admin_watch.py SAVED SHARE PRICES; the nightly job fails when under 98% of shares are current; SHARE PRICE BASIS reads it |
| Still to change | A paid source before members are charged |
| Code | price_store.py, equity_universe.py, funnel_runner.py |

### Candles for charts, funnels and scans, 15 minutes to 1 week

| | |
|---|---|
| How often | When someone looks; funnels when they run |
| Why that often | Intraday prices are not worth keeping |
| From, in order | Coins: Binance (pair checked by price: binance_data.checked_pair), then Yahoo when the price is the same coin's. Everything else: Yahoo, asked again in batch jobs when refused. Bitcoin's hourly move for news: Coinbase |
| Kept in | Memory only, 1 to 5 minutes |
| Read by | Charts, Snapshot, funnels, scans, briefings, George's position funnels |
| Checked by | Funnel stages: undecided and not evaluated (admin_watch.py) |
| Still to change | One option later: Bitcoin hourly for news from the candle loader (Coinbase copies) |
| Code | chart_data.py, chart_candles.py, binance_data.py, breaking_news.py, special_video.py, market_overview.py, web/src/lib/assets.js |
| Also read by | tradelog_spot.py: Binance prices to value members' spot trades |

### Which S&P 500 shares the funnels use, and next report dates

| | |
|---|---|
| How often | Weekday nights after New York closes (22:41 UTC) |
| Why that often | Membership and report dates change rarely |
| From, in order | List: Wikipedia, then a GitHub copy. Quality and dates: Yahoo |
| Kept in | Database: equity_universe, earnings_dates_seen |
| Read by | Funnels, earnings |
| Checked by | The job fails if the save fails |
| Code | equity_universe.py |

### Which of the top 500 coins the funnels use, and each one's checked price source

| | |
|---|---|
| How often | Daily at 01:15 UTC |
| Why that often | Rankings and listings move slowly |
| From, in order | Ranking: CoinGecko. Prices: Binance, then Yahoo |
| Kept in | Database: crypto_universe |
| Read by | Funnels, price loaders, derivatives |
| Checked by | Job failure |
| Code | crypto_universe.py, binance_data.py |

### Indices, funds and fear gauges on the market strip

| | |
|---|---|
| How often | About every 15 minutes |
| Why that often | A glance at the market now |
| From, in order | Each gauge has its own list in market_gauges.py. The crypto market's 24-hour change is shown and scored only when it agrees with the big coins' own on Binance (market_cap_change). FRED: fred.py (the service, then the public CSV). Fear & Greed: fear_greed.py, also read by the trade log |
| Kept in | Database: market_overview |
| Read by | Market strip, briefings, video |
| Checked by | admin_watch.py MARKET OVERVIEW |
| Code | market_overview.py, market_gauges.py, credit_levels.py, fred.py, fear_greed.py |
| Also read by | special_video.py: the S&P 500's move for the breaking-news video |

### The macro readings behind the Tides

| | |
|---|---|
| How often | Every 6 hours; one daily record |
| Why that often | Macro series update once a day at most |
| From, in order | Yahoo, and FRED through fred.py (the service, then the public CSV). Bitcoin's nine-day volatility: Deribit's options book (max_pain._deribit_rows) |
| Kept in | Database: tides_snapshots, tides_daily |
| Read by | Tides page, signals, briefings, the Morning Outlook and the daily video (conditions.py: one sea, one outlook) |
| Checked by | Admin freshness watch; admin_watch.py TIDES: every missing or stopped input; a stopped or missing SPY, BTC-USD, VIX9D or Deribit reading is listed there too |
| Code | tides.py, tides_history.py, credit_levels.py, fred.py, max_pain.py, sea_check.py |
| Also read by | sentiment.py: a link to FRED on the market mood, no data read |

### Each currency pair's real Friday close (17:00 New York)

| | |
|---|---|
| How often | Daily at 23:17 UTC (cf-drivers job), only Fridays not saved yet |
| Why that often | Yahoo's daily rows give a currency the evening before's price as its close (fixes register V8); a finished Friday never changes |
| From, in order | Yahoo's hourly prices, once a Friday. Monday to Thursday need none: a day's close is the next daily row's open (data_fetchers.currency_days) |
| Kept in | Private storage bucket: prices/currency/fridays.json |
| Read by | data_fetchers.currency_days, for every chart, stored history and signal of a currency pair |
| Checked by | Daily against the Federal Reserve's noon rates: every pair must sit nearest to the same day's rate (admin_watch.py DRIVERS problems) |
| Code | currency_closes.py, data_fetchers.py |

### Interest rates, speculator positions, oil and gas stocks

| | |
|---|---|
| How often | Daily at 23:17 UTC |
| Why that often | Published daily, weekly or monthly |
| From, in order | Rates: FRED through fred.py, a list per currency. Positions: CFTC. Stocks: EIA service, then its files |
| Kept in | Storage: briefings/drivers (newest and history, with first-seen times) |
| Read by | Forex and commodity signals and pages |
| Checked by | admin_watch.py DRIVERS: age and every missing part |
| Code | cf_drivers.py, fred.py |

### Each commodity's contracts: closes and open interest

| | |
|---|---|
| How often | Weekday evenings (23:41 UTC), again in the morning (05:11 and 06:11 UTC) |
| Why that often | Yahoo deletes expired contracts, so each day must be recorded |
| From, in order | Yahoo |
| Kept in | Database: futures_contracts, futures_open_interest (kept for good) |
| Read by | weekly_video.py (checks its futures closes) |
| Checked by | admin_watch.py RECORDERS |
| Code | futures_recorder.py |

### Commodity prices, one contract joined to the next without a jump

| | |
|---|---|
| How often | Weekday evenings after the recorder (23:41 UTC), again at 05:11 and 06:11 UTC, when Yahoo's row for the day is complete; the contract's newest bars are read live |
| Why that often | A finished day is one contract's own price and never changes; a change of contract only scales the days before |
| From, in order | Yahoo: the busiest contract itself. Before 24 Dec 2026, its continuous history with the contract changes taken out beside later contracts or funds |
| Kept in | Private storage bucket: prices/daily/commodity (11 years; the list also holds each contract used, when, and the likely error) |
| Read by | Charts, stored prices, signals, funnels, Snapshot's gold and oil. Not Tides, crash or cycle studies, which read Yahoo's raw history |
| Checked by | admin_watch.py COMMODITY PRICES; the job fails when a commodity is not brought up to date |
| Still to change | Tides (its past days would have to be rebuilt too) |
| Code | futures_rolls.py, price_store.py |

### Open interest, funding, long/short and liquidations for every coin the funnels check (about 174)

| | |
|---|---|
| How often | Hourly |
| Why that often | Each hour's first-seen time is needed for honest replays |
| From, in order | Coinalyze |
| Kept in | Database: liquidation levels; daily files on the reports branch |
| Read by | Liquidation and crowding signals, asset page |
| Checked by | Job failure; admin_watch.py DERIVATIVES: newest row, and how many of the coins are late |
| Code | liquidation_levels.py, derivatives_job.py |

### Bitcoin and Ether futures order book, and crowding

| | |
|---|---|
| How often | A live stream; saved every 10 minutes |
| Why that often | The page shows one picture per 10 minutes |
| From, in order | Binance futures |
| Kept in | Database: orderbook_heat (24 hours) |
| Read by | Asset page |
| Checked by | The page shows the stream's state |
| Code | service/orderbook.py, service/crowding.py, funding.py |
| Also read by | service/app.py: one Binance futures reading for the asset page |

### Option chains and max pain

| | |
|---|---|
| How often | Shares once a day after 14:30 UTC; coins every few hours; pages when opened |
| Why that often | Open interest updates once a day |
| From, in order | Shares: Yahoo. Bitcoin and Ether: Deribit |
| Kept in | Database: options_pain |
| Read by | Max pain signal, options pages, Tides (Bitcoin's nine-day expected swing) |
| Checked by | admin_watch.py OPTIONS: age of the newest row |
| Still to change | Later, on its own: one option-chain loader (four today) |
| Code | options_snapshots.py, options_levels.py, max_pain.py, asset_insights.py, credit_levels.py, funding.py, service/app.py |

### Analysts, directors' dealings, splits, earnings reactions, logos, coin facts

| | |
|---|---|
| How often | Once a day per share; share market values hourly while New York trades; coins twice an hour |
| Why that often | Slow-moving facts. Shares only: futures and currencies have none |
| From, in order | Yahoo; report dates: Finnhub as backup; coins: CoinGecko. Prices around earnings reports are as traded; the evidence cards' returns count dividends |
| Kept in | Database: asset_insights, insight_readings, asset_market |
| Read by | Asset page, insight signals |
| Checked by | admin_watch.py EARNINGS DATES |
| Code | asset_insights.py, market_extras.py, data_fetchers.py, service/insight_coins.py, evidence.py |
| Also read by | watchlist_names.py: CoinGecko names for coins added by hand, hourly |

### Company results filings and directors' purchases

| | |
|---|---|
| How often | 10:27 and 16:01 New York on weekdays; purchases monthly |
| Why that often | Companies report before the open or after the close |
| From, in order | SEC |
| Kept in | Database: sec_earnings_filings, sec_reads; purchases on the reports branch |
| Read by | Earnings signal, insider study |
| Checked by | admin_watch.py SEC FILINGS |
| Code | sec_filings_read.py, earnings_8k_history.py, insider_history.py |

### Stablecoin and ETF flows

| | |
|---|---|
| How often | Every 6 hours |
| Why that often | Published daily |
| From, in order | DefiLlama, TFTC |
| Kept in | Database: capital_flow_observations |
| Read by | Flow signals, briefings |
| Checked by | admin_watch.py CAPITAL FLOWS: age of the newest row |
| Code | capital_flows.py |

### Market headlines, grouped into stories

| | |
|---|---|
| How often | Every 10 minutes; an asset's own headlines every 12 hours, or 3 hours after an empty search |
| Why that often | News is only news when it is new |
| From, in order | Ten feeds and Google News searches, all used |
| Kept in | Database: news_stories (30 days) |
| Read by | Ripples, alerts, breaking news, sentiment, news signal |
| Checked by | Admin freshness watch: the newest story, and each feed or search with no success for 6 hours (news_wire.record_sources, app_settings news_sources) |
| Code | news_wire.py, sentiment.py |

### Rate decisions, inflation and jobs days, market holidays

| | |
|---|---|
| How often | Checked weekly, Mondays |
| Why that often | Dates are set months ahead |
| From, in order | Dates kept in the repository; the banks' own pages check them |
| Kept in | Files in data/ |
| Read by | Event signals, briefings, funnels |
| Checked by | cb-calendar-check fails on a difference |
| Code | macro_calendar.py, check_cb_calendars.py |

### Members' trades and positions

| | |
|---|---|
| How often | Closed trades daily and when asked; eToro's open positions every 30 minutes |
| Why that often | Member data, never shared or logged |
| From, in order | Each member's own platform |
| Kept in | Database: trade tables |
| Read by | Trade log, Trade page, George (holdings, position funnels: closed trades tell what was already sold) |
| Checked by | The page shows the last sync; admin_watch.py OPEN POSITIONS counts connections whose positions are old or were never read |
| Code | tradelog.py, tradelog_sync.py, tradelog_spot.py, service/etoro_demo.py, service/app.py |

### MarketNavi's own swing and long-term funnels, long and short: which assets have passed each stage

| | |
|---|---|
| How often | Each stage at its chart's close (daily; Crypto pullback's last stage every 4 hours), after members' funnels |
| Why that often | The funnels judge finished candles, so nothing changes in between |
| From, in order | Defined once in provided.FUNNELS; run by the members' funnel engine with the same shared answers |
| Kept in | Tables: funnels (no owner, provided_key), funnel_coins, funnel_runs, set_answers |
| Read by | No page yet (being measured); then Today's Candidates and George |
| Checked by | admin_watch.py PROVIDED FUNNELS: missing, failed or late |
| Still to change | George reads these instead of running the breakout funnels himself |
| Code | funnel_runner.py, funnel_templates.py |

### George's new ideas: what the provided breakout funnels let through, scored

| | |
|---|---|
| How often | Once after each daily close per market, tried again until complete |
| Why that often | The funnels judge finished daily candles, so nothing changes in between |
| From, in order | Made here by the funnels' own engine and shared answers (funnel_runner) |
| Kept in | Private storage bucket: george (ideas.json; history, one file per market and close, never overwritten) |
| Read by | George's page (Trade, Autopilot) |
| Checked by | admin_watch.py GEORGE IDEAS, a line per market; the job fails when a market fails; a market without its prices keeps its earlier ideas, dated |
| Code | george_ideas.py, service/george.py |

### What a member decided on George's page: dismissed (and why), snoozed, or went ahead with

| | |
|---|---|
| How often | When decided; marked done when the platform's next reading shows it |
| Why that often | A record that can't be rewritten lets trades taken and not taken be compared later |
| From, in order | Made here when the member presses a button; the advice stored is the server's own |
| Kept in | Database: george_decisions (written once by the service; only undone and done can be set later) |
| Read by | George's page, Journal (Trades not taken) |
| Checked by | The page says when it can't be read or saved |
| Code | service/george.py, position_runner.py |

### Old raw price files for research and certification (Yahoo, Binance), up to Oct 2026

| | |
|---|---|
| How often | Never (frozen) |
| Why that often | Studies must be repeatable on the same prices |
| From, in order | No download: a frozen copy. Each file is checked against its id |
| Kept in | Private storage: bucket research |
| Read by | Soundings page (its chart), set-studies, soundings, set tests, calibration, insiders study, certification |
| Checked by | admin_watch.py RESEARCH PRICE FILES (daily); each job fails if a file differs from its id |
| Code | private_files.py, service/research_files.py, soundings_view.py |

## The timed jobs

| Job | When | Makes | Late after |
|---|---|---|---|
| alerts.yml | Every 5 minutes (Supabase's clock) | Watched prices, alerts, news, market strip, and starts the jobs below | 0.5 h |
| briefing.yml | Every 15 minutes, when due | Morning Outlook and Passage Plans | 2 h |
| derivatives.yml | Hourly | Derivatives and liquidation levels | 3 h |
| funnel.yml | Every 15 minutes | Members' and MarketNavi's own funnels' due stages | 2 h |
| set-studies.yml | Every 30 minutes | Queued Set studies | 3 h |
| crypto-universe.yml | 01:15 UTC daily | Coin list | 30 h |
| price-health.yml | 02:20 and 06:20 UTC daily | Checks and mends watched prices | 30 h |
| equity-universe.yml | 22:41 UTC weekdays | Share list and report dates | 80 h |
| cf-drivers.yml | 23:17 UTC daily | Rates, positions, oil and gas stocks | 30 h |
| futures-recorder.yml | 23:41 UTC weekdays; again 05:11 and 06:11 UTC Tuesday to Saturday (Yahoo's row is complete only by morning) | Futures contracts, joined commodity prices | 80 h |
| sec-filings.yml | 10:27 and 16:01 New York, weekdays | SEC results filings | 80 h |
| cb-calendar-check.yml | Mondays 05:23 UTC | Central-bank dates | 200 h |
| insiders.yml | 18th of the month | Directors' purchases | 800 h |
| daily-video.yml | Daily after the Asia edition | Daily video | 30 h |
| special-video.yml | When there is breaking news | Breaking-news video | - |
| weekly-video.yml | Sundays from 15:00 Bangkok, until posted | Shore Leave, the weekly commodities and currencies video, and its posts | 174 h |
| social-post.yml | Daily 08:00 Bangkok; Sundays once Shore Leave is made | Posts the videos | 30 h |
| training-post.yml | Tuesdays and Fridays | Posts a training video | 130 h |
| spread-sampler.yml | Every 3 hours until 29 Dec 2026 | Spread samples for research | - |
| george-ideas.yml | After each daily close (coins 01:35 UTC, equities 22:55 UTC), tried again through the night | George's new ideas from the provided breakout funnels | 30 h |

## Addresses that aren't data

- **AI services (paid):** api.anthropic.com, console.anthropic.com, api.openai.com, platform.openai.com, generativelanguage.googleapis.com, aistudio.google.com, api.x.ai, console.x.ai, queue.fal.run, api.fal.ai, api.wavespeed.ai
- **Posting and email:** api.resend.com, api.telegram.org, api.x.com, open.tiktokapis.com, www.tiktok.com, www.googleapis.com, oauth2.googleapis.com, youtu.be, www.youtube.com
- **Our own addresses:** app.marketnavi.ai, marketnavi.ai, marketnavi-data.onrender.com, angstromsignals.com, token.actions.githubusercontent.com
- **Code and tools:** github.com, api.github.com, api.ipify.org, ipinfo.io, claude.ai, example.invalid, www.w3.org, www.apache.org, www.itunes.com, www.tradingview.com
- **Links and price lists shown or read by hand:** www.etoro.com, www.coinglass.com, help.coinbase.com, www.kraken.com, www.binance.com
- **Research, by hand only:** data.binance.vision, s3.amazonaws.com, s3-ap-northeast-1.amazonaws.com, mba.tuck.dartmouth.edu, docs.ellipsis.finance, docs.threshold.network, firo.org, kucoin.com, www.kucoin.com, www.mexc.com, medium.com, ooki.gitbook.io, tokeninsight.com, webdev.bittorrent.com
- **Reachability probes, by hand only:** api.binance.us, api.bybit.com, www.okx.com

## Research and checks run by hand

.github/scripts/cf_probe.py, .github/scripts/etoro_probe.py, .github/scripts/insights_probe.py, .github/workflows/data-probe.yml, .github/workflows/group-calibration.yml, .github/workflows/set-tests-answers.yml, .github/workflows/set-tests.yml, backtest.py, binance_compare.py, breaking_study.py, business_cycle.py, crash_playbook.py, crash_study.py, cycle_finder.py, recorder_probe.py, research_binance.py, research_coin_list.py, soundings_equity_prices.py, spread_sampler.py, trailing_stop.py, video/avatar_lab.py, video/fresh_check.js
