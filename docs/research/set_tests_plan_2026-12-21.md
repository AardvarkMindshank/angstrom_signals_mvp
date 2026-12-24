# Testing the provided Sets: plan v2 (21 Dec 2026; quant and trader must-fixes applied)

The test family itself (42 claims in the first batch, α 0.04; 6 later-chart claims, α 0.01; confirmation windows;
controls) was agreed on 19 Dec 2026 (settings-model plan v2.1, approved by Angus 18 Dec; quant and trader GO). This
plan does not reopen it. It adds what is new since then: **how costs are handled**, and the order of work to the
first report.

## 0. Angus's words (verbatim)

- 21 Dec 2026: "Regarding costs, again we seem fixated on etoro. How should we handle the significant differences in
  costs. We could easily dismiss an arise to the etoro costs. I don't want to do that because I can trade elsewhere.
  Maybe we need a costs range or something." ("arise" read as "edge": an edge could be dismissed because of eToro's
  costs.)
- 21 Dec 2026, on the proposal below (test the edge, report each Set's break-even cost, judge it against each
  platform's real costs): "It's a good plan. Thanks."
- Earlier, still standing: test everything on the older data first; the hold-out (30 Oct 2024 to 31 Dec 2026) is never
  read; funnels may use untested Sets as long as their status is always clear; don't build the operating model
  around eToro (16 Dec 2026).

**Interpretation.** A Set's status must not depend on one platform's fees. The test answers "is there an edge, and
how much cost can it carry?"; the answer to "does it hold up for me?" depends on where the trade is placed, and is
worked out from a table of platform costs that can change without re-testing anything.

**This replaces** the 19 Dec rule that every claim is judged "after eToro's costs (1% each way plus spread on crypto,
overnight fees on shorts)" (provided.CARD_RULE) and the memory note that crypto shorts are charged eToro's short
costs.

## 1. The question and the decision

For each claim in the agreed family: does the Set's edge exist before platform fees, and what is the largest
round-trip cost at which it still holds? Decision: each combination's status, the platforms on which it holds up,
which Sets may sit in provided funnels, and later which Sets George may use and on which platform.

## 2. Practice

Systematic desks report gross and net results and the break-even cost (the cost per trade at which net return is
zero), then compare it with the execution cost of each venue (implementation shortfall). A strategy is run where its
break-even comfortably exceeds the venue's cost. Turnover is reported with it, because break-even per trade and
yearly cost drag are two views of the same thing.

## 3. Costs: definitions

A trade's cost has two parts, kept apart:

1. **Market cost** (inside the test): half the bid-ask spread on entry and on exit, plus slippage that grows as the
   asset gets thinner. Method: the Abdi-Ranaldo high-low spread estimate, with its parameters (floor, cap, volatility
   scaling) fixed on development data before any confirmation result is read. Each month's inputs come **from the
   previous month only** (point in time, never the same month), and the cost is scaled up on volatile days, so Sets
   that fire on stress days (C3, E3) are not undercharged. Floors set now: half-spread 0.02% for S&P 500 shares, 0.05%
   for BTC and ETH, 0.10% for other coins; cap: three times the coin's previous-month median, applied before the volatile-day scaling so a stress spike (March 2020) is never cut off; the must-pass fails if it is. The quant confirms the
   numbers on development data before freezing. Market cost is Binance's (the deepest crypto book); other crypto
   venues' wider spreads go in their platform rows (section 5). Shares use one market cost for every venue.
   **Must-pass:** BTC and large shares cheapest, thin coins dearest, a spread spike in March 2020 in both markets.
2. **Platform cost** (outside the test): fee each way (a % or a fixed dollar amount), the venue's extra spread over
   Binance for crypto, and holding cost: overnight fees on CFDs and leveraged or short positions, margin interest or
   rollover, or perpetual-futures funding. Currency conversion on deposit is a one-off: shown, not in the verdict;
   only trades priced in another currency than the account pay it per trade.

**Edge** = the claim's comparison, judged on returns after market cost only. This is the registered test; its p-value
goes into the Holm family as agreed on 19 Dec.

### How each platform's verdict is worked out (trade by trade, no new test)

Each claim's test stores its full trade list: entry and exit dates, side, days held, return after market cost, and
the comparison's trades. For each platform row (section 5) the verdict is arithmetic on that list: its fee on each
trade (fixed-dollar fees at a stated reference position of $1,000), its holding rate times the actual days held, and
perpetual funding on the actual dates held. Then parts (a) and (b) of "holds up" are worked out again with the
**same week-clustered block bootstrap as the edge test** (overlapping trades otherwise make the interval far too
narrow), taking the one-sided 95% bound. A platform holds up when both bounds stay on the right side.

