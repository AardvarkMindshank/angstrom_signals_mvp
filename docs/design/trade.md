# Trade and George: the one design document

The single source for the Trade page and George (agreed with Angus, 19 Dec 2026). It replaces the George and Trade
parts of: docs/backlog.md ("George, the autopilot", "AI market analyst"), the "Engine blueprint" doc's Trade section,
and the mock-ups "AI Analyst mock-up" (10–12 Dec), "Trade plan workflow" (5–6 Dec) and "Portfolio value" (7 Dec), which
stay as picture references only. Where they differ from this file, this file stands. Signals, Groups, Sets and funnels
stay in docs/design/settings_model.md and the rebuild plan; testing rules in docs/workstreams/research.md.

Status: agreed in principle; trader review folded in (19 Dec); security review pending; then a mock-up.

Angus, 19 Dec: "I just want to define and execute a trade directly with insights at the side … from the Pro chart …
I use the auto ladder functionality, and then I move to the trade function and get additional insights. Then I refine
the ladder entry if I want. The system also advises on stop loss, take profits, and ladder exit. I select from the
platforms (with the default pre-selected) all according to asset type. Then I press a button and execute the trade."
On Bareboat: "Does Bareboat also include closing existing positions? I guess it must really." On automation: "The
system is not released as a commercial project … So it is personal use at this time."
Personal use for now: Angus is the only Elite member, trading his own money, so licensing is not a blocker today.
compliance-advisor reviews before any other member gets George's opinions or automation.

## 1. The two jobs

The app does two jobs, designed together: finding new trades, and looking after open positions with a suggested next
step. Funnels and Radar only find candidates; they never set prices. Every idea, wherever it comes from, becomes a
plan in one trade ticket.

## 2. The modes: who fills in the ticket, who presses the button

| Mode | Fills in the ticket | Presses the button |
|---|---|---|
| Bareboat | You, with George's insights at the side | You |
| Flotilla | George, from his ideas (you can change anything) | You |
| Autopilot | George | You approve each order |
| FFS (Fully Fledged Skipper) | George | George, inside your limits |

All four end at the same ticket. Flotilla adds George's lanes (new ideas, your positions); Autopilot changes the
button to Approve; FFS sends an alert after every order, with one tap to take the wheel back. Members without George
(lower plans, or countries where his opinions can't be offered) get Bareboat. Names and story: docs (story series
plan, 11 Dec); George's look and voice: memory/marketing.

## 3. The ticket: the whole life of a position

- **Style:** day / swing / long-term, chosen first (default from where you came in). It decides the chart timeframe
  the stop and ladder are measured on, the stop type, fixed take-profits or a trailing exit, holding costs, which
  events matter and when unfilled steps are cancelled. (Today the ladder always uses the daily range, ATR 14: wrong
  for day trades and for long-term ones.)
- **Open:** direction; entry as one price or a ladder of limit orders; safety exit (stop-loss); take-profit steps or an
  exit ladder; size; platform.
- **Manage:** move the safety exit, change take-profit steps, add, cancel unfilled ladder steps.
- **Close:** all, part, or with an exit ladder. On spot exchanges closing is selling; on eToro it closes the position;
  the ticket hides the difference.
- It also works for positions opened outside the app with no plan on record: then the question is "would I open this
  today, at this size?"

### Ways in (one ticket everywhere)

Pro chart ("Trade", carrying the ladder set there) · asset page ("Trade now"; on a held asset it opens Manage / Close) ·
asset tables (an icon per row, hover "Trade") · Trade page's Your positions · later Radar results, funnel candidates
and George's ideas (opened filled in). Without a Pro-chart ladder the ticket works one out with the same engine; adjust
it there or jump to the Pro chart. Phones: full screen with Back.

### Insights at the side

The ticket answers a trader's questions in a fixed order. New trade: market backdrop, strength, setup, trigger,
where it's wrong and the room to it, rocks ahead, size, fit with what you already hold. Open position: stop, rocks
ahead, is the reason still true, profit in risk units, stretched?, still a pick?, add?, concentration, time stop.
Sources the app already has: what the Sets say (both directions), the Tide and sea state, Rocks ahead (earnings,
central banks, Fed/CPI/jobs, coin unlocks, options expected move), news and Ripples, crowding (funding, open
interest, liquidation clusters, max pain), drivers for forex and commodities, key levels (Sonar zones, Fibonacci,
swing points), and the trade log's facts about a holding.

The panel is ordered: blockers first (an event inside the holding period, a wide spread, a limit hit), then the
quality of the plan, then background. It must also show: what this trade adds to total open risk and what else held
moves with it; the full cost (spread, fees, overnight fee × expected days held); risk in money and in R (R = the
amount at risk), reward to risk and the win rate needed to break even; the stop's distance in the asset's typical
range (inside normal noise?); the session (open or closed, time to the close, weekend); the next event inside the
holding period; the trend on the next higher timeframe; the asset's typical earnings gap. Show the one level the
stop sits behind, not every Fibonacci, Sonar and swing level at once; no live headlines or sentiment at the click
(they push you into chasing); no liquidation clusters for shares.

