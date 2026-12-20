# MarketNavi style guide (v2, 18 Dec 2026)

Written down from what the app already does (web/src/style.css, components/Icon.jsx). Every mock-up and built page
follows it; the ui-reviewer checks against it. When a pattern isn't here, copy the nearest one in the app and add it.

## Colour (tokens in web/src/style.css; day / night both defined)

| Token | Day | Use |
|---|---|---|
| --ang-text | #061a32 (navy) | text, primary buttons |
| --ang-muted / --ang-soft | #5b6675 / #3b4655 | secondary text, captions |
| --ang-border, --ang-field, --ang-track | #eef1f5, #f4f6f9, #f1f3f7 | lines, inputs, segmented controls |
| --gold | #c69420 | brand accent: active tab underline, highlights |
| --good / --good-ink / --good-bg | teal | up, holds, success |
| --bad / --bad-ink / --bad-bg | muted red #c2333f | down, loss, destructive actions only |
| --warn | amber #c2620a | something needs attention |
| --note-bg / --note-ink | pale gold / brown | notices and "needs your attention" boxes |

- Never large bright-red fills or red circles. Red is for losses, falls and destructive actions, shown as text, a thin
  line or a 7 px dot.
- A problem the member must fix uses the note colours (pale gold background, brown ink) with a thin --warn left line.

### Charts and changes: direction, not judgement (Angus, 20 Dec 2026)

- **Every chart works the same:** a line is one colour, set by its change over the period shown: up --good, down
  --bad, flat --warn (amber). Flat is within ±2% for prices, ±5 points for -100..+100 scores (lib/trend.js
  `trendTone`, `scoreTone`). The change in words beside a chart (its percent) takes the same colour.