This adds no Holm tests: the edge test is the family's claim. The cost verdict is a separate one-sided 5% statement
per claim and platform, not covered by Holm; the card says so in plain words. A platform table change re-runs the
arithmetic, not the test.

### Break-even cost (B, B-low): the summary on the card

B = the largest round-trip platform cost (entry + exit + holding over the claim's typical holding period) at which
the claim still holds; B-low = the same from the bound. Shown on the card beside **the comparison's own B** (on
crypto longs 2021-24, random entries would also clear most costs: members should see how much of B is the market's
rise). Defined per claim type, written on each card before freezing:

| Claim type | Sets | B means |
|---|---|---|
| Matched comparison (same trades and holding as the comparison: random entries, "No" days) | B1, B2, C1, C2, C3, E3 | Costs cancel in part (a), so B = the Set's own mean return per trade (part (b)). E3 is a return claim and sits here. |
| Returns measured in daily moves | B1, B6, C2 | The edge test uses moves; B converts to % as the weighted mean Σ(r/σ)/Σ(1/σ), stated on the card. |
| Relative to a market or peers | B5, B6 | Part (b) is the return of the trade the member actually places (the coin or share, unhedged), not the excess over the market. |
| Fewer trades than the comparison | C4 | Both sides exit on the same rule. Part (b) is per opportunity (a missed trade counts as zero), stated on the card. B is part (b)'s limit; part (a) widens with cost and doesn't bind. |
| Holding filter with a lag budget | M1 long | Not "beats buy-and-hold": B = the cost per switch at which its lag reaches its budget (2 points a year for shares, 10 for crypto), also shown as a yearly cost. |
| Variable holding | M1 short | Holding days at the platform's overnight or funding rate on the actual dates, plus the round trip. |
| Risk only | E1 | Costs can't change a tail comparison of identical trades: status from the edge test alone; platforms "not applicable". |

**Not enough data** comes from a minimum number of independent spells or weeks written on each card before
results, never from a negative B-low.

## 4. Statuses (replacing the 19 Dec list)

One rule, checked against its own examples. Per combination (Set, chart, direction, market), dated:

- **Tested, holds up** (green): the edge test passes, and at least one platform the member can use for that market and
  side clears both bounds. Shown with the platforms it held up on, among those open to the member.
- **Tested, edge too small for costs** (amber): the edge test passes, but no usable platform clears. A real edge that
  is too dear to trade, said differently from "no edge".
- **Tested, no edge** (red): the edge test fails.
- Unchanged: **Not enough data**, **Forward only (from 1 Jan 2027)**, **Untested**, **Held back**, with reasons.
  The new amber status is added to provided.STATUSES and ranks second weakest, straight after "Tested, no edge", in the
  funnel's weakest-stage rule.

The trade-by-trade platform verdict (section 3) decides; B-low is only the card's summary at the typical holding
period, and near the line the two can differ. Illustration only: B-low 0.3%, Binance round trip 0.2% (0.1% each way),
eToro 2.1% → green, held up on Binance. Same
Set for a member who can't use Binance and whose other platforms cost more than 0.3% → amber for that member.

**Provided funnels.** A trading stage may hold green, untested or forward-only combinations; never red or amber.
Cost is judged only on stages that make the trade: filter stages (E1, E3, and M1 long used as a market filter) are
never knocked out by cost. Which members' platforms decide "usable" for a provided funnel: section 9.

**Where costs show in the app:**
- **A Set's card and About this Set**: the platforms it holds up on, B-low and the comparison's B, with the date.
- **The trade ticket**: the cost row for the instrument actually chosen (real asset, or leveraged or short CFD), at
  the member's actual position size and the holding period that was tested. If it doesn't clear, a warning about the
  member's own platform only, never a block and never naming other platforms (compliance, 21 Dec): "Cost here, held
  about 28 days as tested, is about 1.2%. This Set's tested edge carries up to 0.6%." with a "See platform costs" link
  to the Set's card.
- **Wording everywhere** (compliance): past tense and dated, with the method: "In testing to 29 Oct 2024, at each
  platform's published base-tier fee (read [date]), this Set's past edge was larger than the round-trip cost on:
  Binance, Kraken. Fees change; past results don't predict future ones." Platforms alphabetical, plain names, no
  logos, no "best" or "use X", links only to each platform's own fee page. eToro treated like every other platform.
  No affiliate links, referral codes or payments from platforms.
- **George, later**: suggests only platforms where the Set holds up for that member.

## 5. The platform cost table