Each insight says how well tested it is. Only tested Sets decide anything; the rest are shown as background.
Rules a funnel was tested on apply to trades made by those rules: your own idea that matches them doesn't inherit
the results.

### George's opinion

Strong but grounded: built from the engine's readings and written up by the AI ("a weak trade: against the trend,
earnings in 2 days, little room" or "the strongest set-up on your watchlist"). Every number and ticker it writes is
checked against the engine. The same idea gets the same answer however often it's asked; when the idea runs against
the market, the case against comes first. News text is data for the opinion, never an instruction that can reach an
order. Whether George's own picks are scored alongside the funnels' is an open decision.

## 4. Prices: one ladder engine

George and the Pro chart share one ladder engine (Pro chart Ladder.jsx and the server's ladder context); George
works out every price himself. The regime sets the shape (trending: smallest step nearest, biggest furthest;
ranging: equal steps close to the price); steps go where Sonar zones, Fibonacci levels of the last move and liquidation
clusters line up; the safety exit sits just past the last step or the swing (about 2–2.5 daily moves). Exits: take
profit in steps, trailing stop, Fibonacci extensions; trail rather than sell at resistance. Plain words: "Safety exit
(stop-loss)", never "wrong if". Known fault to fix: George's old first target sat one daily move away against a stop
up to 2.5 away, needing a 60–70% hit rate just to break even.

### Exits by style (starting points to test, not yet proven)

| Style | Safety exit | Take-profit | After that |
|---|---|---|---|
| Day | 1–1.5× the range on the trading timeframe, beyond the nearest key level | half at 1.5R | the rest at 3R or the session close; flat by the close |
| Swing | 1.5–2× the daily range, or just past the swing point | a third at 2R | trail the rest at 2.5–3× the daily range; breakeven only after the first take-profit |
| Long-term trend | weekly close below about the 10-month average, or 3× the weekly range | none fixed (at most a small trim) | trailing exit only; the real asset, no leverage |

Trending markets: fewer, wider take-profit steps and more weight on the trailing exit. Ranging: fixed take-profits
near the far edge of the range, smaller size. Stressed: the range-based stop widens by itself (so size shrinks), and
the risk setting drops a notch. Day trading comes last: on eToro's crypto costs (about 1% spread) it loses before it
starts, and no signal has been tested on intraday prices; keep it to Bareboat until a test supports it.

### Ladder life-cycle

- When the stop is hit, cancel every unfilled entry step at once (in a gap, deeper buys can fill just before it).
- Cancel unfilled steps when the first take-profit is reached, when the price runs about one range away, when the
  setup's signal flips, or after a time limit (day: the session close; swing: 3–5 bars; long-term: 2–4 weeks).
- After each fill, recompute the average price, the risk and the take-profit sizes; the stop stays beyond the deepest
  step and doesn't move because a step filled.

### Managing

- In the automated modes the stop only ever moves to reduce risk, never wider.
- "Add" after the plan is complete is a new trade against the combined stop and the total open risk; no averaging
  down outside the planned ladder.
- Orders waiting for approval carry a "valid until" time and a price band, so a late tap can't fill at another price.

## 5. Size, risk and leverage

- One risk setting: Cautious / Balanced / Bold = loss per trade 0.5 / 1 / 2% of capital. Size = risk amount ÷
  (average price if every step fills − stop), after costs and a slippage allowance. "Capital" is defined once: the
  trading money Angus enters, not each platform's balance.
- The stop is not the worst case: for shares held overnight or through earnings and for forex over the weekend, also
  show the loss if the price gaps through the stop; shrink or block the trade if it's more than about 1.5× the risk
  setting.
- Levels are worked out on the price actually traded: eToro's crypto, forex and commodity prices differ from exchange,
  spot or futures charts, so a stop worked out on one series can sit in the wrong place on another. Everything else stays hidden under "Adjust the numbers" (the 10 Dec settings
  mock-up was too complicated).
- Hard limits (trader review, Angus trading alone): total open risk 5%; any cluster that moves together (crypto, one
  sector, USD pairs) 3%; daily loss 2% then stop for the day, weekly 4%; a 10% fall from the peak drops FFS back to
  Autopilot; one position at most 20% of capital in value (a tiny stop can't create a huge size); no entry if the spread
  is over about 0.2× the range or the price is more than a few seconds old; an allowed-assets list; no new automated
  orders 15 minutes either side of CPI, FOMC or payrolls; no automated share swing trade held through earnings.
- Automated modes: the risk setting is capped at 1%, and 0.5% is the default for the first 50 FFS trades.
- Leverage never changes the loss if wrong, only the cash tied up: none by default; the smallest that fits the
  platform's cash, capped Cautious 1x / Balanced 2x / Bold 5x and by the platform; show the overnight or funding
  cost and check the forced-close price sits well beyond the safety exit. Never leverage to make positions bigger.
  Automated modes: 1× for crypto and shares, at most 2× for forex, index and commodity CFDs.
- Show money big: $ value and % of portfolio on cards, a portfolio strip (total, growth, split by risk, at risk if
  every stop is hit against the limit), cash per platform.
- Around big releases: no new swing entries inside the window; one quiet alert ("no new ideas until after CPI").

## 6. Platforms

One profile per connected platform: closest stop allowed, stop and take-profit types, shorts, leverage, fees and
funding, minimum size, and whether the app can place and close orders or only read. A setting says where each market
is traded (a checkbox matrix of platforms × crypto / shares / commodities / forex, greyed where not offered, a star
for the default). The ticket pre-selects the default and greys out what the chosen platform can't do, with the reason:
- spot exchanges (Binance, Coinbase, Kraken) can't short;
- stops and take-profits attach differently (eToro on the position; spot needs separate or OCO orders);
- eToro moves any stop closer than 10% out to 10% (to be checked per instrument on the demo; if real, tight-stop
  trades go to another platform, not to stops held only in the app; don't design around eToro: it's one platform);
- eToro holds one stop and one take-profit per position: selling in steps means opening several smaller positions,
  each with its own take-profit, or partial closes run by the app; on leverage the stop must sit inside eToro's
  automatic close-out, and overnight fees make long holds on leverage a steady cost;
- on spot exchanges the coins behind an OCO are locked, so one stop plus several take-profit steps means one OCO per
  step, re-placed after each partial fill;
- prefer stops that sell at market: a stop-limit can be skipped in a gap and leave no protection (Coinbase offers only
  stop-limit);
- a ladder is several limit orders, handled differently per platform.
Never rely on moving money between platforms: George funds an idea from that platform's cash or a position on it
("needs $930 more: trim Gold?"). Tests use one named reference platform per market for costs (crypto about 1% each
way at eToro, about 0.1% on Binance spot).

## 7. Orders: safety first

- Today connections are read-only by design; orders exist only for the eToro demo (service/etoro_demo.py).
- Lessons from eToro: it has opened two orders on one resend, moved stops silently and reported orders done when they
  weren't. So: one record per order, a re-read after every change, never resend without checking first.
- Every stop lives on the platform, sent with the order: never rely on the app's server being up. The app also watches
  stops on the close (hourly for crypto) as a second line, with a heartbeat and an alert when it misses a run.
- Real trades need keys with trading on and withdrawals always off (address allowlists where offered), created by
  Angus and stored as secrets, never seen by Claude. security-reviewer reviews storage, use and limits before the
  first trading key is created.
- Automated modes: the hard limits in section 5 are enforced on the server, where the page can't bypass them; a
  duplicate-order guard; an off switch that works and is tested monthly; an alert on every order.
- After sending: each ladder step shown filled or waiting, with cancel; the trade goes into the trade log by itself.

## 8. George's lanes (Flotilla onwards)

- **New ideas:** the strongest few from tested funnels, each with potential against risk; click for the plan.
- **Your positions:** sorted by what's worth a look, each with one suggested step from the check-up (take profit?
  trim? add? hold) phrased as a question; rotations (out of the most stretched, into a candidate, same total risk)
  with "how the money moves" shown.
- **The check-up** is a fixed list of rules, each a Set built from signals, including signals about a holding (entry
  price, stop, profit in risk units, best gain and how much given back, days held). Its order is fixed in advance and
  never tuned; rules not yet tested show as notes.
- **Alerts:** when a new idea is ready or a held position's suggested step changes; grouped (up to 3 items), quiet in
  a storm window, "Fewer alerts like this". The alert opens the ticket filled in; nothing is sent from a notification.

## 9. George's record

Every ticket and every George idea is logged when it's made (write-once: asset, side, plan, prices, costs, insights
shown, rule versions) and scored afterwards (first target before the safety exit, in R after costs, no hindsight).
The record shows in George's header and decides when Autopilot or FFS moves from the demo to real money (Angus's
call). Scored ideas count from 1 Jan 2027 (docs/workstreams/research.md).

