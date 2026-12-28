# Index day trend: a day-trading rule for FFS, pretend money first

**Status: PARKED by Angus, 28 Dec 2026, 21:45: day trading comes last, after the swing and long-term funnels and George. Nothing is built.** He agreed at 21:12 that this is designed and shown to him before building.

## What it is for
1. Find out whether one published day-trading rule still works, going forward only (public retests already cover the past; we run no backtest).
2. Prove the parts FFS needs anyway: live prices, an order sender that never sends twice, limits, a kill switch, a full record.
The second is the reason to build it. The published rule made 19.6% a year from 2007 to April 2024, borrowing up to four times the money. An independent retest
(github.com/PazSheimy/spy-intraday-momentum-oos, a public result; it falls in our protected period, so it sets expectations only and never tunes anything) got 4.8% a year,
same borrowing, from May 2024 to March 2026: much weaker, though under two years is too short to say why.

## The rule (on SPY, the S&P 500 fund the paper tested; QQQ is recorded beside it, not traded)
- **Normal range:** for each half hour of the New York day, the average size, in percent, of the move from the open by that time over the last 14 sessions.
  Top = the higher of today's open and yesterday's close, plus that move. Bottom = the lower of the two, minus it.
- **Look** every half hour, 10:00 to 15:30 New York. Above both the top and the day's average traded price: buy. Below both the bottom and that average: short.
  (Needing the average too is ours: without it a trade can open and be closed at the same look.)
- **Get out** at a half-hour look when a long is below the higher of (top, the day's average traded price); shorts mirror it. An opposite signal closes and reverses.
  Always out before the close (15:55; half days: last look 12:30, out 12:55). This is the rule's own
  exit, not a day-trade label: Angus's own trades are never closed because the day ended (trade.md).
- **Safety exit** on the platform, sent with the order: half a normal day's high-to-low range away (our addition, untested). It should rarely be what closes a trade.
- **Ours, not the paper's:** the 15:55 exit (the paper uses the close), the safety exit, the loss limits and the news pause.
- **No new order** within 15 minutes of a major release (agreed rule, trade.md); an open trade keeps its exit rules.
- Dividend days: yesterday's close is adjusted. A missing or late price: no new trade, and an open one is closed.

## Size and limits (inside trade.md section 5)
| | |
|---|---|
| Position | 20% of capital at most (trade.md's cap), one at a time |
| Risk a trade | about 0.1 to 0.15% of capital at the safety exit (estimate); 0.5% is the ceiling |
| Stops for the day | 0.5% of capital lost |
| Stops for the week | 1% of capital lost |
| Borrowing | none |

No limit on the number of trades or losing trades: the paper averages 1.8 trades a day and wins 37% of them, so two losses in a row are
normal. trade.md's 2% a day and 4% a week would hardly ever be reached at this size, so this rule has tighter ones.

**The likely prize is small.** Without borrowing the paper made 9.7% a year (worst fall 12%). At a 20% position that is about 1.9% of capital a
year: $194 on $10,000, against $84 for the worker. The edge is about 0.02% a trade; that much extra cost erases it.
If the last two years are the better guide, scale that by a quarter (4.8 against 19.6): about 0.5% of capital a year, less than the worker costs on $10,000.

## How it runs
- **Two parts.** The rule only writes an order request. The order sender (trade.md section 7's executor, in its first form) alone claims it, checks the
  limits and sends. Only the Alpaca connection is specific to this trial; the rest serves every later FFS funnel and platform.
- **Where:** one small always-on Render worker with no public address. GitHub's timed jobs start 9 to 14 minutes late, and the web service must not hold keys.
  Automatic deploys off; deployed only while New York is closed.
- **Prices:** Alpaca's free plan, fetched at each look: the whole market's minutes up to 15 minutes ago, then one exchange's (IEX, a few percent of the
  volume) to now. Late means over two minutes old after one retry: no new trade, and an open one is closed. One loader, `alpaca_data.py`; minutes kept in the private bucket.
- **Orders:** Alpaca's pretend-money account (free, open to anyone). Its fills are flattering, so each trade is also scored at the price one minute after the signal,
  less a cent a share each way. **The worse of the two counts.**
- **Real money later** goes through Interactive Brokers (trade.md section 6).
- **Never twice:** one row per intended order, written before sending, its ID used as Alpaca's own order ID. After a timeout: look it up, never resend.
  A reversal opens only once the account is confirmed flat.
- **Closing:** cancel the safety exit, confirm, then close; the shares are reserved for the safety exit until it is cancelled.
- **On start:** take the lock, read Alpaca's positions and orders, compare with ours, then act. Missed looks are recorded, never replayed. An unexplained difference stops new orders.
- **If the worker stops:** the safety exit stays on the platform until cancelled. The database's own clock checks the heartbeat, the last price and the last look, and
  alerts Angus. A position still open after the close is a fault, closed at the next open.
- **Hours:** New York time; Alpaca's calendar checked daily against `macro_calendar.py`.
- **Kill switch** read before every order; Angus can flip it from his phone. Angus creates the pretend-money key and types it into Render himself; Claude never sees it.
- **Record:** requests and orders, fills, looks, worker state (four tables). A daily line in the existing Admin health check; no page of its own.
- The feed, worker and health check go into `ops/data_map.json` in the same commit; trade.md sections 7 and 10 change to name Alpaca's pretend-money account as the first test bed for the order sender.

## When it ends
- Counted from its first day; nothing earlier counts. At least six months (about 200 trades expected).
- **Stop early** if it is down 10% of the money it trades with (5% is ordinary bad luck), or the worker misses more than 5% of its half-hour looks in a month (then fix it and start again).
- **Real money** is considered only if it is still ahead after the harsher scoring, and only as a small pilot. Six months can't prove an edge.

## Cost and work
Alpaca: free. Render worker: about $7 a month. New: one data source (Alpaca), one worker, four tables. Order of work: worker and prices (a week of looks with no orders) →
forced-failure tests (timeout, duplicate, restart mid-trade, kill switch) → security review → pretend orders → six months.

## The day funnels we have
Crypto day: dropped. Shares day: replaced by this. Crypto flush: alert only. Changed when this goes live, not before.

## Decisions for Angus
1. Build it, knowing the likely money is small and the main gain is a tested FFS order system? 2. The Render worker's monthly cost. 3. Opening a free Alpaca pretend-money account.
