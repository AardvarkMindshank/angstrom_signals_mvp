# Weekly review, 26 Dec 2026: proposals

The third weekly self-improvement review, covering 19–26 Dec 2026 (Bangkok time, UTC+7). It was written by the
scheduled review task. **Everything here is a proposal for Angus and Drew to discuss.** Nothing in the live app, its
signals, its weights or George's rules was changed by this review. Sources: this repository (409 commits on `main`
since 19 Dec), the `reports` branch (94 commits) and the GitHub Actions logs (3,995 runs), all read-only. The
protected hold-out (from 30 Oct 2024) was not read or run. quant-reviewer and trader-reviewer checked the draft;
their corrections are worked into the proposals and listed in section 5.

## The week in one paragraph

A holiday week with a rally. US shares rose on four short sessions (Friday 25 Dec closed): on Christmas Eve, a
13:00 New York early close, the S&P 500 ended at about 7,431 (+0.7% on the day, about +1.8% on the week) and the
Dow at about 50,539 (+1.9% on the week). From its 15 Dec low (6,893) the S&P 500 had risen about 7.8% in seven
sessions, its best seven-day run since April 2025. The VIX closed near 14.8. The Nasdaq-100 fell 1.3% on Tuesday
22 Dec when Congress passed tighter chip export controls; on Christmas Eve the US–China trade truce was extended six
months. Inflation ran hot: November PCE 3.8% a year, core 3.4% (the fastest since Nov 2023). The Fed raised rates a
quarter point earlier in December, and futures-implied odds of another rise at the January meeting were about 85%
(Vista, citing others; the meeting date was not in the sources read). The US 10-year yield ended Christmas Eve near
5.03%, about unchanged on the day; its change over the week was not in the sources read. Bitcoin fell up to 3% on
Monday, then rose about 3.7% on Thursday to about 48,600 at the New York close (nearer 49,800 at its intraday high),
with about $10 billion of Bitcoin options expiring on Christmas Day while US markets were shut (Benzinga; the venue
and time were not given); Vista puts it down almost half for the year. Oil fell more than 3% on Wednesday (a
surprise US stock build) to about 81 (WTI). Gold was about flat to slightly down on the week near 3,630–3,650 (the
two sources disagree on the sign); platinum rose about 4%. **Forex is not covered:** no source read gave the dollar
index or USD/JPY for the week. These figures come from public market wraps (sources at the end), not from our
hold-out data, and differ slightly between sources. Holiday sessions are thin: moves on low volume, and a rally into
an options expiry, say little about direction; the "Santa rally window" (24 Dec–5 Jan) is seasonal folklore, not a
signal. Calendar ahead: NYSE is open a full day on Thu 31 Dec and shut Fri 1 Jan; US bonds close early on 31 Dec;
London is shut Mon 28 Dec and closes early on 31 Dec; Tokyo is shut 31 Dec–3 Jan.

The app had a heavy development week (the whole-system data review, steps 1–8; the Set tests closed; trade pages on
the eToro demo) and a healthy one in production: the 5-minute worker ran 292–294 times a day and every daily job
ran. Two things went less well: **the test suite on `main` failed 45 times between 21 and 24 Dec**, including 25
runs in a row on 22–23 Dec, and **CoinGecko refused us once more** (22 Dec) after F9 was marked done. **George is
still paused** (timer paused 14 Dec; last ideas 13 Dec), so there are again no idea outcomes to learn from.

## 1. Progress on earlier items (from `docs/review_tracker.md`)

Done and parked items are not repeated. One line each for the open ones.