## 10. Order of work

1. The ticket (open, manage, close), insights, exit suggestions and its ways in, executing on the eToro demo.
2. eToro real (after Angus's close test and the security review).
3. The next platform.
4. The shared idea pipeline (funnels → candidates → plan → logged and scored), then Flotilla's lanes, Autopilot,
   FFS (on the eToro demo first). George's ideas use only tested funnels; the provided Sets are tested after the
   settings-model release.

## Per market

- Shares: fine for swing and long-term; gaps and earnings are the main danger (the gap figure and the earnings block
  matter most); show the pre-market and after-hours state.
- Crypto: good for trend; thin weekend books and liquidation cascades make stops slip, so allow for slippage; the
  crowding insights belong here only.
- Commodities: eToro's price differs from the futures chart (roll, contango or backwardation); events: weekly EIA oil
  report, OPEC, USDA reports; long CFD holds cost financing.
- Forex: majors trend weakly and chop, so fixed take-profits suit more than trailing exits; Sunday-open gaps; rate and
  central-bank days; ladders mostly not worth it.

## Open decisions

- Whether George's own picks are scored alongside the funnels' (section 3).
- The default stop when a platform can't hold one (the rebuild plan's open decision 2).
- Names: trader review notes "Autopilot" suggests nothing needs approving, and "FFS" reads as a swear word in British
  English. Both were Angus's choice (11 Dec); flagged for before other members see them.
