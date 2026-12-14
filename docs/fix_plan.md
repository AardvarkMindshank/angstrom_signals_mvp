# Fix plan: the fundamentals (11 Dec 2026)

From four reviews by the senior multi-asset trader (signals and scores; funnels and George; market reading; asset
page and tools), after Angus: "none of your funnels return any candidates whatsoever ... You need to fix the
fundamentals because it's broken" and "have the trader review everything beyond George. George is designed to
automate what we already have."

Every item: design reviewed by trader-reviewer (and quant-reviewer for anything that claims an edge) before building;
mock-up first for anything visible; qa-tester (desktop and phone) before Angus is told it's done.

## 1. Wrong or misleading now (fix first)

1. **Funnels find nothing, by design.** The trend funnel's stages contradict each other (a daily dip deep enough to be
   oversold turns the 12-hour and 4-hour trends down), and George needs every stage true at one 4-hourly snapshot,
   including the latest 1-hour candle. Redesign: a daily setup scan per market after its close (trend, pullback, room
   to the next zone), ideas kept with dates until invalidated, a ranked watch-list (Setting up / Ready / Invalidated).
   Every stage stays a filter, the 1-hour entry included (Angus, 12 Dec 2026: a funnel is a series of gates). The fix
   is that the stages must agree with each other, and the 1-hour gate looks at the candles since George's last run,
   not only the latest one. No counter-trend playbook by default; forex
   "breadth" replaced (it depends on how pairs are quoted). funnel_templates.py:98-117, 222-245; george.py:39-43, 79-101.
2. **Scheduled jobs don't run.** GitHub skips most timed runs on this repo (George ran once today, alerts about twice).
   Move the timing to the app's own server (Render cron) triggering the jobs. (14 Dec 2026, Angus: done instead by the
   Supabase-started 5-minute job, alerts.yml, which now starts every timed job; scheduler.py removed.)
3. **Commodity prices jump at every futures roll** (Yahoo front-month, no adjustment): false moves in charts, Trend,
   alerts, the daily range, volume and the ladder. Back-adjust the series or use eToro's own prices. cf_markets.py:4.
4. **"Storm warning" fires on routine data** (about 11 of 16 December days; any Fed/CPI/jobs/PPI day and the day
   after) and forces the briefing to "rough". Rename to "Event risk", only before the event, Fed/CPI/jobs only; keep
   "storm" for measured stress; briefing weather from measured stress, not headline mood. macro_calendar.py:24-25,
   225-230; briefing.py:831-832; daily_video.py:144.
5. **The Tide reads two inputs backwards and ignores levels**: HYG/IEF (credit), SPY/TLT (2022 read as rotation into
   shares), falling yields always "supportive", 30-day changes only. Use the FRED high-yield spread, drop or replace
   SPY/TLT, add levels, then must-pass Oct 2008, Mar 2020, Mar 2023 before showing it. tides.py:55-60, 82, 85.
6. **Sea state** mixes Bitcoin volatility into stocks and calls the top 15% of each one's own history a "storm". Split
   stocks and crypto, fixed levels (VIX about 30, VIX above its 3-month future). tides.py:41, 330-347.
7. **Trade log R is wrong**: measured from the last stop, so winners closed by a trailing stop get no R. Store the
   first stop; allow stops past entry; label gap fills "stop (slipped)". tradelog.py:251, 259-260, 275.
8. **Misleading labels**: Stretch coloured green up / red down (reads as buy/sell; score_colours.py:72-92); Sonar
   marks named "Blood diamond… a sharp flush" and untested (lw_chart.py:283-294); breaking news calls a 3% day a
   "crash" (breaking_news.py:64); market mood shown as a market reading (call it "News tone"); no as-of time on cards.

## 2. Risk tools a trader expects

9. **Position sizing by risk**: account size and risk per trade (default 1%) in Settings; the ladder works out the
   amount from the stop distance and checks eToro's minimums. Ladder.jsx:18-22, 130-131.
10. **Stops that survive**: ladder stop 2-2.5 daily moves (now 1.0); warn where eToro would move a stop closer than
    10% out to 10% (real risk about 3x what the screen shows on Bitcoin). ladder_helper.py:23-25.
11. **Per-asset-class defaults**: the ladder's crypto study is shown for shares and forex too; warn about earnings,
    weekends and central-bank days inside a plan; start on Long (shorts are CFDs with overnight fees).
12. **Exits and rotation**: trail winners on a volatility multiple, take a third at 2R, sell the weakest holding first,
    never sell a winner just to fund a new idea (the XRP-for-ETH example), only swap when relative-strength rank drops
    with a buffer and the gain beats costs; caps on correlated positions (most coins move with Bitcoin).
13. **A market regime gate**: S&P 500 / Bitcoin above or below the 200-day, volatility stress; long setups off when
    risk-off. regime.py is per asset only.
14. **Price alerts**: price level, nearing a ladder order or stop, nearing a liquidation level.

## 3. Add what's proven or missing

15. **12-1-month momentum (volatility-adjusted) and relative-strength rank** (shares vs the S&P 500 and sector, coins
    vs Bitcoin): the best-documented effects; test once on unseen data.
16. **Commodities and forex market read**: strip cards, drivers for gold, oil and the dollar, ECB / BoE / BoJ and oil
    events on the calendar, breaking news scope.
17. **A pro's daily read**: breadth (share above 200-day, new highs/lows), high-yield spread, VIX term structure,
    2-year yield and curve, the dollar, a sector heatmap.
18. **Journal results by setup** (average R by trade type and regime).
19. **Retire the old 0-100 score** (scoring.py) from the product; keep it only to reproduce past research.
20. **Test before George shows it**: every setup George presents is tested for an edge on unseen data, after costs.

## Keep (reviewers found these sound)

Set engine; funnel runner's memory of where each asset sits; Trend / Stretch / Flow split; watchlist labelling per
asset class; custom columns; journal's plan checks; liquidation levels (labelled as estimates); futures crowding
(after the resting-funding fix); commodity and forex drivers (CFTC positioning, rate gaps, oil stocks); the eToro
demo findings (now to be enforced).
