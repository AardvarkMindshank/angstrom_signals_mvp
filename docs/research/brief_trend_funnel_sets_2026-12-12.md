# Trend funnel: Set changes (brief v2.2, 12 Dec 2026)

Status: v2 takes in both reviews of v1 (trader and quant: GO WITH CHANGES). This check only gets the funnel firing; it
says nothing about whether its Candidates are good trades. A separate study of what followed, on data before the
hold-out, comes before George or anyone relies on them. Only the provided Trend funnel's standard Sets
change; the engine and the funnel format do not. Live Sets change only after the history check and both GOs.

## 0. Why (evidence)

- Funnel audit, 12 Dec (docs/research/funnel_inventory_2026-12-12.md; live run at each market's last close):
  stage 2 "Daily trend + WaveTrend turned up from oversold (WT2 ≤ −53) within 5 closes, still rising" passed
  crypto longs 2/16, crypto shorts 0/167, stock longs 1/313, stock shorts 2/182, commodities 0/3 and 0/13, forex 0/6
  and 0/10. The 5 saved Trend funnels made 1 Candidate alert in 5 days.
- Trader review: in a daily uptrend, WT2 rarely reaches −53 (that depth usually breaks the EMA 20/50 trend), so stage
  2 contradicts stage 1. The 12-hour stage flips against the daily during a pullback and blocks the coins wanted.
- Angus, 12 Dec: "if these funnels don't work then the sets below them don't work or we have the wrong combination of
  sets/signals."

## 1. Proposed changes (standard Sets only)

| Stage | Now | Proposed |
|---|---|---|
| 1 Daily trend (crypto, commodity, forex) / Weekly (stocks) | EMA 20 vs 50 | unchanged |
| 2 Daily trend + WaveTrend turn | crossed up while WT2 ≤ −53 (shorts: down while ≥ +53), within 5 closes, then rising | renamed "WaveTrend turned up from below −30 (a pullback low)" for longs and "WaveTrend turned down from above +30 (a rally high)" for shorts: crossed up while WT2 ≤ −30 (shorts: down while ≥ +30), within 7 closes, then rising. −30 is not "oversold" in the app's words (the big green dot needs −53), so name, purpose and explanation say "pullback low" / "rally high". The 7 is its own constant; the Stochastic Set keeps 5 |
| 3 12-hour EMA 20 vs 50 (crypto, commodity, forex) | in the funnel | removed |
| 4-hour | EMA 20 vs 50 | unchanged in v1; the check reports how long after the stage-2 pass the 4-hour turns back up, then decide |
| 1-hour entry | EMA pullback + momentum + volume ≥ 0.7× | unchanged for crypto and commodities; forex already has no volume line; stocks: volume line removed (the hourly volume pattern makes the open pass and midday fail) |

Earlier member copies keep running unchanged and are offered "Update to the latest provided version".

## 2. History check (pass rates only, no outcomes)

- **Data, crypto:** a frozen Binance set of 1D, 12h, 4h and 1h candles for today's crypto pool, 2021-01-01 to
  2024-10-29, downloaded with the end time set to 29 Oct 2024 in every request, so no hold-out candle is ever
  fetched. Stored with a manifest and hashes. Its reader is a new module outside signal_library (research_binance.py,
  `research_dataset = True`, hold-out rows dropped on read, file hashes recorded like FrozenDailyCandles), so no
  certified file changes; it gets a code review. A coin joins the pool only once Binance has enough history for it
  (its listing date plus the warm-up the Sets need), so unlisted coins don't show as Unknowns. research_guard.cut runs
  before any weekly or 4-hour grouping; the part week of 28–29 Oct 2024 is dropped.
- **Stocks:** stages 1–2 only, on the existing frozen daily set (61 shares). Commodities and forex: not checked in v1
  (no history before the hold-out in this repo); their stage-2 change ships on logic only, said in the report. The
  stocks' hourly volume change is also logic only.
- **Replay with the live code, no new engine:** funnel_runner.run_funnel with an in-memory store, stepping `now`
  every hour; each check is prism.run_now(doc, assets, replay=(research run, cutoff)) with replay_research.accept.
  So latest_close, funnel.record (two Nos to leave, one No at the entry), latching and first-pass rules are the live
  ones. The in-memory store copies `claim` (each stage once per close), so the daily stage runs once a day, not every
  hour. Coins are split across worker processes (each coin's state is independent). A two-week pilot is timed before
  the full run.
- **Report (per market, direction, year):** each stage's pass rate given the stages above, and stage 2 as a share of
  assets holding stage 1; new Candidate alerts per week per 100 assets (median, 10th–90th percentile), share of weeks
  with none; how long Candidates last; distinct coins per year; Unknown rate per stage; hours from the stage-2 pass to
  the 4-hour stage passing, and the share of stage-2 passes where the 4-hour never passes before stage 2 lapses. Survivorship: today's pool leaves out coins that died (LUNA, FTT): long rates read high and short rates
  read low (their crash-phase shorts are missing).
  No returns are looked at.
- **Settings fixed before the run:** −30/+30, 7 closes, one setting for all markets and both directions. Allowed if
  the band below is clearly missed: first the line (−20 or −40), then the window (5 or 10 closes); the smallest
  change that meets the band is taken;
  every setting tried is listed.
- **Target band (written before the run):** new stage-2 passes in a week are 5–20% of the assets holding stage 1 that
  week (a pool with under 20 assets holding stage 1: at least one new pass a month); crypto long and short new Candidate alerts 1–5 per week per 100 coins (median).
- **Must-pass (rule checks):** no new long Candidate alert while the daily EMA 20 is below EMA 50 (and the mirror for shorts);
  at least one Bitcoin short Candidate in May–Jun 2022; at least one Bitcoin long Candidate between 1 Oct 2023 and
  31 Mar 2024. If one fails, the rule is fixed, not the case.
