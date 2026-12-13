# Workstream 2: Architecture and code

Owns: the server (service/*), data jobs and GitHub workflows, George's engine (george.py and what grows from it), the
eToro and social integrations, Supabase. Standard: a senior engineer for a trading platform: correct first, then fast,
then simple; no feature that brings ongoing pain (database load, upkeep) without saying so first.

Before building: the rule comes from research (docs/workstreams/research.md) or docs/backlog.md; the look comes from an
approved mock-up (docs/workstreams/ui.md). Don't invent trading logic in code.

Every change: tests (pytest; web: vite build), translations (web/scripts/words.py, i18n_check.py; locales/*.json;
never `git add web/public/words`), a code-reviewer pass for anything touching money, orders, keys or member data.

Known facts: docs/backend.md, docs/etoro_api_findings.md (trades work on the demo; closing had an issue on eToro's
side), docs/backlog.md. GitHub runners: use data-api.binance.vision (api.binance.com is blocked in the US).
Certified files that need re-certification to change: scoring.py, chart_data.py, signal_library/*, signals_v2.py,
score_colours.py, regime.py, liquidation_levels.py, ta_core.py (one copy of each basic indicator).
