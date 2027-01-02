# Weekly review, 2 Jan 2027: proposals

The fourth weekly self-improvement review, covering Sat 26 Dec 2026 to Fri 1 Jan 2027 (Bangkok time, UTC+7). It was
written by the scheduled review task. **Everything here is a proposal for Angus and Drew to discuss.** Nothing in the
live app, its signals, its weights or George's rules was changed by this review. Sources: this repository (173
commits reachable from `main` with committer dates in the week, per the GitHub API), the `reports` branch (about 60
commits, all routine outputs) and the GitHub Actions logs (about 3,800 runs: 3,799 to 3,847 depending on how the
API's pages are read; 9 failures either way), all read-only. The protected hold-out (from 30 Oct 2024) was not read
or run. head-trader answered the trading questions first, before any draft; quant-reviewer and head-trader then
reviewed the draft, and their corrections are worked in and listed in section 5.

## The week in one paragraph

US equities fell on all four sessions of the last week of 2026 (Mon 28 to Thu 31 Dec; Fri 25 Dec was a holiday and
Thu 24 Dec a half day, so the week is measured from 24 Dec). The S&P 500 closed the year at 7,265.61 (−0.90% on
31 Dec, −1.08% for December, its fourth losing month in a row, +6.14% for 2026), about 2.2% below its 24 Dec close
(about 7,431); the Nasdaq Composite ended at 24,493.17 and the Dow at 49,520.78. The VIX rose to 17.7 (about 14.8 on
24 Dec), still below its long-run average. The Fed's minutes (30 Dec) showed most officials expect more rate rises
(one source). The US 10-year yield rose to 5.21% on 31 Dec, a bond session that closed early (5.06% on 30 Dec, about
5.03% on 24 Dec), by the Treasury's par curve as reported by two wraps; one calls it the highest year-end level since
1999. It should be checked against the Treasury's own page before it is quoted to members. Oil jumped on 31 Dec on
reports of possible US strikes on Iran and of mines near Hormuz: WTI February settled at $80.87 (+5.9%); Brent was
reported at $90.14–90.33, up 5.9% or 7.1% depending on the source; the February contract expired that day, so the
larger figure may compare two contract months. US (COMEX) copper rose about 10% to $6.03 ahead of a 15% US tariff on
refined copper from 1 Jan: a US-versus-world price gap, not a world demand signal. Gold ended near $3,584. The dollar
index was 107.5 and USD/JPY 162.99, above the levels where Japan bought yen in 2024 (about 160 and 162, from memory;
later interventions not checked). Bitcoin ended near $49,200 (sources range to $50,600; about −42% for 2026 and about
−15% for December); Ether was near $1,594 on 30 Dec (about +20% since 16 Dec: a rally in a falling year for crypto).
These figures come from public market wraps (sources at the end), not from our data, and differ slightly between
sources. The December jobs report is due Fri 8 Jan.

The app had a heavy development week (George's page and his ideas row, MarketNavi's own seven swing and long-term
funnels running unseen on the members' engine, one way to read and save in the web app, three waves of app testing
with 163 findings) and a healthy week in production: every timed job ran every day; Tests on `main` had 4 red runs
(about 1.5 hours), against 45 the week before; the market overview was never refused. **The one thing this review
must raise:** George's new-ideas job has been writing ideas to the production record since 30 Dec (the first from a
work branch), while the item agreed on 26 Dec (P4) keeps him paused until the write-once record and scorer exist, and
the ideas it writes **do not hold the prices needed to score them later** (section 2.1, P7 and P4).

## 1. Progress on earlier items (from `docs/review_tracker.md`)

Done and parked items are not repeated. One line each for the open ones.

