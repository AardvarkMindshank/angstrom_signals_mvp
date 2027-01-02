# Weekly review tracker

Every item from the weekly George reviews (scheduled task "Weekly George review", Saturdays 09:39 Bangkok, PR
`weekly-review/<date>`), with where it stands. The development session reads each new review on Saturday, adds its items
here, does what is obviously needed, and asks Angus about the rest. Newest review first.

Status: **done** · **doing** · **waiting for Angus** · **queued** (agreed, not started) · **parked** (decided not now).

## Review of 2 Jan 2027 (docs/research/weekly_review_2027-01-02.md)

| Item | What | Status | Where |
| --- | --- | --- | --- |
| P7 | George's ideas job (writing since 30 Dec, first records from the `george-ideas` work branch) against P4's agreed pause: confirm as a sealed, never-scored trial run from the 29 Dec close (both reviewers recommend) or pause; stop branch runs writing to the production bucket; review George's trading rules (breakout funnels, +20 threshold); trade.md §9's 1 Jan start moves to the first counted idea; the 26 Dec restart calendar and its weekend-financing line superseded | waiting for Angus (2 Jan, 10:50): checked and true: main's george_ideas.py writes each close's ideas and scores but no prices, plan or safety exit. Recommended: keep it running as a trial that is never scored. The branch trigger is removed on this branch | george-ideas.yml, george_ideas.py, docs/design/trade.md §9 |
| P4 (specified) | The write-time record (who and what incl. the sentiment and news model IDs, time, fixed prices and plan, reference size, context, data health, hash anchored outside the bucket) and the scoring rules (which file counts, repeats, one bet, fill, gaps, same bar, horizon, headline vs a benchmark, costs, fixed test cases), reviewed by quant-reviewer and head-trader before the first counted idea | parked until Angus returns to George (his rule: the signals, Groups, Sets and funnels come first) | weekly_review_2027-01-02.md §4 |
| F14 | Recurrence count per fault (H15 Yahoo commodity rows, H14 EIA stocks); the Databento probe's pass mark against exchange settlements written before it runs | part (a) done: H14 and H15 already carry their recurrences in the fixes register. Part (b) queued with the Databento probe, which waits for Angus's account and key | fixes_register.md, backlog (Databento probe) |
| A9 | xAI's next model (Grok 4.8 / 5, closed beta): no switch until an API ID and price; log the served Grok model and a fixed daily headline set to see a silent redirect; a switch starts a new segment of George's record | no switch: done, nothing to do. Logging which Grok model answered: queued; the daily headline check waits until xAI publishes an API name | ai_providers.py, sentiment.py |

## Review of 26 Dec 2026 (docs/research/weekly_review_2026-12-26.md)

