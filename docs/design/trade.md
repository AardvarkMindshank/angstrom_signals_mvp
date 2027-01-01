# Trade and George: the one design document

The single source for the Trade page and George (agreed with Angus, 19 Dec 2026). It replaces the George and Trade
parts of: docs/backlog.md ("George, the autopilot", "AI market analyst"), the "Engine blueprint" doc's Trade section,
and the mock-ups "AI Analyst mock-up" (10–12 Dec), "Trade plan workflow" (5–6 Dec) and "Portfolio value" (7 Dec), which
stay as picture references only. Where they differ from this file, this file stands. Signals, Groups, Sets and funnels
stay in docs/design/settings_model.md and the rebuild plan; testing rules in docs/workstreams/research.md.

Status: agreed in principle; trader and security reviews folded in (19 Dec); next a mock-up.

Angus, 19 Dec: "I just want to define and execute a trade directly with insights at the side … from the Pro chart …
I use the auto ladder functionality, and then I move to the trade function and get additional insights. Then I refine
the ladder entry if I want. The system also advises on stop loss, take profits, and ladder exit. I select from the
platforms (with the default pre-selected) all according to asset type. Then I press a button and execute the trade."
On Bareboat: "Does Bareboat also include closing existing positions? I guess it must really." On automation: "The
system is not released as a commercial project … So it is personal use at this time."
Personal use for now: Angus is the only Elite member, trading his own money, so licensing is not a blocker today.
compliance-advisor reviews before any other member gets George's opinions or automation.

## 0. Updates, 20 Dec 2026 (after positions and price alerts went live)

- **Ways in, added:** each row of Watchlists › My positions and Trade Log › Open now opens the ticket on Manage / Close
  for that holding; the asset page's "Trade now" does the same on a held asset.
- **Price alerts from the ticket:** after opening a trade, one tap sets price alerts at the plan's levels (e.g.
  "near take-profit 1", "a ladder step about to fill"), using the alerts that now exist (price_alerts). Alerts are
  never protection: the safety exit rests on the platform.
- **Positions data already in place:** side, profit or loss, what every stop would cost the account, stop distance
  in daily ranges, past-stop and no-stop flags (service/signals.py positions_for, tradelog_insights.open_now). The
  ticket's "Check first" panel uses these, not a second calculation.
- **Write-once idea record for Edge Watch** (docs/research/edge_watch_brief_2026-12-20.md, parked): every ticket and
  every George idea records which Sets were behind it and their test status at that moment, besides the plan and the
  fills (section 9), so forward records can start from the first trade.
- **Naming:** "Stop" becomes "Safety exit (stop-loss)" across the whole app as part of building the ticket
  (Pro chart Ladder, tables, Open now, alerts, Help, translations).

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

**Updated 29 Dec (agreed):** Flotilla is for the member's own ideas with George advising at the side; Autopilot is where George proposes new ideas and changes to positions and the member decides each one. Separate tabs; see whole_trade.md. This replaces the Flotilla row above and "Flotilla adds George's lanes" below.

All four end at the same ticket. Flotilla adds George's lanes (new ideas, your positions); Autopilot changes the
button to Approve; FFS sends an alert after every order, with one tap to take the wheel back. Members without George
(lower plans, or countries where his opinions can't be offered) get Bareboat. Names and story: docs (story series
plan, 11 Dec); George's look and voice: memory/marketing.

## 3. The ticket: the whole life of a position

- **Style:** day / swing / long-term, chosen first (default from where you came in; otherwise Swing, Angus's default,
  19 Dec). It decides the chart timeframe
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

Leverage insights (Angus, 19 Dec). George never picks a "best" leverage: it changes only the cash tied up, never the
loss if wrong, and is never used to make a trade bigger. He says: whether any is needed (this trade's cash against
the platform's free cash); its cost against the hoped-for gain (overnight or funding fees × the style's typical days
held, as a share of the profit at take-profit 1; flag it when that share is large); the room to the platform's forced
close in daily moves against the room to the safety exit (block the trade when the forced close sits near or inside
it); gaps (weekend crypto, earnings, forex weekends) can jump past both; total exposure (positions together as a
multiple of capital, and how concentrated), the real danger once leverage frees cash; less or none in stormy
markets or on very jumpy assets; for crypto, funding rates as a cost and as a crowding sign (very high funding:
many leveraged buyers, shakeouts more likely; shown, not tested). On eToro a short is a CFD and pays overnight fees
even at 1×; a plain long buy without leverage owns the asset and pays none. In the ticket: one line under Size
("No leverage · uses $X of your $Y free"), opening to cash tied up, the overnight fee, the forced-close price and
the safety exit when leverage is needed; greyed on spot accounts; refused with the reason when the risk setting
allows none. On eToro each ladder order is its own position with its own forced close (show the nearest);
crypto CFDs and their leverage cap depend on which eToro company serves the member (grey out with the reason where
not offered); crypto CFD fees are charged every night, weekends included, from eToro's table per instrument. The
ticket also shows total exposure before and after the trade.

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
clusters line up; the safety exit sits just past the last step or the swing (a swing: 2 daily moves from the average entry; exact rule in whole_trade.md). Exits: take
profit in steps, trailing stop, Fibonacci extensions; trail rather than sell at resistance. Plain words: "Safety exit
(stop-loss)", never "wrong if". Known fault to fix: George's old first target sat one daily move away against a stop
up to 2.5 away, needing a 60–70% hit rate just to break even.

