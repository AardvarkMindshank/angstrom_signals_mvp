# Market crash study: first results (11 Dec 2026)

Code: `crash_study.py` (rules written down before the run). Run: GitHub Actions crash-study, 11 Dec 2026 10:08 Bangkok.
Full report: reports branch, `research/crash_study/2026-12-11_0308/report.md`. Data: `data/markets/` on the same branch.

Markets, not single assets: S&P 500 (total return), Nasdaq Composite, Bitcoin. Development window to 29 Oct 2024
(stocks from 1990, Bitcoin from 2015); evaluation window 30 Oct 2024 to 10 Dec 2026, looked at once.

## What we found

1. **The best days do come right after the worst days (stocks).** S&P 500, 1990-2024: 7 of the 10 best days fell
   within 10 trading days of one of the 10 worst (random dates: about 0.1). Nasdaq 5 of 10. Bitcoin weaker: 3 of 10
   (random 0.5). After a big down day the next 5 days' moves are about 1.7x their normal size, both ways.
2. **A big down day does not tell you which way next, on its own.** S&P 500: 156 big down days; returns 1, 5, 20 and
   60 days later were within noise of an ordinary day.
3. **The trend decides what a big down day means (same sign in every market, not yet statistically firm).**
   - Above the 200-day average: slightly better than normal 20 days later (S&P +0.9 points, interval -0.4 to +2.0).
   - In a storm or below the 200-day average: worse (S&P storm -3.9 points; Bitcoin below the 200-day -6.2;
     Bitcoin in the evaluation window -14.2, interval -26.5 to -3.8, the one firm result).
   - In the evaluation window, stock dips in an uptrend bounced: +2.2 points over 5 days (interval +0.9 to +3.9).
4. **Storm cash protects stocks in slow bear markets at almost no cost.** S&P 500, 2001-2024, against a fixed 15%
   cash: yearly growth 7.90% vs 7.79%, worst fall -40% vs -49%, worst 12 months -33% vs -41%.
5. **Adding gold in storms was better still.** Same period: 8.08% a year, worst fall -35%, worst 12 months -29%.
6. **Putting the cash back after a deep fall, once the panic eases, added growth.** S&P 500 2001-2024: 8.23% a year
   (fixed 7.79%), worst fall -40%. Nasdaq 1990-2024: 10.88% vs 10.28%, worst 12 months -49% vs -56%.
7. **The storm signal is late in fast crashes.** 2020: first storm day 3 March (peak 19 Feb, bottom 23 Mar). April
   2025: storm on 7 April, the day before the bottom, so storm cash sold near the low and lagged in the evaluation
   window (9.2% vs 10.1% a year). It helps in slow bears (2000-02, 2008, 2022), not in sudden ones.
8. **The volatility storm signal does not work for Bitcoin.** It never fired in the whole 2022 bear market (-77%),
   and only from 7 Feb 2026 in the current fall (peak 6 Oct 2025). Crypto bears can be quiet. Storm cash did not
   help Bitcoin in either window.
9. **"Buy the fall" alone (cash used at 10/20/30% falls) gave no crash protection** and only a little growth.

## What to encode in George (proposed)

- **Rough sea → smaller new positions and wider safety exits**, not selling: the next days' moves are ~1.7x bigger
  both ways. (Firm.)
- **Read a big down day through the trend:** in an uptrend, a candidate for the entry ladder; in a downtrend or
  storm, a warning: no buying it, expect more. (Consistent, not yet firm: keep testing.)
- **Stocks: storm cash with gold, in steps, within the member's bands,** as the default for Cautious and Balanced.
- **Redeploy after a deep fall once the panic eases,** in steps.
- **Never present storm cash as crash protection for sudden falls;** say plainly it is for long bear markets.
- **Crypto needs its own storm signal:** trend and drawdown, plus the positioning and flow readings we already have
  (funding, long/short, ETF and stablecoin flows). Next study.

## Next studies

1. Storm with gold plus redeploy together, and a fairer fast-crash rule (e.g. don't add cash after a fall is already
   15% deep).
2. A crypto storm signal from trend, drawdown, funding and flows; tested on 2018, 2022 and 2025-26.
3. Position sizing by sea state (the firm finding) on the Sets' own trades.
