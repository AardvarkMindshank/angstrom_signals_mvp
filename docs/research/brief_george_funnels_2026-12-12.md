# George's funnels: logic brief (fix-plan #1), 12 Dec 2026

Status: v2.3. v1 reviewed by trader-reviewer and quant-reviewer (both GO WITH CHANGES); all their changes are taken in
below, plus both reviewers' v2 changes (v2.2). Logic only: no funnel code changes until v2.3 has a GO from both and Angus has confirmed the points in section 0.

## 0. Angus's words, and what still needs his yes

- Timing, Angus 12 Dec: "if a test near the end of the funnel has a 15 minute time base … step of a funnel needs to be
  run as often as its time base." On the design written from it: "Ok I think your logic above is solid … You can
  proceed."
- Funnels are filters, Angus 12 Dec: "The whole idea of a funnel is that each step of the funnel serves as a filter to
  the preceding step. So only those assets that qualify get through that gate into the next one and eventually into
  Candidates."
- NOT yet confirmed by Angus (proposals, section 5): one pullback-in-trend funnel per side replacing the separate
  trend and dip funnels; no counter-trend new ideas; commodities paused until their prices are roll-adjusted; the caps.

## 1. What is wrong today (evidence: George's run of 11 Dec 20:58 UTC, counts from the log)

1. **Timing.** George runs every 4 hours (in practice GitHub started it twice in two days). Each run checks the stages
   top down, each at its latest closed candle, so the 1-hour gate sees one of four 1-hour candles per window.
2. **Gates that let nothing through.** Trend funnel, daily WaveTrend turn: 0 of 36 (crypto), 0 of 18 (equity), 0 of 13
   (commodity), 0 of 10 (forex). Dip/rally 4-hour momentum extreme: crypto 30 → 1, commodity 7 → 0. Last gates 2 → 0,
   4 → 0, 10 → 0. One candidate across four markets.
3. **Gates that contradict each other.** A daily dip deep enough to be oversold turns the 12-hour and 4-hour trends
   down, so the lower stages reject what the daily stage wants.
4. **Counter-trend funnels by default** (bottom warnings in a downtrend, top warnings in an uptrend).
5. **Forex market state** from breadth, which depends on how each pair is quoted.

## 2. Timing: each gate is checked as often as its candle closes

- Each gate is checked when a new candle of its timeframe closes. Funnels stay strict filters: an asset is checked at
  gate N only if it passes gates 1 … N−1 now. A slower gate's last answer stands until its next candle closes.