| Item | This week |
| --- | --- |
| P4 Write-once idea ledger, fixed scoring rule | **Partly settled on paper, nothing built.** docs/design/trade.md §9 (19 Dec) now says every ticket and George idea is written once and scored "first target before the safety exit, in R after costs, no hindsight", and research.md names George's scorecard ledger as the one exception to the sealed forward window. No ledger table, no scorer and no fixed fill/gap/same-bar rule yet; the forward window opens in 6 days. The 25 Dec money plan (backlog) still needs Angus's yes on showing George's results daily. |
| G6 No restart over the holidays | **Holding by default:** no George run all week (george.yml schedule still commented out). |
| G5 Log the weather's parts | No change. **New evidence:** see 2.3: the weather went fair (25 Dec) to stormy (26 Dec) overnight with US markets shut, and was stormy while Bitcoin was rising. |
| F8 Video script fallback | **Did not recur:** 8 of 8 videos were written by Grok; no template days. The number check caught rounded figures 3 times and the re-ask fixed each (2.3). Suggest keeping F8 open only as "log the cause if it happens again". |
| A5 Gemini Decision 2 for headlines | No change. |
| T1 This task's wording | **Done:** this run's prompt names the Supabase-started worker and says the Render clock was removed on 14 Dec. |
| C1 Classic-app cleanup | **Small progress:** `score_rules.py` removed (20 Dec) and Angus agreed (20 Dec) to strip Streamlit code from shared files as each is next touched, not as a pass of its own. The rest is unchanged; see the list at the end. |
| P1 George's scorecard | No change (see P4). |
| P2.1b "George last ran" line, P2.2 identical readings, P2.3b video-screen warning | No change. P2.3b: all 7 days took fresh screens, so nothing was missed. |
| P3 Trend-aware dips, storm sizing; G3 crypto storm signal | No change. See P6: they may now fall under Angus's 24 Dec rule against studies a few years of data cannot settle. |
| G4 OVX, GVZ | No change. The futures recorder ran every weekday (17 commodities). |
| A1 Sentiment model check | No change. No retirement notice for `grok-4.3` found; xAI's own release notes could not be opened. Musk said a Grok 4.8 beta comes "shortly after Christmas" (not released). |
| A2–A4 gpt-6.3-astra, Gradium, HappyWan | No change. |
| F3 Bitcoin's missing 10 Dec close | No change. |
| F4 FOMC days in the storm window | **Weekly bank calendar check ran on schedule** (Mon 21 Dec, green). Feeding the storm window is still open. |
| F9 CoinGecko `/global` | **Recurred once:** on 22 Dec Admin watch showed "MARKET OVERVIEW: STALE, 17 readings, fetched 71 min ago, CoinGecko 429". 6 of 7 daily checks were fine. Suggest status "recurred 22 Dec" (fixes-register rule); the path the 20 Dec fix missed is not known from the logs (one check a day cannot say whether the back-off or another caller was refused). Showing a held reading's age is already queued. |
| F10 Email check | Deferred by Angus; no Email check run this week. |
| F11 Rate-gap lag | Overtaken: the data review (24 Dec, fixes register R3) gave the UK and India their central-bank policy rate first, and every rate an ordered list of series. The lag for other banks' hikes is smaller but not gone where only a monthly series exists. |

## 2. Evidence

### 2.1 George's scorecard and ideas

- **None, for the second full week.** George's last ideas were on 13 Dec (timer paused 14 Dec). There are no ideas, outcomes, styles or
  regimes to score.

### 2.2 Research results

- **The Set tests closed (24 Dec, docs/research/set_tests_outcome_2026-12-24.md).** The single confirmation run on
  1 Jan 2021–29 Oct 2024 (4-hour charts from 2023) tested 42 claims: 33 "no edge found", 5 "not enough data", 4 not
  tested; no Set showed smaller losses once 42 tests are allowed for; the 10-month-average market filter could not
  be judged. The hold-out was not read. Each Set's card now says what its test showed and didn't show.
- **Angus's verdict and rule (24 Dec):** the outcome was predictable from public evidence; no more studies whose
  outcome is already known or that a few years of data cannot settle. The whole-process study was stopped before it
  was built. Forward evidence is to come from George's scorecard and members' trade journals from 1 Jan 2027.
  This review's proposals follow that rule (P6).