| Item | This week |
| --- | --- |
| P4 Write-once record, scoring rules, restart calendar | **Part built, part overtaken.** george_ideas.py (30 Dec) writes each close's ideas once to a private file, with the close read, the time written, the code id and score version. It holds no reference price, plan, safety exit, take profit 1 or size, and there is no scorer (2.1). No AI model chooses the ideas, but the score's "reason" question reads Grok-scored headline sentiment and news, so P4's model record still applies. The restart calendar (no equity idea before Mon 4 Jan) was not followed. See P7 and the specified P4. |
| G6 No restart over the holidays | **Overtaken:** ideas written from the 29 Dec close on; they fall in the sealed trial segment proposed in P7. |
| F8 Video script fallback | **Did not recur:** 7 of 7 published videos were written by Grok; no template days. The number check asked again 4 times on 3 days (rounded Bitcoin and Ether figures, a "3" in the story) and each second script passed. |
| A5 Gemini Decision 2 for headlines | No change. |
| C1 Classic-app cleanup | No change; list at the end. |
| P1 George's scorecard | Ideas are recorded (see P4); outcomes are not. |
| P2.1b "George last ran" line | **Effectively done 31 Dec:** Admin watch has GEORGE IDEAS lines per market with the close read and the expected close ("ok, close of 2026-12-31 (expected 2026-12-31)"). Suggest status done. |
| P2.2 George's identical readings | **Overtaken:** the code that produced them was removed on 30 Dec; ideas now come from the provided funnels. Suggest closed. |
| P2.3b Video-screen warning | No change; no screen failure seen in this week's video logs. |
| G4 OVX, GVZ | No change. The futures recorder ran every day. |
| A1 Sentiment model check | No change. **New:** xAI's next model (called Grok 4.8, then Grok 5) is in a closed beta; no public API ID or price (section 3, A9). Grok sentiment now also feeds George's score. |
| A2–A4 gpt-6.3-astra, Gradium, HappyWan | No change. |
| F3 Bitcoin's missing 10 Dec close | No change. |
| F4 FOMC days in the storm window | Central-bank calendar check ran (28 Dec). Feeding the storm window still open. |
| F9 CoinGecko `/global` | **Quiet:** MARKET OVERVIEW ok with 17 readings on all 7 daily checks. |
| F10 Email check | Deferred by Angus; no change. |
| F13 Three small checks | Earnings dates: still 3 of 107 with none known all week (Admin names them). Nothing else new. |

## 2. Evidence

### 2.1 George's ideas

- **The ideas job writes to the production record since 30 Dec** (george-ideas.yml, started by the 5-minute worker;
  private bucket; the `/george/ideas` page is admin-only; not shown to members). On 30 Dec there were 3 runs on
  `main` and 9 push runs on the `george-ideas` work branch; 8 and 7 runs on `main` on 31 Dec and 1 Jan (retries; one
  write per close). **The first records were written by the work branch** (run 52701952253, 30 Dec 07:19 UTC): the
  workflow's `push: branches: [george-ideas]` trigger runs branch code with the production key against the
  production bucket, and the `main` runs then skipped those closes as complete. Records written so far:

  | Close | Market | Written by | Pool | Ideas | Shown on the admin page (score +20 or more) | Unknown stage answers |
  | --- | --- | --- | --- | --- | --- | --- |
  | 29 Dec | Equities | work branch | 495 | 9 | 9 | — |
  | 29 Dec | Crypto | work branch | 176 | 4 | 1 | — |
  | 30 Dec | Equities | `main` | 495 | 4 | 4 | 0 |
  | 30 Dec | Crypto | `main` | 174 | 5 | 1 | 1 |
  | 31 Dec | Equities | `main` | 495 | 4 | 3 | 0 |
  | 31 Dec | Crypto | `main` | 180 | 5 | 3 | 1 |
  | 1 Jan | Crypto | `main` (written 2 Jan 01:50 UTC) | 175 | 2 | 2 | — |

  (Days as Admin watch names them; a crypto day's record is stamped 00:00 UTC the next day. "—": not in the lines
  read.)
  Ideas come only from the two provided breakout funnels (Equity breakout, Crypto breakout), long only.
- **What each record holds:** the close it read and when it was written, the code id, score version, funnel, style,
  stages passed, the case and its score, written once. **What it does not hold:** the reference close and daily
  range, the plan the card shows (orders, safety exit, take profit 1, trail), the safety-exit rule version, the
  earliest time it could be acted on, size at a reference account, the sentiment and news models behind the score,
  or data health. Without these, "take profit 1 before the safety exit, in R after costs, no hindsight"
  (docs/design/trade.md §9 calls it "first target") cannot be scored for these ideas, now or later. Rebuilding the
  prices from today's store would be hindsight (stored rows were rewritten this week, H15), and the 29–31 Dec closes
  fall inside the protected hold-out period, so their outcomes must never be computed.
