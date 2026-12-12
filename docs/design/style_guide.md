# MarketNavi style guide (v1, 12 Dec 2026)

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
