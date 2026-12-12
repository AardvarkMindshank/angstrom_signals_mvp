# Weekly review, 12 Dec 2026: proposals

The first weekly self-improvement review, covering 5–12 Dec 2026 (Bangkok time, UTC+7). It was written by the scheduled
review task. **Everything here is a proposal for Angus and Drew to discuss.** Nothing in the live app, its signals, its
weights or George's rules was changed by this review. Sources: this repository, the `reports` branch and the GitHub
Actions logs, all read-only. The hold-out was not touched. quant-reviewer and trader-reviewer checked this draft
against the source reports, and their corrections are included.

## The week in one paragraph

Markets had a rough week, worst on 10 Dec. That day:

- the S&P 500 fell 2.9% (total-return index, dividends included);
- the Nasdaq Composite fell 3.0%;
- gold fell 3.5%;
- the VIX closed at 26.2;
- Bitcoin fell about 7.0%. This figure is from the breaking-news log. The 10 Dec daily close is missing from our
  Bitcoin file, which goes from $50,420 on 9 Dec to $46,761 on 11 Dec (UTC daily closes).

On 10 Dec, distances from the 200-day average and from the peak:

| Market | Below its 200-day average | Below its peak |
|---|---|---|
| S&P 500 (total-return index) | 4.0% | 9.7% (peak 6 Oct) |
| Nasdaq | 7.6% | 15.5% |
| Bitcoin (11 Dec close) | 33% | 62.5% (peak Oct 2025) |
| Gold | — | 31% (January high) |

This week's studies mostly gave no usable answer. Some found nothing. Others had method problems (section 1.2). That is
still useful, because it stops us building features on noise. George went live on 10 Dec, but his scorecard does not
exist yet, so there are no outcomes to learn from this week.

## 1. Evidence

### 1.1 George's scorecard and ideas

- **No scorecard yet.** The backlog has it as agreed but not built. There are no outcomes by style or regime to report
  yet: whether target 1 was hit before the safety exit.
- **George ran 4 times this week.** Two runs were manual (10 Dec) and two were scheduled (11 Dec).
  - The schedule is every 4 hours at :23, so about 6 runs a day were expected.
  - On 11 Dec only 2 of 6 slots ran. On 12 Dec none had run by about 10:00 Bangkok.
  - Ideas per run: 1, 37, 25, 20.
- **His market reading was identical in all 4 runs.**
  - Crypto: downtrend, 4 of 40 up.
  - Equities: uptrend, 19 of 25 up.
  - Commodities: downtrend, 3 of 16 up.
  - Forex: downtrend, 6 of 16 up.
  - These runs span three different daily closes, one of them the -3% day. That is possible, but it should be checked
    (proposal P2).
- **George called equities an "uptrend" all week.** That reading counts the 25 largest shares against their daily
  EMAs. Meanwhile the S&P 500 was below its 200-day average and the VIX was at 26. George kept running his "Dip entry,
  long" funnel on equities. This is a question to test (P3), not yet a proven fault.

### 1.2 Research results this week (all on the `reports` branch)