- **Insider study re-run (24 Dec):** the result file is byte-for-byte the same as the 6 Dec run (329,325 purchases,
  7.7% routine). Nothing new.
- No new crash study, What-followed result or governance note on `reports`.
- **No signal is proposed for promotion, demotion or retirement this week:** the only new results are "no edge found",
  and the Sets are already presented as screens, not predictors.

### 2.3 Data health

- **Scheduled jobs (runs per UTC day, 19–25 Dec).** All daily jobs ran every day.

  | Job | Expected | Ran |
  | --- | --- | --- |
  | 5-minute worker (alerts) | ~288 | 292–294 (18 cancelled in the week, superseded) |
  | Funnel (every quarter-hour close) | 96 | 94–99 (94 on 22 Dec, 95 on 21 Dec) |
  | Derivatives (hourly) | 24 | 24, except 23 on 21 and 22 Dec |
  | Set studies (every 30 min, only work when queued) | 48 | 46–52 |
  | Daily video, social post, admin watch, price health, crypto and share lists, futures, SEC, cf-drivers | daily / weekdays | every day |
  | Weekly central-bank calendar check | Mon 21 Dec | ran on schedule, green |
  | George | paused | 0 |

  Slots running twice still happens (up to 294 against 288). The data review (W14, 25 Dec) stopped the worker
  counting a test run on a work branch as the real run, which had cost the 24 Dec share-price save its first slot.
- **Failed runs.** 66 failures in 3,995 runs. Almost all are development, but one pattern matters:
  - **Tests on `main` failed 45 times, 21–24 Dec** (1 on 21 Dec, 16 on 22 Dec, 15 on 23 Dec, 13 on 24 Dec), including 25 in a row
    from 22 Dec 19:18 UTC (about 11 hours). Causes seen in the logs: an English text left untranslated in 11
    languages, a workflow-parse test that could not read a run input, a frozen research hash changed by a shared
    script, and a test needing `fastapi`, which the test machine did not have. Green since 24 Dec 19:20 UTC. While
    `main` is red, a real fault in a later commit is hidden behind the known one (F12).
  - Others: `sql-apply` failed 9 times on 19–20 Dec (several on work branches); one-off manual runs failed and were
    re-run (central-bank check 21 Dec, research prices, group calibration, set tests, certify). None was a timed
    production job.
- **Admin › System (admin_watch, daily 13:50 Bangkok, 19–25 Dec).**
  - Price health: 0 problems on 6 of 7 days. **Cocoa futures (CC=F)** were flagged on Saturday 19 Dec (368 minutes
    old) and Sunday 20 Dec (1,808 minutes; price health: "last saved 19 Dec 00:38 UTC"), clear from Monday 21 Dec.
    Cocoa does not trade at weekends and its last saved price is Friday evening New York time, so this is very
    likely a false alarm: the freshness check does not know cocoa's trading hours. Why only cocoa tripped, and not
    the other futures, is the open question (F13).
  - Freshness: all fresh on 5 of 7 days; the other 2 days were the cocoa flag.
  - Market overview: 17 readings every day except **22 Dec: stale, CoinGecko 429** (F9).
  - Earnings dates: **3 of 107 shares with no known date since 21 Dec** (was 0 of 104 on 19–20 Dec; three shares
    joined the watch list) (F13).
  - New daily lines from the data review are all ok on 25 Dec: certification, drivers (31 assets, 0 problems), saved
    share prices (504 of 504), research price files, Tides inputs and daily, options, capital flows, derivatives,
    journal readings.
  - Recorders, SEC filings, radar runs: ok every day.