| Item | What | Status | Where |
| --- | --- | --- | --- |
| P4 (dated) | George stays paused until the write-once ledger and scorer exist; fill, gap, weekend and same-bar rules and the minimum number of ideas written first; restart calendar (no share, futures or forex idea before Mon 4 Jan; crypto 1–3 Jan scored apart; weekend financing); model IDs and prompt version per idea, a model swap starts a new segment | queued: timetable agreed 26 Dec, part of the money plan (backlog, "how George tries to make money"); he stays paused until the record is built. The model and prompt behind each idea are added to that design. **Seen 2 Jan:** the ideas job has written ideas since 30 Dec without the prices to score them; no record of the pause being lifted (P7, and P4 specified, in the 2 Jan review) | docs/design/trade.md §9 |
| F12 | Keep `main` green: `fastapi` in test requirements, tests before a push to `main`, "red over an hour" a fault for the daily check (45 red runs 21–24 Dec) | done 26 Dec: the data service's packages are in requirements-dev.txt, with a test (since 24 Dec the failing tests had been skipped, not run); red Tests runs are already read by the daily check (fixes register R1). No pre-push hook: the full suite takes 10 minutes, and changes are tested before a push already | .github/workflows, tests/ |
| G5 note | Weather fair → stormy overnight 25–26 Dec with US markets shut: a test case for G5's logging; the screen says when share inputs are stale and that thin books make crypto rougher | closed 26 Dec: explained from saved data. Fri 25 Dec averaged shares +31 and crypto -12 = mildly bullish = fair; Sat 26 Dec is crypto only at the weekend, -32 = bearish = stormy; slack Tide and moderate sea moved neither | daily_video.py, tides.py |
| F13 | Freshness check follows each market's trading hours (cocoa weekend false alarm 19–20 Dec); the 3 of 107 shares with no earnings date since 21 Dec; missed funnel and derivatives slots checked slot by slot | checked 26 Dec. Cocoa was a real fault, not a false alarm: Yahoo's daily series shrank to one row on 19 Dec; fixed 20 Dec (data_fetchers._rebuild_short_future). Shares with no date: Admin › System › Earnings dates names them, looked up again about every 12 hours. Missed slots: late or skipped GitHub starts; the longest funnel gap was 63 min (22 Dec 06:26-07:29 UTC), the longest derivatives gap 2 hours; expected | freshness.py, admin_watch.py |
| P6 | Re-sort queued research under Angus's 24 Dec rule: park P3's and G3's studies (adopt rules on published evidence, scorecard as a record), D1 on the same footing; G4 kept as data; A1 and A5 kept | done 26 Dec under Angus's 24 Dec rule: P3 and G3 parked as studies, D1 stays parked; G4, A1 and A5 kept | this tracker |
| A8 | Sanity check of Claude Sonnet 5.6 against `claude-sonnet-5-5` (30 made-up or anonymised prompts, security-reviewer, margin set first, rollback pinned) | done 26 Dec (Angus: yes): compared on 30 made-up jobs, no real fault from either, 5.6 faster and slightly cheaper; now the default, claude-sonnet-5-5 is the way back | ai_providers.py |

## Review of 19 Dec 2026 (docs/research/weekly_review_2026-12-19.md)

| Item | What | Status | Where |
| --- | --- | --- | --- |
| R4 | Register the forward-window tests (P4 scoring rule, G5 weather lag, any phase 5 readings) with both reviewers before 1 Jan 2027 | parked (Angus, 19 Dec): no 31 Dec deadline; each test is registered and reviewed when its study is ready, and its window starts then | — |
| P4 | Write-once idea ledger (point-in-time, tradable price, costs, versions, unpublished candidates) and a fixed scoring rule before George's timer is turned back on; account for the 12–13 Dec ideas | proposed | — |
| G6 | No George restart 21 Dec–2 Jan, or holiday-session ideas scored separately | overtaken (seen 2 Jan): the ideas job writes from the 29 Dec close; those records fall in the trial segment proposed in P7 (2 Jan) | — |
| G5 | Log the weather's parts (mood, Tide, sea with VIX and Bitcoin parts, level before clipping, version); member wording "how rough, not which way" | closed 26 Dec, not needed: the video already shows its reasons, and the scores are kept in sentiment_history | — |
| F7 | Gemini option still names `gemini-4-argon`, routed to Carbon since 15 Dec: choose Carbon or Hydrogen after a 30-prompt check; log the served model | done 19 Dec (Angus: keep the option, no test): default is Google's `gemini-pro-latest` alias; the served model is logged | ai_providers.py |
| F9 | CoinGecko `/global` 429 on 4 of 9 admin checks: one shared cached fetch, back-off, demo key (security and compliance review); show age of held readings | recurred 22 Dec (Admin watch: market overview stale, 429; 6 of 7 checks fine; missed path not known). About 8,000 fewer provider requests a day since 24 Dec; the daily line keeps watching. Earlier: done 20 Dec: the shared cached fetch with back-off is on main and the admin checks have had no CoinGecko 429 since; the demo key is not needed unless 429s return; showing a held reading's age queued | market_gauges.coingecko_global |
| F8 | Video script left out parts on 17 Dec (template used): find the cause, then a Claude fallback before the template | proposed | daily_video.py |
| F10 | Email check fails: Resend key is send-only. Separate key for the check, or signed delivery webhooks; security-reviewer decides | deferred (Angus, 20 Dec): signed delivery webhooks, security-reviewer first, when more beta testers are joining | .github/scripts/email_check.py |
| F11 | Check the 17 Dec ECB and 18 Dec BoJ hikes are in the decision table; rate-gap driver lags non-Fed/ECB hikes | checked 20 Dec: both days are in the table and every bank has its next date (RBI to Feb 2027, its calendar's end); the rate-gap lag is a signal change, left for the next signal work | signal_library/signals_drivers.py |
| A5 | Gemini Decision 2 for headline scoring, tested with A1 (two labellers, pre-set margin) | proposed | — |
| A7 | Gradium Full-Duplex TTS (presenter plus narrator), free to test until 31 Dec | parked (Angus, 19 Dec): it will charge later; today's free voice is good enough | — |
| T1 | This review task's prompt still mentions the removed Render clock; Angus to update the wording | done (seen 26 Dec: the prompt names the Supabase-started worker and the Render clock's removal) | — |
| C1 | Classic-app cleanup: README, HANDOVER, checks.yml, deploy-new-app.yml, render.yaml, push_notify.py, Streamlit-only code paths, ClassicComponent comments; check the old Render service is gone | queued (Angus, 19 Dec) | weekly_review_2026-12-19.md |

