# Settings-model build status (19 Dec 2026, branch fixes-signals-2)

Approved by Angus 18 Dec 18:41 ("Ok": plan v2.1 + both recommendations). Spec: docs/design/settings_model.md
(quant + code review must-fixes folded in). Trader (19 Dec): funnels may have 2 stages (Crypto flush) — done.

## Done (commits 92177fd1 … WIP 5b)
- momentum.twelve_month@2 (month_end_return_pct / month_end_direction), v1 removed; tests.
- group_library: Long-term trend Group; highs-lows "New low since listing"; VWAP "Crossed both ways" + explicit Below.
- signal_groups/settings.py: settle_group / settle_set(doc, chart, direction, market) / settle_both / mirror_rule /
  swap_when (follows_direction) / check_mirrors / BENCHMARKS (M1 subject {"benchmark": true}).
- validate.py: validate_set/group refuse unsettled docs; validate_stored_set/group check every combination.
- fields.py MIRRORS + mirrors_for.
- provided.py: 18 Groups (mirrors, charts), 19 Sets (job, charts, direction, display), FUNNELS (11), RETIRED_GROUPS,
  HELD_BACK_*, FORWARD_ONLY_SETS. tests/test_settings_model.py (all pass).
- prism.run_now(chart, direction long/short/both) + combine() cell; prism.asset_market.
- funnel_runner.stage_doc (settled per stage; answers keyed by settled hash); funnel_spec.validate settles.
- prism.provided_groups -> provided.groups (legacy_groups kept); prism.demo_sets -> provided.sets (legacy_sets kept;
  tests' fixtures repointed to legacy_sets).
- Group editor (lattice_editor) carries settings (model["settings"]); Set editor (lattice_sets) carries settings,
  group "chart":"set", benchmark subject, "is one of" lines (Python side only — JS still to do).

## Update 19 Dec, night: visible parts and signals
- Radar: scans keep chart and direction in their source JSON (no database change); scheduled runs latch each side
  ("|short" keys); pickers with greyed choices; ▲ Yes / ▼ Yes / ▲▼ / Tight range cells, tap-through, side filter.
- Set cards say what they offer; Set editor "is one of" lines; Sets page Open menu by job, About this Set.
- Funnel direction change restarts places (direction saved with each stage; no database change).
- ta.divergence@2 (quant must-fixes): oscillator inside the signal on the last W candles, rounded to 9 figures;
  certification needs 20 readings per setting, WaveTrend Group settings certified as their own settings; real crypto
  1h/4h datasets (reports branch data/prices_1h, cut on read). All pass on real daily (AAPL slice fixed) and real
  1h/4h; structure.breaks and Trend's parts pass on real 1h/4h. Quant results review pending.
- Coin-list step 0 done (data-probe run 50374414266): the archive keeps VEN, BCC, BCHABC, LEND, ERD, NPXS, XZC
  pairs (1d and 1h); LUNAUSDT runs on to 2026 (old and new LUNA share the symbol: split at May 2022).
- Not done: Groups page chart picker (Try uses the default chart), asset page both directions, coin list steps 1-4,
  translations, reviews, certification run, push.

## Update 19 Dec, later: the back end is switched over
- Provided funnels = the 11 until docs/design/funnels_and_positions.md is agreed and built (funnel_templates.provided_funnel / kind_of, funnel editor KINDS/ABOUT, market fit; George
  keeps legacy_funnel until rebuilt); funnels may have 2 stages; short-side Set names (trader-checked).
- Set cards by job (one card per Set); table columns, history, why panel, matrix, Group preview and inspector settle
  before evaluating; Groups SQL regenerated; About texts for new and merged Groups; catalogue doc regenerated.
- Full suite: only the 8 expected failures (certification x1, replay golden, sequences x3 — replay refuses
  uncertified code —, i18n x2, perspectives).
- Next: UI (step 3 below), then the migration (step 4), signals (6), coin list (7), finish (8).

## Failing earlier (31): expected until the end — test_21 certification, replay live_golden, sequences x3 (replay
refuses uncertified code), i18n x2, signal_library_docs (regen catalogue doc), perspectives.
To fix (consumers of the old provided Sets/funnels): market_fit x5, provided_open x4, advisor_guide x3, plans x2,
navigator x2, funnel_editor x2, what_followed, service, provided_library, advisor.

## To do, in order
1. Funnels: rebuild provided funnels from provided.FUNNELS (funnel_templates.provided_funnel / kind_of /
   funnel_editor.template, KINDS, follow() — direction now a setting, no long/short twin swap); market_fit; plans.
2. Other consumers of demo_sets: table_columns (settle per column: chart+direction from user_preferences),
   navigator_tools, prism_board(+check), prism_view, service/funnels_page, service/prism_page, service/app.py:416,
   what_followed(_run), evidence, set_cards (twin merging goes), perspectives, advisor, group_library.about feeds,
   video/library_dates (legacy ok), funnel_stages_check.