### Exits by style (starting points to test, not yet proven)

| Style | Safety exit | Take-profit | After that |
|---|---|---|---|
| Day | 1–1.5× the range on the trading timeframe, beyond the nearest key level | half at 1.5R | the rest at 3R or the day's end; flat by the day's end, or turned into a swing (below) |
| Swing | 1.5–2× the daily range, or just past the swing point | a third at 2R | trail the rest at 2.5–3× the daily range; breakeven only after the first take-profit |
| Long-term trend | weekly close below about the 10-month average, or 3× the weekly range | none fixed (at most a small trim) | trailing exit only; the real asset, no leverage |

Trending markets: fewer, wider take-profit steps and more weight on the trailing exit. Ranging: fixed take-profits
near the far edge of the range, smaller size. Stressed: the range-based stop widens by itself (so size shrinks), and
the risk setting drops a notch. Day trading comes last: on eToro's crypto costs (about 1% spread) it loses before it
starts, and no signal has been tested on intraday prices; keep it to Bareboat until a test supports it.

### Trailing and day trades (Angus and trader review, 19 Dec)

- **One trade, one safety exit.** A ladder is one position with one reason and one price that proves it wrong; the
  rungs only improve the average entry. The safety exit stays fixed until take-profit 1. Then the unfilled rungs are
  cancelled, the stop moves to the entry price, and one trailing stop covers the rest. A trail on an early rung while
  deeper rungs still wait would sell in the same dip the ladder buys into.
- **How the trail moves:** the app moves the stop itself once a day, after the daily close (weekly close for
  long-term), to 2.5–3 daily moves (long-term: about 3 weekly moves)
  behind the highest close (lowest for shorts), and only ever closer. The stop always rests on the
  platform, so it still protects if the app is down. Platform trailing orders (Binance, Kraken, eToro, IBKR all have
  them) trail a fixed % tick by tick and fire on intraday wicks, so they are a fallback, not the default. Close-based
  exits (long-term: a weekly close below the 10-month average) can't be platform orders: the app acts at the close,
  with a wider stop resting on the platform for disasters.
- **In a strong trend keep the trail's distance; don't tighten it.** Healthy trends pull back. Tighten only when the
  trend looks tired (a near-vertical run, price stretched far above its average): an insight from Stretch, not an
  automatic move.
- **Later, maybe: "separate trades".** Each rung its own trade: its own size, its own fixed stop, each counted fully
  against the limits; a rung trails only after its own first take-profit. Not offered at launch.
- **Day trades and the day's end.** Crypto has no session close, so "the close" is the end of the member's trading day
  (a setting). Day trades stay in Bareboat until a test supports them (above). Nothing is forced: at the day's end
  the ticket asks "close it, or turn it into a swing?" The swing choice is offered only when the trade is in profit and
  a swing setup is valid on the daily chart; otherwise it would be a losing trade held on hope. Turning it into a
  swing redoes the plan on the daily chart (wider stop, size re-checked and trimmed if
  needed to keep the same money at risk, limits re-checked) and shows the new numbers before anything changes on the
  platform. If automated modes are ever allowed day trades, they close them by the day's end.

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

- Risk appetite: Cautious / Balanced / Bold = loss per trade 0.5 / 1 / 2% of capital. Size = risk amount ÷
  (average price if every step fills − stop), after costs and a slippage allowance. "Capital" is what the connected
  accounts are worth now (changed 1 Jan 2027 with Angus: a typed, saved figure goes out of date as the account moves).
  With no platform connected: no size. In the members' planning ticket: ask "Most you'd lose on this trade (US$)", typed
  each time and never saved, show the total to buy large, and say we can't see the account, so 20% in one position and
  5% at risk in all are theirs to check.