| Study | What it found | Status |
|---|---|---|
| Crash study (`docs/research/crash_study_2026-12-11.md`, evaluation from 30 Oct 2024) | After a big down day, the next 5 days' moves are larger than normal in both directions: about 1.4–2.1x across markets. Storm cash plus gold helped the S&P 500 in slow bear markets 2001–2024 (worst fall -35% vs -49%). In the evaluation window, storm cash with gold lagged (8.84% vs 10.05% a year against a fixed 85/15). Storm cash comes too late in sudden crashes and does not work for Bitcoin. | Larger moves after big down days: consistent. Sizing by sea state: **untested**. "Read a fall through the trend": **not firm in any market**. The Bitcoin result rests on few overlapping days in one bear market. |
| Trailing stop (`research/trailing_stop/2026-12-11_1334`, evaluation from 2019) | Tested selling on a stop and buying the same asset back below the sale price. The research charter had already ruled that framing NO-GO on 11 Dec. The chosen stop's ranges include zero in both windows: [-0.015, +0.006] and [-0.036, +0.009]. | **Answers the wrong question.** No evidence either way for George's exit stop. |
| Crash playbook (`research/crash_playbook/2026-12-11_1215`, evaluation from 2019) | The rule chosen on development ("fast fall, back in above the 50-day") scored +0.072 in development and -0.036 in evaluation, beating holding in 5 of 14 markets. Its crash tables also label 2000-02 and 2007-09 in a way that breaks the charter's must-pass. | Chosen rule failed out of sample. |
| Business cycle (`research/business_cycle/2026-12-11_1407`) | Part A: long cycles did not predict returns (+1.76 [-4.00, +7.97] in evaluation). Part B (which shares and funds are cyclical) failed its must-pass, so its results don't count. Part C: industry rotation by economic phase lost to the market (+10.0% vs +11.0% a year in evaluation). But its "most cyclical" group was led by Gold, Fun, Retail, Drugs and Health, which is not traders' sector rotation, and it used the revised CFNAI series. | **Inconclusive (method failed).** It does not show that "the cycle doesn't work". |
| Cycle finder (`research/cycle_finder/2026-12-11_1217`) | The evaluation "pop" (+13.56) disappears once the gap below trend is removed (+0.08 [-0.11, +0.32]). It is mean reversion, not a cycle. The most cyclic assets in development stopped being cyclic later. | Negative, small sample. |
| Fast study (`data/fast_study_2026-12-07`) | Descriptive only. "Right way" rates were 43–56%. Capitulation bounce has n=16 / n=1. | Not evidence. |
| What followed (`what-followed/d18cef4`, 10 Nov) | 86 assets. Every Set shows "No clear difference". Trend alignment (p=0.0034) fails the Holm correction and points the wrong way. | No change. |

Two process points:

- **The business cycle study ran three times on 11 Dec.** Between runs the benchmark and must-pass changed after
  earlier results had been seen. The final version is the strictest, so no harm was done this time, but the pattern
  needs a rule (R3).
- **Our "unseen" data is being reused.**
  - Data from 2019 onward has served as the evaluation window for four studies: trailing stop, crash playbook, cycle
    finder and business cycle Part A. Business cycle Part A actually evaluates from 2013, and Part C from 2006.
  - Data from 30 Oct 2024 onward was used by hold-out v1 (run once on 1 Nov, outcomes accepted) and again by the
    crash study.
  - Each study "looked once", but together they have used these windows many times (R3).

### 1.3 Data health

- **Admin › System (admin_watch, 11 Dec):**
  - Price health: 67 checked, 0 with problems.
  - Freshness: 1 item stale. The log does not say which.
  - Market overview: ok.
  - Radar runs failed in the last 24 h: 0.
  - Earnings dates: 33 of 135 stocks have no known date, and the oldest check is 30.8 days old.
- **Price health (12 Dec, 09:20 Bangkok).** The 11 Dec session was not yet published for 15 stocks. This is expected
  this soon after the US close, and the job checks again after 06:20 UTC before anyone is told. Watch only.
- **Bitcoin's 10 Dec close is missing** from `data/markets/btc.csv.gz`. That was the -7% day, and it is the only
  missing day since 1 Nov.
- **Daily video app screens.** In 11 of 12 daily-video runs this week, the fresh app screenshots timed out after
  150 s and stored copies were used instead ("App screens taken fresh: none"). The workflow still shows green, so
  nobody is told. The likely cause: `video/daily_screens.js` still waits for the classic Streamlit app's login and
  widgets, but app.marketnavi.ai now serves the new React UI. So the videos keep showing old classic-app screens.
- **Video number check.** On 10 Dec, 2 scripts were caught and rewritten because they had the Tide currents the wrong
  way round. One called the dollar rising when it was -0.4% on the week, and gold falling when it was +0.9%. The check
  is working. The Alpha Vantage market reading was skipped twice ("no-count").
- **Breaking-news near miss (breaking log, 10–11 Dec).** The Fed hike story reached 139 outlets but was rated 7 against
  a bar of 9.
- **Failed workflow runs: 31 this week, each followed by a green run.**
  - Tests: 25, during development on 6, 8 and 10 Dec.
  - sea-check: 1, at pip install.
  - breaking-study: 1, at pip install.
  - insiders: 3, at the SEC quarters step.
  - help-shots: 1, at storage.
  - i18n-fill: 1, saving to the reports branch.
  - Nothing is still failing.

