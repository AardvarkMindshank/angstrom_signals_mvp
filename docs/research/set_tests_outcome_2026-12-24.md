# The Set tests: what was done, what it showed, and what it was worth

24 Dec 2026 · closing note, written at Angus's request

## What was done (about two weeks, 10 to 24 Dec 2026)

- The signals, Groups and provided Sets were rebuilt, and each Set was given a written claim and a fair comparison.
- Each claim was tested on development years (shares 2013-2020, crypto 2018-2020), with thousands of random-label
  and planted-edge control runs to calibrate the tests, threshold shifts, and repeated reviews.
- Then the single confirmation run on 1 Jan 2021 to 29 Oct 2024 (4-hour charts from 2023), 42 claims in all.
- The protected data from 30 Oct 2024 was never read.

## What it showed

- No Set showed an edge on returns: 33 "no edge found", 5 "not enough data", 4 not tested (their comparison needs
  fixing).
- No Set showed smaller losses once 42 tests are allowed for. E1 short came closest. C4's apparent result was a
  counting flaw and was withdrawn.
- The 10-month-average market filter (M1) could not be judged: four years held too few market phases.
- Each Set's card in the app now says what its test showed and what it doesn't show (provided.py CARDS "result").
  Soundings now says the same about its own results.

## What it doesn't show

- It does not prove the Sets have no edge. Four years (under two for 4-hour charts) of correlated markets can only reveal a large edge; the edges
  the public evidence describes are modest. "No edge found" means exactly that.

## What it was worth, honestly

- The outcome was predictable from public evidence before any of it ran: single chart signals rarely predict on their
  own, and a few years of data cannot confirm the modest edges that diversified trend following and sound risk
  management show over decades. Most of this testing cost time, compute and credits without changing what the app
  should do. Angus's verdict (24 Dec 2026): pointless busy work. That is fair.
- What it did settle: the app must not present Sets as predictive, must not say or imply "proven", a working edge, or "cuts
  losses", and the provided funnels are screens that select what fits each step, with no promise of success.

## What happens now

- No more studies whose outcome is already known or that a few years of data cannot settle (the whole-process study,
  docs/research/brief_process_study_2026-12-24.md, was stopped before it was built).
- The app's process rests on the published evidence for trend following and risk management, cited for members.
- Cost questions are answered with plain arithmetic, not simulations.
- Forward evidence builds up without extra compute: George's scorecard and members' own trade journals from 1 Jan 2027.

Details: docs/research/set_tests_plan_2026-12-21.md (plan and tries register), docs/research/set_tests_frozen.json
(the freeze), results on the reports branch at set_tests/results/2026-12-24_0025_confirm_first.
