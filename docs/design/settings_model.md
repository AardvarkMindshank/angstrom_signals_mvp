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

Each resolved document has its own content hash. A **combination** is (stored doc hash, chart, direction, market); its
test status is keyed by that.

## Groups

New optional keys in a Group body (`angstrom.group/1`, no schema bump: old bodies without them mean "fixed"):

- `charts: {"default": "1D", "allowed": ["1D", "4h", "1h"], "follow": ["trend_members"...]}`
  - resolve(chart): every member whose key is in `follow` (default: all members) gets `ref.timeframe = chart`.
  - Within-N windows written per chart stay explicit: `charts.within: {"1D": 3, "4h": 3}` overrides the `recent` window.
  - A chart not in `allowed` is refused with a reason (the UI greys it before that).
- `mirrors: {"<outcome id>": "<outcome id>", ...}` — every directional outcome and its opposite; neutral outcomes map
  to themselves. Validation: the map is an involution (a→b implies b→a) over the Group's outcome ids.
- `by_direction: {"long": <outcomes spec>, "short": <outcomes spec>}` — only for Groups whose reading depends on the
  user's direction (WaveTrend divergence). resolve(direction) picks one; with no direction (Groups page, asset page)
  both are evaluated and shown side by side.

## Sets

New optional keys in a Set body (`angstrom.set/1`):

- `charts: {"default", "allowed"}` and, per Group entry, `"chart": "set"` (follows the Set's chart) or a fixed chart.
- `direction`:
  - `{"mode": "mirror"}` — the short rule is written at resolve time from the long `lines`:
    outcome lines map through the Group's `mirrors`; `score gte +x` ↔ `score lte −x`; status lines unchanged;
    member lines need a field mirror (`fields.py` declares `mirror_of` for pairs such as `to_high_atr`/`to_low_atr`),
    otherwise resolve refuses and Short is greyed ("No short rule").
  - `{"mode": "explicit", "short": [lines]}` — the Set gives its short rule (B6, E4, F1–F3).
  - `{"mode": "none"}` — a filter; one rule, statuses per direction of the trade it filters (E1–E3, E4, F2 per v2.1).
- Sequences (THEN boxes) mirror part by part. ANY / NONE boxes mirror line by line.

resolve(set, chart, direction) returns a plain Set with its Groups resolved for the same chart (when they follow it)
and direction (`by_direction`), and `lines` = the long or the short rule. It is pure and deterministic.

## Where settings come from

- **Funnel:** the funnel holds direction and one chart per stage; each stage resolves its Set with them.
- **Radar scan row:** direction (Long / Short / Both, default Both) and chart pickers, saved with scheduled scans.
  Both = resolve twice; the cell shows ▲ Yes / ▼ Yes / No / ? (with reason) / ▲▼, "Tight range" for B6 when both
  ends qualify, and a plain filter status per direction for E4/F2. Sort and filter per direction.
- **Asset page:** both directions on each Set's default chart, each with its status.

## Statuses

`Tested, holds up after costs` / `Tested, no edge after costs` / `Not enough data` / `Forward only` / `Untested` /
`Held back`, keyed by combination, with the date. A funnel shows its weakest stage's status and names that stage. A
"no edge" combination can't be placed in a provided funnel (checked when provided funnels are generated); in a
member's funnel it carries a red mark.

## Retirement and storage

- The 24 provided Groups become 18 (merges per the plan); the 72 provided Sets are replaced by 19. The old ones are
  archived (copyable, marked untested), not kept as pinned versions: references move to the new ones.
- The database holds no member Groups, Sets, scans or funnels (configs audit, 18 Dec), so nothing migrates.
- Provided items ship through the regenerated `sql/2026-11-15_provided_groups.sql` (and its Sets part), run once.

## Tests that must exist

- resolve is pure: same input, same output hash; old bodies without the new keys resolve to themselves.
- Mirror involution for every provided Group; for every mirror-mode Set, mirror(mirror(long)) == long.
- Upside-down price test: flipping a price series turns every label into its mirror (New highs and lows, Trend,
  Structure break, Pullback, VWAP, Opening range).
- For exact-mirror Sets, ▲ Yes and ▼ Yes never coincide on development data; B6, E4, F2 and WaveTrend Sets are exempt.
- Greyed choices: every disallowed chart/direction/market returns its reason, never a silent No.