## Review of 12 Dec 2026 (PR #5)

| Item | What | Status | Where |
| --- | --- | --- | --- |
| P1 | George's scorecard: log every idea at publish, score outcomes in R after costs, no lookahead | queued (first in line after the scheduler) | — |
| P2.1 | George ran in 2 of 6 slots: reliable schedule | done 14 Dec 2026 (Angus): no Render clock; the Supabase-started 5-minute job (alerts.yml) starts every timed job; George's timer paused during the rebuild | .github/workflows/alerts.yml, george.yml |
| P2.1b | Admin › System line "George last ran X hours ago" | done 31 Dec (seen 2 Jan): Admin watch GEORGE IDEAS lines per market give the close read and the close expected | admin_watch.py |
| P2.2 | George's market readings identical across 4 runs | overtaken 30 Dec (seen 2 Jan): the code behind them was removed; ideas come from the provided funnels | — |
| P2.3 | Daily video screens still aimed at the classic app (failed 11 of 12) | done 12 Dec: aimed at the React app, tested | video/daily_screens.js |
| P2.3b | Admin warning when fresh video screens fail | queued | — |
| P2.4 | Classic-app checks turn every PR red | done 12 Dec: classic app and its checks removed | — |
| P3 | Test (not ship) trend-aware dips and storm sizing | parked 26 Dec (Angus's 24 Dec rule: no study a few years of data can't settle) | — |
| D1 | Trailing stop: re-run on the right question | parked: to be redone as George's exit rules (Angus, 11 Dec) | — |
| D2 | Cycle reading parked for George | parked | — |
| D3 | No crash-playbook re-entry rule | done (nothing encoded) | — |
| G3 | Crypto storm signal study | parked 26 Dec (same rule as P3) | — |
| G4 | Commodity fear gauges (OVX, GVZ) | queued (backlog) | docs/backlog.md |
| R3 | Forward hold-out window from 1 Jan 2027; lock each study's tests before its first run | done 12 Dec: approved by Angus, on condition the 30 Oct 2024 hold-out stays protected for every other test; enforced in code (research_guard.cut in every study loader; Apr 2025 dropped from the crash must-pass) | docs/workstreams/research.md, research_guard.py |
| A1 | Sentiment model check (Grok retirement risk), about $1 | queued | — |
| A2–A4 | gpt-6.3-astra, Gradium voice, HappyWan clip: test when priced; HappyWan shown to Angus first | queued | — |
| F3 | Bitcoin's missing 10 Dec close; check for missing crypto days | queued | — |
| F4 | FOMC days in the calendar's storm window ahead of time | doing: central-bank decision table, Next rate decision signal and weekly calendar check added 16 Dec (phase 5 C1); feeding the storm window still open | phase 5 C1 |
| F5 | 33 stocks with no earnings date; monthly re-check, list in Admin | done 17 Dec: count is shares only and unwatched shares are looked up daily (15 Dec); Admin watch shows 0 of 104 with no date | market_extras.py, admin_watch.py |
| F6 | Freshness watch should name the stale item | done: Admin › System › Freshness lists each stale item by name (checked 19 Dec) | web/src/pages/admin/Admin.jsx |
