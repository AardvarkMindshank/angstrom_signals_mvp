# Weekly review tracker

Every item from the weekly George reviews (scheduled task "Weekly George review", Saturdays 09:39 Bangkok, PR
`weekly-review/<date>`), with where it stands. The development session reads each new review on Saturday, adds its items
here, does what is obviously needed, and asks Angus about the rest. Newest review first.

Status: **done** · **doing** · **waiting for Angus** · **queued** (agreed, not started) · **parked** (decided not now).

## Review of 19 Dec 2026 (docs/research/weekly_review_2026-12-19.md)

| Item | What | Status | Where |
| --- | --- | --- | --- |
| R4 | Register the forward-window tests (P4 scoring rule, G5 weather lag, any phase 5 readings) with both reviewers before 1 Jan 2027 | parked (Angus, 19 Dec): no 31 Dec deadline; each test is registered and reviewed when its study is ready, and its window starts then | — |
| P4 | Write-once idea ledger (point-in-time, tradable price, costs, versions, unpublished candidates) and a fixed scoring rule before George's timer is turned back on; account for the 12–13 Dec ideas | proposed | — |
| G6 | No George restart 21 Dec–2 Jan, or holiday-session ideas scored separately | proposed | — |
| G5 | Log the weather's parts (mood, Tide, sea with VIX and Bitcoin parts, level before clipping, version); member wording "how rough, not which way" | proposed | — |
| F7 | Gemini option still names `gemini-4-argon`, routed to Carbon since 15 Dec: choose Carbon or Hydrogen after a 30-prompt check; log the served model | done 19 Dec (Angus: keep the option, no test): default is Google's `gemini-pro-latest` alias; the served model is logged | ai_providers.py |
| F9 | CoinGecko `/global` 429 on 4 of 9 admin checks: one shared cached fetch, back-off, demo key (security and compliance review); show age of held readings | done 20 Dec: the shared cached fetch with back-off is on main and the admin checks have had no CoinGecko 429 since; the demo key is not needed unless 429s return; showing a held reading's age queued | market_gauges.coingecko_global |
| F8 | Video script left out parts on 17 Dec (template used): find the cause, then a Claude fallback before the template | proposed | daily_video.py |
| F10 | Email check fails: Resend key is send-only. Separate key for the check, or signed delivery webhooks; security-reviewer decides | deferred (Angus, 20 Dec): signed delivery webhooks, security-reviewer first, when more beta testers are joining | .github/scripts/email_check.py |
| F11 | Check the 17 Dec ECB and 18 Dec BoJ hikes are in the decision table; rate-gap driver lags non-Fed/ECB hikes | checked 20 Dec: both days are in the table and every bank has its next date (RBI to Feb 2027, its calendar's end); the rate-gap lag is a signal change, left for the next signal work | signal_library/signals_drivers.py |
| A5 | Gemini Decision 2 for headline scoring, tested with A1 (two labellers, pre-set margin) | proposed | — |
| A7 | Gradium Full-Duplex TTS (presenter plus narrator), free to test until 31 Dec | parked (Angus, 19 Dec): it will charge later; today's free voice is good enough | — |
| T1 | This review task's prompt still mentions the removed Render clock; Angus to update the wording | queued (Angus, 19 Dec: Claude updates it) (the review task's own prompt; the pick-up was rescheduled with its wording as set) | — |
| C1 | Classic-app cleanup: README, HANDOVER, checks.yml, deploy-new-app.yml, render.yaml, push_notify.py, Streamlit-only code paths, ClassicComponent comments; check the old Render service is gone | queued (Angus, 19 Dec) | weekly_review_2026-12-19.md |

## Review of 12 Dec 2026 (PR #5)

| Item | What | Status | Where |
| --- | --- | --- | --- |
| P1 | George's scorecard: log every idea at publish, score outcomes in R after costs, no lookahead | queued (first in line after the scheduler) | — |
| P2.1 | George ran in 2 of 6 slots: reliable schedule | done 14 Dec 2026 (Angus): no Render clock; the Supabase-started 5-minute job (alerts.yml) starts every timed job; George's timer paused during the rebuild | .github/workflows/alerts.yml, george.yml |
| P2.1b | Admin › System line "George last ran X hours ago" | queued | — |
| P2.2 | George's market readings identical across 4 runs | queued (check stored answers vs fresh) | — |
| P2.3 | Daily video screens still aimed at the classic app (failed 11 of 12) | done 12 Dec: aimed at the React app, tested | video/daily_screens.js |
| P2.3b | Admin warning when fresh video screens fail | queued | — |
| P2.4 | Classic-app checks turn every PR red | done 12 Dec: classic app and its checks removed | — |
| P3 | Test (not ship) trend-aware dips and storm sizing | queued, needs P1 first; brief to both reviewers | — |
| D1 | Trailing stop: re-run on the right question | parked: to be redone as George's exit rules (Angus, 11 Dec) | — |
| D2 | Cycle reading parked for George | parked | — |
| D3 | No crash-playbook re-entry rule | done (nothing encoded) | — |
| G3 | Crypto storm signal study | queued | — |
| G4 | Commodity fear gauges (OVX, GVZ) | queued (backlog) | docs/backlog.md |
| R3 | Forward hold-out window from 1 Jan 2027; lock each study's tests before its first run | done 12 Dec: approved by Angus, on condition the 30 Oct 2024 hold-out stays protected for every other test; enforced in code (research_guard.cut in every study loader; Apr 2025 dropped from the crash must-pass) | docs/workstreams/research.md, research_guard.py |
| A1 | Sentiment model check (Grok retirement risk), about $1 | queued | — |
| A2–A4 | gpt-6.3-astra, Gradium voice, HappyWan clip: test when priced; HappyWan shown to Angus first | queued | — |
| F3 | Bitcoin's missing 10 Dec close; check for missing crypto days | queued | — |
| F4 | FOMC days in the calendar's storm window ahead of time | doing: central-bank decision table, Next rate decision signal and weekly calendar check added 16 Dec (phase 5 C1); feeding the storm window still open | phase 5 C1 |
| F5 | 33 stocks with no earnings date; monthly re-check, list in Admin | done 17 Dec: count is shares only and unwatched shares are looked up daily (15 Dec); Admin watch shows 0 of 104 with no date | market_extras.py, admin_watch.py |
| F6 | Freshness watch should name the stale item | done: Admin › System › Freshness lists each stale item by name (checked 19 Dec) | web/src/pages/admin/Admin.jsx |
