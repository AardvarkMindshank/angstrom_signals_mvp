# The backend: what runs when

Keep this up to date with every change to a scheduled job (backend audit, 2 Dec 2026). Times in Bangkok (UTC+7).

## The twice-daily pipeline (Morning Outlook and daily video)

| Step | Where | What |
| --- | --- | --- |
| 1 Gather, once | `freshness.gather` in `run_briefings.py` | Tides after the last US close; Market sentiment rewritten unless under 1 hour old |
| 2 Write | `run_briefings.make_general` | The Outlook from one set of facts; its sentiment scores saved with the episode |
| 3 Gate | `freshness.problems` | Sentiment under 2 h, Tides after the close, index funds' closes for the last session. Stale inputs: refresh and check again. Late closes: wait up to 60 min (the next 15-minute run). Still failing: published anyway, with an email to the owner |
| 4 Video | `briefing.yml` starts `daily-video.yml` right after the Asia & Europe edition | Reuses the Outlook's sentiment (under 2 h), checks the same gate and that its moods match the Outlook's |
| 5 Check | `daily_video.ready_to_post` | Email + app notice to the owner: watch it, Hold if wrong (Admin → Bulletins → Today's video) |
| 6 Post | `social_post.due` (asked by the 5-minute worker) | 08:00 Bangkok, unless held (`app_settings` "video_hold") |

Editions: Asia & Europe at 04:30, Americas at 17:30 (`briefing.EDITIONS`). The Americas edition has no video.

## The 5-minute worker (`alerts.yml` → `run_alerts.py`, started by Supabase)

In order: prices → Market and asset sentiment (12-hour clock, a few a pass) → alerts, digests, Prism scans, column
answers, Trade log sync and reviews, Journal reviews, the news wire (every 10 min, with breaking news right after it from its stories),
`news_wire.py`: market news from the outlets' feeds and Google News, grouped into stories in `news_stories`) → the slower collections
(`refresh_extras`: Tides every 6 h, earnings and logos, watchlist names, options, capital flows, liquidation levels,
market overview, evidence). The slow collections come last so they never delay an alert.

It also starts, when due: briefings (spoken Passage Plans and the Outlook editions), the daily video (backup to step 4),
breaking-news specials, the social posts, the funnel (hourly), crypto universe (08:17), price health (09:20 and
13:20), equity universe (05:41 Tue–Sat).

## Other schedules

GitHub's own timers skip many runs on this repository, so the 5-minute worker (`alerts.yml`, started by Supabase)
starts every timed job below when it is due and hasn't started recently (14 Dec 2026). The jobs' own `schedule:` lines
stay as a backup; every job is safe to run twice. George's timer is paused while the engine is rebuilt (by hand only).

| When | Workflow | What |
| --- | --- | --- |
| Every 15 min | `briefing.yml` | Spoken Passage Plans and Outlook editions that are due |
| :07 and :37 | `set-studies.yml` | Set history studies |
| 9-14 min after each quarter hour | `funnel.yml` | Funnel stages |
| Hourly, :01-:07 | `derivatives.yml` | Open interest, funding, liquidations (every coin the funnels check) |
| Daily 01:15 UTC | `crypto-universe.yml` | Crypto coin list |
| Daily 02:20 and 06:20 UTC | `price-health.yml` | Price history checks and repairs |
| Daily 23:17 UTC | `cf-drivers.yml` | Commodities and forex drivers (CFTC, FRED, oil stocks) |
| Sundays from 08:00 UTC, until posted | `weekly-video.yml` | Shore Leave: made, checked and posted |
| 18th of the month, 04:37 UTC | `insiders.yml` | Insider purchases (SEC) |
| Tue and Fri 13:07 UTC | `training-post.yml` | Next training video to the socials |
| Weekdays 22:41 UTC | `equity-universe.yml` | S&P 500 share list; also records each share's next report date as Yahoo shows it that day (`earnings_dates_seen`) |
| Weekdays 23:41 UTC | `futures-recorder.yml` | Recorders (phase 5): every active futures contract's daily close (`futures_contracts`) and the nearest contracts' open interest (`futures_open_interest`). Yahoo drops expired contracts, so a missed day is lost; admin_watch says STALE. Tick "probe" to print what Yahoo sends without writing |

Always on: the data service on Render (the app's screens) and Supabase (database and files).
