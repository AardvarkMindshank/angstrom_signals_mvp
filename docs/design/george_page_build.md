# George's whole page: what is left to build (30 Dec 2026)

**2 Jan 2027: the score, the six questions, the position checks and George's view on the ticket (rows on these below) were removed.** They were built outside the architecture.
Source: docs/design/whole_trade.md G and the drawing drafts/george_positions (Angus, 29 Dec: "super nice and comprehensive while being conceptually simple"; 30 Dec 15:27: "continue until it's built as per
the design spec ... compare what you build with the design doc"). Status column is filled as each item is built and compared with the drawing.

Decisions since the drawing: no "core": every position is assessed; style HODL (hold for years: never Close, no trailing, no missing-exit reminder); Snooze; "The breakout has failed" is a warning, not a sale (all agreed 29 Dec 09:55);
signals and Sets are final (30 Dec 01:21); all rules live in provided Groups, Sets and funnels, none in George's code. No demo or paper money on the page. Real orders can't be sent yet: no executor for real accounts.

| # | Item | Built? |
|---|---|---|
| 1 | Headline: positions to act on, new ideas that fit; checked when; Rocks ahead | yes |
| 2 | Money bar, and "with this plan, if every safety exit is hit" against the 5% limit | yes; HODL, unreadable exits and copied trades named beside it |
| 3 | New ideas: funnel strip, cards, six icons, score | yes |
| 4 | An idea opens below the row: the ticket's draggable chart, orders and risk choices, figures, the case with strengths, Count it in the money flow | yes |
| 5 | Execute on every card, confirmation = draggable chart and the Journal's purpose box | yes; for a real account it saves the plan, since no order can be sent there yet |
| 6 | Dismiss with a reason (tap, type or voice), Undo, comes back only on a new breakout or a new reason | yes |
| 7 | How the money moves: selling and buying chips, the flow through each platform, pale planned, solid done | yes |
| 8 | Positions: funnel strip Close / Part close / Raise the safety exit / Hold, cards with the action and its reason, draggable safety exit, every check shown, warnings | yes; one row of positions that need something, the quiet ones listed under it, the platform tabs kept |
| 9 | Snooze | yes |
| 10 | Into your Journal: what was done and dismissed today; trades not taken kept in the Journal | yes; Journal, Review, "Trades not taken" |
| 11 | George's view on the Flotilla ticket (agreed 29 Dec 01:33) | yes |

## How
- **One new table, `george_decisions`** (member rows, written only by the service, member reads own; never updated except `undone_at`): subject idea/position, asset, side, connection, what (dismissed, planned, done, snoozed), the reason tapped, the words, agree yes/partly/no, score, six answers, price, the advice as it stood (action and reasons), breakout close it was about, snooze until. Serves 6, 9, 10. SQL applied by sql-apply.yml.
- **Position funnels:** `provided.position_funnels()` holds four definitions (close, part, raise, warn). Each has reasons; any one fires. A reason is one rule in the Groups' own rule language over (a) provided Groups' readings (existing signals) and (b) position facts (`position.*`: days held, profit against the risk, safety exit, best close since entry, share of the money, style, side, part already sold). A runner `position_runner.py` works out the facts from the holding and stored candles and calls signal_groups' rule evaluator; it holds no threshold. Unknown never fires and is shown as "can't check".
- **When:** worked out on request by `/george/case?id=<holding>` together with the six questions (same candles, kept 15 minutes), so no new job, no member data in shared stores or logs. The page asks for every holding in the background, two at a time.
- 1R: entry to the original safety exit; not recorded for trades opened elsewhere, so 2 daily or 3 weekly ranges at the entry date, from stored candles. Best close since entry from the same candles.
- **Execute for a real account** saves the plan (existing /trade/plan/save) or records the decision, says plainly "place it on eToro yourself", and shows Done only when the platform's next reading shows it. The day an executor exists, the same button sends.

## Final rules (head-trader, 30 Dec 2026): provided.position_funnels and POSITION
Close: safety exit passed; report due (swing equity, firm date); long trend gone (long-term); past its trail (crossed since 30 Dec). Part close: over 22% (down to 20%); twice the risk (swing, a third). Raise the safety exit: none set; first third sold; trail by a quarter range or more.
Everything else that would sell early is a warning. Unknown never fires. HODL: never Close, own risk line. Not built: shape failed and the equity dip's own exit (neither agreed), "making room for a better idea" (needs its own agreement), shorts and other markets as new ideas (no provided funnel lets them through; signals and Sets are final).
Known differences from the drawing: "Execute" saves a plan or a decision for real accounts; the demo ticket still trails swings at 2.5 ranges, this page at 3 (to align); George checks only while the page is open.

## George's settings (built 30 Dec 2026 from the agreed board, docs/design/agreed/george_settings)
Every number: `provided.GEORGE`. Made safe: `service/george_settings.py`. What they do: `web/src/lib/george.js` (rooms, book, startOf, bandsOf). Screen: `GeorgeSettings.jsx`. Saved in the member's own settings under `george`; each decision keeps the settings of that moment.
| Section | What it changes | Greyed, with its reason |
|---|---|---|
| 1 Risk appetite | size of each idea; the total and crypto (half of it) risk limits, on the ticket too; money in medium- and high-risk ideas and in one market; open ideas; new a day; the monthly pause | leverage (never) |
| 2 Trading styles | a full style, or too little cash, takes no new idea; the sea and tide take up to 5 points off swing | day |
| 3 What George looks at | which ideas are listed and counted; pause or half size around Fed, CPI and jobs | commodities, forex, new shorts |
| 4 Where you trade | the platform an idea is planned on | what a platform doesn't offer; Kraken |
| 5 Your positions | shows the accounts read and the HODLs | |
| 6 Ladders | the plan an idea starts with; how a swing is sold (position funnels) | support and resistance, six steps, Fibonacci extensions |
| 7 How much | the page's own tabs | FFS |
| 8 Alerts | | all: George checks only while the page is open |

Rules the board left open (head-trader, 30 Dec): an idea's risk is its usual day as % of its price (under 2 low, under 6 medium, else high; a coin is never low; unknown is high). Month: closed trades plus the open result of trades opened this month (UTC). The way out of a swing
is fixed by the saved plan; trades without a plan follow the settings now. "Take profit" without a trail sells the rest at four times the risk. Custom stops at 2% an idea and 10% in total (Angus, 30 Dec 17:42). The 20/22% limit for one asset stays fixed. The demo's order service keeps its own 5% and 3%.
