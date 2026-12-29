# Current conditions and outlook: one result (approved by Angus 29 Dec 2026, 16:17 Bangkok)

His words: "Nobody is forecasting anything. We need to explain the current conditions. This is done as tides/currents and the sea state which is
based on volatility. Then we have an outlook which looks forward to the days ahead." And: no crew clip is dropped; each is used when it fits.

## The sea state (tides.sea_state)
- Per market, from daily closes only (no new data): S&P 500 (SPY) and Bitcoin (BTC-USD), the series tides.py already loads.
- size = the larger of: the last full day's move, today's move so far, and the root-mean-square of the last five full daily moves;
  divided by that market's own fixed long-run normal daily move (standard deviation of daily log moves before 30 Oct 2024: S&P from 1993, Bitcoin from 2018).
- Bands on size (same for both markets): calm under A, moderate under B, rough under C, stormy from C. A 0.8, B 1.4, C 2.5 if every mark below passes; else set once to the 60th/85th/97th percentiles of the shares size, for both markets; if that fails, the failure is reported and nothing is tuned (quant-reviewer, 29 Dec 2026).
- The sea is the rougher market's band. Never averaged. The result names each market's band and which one set the sea.
- Shares keep their last session while shut. News, rocks and the Tide never change it.
Must-pass, before 30 Oct 2024 only: shares stormy at some point in Oct 2008, Aug 2011, Aug 2015, Feb 2018, Mar 2020; stormy on under 2% and calm on over 60% of 2017's days;
Bitcoin stormy at some point in Mar 2020, May 2021, Nov 2022; shares stormy on half of the sessions of Oct 2008 and Mar 2020; each market stormy on 1-6% and calm on 45-75% of all its days. Reported, no pass mark: share of days in each band per market and combined, how often the band changes day to day.

## The crew's weather line
| Clip | When |
| sunny_1 (clear skies, calm seas) | both calm |
| sunny_2 (sun's out, sunshine over the markets, gentle following wind) | both calm, both markets up over the week by at least a quarter of a normal five-day move, and the Tide not going out |
| fair_1, fair_2 | sea moderate |
| changeable_1, changeable_2 | sea calm or moderate and the Tide's readings point to a change (tides `pending`); this wins over sunny and fair. Said: "the Tide may be changing" |
| rough_1 | sea rough |
| rough_2 (choppy, stiff wind against the tide) | sea rough, Tide in or out (not slack), and the market that set the sea moved over the last five days against the Tide by at least one normal five-day move (normal x sqrt 5) |
| stormy_1 | sea stormy; its second sentence ("Heavy weather across the markets") only when both markets are rough or stormy |
| stormy_2 (gales on the horizon, barometer falling fast) | OUTLOOK: nine-day expected swings (VIX9D) much larger than usual (at or above its 90th percentile before 30 Oct 2024) AND up at least 25% in five sessions, and the sea not already stormy; said to be about US shares |

## The outlook
Rocks (events with day and time), the Tide if pending, and expected swings: reading x sqrt(9/365), "up or down over the next nine days".
- Shares: Cboe VIX9D (Yahoo ^VIX9D, the same loader and store as VIX in tides.py).
- Bitcoin: at-the-money mark volatility from Deribit's options book (the request max_pain.py already makes), total variance interpolated between the
  expiries either side of day nine. Missing or old: that line is left out, never guessed.

## One result, one check
tides.snapshot saves the result; the video, Outlook, Snapshot, Tides and asset pages read it and choose no words of their own.
Before a video is saved its script and screen words are compared with the result; a second sea, or a clip that doesn't fit it, stops the video.