- **Daily video.** 8 of 8 made and published (one extra pair on 20 Dec from the video-weather work), all with 7 of 7
  fresh app screens and all scripted by Grok.
  - **Number check:** on 22, 23 and 25 Dec (UTC) Grok's first script used figures not in the app's data (rounded
    Bitcoin prices such as "47,000" and "49,700", an Ether figure, and a Tide "8"); the check asked again and the
    second script passed each time. So it caught 3; what it might miss is not counted anywhere.
  - **The weather, by Bangkok edition:** 20 Dec stormy (then rough on the two re-runs that day), 21–23 Dec rough,
    24 Dec changeable, **25 Dec fair, 26 Dec stormy**. The 26 Dec edition was made with US markets shut for
    Christmas, so the share inputs were a day old and the change came from crypto and news, in thin holiday books
    after the options expiry. "Stormy" after a sharp rally is not by itself a fault (the weather describes how rough,
    not which way), but without G5's logging nobody can say which part (news mood, Tide, sea state) caused a
    two-step jump in one night. A good test case for G5, not evidence against the rule.
  - **YouTube Content ID** claimed the fair-weather track (25 Dec); the development session replaced it with the
    app's own music the same day.
- **Fixes register (docs/fixes_register.md).** The development session and the new daily self-healing check
  (from 24–25 Dec) logged 37 faults with test and daily-check status. Still open and relevant here: R5 (stored and
  live share prices on different bases), R7/W5 (the 5-minute worker downloads about two years per asset each pass),
  R8–R10, H1 (the crypto flush stage Unknown for about 45% of coins), H2–H4, W12 (raw price files on the public
  `reports` branch, needs Angus), W20 (Arbitrum and Jupiter study rows built from the wrong coins).
- **Breaking-news log:** stored in the database, not in public logs; not read here.

## 3. AI releases this week (19–26 Dec 2026)

What the app uses now (`ai_providers.py`): Claude `claude-sonnet-5-5` (default) and `claude-haiku-5-5` (news
tagging); Grok `grok-4.3` (sentiment, briefings and video scripts) with `grok-4.5` as fallback; ChatGPT
`gpt-6-astra`; Gemini `gemini-pro-latest` (served model logged); Kokoro voice (local, free).

| Release | Date | What it could improve here | How it would be tested before switching |
| --- | --- | --- | --- |
| **Claude Sonnet 5.6** ($2 / $10 per million tokens, tracker price) and **Claude Opus 5.6** ($4 / $20) | 21 Dec | Sonnet 5.6 is the direct successor to the app's default Claude model (Navigator, Passage Plan, George's summary). | A8. |
| OpenAI GPT-6.2 Cyber and GPT-Ada (approved customers only); OpenAI Codex moved GPT-5.6 threads to GPT-6.x | 21–23 Dec | Not available to us / not used. | None. |
| "OpenAI Sound" | 23 Dec | Listed with no description; might be a voice model. | Watch; if it is a TTS voice with a price, it joins A2–A4. |
| Grok 4.8 announced (Musk: beta "shortly after Christmas") | 24 Dec (statement) | xAI has a history of retiring models at short notice (8 models in May with about nine days' notice, redirected to `grok-4.3`). A new generation raises the chance that `grok-4.3`, which runs all of sentiment and the video script, is next. | A1 (already queued) covers it; see A1 note in P6. |
| Seedance 2.6 Flash (ByteDance) | 22 Dec | Video generation; no price, fal listing not confirmed. | Watch. |
| Kimi K3.2 Flash, Hy4.1 Flash, Ling 3.3 Flash, SubQ Savant 1.5 | 21–25 Dec | Cheap general models; no job here is limited by price. | None. |
| Market data APIs | — | Nothing new found. | — |

Coverage gap: Anthropic's, OpenAI's and xAI's own release and price pages were not opened (xAI's notes redirect to a
new address that could not be read). Almost every item above comes from one tracker (ArtificialWatch), with the
21 Dec items confirmed on a second (LLM Stats). Prices must be checked on the provider's page before any decision.

## 4. Proposals

Proof path, as agreed: (1) history before the hold-out, with tests written down first; (2) data never seen, which
from 1 Jan 2027 is the forward window; (3) a paper trial to a minimum number set in advance. A good week is never
enough. Since 24 Dec a fourth rule applies (Angus): **no study whose outcome is already known or that a few years of
data cannot settle.** So this week's proposals are mostly groundwork, fixes and one model check. Both reviewers rank
P4 first.