- **Outcomes:** none computed, and none should be. The agreed forward-window rule judges George only at 30 separate
  bets and 6 months.
- **Not found:** any record of Angus lifting P4's pause (both reviewers also looked), or of the reviews CLAUDE.md
  requires for George's trading rules (quant-reviewer and head-trader) on the breakout funnels plus the +20 score
  threshold before the job started on 30 Dec. If either exists, P7 shrinks accordingly.

### 2.2 Research results

- Nothing new on `reports`: no crash study, What-followed result, set study result or governance note this week.
- Angus, 1 Jan 13:10, on a possible new funnel signal: "We need to discuss this much more. The barrier for changes to
  our existing model must be very high." Nothing in signals, Groups, Sets or funnel rules changes meanwhile.
- **No signal is proposed for promotion, demotion or retirement,** and no change to George's rules or sizing: there
  is no new out-of-sample evidence, and one market week is noise.

### 2.3 Data health

- **Scheduled jobs (runs per UTC day, 26 Dec–1 Jan).** Every daily job ran every day.

  | Job | Expected | Ran |
  | --- | --- | --- |
  | 5-minute worker (alerts) | ~288 | 291–293 (2 cancelled in the week, superseded) |
  | Funnel (every quarter-hour close) | 96 | 94–99 (94 on 29 Dec) |
  | Derivatives (hourly) | 24 | 24, except 23 on 29 and 31 Dec |
  | Set studies (every 30 min) | 48 | 47–50 |
  | George's ideas | after each close, from 30 Dec | see 2.1 |
  | Daily video, social post, admin watch, price health, futures, crypto list, cf-drivers | daily | every day |
  | Equity list, SEC filings | weekdays and nights | every expected day |
  | Weekly video "Shore Leave" | Sun 27 Dec | made and posted (8 runs on `main` and 8 on work branches that day) |
  | Weekly central-bank calendar check | Mon 28 Dec | ran |

- **Failed runs:** 9. **Tests on `main` failed 4 times in a row on 27 Dec** (created 03:05–04:30 UTC; a test
  expecting Bitcoin before Ether in three places), green again with the run created at 04:39: red for about 1.5
  hours, 4 of 58 Tests runs on `main` this week. The others: a by-hand weekly-video run while it was being built
  (27 Dec), a by-hand price-health run (31 Dec, "KeyError: 'close'" on finer bars; no timed run affected), two
  data-probe runs on a work branch and one ideas run on its own branch. No timed production job failed.
