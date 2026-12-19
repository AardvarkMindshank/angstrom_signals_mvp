# Settings model: direction and chart as settings (build spec, 19 Dec 2026)

Approved by Angus on 18 Dec 2026 (plan: scratchpad settings_model_v2.md, v2.1; proposal page "Provided Groups and
Sets"), with both recommendations: members pick only the listed charts; a funnel shows its weakest stage's status and a
"no edge" combination never sits in a provided funnel.

## The idea in one line

A stored Group or Set is written once. Before the engine runs it, a small **resolve** step turns it into the plain
document the engine already evaluates, for one chosen chart and one direction. The engine itself does not change.

```
stored doc + (chart, direction) --resolve--> plain doc (today's format) --> evaluate_group / evaluate_set
```

Each resolved document has its own content hash. A **combination** is (resolved doc hash, chart, direction, market);
its test status is keyed by that, so a change to any Group inside a Set resets that combination to Untested (quant
review, 19 Dec). Each status points to its frozen claim card and its tries-register entry.

**No look-ahead.** resolve reads no market data: it only rewrites documents. A member on a fixed chart inside a faster
Set (a daily Group in a 4-hour stage) reads only the last closed candle of its own chart; a test proves it.

## Groups

New optional keys in a Group body (`angstrom.group/1`, no schema bump: old bodies without them mean "fixed"):

- `charts: {"default": "1D", "allowed": ["1D", "4h", "1h"], "follow": ["trend_members"...]}`
  - resolve(chart): every member whose key is in `follow` (default: all members) gets `ref.timeframe = chart`.
  - Within-N windows written per chart stay explicit: `charts.within: {"1D": 3, "4h": 3}` overrides the `recent` window.
  - A chart not in `allowed` is refused with a reason (the UI greys it before that).
- `mirrors: {"<outcome id>": "<outcome id>", ...}` — every directional outcome and its opposite; neutral outcomes map
  to themselves, and a label with no opposite maps to `null` ("Near 52-week high"). Validation: the map is an involution
  over the outcome ids that have one; a catch-all (`otherwise`) label is never used as a mirror. A Set line on a label
  that maps to `null` can't be mirrored automatically: resolve refuses and the Set needs an explicit short rule.
- `follows_direction: true` — only for Groups whose reading depends on the user's direction (WaveTrend divergence).
  The labels are written for long; settle(short) swaps bullish ↔ bearish (and up ↔ down) inside each label's
  condition, keeping the label ids. With no direction (Groups page, asset page) both are evaluated side by side.
  (Changed from a stored `follows_direction` pair, 19 Dec: one set of labels can't drift and the editor edits it as usual.)

## Sets

New optional keys in a Set body (`angstrom.set/1`):

- `charts: {"default", "allowed"}` and, per Group entry, `"chart": "set"` (follows the Set's chart) or a fixed chart.
- `direction`:
  - `{"mode": "mirror"}` — the short rule is written at resolve time from the long `lines`:
    outcome lines map through the Group's `mirrors`; `score gte +x` ↔ `score lte −x`; status lines unchanged;
    member lines need a field mirror (`fields.py` declares `mirror_of` for pairs such as `to_high_atr`/`to_low_atr`),
    otherwise resolve refuses and Short is greyed ("No short rule").
  - `{"mode": "explicit", "short": [lines]}` — the Set gives its short rule (B6, E4, F1–F3).
  - `{"mode": "none"}` — a filter; one rule, statuses per direction of the trade it filters (E1–E3). E4 and F2 are
    explicit (a rule per side) and shown as filters (`display.filter`), with statuses per direction.
- Sequences (THEN boxes) mirror part by part. ANY / NONE boxes mirror line by line.

resolve(set, chart, direction) returns a plain Set with its Groups resolved for the same chart (when they follow it)
and direction (`follows_direction`), and `lines` = the long or the short rule. It is pure and deterministic.

## Long-term trend (10-month)

- Reads `momentum.twelve_month@2` (v1 removed): `month_end_direction` (the 12-month change at the last completed
  month-end close, by calendar month, Unknown if that month is missing, always the full 12 months whatever `skip`
  says) and `month_end_above_10m_average` from the same close.
- Labels: Uptrend (up, above), Downtrend (down, below), Recovering (down, above), Weakening (up, below), each its own
  rule; otherwise Flat. Mirrors: Uptrend↔Downtrend, Recovering↔Weakening, Flat↔Flat.
- Certified before the Group is calibrated; crypto tests start 1 Sep 2018 (first reading 31 Aug 2018).

## Where settings come from

- **Funnel:** the funnel holds direction and one chart per stage; each stage resolves its Set with them.
- **Radar scan row:** direction (Long / Short / Both, default Both) and chart pickers, saved with scheduled scans.
  Both = resolve twice; the cell shows ▲ Yes / ▼ Yes / No / ? (with reason) / ▲▼, "Tight range" for B6 when both
  ends qualify, and a plain filter status per direction for E4/F2. Sort and filter per direction.
- **Asset page:** both directions on each Set's default chart, each with its status.

## Statuses

`Tested, holds up after costs` / `Tested, no edge after costs` / `Not enough data` / `Forward only` / `Untested` /
`Held back`, keyed by combination, with the date; "Held back" and "Forward only (from 1 Jan 2027)" give their reason.
Filter statuses (E1, E3, E4, F2) are per direction of the trade filtered. A funnel shows its weakest stage's status and names that stage. A
"no edge" combination can't be placed in a provided funnel (checked when provided funnels are generated); in a
member's funnel it carries a red mark.

## Retirement and storage

- The 24 provided Groups become 18 (merges per the plan); the 72 provided Sets are replaced by 19. The old ones are
  archived (copyable, marked untested), not kept as pinned versions: references move to the new ones. Their old
  "what followed" figures stay with them as version-labelled history and are never moved onto the new Sets.
- The database holds no member Groups, Sets, scans or funnels (configs audit, 18 Dec), so nothing migrates.
- Provided items ship through the regenerated `sql/2026-11-15_provided_groups.sql` (and its Sets part), run once.

## Tests that must exist

- resolve is pure: same input, same output hash; old bodies without the new keys resolve to themselves.
- Mirror involution for every provided Group; for every mirror-mode Set, mirror(mirror(long)) == long.
- Upside-down price test: flipping a price series turns every label into its mirror (New highs and lows, Trend,
  Structure break, Pullback, VWAP, Opening range).
- The automatic short of every provided mirror-mode Set equals the hand-written v2 short exactly (C2 included).
- Never-coincide, run per Group mirror pair on development data before 30 Oct 2024 (not only per Set). Exempt: B6,
  E4, F2, WaveTrend Sets, and any mirror-mode Set with ANY parts (they may show ▲▼).
- WaveTrend: the ▲ and ▼ counts use identical charts, recency and pivot settings.
- A fixed-chart member inside a faster Set reads only its own last closed candle.
- Greyed choices: every disallowed chart/direction/market returns its reason, never a silent No.

## Code review (19 Dec 2026): decisions and where resolve runs

- **An unresolved doc never runs.** `validate_set` / `validate_group` refuse a doc that still carries `charts`,
  `direction`, `mirrors`-driven settings or `follows_direction` ("resolve it first"). Resolved output drops every settings
  key, so a resolved doc hashes like the equivalent fixed doc.
- **THEN boxes are daily only** (`sequence.closes` reads daily closes). A Set with a THEN box offers only 1D; other
  charts are greyed with that reason.
- **`charts.within` sets the rule filter `within_candles`** in the Group's outcome rules, never a signal parameter
  (signal settings such as VWAP's `recent` stay as saved).
- **Mirroring covers:** outcome lines (through `mirrors`), condition/status lines (unchanged), score lines (sign
  flipped; scores run −100..+100 as shown), member lines through `fields.py` `mirror_of`: a field pair plus label swaps
  (up↔down, above↔below, bullish↔bearish) and sign flips (`to_high_atr ≤ 3` ↔ `to_low_atr ≥ −3`).  A filter Set (mode "none") may not contain a `follows_direction` Group.
- **Every stored answer is keyed by the resolved hash:** `set_answers`, `column_answers.def_hash`,
  `set_studies.set_hash`, funnel `logic_hash`. So a short reading never reuses a long one.
- **Storage:**
  - Funnels: `funnels.direction` and stage `timeframe` exist; `set_body` stays unresolved. The `funnel_save`
    function is changed to bump `stages_version` when only the direction changes (migration).
  - Radar scans: migration adds `prism_scans.direction` ('long' | 'short' | 'both', default 'both') and
    `prism_scans.chart`, new parameters on `prism_save_scan`, and `direction` in the key of `prism_scan_latches`.
  - Table columns: chart and direction in the `user_preferences` JSON (no migration).
- **Call sites** that must resolve: `prism.run_now` and the scan worker; `funnel_runner` (default_evaluate, prefetch,
  steps_needed, logic_hash) and `funnel_spec.validate`; `table_columns.evaluate`, `column_answers`, `set_history`,
  `why_panel`, `group_readings`, `builtin_alerts`; `what_followed` / `what_followed_run`, `evidence`, `fast_study`;
  `signal_groups_inspector`, `service/matrix`, the Group editor preview (`lattice_view`, `service/lattice`),
  `replay_certify`; `set_cards` (its long/short twin merging goes). The editors keep saving the stored doc. The module
  is `signal_groups/settings.py`, function `settle()` (`table_columns.resolve` already exists).
- **Ongoing cost:** "Both" evaluates each Set twice. The two directions read the same signal instances, which are
  computed once per asset per run, so the extra work is the decision step (cheap); stored answers double for Both
  scans. Scans keep the latest answer per combination plus changes, as today.
- **More tests:** every provided Set settles and passes `validate_set` for every allowed chart and direction; the
  upside-down test divides (1/price, so prices stay positive) and uses development data only.