A stored, dated table: one row per platform × entity or region × market × instrument × side. Columns: who may use it
(regions where it is offered to retail), fee each way (% or $), extra spread over Binance (crypto), holding cost and
how it is charged (rate, every day or triple on Fridays, funding interval 8h/4h/1h), source link and the date read.
**Base tier (highest fee, no volume discount), taker orders.** Every change after it is first frozen is logged with
its date and source; no tier choices after results.

Rows to fill from official pages (figures read 21 Dec 2026; the others marked to confirm):

| Platform | Crypto long | Crypto short | Shares long | Shares short |
|---|---|---|---|---|
| eToro (split by entity: US, EU, UK, AU, other) | 1% each way (since Jul 2025). Leveraged: CFD with a daily overnight fee, charged every day | CFD: 1% each way plus a daily overnight fee (rate from the platform). Not for UK retail (no crypto CFDs) or eToro US (no CFDs) | US entity: $0. Elsewhere $1-2 a trade, by country and exchange (fixed $). Leveraged: CFD at (6.4% + benchmark) a year, triple on Fridays | CFD, outside the US: 0.15% each way (to confirm); overnight zero on easy-to-borrow and borrow cost ÷ 365 a night on hard-to-borrow (as read on eToro's CFD overnight-fees page; confirm); triple on Fridays |
| Binance (Binance.com; Binance TH is spot only; derivatives not for US or UK) | spot 0.1% each way | USDⓈ-M perpetual 0.02% maker / 0.05% taker each way plus funding on the actual dates (interval per contract); or margin borrowing at the daily rate | not offered | not offered |
| Kraken | Kraken Pro spot, Tier 1: 0.40% maker / 0.80% taker (kraken.com/pro/fees, read 21 Dec 2026) plus extra spread on alt coins | Margin (opening fee and rollover every 4 hours: BTC 0.01%, most others 0.02%, so about 22-44% a year) or Kraken Futures (about 0.02% / 0.05%); the Kraken app's perps are a separate row (0.25% each way). US and UK limits to confirm | US and EEA stocks commission-free (regulatory fees may apply) | not offered unless confirmed |
| Coinbase (Advanced, not simple buy, which costs about 1.5% plus spread) | base tier to confirm from Coinbase's own page: a secondary source gives 0.50% maker / 0.90% taker from 16 Sep 2026, higher than the older base tier (about 0.40% / 0.60%) plus extra spread on alt coins | perpetuals: three products by region (US, International, EU); confirm each | confirm whether offered | not offered |

Perpetual funding is used only after the funding history passes the checks E4 is waiting for. Until then, perp short
rows read "not yet costed" and shorts are judged on the other rows (margin, CFD).

## 6. Order of work to the first report

Already done (records): the research coin list rebuilt month by month with dead and renamed coins (frozen 19 Dec,
coin_list.json sha256 c0fa1524..., quant and trader GO); divergence v2, Trend and structure breaks checked on real
crypto 1h and 4h development prices (19 Dec, quant GO).

1. **Group calibration checks** per allowed chart and market (label frequency, must-pass dates, Unknown rate), on
   development data.
2. **Market cost model**: method and parameters fixed on development data; its must-pass cases.
3. **Funding history certification** (the E4 checks), so perp rows can be costed.
4. **Platform cost table** (section 5) from official pages, with regions; trader and commercial-analyst review.
5. **Claim cards updated, then frozen** with a hash and entered in the tries register: B per claim type (section 3),
   the minimum sample for "Not enough data", wording without eToro. The trial of B for every claim type on
   development data runs here, before the cards are hashed, to catch a broken definition. The sweep covers every card naming eToro or
   "after costs" (B1, B2, B5, C1, C2, D1, D2, D3, F1, F2, F3, M1), CARD_RULE, FUNNEL_LONG_ONLY, STATUSES (adding the
   amber status), and their translations in the 11 language files.
6. **Harness and controls** on development data: random-Yes Set (no more than 5% "pass"); E2 as the event-date check;
   the planted-edge control for B, one planted case per claim type (matched; fewer trades than the comparison; variable
   holding; M1 long's lag budget; returns in daily moves) over about 200 runs: the 90% interval must contain the true B in about 90% of runs
   and B-low must sit below it in about 95%. If any control fails, nothing is reported. A
   re-freeze forced by this step is allowed only before the confirmation window is read, and is logged in the tries
   register.
7. **First batch**: the 42 claims on the confirmation window (daily 1 Jan 2021 to 29 Oct 2024; crypto hourly 1 Jan
   2023 to 29 Oct 2024), looked at once, Holm at α 0.04. Every loader goes through research_guard.cut().
8. **Results review** (quant and trader) before anything is reported; then provided.CARDS stores each combination's
   edge result and each platform row's verdict, with the date. A member's green or amber is worked out in the app from
   their country.
9. **Later batch** (6 claims, α 0.01) once the first batch has reported.

Shares use the S&P 500 list fixed at Jan 2016, with its survivorship stated on the cards.

## 7. Known traps

- **Costs fitted after seeing results.** The market cost model, the platform table and each card's B definition are
  fixed before the confirmation window is read; later table changes are logged and re-run as arithmetic only.
- **Comparison not charged fairly.** Each side pays for its own trades (C4 and M1 in particular).
- **Funding moves with the signal.** Trend longs pay high funding in bull runs; shorts after breakdowns often earn it.
  Always the actual dates, never a period average.
- **Fixed-dollar fees.** A $2 fee each way on a $200 position is a 2% round trip: cards use $1,000, the ticket the
  member's own size.
- **Past overnight rates.** CFD overnight fees on 2021-24 trades use the benchmark rate on the actual dates plus the
  platform's margin, never today's rate; the card says so.
- **Leverage.** Costs per unit of position; holding costs scale with the position, not the margin.
- **Survivorship** (shares list fixed in 2016) and the partly-seen M1 window, as stated on the 19 Dec cards.

## 8. What Angus sees

The decision in section 9 now (after the compliance and security reviews); then nothing until the first batch's
reviewed results: each Set's status, the platforms it holds up on, and B-low, in plain
words.

## 9. Decision for Angus: whose platforms count

Which platforms a member can use depends on where their trading accounts are registered, more than on fees (UK
retail can't hold crypto CFDs; eToro US has no CFDs; Binance.com derivatives aren't open to US or UK residents;
Singapore bars retail crypto leverage; Thailand blocks some unlicensed exchanges).

- **Recommended (security and compliance reviewed, 21 Dec):** a private setting in Settings › Account, "Where your
  trading accounts are registered, used only to show platforms open to you". Pre-filled once from the country given
  at beta sign-up and saved only when the member confirms it (never copied silently). Each member sees only the
  platforms open in that country, with one neutral line: "Only platforms that accept members in Thailand are shown.
  Change this in Settings." Platforms not open there are hidden, not shown with a note (naming a cheaper venue they
  can't legally use invites false-residence sign-ups and counts as promotion in the UK, EU and Singapore). Not set:
  every platform is shown.
- **"Open to residents"** per platform row: the platform's own terms accept residents of that country, and it is not
  on that country's regulator warning or block list. Source link and date per row; re-checked every quarter; unknown
  means hidden. Crypto shorts and leverage checked separately (UK and Singapore bar retail crypto leverage).
- **Provided funnels** keep a Set if it held up on at least one platform in at least one country we serve; each
  member's own view shows amber where it doesn't hold up for them.
- **Member data (security review):** stored as a two-letter code from a fixed list in the member's own preferences
  (`settings.residence_country`), read only for the signed-in member, never in the public profile, member card,
  shared trades, social, funnels or logs; it only chooses which verdicts to show, never allows or blocks a trade; one
  line in the privacy notice; cleared when the account is deleted.
- **Simpler, less exact:** ignore residence and show every platform to everyone. Rejected by compliance: members
  would be pointed at platforms they can't legally use.

**Before a paid launch, for a lawyer** (compliance-advisor, not legal advice): whether a dated crypto cost verdict
naming platforms is a financial promotion in the UK (s21) or solicitation under MiCA in the EU; the Singapore (MAS)
and Thai SEC position; which test defines "open to residents"; the US if ever served; any future platform payments;
the privacy wording. Added to the lawyer brief.

## Tries register (re-freezes before the confirmation window)

- 24 Dec 2026, before the confirm run (quant review): B5 daily (pv:B5, 1D) added to SHIFT_EXEMPT. Its thresholds are
  the sign of the 6-month change (±0.0001), so moving them 20% either way leaves the same thresholds; no shifts exist,
  and without the exemption both B5 crypto cards could never pass, a failure the verdict rule did not state. The
  6-month window is not moved. Cards and code hashes change; answers unchanged. No outcome was read.
- 24 Dec 2026, results review of the confirm run (quant and trader reviews): both C4 4h "Cuts losses" verdicts
  withdrawn. C4 counts a missed trigger as a zero return; it fired on 132 of 1,630 (long) and 145 of 1,758 (short)
  opportunities, so its worst 5% is 0 by construction (p about 1e-15). On the trades it took, losses were worse
  (exploratory only). Design error found at results review; no replacement test is called confirmatory. Also recorded:
  run_c4 and the B2 4h path never compute the risk sub-period check that VERDICT_RULE requires (it passes by default);
  it changed nothing here. Result of the confirm run: no card holds on returns; after the withdrawal, none holds on
  losses. Software identical to the hashes run (pip freeze), reports_ref 0e092d7b.
