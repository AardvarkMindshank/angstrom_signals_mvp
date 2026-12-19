# Weekly review, 19 Dec 2026: proposals

The second weekly self-improvement review, covering 12–19 Dec 2026 (Bangkok time, UTC+7). It was written by the
scheduled review task. **Everything here is a proposal for Angus and Drew to discuss.** Nothing in the live app, its
signals, its weights or George's rules was changed by this review. Sources: this repository (50 commits on `main` since
12 Dec), the `reports` branch and the GitHub Actions logs, all read-only. The protected hold-out (from 30 Oct 2024) was
not read or run. quant-reviewer and trader-reviewer checked this draft; their corrections are worked into the proposals and listed in
section 5.

## The week in one paragraph

A sharp turn. US shares fell into Tuesday 15 Dec (by Tuesday's close the Dow and Nasdaq were both below where they started
2026; Nvidia made a new 2026 low), then rallied hard: the S&P 500 rose 1.2% on Wednesday and 3.2% on Thursday, its biggest two-day gain
since April 2025, and closed Friday at about 7,301 (+1.5% on the day; roughly +3% on the week, after about -3% on Monday and Tuesday). The VIX fell to about 17.4.
Micron fell more than 10% after its results despite beating forecasts. Friday was a record quarterly options expiry:
moves into a big expiry are partly mechanical (dealers' hedging), so the rally's last day says less about direction
than usual, and volatility often returns the week after. Gold fell 1.6% on Friday (about 3,650–3,675). Bitcoin did not join the rally and
stayed near 45,700. Oil sat near 81. Outside the US: the ECB raised rates 25 bp to 2.75% (17 Dec) and the Bank of
Japan 25 bp to 1.50% (18 Dec), its third hike of 2026; a narrowing rate gap is what unwound the yen carry trade in
August 2024, when shares and crypto fell together. No Fed rate decision was reported this week; Fed officials
discussed changing or dropping the dot plot, with task forces reporting in January. The next two weeks are holiday
markets: US shares close early on 24 Dec and are shut on 25 Dec and 1 Jan, and crypto trades on thin books. These figures come from public market wraps (sources at the end), not from our hold-out
data. They differ slightly between sources.

The app itself had a quiet, healthy week: the 5-minute worker ran 288–293 times every day, nothing scheduled was
missed, and no workflow failed on `main` after 12 Dec. Two things did not happen: **George did not run at all from
14 Dec** (his timer is paused for the rebuild), and **no study ran**, so there are no new research results and no
idea outcomes to learn from.

## 1. Progress on earlier items (from `docs/review_tracker.md`)

| Item | This week |
| --- | --- |
| P1 George's scorecard | No change. Not started (queued behind the scheduler, which is done). With George paused there is nothing to score yet; see P4 below. |
| P2.1b "George last ran" line | No change. |
| P2.2 Identical market readings | No change; cannot be checked while George is paused. |
| P2.3 Daily video screens | **Holding.** 7 of 7 daily-video runs took fresh app screens (6 of 7 screens on 17 Dec: the calendar screen timed out and its stored copy was used). Last week 11 of 12 failed. |
| P2.3b Admin warning for failed video screens | No change. The 17 Dec calendar timeout went unreported, as expected without it. |
| P3 Trend-aware dips, storm sizing | No change (needs P1). |
| G3 Crypto storm signal | No change. |
| G4 OVX, GVZ | No change. Related: the futures and open-interest recorder started 14 Dec and has recorded every weekday since (17 commodities). |
| R3 Forward hold-out from 1 Jan 2027 | No change; starts in 13 days. |
| A1 Sentiment model check | No change. No retirement notice for `grok-4.3` found this week (but xAI's own pages could not be read). Still queued. |
| A2–A4 gpt-6.3-astra, Gradium, HappyWan | **New prices.** gpt-6.3-astra: $8 in / $40 out per million tokens (trackers). HappyWan on fal: $0.05/s (480p), $0.10/s (720p), $0.20/s (1080p), reported by Unite.AI from fal's docs and not confirmed on fal's own page; a 45 s 720p clip is about $4.50. Gradium: see A7. |
| F3 Bitcoin's missing 10 Dec close | No change. |
| F4 FOMC days in the storm window | **Part done.** Phase 5 C1 (16 Dec) added the central-bank decision table, a "Next rate decision" signal and bank lines on the Pro chart, with a weekly calendar check (first run due Mon 21 Dec). Whether these dates feed the storm window ahead of time is still open. |
| F5 Stocks with no earnings date | **Effectively done.** Admin watch went from 33 of 136 "none known" to 0 of 104 on 17 Dec: the count is now shares only (funds and indices have no reports) and unwatched shares are looked up daily (15 Dec). Suggest marking done. |
| F6 Freshness watch names the stale item | **Already true in the log:** on 12 Dec Admin watch printed "Prices: 1 of 69 assets older than 15 minutes (Crypto, openeden, 243 min)". Check the Admin › System page shows the same, then mark done. |

## 2. Evidence

### 2.1 George's scorecard and ideas

- **No scorecard yet, and no ideas this week after 13 Dec.** George ran once on 12 Dec and twice on 13 Dec (UTC), then
  not at all 14–18 Dec: his timer was paused on 14 Dec for the rebuild (commit a719934). So there are no outcomes by
  style or regime to report for the second week running.

### 2.2 Research results

- **Nothing new.** No commits to `research/`, `what-followed/`, `crash_study/` or `governance/` on the `reports` branch
  this week. The latest crash study is still `docs/research/crash_study_2026-12-11.md` (covered last week).
- **Signals work (not research results):** phase 5 added +DI/-DI, Money Flow Index, engulfing and pin-bar patterns,
  12-month momentum, breakouts, relative strength, a central-bank decision signal and an Earnings signal (SEC 8-K
  filings), then trading sessions, session levels, day VWAP and the 52-week channel (18 Dec). Certification: 249
  certified, the same 8 not certified for missing test data. These are new *readings*; none has yet been tested for
  whether it predicts anything. They can only count in the forward window (R3) if each one's test, benchmark,
  minimum number of events and the full list of rules to be scored are written down and cleared by both reviewers
  before 1 Jan 2027. Anything registered later starts its own window from the date it is registered (R4).

### 2.3 Data health

- **Scheduled jobs (runs per UTC day, 12–18 Dec).** All ran on time.

  | Job | Expected | Ran |
  | --- | --- | --- |
  | 5-minute worker (alerts) | ~288 | 288–293 |
  | Funnel (every quarter-hour close) | 96 | 96–100 |
  | Derivatives (hourly) | 24 | 24, except 23 on 18 Dec |
  | Set studies (every 30 min, from 14 Dec) | 48 | 32 on 14 Dec (start day), then 47–51 |
  | Futures recorder, SEC filings, cf-drivers | weekdays / daily | every day since they started (14–16 Dec) |
  | Daily video, social post, morning briefings | daily | every day |
  | George | paused | 1, 2, then 0 from 14 Dec |
  | Weekly central-bank calendar check | Mondays from 21 Dec | not due yet |

  More runs than slots (up to 293 against 288; funnel up to 100 against 96) means some slots ran twice. The jobs are
  meant to be safe to run twice; worth one check that no member alert or push went out twice.

  Note for this task's own prompt: it still says "the Render clock scheduler.py starts missed ones". That clock was
  removed on 14 Dec (approved by Angus); the Supabase-started 5-minute worker now starts every timed job.
- **Failed runs.** Last week's red runs ended on 12 Dec (Tests and i18n-fill during development, then green). Since
  then only one failure: **Email check (17 Dec), "401 This API key is restricted to only send emails"**. The Resend
  key is send-only, so the delivery check cannot list sent emails (F10). Three cancelled runs (i18n-fill, coin-list on
  a feature branch) were superseded.
- **Admin › System (admin_watch, daily 13:50 Bangkok).**
  - Price health: 0 problems on 6 of 7 days. On 16 Dec 13 US shares (AAPL, NVDA, MSFT and others) had no 15 Dec row:
    Yahoo published the session late. Fixed the same day (commit 50b4385 keeps the newest late session); a re-check
    at 14:35 showed 0 problems.
  - Freshness: all fresh on 6 of 7 days; 12 Dec one crypto price 243 minutes old.
  - **CoinGecko's `/global` refused us (429, too many requests) on 4 of 9 checks** (12, 17 Dec twice, 18 Dec). On
    those days the market overview had 15 readings instead of 17. Since 17 Dec a refused reading is kept for up to an
    hour, which hides the gap but not the cause. Two separate files call the same endpoint (`market_overview.py`,
    `market_gauges.py`) (F9).
  - Recorders (futures, open interest, report dates for 503 shares) and SEC filings: ok every day since they started.
  - Radar runs failed: 0 every day.
- **Daily video.** 7 of 7 made and published. On **17 Dec the AI script left out five parts** (stock mood, equities,
  crypto mood, crypto, horizon), so the video used the plain template script (F8). The weather was "stormy" on all 7
  videos, including 19 Dec after the rally (G5). No number-check rejections appear in the logs this week.
- **Breaking-news log:** stored in the database (Admin › Bulletins), not in the public logs, so not read here. One
  special video was made on 17 Dec.

## 3. AI releases this week (12–19 Dec 2026)

What the app uses now (`ai_providers.py`): Claude `claude-sonnet-5-5` (default) and `claude-haiku-5-5` (news tagging);
Grok `grok-4.3` (sentiment, briefing and video scripts) with `grok-4.5` as fallback; ChatGPT `gpt-6-astra`; Gemini
`gemini-4-argon`; Kokoro voice (local, free).

| Release | Date | What it could improve here | How it would be tested before switching |
| --- | --- | --- | --- |
| **Google retires Gemini 4 Argon**: requests naming `gemini-4-argon` are routed to `gemini-4-carbon` | 15 Dec | **Affects us now.** The app's Gemini option names `gemini-4-argon` (unless a `GEMINI_MODEL` secret overrides it), so members who pick Gemini are already answered by Carbon. Same list price ($4 / $20 per million), but Carbon may think longer, which costs more and is slower. One source says new projects can no longer call Argon at all. | F7. |
| **Gemini Decision 2**, a model that returns probabilities for yes/no and rubric questions; $0.10 per million input tokens, output free; preview | 15 Dec | Headline sentiment and news tagging are classification jobs. A probability per headline could be cheaper and better calibrated than a generated score. | A5. |
| **Gradium Full-Duplex TTS**: up to three voices in one synchronized take, emotion tags; free until 31 Dec, then 1 credit per character per speaker | 17 Dec | The daily video has a presenter and a narrator who "may answer back once". | A7 (free to test only until 31 Dec). |
| DeepSeek-V4.1-Flash (14 Dec), Mistral 5 Flash and Nano (17 Dec), Qwen3.8 Flash Next (15 Dec) | — | Cheap general models. No job here is limited by price, and Mistral/Qwen entries come from one tracker only. | No action. |
| Meta Muse Video 2, Gemini Live 1 / Live Duplex 1, StepAudio 3 TTS | 16–17 Dec | One tracker only, no prices, no fal listing. | Watch. |
| Retirements elsewhere: OpenAI shut self-serve fine-tuning (15 Dec); Copilot dropped Claude Fable 5, Haiku 4.5, Grok 4.6 (14 Dec); Claude Opus 4.5 retires 22 Jan 2027 | — | Checked: the code uses none of these. | — |
| Market data APIs | — | Nothing new found. CoinGecko's rate limit is the live issue (F9). | — |

Coverage gap: Google's deprecations table, xAI's release notes and fal's HappyWan page were not opened directly;
the facts above come from two or more secondary sources each, except where marked.

## 4. Proposals

The proof path is the one agreed last week: (1) history before the hold-out, with tests written down first; (2) data
the method has never seen, which from 1 Jan 2027 means the forward window (R3); (3) a paper trial to a minimum number
of ideas set in advance. A good week is never enough.

Most of this week's proposals are groundwork and fixes, because the week produced no research results and no George outcomes.
**No signal is proposed for promotion, demotion or retirement this week**: there is no new out-of-sample evidence.

### R4. Register the forward-window tests before 1 Jan 2027 (most time-critical)

- **What:** by 31 Dec, write down and have both reviewers clear the list of things the forward window (R3) will score:
  P4's scoring rule, G5's weather-lag test, and any of this month's new readings (phase 5) to be tested, each with its
  test, benchmark, minimum number of events and measure. Anything registered after 1 Jan starts its own window from
  its registration date.
- **Why:** R3 starts in 13 days. A test chosen after outcomes are seen is snooped.
- **Proof first:** this *is* the pre-registration; a dated, reviewed file in `docs/research/` and a governance note on
  `reports`.
- **Risk:** none. **Cost:** a few hours of review.

### P4. A write-once idea ledger and a fixed scoring rule before George is turned back on

- **What:** make these a condition for un-pausing George:
  1. **Ledger (write-once).** Every published idea goes into an insert-only record (corrections are new rows, never
     edits). Today each run is kept in `george/history/<stamp>.json`, but with `upsert: true` (can be overwritten), no
     as-of pool list, no code version and no price a member could actually have traded. Capture:
     - identity and timing: idea ID, George version and git commit, funnel versions, summary model ID; asset, asset
       class and the instrument a member would use (share or CFD); direction; publish time and member-notify time (UTC);
     - market state: whether that market was open; reference price with source and time stamp; bid/ask spread;
     - prices: entry rule and the first price tradable after notify (next open for shares, so gaps count); safety exit
       (on a close or intraday); first target; any further target or trailing rule; bar close each stage used;
     - size and time: holding limit or time stop; risk to the safety exit in ATR and percent;
     - context: style/setup and ready or "almost"; George's breadth reading, Tide label and score, sea state, Regime
       and the weather, each with its version; whether an earnings date or central-bank decision falls inside the
       holding period; the full pool list for the run;
     - costs: assumed round-trip cost (spread plus eToro fees) and overnight financing per night for CFDs;
     - candidates considered but not published, flagged, so selection can be checked.
  2. **Scoring rule (fixed before restart, the scorer code can follow):** fill at the first tradable price after
     notify; a gap through the safety exit fills at the open; if stop and target fall in one bar, count the stop;
     result in R after spread, fees and financing, with the worst move against (MAE) and best move for (MFE) per idea;
     holding limit, treatment of "almost" ideas, benchmark, and the minimum number of ideas before any verdict.
     Every later George rule change starts a new version in the ledger.
- **Why:** George has been paused since 14 Dec. Without a write-once, point-in-time ledger his ideas cannot be shown
  to be scored fairly, and the forward window starts 1 Jan.
- **Also:** say what happened to the ideas published 12–13 Dec, which were still open through Tuesday's fall and the
  rally: were their safety exits watched, and were members told George had paused? Score them only as a separate,
  reconstructed group.
- **Proof first:** replay every stored run from 12–13 Dec into the ledger; check every field against the stored JSON
  automatically; test that writing the same run twice is refused; qa-tester checks the Admin view.
- **Risk:** delays George's restart. **Cost:** development time only.

### G6. George's restart and holiday trading

- **What:** do not turn George back on between 21 Dec and 2 Jan; or, if he restarts, mark ideas made in holiday
  sessions and score them separately.
- **Why:** wide spreads, frequent gaps and many members away. The first ideas of the forward window should not be
  judged in the year's thinnest markets.
- **Risk:** a later restart. **Cost:** none.

### G5. Show why the video's weather is "stormy"

- **What:** log, for every daily video and briefing: the mood average, the Tide label and score, the sea score with
  its VIX and Bitcoin-volatility parts, the level before clipping, the final weather and `tides.VERSION`. Use the same
  fields as P4's regime record. No change to the rule. Wording for the next video brief: say the weather describes how
  rough markets are, not which way they are heading, and consider a separate weather for shares and crypto when they
  diverge.
- **Why:** all 7 videos this week said "stormy", including the morning after the S&P 500's biggest two-day rise since
  April 2025 with the VIX near 17. By construction the weather lags: it starts from the news mood averaged across
  markets (crypto included), the Tide uses 30-day momentum with a 5-close hold, the live sea state still averages VIX
  and Bitcoin-volatility percentiles (the v3 split by market in the 12 Dec brief is not live yet), and the result is
  clipped at "stormy", so two weak parts are enough. A +6% three-day jump is itself volatility, so "stormy" is not
  obviously wrong. The problem is that members hear "stormy" as "falling".
- **Proof first:** define the event now (for example, S&P 500 up at least X% within N days from a 20-day low, and a
  crypto equivalent), the minimum number of events and the measure (days for the weather to step up), fixed to one
  weather version, cleared by both reviewers before 1 Jan (R4), and scored once. Rows logged 19–31 Dec fall inside the
  hold-out and are excluded. The Tide and sea parts can also be measured on history before Oct 2024; only the news
  mood part needs the forward window.
- **Risk:** none (logging and wording). **Cost:** none.

### F7. Pin the Gemini option to a model we chose

- **What:** replace the `gemini-4-argon` default with an explicitly chosen model (`gemini-4-carbon`, or the cheaper
  `gemini-4-hydrogen` at $1.50 / $7.50), after a side-by-side check. Check whether a `GEMINI_MODEL` secret is set on
  Render. Log the model version the API reports on every Gemini call, so a silent re-route shows next time.
- **Why:** since 15 Dec the app asks for one model and gets another. Answer length, speed and cost may have changed
  without anyone choosing it; if the stricter report is right, a new key or project would fail outright.
- **Proof first:** last week's 30 stored Navigator and Passage Plan prompts through Carbon and Hydrogen: number-check
  failures, a side-by-side quality rating (engine names hidden) against the stored Argon answers, answer length, time,
  cost per 1,000 answers. Pick Hydrogen only if it rates no worse and has no more number-check failures.
- **Risk:** low; Gemini is a member option. **Cost:** about $1.

### F9. Stop CoinGecko refusing the market overview

- **What:** one cached fetch of `/global` shared by `market_overview.py` and `market_gauges.py`, a back-off after a
  429, and a look at CoinGecko's free registered (demo) key. Show the time stamp of any reading being held.
- **Why:** 429 on 4 of 9 admin checks this week. Since 17 Dec a refused reading is held for up to an hour and shown
  as if current; a trader would rather see the age than a stale number.
- **Proof first:** zero (or a stated maximum) 429 responses in a week of raw worker logs, and no held reading older
  than one hour.
- **Risk:** none to signals. A demo key goes to security-reviewer (keys, handled by Angus only) and its terms
  (attribution, commercial use) to compliance-advisor. **Cost:** free tier; a little upkeep.

### F8. A second AI before the template when the video script comes back incomplete

- **What:** first log why parts were missing (truncated output, token limit, parse failure, or a Grok model change,
  see A1); a plain retry may be enough. If not, ask Claude once before falling back to the template. Log which model
  wrote each script.
- **Why:** on 17 Dec the script left out five parts and members got the template. One day in seven is a small sample.
- **Proof first:** count "left out parts" across all video and briefing logs since launch; replay every failed day
  plus 20 normal days through Claude; add the fallback only if every replayed script passes the number check and the
  section schema.
- **Risk:** a different voice on fallback days. **Cost:** a few cents on the days it is used.

### F10. Make the email delivery check work without widening the sending key

- **What:** the Email check needs to read Resend's record, but the key is send-only (the safer choice). Two options for
  Angus and security-reviewer: (a) a second, separate key used only by the Email check workflow; or (b) Resend's
  delivery webhooks recording delivered/bounced into the database. For (b) the endpoint must verify Resend's
  signature and store only the status and the recipient's domain.
- **Why:** "I didn't get the email" cannot be answered today (failed 17 Dec).
- **Proof first:** security-reviewer reviews the chosen option before any key or endpoint is created; then one test
  email traced end to end, printing domains only (the repository is public).
- **Risk:** a more powerful key if (a). **Cost:** none in money; (b) is a small build.

### A5. Test Gemini Decision 2 for headline scoring (with A1)

- **What:** score stored headlines with Gemini Decision 2 alongside `grok-4.3` (current) and `claude-haiku-5-5`.
- **Why:** it is built for yes/no and rubric questions, returns a probability, and costs $0.10 per million input
  tokens.
- **Proof first:** headlines drawn at random by a fixed rule, with app scores hidden; both Angus and Drew label them and
  their agreement with each other is reported; the label scale and how each model's output maps to it fixed before the
  run; a paired comparison with intervals and a non-inferiority margin set in advance (100 headlines is too few;
  size it from the margin). Then a shadow run (scores stored, not shown).
- **Timing:** a switch changes the inputs of George's news context and the weather's mood. If it cannot be decided
  before 1 Jan, any later switch is a versioned change and is treated as a George rule change in the scorecard.
- **Hold-out note:** A5, A1, F7 and F8 replay stored text and facts dated inside the hold-out period, only to check
  model output against labels or the number check, never against later prices. Angus to confirm this is acceptable
  under the hold-out rule.
- **Risk:** preview model; a new provider key and data terms. **Cost:** about $1 for the test.

### A7. Try Gradium's three-voice model while it is free

- **What:** before 31 Dec, voice 5 real daily-video scripts (presenter plus narrator) with Gradium Full-Duplex and with
  Kokoro.
- **Why:** free until 31 Dec; after that two speakers cost two credits per character.
- **Proof first:** Angus and Drew listen in random order with the engine names hidden; misread numbers counted.
  commercial-analyst prices a month in money before any switch.
- **Risk:** a paid dependency in place of a free local voice; voice cloning out of scope. **Cost:** $0 to 31 Dec.

### F11. Check this week's ECB and Bank of Japan hikes reached the app

- **What:** confirm the 17 Dec ECB and 18 Dec BoJ decisions are in the new central-bank decision table, and note that
  the rate-gap driver uses policy rates only for the Fed and ECB; other banks use a monthly OECD interbank rate that can
  lag a hike by up to a month.
- **Why:** trader-reviewer; the BoJ hike moves the yen rate gap, which this driver is meant to show.
- **Proof first:** read the table rows; if the lag is real, a brief for a policy-rate source goes to both reviewers.
- **Risk:** none. **Cost:** minutes; a new source, if needed, goes to the data-licence review.

### T1. Update this review task's own instructions

- **What:** the stored prompt still says "the Render clock scheduler.py starts missed ones"; that clock was removed
  on 14 Dec. Angus to update the scheduled task's wording (the Supabase-started 5-minute worker starts every job).
- **Cost:** none.

### Classic-app cleanup

The classic Streamlit app was removed on 12 Dec, but these still point at it:

- `README.md`: setup still says create `.streamlit/secrets.toml` and `streamlit run app.py`, and the news and email
  sections refer to Streamlit secrets.
- `HANDOVER.md`: describes the app as "Streamlit, `app.py` (about 11,500 lines)".
- `.github/workflows/checks.yml`: header comment lists "Streamlit checks".
- `.github/workflows/deploy-new-app.yml`: a step named "The classic app's modules".
- `render.yaml`: comment about "the classic app's own Render service".
- `push_notify.py`: falls back to `st.secrets` and refers to `app.py _take_push_open`.
- `i18n.py`, `funnel_stages_component.py`, `tides_view.render_panel`: Streamlit-only code paths (Streamlit is no longer
  in `requirements.txt`).
- `web/src/components/ClassicComponent.jsx`, `web/scripts/components.py`, `web/vite.config.js`: comments describe the
  editors as copied from "the classic app's Python files". The editors are still used, so only the wording and the
  source location need settling.
- Check whether the old classic Render service still exists and costs money.

## 5. Reviewer corrections

Both reviewers ranked **P4** and **G5** first and second; quant-reviewer ranked **F7** third and trader-reviewer
**F9**. Their corrections, all worked in above:

- **quant-reviewer:** register the forward-window tests before 1 Jan (added as R4); P4 overstated the gap (George's runs
  are kept, but overwritable and not point-in-time), so the ledger is now write-once with as-of pool, versions and
  tradable price, and the scoring rule is fixed before restart; P4's check replays every stored run, not one; G5's lag
  is by construction (30-day Tide with 5-close hold, sea state still the old VIX-plus-Bitcoin average, clipped at
  stormy), its event must be defined in advance, and 19–31 Dec rows are excluded; A5 needed two labellers, a fixed
  mapping, a pre-set margin and a larger sample, and a note on timing inside the forward window; F7 adds a quality
  rating and logs the served model; F8 finds the cause first; F9's test counts 429s, not readings (the one-hour hold
  hides them); F10(b) verifies webhook signatures; A7 cannot be truly blind; section 6 overclaimed.
- **trader-reviewer:** the market paragraph now gives the down leg, the expiry caveat, Micron, the BoJ carry-trade
  context, the Fed dot-plot discussion and the holiday calendar; check duplicate runs did not send duplicate alerts;
  P4 needs notify time, tradable price, spread, costs, financing, MAE/MFE, unpublished candidates and the gap and
  same-bar rules; say what happened to the 12–13 Dec ideas; G5 wording for members; new G6 (no restart in holiday
  markets); section 6 retitled and made free of performance claims. Also flagged: the central-bank driver uses only
  Fed and ECB policy rates, others a monthly OECD rate that lags a hike by up to a month; check the 17 Dec ECB and
  18 Dec BoJ decisions are in the new decision table.

## 6. What happened with George this week

George took a break this week while he is being rebuilt, so he made no new trade ideas after 13 December. The jobs
that keep the app's data fresh moved to a single new scheduler, and the app now records company report dates and
central-bank decision dates. George already sees upcoming company reports; central-bank dates are on the calendar
but not yet in his storm warnings, and both will be tested before he relies on them.

US shares fell into Tuesday and then had their strongest two days since April 2025, while Bitcoin stayed flat. One
sharp week says nothing about any rule: George's rules only change after a change has been tested on data it has
never seen. Nothing here is a recommendation to buy or sell.

## Sources

- Week's market moves: [Wall Street weekly summary, 18 Dec 2026](https://vistapglobal.com/wall-street-weekly-market-summary-december-18-2026-stocks-rally-into-record-options-expiry-as-anthropic-tops-2-trillion-and-the-fed-rethinks-its-dot-plot-amzn-ant-crwd-eprx-googl-nvda-p/),
  [FXNX market notes, 18 Dec 2026](https://fxnx.com/en/analysis/archive/2026-12-18),
  [MarketAlleys closing tape, 15 Dec 2026](https://www.marketalleys.com/post/marketalleys-closing-tape-2026-12-15)
- AI releases: [BeevR December 2026 list](https://beevr.ai/blog/ai-model-releases-december-2026),
  [ArtificialWatch releases](https://artificialwatch.com/releases),
  [i10x December 2026](https://i10x.ai/news/ai-model-releases-december-2026-new-llms-down-voice-models-up),
  [RohitAI December 2026](https://rohitai.com/blog/best-ai-models-2026-openai-anthropic-google-xai-deepseek)
- Gemini Argon: [qcode](https://qcode.cc/en/gemini-4-argon-deprecation-december-15.md),
  [aionx](https://aionx.co/gemini-advanced-reviews/gemini-4-argon-deprecation-carbon/)
- Grok: [developersdigest xAI deprecations](https://www.developersdigest.tech/deprecations/xai),
  [aiweekly](https://aiweekly.co/alerts/xai-cuts-grok-api-to-single-model-at-125m)
- Voice and video: [Gradium Full-Duplex TTS](https://gradium.ai/blog/full-duplex-tts-dec-2026),
  [Gradium pricing](https://gradium.ai/pricing),
  [Unite.AI on HappyWan](https://www.unite.ai/alibabas-happywan-arrives-on-fal-with-45-second-ai-video-generation/)
