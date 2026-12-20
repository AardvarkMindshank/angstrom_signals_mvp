# Edge Watch: a continuous, rule-bound improvement loop (brief, 20 Dec 2026)

Status: **parked** (Angus, 20 Dec 2026: "park it but bear it in mind" for the positions, Trade and George work).
Working name: "Edge Watch" (not "George+": George⁺ is already the Elite tier that can trade within limits).

## The problem
Every Set's evidence today is a test on frozen past data. Real edges appear, get crowded and fade. A one-off test
says nothing about whether an edge still holds; George should lean on what is working now and stop leaning on what
has stopped, without fooling himself.

## The loop (four parts)
1. **Forward record for every Set** (per market, chart and side): each new day adds that day's outcome only, on
   data the Set was never built or chosen on. Same scoring as the original claim (its horizon, costs, benchmark).
   Status per combination: *Holding* / *Fading* / *Retired*, from the forward record against what the test promised
   (e.g. a one-sided CUSUM on the forward excess return; thresholds set before the first run). Cheap: one day's
   prices a day.
2. **Bounded search for new candidates**, weekly: combinations from Canvas building blocks (provided and, with
   consent, member-built Sets), across charts and markets. A fixed budget of tries per round; the pass mark fixed
   before testing and corrected for the number tried (family-wise or deflated-Sharpe style); after costs always.
   Every try is logged, including the failures, so the true number of tests is known.
3. **Promotion ladder, slow up and fast down**: candidate → passes on development data → forward paper trial
   (a pre-set number of weeks or signals, whichever is later) → George uses it at a small weight → full weight.
   Demotion is automatic when the forward record trips its threshold. Promotion needs the quant and trader reviews
   and Angus's yes (the weekly review proposal already works this way).
4. **George learns weights, not rules**: how much he leans on each Set follows its forward record and the market
   regime, shrunk hard towards the long-run prior so a few lucky weeks can't flip him.

## What the loop never touches
Risk limits, the safety exit (stop) rules, position sizing caps, and the protected hold-out (from 30 Oct 2024),
which is never read, printed or used. Every change (status, weight, promotion) is versioned and written once to the
idea ledger (review tracker P4), so "why did George believe this on that day" always has an answer.

## Known traps and the guard for each
- Multiple testing / data snooping → fixed budget, pre-set pass marks corrected for tries, every try logged.
- Chasing noise in recent results → long minimum forward samples, heavy shrinkage, demotion only on pre-set rules.
- Look-ahead → point-in-time data only (the existing replay certification rules).
- Costs and slippage → eToro's real costs in every score; crypto's 1% each way kills most short horizons.
- Small samples on rare signals → "Not enough data yet" instead of a status.
- Regime shifts → status by regime where samples allow; otherwise just slower trust.

## Compute and upkeep (Angus's rule: weigh the cost)
Daily forward scoring: small (one bar per asset per Set). The weekly search is the heavy part: give it a fixed
budget and run it outside the 2-hour replay. One small table for forward records, one for the ledger.

## How it ties into the work now
Positions, price alerts and the trade ticket should record what George needs later: the Set and status behind each
idea, the plan (entry, safety exit, targets) and the fills, written once. Nothing else is built for Edge Watch yet.

## Review findings to build in (quant and trader reviews, 20 Dec 2026: no-go as first written, fixable)
1. **Forward window:** research.md scores the window from 1 Jan 2027 once, with no looking. Edge Watch reads it
   daily, so it needs Angus's named exception (like George's scorecard ledger); data it has used is no longer unseen
   evidence for any study. Forward records start no earlier than 1 Jan 2027, every load through research_guard.cut().
2. **Open positions:** a status change affects new entries only. Open trades run to their own plan (safety exit,
   target, time exit). Fading = no adding; Retired = close at the time exit or tighten the stop, never a panic sell.
3. **Normal losing runs aren't decay:** the demotion trigger comes from the Set's own backtest losing runs (e.g. past
   the 95th percentile of depth or length). Fading cuts weight; it doesn't remove the Set.
4. **Promise shrunk first:** cut each backtest's promised edge to a realistic size before comparing; otherwise
   nearly every Set reads as Fading.
5. **Samples:** count separate signals with non-overlapping outcomes, not days; pool at Set level where splits are
   too thin.
6. **One lifetime test budget** for the search (every try ever made counts), and the paper-trial pass mark
   corrected for how many candidates are on trial at once.
7. **Same-bet Sets:** cap the combined weight of Sets that move together (e.g. many momentum Sets).
8. **Member-built Sets:** forward record only from each Set's creation date; no credit for development-data passes.
9. **Costs:** add overnight financing and short-side costs over the holding period, and wider spreads in stress.
10. **Regimes:** only a few broad regimes, fixed in advance.
11. **Must-pass cases:** on development data the loop must demote a known fading edge and promote nothing from
    shuffled data; promotion must beat a simple trend-following baseline, not just zero.
12. **Scorecards:** each version of George's weights gets its own scorecard (George's scorecard stays frozen).