3. UI: Radar scan row pickers (chart, direction default Both) + cell ▲ Yes/▼ Yes/No/?/▲▼/Tight range + tap detail +
   sort/filter per direction; Sets page Open menu by job, About this Set (long/short rules, combos statuses);
   Set editor JS: "is one of" lines, chart/direction display, the Groups-editor fixes (trash, phone, wrap, cards,
   plain names, translations); Groups page chart picker for merged Groups, WaveTrend both counts; asset page both
   directions. Statuses per combination (Untested etc., held back / forward only reasons).
4. DB migration (security-reviewer): prism_scans.direction ('both' default) + chart, prism_save_scan params,
   prism_scan_latches key + direction; funnel_save bumps stages_version on direction change.
5. SQL: regenerate sql/2026-11-15_provided_groups.sql (RETIRED += provided.RETIRED_GROUPS).
6. Signals: ta.divergence pivot dating fix + real crypto 4h/1h dev-data checks (weekends, funding hours), per
   setting incl. WaveTrend active 5/10; Trend + structure.breaks on real crypto 4h before B2/C4 4h claim cards;
   dates.rate_decision requires drop "candles"; upside-down price test; never-coincide per Group pair (dev data).
7. Coin-list rebuild (plan section e).
8. Translations, catalogue doc, live_golden fixture, perspectives test, full suite, QA + UI review, code review,
   security review (migration), certification once, rebase/push main, rebuild-batch-c, SQL link to Angus.

## Coin list frozen, 19 Dec 2026
Build 4 is the research coin list: GitHub run 50436680283, commit 052b7c3a, reports branch
coin_list/2026-12-19_0521/coin_list/, coin_list.json sha256
c0fa152438cd5f707b10f6a2ec334da7fb7fd3705bf83e8ac8b3079e4c52b3b3. Quant and trader reviews: GO, no must-fix.
Full top 100 from 2020-09; months before that hold every coin that met the rules (few USDT pairs then).
- MAP CHECK "review" lines, all reviewed (trader): AGI→AGIX and BQX→VGX have no prices on one side (no effect);
  BZRX→OOKI, GAL→G and VIDT step in months the coin wasn't listed (no effect); MC→BEAMX +53% in 2023-11 is BEAM's
  real November 2023 rally. Large "ok" steps GXS→REI −33% (2022-04) and BTT→BTTC −25% (Jan 2022) are real moves.
- FIRO 2021-02 judged on daily rules only: its XZC→FIRO swap (pause 26–28 Jan, edge days 25 and 29 Jan) leaves
  48 of the look-back week's hours, under the 84 needed.
Rules every study using the list must follow (design checklist):
- Swap pauses are found from later data (a new pair within 21 days), not from announcements: say so in the write-up.
- Never carry a held position's price across a halt (coins.*.halts: LUNA-OLD, FTT, CVC, KEY).
- Don't enter a coin whose last trading day falls in the month's first days (AGIX and OCEAN in 2024-07 merged into
  FET on 1 Jul); model a merged coin's exit at its last day.
- Exits on delisting: use the announcement date where recorded; BTCST has none, so use its last trading day.
- BZRX→OOKI's switch step (2.03) is over the review limit: drop that day or report with and without it.
- A FAILED date keeps a coin out of later lists; it is not an exit signal for a coin already held.
Code since the freeze: the spin-off join no longer uses pandas' deprecated rsuffix (same result).

## Status, 19 Dec 2026 (early hours UTC)
Steps 1–6 built (step 4 needed no migration: chart and direction live in each scan's and stage's saved JSON).
Reviews done and their fixes in:
- Trader + quant on the claim cards: names (C4 both ways, E4, D3, F3, M1 month-end, C1 "Brief dip"), claims written
  for both sides and judged after eToro's costs, shared card rule (provided.CARD_RULE), combos, funnels (Crypto pullback
  without the 4h Trend stage and C1 holding its 5-close episode; day funnels start with Trend 1D, not M1; Shares
  pullback long only; short funnel names). First batch 40 claims, α 0.04; later batch 6, α 0.01.
- Code review: Sets made from provided Groups settle; Radar re-arm and latches per side and chart; seed SQL on
  divergence v2; history/column keys and study lookups per settled side (column_answers.def_hash, perspectives.study_for);
  CI board checks on the older Sets; funnel runner survives a Set that can't settle; settle reasons translatable.
- QA + UI review: crash on "not used here", badge counts, short names on ▼, benchmark subject picker, not offered never
  a silent No, asset page side reasons, phone layouts, one name per chart/direction, market icons on Set cards.
- A funnel shows its weakest stage's status (provided.status_of / funnel_status); a no-edge combination shows red.
Left for the test phase: the studies of the provided Sets must key results by the settled document per chart,
direction and market (the lookups already do). Upside-down checks for VWAP and the opening range need intraday
fixtures. Live windows are at least 500 candles (range + 260 warm-up), so divergence v2 reads the same live and in
research.
Map of everything: docs/design/signal_map (build.py writes the page from the code).
