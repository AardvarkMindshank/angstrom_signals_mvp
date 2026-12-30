# George's settings: drawing and rules (30 Dec 2026)
Asked by Angus, 30 Dec 17:12: "Obviously we should build the settings now ... We can't evaluate anything without proper settings." **Waiting for his yes on the drawing and the numbers.**
Build and look: `cd web && npx vite build --config ../docs/design/drafts/george_settings/vite.config.js`.

Numbers: rules.js (head-trader). Balanced is the default and must give today's position results exactly (test). Allowed choices live in provided.py; no signal, Group or Set changes.
Never above 2% an idea, 10% total, 6% a group, 20% when buying. Loosening is immediate until real orders exist, except that it can't lift an active "Slow down after losses".

Changes to what was agreed on 10-19 Dec: total at risk 3/6/10% by preset (not a hard 5%); George's starting risk 1%, not 0.5%; no caps on open ideas or new per day; daily 2% and weekly 4% loss limits wait for real orders, and must
be reset then (one Bold loss trips the first); "which accounts George reads" dropped (leaving one out hides its risk); "never sell" is HODL.

To build (reviewed by head-trader):
1. Every fixed 5%, 3%, 20%, 22% and 0.5% follows the settings, on George's page and the Flotilla ticket's checks. The ticket's own risk button stops saving over the general choice.
2. Preview = the page's own sums: saved plans take their money and risk first; group risk starts from what is held; cash per platform; releases and the brake applied; buying more counts what is held; a sale starts at 1.1 times the largest holding (at least, rounded to 0.1%), never for unborrowed broad funds.
3. Sector on equity ideas and holdings; unknown sector is named, not guessed.
4. Coins off eToro: use the saved plan's exit for the risk total; with no plan, name them beside it.
5. "Trail only" is a second provided version of the position funnel, trailing from the purchase; how a swing is sold is fixed when it is bought.
6. Releases: Fed, CPI and jobs, 24 hours before.
7. Record: every settings version, never overwritten; with each decision that version, George's original plan, the member's edits, and why an idea didn't fit; in the daily ideas file the price, the exit's distance and the sector. Then the three presets can be replayed on the same ideas.
8. The demo ticket's swing trail goes from 2.5 to 3 ranges.