- The stop is not the worst case: for shares held overnight or through earnings and for forex over the weekend, also
  show the loss if the price gaps through the stop; shrink or block the trade if it's more than about 1.5× the risk
  setting.
- Levels are worked out on the price actually traded: eToro's crypto, forex and commodity prices differ from exchange,
  spot or futures charts, so a stop worked out on one series can sit in the wrong place on another.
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

### George's settings: every option, complexity hidden until needed

**The drawing exists: docs/design/drawings.md, first row. Build that one.**

Angus, 19 Dec: "I do think we need all the options we discussed previously … Maybe there is a way to hide some of
the complexity for when it's needed." So all the 10 Dec options stay, in eight sections. Each section shows one line
saying what it's set to (e.g. "Balanced · 1% a trade · 6% at most at risk") and opens only when tapped; a section
you've changed is marked Custom, and picking a preset again brings back its numbers.
1. Risk appetite: Cautious / Balanced / Bold; open it to adjust the numbers (loss per trade, total at risk, clusters,
   open ideas, new per day, daily / weekly loss, the losing-month brake, leverage caps).
2. Trading styles: the split between day, swing and long-term with their bands; fixed, or let the weather move it
   (at most 5% a week, new ideas only; nothing sold to rebalance; every change shown). The split is measured on the
   money in open positions of each style (position value, after any leverage); section 1's limits still cap the money
   at risk. George picks and sizes ideas inside it; in Autopilot and FFS a full
   style gets no new trades. In Bareboat and Flotilla it is a guide, not a block: the ticket's "Check first" shows
   the style's share before and after this trade, and warns when it goes past its band.
3. What George looks at: markets; long only or long and short; around big releases (pause / go smaller / carry on).
4. Where you trade: the platform × market matrix with defaults (section 6).
5. Your positions: which accounts George reads; core holdings he never suggests selling.
6. How George ladders: shape (auto / equal / bigger further away), where the steps go (auto / daily move / Fibonacci /
   support and resistance), 2–6 steps, exits (take profit in steps / trailing stop / Fibonacci extensions).
7. How much George does: the mode (Bareboat / Flotilla / Autopilot / FFS), and demo or real money.
8. Alerts: where (app, push, email), quiet hours, a daily maximum.
Changing a limit to make it safer takes effect at once; loosening it needs a fresh two-step code and waits 24 hours
(section 7).

## 6. Platforms

Angus's choice (19 Dec): move off eToro as the main platform (the 10% minimum stop and its costs). Platforms must
serve the country the account holder lives in (decided by residence, not citizenship).
- Shares, forex, commodities: **Interactive Brokers** (IBKR Pro; ask which IBKR company serves the holder's country of
  residence and open with that one), Saxo the alternative. IBKR's paper account (free, once the live account is open and funded) is where
  the ticket and George are tested. Its trading connection for individuals needs IBKR's gateway program running, with
  a sign-in Angus approves in the IBKR app about once a day: the gateway runs inside the executor (section 7), the app
  pushes "Approve IBKR on your phone" before it expires, stops live on IBKR so positions stay protected while signed
  out, and automated modes pause and say why. Other members later would need MarketNavi registered with IBKR.
- Crypto: an exchange confirmed to serve the holder's country (some countries block unlicensed exchanges); IBKR or
  Saxo crypto if offered. Crypto shorts need futures where allowed.
- eToro stays until the new accounts are open and tested; its demo is used first because its order code exists.
- Not financial or tax advice: where money is held and when it is brought home is a question for a tax adviser.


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

## 7. Orders: safety first (security review, 19 Dec)

- Today connections are read-only by design; orders exist only for the eToro demo (service/etoro_demo.py).
- Lessons from eToro: it has opened two orders on one resend, moved stops silently and reported orders done when they
  weren't. So: one record per order, a re-read after every change, never resend without checking first.
- Every stop lives on the platform, sent with the order: never rely on the app's server being up. The app also watches
  stops on the close (hourly for crypto) as a second line, with a heartbeat and an alert when it misses a run.
- **One executor holds trading keys.** A small Render background worker with no public address is the only thing
  that ever holds or uses a trading key. For Angus alone, his keys are environment secrets on that worker only: not in
  GitHub (anything that can push a workflow could read them), not in Supabase Vault (anything with the service-role
  key, which 23 workflows and the web service hold, could decrypt them), not on the web service. Later, for members:
  keys in the database encrypted with a master key that lives only in the executor. George, GitHub jobs and the web
  service can only ask for an order by writing a row; they never hold a key.
