# Trade: one ticket, four modes (agreed with Angus, 19 Dec 2026)

Status: design agreed in principle; trader-reviewer and security-reviewer to review before any mock-up or build.
Personal use for now: Angus is the only Elite member, trading his own money, so licensing is not a blocker today;
compliance-advisor reviews before any other member gets George's advice or automation.

## The modes: who fills in the ticket, who presses the button

| Mode | Fills in the ticket | Presses the button |
|---|---|---|
| Bareboat | You, with George's insights at the side | You |
| Flotilla | George, from his ideas (you can change anything) | You |
| Autopilot | George | You approve each order |
| FFS (Fully Fledged Skipper) | George | George, inside your limits |

All four end at the same trade ticket. Flotilla adds a "George's ideas" lane (and "Your positions" with George's
suggestions); Autopilot and FFS change the button (approve; then an alert after George traded, one tap to take the
wheel back). Bareboat is no longer "no advice": it is your own trade with insights beside it.

## The ticket covers the whole life of a position

- Open: direction, entry (one price or a ladder of limit orders), safety exit (stop-loss), take-profit steps or an
  exit ladder, size, platform.
- Manage: move the safety exit, change take-profit steps, add, cancel unfilled ladder steps.
- Close: all, part, or with an exit ladder. On spot exchanges closing is selling; on eToro it closes the position;
  the ticket hides the difference.

## Ways in (one ticket everywhere)

- Pro chart: "Trade" carries the auto ladder already set there.
- Asset page: "Trade now" by the asset's name; when held, opens on the position (Manage / Close).
- Asset tables: an icon per row (hover: "Trade").
- Trade page: Your positions list (read from connected platforms).
- Later: Radar scan results, funnel candidates, George's ideas (opened already filled in).
Without a ladder from the Pro chart, the ticket works one out with the same auto-ladder engine; adjust it in the ticket
or jump to the Pro chart. Phones: the ticket opens full screen with Back.

## Insights at the side (gathered from what the app already has)

What the Sets say (both directions), the market's weather (Tides, sea state), Rocks ahead (scheduled events),
news and sentiment, crowding (funding, open interest, liquidation clusters), earnings dates, key levels (Sonar zones,
Fibonacci, swing points). Suggested safety exit, take-profit steps and exit ladder; suggested size from one risk
setting (Cautious / Balanced / Bold: loss per trade 0.5 / 1 / 2% of capital). Every suggestion can be changed.

## Platforms

A setting says where each market is traded (checkbox matrix: connected platform × crypto / shares / commodities /
forex, greyed where the platform doesn't offer it, a star for the default). The ticket pre-selects the default for the
asset's market and greys out what the chosen platform can't do, with the reason:
- spot exchanges (Binance, Coinbase, Kraken) can't short;
- stops and take-profits attach differently per platform (eToro on the position; spot exchanges need separate or
  OCO orders);
- eToro's stop must be at least 10% from the price;
- a ladder is several limit orders, handled differently per platform.

## Execution and keys

Today connections are read-only by design; orders exist only for the eToro demo (service/etoro_demo.py).
Real trades need keys with trading on and withdrawals always off, created by Angus and stored as secrets (never seen
by Claude). security-reviewer reviews storage, use and hard limits before any trading key is created.
Hard limits for any automated mode: maximum size per trade, maximum loss per day, maximum open risk, an off switch
that works, an alert on every order.
After sending: each ladder step shown as filled or waiting, with cancel; the trade goes into the trade log
automatically. Every ticket is logged (asset, side, plan, prices, insights shown, versions), which starts George's
idea record.

## Order of work

1. The ticket (open, manage, close), insights panel and exit suggestions, its ways in, executing on the eToro demo.
2. eToro real (after the close test and the security review).
3. Next platform.
4. The shared idea pipeline (funnels → candidates → George's plan → logged and scored), then Flotilla's ideas lane,
   Autopilot (approve each), FFS (on the eToro demo first; real money when Angus decides the record justifies it).
George's ideas use only tested funnels (the provided Sets are being tested after the settings-model release).