- **A pill is a different thing:** its colour is the current level (e.g. today's sentiment score), not the change.
- **Prices and assets show direction only** (shares, coins, the dollar, oil, gold, yields): we make no judgement on
  whether a rise is good, because that depends on who is looking (a rising dollar or oil suits some, hurts others).
- **Fear gauges are reversed** (the VIX): rising fear shows red, falling green, as it is bad from almost any view.
- **The one exception is a reading that says what it judges.** On the Tides page a current's colour is its pull on
  risk-taking, and its card says so in words ("risk-supportive" / "risk-defensive"): a rising dollar or rising rates
  show red there. Currents that don't vote in the Tide (oil, gold, the yield curve) show plain direction and no word.
- **The Tide itself:** coming in green ↗, going out red ↘, slack amber ↔. While the readings point to a change not yet
  confirmed (5 closes), the arrow is amber and the line says "Turning: readings point to …, confirmed after 5 closes".

## Type

Inter for text (15 px body, 13 px captions), Montserrat for headings and big figures. Sentence case. No ALL CAPS
except small section labels (12 px, letter-spaced).

## Icons (lucide, via components/Icon.jsx; 16–18 px, stroke 2, currentColor)

One meaning per icon, everywhere:
- **trash**: remove or delete. The only remove icon. Shown in --bad on a small outlined button (1 px border, no fill),
  as the stage bins are today. (The "classic" colour theme fills it; that theme keeps its own look.)
- **plus**: add.
- **ban**: not available here (a choice that can't work in this context). Muted grey (--grey), never red: Icon.jsx
  colours `ban` red by default, so pass the muted colour where it means "not available". It sits where the control it
  replaces would be, in that control's outline, and only explains itself on hover or tap; it does nothing else.
- **triangle-alert**: a problem the member should fix, in --warn.
- **arrow-left-right**: swap one thing for another.
- **?** (circle-help): help about a section, as on the Pool box. The app doesn't use an "i" icon.
- **grip-vertical** (⠿): drag to reorder.
- ✕ (x) only closes a panel or clears a field; never delete, never "not allowed".

## Controls

- Buttons are pills: `.primary` (navy fill) for the one main action, `.ghost` (outline) for others, `.danger-btn`
  (red outline, no fill) only for destructive actions with a confirm. Height ≥ 36 px desktop, tap target ≥ 44 px on phone.
- Segmented choices: `.seg` pill track; the chosen item white with a light shadow.
- A control that can't be used is shown disabled (opacity .5, `cursor: default`, as style.css does) in its usual
  place, with the reason on hover (desktop) or on tap (phone). Controls never move or change size when they become
  unavailable.
- Text in controls 13–13.5 px; captions 12–13 px.
- Reasons on tap or hover use the app's tooltip (`.tip`: raised surface, 13 px, no colour fill).

## States

- **Not available here**: the item at 50 % opacity, the ban icon where its action would be, and a one-line reason as
  text in --bad-ink (Angus, 12 Dec 2026: red text reads clearly as a warning). Red text only; never a red fill.
- **Refused drop**: the browser's not-allowed cursor while dragging; the target stage keeps its look with a dashed
  --warn outline and a one-line note (ban icon + reason in --bad-ink) in place of the stage's question line while the Set is held over it (the Set row stays in view); nothing else
  moves.
- **Needs fixing**: a 3 px --warn left line on the item, its broken part dimmed, and under it a note on the field grey
  (--ang-field, so it stands apart from the gold Pool box): triangle-alert in --warn, the reason in --bad-ink, and
  the fix as a `.ghost` button. Save is disabled, with one line above it naming what to fix ("Fix "Entry (1-hour)"
  to save."), never colour alone.
- **Notes and readings**: plain text with a 7 px coloured dot (`.note.good` / `.note.bad`); the dot style (later in
  style.css) is the one in force, not the filled-background `.note` rules above it.
- **One wording per reason**, everywhere it appears: e.g. "Not for Forex: needs volume", "Crypto only",
  "Equities only", "Only for assets with options".

## Night mode

Every colour comes from a token with a night value (style.css `:root.night`); mock-ups are drawn in day mode, and the
build is checked in both.

## Layout

Cards: 1 px --ang-border, 14–16 px radius, white. Side-by-side items centred vertically. Phone first: test at 390 px
portrait and landscape, no sideways scroll.

On a phone (18 Dec 2026, after names were cut off on Angus's iPhone): test as an iPhone renders the page (iPhone 13
and iPhone SE device modes), not a narrow desktop window. No text may be cut off in any box: a drop-down shows the
part that matters first (the reading, not the signal's name; group options under their signal). No two controls
overlap. A control row may wrap, but never leave a whole line for one small item.

## Alignment (Angus, 17 Dec 2026: "line the same things up properly")

- Repeated items (signal cards, rules, condition lines, table rows) share one column grid: the same control sits at the
  same position in every item, whatever the length of its name. A name wraps inside its own column; it never pushes
  the controls along.
- Fixed controls come first; optional extras that only some items have (a parameter box, an extra note) come after
  them, so they never shift the controls the other items share.
- A grid that runs out of room moves whole columns to the next line, the same way in every item; nothing wraps on its
  own in one item and not the next.

## Delete placement (Angus, 17 Dec 2026)

- The trash button sits at the top-right corner of the item it deletes, in one column for items of the same kind
  (every signal card, every rule, every condition line). It never wraps onto a line of its own and never sits on the
  left.
- The space it needs is reserved on the item's first line only, so it doesn't squeeze the rest of the item.

## Markets an item works on (Angus, 17 Dec 2026)

- Shown as the app's four market icons, in this order: crypto (bitcoin), equities (trending-up), commodities (flame),
  forex (arrow-left-right). An icon is in its market colour (--t-blue, --t-green, --t-orange, --t-purple) where the
  item works and grey where it can't. No text tags.
- Tapping or hovering the strip shows the four markets with each reason, in a popup that moves nothing; the reasons
  use market_fit.reason's wording. A Group or Set works where all its signals work.
- The strip sits on its own line under the item's name.

## Mock-ups of existing pages

- A mock-up of a page that exists starts from the page itself (its real component, run with sample data), not a
  redrawing. Only the proposed changes are drawn new, and each is marked. Redrawing an existing page has lost features
  before (the Groups editor's signal pictures and family filters, 17 Dec 2026).

