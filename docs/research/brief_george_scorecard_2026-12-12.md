# Brief v2: George's scorecard (weekly review P1, 12 Dec 2026)

Angus's words (docs/backlog.md): "a public scorecard: log every call and how it turned out (Target 1 before wrong-if,
after N days)". business.md: George's live track record starts once George is built with a proper UI, not before.
Angus's rulings, 12 Dec 2026 ("Ok" to both recommendations):
- **Start:** ideas published from 1 Jan 2027 are scored. Until then runs are recorded, not scored. Members see the
  record once George's page is finished (a mock-up for Angus first).
- **Hold-out:** 30 Oct 2024 to 31 Dec 2026, protected. The forward window starts 1 Jan 2027.

v1 was reviewed by trader-reviewer and quant-reviewer (both NO-GO with fixes); v2 takes every fix.

## Two parts, kept apart

1. **The ledger (may be public):** every idea and its outcome, one line each. No averages by group.
2. **The evaluation (sealed):** group results and comparisons, computed once, at the agreed count, for one tagged
   George version. Logging health (missed runs, data gaps, fill rate, stale runs) is written to its own file,
   `george/ledger_health.json` (missed runs, data gaps, stale runs; not fill rate, which is a result); the weekly review
   reads only that, never the ledger. The ledger is a named exception to the sealed forward window (research.md): an
   operational record of a frozen George, not a test, so no one claims the forward window is unseen for George. George's trading rules are frozen
   from 1 Jan 2027 until the count: fixes that change no idea keep the version; anything that changes ideas starts a
   new version and a new count. Rule tests (e.g. P3) are run on George replayed over data before 30 Oct 2024, never on
   the live scorecard.

## The record George writes

- At each run George also saves his pool: every asset's id, price and ATR at publish (no AI cost).
- Each run is saved append-only with a unique name (`george/history/<time to the second>_<hash>.json`, never
  overwritten) and its hash in a log; each run carries George's code version (git commit) and whether any input was
  stale.

## What is scored

- **An idea:** one ready opportunity (`almost` false). "Almost ready" ideas are recorded apart and not scored with them.
- **Repeats:** the same market, asset and direction is the same idea while it is open or still listed; it keeps its
  first publish's levels. A later publish with changed levels is an amendment (logged, not scored). It becomes a new
  idea only after it has been off the list for at least one run, or after it resolved.
- **Withdrawn:** dropped from the list before any fill: outcome "withdrawn", with the price move to the end of W.
- **Long and short on the same asset at once:** flagged, reported apart.
- **Earnings:** a stock idea open across an earnings date is flagged.
- **Stale runs:** ideas from a run flagged stale are scored (members saw them) and also reported apart.

## How each idea is scored

- **Bars:** from the publish time on. Crypto: hourly bars, fixed before the first run; an idea with missing hourly
  bars is marked "no data", never switched to daily.
  Stocks, commodities, forex: a run published after the session close fills from the next session; the rest of the
  publish day is lost and that is stated. Each idea records its bar resolution (hourly or daily). Stocks on raw (not split-adjusted) prices, or levels adjusted for the split.
- **Fills:** a ladder step fills only if price trades through it by half the spread (long: low ≤ step − half spread;
  short: high ≥ step + half spread); a bar opening beyond a step fills it at the open. Unfilled steps are cancelled at
  target 1, the safety exit or the time limit.
- **Same bar:** whenever a fill, the safety exit and target 1 could fall in the same bar (any step, not only the
  first), the worst case is taken. A gap through the exit fills at the open; a target gapped through fills at the
  target (no extra credit).
- **Outcomes:** not filled (within W) · withdrawn · target 1 first · safety exit first · neither (valued at the close
  of day N).
- **R:** profit or loss of the filled steps ÷ the planned full-ladder risk (all steps filled, average entry to the
  safety exit), i.e. R = Σ shareᵢ × (exit − fillᵢ − costsᵢ) / |planned average entry − safety exit|, signed by
  direction. The share filled is reported with each idea. Gross R and net R are both kept.
- **Costs:** a dated table per instrument from eToro's own fee pages: spread; real asset (long stocks, funds and
  crypto unleveraged: no overnight fee) or CFD (every short, forex, commodities: overnight fee, tripled over the
  weekend: Friday for stocks, Wednesday for forex; commodities as eToro's table says; crypto CFD shorts every
  calendar night, not tripled). Scored at 1x (a leveraged long would be a CFD). Crypto 1% each way. Not modelled, and said so: per-order fees in
  some regions, currency conversion on non-USD shares.
- **W and N:** W = 5, N = 15 / 20 / 10 (dip / trend / top). Days are calendar days for crypto, sessions elsewhere. N
  is counted from the first fill. N rarely matters: target 1 is 1 ATR from the average entry and the exit about 1-2.5
  ATR, so most ideas resolve in days.

Known by design: target 1 sits 1 ATR from the average entry and the safety exit 1-2.5 ATR away, so reward is less than
risk and George must be right more often than not just to break even. The scorecard will show whether he is.

## Comparisons (named now; nothing else is a conclusion)

1. **The pick:** one simple ATR-based set of levels (entry at the publish price, safety exit and target 1 at George's
   ATR multiples) applied the same way to George's pick and to every pool asset he passed over (same market, date and
   direction; equal-weighted), from the pool saved at publish. Same units.
2. **The timing:** the same asset, same direction, entered at the first bar's open and held as long, after the same
   costs.
Both are in % of capital at the same planned risk as George, so they sit beside his R. Unfilled ideas compare with
the move from publish to the end of W.

## The evaluation (sealed until the count)

- Reported: overall, and one-way splits only (by setup, by market); all other cuts are description.
- Ranges: bootstrapped by publish day (ideas on the same day move together).
- When: at least 100 resolved ideas from at least 8 different publish weeks and at least 2 market states, for one
  George version. A split is shown only with at least 30 ideas from 15 different days. An edge is claimed only when
  its range excludes zero.
- Book view: a member following every idea at 1% planned risk each: the curve, maximum drawdown, longest losing run,
  worst single day.

## Build and checks

- `george.py` publish: append-only names, hash log, code version, stale flag.
- `george_score.py`: the ledger daily (no AI calls, no data cost), written to storage `george/ledger.json`; the
  evaluation is a separate command run once at the count.
- Hand-checked cases (tests): a gap through the exit; target and exit in the same bar; only step 1 fills then the exit;
  a later step filling in the exit bar; a republish while open; a changed-level amendment; withdrawn; never filled;
  a short with weekend overnight fees; a long-short pair; a missing day of prices (the BTC 10 Dec case).
- A test that no bar before the publish time is read, and none from the hold-out; a run saves its pool levels; the
  weekly review fails if it reads the ledger; no amendment ever changes an idea's scored levels.
- qa-tester before it is called done.