### P4 (open, now with a date). The ledger and scoring rules before George restarts

- **What:** keep George paused until the write-once ledger table and its scorer exist, and write these down before
  he restarts (most are in the 19 Dec proposal; this adds the dates and the model record):
  1. **Fill, gap, weekend and same-bar rules:** fill at the first tradable price after the member is told; a gap
     through the safety exit fills at the open; stop and target in one bar count as the stop.
  2. **Restart calendar:** 1 Jan 2027 is a Friday holiday and 2–3 Jan a weekend. Ideas on shares, futures and forex
     are stamped no earlier than Monday 4 Jan and filled at that session's open. Crypto ideas from 1–3 Jan, in thin
     holiday-weekend books, are scored as a separate group (G6's option). An idea held over a weekend or holiday is
     charged every night of eToro overnight financing (three nights from a Thursday 31 Dec).
  3. **Minimum number of ideas** set before any scoring (research.md requires it).
  4. **Model and prompt record:** each idea records the AI model IDs and prompt version behind it. docs/design/trade.md
     §9 lists "rule versions" only. George's market summary is written by the admin-chosen scoring AI (`grok-4.3`
     by default, `sentiment.scoring_provider()`). A model change, chosen (A8, A5) or forced (a Grok retirement, A1),
     starts a new segment of his record.
- **Why:** the forward window opens in 6 days. George's first ideas cannot be scored fairly without these rules, and
  the record is the only forward evidence Angus's 24 Dec rule leaves.
- **Proof first:** replay the stored 12–13 Dec runs into the ledger and check every field automatically; a second
  write of the same idea is refused; qa-tester checks the Admin view.
- **Risk:** George restarts a few days later. **Cost:** development time only.

### F12. Keep `main` green

- **What:** fix the causes, not just the habit: put `fastapi` (and anything else a test imports) in the test
  requirements; run the test suite before a push to `main` (a pre-push hook, or data-review work landing through a
  short branch whose Tests run must pass first). The daily self-healing check treats "Tests red on `main` for more
  than an hour" as a fault in the register.
- **Why:** 45 red Tests runs on `main` in four days, 25 in a row. Each cause was small, but while `main` is red a
  second, real fault is hidden, and the deploy and certification jobs read `main`.
- **Proof first:** the share of hours `main` is red, measured over a normal working fortnight (a quiet holiday week
  settles nothing).
- **Risk:** slower pushes. **Cost:** none in money.

### G5 (open, new evidence). The weather's parts, logged

No new proposal: G5 stands as written on 19 Dec. The fair-to-stormy jump overnight on 25–26 Dec, with US markets shut
and the change coming from crypto and news in thin books, is a good test case for the logging. For members: when the
share inputs are stale (markets shut), say so on the weather screen, and say that thin holiday books make crypto
readings rougher. Members will hear "stormy after a rally" as a call on direction unless the screen says otherwise.

### F13. Three small checks

- **What:**
  - (a) Make the freshness check follow each market's trading hours (weekends, holidays, ICE softs' earlier close),
    and find why only cocoa tripped on 19–20 Dec when the other futures did not.
  - (b) Find which 3 of 107 watched shares have had no earnings date since 21 Dec: new listings, funds or a lookup
    failure. The tickers go in Admin, not here.
  - (c) Check the funnel (94–95 runs on 21–22 Dec) and derivatives (23 hourly runs on 21–22 Dec) slot by slot, since
    other days ran more than expected. GitHub's timed runs are best effort, so a single missed slot can be marked
    "expected".
- **Why:** each was caught by a daily line, but none names its cause. The fixes-register rule is that a fault is done
  only with the path fixed, a test and a daily check.
- **Proof first:** a row in the fixes register for each.
- **Risk:** none. **Cost:** an hour or two.

### P6. Re-sort the queued research items under Angus's 24 Dec rule

