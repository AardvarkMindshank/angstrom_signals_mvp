# Weekly review tracker

Every item from the weekly George reviews (scheduled task "Weekly George review", Saturdays 09:39 Bangkok, PR
`weekly-review/<date>`), with where it stands. The development session reads each new review on Saturday, adds its items
here, does what is obviously needed, and asks Angus about the rest. Newest review first.

Status: **done** · **doing** · **waiting for Angus** · **queued** (agreed, not started) · **parked** (decided not now).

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
| F4 | FOMC days in the calendar's storm window ahead of time | queued | — |
| F5 | 33 stocks with no earnings date; monthly re-check, list in Admin | queued | — |
| F6 | Freshness watch should name the stale item | queued | — |