- Keys: trading on, withdrawals always off, created by Angus, never seen by Claude. Exchange trading keys must be
  locked to fixed outgoing addresses (a thief with a trade-only key can drain an account through trades on a thin
  coin), so the executor goes out through a fixed address (Render static outgoing IPs if suitable, else a small
  relay). Never trade from GitHub Actions. Write down where each platform's key-removal page is, before creating keys.
- **The read-only path refuses trading keys:** where a platform can say what a key may do (Binance, Coinbase), refuse
  any key with trading or withdrawals on when it's saved; saving a connection needs two-step.
- **Every order is confirmed in two steps on the server:** preview (the server works out the exact order and stores a
  ticket with a single-use ID, valid about 60 seconds), then confirm with a fresh two-step code. The server re-checks
  the sign-in (no 5-minute cache) and sends only the order it stored, never what the browser sends at confirm. While
  it's Angus only, only his user ID may trade. Autopilot approvals happen in the app after signing in, never from an
  email or push link. Trading endpoints keep bearer-token sign-in, never cookies.
- **Never twice:** each ticket and each ladder step has a unique order ID (a database uniqueness rule); each order moves
  claimed → sending → sent / refused / unknown; the executor claims work through a database lock (two can overlap
  during a deploy). After a timeout or restart, never resend: look the order up first; if it still can't be confirmed,
  stop and ask Angus.
- **Limits are checked in the executor, just before every send,** against the account as the platform reports it, never
  against numbers from the screen: largest order, leverage, allowed instruments, a stop on every order, a price band
  against fat fingers, most orders per hour, largest loss per day, largest open risk (a position without a stop counts
  at full size). Limits sit in a table only Angus can change.
- **Kill switch:** one database flag read before every order; Angus can flip it from his phone; it flips itself on a limit
  breach, a run of refusals or a duplicate found.
- **Audit log written before sending:** if the order intent can't be saved, nothing is sent. It records the ticket and
  order IDs, who or what started it (Angus / Autopilot / FFS) and how it was confirmed, the asset, exact parameters,
  each limit check, the reference price, the platform's raw answer, timings, and the George idea and model versions.
  Only the executor adds rows; nobody edits or deletes them. No names, emails, account numbers or balances in logs or
  the repo; never exported to the reports branch.
- **George never decides an order directly:** he writes a structured idea (asset from the allowed list, direction,
  numbers) checked like a manual ticket. News and member text never become order fields; no AI step has a key, a tool
  or a route to the executor.
- A daily check compares positions on each platform with our records and alerts on any difference.
- **Before the first real trading key:** all of the above built and tested on the eToro demo, including a forced
  timeout and a duplicate run (no double orders), a limit breach and the kill switch, a replayed ticket, and a pasted
  trading key refused by the read-only path; then start with a small, separate amount of money, and security-reviewer
  re-checks the built code.
- Existing exposure found (read-only keys, not trading): Trade Log keys are decrypted inside GitHub Actions runs on the
  public repo (a stray print would publish one); two-step is checked once per session, not per order; the demo order
  path has no duplicate guard of its own, accepts leverage up to 100, and carries on if its record fails to save.
  Tidy-ups: pin GitHub actions to commit IDs, add read-only permissions to the 17 workflows without them, cut down
  which workflows get the service-role key (and change it once trading keys are separate), add a Content-Security-Policy
  header to the website.
- Automated modes: the hard limits in section 5 are enforced on the server, where the page can't bypass them; a
  duplicate-order guard; an off switch that works and is tested monthly; an alert on every order.
- After sending: each ladder step shown filled or waiting, with cancel; the trade goes into the trade log by itself.
- The Journal (trade log): fills, fees and closes keep arriving from each platform's own records, as today, so trades
  placed outside the app show up too. The ticket adds what a platform can't know, joined by the order ID so nothing
  is counted twice: the plan (style, ladder, safety exit, take-profits, size, risk setting, leverage), the mode and
  who pressed the button, the insights and George's opinion as shown at the time, and every later change (stop moves,
  cancels, a day trade turned into a swing). The Journal can then compare plan with outcome: the result in R, whether
  the plan was followed, and how trades went when George was for or against them.

## 8. George's lanes (Flotilla onwards)

The rules here stand. funnels_and_positions.md (28 Dec 2026) was rejected and overrides nothing.

- **New ideas:** the strongest few from the provided funnels, each with potential against risk; click for the plan.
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
2. IBKR's paper account, then IBKR real (after the security review's conditions in section 7).
3. A crypto exchange confirmed for the holder's country.
4. The shared idea pipeline (funnels → candidates → plan → logged and scored), then Flotilla's lanes, Autopilot,
   FFS (on the eToro demo first). George's ideas use only the provided funnels.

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