- **What:** Angus and Drew decide, for each queued research item, whether it still fits the new rule:
  - **P3 (trend-aware dips, storm sizing), G3 (crypto storm signal study) and D1 (exit rules, parked):** as written
    they are history studies of the kind the Set tests showed a few years cannot settle, and a few years of George's
    ideas cannot settle a modest edge either. Proposal: park P3's and G3's studies. Where a rule is wanted, adopt it
    on the published evidence (for storm sizing, volatility-scaled positions, e.g. Moreira and Muir 2017), with the
    scorecard as a record, not proof. D1 goes on the same footing when George's exits are written.
  - **G4 (OVX, GVZ):** keep as a *data* item (readings for members and George's context), not a study.
  - **A1 and A5 (sentiment model checks):** keep. They check model output against human labels, not predictions;
    A1 is more urgent with a new Grok generation coming (section 3).
  - **R4** stays parked as Angus decided.
- **Why:** the tracker still lists P3 and G3 as queued research, which invites the work Angus called "pointless busy
  work" on 24 Dec.
- **Proof first:** none needed; a decision. **Risk:** none. **Cost:** none.

### A8. Sanity-check Claude Sonnet 5.6 against Sonnet 5.5 before the default moves

- **What:** run the same prompts through `claude-sonnet-5-5` (current) and Sonnet 5.6; switch the Claude default only
  if 5.6 is no worse. Pin the exact new model ID in `ai_providers.py`, keep `claude-sonnet-5-5` written down as the
  rollback, and keep logging the served model.
- **Why:** released 21 Dec as the successor to the app's default Claude model (Navigator, Passage Plan, and any job
  where an admin has chosen Claude). The tracker price matches 5.5 but is not confirmed on Anthropic's page.
- **Proof first (a sanity check, not proof):** 30 prompts. Either made-up prompts, or stored member prompts
  anonymised first and the plan sent to security-reviewer (member data). Stored prompts date from 2026, inside the
  hold-out: they are scored only on whether answers match the facts in the prompt, never against later prices, and
  Angus is asked to note this in research.md. Measures: number-check failures, answer length, time, cost per 1,000
  answers, and a rating by Angus and Drew with engine names hidden and order shuffled. Margin set in advance: no more
  number-check failures, and 5.6 preferred or tied on at least 40% of prompts. If an admin has chosen Claude as the
  scoring AI, the switch starts a new segment of George's record (P4).
- **Risk:** low, reversible. **Cost:** about $1 for the test; running cost per Anthropic's page.

### Classic-app cleanup

Still pointing at the retired Streamlit app (Angus, 20 Dec: strip as each file is next touched):

- `README.md`: setup still says create `.streamlit/secrets.toml` and run `streamlit run app.py`; the email and news
  sections refer to Streamlit secrets. This is the first thing a new developer reads, so it may deserve a fix of its
  own rather than waiting to be touched.
- `HANDOVER.md`: describes the app as "Streamlit, `app.py` (about 11,500 lines)" and a Streamlit testing routine.
- `.github/workflows/checks.yml`: header comment mentions "Streamlit checks".
- `.github/workflows/deploy-new-app.yml`: steps named "The classic app's modules" and "The classic editors the new
  app hosts".
- `render.yaml`: comment about "the classic app's own Render service".
- `st.secrets` / `import streamlit` fallbacks still in live modules: `ai_providers.py`, `sentiment.py`,
  `market_gauges.py`, `data_fetchers.py`, `run_alerts.py`, `push_notify.py`, plus `i18n.py` and the
  `*_component.py` files and `funnel_rows.py`. Streamlit is not installed for the new app, so these branches can
  only fail; worth one check that each falls through quietly to the environment variable.
- `web/src/generated/*.js` and `web/src/components/Score.jsx`, `GettingStarted.jsx`: comments say "the classic app's
  …". The generated editors are still used; only the wording and the source location need settling.
- Still unchecked: whether the old classic Render service exists and costs money.

## 5. Reviewer corrections

