# Backlog

Agreed work that is not built yet, so nothing gets forgotten between sessions. Newest first.


- **1 Jan 2027, AGREED by Angus (H13):** coins too young for a long-window check are marked, not Unknown (Angus: "insufficient history at this time" or suchlike). Head-trader's rule: every stage reading a long window (10-month trend, relative strength, 52-week range, 200-day average); judged by the coin's real first trading day (a gap in our own data stays Unknown); the coin stays in the pool and never passes that stage (no funnel outcome changes); no since-listing stand-in; the date it can be read from is shown ("Not enough history yet: first traded ...; this check can be read from ..."); counted apart from Unknown and the 10% bar. Built in the funnel layer beside funnel_runner.not_applicable (signals_trend.py is certified); words.md line once the wording is settled. Open for Angus: tokenised equities out of the crypto funnels only (a pool change: waits for the 13:10 discussion).
- **1 Jan 2027, AGREED by Angus:** look into Databento (pay-as-you-go) for commodity futures. architecture-reviewer: a read-only probe may be built with four changes (no raw prices in public logs or artifacts; settlement arrival from the data's own timestamps; settlements, not daily bars, compared; the key only in the one step that calls Databento, no Supabase key beside it), script and workflow in the data map's by-hand files, data_map.used() to detect `import databento`; security-reviewer before it runs. Needs Angus: a Databento account, a low spending limit, the key as the GitHub secret DATABENTO_API_KEY. Step 2 only as ordered providers in the one existing loader, with compliance-advisor first on whether members seeing it counts as display.
- **1 Jan 2027, with step 2 (prices):** the trade ticket shows 1234.56 as "1,235" and 1.1735 as "1.174" but sends the full figure: show what is sent. And text that can't be read as a number ("64.250.5") must empty the value, not keep the last one.
- **1 Jan 2027, NOT AGREED, UNDER DISCUSSION (Angus 13:10: "We need to discuss this much more. The barrier for changes to our existing model must be very high"). Change nothing in signals, Groups, Sets or funnel rules meanwhile. Five more reviewers also say no new signal or setting. First view (head-trader and Claude):** "strongest fifth / tenth" in whole_trade.md section A would be relative strength with a tighter
  cut-off and buys later. Waiting for Angus's yes to drop it, and to make this the entry test for any new signal (one "no" keeps it out): 1. dated past trades, winners and losers, show what is lost without it; 2. a Set, then a setting,
  then an extra figure on an existing signal are ruled out in that order; 3. independent evidence holds after costs in our markets; 4. it differs from every existing signal at least one time in five; 5. its data is dated as known at the time and a
  failure is seen; 6. it has a family, name, picture, short-side meaning and a named Set that uses it.
- **1 Jan 2027, AGREED by Angus (11:11):** fix the six faults found by the trader panel; funnels and today's Candidates come before the planning ticket; no emails to data suppliers yet ("We are not commercially launched").
- **1 Jan 2027, AGREED by Angus (13:10):** all our provided funnels must work. All seven swing and long-term ones run for everyone, long and short; the three day funnels last; forex and commodities when they have price history.
- **1 Jan 2027, from the panel:** Fibonacci with 3 orders chosen can give one order with no reason shown.
- **1 Jan 2027:** watchlist_names.py:70 (the job that fills in coin names) still writes a whole crypto watchlist back; an asset added in that same second could be lost. Use watchlist_set.
- **28 Dec 2026, funnel descriptions are English only:** the "about" line on the 11 provided funnels (funnel_editor.ABOUT, built from
  provided.FUNNELS and its notes) isn't in the 11 language files. Register it with i18n_terms and translate when the funnel list is settled.
- **28 Dec 2026, AGREED by Angus (21:12):** Crypto breakout buys without the 10-month market check; shorts keep it (built the same day). For George, on
  paper first: new crypto buys at half size while Bitcoin is below its 10-month average (untested; not shown to members, who see facts only).
- **28 Dec 2026, 21:45, ORDER OF WORK (Angus):** 1. finish the swing and long-term funnels, long and short; 2. agree any signals or Sets they still need, and build them;
  3. agree the plan for George, then build him; 4. day trading, right at the end ("for sure the most difficult"). Don't bring day-trading work forward.
  Working page for steps 1 to 3: docs/design/whole_trade.md (draft, 29 Dec; the short funnel list alone was rejected 28 Dec 23:54).
- **Swing safety exit at 2 daily ranges (AGREED 29 Dec 01:33): built on work/rolls, not live yet.** Ticket and Pro chart ladder share one rule; exact wording in docs/design/whole_trade.md. Goes live only when Angus names the push.
- **PARKED until step 4:** "Index day trend" for FFS. Designed 28 Dec, not built, building refused for now (docs/design/index_day_trend.md).
## DONE 27 Dec: "Shore Leave", the weekly commodities and currencies video (Angus, 23-24 Dec 2026)
Sundays; the daily video doesn't cover these markets. The mock-up was dated 27 Dec, but the work stopped on 24 Dec for the data fixes.
- **Done:** the eight crew members' quayside clips (video/avatar_lab/shore_library.json; reports branch run 51276787901), the lamp flicker and
  calm freeze frames (video/shore/*.py), the mahogany-and-brass design (video/shore/design/, sample numbers).
- **Done 27 Dec:** the first video posted (YouTube, Telegram, X); its own tab beside the daily video in the app and on the website (video/shore.json).
- **Done 27 Dec:** starts by itself every Sunday from 15:00 Bangkok and posts once its figures match the market (Angus: "Just post automatically"); files over eight weeks old removed; a SHORE LEAVE line in the admin check.
- **Also:** the fast funnels' help text says "the top 100 coins" (funnel_editor.py, help_topics.py); true only before 19 Dec.
- **Rules from 27 Dec (register V1-V7):** code writes every sentence made of figures; the figures are checked before it can be posted.
- Presenter chances: the same Admin sliders as the daily video.
- **By hand:** weekly-video.yml without "post" only saves the video on the reports branch to look at; "publish" with that folder, then
  social-post.yml day shore-<date> with claim, posts it.

## MOCK-UP WITH ANGUS: George's page and the ranking step in funnels (27 Dec 2026)
**Start any George page work from the agreed design:** "AI Analyst mock-up" (GeorgeSimple, https://claude.ai/artifact/A15CNKHUzceQXiF1iKfvAh) and
"How the money moves" below. On 27 Dec Claude drew a page from the 25 Dec money plan instead (a row per strategy, paper accounts mixed in); Angus
rejected it. His rules, 27 Dec: the funnels surface the opportunities into ONE top row (no row per funnel); positions that need action are the row
below; the Sankey in the middle; ideas come only from our funnels, built from our Sets; no paper or demo account on this page.
Redrawn the same evening: https://claude.ai/artifact/GBbj9UAZSw7edhzDr48o37 (source docs/design/drafts/george_page), with Angus.
- **The funnels, the order of ideas and the check on positions: docs/design/funnels_and_positions.md (28 Dec), the only page on them;** for Angus to agree. It replaces the "Keep the
  strongest" step, the "company news" Set and the five-question checklist discussed on 27 Dec. The mock-up still shows the old ones: funnel names, ranking table, "1st of 220", and
  positions judged by the Sets that got them in; redraw it from the page once agreed.
- **Plan = the Trade page's own module (Angus, 27 Dec, 22:33):** an opened idea shows the real TicketChart on lib/ticket.js plan(), filled in with George's
  ladder and draggable there; Execute opens one short check (orders, exit, loss), then Confirm sends. No separate set-up page; "Open the full ticket" stays for the rest.
- Later, not agreed: save Yahoo's earnings-estimate revisions daily (history can't be recovered later).
- **Faults in the live Trade chart found by the UI review (27 Dec), to fix there too:** on a phone the page can scroll and cancel a drag (non-passive touchstart fixes it, tested in
  the mock-up); order 2 can be dragged past order 1; the price labels are only about 15px tall and close together.
- **Rules it follows:** Position ideas have no target, only a trailing exit; day ideas half at 1.5R and half at 3R; an idea that doesn't fit the cash or
  the 5% total risk limit (trade.md section 5) can't be ticked, with the reason.
- Hold, Trend, Panic buying, Overreaction and Coin unlocks are off this page; any of them comes back only as signals, then Sets, then a funnel.

## AGREED (design first): how George tries to make money (Angus, 25 Dec 2026: "document some additional extensions to our engine to allow for my ideas")
Full design, evidence and sources: the Claude Doc "How George tries to make money"
(https://claude.ai/artifact/B3hYXVwKgyt722MyBUkELc). Trader- and quant-reviewed 25 Dec; both rejected the first draft and their
corrections are in it. **Angus, 25 Dec 2026:** accepts the split and its worst case (about -35% in a 2008); reading his own
trades is allowed but is a late side job (mostly copy-trading losses). He rejected "decisions yearly" as too rigid, rightly.
**Agreed 26 Dec 2026:** the timetable, the forward-window exception and his three rules, written in
docs/research/george_forward_exception_2026-12-26.md (the rules there win over anything below). After the dividend switch; "Your calls" (with passes recorded) first.
- **Timetable (quant and trader reviews, 25 Dec):** positions and volatility sizing daily (Trend weekly with a buffer); faults stopped
  at once; one new paper entrant a month, new versions included, eight live at most (12 a year); pilot checked once, at 30 separate bets and
  6 months; more money, or a new version replacing an old one, from month 12 then quarterly to year 5, at 3.5 standard
  errors (new versions on the paired difference as well); Core reviewed yearly, for structural reasons only.
- **Stops:** agreed falls and any account-wide stop apply to the trading money only, never to Hold, Trend or Panic.
- Core: Hold, Trend, Panic buying (Angus's idea; policy, not provable). Paper: Overreaction (Angus's idea; no-news falls only), coin
  unlocks (first as a "don't buy" warning). "Your calls": his "obvious rebound" taps, locked in and scored.
- AI gathers facts, prosecutes ideas, executes and keeps books; it never decides whether a fall is an overreaction
  (published tests: its verdicts didn't predict rebounds).
- Conflicts with docs/design/trade.md to settle when agreed: the 10% fall that drops FFS to Autopilot applies to the trading
  money only, never to Hold, Trend or the Panic reserve.

## Share my trades: to confirm (built 21 Dec 2026, trader and security reviews)
- On the eToro demo (needs Angus's two-step sign-in), close part of a position and record which piece keeps the id and
  which gets a new one, and whether `openDateTime` (open positions) and `openTimestamp` (history) match to the minute.
  tradelog_share.py links pieces by asset, direction and open minute; confirm, then add the confirmed shape as a test.
- On a real leveraged eToro trade held overnight, check whether `netProfit` already takes off the overnight fees
  (`fees`). Until then the card says "on money in", not "after costs".
- Before MarketNavi places real trades (the order service, docs/design/trade.md), mark them and leave them out of
  shared trades (compliance review), and get the lawyer's sign-off before sharing opens beyond the beta.
- Known limits: two eToro positions in one asset and direction opened in the same minute count as one; a spot
  "bought more" post carries the sync's hour (the buy time isn't kept per lot); a withdrawal to a wallet posts nothing.

## PARKED: Edge Watch, continuous re-testing of Sets for George (Angus, 20 Dec 2026)
Brief and review findings: docs/research/edge_watch_brief_2026-12-20.md. Parked until after positions, Trade and
George; bear it in mind now: the trade ticket and George's ideas should record the Set and its status behind each
idea, the plan and the fills, written once. Needs Angus's named exception to the forward-window rule before building.

## Code tidying (agreed 20 Dec 2026)
- The classic (Streamlit) screens are gone, but their screen code is still mixed into about 15 shared files (the
  *_view.py files, funnel_editor, nda, advisor, help_guides, training_videos, ladder_helper...): about 400 lines of
  `st.` calls beside logic the new app uses. Remove a file's Streamlit parts when other work next touches it, with
  the full tests; not as a pass of its own (little gain, real risk to the shared logic).

## Releases (Angus, 20 Dec 2026)
- 2026.12.4 covers everything up to 20 Dec (rebuilt Canvas, map, Radar long/short, new readings, chart colours, video
  weather). The next named release comes when the new George and the trading pages are built, not before.
- Every release's socials (picture, carousel, release pack with Copy buttons, hashtags) are made by the one Social post
  run: the steps are in docs/workstreams/marketing.md, "Every release".

## Positions in the tables, watchlist and price alerts (Angus, 19 Dec 2026: "Yes to all"; trader-checked)
**Built 20 Dec 2026:** My positions mode with view counts, held badges, stop risk (past stop, partial stops, locked
profit), Open now side/price/total stop risk, price alerts (bell on Signals rows, Open now and the asset page; sheet
with chart; Alerts list; checked on each price pass; delivered as alerts). **Still to do:** the watchlist clean-up
(jobs read watchlist plus positions, then retire auto-add), the automatic position alerts (stop hit, ladder order,
forced close, nearing stop), dragging an alert line on the Pro chart, and a rolling 24-hour crypto move once hourly
prices are stored (big moves are measured from 00:00 UTC for now).
Mock-ups first (from the real pages, through the UI and trader reviews), after security-fixes and canvas-map merge.
- **My positions mode** (briefcase icon) on each market's Signals table, beside My Watchlist and Dynamic funnel: held
  assets with the member's chosen columns plus Long/short, Profit or loss %, At risk (loss if the stop is hit, as % of
  the account; red "No stop" when none) and Stop distance in daily moves (ATR). Days held, if shown, counts from the
  first buy and says so. Per market because the readings differ; the all-assets money view stays in Trade Log ›
  Open now, and each links to the other. Ties in with the 7 Dec "Positions tab" ideas below.
- **Open now fix:** add Long/short, and read profit, stop distance and the trend reading against it (a green
  "Up-trend" on a short is bad news).
- **Watchlist = what you choose to watch.** First make every job that reads "your assets" (alerts, digest,
  briefing, scans, dividend and insight alerts, Ripples) read watchlist plus positions, with no double alerts. Then
  retire "Add my open positions to my watchlist" and offer once: "Remove the N assets that were added
  automatically". Buying never removes from the watchlist, selling never adds; held rows show a briefcase marker.
- **Price alerts** (fix_plan item 14). Set from a bell on each table row (Signals tables, Open now), the asset page,
  or by dragging a line on the Pro chart; listed, edited and deleted in Alerts under a new "Price" kind.
  - A level; "rises to" or "falls to" worked out from the price when set; fires once then switches off (option:
    repeat, re-arming only after price moves back); optional note; the alert shows when it was set and the price
    then; very old alerts are flagged. One-tap suggested levels: nearest support/resistance, 1 and 2 daily moves.
  - Also "moves more than X% today".
  - Checked on each price pass against the high and low since the last check. Only assets the app already prices.
    Says which price it uses (ours, not the platform's). Shares: if price opened past the level, "opened below
    102.4", not "reached". Promise a speed per market only once timed runs are reliable (fix_plan item 2).
  - Automatic for positions, nothing to set: "Your stop was hit" with the fill price; "Nearing a ladder order";
    "Nearing the forced close" with leverage, only when the platform gives the figure. "Nearing your stop" is off by
    default (noisy, tempts widening stops); when on, it says "No action needed: your stop is on the platform."
  - Not instant and not protection: the stop resting on the platform protects the money. Existing alert channels
    and limits.

## Small UI fixes found in reviews (19 Dec 2026)
- One arrow style everywhere for menu paths: "Settings ›" (26 places) vs "Settings →" (19), e.g. Admin › Demo Lab.
- iPhone SE portrait: the Connect a platform strip runs 16 px past its card (Kraken), and the Journal tab bar cuts
  off "Review".
- Radar: a scan running your own Set shows the Set's name on the map strip but not what it's built from.
- Pro chart Ladder helper on phones: buttons 32 px, number boxes 38 px, the depth slider and "Show on chart" box 16 px
  (need 44 px). Also rename its "Stop" to "Safety exit" app-wide when the trade ticket is built (docs/design/trade.md).

## Canvas: the signal map as a strip along the bottom (Angus, 19 Dec 2026: "will transform the usability of Canvas")
Build after the settings-model release to main. Mock-up first, from the real Canvas page, through the UI reviewer.
- Source: docs/design/signal_map (build.py writes the map from the code; regenerate it at every release).
- Desktop and wider screens: a strip along the bottom of every Canvas section. Collapsed, a thin bar shows the
  selected item's chain on one line (signal → Group → Set → funnel). Drag it taller to see the chain with its
  neighbours; a button opens the whole map. Remembers open/closed per member.
- Kept in step both ways: opening a Group, Set, funnel or Radar scan selects it on the map and traces its links;
  clicking a box on the map opens that item in Canvas. One shared "selected item"; a test fails if a Canvas editor
  doesn't report its selection.
- Phones: no strip; "Show on map" on each item opens a full-screen view of that item's chain, with Back.
- Bottom, not side: the map reads left to right, and the right side is taken by the AI side panel.
- Translations in the 11 languages. Ties in with "show Signals, Sets and funnels as pictures" below and with
  Angus's idea of building member Groups, Sets and funnels on the map later.

## Engine rebuild: signal fix groups (Angus, 13 Dec 2026)
Order: signals → Groups → Sets → test every Set for what it predicts → funnels → Soundings. Each group is written up
and approved by Angus before anything is changed.
- **Done 24 Dec 2026:** every Set tested once on 2021 to 29 Oct 2024: no edge found (docs/research/set_tests_outcome_2026-12-24.md).
  Each Set's card and Soundings now say what the tests show and don't show. Funnels are screens. No further studies whose
  outcome is known or that a few years can't settle (Angus, 24 Dec 2026).
- Group 3 (names and wording): `regime.state` is named **Regime (ADX)** (Angus, 13 Dec).
- Group 4 (duplicates and dead entries) also: Candle pressure's answers `in / out` become `up / down`, and any saved
  Set or Group using them is updated (Angus: "Yes, fix any affected sets"). And one name for the market-state idea
  everywhere: **Regime** (asset page "Market state", trade card, Pro ladder, help topics, "Regime evidence").
- Group 5 (missing signals) also: Money Flow Index (MFI), the volume-weighted RSI (Angus: "Ok").
- Left for the Sets step: "money flow" in set_cards.py, funnel_templates.py, funnel_editor.py; the training-video
  script c4-signals-on-chart says the Sonar shows "money flow".
- Raised by the quant reviewer, not yet proposed: service/crowding.py counts aggressive buying as making longs less
  crowded (weight 0.05), arguably backwards.
- Not yet on ta_core's percentile rule (they keep stored histories): the Tides (tides.py, tides_history.py) and the
  commodity drivers' positioning percentile (cf_drivers.py). Moving them needs a rebuild of their stored history.

- "Candles ago" answers read the look-back number (e.g. 50) when nothing was found, so a member's rule "50 or
  less" would count "none" as a hit (trader reviewer, 13 Dec). The editor stops N above the look-back; a rule at
  exactly the look-back should read "none" as No. Fix with the common answer words.

- Sets step (trader review, 13 Dec 2026): the 1-hour capitulation step 2 is an "any" rule, so the experimental Sonar
  dot build-up alone can trigger it: take that leg out or count it only together with the WaveTrend turn. Write the
  daily WaveTrend turn Set as two plain lines (turned up from oversold in the last 5 daily closes AND rising) instead of
  a sequence. The "confluence" Sets count one short-term momentum idea three times (Stoch RSI turn, WaveTrend turn,
  wave rising); rethink them. Re-run every Set touched by the phase 4 signal changes before showing results again.
- Signals: `direction` means "side of zero" in Candle pressure but "which way the line moves" in WaveTrend; one
  meaning per field name (trader review, 13 Dec 2026).
- Groups step: a member can't yet choose which score a signal gives a Group (the one MACD has two: the line for
  Trend, the histogram for Stretch); the editor uses the line. Add a score choice when the Groups step starts.
- Soundings step: the Volume-backed candle (score cut at -0.3 / +0.3) and the Stochastic's zone are new possible
  conditions; add them only after the quant and trader reviewers have seen the study design (the zone repeats the
  %K cuts).
- website/features.html still says "money flow" and "the Stochastic on OHLC4" (public site: change with Angus's
  approval).
- Upkeep (code review, 18 Dec 2026): `exchange_calendars` is pinned at 4.13.4 (requirements.txt and
  requirements-research.lock). One-off market closures (e.g. a day of mourning) only arrive in package updates, so a
  stale pin shows that day as "Prices missing" in Session levels. Bump it every quarter, as a self-heal routine item.
  Before the first bump (quant review, 18 Dec 2026): the certification hash covers our code, not package versions, so
  a bump would change Session levels while the record still reads "current". Add the `exchange_calendars` version to
  the certification hash, or make every bump re-run certification.
- Session levels evidence (quant review, 18 Dec 2026): `trading_day_start` is the first candle present, so missing
  opening candles shift it later. Work it out from the session table instead (exact and still safe). Certified file:
  do it with the next certification run.
- Outcome labels "Unknown", "Vetoed" and "Not used here" are stored in English in Group results (signal_groups/outcomes.py
  RESERVED); translate them where they are shown when the Groups page is rebuilt.

## Possible future developments (Angus, 13 Dec 2026)
- **Groups that scale one reading by another** (multiplying). Useful for: volume-weighted moves, trusting trend
  readings more when Regime (ADX) says trending (the old "adaptive" weights), and shrinking a reading when its data
  is thin. Trader reviewer: only ever "scale by a 0-to-1 strength", never multiply two directional scores (bearish x
  bearish would read bullish); regime-scaled weights are the easiest to overfit, so they need a reviewed study first.
- **Chaikin Money Flow instead of the Volume-backed candle in the Flow reading** (trader reviewer): one candle is a
  noisy input (one odd day swings half of Flow); CMF measures the same idea over 20 candles. This changes Flow, so
  it is a study for the quant and trader reviewers, not a tidy-up.

## Before paid plans go live (security review, 12 Dec 2026)

- The database never checks plan limits: funnel_save allows 12 funnels on every plan, and neither it nor the funnel
  runner checks that a funnel's signals are within the owner's plan (only the app does). Add a check against
  user_plans inside funnel_save (or the runner) before billing starts.
- After a funnel's market changes, the old market's rows stay in funnel_coins at the old version: delete them on a
  market change.

## Trade and George
All agreed Trade and George design now lives in one place: docs/design/trade.md (19 Dec 2026). It replaces the
George and AI-analyst sections that were here (10 Dec 2026), which are folded into it.
- Still to settle outside that file: George as a character (a cheeky robot; space-autopilot story vs the crew at sea;
  paid artwork shown to Angus first), in the marketing workstream.
- **Trade ticket M1 built (21 Dec 2026), plan only.** Left from the approved mock-up, to add after orders work:
  the "Sets on this chart" insight; the against-the-trend detail (weekly chart, Tide); the swing marker on the chart;
  on Manage, the Insights panel, the take profit 1 row and order status rows with Cancel, the faint plan lines.
  Not counted yet: eToro spreads and CFD overnight fees (shares, forex, commodities, shorts). eToro's 10% crypto
  safety-exit rule and whether it is measured from each order's price: confirm on the demo (the ticket takes the
  stricter reading meanwhile).
- **Ticket on the eToro demo built (21 Dec 2026):** send, move closer, close all or part, cancel; demo trades in
  the Trade log's own "eToro demo" tab (demo tables, never in real results). Still to do: a purpose, plan and notes
  for demo trades (with the ticket's own write-once plan record); the demo tab for a member with no real platform;
  the first demo tests to settle eToro's behaviour (10% crypto stop rule, how a stop attaches to an MIT order, MIT
  above the price, a fill past the stop, whether free cash leaves out waiting orders, partial-close minimums).
  Upkeep: a column added to trade_round_trips must be added to demo_round_trips too.
- **Day trades in the ticket (agreed for later, 21 Dec 2026).** "Day" stays greyed out until: intraday prices in
  the app, a signal that tests well on them after costs (research, reviewed as usual), and a low-fee platform with
  order sending on (eToro's ~2% crypto round trip and 10% closest safety exit rule out day trades there). Start
  only after swing trades on the ticket are proven with real money.
- The AI analyst that builds Sets and funnels for a member (Angus and Drew, 10 Dec): an idea, not agreed in detail.
  It would write Sets and funnels the editors already check, test each before offering it, need the member's OK to
  deploy, and cost an AI call per build (limit by plan).

## Ideas: simpler Help, training courses, certification and badges (10 Dec 2026, Angus)

Recorded as ideas, not yet agreed in detail. Mock-ups first, as always.

- **Simplify the Help.** Embed screenshots and the training videos in the topics, and split each topic into tabs so
  it's easier to digest.
- **Training courses** by topic (for example Canvas, Charts, Tides, the Journal), built from the videos and help.
- **Certification by topic**: a short check at the end of each course. Passing gives a **badge** on the member's
  profile, at **levels 1 → 2 → 3**.
- **Moderator status** can come with the top levels.
- **Plans unlock course levels**: courses cost nothing extra, they are part of the subscription. Level 1 courses come
  with the lower plans, and the advanced levels with the higher tiers; **Elite gives all the courses**.
- **Training & Certification as a top-level item** in the app's menu (beside Snapshot, Canvas, Journal…). Its page
  shows the member's subscription position and journey (their plan, what the next plan adds) together with their
  training and certification status and progress (courses done, badges, levels, certificates and their expiry).
- **A certification exam** for each level: online, multiple choice and similar question types.
- **A PDF certificate** for each pass, certifying the member reached a level in a topic (e.g. "Elite level in xyz"),
  **valid for 3 years**. **Badges** show against their name in the app.
- **Over time, general trading courses** beyond how to use the app: the things people learning to trade need (for
  example Fibonacci levels), ideally shown with the app's own charts and signals.
- **Certification earns a benefit**, such as a discount on the subscription.
- **The shape (Angus, 10 Dec 2026):** courses are recommended at each plan level, to help members get the most out of
  the system at their level. Passing gives a certificate, a badge and a **discount on the next level's
  subscription**. Possibly a short course and test each year to keep the certification and so the discount for the
  next year. **No friction on renewal**: renewal must never wait on a course or test.
- **Courses as a tree**, a bit like Ripples: the network of courses and videos is shown above and the chosen video
  plays below, so a member can move through the courses along the tree.
- **Built 10 Dec 2026: the training voyage** (Help › Training videos, pages/help/Voyage.jsx, voyage.js, lib/training.js).
  Every video is a stop on one route, grouped by series; done stops are ticked (saved in the account's settings,
  `training_done`, as "<kind>:<id>"). Stops have a **kind**, so other objects can join the route later.
- **Next (Angus, 10 Dec 2026, for later, not now): quizzes on the route.** A short quiz at the end of each leg
  (kind "quiz"), and an **award** in the app when the training is complete (kind "award": a badge on the profile).
  **Certification needs more**: the member has to *do* things in the app (kind "task", checked from what they did,
  e.g. "build a Set", "run a Radar Scan"). Plan: quiz questions kept in a file beside voyage.js, translated like the
  rest; a pass saved as "quiz:<leg>"; tasks checked by the app from the member's own data, never self-ticked.
- Upkeep to weigh (Claude's note): the help screenshots and course checks go out of date whenever a screen changes,
  so take them automatically, as the training videos are recorded, rather than by hand. A moderator role needs
  moderation tools and rules: what moderators can do, and who checks them.

## Parked, VERY IMPORTANT usability project: show Signals, Sets and funnels as pictures (7 Dec 2026, Angus)

- Today Signals, Sets and funnels are described in words. Lead with a graphical display that a newer member can read
  at a glance (what each stage looks for, on which candles, and how close each asset is), and keep the exact
  rules, fields and thresholds "round the back", in the parked Expert mode below (or a "Details" flip).
- Start after the fast funnels, the news signal and the liquidation work are done. Mock-ups first, as always.
- Angus's picture of it (7 Dec 2026, by voice): on the left where the Signals and Sets are listed, a GRID of simple
  pictures instead of a list of words: a small shaded chart with an overlay of what the item looks for (a trend
  reversal drawn on the chart, a wick through a band for a sweep, a break through a line); news shown as something
  like a newspaper. An eye icon on each tile opens today's detail (rule, fields, thresholds). The variants and options
  stay behind the eye.
- Agreed approach: the app draws each tile from the Set itself (its signals, rule and timeframes), never by hand, so
  new Sets get tiles for free and they can't drift out of date. A Set = its signals' tiles joined by "and"/"or", with
  the timeframe as a badge; green for long, red for short, mirror versions as one tile with a flip.
- Ideas to explore then: each Set as a small picture of its rule (a chart sketch per condition); a funnel drawn as its
  stages with the timeframe and a mini picture each (the funnel view's shape as the main editor); "how close" bars per
  asset per condition.

## Training videos: inventory (7 Dec 2026) and what's missing

The new app has 33 videos (training_videos.APP_SERIES, recorded 5-6 Dec 2026): Getting started 4, Ripples 4,
Journal 3, One asset 5, Charts 4, The markets 4, Canvas 6, Around the app 3. The classic site had 32
(training_videos.SERIES; their files were deleted). Classic topics with no new-app video yet:

- **PARKED: Worked examples** (classic w1-w4: Trend with volume behind it, Overextended rally, Breakout with
  volume, Breakout fading: a THEN box). One recognisable setup each, built and scanned from start to finish. Redo
  them, and add worked examples for funnels (none existed; e.g. copying a fast funnel and reading its news
  lights), AFTER the parked picture-grid redesign of Signals, Sets and funnels (above), so they show the new screens.
- **Reading the evidence** (classic 06-08: the provided library, a Set's answer on every past day, what followed
  its Yes): v3 Signal Sets only touches it. Same timing as the worked examples.
- **Day one walk-throughs** (classic d2-d5: make your first Group, Set, scan, funnel): the Canvas videos show each
  page but don't build one from scratch. Same timing.
- **Charts: planning an entry, and from the chart to your signals** (classic c5, c6): c4 shows ladders but not the
  plan or "make a Set from the chart".

New-app videos now out of date:
- **v5 Funnels**: no fast funnels, news rings, +N or the 15-minute checks (7 Dec 2026). Re-record when the
  funnel visuals settle (also part of the picture-grid redesign).
- **j3 The Trade log** says "Binance, Coinbase and eToro"; Kraken was added on 6 Dec 2026. One-line narration
  change and re-record.

Fixed on 7 Dec 2026: the new app's Help no longer shows the classic "🎬 Worked examples" and "🎬 Reading the
evidence" headings, which named videos it doesn't have.

## Trade: the trade flows board (agreed direction 6 Dec 2026, Angus)

- A new top-level menu item **Trade**, to the LEFT of Journal.
- The page is the process-flow board in the "Trade plan workflow" design (artboards 4 and 5): one row per idea
  (candidate → Context → Plan → Check → Size & risk → Approve → Send to the platforms that can trade it), each step
  done / your turn / waiting (says what for) / stopped; Potential trades inbox; Open positions rows to a close.
- Still open (Angus "not sure of everything yet"): whether the old step-tab plan builder becomes the step detail;
  stopped = archived (proposed, so the Journal can show what happened after passing); a per-playbook cap on open flows;
  a hand-kept list of what each platform can trade.
- Journal stays day-based; Trade is per trade, from candidate to its final close.


### Positions tab: ideas agreed 7 Dec 2026 (moved here from the Daily log; the Daily log stays a simple record)
- Each position as a small dashboard: value and profit/loss (at that close, dated), a 7-day sparkline, day change,
  days held, the reading and news light, and plan status (distance to stop and target, past the planned exit date);
  "Add a plan" when there is none.
- Sorted by "worth a look" first, then size; switch to Size, Profit/loss or Name.
- "Worth a look" flags with the reason in plain words: below (or within 2% of) your stop; past your planned exit
  date; the reading against the position (Trending down on a long); most of the gain given back (e.g. -45% from its
  high); news against it (caution light); no plan on a large position. Facts against the member's own plan and our
  readings, never "sell" or "close" (not personal advice). They feed the Positions workflow's "best close" steps.
- A summary line: "16 open · $3,420 in total · -12% overall · 5 worth a look".
- Watchlist side: a chip when the asset holds a stage of one of your funnels or is a Candidate, with its news light.
- Upkeep: all from data already loaded (Trade log positions, readings, news, plans) plus one read of 7-day closes.
## Parked: KuCoin (7 Dec 2026, Angus has an account)

- Parked by Angus: "better to focus on more popular and stable platforms". KuCoin Thailand (ERX) was suspended by the
  Thai SEC in Jan 2026; KuCoin ended that partnership in Apr 2026. Revisit only if its Thai status settles.
- When revisited: read-only like Kraken (key, secret and passphrase); trade history comes 7 days at a time
  (/api/v1/hf/fills), so a year is read gradually; likely needs the Singapore relay (KuCoin left the US).

## Parked: an "Expert mode" for the UI (6 Dec 2026, Angus)

- A display option that hides the many paragraphs of explanation and description across the app, leaving only a
  one-line summary where one is needed. The full text stays for newer members (the default) and on hover or a "?".
  Parked: come back to it after the trade plan workflow.

## Checks to repair (18 Nov 2026)

- Three browser checks in the v2 CI fail since the "Lattice simplified" families: the Lattice editor check (looks for
  the old "Add Stochastic %K" button), Lattice inside Streamlit, and the training-video / Advisor windows. Not caused by
  Tides (same failures on the run before). Update the scripts to the family → signal → variant lists.

## AI Navigator with tools, and an Elite "research desk" (19 Nov 2026)

Why the Navigator feels weaker than the development assistant: it answers in one go (one question, one reply) from
the help text and the screen, on a mid-size model (claude-sonnet-5-5). It cannot look at real readings, test what it
suggests, or check its own work. The difference is mostly the loop (look, try, check, adjust), not the model.

Plan: give it tools that the app runs, so it works only through the app's own building blocks and rules.
1. Read tools (all tiers, now): list signals, Groups and Sets; an asset's current readings; a Set's answer now and its
   past answers; Tides; Soundings results. Cheap: a few extra calls per question, with the long system prompt cached.
2. Build tools (all tiers, now): draft a Group or Set and open it in the editor (like Soundings' Open as Set). Nothing
   is saved without the user's click.
3. Test tools (Elite, later): run What followed or a Soundings-style study on chosen assets and years as a background
   job, results back in the chat; bigger model and a longer thinking budget; a monthly allowance per user.
4. Optional, later: a hosted sandbox where it can run its own analysis code on the app's data.
Guardrails in the tools themselves: the protected hold-out (from 30 Oct 2024) can't be read, no trading or posting,
each user sees only their own data, a usage budget per user.
Cost estimate (to check against Anthropic's price list before setting limits): a question today is about 21k tokens of
system prompt (cached) plus the answer, a few US cents; with tools, 2 to 4 calls per question, roughly 1.5 to 2 times
today. The Elite desk (bigger model, many steps) could be tens to hundreds of times a Navigator question.

## Soundings: combining the ✅ rise results (on hold, 19 Nov 2026)

- The three ✅ rise results on 100 coins mostly fire on different days (15-28% overlap). A rise followed: none held
  0.86-0.90× usual; any 1: 1.52× (search) / 1.32× (later); any 2: 1.58× / 1.57×; all 3: 2.02× on 141 closes / 1.58×
  on 95 closes (too few to tell 2 from 3 yet). Idea: provided Sets "Rise setups: all 3 agree" and "2 of 3 agree".
  Parked while thinking about how traders would use it to prepare trades. The protected period from Oct 2024 is the
  fair test of the combination (the three were chosen on 2023-24).

## Soundings: next steps (first run 18 Nov 2026)

- **Soundings chart** (Angus's idea, 18 Nov 2026): a coin's price across the top with the timeline under it, and
  below it one row per signal reading or Set, each showing when it fired, lined up with the price; rises and falls
  marked on the price. Built from the saved readings tables (about 5 MB for 25 coins), so it draws instantly.
- Open a pattern as a Set (and so as a scan or funnel stage); ask the AI Navigator about a pattern.
- More coins (survivorship: today's coins only), equities, 4-hour candles, the move definition as a choice.
- Calibrate the lift test's variance factor on synthetic markets (KAPPA 1.2 is borrowed from the research tests).

## "When it turned No" study (asked 18 Nov 2026, for later)

What followed only studies fresh Yes moments against ordinary No days. Add a second study beside it: fresh No moments
(a No after several Yes candles in a row) against days the Set stayed Yes, to show whether the move tends to fade once
a Set switches off (a possible exit cue). Same machinery and honesty rules as What followed (`what_followed.py`):
comparable days, calendar-block resampling, Holm correction, consistency checks, and every window ending before the
protected hold-out (30 Oct 2024). Needs one calibration run (as `what_followed_calibrate.py`) before any verdict is
shown. Shown as a second line under each Set's What followed. Expect many "No clear difference" results.

## Plan agreed 15 Nov 2026: remaining product work and the road to a commercial launch

Suggested order: Strategies step 2 spec and build (Claude) while the owner starts the slow outside steps (legal
entity, Paddle); a data-licence review alongside; then tiers and payments, hardening, and the beta roll-out.

**Product**
1. **Strategies, step 2: tracked plans.** Entry (a Set or sequence), ladder in, exits and ladder out, in typical
   moves and shares of the plan (never money); each watched asset moves Watching → Armed → Building in → Managing →
   Done with alerts at each step; the ladder drawn on the chart. First: a short build spec for review by the owner,
   Drew and the three AIs. Step 1 (sequences in Sets) was built 9 Nov; step 3 (plan studies, same honesty rules as
   What followed) follows. Design: `docs/research/strategies_brief_2026-11-09.md`.
2. **Smaller open items:** "tell me when Armed" alert for sequences; signal families in the Lattice picker; more
   chart shapes (candle patterns, triangles, wedges, flags; head and shoulders, double tops/bottoms and crosses are
   done); Tides readings in Sets and funnels; the monthly macro-calendar check; funnel studies; Drew's oscillator
   settings; OKX perpetuals (all detailed below).
3. **Housekeeping:** email service (proper SMTP for Supabase auth mail, e.g. Resend: the built-in sender allows only
   a few mails an hour); a test login for Claude (the owner's Google account, a normal user, signed in once in the
   desktop app's built-in browser); training videos for the rest of the site (extend the video demo page); translate
   "Max pain" and "0 matches" (left for now).

**Commercial track** (some steps wait on outside parties, so start early)
Decided 17 Nov 2026 (tiers document "Angstrom Signals: membership tiers proposal", Rollout section): build the tiers
and connect Paddle (sandbox only) now, but charge nobody yet: an invite-only free beta, then possibly a free public
launch with the AI Navigator capped per user, then tiers and payments as the user base grows. Show the tiers from the
start with paid features marked "free during the beta". The data-licence review is needed before any public launch,
not only before payments. All four tiers launch together; limits and names live in the database, editable in Admin.
1. **Legal entity:** Paddle, the final NDA, terms and privacy pages all need the company's legal name.
2. **Paddle:** merchant of record (collects sales tax and VAT worldwide). Approval can take days to weeks and needs
   a live website with pricing, terms and a refund policy. The owner signs up; Claude prepares the website pages.
3. **Data licences (important):** Yahoo Finance (via yfinance) does not allow commercial use. Before taking money,
   review every source's licence and plan licensed replacements, with options and costs for the owner's approval.
   Include (Angus, 14 Dec 2026): a commercial source for upcoming earnings dates (Yahoo, Finnhub free and Alpha
   Vantage free are personal use only; SEC filings cover past dates only), and the option of buying share price
   history that includes companies that left the index (survivorship-free), for a decision before commercialisation.
4. **Membership tiers in the app:** turn the planned free + 2–3 paid tiers into concrete limits, add a plan per
   account with feature checks, then connect Paddle so payments switch tiers automatically.
5. **Beta roll-out:** the invite flow exists (request form, Drew's approval, NDA); still needed: the final NDA,
   the email service, a welcome / onboarding path for testers, and the videos.
6. **Before outsiders arrive:** make the GitHub repo private (check the effect on free GitHub Actions minutes),
   database backups, and error alerts.

## Forex and commodities (proposed by Drew; ChatGPT and Claude views, 15 Nov 2026)

Idea: add currencies (EUR/USD, GBP/USD, USD/JPY, USD/CHF, AUD/USD, USD/CAD, NZD/USD; later EUR/GBP, EUR/JPY) and
commodities (gold, silver, WTI and Brent crude, copper, natural gas; agricultural later) to Angstrom, as an
extension of the existing engine (Signals → Groups → Sets → Prism → Funnels), not as separate systems. ChatGPT
supports it: broader market understanding, cross-market research, wider commercial audience; start with a small
list; decide data sources and licences first; don't let it displace beta readiness or the data-licence review.

Claude's view (agrees, and adds):
1. **Bigger than two more tables.** The app is built for exactly two markets: 109 crypto-or-equity checks across
   44 files (tables, funnels, data, charts, alerts, studies). Full support means turning that into a list of markets,
   each declaring its data source, trading hours, candle sizes and whether volume means anything. Weeks of work,
   worth doing once and properly.
2. **A cheap first step gives most of the research value.** Gold, oil, copper and the dollar index are already
   fetched daily for Tides, and Sets can already read a second, pinned asset (as in "Coinbase leads Bitcoin"). Make
   key commodities and currency pairs usable as conditions in Groups and Sets ("Bitcoin's trend when gold is
   rising") without new tables; fits the backlog item "Tides readings in Sets and funnels".
3. **Licensing applies today.** Tides takes gold and oil from Yahoo futures (GC=F, CL=F, HG=F, DX-Y.NYB), under the
   same no-commercial-use terms as Yahoo equities: the data-licence review must cover them. Free reference rates
   (e.g. European Central Bank daily currency rates) suit context but are daily only; licensed intraday currencies
   and commodities come from paid providers (to be researched and priced for the owner's approval).
4. **Market differences.** Forex trades 24 hours, 5 days a week, with the daily close conventionally at 5pm New
   York (not midnight UTC), which every daily signal and study depends on. Commodity futures roll between contracts,
   creating false jumps unless the series is stitched properly. Missing volume already shows as Unknown, never zero.
5. **Upside:** long, clean daily histories, good for honest studies.

Suggested order: add these sources to the data-licence review now; after Strategies step 2, make key commodities
and currency pairs usable as conditions in Groups, Sets and Tides; decide on full Forex and Commodities tables only
once it is clear whether users want to trade them directly. Open question for the owner and Drew (ChatGPT's): are
these markets to trade, or context for crypto and equities? A practical test: does Drew trade gold, oil or
currencies himself, or watch them to judge crypto and equities?

## Stock indices for equity funnels (Drew's idea, 16 Nov 2026)

Drew: traders tend to focus on one market or index (he named the Dow, Nasdaq, FTSE and DAX), so a single S&P 500
pool for equity funnels could be improved. Today every equity funnel starts from the S&P 500 with a quality gate
(price, dollar volume, about 3 years of history; `equity_universe.py`). Two development approaches:

1. **Quick: choose the US index per funnel** (do soon). Let a funnel's pool be S&P 500, Nasdaq-100 or Dow 30. The Dow
   is almost entirely inside the S&P 500 and the Nasdaq-100 mostly is, so the data source (Yahoo), New York trading
   hours and signals stay as they are; funnels already have a "pool" setting for this. Work: the two extra member
   lists in the equity universe job (plus the few Nasdaq-100 members outside the S&P 500 through the same quality
   gate), and an index picker in the funnel editor.
2. **Bigger: indices outside the US** (FTSE 100, DAX; possibly Nikkei 225 or others later), built together with the
   markets work in "Forex and commodities" (turning the two built-in markets into a list of markets, each with its own
   hours and data source), after the data-licence review. Needs per exchange: its own trading calendar (opening hours,
   holidays, closing time; funnels currently work out closes on New York hours only), price units (London quotes in
   pence), Yahoo ticker endings (.L, .DE …), and licensing: exchange data is often licensed separately, and index
   member lists belong to the index providers (S&P, FTSE Russell, STOXX); Wikipedia lists are fine for development but
   need checking for a paid product.

Open: ask Drew which indices matter most to him.

**Decided 15 Nov 2026:** ready-made (provided) Groups, Sets and funnels keep their English names in every language;
users who copy one can rename it in their own language.

## Tides

- **Monthly macro-calendar check** (agreed 12 Nov 2026, after Drew's feedback). A GitHub job once a month reads
  the official BLS schedules (CPI, jobs, PPI) and the Fed's meeting calendar, compares them with
  `macro_calendar.py`, and sends the admin a notification listing any difference, or a warning when fewer than six
  months of dates remain. One-click accept; dates are never changed silently. The calendar runs to December 2027,
  so the 2028 dates must be added during 2027.
- Tide signals in Lattice (Tide, Sea state, storm warning as conditions in Sets and funnels).
- Expected vs actual for each release (needs a forecast source; consensus data may need a licence).
- After Drew's review: crypto rotation measures he watches; real rates as a candidate current.

## Other

- Funnel studies (how past Candidates did afterwards, on development data only).
- Drew's exact oscillator settings against the published defaults (needs a certification run).
- OKX perpetuals as a futures source (funding and open interest for more coins).
- Funnel and Tides training videos: published 12 Nov 2026 (f1-funnels, t1-tides).
- Chart shapes as signals (asked 14 Nov 2026): find the common trading patterns in the candles by code, one
  signal family with a picker (like Sonar markers), each read as "candles ago" so Sets, funnels and notifications
  can use them: head and shoulders (and inverse), double top and bottom, triangles, wedges, flags, channels,
  well-known average crosses (golden and death cross), and candle patterns (engulfing, hammer, doji). Draw each found
  shape on the chart with a hover explanation. Built on the confirmed swing points the structure signals already
  use, so a shape is only reported once it is complete (no peeking ahead), then certified and tested on history
  like every other signal. Start with the few Drew actually uses.
- Signal families in the Lattice picker (agreed 14 Nov 2026): show about 15 families instead of 42 signals
  (Stochastics, Moving averages, Money flow, Divergence, Sonar, Positioning, ...), each with a variant picker and a
  one-line "which one when". Done in the editor only: signal ids, saved Groups and Sets, history replays and the
  certification stay as they are.

## Done (15 Nov 2026)

- Multi-language app: 12 languages live (English, Thai, Spanish, Portuguese (Brazil), German, French, Turkish,
  Vietnamese, Indonesian, Japanese, Korean, Chinese (Simplified)); AI sentiment text in the languages accounts use;
  a test requires every live language to be complete.

## Done (12 Nov 2026)

- Event markers on the price chart (Fed, CPI, jobs), with a toggle remembered per account.
- Settings → 🤖 AI choices: the AI Navigator per person; news sentiment app-wide by an admin
  (sql/2026-11-25_app_settings.sql); a walkthrough for adding keys as Render and GitHub secrets.

## Non-US share trading hours (found 16 Nov 2026)

chart_data.build_candles gives daily share candles New York's hours (09:30-16:00) in the exchange's own time zone
whenever Yahoo's daily metadata has no trading period, as it does for SIE.DE (Xetra really trades 09:00-17:30
Berlin). So a European share's day counts as finished at 16:00 local while it still trades for 90 minutes, and Sets
and funnels can read a part-day candle as closed. Fix: a table of regular hours by exchange time zone (Frankfurt,
London, Paris, Amsterdam, Tokyo, Hong Kong, …), New York's only for US zones. chart_data.py is in the replay
certification hash, so the change needs replay_certify.py re-run and certification.json committed with it.
Also: SIE.DE has no stored logo. Share logos come from Finnhub's company profile (stock_logo_url), whose free tier
mostly covers US listings; a fallback source for European shares would fill these.

## Sonar trend triangles: earlier (for the next session with Drew, raised 20 Nov 2026)

Drew finds the trend-turn triangles (EMA 11 crossing EMA 15, the open-source Cipher A formula) late: on Bitcoin daily
they print a median of 7 candles after the swing low or high (4 to 9). Idea: print them about 2 candles earlier,
e.g. a faster pair (EMA 5 / 11) or a turn of the fast average's slope, as an option beside the current rule. Bring
a side-by-side with his TradingView Cipher A (same coin, timeframe and date) to see whether the paid version uses a
faster rule. Markers already show (faded) on the forming candle since 20 Nov. sonar.markers is certified: a new rule
is a new parameter (default unchanged) or a new version, with a certification run.

## Daily forecast video: colours must follow meaning (20 Nov 2026)

Every up/down colour in the video must say good (green) or bad (red) for that metric, not just the sign of the move:
a rising fear index (VIX) is red. Done for the currents tiles (daily_video.INVERSE_WORDS, forecast.html cls()); check
any new tile against this. Still to do before publishing: the opening and closing sequence with the new brand once
the domain is registered, trimming to 90 seconds, and the daily schedule with an emailed copy to post.

### Navigator clips: hands clip through the wheel (21 Nov 2026)
- In the Navigator's clips (white uniform, mate_b_1) her hands go through the ship's wheel as she turns it. Kept for
  now (decided 21 Nov 2026). When redone: start from a picture with her hands off the wheel (or the wheel out of frame),
  the way King Neptune's trident was taken out, then run her 26 lines again (about $5 on the standard model).

### Daily video: intro and outro after the rebrand (21 Nov 2026)
- After the MarketNavi migration: a short opening and closing sequence with the new name, logo and copyright line
  (brand.py holds the name and logos; brand.SHOW_IN_VIDEO switches the branding on). Then the YouTube upload (wide
  as a video, tall as a Short) and the app playing from YouTube, keeping only the newest copy in our storage.

### Blooper reels (idea, 22 Nov 2026)
- Occasional "blooper" videos where everything goes wrong for the crew (fluffed lines, the wheel spinning, charts
  falling over), each ending with the reveal that the ship's cat caused it all, and the cat winking at the camera.
  For social media, after all the channels are connected. Kept clean and classy, like the rest of the crew.
- Also occasional surprise moments inside a normal forecast: a cat screech as it shoots past the presenter's legs, the
  presenter looks startled, then carries on as if nothing happened (a short reaction clip plus a sound effect).

### eToro Agent Portfolios for live trading (6 Dec 2026, Angus)
- When the trade plan workflow trades for real, it should trade in an eToro **Agent Portfolio**, not the main account:
  a separate portfolio for automated trading, funded with an amount Angus chooses, that agents can trade but not
  withdraw from, and that leaves the main portfolio untouched. Stop or resize it any time in eToro.
- The API gives each agent portfolio its own user token (POST /api/v1/agent-portfolios/{id}/user-tokens, scopes
  real/demo read/write, optional IP allowlist and expiry). MarketNavi would hold that token (Vault, two-step required,
  as the demo lab does) and the main account keeps its read-only key for the Trade log.
- Before then: confirm in the demo lab how orders, stops and repeats behave; then a small real allocation first.
- Journal: no double counting. The platform sync stays the one copy of each trade (keyed by connection and position
  ID); MarketNavi keeps its own small record of what each plan placed (plan, request ID, order ID, position ID) and the
  Journal tags the synced row "Placed by MarketNavi · plan …" by position ID. P&L, fees and dates always from the sync.
  Demo trades never reach the Journal; an Agent Portfolio is its own connection (check whether eToro also lists its
  trades under the main account).

### Trading platforms after eToro (6 Dec 2026, Angus)
- Order of work: finish the eToro demo rule book (docs/etoro_api_findings.md); then whichever exchange Drew moves to
  from Binance (first priority, he will use it); then a Binance testnet lab; Kraken later (Angus has an account, not
  yet used for trading). Kraken first needs a read-only connection for the Trade log, as Binance and Coinbase have.
  Each platform gets its own lab and rule book; each trade plan names the platform whose rules it follows.

## George: trading styles (11 Dec 2026, agreed with Angus)
- Three styles plus cash: Day (hours, closed by night), Swing (days to weeks), Long-term (months). No scalping.
- Presets Patient / Balanced / Active; "Adjust" sets each share and a band George may move it within.
- Tides moves the mix within the bands, at most 5% a week, for new ideas only (nothing is sold to rebalance); every change is stated in George's read.
- (Superseded 16 Dec and 24 Dec 2026, Angus: George has TWO swim lanes on the Trade page, new ideas from the funnels on top, ideas for managing existing positions below, with the Sankey tying them together; across every connected platform. The style chips below still apply inside each lane.) Was: one workflow, not swim lanes: each idea and position carries a style colour band and chip (Day violet, Swing blue, Long-term teal), risk shown as a 3-square meter; filter chips All / Day / Swing / Long-term; portfolio bar split by style against this week's targets.
- Server cost: Day ideas come from one shared hourly scan per market (JSON output in storage), not per-member runs; members' views are a cheap filter of that list. Swing and Long-term stay on the daily run.

## Cycle sounding (PARKED 12 Dec 2026 until there is a tested way to find cyclicals)
- Angus, 12 Dec: the Cycle watch lane and the Cycle reading board are removed from the George mock-up. When a method is proven, big cyclical opportunities go into George's top opportunities row, not a lane of their own.
- A Soundings reading per equity/commodity: how cyclical it is (strength), where in its cycle it is now (phase), and the usual swing from trough to peak.
- Feeds George's Long-term style as candidates when near a trough and the cycle is reliable; never alone, always with the other signals.
- Both ends: near the top it flags held positions ("near the top of its cycle") and suggests selling in steps; George never buys near the top; a short only if the member allows shorts and 3 signals agree. Canvas filters for both: "Cyclicals near the bottom" and "Cyclicals near the top".
- Mock-up: the Cycle reading board and Cycle watch strip (11 Dec) were removed on 12 Dec.
- See the reply of 11 Dec for method and guards (needs at least 3 full cycles, sector-cycle based, weekly data, computed once a week).

## George: "How the money moves" (Sankey), 11 Dec 2026
- Positions lane (Angus, 24 Dec 2026): one collapsible thread per connected platform (eToro real, eToro demo, Binance, Coinbase…). Collapsed: platform, what it can do (orders / read-only), positions, value, open P/L, risk used, and how many actions are proposed, with a one-line summary. Open: every position with its proposed actions. To agree in a mock-up before building.
- Replaces the "money can flow up" arrow between New ideas and Your positions. Three columns: what George would sell plus cash → the platform it sits on (eToro, Binance) → the ideas chosen, plus "Stays as cash". Band width = amount, colour = trading style.
- Include chips per idea: unticking sends that money back to cash, with smooth transitions; a warning when the choice is over the risk limit. Hover or tap a band for the plain-words line.
- Moving dots along each band (like Ripples), off for reduced motion. Across on desktop and iPad, top to bottom on phones.
- Drawn in the browser from George's own numbers: no extra server or database load. At most about 6 sources and 5 destinations; smaller moves group as "other".
- Shows only what changes. The rest of the portfolio is one small, still, hatched row along the bottom, not to scale, with its amount shown clearly ("Rest of your portfolio $37,210 · 77% of it" → "Not traded now"). A true-scale bar above shows Not traded now / Cash / Being sold.
- Folds: the heading collapses it to one line ("$6,220 freed · $8,850 into 2 ideas · 77% of your portfolio untouched"); the page remembers the choice. Hidden when there is nothing to move. Phone cap: 4 sources.

## George: risk dial and crash rules (11 Dec 2026)
- One risk dial (Cautious / Balanced / Adventurous) sets a target mix: Cash / Defensive / Core / Day; Tides nudges it within the member's bands; George proposes the trades, shown in the money-flow chart. Members can change it any time; after a big fall George warns before lowering risk ("sleep on it, or do it in steps").
- First crash study done: docs/research/crash_study_2026-12-11.md. Firm: size down and widen exits in rough seas. Stocks: storm cash plus gold, then redeploy after a deep fall. Crypto: needs its own storm signal (next study).

## Self-improving loop (11 Dec 2026, Angus and Drew)
- Every Saturday 09:39 Bangkok a scheduled task reviews the week (George's scorecard, studies, data health, failures, the market) and the week's AI releases, and opens a pull request "Weekly review <date>: proposals": what to change, the evidence, how it is proven first (history, then unseen data, then a paper trial), risk and cost. Nothing changes without approval.
- Build George's scorecard so the loop has outcomes to learn from; a "What George learned this week" log, later shown to members.
- Website and the 90-second ad: "MarketNavi gets better every week": self-checking, learning from its own results, using the latest AI. Say it honestly: changes are tested and approved, not automatic.

- Sea state for commodities: oil and gold get their own fear gauges (OVX, GVZ) instead of the shares reading (trader review of brief v3, 12 Dec 2026).

## Map of signals, Groups, Sets and funnels (18 Dec 2026, Angus)
- A "Map" in Canvas: signals → Groups → Sets → funnels, lines for "is used by", the seven family icons on every item. Tap an item to light up what it uses and what uses it; filter by family. Drawn from saved definitions (members' own included), so it never goes out of date. First version: the provided items, as in the Sets proposal page.
- Later, after the rebuild: the map as the front door for building. From any item: open it, "New Set using this Group", "Add to a funnel"; build funnels by placing Sets in order. Before editing or deleting, show what uses it. Rules inside Groups and Sets stay in the form editors (they don't fit on lines, and node editors get tangled and are hard on phones).

## 🎫 Ticket plans: follow-ups (21 Dec 2026)
- A demo position that opens and closes between two 5-minute looks isn't linked to its ticket plan, so its Journal entry shows no plan. Fix when eToro's closed-trade record is read with its order ID.
- Check whether Yahoo dates forex daily bars at the 17:00 New York close or at midnight (affects the forex close used by the plan watcher).
- After deploy: run the signed-in check on the demo account with one open plan and one waiting order (TrailAll, Snooze, the plan card) on desktop and iPhone SE/13, portrait and landscape.
- 🎫 Plans on real platforms (21 Dec 2026): step scoring needs each platform's order history; eToro real has daily stop data (trade_open_positions.stop_loss) that could judge "never widened" once a day. Purpose answers for real trades sent from the ticket arrive with the real-money executor (M3).

## AGREED 29 Dec 2026: the one sea (docs/design/conditions.md) — what is left
- The signal `tides.tide@1` (Canvas, Sets) still gives the old sea (VIX and Bitcoin's 30-day volatility averaged) from the saved daily
  history. Next: a version 2 that reads sea_size, the history rebuilt, certified once.
- "Gales on the horizon" plays for US shares only until Bitcoin's nine-day figure has enough history of its own.
- The asset page falls back to that saved daily history only when the live Tides record can't be read.

## 🧭 George's ideas: follow-ups (code review, 30 Dec 2026)
- The 20% limit for one asset counts what is already held on the card and the ticket, but the order service (service/etoro_demo.py, send_plan)
  and Bareboat check the new order alone. Demo only today. Must be done before any real-money order can be sent.
- A plan saved from a Bareboat ticket doesn't open as it was saved: in Bareboat the ticket is empty, in Flotilla it keeps the side, and the prices when there are two or more orders.

## 🧭 George's whole page: follow-ups (30 Dec 2026)
- Needs Angus's agreement first: "making room" (sell a weak position for a better idea), selling on a failed shape or into a dip exit, and new ideas
  beyond equity and crypto longs. Today those early-sale reasons are warnings only.
- The demo ticket trails swings at 2.5 ranges, George's page at 3. Settle on one with head-trader.
- "Case weakened" uses one check, not two.
- A coin's case takes up to 17 seconds the first time (the case reading itself, not George's funnels).
- Holding IDs sit in the address of George's reads, so they reach Render's request log. Send them in the body instead.
- The phone Flotilla ticket's Style and Side move when "Check first" changes height.
- The "Why" box (shared) has 30px bars and a 38px microphone: bring to 44px.
- A failing platform connection is retried first every 5 minutes: add a 30-minute wait before opening wider.
- George's styles are saved whole, so a pick made on another device can be lost.
- **Memory budget (promised to Angus, 30 Dec 2026):** before any release that adds work to the data service, measure the whole service's memory on real prices (branch george-ideas, ops/position_probe.py) against Render's 512 MB, and stop the release above 400 MB. Make it a workflow check, not a habit.