## 2. AI releases this week (2–12 Dec 2026)

The week was quiet. What the app uses now:

- Claude: `claude-sonnet-5-5` (advisor and default) and `claude-haiku-5-5` (light news work).
- Grok: `grok-4.3` for headline sentiment, with `grok-4.5` as the fallback.
- ChatGPT: `gpt-6-astra`, a member option.
- Gemini: `gemini-4-argon`, a member option.
- Voice: Kokoro, which runs locally and is free.
- fal.ai: images.

| Release | Date | What it could improve here | How it would be tested before switching |
|---|---|---|---|
| OpenAI **gpt-6.3-astra**, which takes audio input directly | 11 Dec | The ChatGPT option in Settings (now `gpt-6-astra`). No price has been published yet. | Once priced: run the same 30 stored briefing and advisor prompts through both. Score them with the existing number check (every number must be in the app's data), plus length, speed and cost per 1,000 briefings. Switch only if it has no more number-check failures and the cost is acceptable. |
| Anthropic: **no new model**. `claude-sonnet-4-5` retired 30 Nov; `claude-opus-4-5` retires 22 Jan 2027 | — | Checked: the code uses neither ID. Nothing to do. | — |
| xAI: **Grok 4.7** is the newest; the rumoured 4.8 has not appeared | — | Headline sentiment still uses `grok-4.3`. If xAI retires it, sentiment quietly drops to the fallback. | Score 500 stored headlines with `grok-4.3`, the newest Grok and `claude-haiku-5-5`. Compare agreement with the stored scores, speed and cost. Pin a primary and a fallback. |
| Google **Gemini 4 Neon / Carbon / Hydrogen** | Nov (roundup 3 Dec) | Low priority. Gemini is only a member option, and the workflows have no Gemini key. | The same 30-prompt test, if members ask for Gemini. |
| **Gradium** TTS model | 2 Dec | The daily video and audio briefings read many numbers. Gradium reads 91% of number-heavy sentences correctly, up from 83%. Kokoro is free and local, so a paid voice must clearly beat it. | Read 20 real briefing scripts with both voices. Angus and Drew listen blind, and the number errors are counted. No price has been published yet. |
| **Alibaba HappyWan on fal.ai**: 45-second clips with built-in voice and music, 720p | 7 Dec | Special videos and the 90-second ad. Not the daily video, which must show real app numbers. | One paid test clip on the ad script, shown to Angus first (backlog rule). No price has been stated. There is a launch discount, and fal plans started or upgraded by 14 Dec get free videos. |
| Market data | — | No action. Alpaca removed its public free and $99 price cards around 29 Nov, but the app does not use Alpaca. Binance's SBE depth streams go to 10 ms on 15 Dec, and the app does not use them. CoinGecko added derivatives-ticker filters on 7 Dec, which might help G3. | — |

Coverage gap: this run could not open the xAI release notes or fal.ai's model page.

## 3. Proposals

Every proposal follows the same proof path before anything goes live:

1. **History:** data before the hold-out, with the rules and must-pass cases written down first.
2. **Unseen data:** the 2019+ and Oct 2024+ windows have been reused, so this now means a new forward window (R3).
3. **Paper trial:** in George's paper mode, run until a minimum number of ideas set in advance, not a fixed number of
   weeks.

quant-reviewer and trader-reviewer check the brief before any run and the results before reporting. A good week is
never enough.

### Top 3

**P1. Build George's scorecard. Build this first.**

- **What to log:** every idea, at the moment George publishes it:
  - asset, style and direction;
  - the entry ladder, target 1 and the safety exit;
  - market state, sea state and Tide.
- **How to score each idea:**
  - Use only price bars after the publish time. Crypto days are UTC.
  - Outcomes:
    - **entry never filled**;
    - **target 1 first**;
    - **safety exit first**;
    - **neither after N days**, with N set per style and valued at the day-N price.
  - Ignore exits until the entry fills.
  - If both levels fall in the same bar, count the exit.
  - A gap through the exit is filled at the open, not at the stop.
  - Record each result in units of the planned risk (entry to safety exit, called "R"). Count costs: eToro spreads and
    overnight fees. Also record the return at day N.
  - Count an idea repeated across runs once.
  - Next to each idea, record a simple comparison: buying the same asset on the same day.
  - A hit rate alone says nothing without the size of wins and losses.
- **Why:** this review has no outcomes to learn from. Every later change to George needs them. It is also the public
  scorecard Angus and Drew agreed.
- **Proof:**
  - Replay George's published ideas from 10 Dec onwards.
  - Check 10 ideas by hand against the price charts.
  - qa-tester checks it before it is called done.
- **Risk:** low. It only records. The trap to avoid is lookahead: each idea must be logged with its time before any
  outcome exists.
- **Cost:** one small table and a daily scoring job. No AI calls.

**P2. Make George and the daily video report their own failures.**

- **What:**
  1. George ran in only 2 of 6 scheduled slots on 11 Dec, because GitHub drops scheduled runs when busy. Start George
     when the hourly funnel job finishes, and add an Admin › System line: "George last ran X hours ago".
  2. Check why George's market readings were identical across 4 runs and three daily closes. They may be stored
     answers reused rather than fresh ones.
  3. Point the daily video's screen capture at the new React UI. It still looks for the classic Streamlit app, and
     failed in 11 of 12 runs this week. Also show a warning in Admin whenever fresh screens fail.
  4. Retire the classic-app checks from the PR checks: "chart inside Streamlit", "lattice editor inside Streamlit"
     and "training video and Advisor windows". They test the Streamlit app we have moved on from, and they turn every
     PR red. Replace them with checks on the React pages.
- **Why:** these workflows show green while the work is not done.
- **Proof:**
  - qa-tester checks it.
  - Stop one run on purpose and check the warning appears.
- **Risk:** low.
- **Cost:** a few hours. No running cost.

**P3. Test two George rules from the crash study: trend-aware dips and storm sizing. Test only, not ship.**

- **(a) Trend-aware dips.** Test whether George should skip "Dip entry, long" ideas when the market is below its
  200-day average. Use a buffer (two closes beyond the line, or 1%) so he doesn't flip at every cross.
  - Applies only to equity indices and crypto. Commodities and forex were not tested, and forex has no index.
  - For crypto, the rule can only mean "below the 200-day", because the VIX-based storm reading does not work there.
  - Evidence so far:
    - The sign was mostly the same in the three markets tested (S&P 500, Nasdaq, Bitcoin), but no result is firm.
    - In evaluation, S&P 500 dips below the 200-day did well (+2.92, n=4), and so did the Nasdaq (+1.95, n=5).
    - Bitcoin's result came from one bear market.
- **(b) Storm sizing.** Test whether new positions in rough or storm seas should risk less per idea (e.g. 1% → 0.5%).
  - Set the size so a gap through the exit still stays inside the member's risk budget.
  - Widen the exit and target 1 by the same multiple.
  - The basis: moves after big down days are 1.4–2.1x normal. This has not yet been tested as a sizing rule.
- **Proof:**
  - First, on history: replay George's equity dip ideas (shares, not the index), split by index trend. Then run the
    crash study's next study 3: sizing by sea state on the Sets' own trades.
  - Then the forward window (R3).
  - Then the paper trial, scored by P1. So this needs P1 first.
  - The reviewers check the brief.
- **Risk:**
  - (a) may skip good dips, as the evaluation numbers above hint. A quieter George must also say why he is quiet.
  - (b) at half the size, eToro's minimum trade sizes may block some forex and crypto ideas.
- **Cost:** uses readings the app already has. No AI or data cost.

### Signals and features: promote, demote, retire

- **D1. Trailing stop: still undecided.**
  - The 11 Dec study tested buying back below the sale price. It did not test Angus's design, where sold money goes
    back to the pool, and it did not test a trailing stop on the rest of a trade after target 1.
  - Re-run the study on the right question before deciding whether to build "trailing stop on the rest".
- **D2. Park the Cycle reading for George's Long-term style.**
  - The cycle finder found no predictive cycle, and the business cycle study's method failed.
  - Keep the mock-up, but no cycle input for George until a study passes out of sample.
  - If the business cycle is retried, use a proper sector-rotation basket and data as it was first published.
- **D3. Do not encode any crash-playbook re-entry rule.**
  - The chosen "fast fall, back in above the 50-day" failed out of sample.
  - "Storm, back in above the 200-day" ranked 7th of 12 in development. Keeping it only because it held up in
    evaluation (8 of 14) would be chasing noise.
  - Gold and Treasuries as the shelter instead of cash needs its own test, with 2022 as a must-pass. In 2022 bonds,
    gold and stocks fell together.
- **D4. No What followed Set to promote or retire this week.**

### New signal and data-source ideas

- **G3. A crypto storm signal** (the crash study's next study 2).
  - Why: the volatility storm never fired in 2022's -77% bear market.
  - Test windows:
    - 2018: trend and drawdown only.
    - 2020 onward: add funding and long/short ratios.
    - 2024 onward: add ETF and stablecoin flows.
  - Cost: probably no new data cost.
- **G4. Commodity fear gauges** (OVX for oil, GVZ for gold), already in the backlog.
  - Test whether they improve the commodity sea state, using history before the hold-out with the must-pass written
    first.
  - Test oil's futures curve (contango or backwardation) alongside them.
  - Free, from FRED.

### George rule tweaks

The only rule tweak this week is P3. Nothing else changes until the scorecard has outcomes. A Fed decision (F4)
should be inside George's storm window ahead of time.

### Research process

**R3. A new forward hold-out window, and lock each study's tests before its first run.**

- **What:**
  1. Open a forward window from 1 Jan 2027, with no peeking.
     - Score it once, after a minimum number of ideas or events agreed in advance.
     - Keep a list of every rule scored against it.
     - No looking at results during the paper trial.
  2. Each study commits its must-pass, benchmark and evaluation window before its first run. Any re-run says why in
     its report.
- **Why:** the 2019+ and Oct 2024+ windows have been reused (section 1.2), and the business cycle benchmark changed
  between runs.
- **Approval:** this changes research governance, so it needs Angus's explicit approval. The hold-out v1 record stays
  untouched.
- **Cost:** none in money. New rules will wait longer for proof.

### AI model swaps

- **A1. Sentiment model check** (the Grok row in section 2). This is the most likely silent failure if xAI retires
  `grok-4.3`. Test cost: about a dollar.
- **A2. gpt-6.3-astra:** test once it is priced.
- **A3. Gradium voice:** a blind listening test once it is priced. Kokoro stays the default.
- **A4. HappyWan:** one test clip for the ad, shown to Angus first.

### Fixes for things that went stale or failed

- **F1. Daily video screens:** timed out in 11 of 12 runs because the capture still targets the classic Streamlit
  app (part of P2).
- **F2. George's schedule and identical readings** (part of P2).
- **F3. Bitcoin's missing 10 Dec close:** refill it in `data/markets/btc.csv.gz`. Add a check for missing days in
  crypto files, since crypto trades every day.
- **F4. Fed decisions:** the miss was not the outlet count. A Fed decision is on the calendar, so it should already be
  in the storm window before it happens (backlog: storm awareness, item 3). Check that FOMC days are in that calendar.
  Leave the breaking-news bar alone on the strength of one story.
- **F5. Earnings dates:** 33 of 135 stocks have no known date, and the oldest check is 31 days old. Re-check at least
  monthly and list the 33 in Admin.
- **F6. The freshness watch says 1 item is stale:** make admin_watch name it.

## What George learned this week

*(In plain words, suitable later for members and the website.)*

This week George mostly learned what we can't yet say, and that matters too.

- **Big falls are followed by big swings.** After a sharp fall, prices have tended to move more than usual for the
  next few days, up and down. George is testing whether to take smaller positions with more room in rough markets.
- **A fall may mean different things in different markets.** A sharp drop in a rising market has often been a chance,
  and in a falling market more often a warning. The evidence isn't firm yet, so George is testing it before he changes
  anything.
- **Some tidy-looking ideas did not hold up.** Price cycles looked neat on charts, but they did not predict prices on
  newer data. George won't use them to pick trades.
- **Holding cash in a storm helped in slow bear markets, not in sudden crashes.** George will say so plainly.
- **George still sets a safety exit on every idea.** It decides how big your position is.

Every change is tested on history, then on data it has never seen, then in a paper trial. The team approves each one
before it reaches you.