Ranking. quant-reviewer: P4, A8, F12, P6, F13, the G5 note. trader-reviewer: P4, F12, G5, F13, P6, A8. Both put P4
first. Their corrections, all worked in above:

- **quant-reviewer:**
  - P4 promoted from a reminder to the lead proposal: George stays paused until the ledger and scorer exist; the
    fill, gap, weekend and same-bar rules and the minimum number of ideas are written first; model IDs and prompt
    version are recorded per idea, and a model swap starts a new segment.
  - A8: George's summary provider checked (the scoring AI, Grok by default); stored prompts are hold-out-dated and
    member data, so they are anonymised or made up and sent to security-reviewer; a margin is set in advance; it is
    called a sanity check; the rollback ID is pinned.
  - F13(a) is very likely a weekend false alarm. F13(c) is checked slot by slot.
  - F12 counts the 21 Dec failure, fixes the causes (`fastapi` in test requirements) and measures the share of hours
    red.
  - The G5 note is a test case, not evidence. P6 no longer suggests scoring P3/G3 in the forward window as proof, and
    adds D1.
  - F9 "recurred" says the missed path is unknown. "The check is working" became "it caught 3". The header no longer
    claimed reviews before they happened.
- **trader-reviewer:**
  - Cocoa reframed as a trading-hours gap in the freshness check.
  - Market paragraph: futures-implied hike odds, the yield's weekly change not available, the source for Bitcoin's
    year, the options expiry while US markets were shut, the missing forex line, the Santa-rally caveat, and the
    holiday calendar ahead.
  - P4: the restart calendar (no stock, futures or forex idea before Mon 4 Jan; crypto 1–3 Jan scored apart;
    weekend financing).
  - G5: member wording for stale share inputs and thin crypto books.
  - Section 6 no longer promises a record that isn't built. George's pause dates made consistent.

## 6. What George learned this week

George is still taking a break while he is rebuilt, so he made no trade ideas this week. The team finished testing
the app's ready-made filters on almost four years of past markets. None of them showed an edge on its own, and each
filter in the app now says so plainly: they help you find what fits your plan, and they don't promise a result.
A written record of every idea George makes is planned, once it is ready, so his results can be judged fairly. That
takes years, not weeks.

Markets rose into Christmas on thin holiday trading, and Bitcoin bounced. A good week says nothing about any rule.
Nothing here is a recommendation to buy or sell.

## Sources

- Week's market moves: [Benzinga, 24 Dec 2026](https://www.benzinga.com/markets/equities/26/12/64436387/stock-market-today-sp500-best-seven-day-run-since-april-2025-bitcoin-santa-rally),
  [Vista Partners weekly summary, 24 Dec 2026](https://vistapglobal.com/weekly-market-summary-wall-street-starts-the-santa-claus-rally-window-with-a-christmas-eve-gain-dow-at-50-5k-thursday-december-24-2026-ant-eprx-modd-mrna-nvda-panw-ser-spcx-tsla/),
  [Motley Fool, 24 Dec 2026](https://www.fool.com/coverage/stock-market-today/2026/12/24/stock-market-today-dec-24-stocks-keep-climbing-as-easing-trade-tensions-fuel-a-santa-claus-rally/),
  [Precious Metals week in review, 24 Dec 2026](https://blog.pmi.ky/2026/12/24/the-precious-metals-week-in-review-december-24th-2026/)
- AI releases: [ArtificialWatch releases](https://artificialwatch.com/releases),
  [LLM Stats updates](https://llm-stats.com/llm-updates),
  [RohitAI December 2026](https://rohitai.com/blog/best-ai-models-2026-openai-anthropic-google-xai-deepseek)
- Grok retirements: [AI Weekly on the May retirements](https://aiweekly.co/alerts/xai-cuts-grok-api-to-single-model-at-125m),
  [PulseAugur](https://pulseaugur.com/cluster/34190-xai-silently-redirects-grok-api-calls-to-pricier-models)
