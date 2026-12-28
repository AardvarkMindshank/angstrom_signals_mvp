# Index day trend: a day-trading rule for FFS, pretend money first

**Status: DRAFT for Angus (28 Dec 2026). Nothing is built.** He agreed at 21:12 that this is designed and shown to him before building.

## What it is for
1. Find out whether one published day-trading rule still works, going forward only (public retests already cover the past; we run no backtest).
2. Prove the parts FFS needs anyway: live prices, an order sender that never sends twice, limits, a kill switch, a full record.
The second is the surer gain. The published rule made 19.6% a year to April 2024 borrowing up to four times the money, +23.3% from May 2024 to August 2025, then -8.1% to August 2026.

## The rule (as published, on QQQ; SPY is recorded beside it, not traded)
- **Normal range:** for each half hour of the New York day, the average size of the move from the open by that time over the last 14 sessions.
  Top = the higher of today's open and yesterday's close, plus that move. Bottom = the lower of the two, minus it.
- **Look** every half hour, 10:00 to 15:30 New York. Above the top: buy. Below the bottom: short.
- **Get out** at a half-hour look when a long is below the higher of (top, the day's average traded price); shorts mirror it. An opposite signal closes and reverses,
  within the three-a-day limit. Always out before the close (15:55; half days: five minutes before theirs).
- **Safety exit** on the platform, sent with the order: half a normal day's high-to-low range away (our addition, untested). It should rarely be what closes a trade.
- **No new order** within 15 minutes of a major release (agreed rule, trade.md); an open trade keeps its exit rules.
- Dividend days: yesterday's close is adjusted. A missing or late price: no new trade, and an open one is closed.

## Size and limits (inside trade.md section 5)
| | |
|---|---|
| Risk a trade | 0.5% of capital at the safety exit, but never more than 20% of capital in the position |
| Trades a day | 3 at most, one position at a time |
| Stops for the day | after two losing trades, or 1% lost |
| Stops for the week | 2% lost |
| Borrowing | none |

**The 20% cap is what binds:** QQQ's safety exit is usually well under 1% away, so a trade risks nearer 0.1% than 0.5%. Even if the old edge came back, that is roughly 2% a year
on the whole account. Raising the cap is a decision for after the trial, not before.

## How it runs
- **A small always-on worker** (Render background worker, no public address): the first form of the order sender already designed in trade.md section 7. GitHub's timed jobs start
  9 to 14 minutes late, so they can't do this.
- **Prices:** Alpaca's free plan, live minute prices from one exchange (IEX, about 2.5% of volume), streamed; once a day the previous session is checked against the full market's
  prices, which are free after 15 minutes. QQQ trades every minute there, but the day's average traded price is an approximation and is recorded beside the full one.
- **Orders:** Alpaca's pretend-money account, free worldwide, the same order interface as a real account. Its fills are flattering, so each trade is also scored at the price one minute
  after the signal, plus a cent a share each way. **The worse of the two counts.**
- **Real money later** goes through Interactive Brokers, already chosen in trade.md section 6. Changing the platform is one adapter; the rule, limits and record stay.
- **Never twice:** one row per intended order with a unique ID, written before sending; after a timeout, look it up, never resend.
- **If the worker stops:** the safety exit is on the platform, and a "close by the end of the day" order is placed at entry. A heartbeat every minute; silence for five minutes in market hours
  sends Angus an alert.
- **Kill switch** read before every order; Angus can flip it from his phone. Keys: Angus creates the Alpaca pretend-money key and types it into Render himself; Claude never sees it.
- **Record:** every look (signal or not), order, fill, price used and limit check, in its own tables. Shown on an Admin page of its own, never on George's page (no pretend money there).

## When it ends
- Counted from its first day; nothing earlier counts. At least six months and 30 trades (about 200 expected).
- **Stop early** if it is down 5% of the money it trades with, or the worker misses more than 5% of its half-hour looks in a month (then fix it and start again).
- **Real money** is considered only if it is still ahead after the harsher scoring, and only as a small pilot. Six months can't prove an edge.

## Cost and work
Alpaca: free. Render worker: about $7 a month. New: one data source (Alpaca), one worker, two tables, one Admin page. Order of work: worker and prices (a week of looks with no orders) →
pretend orders → Admin page → six months.

## The day funnels we have
Crypto day: dropped. Shares day: replaced by this. Crypto flush: alert only. Changed when this goes live, not before.

## Decisions for Angus
1. Build it, knowing the likely money is small and the main gain is a tested FFS order system? 2. The Render worker's monthly cost. 3. Opening a free Alpaca pretend-money account.
