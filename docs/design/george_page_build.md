# George's whole page: what is left to build (30 Dec 2026)
Source: docs/design/whole_trade.md G and the drawing drafts/george_positions (Angus, 29 Dec: "super nice and comprehensive while being conceptually simple"; 30 Dec 15:27: "continue until it's built as per
the design spec ... compare what you build with the design doc"). Status column is filled as each item is built and compared with the drawing.

Decisions since the drawing: no "core": every position is assessed; style HODL (hold for years: never Close, no trailing, no missing-exit reminder); Snooze; "The breakout has failed" is a warning, not a sale (all agreed 29 Dec 09:55);
signals and Sets are final (30 Dec 01:21); all rules live in provided Groups, Sets and funnels, none in George's code. No demo or paper money on the page. Real orders can't be sent yet: no executor for real accounts.

| # | Item | Built? |
|---|---|---|
| 1 | Headline: positions to act on, new ideas that fit; checked when; Rocks ahead | |
| 2 | Money bar, and "with this plan, if every safety exit is hit" against the 5% limit | bar only |
| 3 | New ideas: funnel strip, cards, six icons, score | yes |
| 4 | An idea opens below the row: the ticket's draggable chart, orders and risk choices, figures, the case with strengths, Count it in the money flow | |
| 5 | Execute on every card, confirmation = draggable chart and the Journal's purpose box | "Open the ticket" |
| 6 | Dismiss with a reason (tap, type or voice), Undo, comes back only on a new breakout or a new reason | |
| 7 | How the money moves: selling and buying chips, the flow through each platform, pale planned, solid done | |
| 8 | Positions: funnel strip Close / Part close / Raise the safety exit / Hold, cards with the action and its reason, draggable safety exit, every check shown, warnings | facts and case only |
| 9 | Snooze | |
| 10 | Into your Journal: what was done and dismissed today; trades not taken kept in the Journal | |
| 11 | George's view on the Flotilla ticket (agreed 29 Dec 01:33) | |

## How
- **One new table, `george_decisions`** (member rows, written only by the service, member reads own; never updated except `undone_at`): subject idea/position, asset, side, connection, what (dismissed, planned, done, snoozed), the reason tapped, the words, agree yes/partly/no, score, six answers, price, the advice as it stood (action and reasons), breakout close it was about, snooze until. Serves 6, 9, 10. SQL applied by sql-apply.yml.
- **Position funnels:** `provided.position_funnels()` holds four definitions (close, part, raise, warn). Each has reasons; any one fires. A reason is one rule in the Groups' own rule language over (a) provided Groups' readings (existing signals) and (b) position facts (`position.*`: days held, profit against the risk, safety exit, best close since entry, share of the money, style, side, part already sold). A runner `position_runner.py` works out the facts from the holding and stored candles and calls signal_groups' rule evaluator; it holds no threshold. Unknown never fires and is shown as "can't check".
- **When:** worked out on request by `/george/case?id=<holding>` together with the six questions (same candles, kept 15 minutes), so no new job, no member data in shared stores or logs. The page asks for every holding in the background, two at a time.
- 1R: entry to the original safety exit; not recorded for trades opened elsewhere, so 2 daily or 3 weekly ranges at the entry date, from stored candles. Best close since entry from the same candles.
- **Execute for a real account** saves the plan (existing /trade/plan/save) or records the decision, says plainly "place it on eToro yourself", and shows Done only when the platform's next reading shows it. The day an executor exists, the same button sends.