- **Admin › System (admin_watch, daily, 26 Dec–1 Jan).**
  - Price health: 0 problems on 6 of 7 days; on 29 Dec SIE.DE (Xetra) was reported missing 24–25 Dec, days Xetra was
    shut. Fixed the same day (H11: each exchange's own calendar).
  - Freshness: all fresh every day.
  - **Commodity prices: STALE on 31 Dec and 1 Jan** for 12 contracts: no price for the 30 Dec session on the 31 Dec
    check; on 1 Jan Yahoo's row for 31 Dec came back blank (open, high, low and volume 0). A later run filled both.
    Morning passes added 1 Jan (H15, recurred within a day).
  - **Drivers: "ok, 31 assets, 3 problems" on 31 Dec:** the EIA oil, petrol and gas stocks timed out on three runs in
    a row (H14, a recurrence of R3); the daily check now asks again when the EIA is slow, and a drivers line with a
    part missing is no longer "ok".
  - Recorders: STALE on 28 Dec (calendar days counted over Christmas and the weekend); fixed the same day (H8).
  - Earnings dates: 3 of 107 with none known all week (as since 21 Dec).
  - Market overview, certification, saved equity prices (504 of 504), Tides, options, capital flows, derivatives,
    journal readings, open positions (3 working connections), daily video prices: ok every day.
  - FUNNEL STAGES reads 0 stage runs every day: expected (no saved member funnels since 13 Dec, H6).
- **Daily video.** 7 of 7 published, all scripted by Grok. The "one result for the conditions" went live on 29 Dec
  (every spoken word, screen and crew clip agrees). Weather by Bangkok edition: 27 Dec stormy, 28 Dec fair,
  29 Dec rough, **30 Dec "Clear skies · Calm seas"**, 31 Dec changeable · calm seas, 1 and 2 Jan changeable ·
  moderate seas. The freshness gate noted stored sentiment 3–4 hours old on two 28 Dec runs, when every Google News
  search was refused (H10, as designed). YouTube claimed the changeable-weather track (28 Dec); replaced with the
  app's own music the same day.
  - **Weather read against the market (head-trader's answer of 2 Jan):** not a fault. "Clear skies · Calm seas" means
    only that both the S&P and Bitcoin moves were small; it says nothing about direction, and rising yields are not
    in the sea at all (it reads the S&P and Bitcoin only, a known limit). The 30 Dec edition is made at 21:30 UTC on
    29 Dec (04:30 Bangkok), just after that day's US close: it reads the S&P through 29 Dec and Bitcoin through about
    21:30 UTC that day. The S&P's three falls from Monday to Wednesday came to only about 1.3% in total, so a calm
    equity reading fits. Two test cases to check from the saved numbers (observations, not rules): (1) rough (29 Dec
    edition) to calm (30 Dec edition) is possible only if the rough reading came from one large day's move, or part
    of a day's Bitcoin move, not from the five-day average; (2) the 31 Dec edition said calm seas while one source has
    Bitcoin up about 4% on 30 Dec (UTC); calm needs Bitcoin's day under about 2.9%, so check what Bitcoin had moved by
    21:30 UTC. (2) is the one reading this week that could be a real fault; not confirmed either way.
- **Fixes register:** H8, H11, H12, H13, H14, H15 added this week; H1 checked and closed 31 Dec. Still open and
  relevant: R7/W5, R8–R11, W12 (needs Angus), W20.
- **Breaking-news log:** stored in the database, not in public logs; not read here.

## 3. AI releases this week (26 Dec 2026–2 Jan 2027)

What the app uses now (`ai_providers.py`): Claude `claude-sonnet-5-6` (default; `claude-sonnet-5-5` is the way back)
and `claude-haiku-5-5` (news tagging); Grok `grok-4.3` (sentiment, briefings, video scripts; sentiment falls back to
`grok-4.5` if the name is rejected); ChatGPT `gpt-6-astra`; Gemini `gemini-pro-latest`; Kokoro voice (local, free).

| Release | Date | What it could mean here | How it would be tested before switching |
| --- | --- | --- | --- |
| **xAI's next model** (announced as Grok 4.8; Musk called it Grok 5 on 30 Dec) | closed beta ("SpaceX, Tesla and trusted partners"); sources disagree on whether anything opened on 31 Dec | `grok-4.3` runs all sentiment (which now feeds George's score) and every video script. A new generation raises the chance xAI retires or redirects older models at short notice (it did so in May). No API ID, no price, no retirement notice found. | A9: no switch until an API ID and a price are published; then A1's check doubles as the switch test. |
| Seedance 2.6 on fal (ByteDance; text, image and reference to video, up to 30 s) | announced 18 Dec | Not used; the daily video uses our own clips. | None; no price found. |
| Claude Opus 4.5 API retirement (tentative) | 22 Jan 2027 | Checked: not used anywhere in the app. | None. |
| Market data APIs | — | Nothing new found. The Databento probe for commodity futures was agreed on 1 Jan (backlog). | F14. |

No other model release or retirement dated in the window was found. Coverage gap: the sources are trackers and news
pages (cellcog, wccftech, rohitai, remio); xAI's, Anthropic's, OpenAI's and Google's own pages were not opened.

## 4. Proposals

Proof path, as agreed: (1) history before the hold-out, with tests written down first; (2) data never seen, which
from 1 Jan 2027 is the forward window; (3) a paper trial to a minimum number set in advance. A good week is never
enough. Angus's 24 Dec rule (no study whose outcome is known or that a few years of data cannot settle) and his
1 Jan barrier for changes to the model apply. This week's proposals are about the record George will be judged by,
one data recurrence and one model watch. **No signal, George rule or sizing change is proposed.** Both reviewers put
P7 and P4 at the top (head-trader: P7 first, as a free decision today; quant-reviewer: P4 first, as the thing that
decides real money).

### P7. George's ideas job: confirm it as a sealed, never-scored trial run, or pause it

- **What:** Angus decides one of two:
  - (a) **Confirm** the ideas job as a *trial run: plumbing only, never scored*, until the full record (P4) starts.
    **Both reviewers recommend (a):** running now finds partial runs, Unknown stage answers and retry faults before
    anything counts, at no cost.
  - (b) **Pause** it until P4's record exists, as agreed on 26 Dec.
  Either way:
  - the trial segment starts at the **29 Dec close** and includes the two records written by the work branch; every
    trial record is tagged "trial, never scored"; no outcome of it is ever computed or looked at (the 29–31 Dec
    closes are also inside the protected hold-out period), it is never back-filled with prices, and no rule
    (funnels, Sets, the +20 threshold, trade_case) is changed because of it;
  - **work-branch runs stop writing to the production bucket** (the `push: branches: [george-ideas]` trigger gets its
    own test bucket or no production key; architecture-reviewer reviews the change);
  - the breakout funnels plus the +20 threshold, as George's trading rules, get the quant-reviewer and head-trader
    review CLAUDE.md requires, if it has not happened;
  - trade.md §9 says "Scored ideas count from 1 Jan 2027"; that date cannot now be met honestly. The pilot clock
    starts at the **first counted idea**: the first close written with the full record after both reviewers have
    signed the scoring rules, benchmark, costs, agreed fall and pilot pass mark. This changes §9's start date. The
    26 Dec restart calendar (no equity idea before 4 Jan; crypto 1–3 Jan scored apart) is superseded by the same
    rule, and its "weekend financing" line is dropped (platform fees are not used to judge an idea, 21 Dec).
- **Why:** P4 (agreed 26 Dec) keeps George paused until the write-once record and scorer exist; the job has written
  ideas since 30 Dec, first from unreviewed branch code, and no record of the pause being lifted was found. The harm is
  small (admins only, not shown to members), but an agreed item was broken silently.
- **Proof first:** none needed; a decision. **Risk:** low if sealed. Without the seal, trial ideas could be looked at
  and used to adjust a rule or the score before counting starts, which the forward-window rule bars ("a daily result
  is not used to change a rule"). **Cost:** none. Each week of delay moves the pilot check back a week.

### P4 (open, now specified). The write-time record and the scoring rules

From head-trader's answer of 2 Jan, with quant-reviewer's corrections. The forward exception's "30 separate bets and
6 months" is research.md's "minimum number agreed in advance", which closes that part of the 26 Dec item.

- **What:**
  1. **Each idea's record holds, at write time, for every idea (not only those shown):**
     - who and what: idea id, asset, market, side, style, funnel, the Set and its version behind each stage, score,
       the six answers, trade_case version, the +20 threshold, code id (a `main` commit), whether shown and its rank,
       and the **sentiment and news-tagging model IDs and prompt versions** the score read (a Grok change starts a new
       segment, as agreed 26 Dec);
     - time: the close read, when the file was written, the earliest time it could be acted on, the next session's
       date, a holiday / half-day / weekend tag;
     - prices, fixed then: reference close and daily range (with its source), the full plan the card showed (every
       order, average and deepest order, safety exit, take profit 1 at 2R, the trail rule), the safety-exit rule
       version, how long unfilled orders stay open, an entry band, and for crypto a live quote with its time and
       source;
     - size at a fixed reference account: money at risk, quantity, distance to the safety exit in % and in daily
       ranges, and the agreed paper flag "crypto buys at half size while Bitcoin is below its 10-month average"
       (on now) with the size it gave;
     - context: sea state and Tide, next earnings date and dated events, data health (any stage Unknown, partial run,
       retry number, source of each price);
     - a hash of the record, anchored outside the bucket the service key can rewrite (an append-only table or the
       `reports` branch).
  2. **Scoring rules, written and reviewed by quant-reviewer and head-trader before the first counted idea:**
     - **what is tested:** whether the headline is the shown ideas (+20 or more) or all ideas; whether Equity
       breakout and Crypto breakout are one strategy or two (each strategy counts against the 12 entrants a year and
       8 at once); the funnels, Sets, threshold and trade_case frozen, any change a new version with its own record.
       The seven unseen MarketNavi funnels are registered as entrants before any of their results are read, or are
       never promoted on them;
     - **which file counts:** only the first complete record for a close, written by `main` code before the fill
       time; later `--again` or `-partN` files for the same close never count;
     - **repeats:** an asset listed on several closes in a row is one idea; it is new again only after the earlier
       idea's scoring has ended;
     - **one bet** ("trades opened in one sell-off count as one bet"): the two reviewers proposed different
       definitions, to be settled between them before the first counted idea. head-trader: ideas in one market entered
       within 5 trading days of the first idea of a cluster (7 calendar days for crypto) count as one bet, with a
       report of how often equity and crypto clusters start together. quant-reviewer: groups by market and entry
       week, merged across both markets when their outcomes settle in the same sell-off (S&P 500 5% or Bitcoin 15%
       below its 20-day high until a new 20-day high, thresholds fixed first). Both agree the bet count is only a
       minimum, never the error bars: the pilot pass mark is tested on the strategy's daily return at its reference
       size, with overlap-aware error bars (a block bootstrap with blocks at least the 28-day horizon). With about six
       months of data that is only four or five blocks, so the pilot check can catch a clear failure but cannot show
       an edge; the pass mark is written with that in mind. head-trader's position for the discussion: keep the
       rolling window as the main count and use the sell-off merge as a check that the count isn't overstated, since
       the merge is decided from how trades turned out (acceptable only with thresholds fixed first);
     - **fill:** equities at the first regular-session open after the record's write time (retries run through the
       day); crypto at the write-time quote; "missed" if the fill is past take profit 1, past the safety exit, or more
       than half a daily range past the reference close, in either direction; the missed rate reported, and a second
       line filling missed ideas at the open to show what the rule changes;
     - safety exit and take profit 1 keep their write-time prices; R from the actual fill;
     - a gap through the safety exit fills at the open; fixed slippage per market written first (larger for crypto at
       weekends); take profit 1 fills only if traded above, never at a better gap;
     - one bar touching both counts as the safety exit; ambiguous bars counted;
     - weekends and holidays: no equity bars, so the gap rule applies at the next open; crypto scored on every daily
       bar;
     - horizon for scoring only: 20 trading days (28 days crypto), then closed at that day's close;
     - **headline:** average R per bet after costs, with an interval, against a **benchmark**: the same market's index
       (S&P 500 or Bitcoin) over the same days at the idea's market-risk-matched size. The hit rate is descriptive
       only (break-even 33% before costs holds only for trades that reach one or the other);
     - **costs:** one fixed round-trip cost per market (spread plus slippage, no platform's fee table), written
       first; the cost at which the result goes to zero as an extra;
     - holiday, weekend and data-fault ideas are kept, tagged, reported apart and in the total;
     - the full plan (a third at 2R, the rest trailed) as a second line, never the headline.
  3. **Fixed test cases for the scorer** before it is built: a gap through the safety exit, one bar touching both, a
     missed fill, a weekend crypto idea, a holiday equity idea. The scorer is built after the rules, before the first
     outcomes need it.
- **Why:** 2.1: the ideas written so far cannot be scored. A record that looks like evidence but isn't (no fixed
  prices, copies counted as separate bets, several files per close) would decide when Autopilot or FFS moves from the
  demo to real money.
- **Proof first:** replay a made-up fixture, or a close before 30 Oct 2024 through research_guard.cut, into the new
  record on a work branch writing to a test bucket; compute no outcome; check every field automatically; a second
  write is refused; the hash checks; qa-tester checks the Admin view; architecture-reviewer reviews the live crypto
  quote at write time (a data path), the hash anchor and the new fields in the map.
- **Risk:** the half-range band, the 20/28-day horizon and the bet definition are judgement; what matters is that
  they are fixed before the first counted idea. **Cost:** development time only.

### F14. Yahoo blank rows and slow EIA: count recurrences, and write the Databento probe's pass mark first

- **What:** (a) H15 (Yahoo commodity rows missing or blank) recurred within a day of its first fix, and H14 (EIA
  stocks) is a recurrence of R3. Keep a recurrence count per fault in the register and in the daily line, so a fault
  that keeps returning is seen as a supplier problem, not fixed again each time. (b) Before the Databento probe
  (agreed 1 Jan) runs, write its pass mark down: compare both Databento and Yahoo with the exchange's published
  settlements (not Yahoo's last trade) over a fixed set of sessions, including the 24 and 31 Dec early closes and a
  roll date, with the same roll rule and a check of which contract month each stored series holds on expiry days
  (this week's Brent expiry shows why); count blank or zero fields and rows missing by the morning-pass deadline; set
  the largest allowed difference first. So the switch is not decided on a good week.
- **Why:** two recurrences in one week on commodity and driver data.
- **Proof first:** the count in the register; the probe's pass mark reviewed by architecture-reviewer and
  quant-reviewer before the probe runs. **Risk:** none. **Cost:** an hour; the probe's own cost as agreed.

### A9. xAI's next model: no switch until it has an API ID and a price; see a silent redirect

- **What:** do nothing until xAI publishes an API model ID and price. Then run A1's check (headline scores against
  human labels, margin set first) with `grok-4.3` and the new model side by side, and, for the video script, count
  number-check re-asks on the same 30 made-up days. A switch starts a new segment of George's record, since his score
  reads Grok sentiment. Meanwhile, make a silent redirect visible: sentiment falls back to `grok-4.5` when `grok-4.3`
  is *rejected* (sentiment.py), but a redirect is not a rejection, and the video script falls back to the template.
  Log the model each Grok answer says served it (as for Gemini since 19 Dec), and, since the API may repeat the
  requested name back, score a fixed set of about 20 made-up headlines daily and let the daily check flag a drift
  beyond a tolerance set from one week's baseline.
- **Why:** `grok-4.3` carries all sentiment and every video script; xAI redirected 8 models with about nine days'
  notice in May; a new generation is in beta.
- **Proof first:** A1's margin and the drift tolerance, set before the runs. **Risk:** low. **Cost:** about $1 for the
  check when it runs; a few cents a day for the fixed set.

### Classic-app cleanup

Unchanged since 26 Dec (Angus, 20 Dec: strip as each file is next touched). Still pointing at the retired Streamlit
app: `README.md` (setup says create `.streamlit/secrets.toml` and run `streamlit run app.py`; email and news sections
refer to Streamlit secrets), `HANDOVER.md`, `push_notify.py`, `run_alerts.py`, `data_fetchers.py`, `market_gauges.py`,
`sentiment.py`, `ai_providers.py`, `i18n.py`, `funnel_rows.py`, the `*_component.py` files and their tests, and
`docs/design/lattice_stage4_report.md`. Still unchecked: whether the old classic Render service exists and costs
money. README remains the one worth a fix of its own, since a new developer reads it first.

## 5. Reviewer corrections

Ranking. head-trader: P7, P4, F14, A9, classic-app cleanup. quant-reviewer: P4, P7, A9, F14, classic-app cleanup.
head-trader answered the trading questions before the draft (no change to signals, rules or sizing; the P4 conflict;
the record's fields and scoring rules; market-fact corrections; weather not a fault). Corrections to the draft, all
worked in above:

- **quant-reviewer:**
  - The first ideas records were written by work-branch code (29 Dec equity close, 30 Dec crypto close) with the
    production key; the trial segment starts at the 29 Dec close; branch runs must stop writing to production.
  - "Model: none (rule-based)" was wrong: the score reads Grok-scored sentiment and news; the model IDs go in the
    record and a Grok change starts a new segment (also in A9).
  - The calendar-week "one bet" rule did not match the agreed wording; the pilot test is on daily returns with
    overlap-aware error bars; the bet count is a minimum only.
  - Fill at the first open after the write time; only the first complete `main` record before the fill counts;
    repeats new only after the earlier idea's scoring ends; the missed rule symmetric with a second line.
  - Headline = average R per bet after costs against a market-risk-matched benchmark; hit rate descriptive; one cost
    per market fixed first; "weekend financing" dropped (21 Dec costs rule); shown vs all ideas, one strategy or two,
    and the seven unseen funnels registered as entrants.
  - The hash anchored outside the bucket; fixed test cases for the scorer.
  - The proof path no longer replays a stored close (inside the hold-out period) but a fixture or a pre-30 Oct 2024
    close.
  - "4 of 35" became 4 of 58; the 30 Dec run count split into `main` and branch; run and commit totals stated with how
    they were counted; "Unknown stage answers"; "Risk: low if sealed"; F14's claim about George's safety exits
    removed (his ideas are equities and crypto); A9 adds a fixed daily headline set; the yen line kept to the fact;
    the weather checks called test cases; the header no longer claims reviews before they happened; the missing
    review of George's trading rules named.
- **head-trader:**
  - Market paragraph: the early bond close was 31 Dec; the 10-year from the Treasury's par curve via two wraps;
    Brent's two figures and the contract expiry; USD/JPY (the risk is a yen jump, not a fall); Ether's date; Fed
    minutes from one source; Bitcoin's December fall.
  - 2.1 column names, and the record does hold the close read and the time written.
  - Weather timing (the edition reads the S&P through the day before) and a second check: the 31 Dec "calm seas"
    against Bitcoin's 30 Dec rise.
  - P7: recommends (a); risk not "none"; the restart calendar broken too.
  - P4: a rolling window for "one bet" instead of the calendar week; the break-even qualified.
  - F14: compare settlements with settlements and check the contract month on expiry days.
  - Section 6: "funnels", not "filters"; "late-December bounce"; the trial ideas never count; "reports of trouble in
    the Gulf"; "saved equity prices".
  - On the final version: accepts quant-reviewer's changes to P7 and P4; USD/JPY is above, not near, the 2024
    levels; the pilot check over six months can catch a clear failure but cannot show an edge. Stands behind this
    version.

## 6. What George learned this week

George started looking for ideas again, quietly, behind the scenes: after each day's close he runs two of the app's
own breakout funnels, one for equities and one for crypto, and writes down what passes, a handful a day. Nobody sees
these yet. These first ones are a trial run and will never count toward his record. His record starts only once each
idea is written down, at the moment he finds it, with the price he would have bought at, its safety exit and its take
profit, so it can be judged fairly with no hindsight. It will take at least six months to judge.

Markets ended 2026 on a soft note: US equities fell for the last four sessions, oil jumped on reports of trouble in
the Gulf, and Bitcoin ended the year well down despite a late-December bounce. A week like this says nothing about any
rule. Nothing here is a recommendation to buy or sell.

## Sources

- Week's market moves: [StockTitan, 31 Dec 2026](https://www.stocktitan.net/articles/stock-market-today-live-december-31-2026),
  [The Fed Up Report, 31 Dec 2026](https://daveweisberger.substack.com/p/the-fed-up-report-closing-recap-thursday-ebf),
  [Cestrian daily review, 31 Dec 2026](https://www.cestriancapitalresearch.com/cestrian-daily-market-review-thursday-31-december-2026/),
  [FinScans, 31 Dec 2026](https://finscans.com/news/2026/12/31/bitcoin-holds-50k-as-sp-500-slips-06-in-final-2026-trading);
  the 24 Dec S&P 500 close and 10-year yield from the 26 Dec review's sources
- AI releases: [cellcog on Grok 4.8 / Grok 5](https://cellcog.ai/blog/grok-4-8-release-date/),
  [wccftech on Grok 4.8](https://wccftech.com/elon-musk-spacex-grok-4-8-artificial-analysis-score-60/),
  [RohitAI December 2026](https://rohitai.com/blog/best-ai-models-2026-openai-anthropic-google-xai-deepseek),
  [remio on Seedance 2.6](https://www.remio.ai/articles/fal-adds-seedance-2-6-video-generation-api)