- **Check-time rule:** at check time t, a gate uses only candles whose end time (plus the data provider's delay) is at
  or before t. The same rule is used in the replay (section 6).
- Data delays used by the rule: crypto 1 minute; equities, forex and commodities (Yahoo) 15 minutes.
- Every window is written in time per market, not in candles (equities have two 4-hour blocks per session, 09:30 and
  13:30; crypto has six a day; forex trades 24 hours on weekdays).
- Each gate's answer is stored with its candle close, so the page can say when each step passed.
- Needs a reliable clock: the Render scheduler (fix-plan #2) dispatching George every 15 minutes; each run does only
  the gates whose candle has closed since the last run. Equity 1-hour and 4-hour gates run in the regular session only.

## 3. The funnel: a pullback in a trend (long; shorts mirror every line)

| Gate | Timeframe | Question | Rule |
|---|---|---|---|
| 1 Direction | daily | Is it in an uptrend? | EMA 20 above EMA 50, and close above EMA 50 |
| 2 Bigger picture | weekly | Does the weekly agree? | weekly EMA 20 above EMA 50 (same definition as gate 1). Mixed market: also the daily EMA 50 rising (EMA 50 today above EMA 50 five daily closes ago) |
| 3 Pullback | daily | Has it really pulled back, without breaking the trend? | within the last 10 daily closes, a close at or above the highest close of the 20 daily closes before it (a 20-day high), and since then the low has fallen at least 1 ATR below that highest close; and on or after the day of that high, within the last 5 daily candles (today included), the low was at or below EMA 20 + 0.5 ATR; and today's close is above EMA 50 |
| 4 Turn | 4-hour | Has the pullback started to turn up? | after the earliest gate-3 touch in its 5-candle window: Stoch RSI (14, 14, 3, 3) crossed up with %K below 50 at the cross, or a 4-hour close above the previous 4-hour high; within the last 24 hours (crypto); 24 trading hours (forex, weekend excluded) or the last 2 sessions (equities) |
| 5 Entry | 1-hour | Is there an entry now? | today's entry rule (back above the 1-hour EMA 20, a higher close or a full-sized green candle, 1-hour EMA 20 above EMA 50). Volume at least 0.7× its 20-candle average (volume.relative), except: no volume test for forex; for equities, not applied to the first and last bar of the session |
| 6 Room | levels | Is there room? | room to the nearest resistance zone ÷ risk from the average entry to "wrong if" is at least 1.5; with no resistance zone within 3 ATR, room counts as 3 ATR and the 1.5 still applies (so risk can be at most 2 ATR). Target 1 stays at +1 ATR for taking part of the profit |

- Definitions: "today" is the latest closed daily candle under the check-time rule. ATR is ATR 14 on the daily
  candles, from the latest closed candle. EMAs are on closes. The equities' 13:30 4-hour block (2.5 hours) counts
  as a full block.
- Precise rules (quant final check):
  - Gate 2: the weekly gate is EMA 20 above EMA 50 only (no weekly close test). Forex has no mixed-market rule; each
    pair uses gate 2 as written.
  - Gate 3: measured from the most recent 20-day high in the 10-close window; the touch uses that day's EMA 20 and ATR.
  - Gate 4: only 4-hour candles that open on or after the open of the touch day count. Stoch RSI on OHLC4, as the
    library (signals_sonar.py); a cross up is %K crossing above %D.
  - Gate 6: room is from the average entry to the near edge of the nearest Sonar resistance zone; liquidation clusters
    don't count. In the replay the ladder has no liquidation or max-pain steps (no history of them before the cut).
- Gates 1–4 passed: **Setting up** (the watch-list). Gates 5 and 6 passed: **Ready** (a candidate).
- Money flow (Sonar) is shown as a confirming tag on each candidate, not used as a gate (none for forex, noisy for coins).
- Gates 3 and 4 need fields the signal library doesn't have: the low's distance from an average, "a close at a 20-day
  high within N closes" and "Stoch RSI %K at the cross". Adding them changes certified files (signal_library), so they
  are added with re-certification, not worked around.

## 4. Candidates are kept until they stop being valid

Once Ready, a candidate stays on the list (with the time it became Ready) until the first of:
- before the entry fills: price trades through "wrong if", or target 1 is reached first (the move went without us);
- gate 1 fails (the trend has flipped);
- the entry zone (the ladder's range from plan_levels) not reached within 5 daily closes;
- equities: from 3 trading days before earnings until the day after, no new Ready; an open candidate that would cross
  its earnings date is dropped.

A later check in which gate 5 no longer passes is not a reason to drop it. After a fill it becomes position
monitoring (the next brief).

## 5. Market state and playbook (proposals for Angus)

- One pullback-in-trend funnel per side replaces today's separate trend and dip funnels.
- Crypto and equities: breadth as today (60% / 40%). Uptrend: long pullbacks only. Downtrend: short pullbacks only.
  Mixed: both sides, with gate 2's extra rule.
- Forex: no market-wide breadth; each pair's own gate 1 decides its side. At most one idea per currency per direction
  (so five dollar pairs can't all be the same dollar trade).
- Crypto: at most 3 ideas at a time (they are mostly one bet on Bitcoin).
- Tie-break for every cap: earliest Ready first, then the higher room ratio, then the bigger asset by rank.
- Equities: at most 2 Ready per sector and 5 equity ideas in total.
- Commodities: paused from George's new ideas until their prices are roll-adjusted (fix-plan #3); today's EMAs and ATR
  jump at every futures roll.
- No counter-trend new ideas. The top and bottom warnings move to open-position monitoring.

## 6. Checking the gates before going live (pass rates only, no outcomes)

- **Hold-out protected:** data up to 29 Oct 2024 only. research_guard.cut is applied to daily and hourly data BEFORE
  weekly and 4-hour candles are built (the weekly candle starting 28 Oct 2024 runs into the hold-out); a test covers it.
- **Which markets:** crypto, all six gates (hourly coin history before the cut exists). Equities and forex: gates 1–3
  only, because the app's 1-hour history (Yahoo, last 729 days) starts inside the hold-out; the 2025–26 intraday data
  is never used in its place.
- **Settings, written down before the first run** (value used; range allowed if the pass rates are clearly off,
  chosen once and not tuned again on the same data):
  - EMAs 20 / 50 (fixed); ATR 14 (fixed); Stoch RSI 14, 14, 3, 3 (fixed); breadth 60% / 40% (fixed).
  - Gate 2 "EMA 50 rising": 5 closes (3–10).
  - Gate 3: 20-day high (20, fixed) within 10 closes (5–15); drop from the high 1 ATR (0.75–1.5); touch within
    5 candles (3–7) at EMA 20 + 0.5 ATR (0.25–1.0).
  - Gate 4: %K below 50 (40–50) at the cross; window 24 hours crypto / 24 trading hours forex / 2 sessions equities (12–48 hours / 1–3 sessions).
  - Gate 5: volume 0.7× (0.5–1.0) of the 20-candle average.
  - Gate 6: room 1.5 (1.2–2.0); no-zone room 3 ATR (2–4).
  - Expiry: entry zone not reached in 5 daily closes (3–10). Earnings: 3 trading days before (2–5).
  - Caps: crypto 3; forex one per currency and direction; equities 2 per sector, 5 in total (fixed).
- **Report**, per market, gate and period (2021 bull, 2022 bear, 2023–24): each gate's pass rate given the gates above
  it; Ready per week (median and 10th–90th percentile); share of weeks with no Ready; distinct assets that became Ready;
  gate 6's pass rate on its own.
- **Must-pass cases (before the hold-out):** no crypto long Ready between 1 May and 30 Sep 2022; Bitcoin reaches
  Ready (not only Setting up) at least once between 1 Oct 2023 and 31 Mar 2024. If a case fails, the rule is fixed,
  not the case. Bitcoin counts as Ready before the crypto cap is applied.
- **Survivorship:** today's pools flatter long pass rates; the report says so.
- Aim: per market, a few assets Setting up and roughly 1–5 Ready in a typical week; no gate that passes almost
  everything or almost nothing.

## 7. Out of scope here

Open-position monitoring (next brief), the scorecard (parked), cyclicals (parked), the George page mock-up (after the
logic is agreed).
