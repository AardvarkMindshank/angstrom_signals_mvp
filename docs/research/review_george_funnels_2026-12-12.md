# Reviews of brief_george_funnels_2026-12-12.md

## v1 (12 Dec 2026)
- trader-reviewer: GO WITH CHANGES. Rebuild gate 6 (ladder makes reward:risk to target 1 at most 2, about 1.33 in
  practice); gate 2 weekly + daily, not the 4-hour; a real pullback in gate 3; gate 4 cross from below 50 or a 4-hour
  close above the prior high, drop WaveTrend; no volume test for forex, equity first/last bars; earnings blackout;
  commodity prices not roll-adjusted; drop before fill on a trade through "wrong if" or target 1 first; caps (forex per
  currency, crypto 3); report gate 6 pass rate. All taken in (v2).
- quant-reviewer: GO WITH CHANGES. Quote Angus; gate 2 one definition; gate 3 needs a low-based field (re-certify);
  gate 4 cross after the touch with %K < 50; windows in time per market; equity volume bias; check-time rule; cut()
  before resampling (weekly candle of 28 Oct 2024); crypto-only gates 4-5 in replay (no pre-hold-out intraday for
  others); settings written first; report spec; must-pass cases. All taken in (v2).

## v2 (12 Dec 2026)
- trader-reviewer: GO WITH CHANGES. Touch after the high; drop measured from the highest close; gate 6 no-zone room
  = 3 ATR with 1.5 still applying; equity caps; define "EMA 50 rising" and the 2022 dates. Taken in (v2.1).
- quant-reviewer: GO WITH CHANGES. Exact definitions (EMA 50 rising, 20-day high, ATR 14, "today", earliest touch,
  Stoch RSI settings, 13:30 block, 20-candle volume); data delays as numbers; cap tie-break; settings with ranges;
  exact must-pass dates and "fix the rule, not the case". Taken in (v2.2).

## v2.2 (12 Dec 2026)
- trader-reviewer: GO WITH CHANGES (wording): status line; forex gate-4 window in trading hours. Taken in.
- quant-reviewer: GO WITH CHANGES: exact rules for gates 2, 3, 4, 6 and the must-pass cap. Taken in (v2.3). Both said
  the logic is otherwise ready.
