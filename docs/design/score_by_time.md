# The score, by how long each signal lasts (2 Jan 2027: FOR ANGUS TO AGREE, nothing built)

Changes section F of whole_trade.md. Head-trader's design; Claude's first version (drop the "months" votes from a swing) was wrong: it mixed up how far
back a signal looks with how long its message lasts, and would have removed the trend. Shapes only our own score; every signal, Group, Set and funnel
in the app stays as it is for members.

1. Six questions, equal weight; score = average x 100; bands +50, +20, -19, -49 (agreed 29 Dec).
2. NEW: a signal whose message runs out before the trade ends is shown, not counted. Slower ones count. Swing reads daily charts, long-term weekly.
3. NEW: one idea, one vote (+1, 0, -1). Variants vote together: averages and trend 4 of 6; money flow formulas 2 of 3; WaveTrend and Sonar markers both;
   analysts one for and none against; coins' crowd readings one vote.
4. NEW: a question = its votes added / ideas asked. Reason divides by the ideas that speak, at least 2.
5. NEW: a Low-confidence signal counts half, and only if it was already in the score; other Low ones are shown. (Funding with very crowded longs: full,
   once its history has passed its checks.)
6. Stage: stretched -0.5 for a new breakout, 0 if held; a confirmed shape +/-0.5, never lifts Failing (agreed). NEW: Failing or Under way needs 3 of 4 ideas.
7. Dips: Trend, Stage, Reason only, a negative Stage is 0 (agreed). NEW: +0.5 when the "brief dip in an uptrend" Set says Yes.
8. NEW: helpers and warnings never change the number; they add a sentence.
9. Unknown counts 0; no score if over half the questions are unknown (agreed). NEW: a question is unknown if under half its ideas are known.
10. Shorts: every vote turns round, except insider buying (against a short) and heavy short interest (a squeeze warning, no vote) (agreed).

| Question | Swing (daily) | Long-term (weekly) | Shown only |
|---|---|---|---|
| Trend | averages and trend; NEW 12-month momentum, relative strength (shares; momentum also commodities, forex) | same | breakouts, ADX, coins' relative strength |
| Stage | MACD; momentum direction; WaveTrend with Sonar markers; market structure; shapes | same | price change, candles, divergence, structure breaks, levels |
| Money (not forex) | money flow; candle pressure; volume-backed candle | same | relative volume, open interest, ETF flows, stablecoins |
| Crowd (coins) | one half vote | not asked | liquidations, max pain; CHANGED: speculators |
| Reason | news; analysts (half); insiders; short interest; stocks; rate gap | same, without news | CHANGED: earnings drift; seasonal |
| Context (shares; coins but not Bitcoin) | its market's trend; Tide | same | market mood, One current, Sea state, Rocks ahead |

Weeks-long coin momentum joins Trend for swing longs once it is built. A question with no voters isn't asked.

## Worked example: real readings, about 11:15 on 2 Jan 2027 (Bangkok), buying. Read once, to show the sum; no outcome looked at.
| Question | Ether, swing | Ether, long-term | Apple, swing | Apple, long-term |
|---|---|---|---|---|
| Trend | averages down: -1 | averages down: -1 | averages split 0, 12 months up +1, beating the S&P 500 +1: +0.67 | all three up: +1 |
| Stage | four ideas neutral: 0 | momentum down, rest neutral: -0.25 | oscillators down, structure down: -0.5 | MACD down, structure up: 0 |
| Money | candle pressure down: -0.33 | flow down, pressure down: -0.67 | candle pressure down: -0.33 | flow down, pressure up: 0 |
| Crowd | neutral: 0 | not asked | no crowd question | no crowd question |
| Reason | news mixed: 0 | no voters: not asked | good news +1, room to target +0.5, over 2: +0.75 | room to target 0.5 over 2: +0.25 |
| Context | Bitcoin down -1, Tide slack 0: -0.5 | both neutral: 0 | S&P 500 down -1, Tide in +1: 0 | S&P 500 neutral, Tide in: +0.5 |
| **New score** | **-31 Weak case** | **-48 Weak case** | **+12 Split** | **+35 Fair case** |
| Today's score | -28 | -30 | -8 | +34 |

## Weakest points
Price is counted several times (Trend, Stage, Money and half of Context all read it). It is late in sharp rebounds. Half votes, dividing by 2 and the bands are
judgement, not tested. The score sorts candidates; it is not a chance of winning.
