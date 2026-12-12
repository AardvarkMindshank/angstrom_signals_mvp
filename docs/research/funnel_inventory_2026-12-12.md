# Every provided funnel, as built by funnel_templates.py (12 Dec 2026)

Stage: [timeframe] label — Set name; members (signal@timeframe); rule. Fast funnels: pool = top 100.

### trend | crypto | long | Trend crypto longs ▲ | pool None
1. [1D] Daily trend — EMA 20 above EMA 50 (daily)
   members {'emas': 'ma.pair@1D'} []
   rule emas.order {'eq': 'fast_above'}
2. [1D] Daily (trend + WaveTrend turn) — Daily uptrend, WaveTrend turned up
   members {'emas': 'ma.pair@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ALL(emas.order {'eq': 'fast_above'}; SEQ[wave.turned_up_from_oversold {'eq': True} THEN wave.direction {'eq': 'rising'} within 5])
3. [12h] 12-hour — EMA 20 above EMA 50 (12-hour)
   members {'emas': 'ma.pair@12h'} []
   rule emas.order {'eq': 'fast_above'}
4. [4h] Shortlist (4-hour) — EMA 20 above EMA 50 (4-hour)
   members {'emas': 'ma.pair@4h'} []
   rule emas.order {'eq': 'fast_above'}
5. [1h] Entry (1-hour) — Pullback entry (long, 1-hour)
   members {'emas': 'ma.pair@1h', 'ema20': 'ma.line@1h', 'candle': 'candle.shape@1h', 'volume': 'volume.relative@1h'} []
   rule ALL(emas.order {'eq': 'fast_above'}; ANY(ema20.retest_from_above {'eq': True}; ema20.crossed_up {'eq': True}); ANY(candle.close_vs_previous {'eq': 'higher'}; candle.colour {'eq': 'green'}); ANY(candle.close_vs_previous {'eq': 'higher'}; candle.body_vs_average {'gte': 1}); volume.value {'gte': 0.7})

### trend | crypto | short | Trend crypto shorts ▼ | pool None
1. [1D] Daily trend — EMA 20 below EMA 50 (daily)
   members {'emas': 'ma.pair@1D'} []
   rule emas.order {'eq': 'fast_below'}
2. [1D] Daily (trend + WaveTrend turn) — Daily downtrend, WaveTrend turned down
   members {'emas': 'ma.pair@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ALL(emas.order {'eq': 'fast_below'}; SEQ[wave.turned_down_from_overbought {'eq': True} THEN wave.direction {'eq': 'falling'} within 5])
3. [12h] 12-hour — EMA 20 below EMA 50 (12-hour)
   members {'emas': 'ma.pair@12h'} []
   rule emas.order {'eq': 'fast_below'}
4. [4h] Shortlist (4-hour) — EMA 20 below EMA 50 (4-hour)
   members {'emas': 'ma.pair@4h'} []
   rule emas.order {'eq': 'fast_below'}
5. [1h] Entry (1-hour) — Pullback entry (short, 1-hour)
   members {'emas': 'ma.pair@1h', 'ema20': 'ma.line@1h', 'candle': 'candle.shape@1h', 'volume': 'volume.relative@1h'} []
   rule ALL(emas.order {'eq': 'fast_below'}; ANY(ema20.retest_from_below {'eq': True}; ema20.crossed_down {'eq': True}); ANY(candle.close_vs_previous {'eq': 'lower'}; candle.colour {'eq': 'red'}); ANY(candle.close_vs_previous {'eq': 'lower'}; candle.body_vs_average {'gte': 1}); volume.value {'gte': 0.7})

### trend | equity | long | Trend equity longs ▲ | pool None
1. [1W] Weekly — EMA 20 above EMA 50 (weekly)
   members {'emas': 'ma.pair@1W'} []
   rule emas.order {'eq': 'fast_above'}
2. [1D] Daily (trend + WaveTrend turn) — Daily uptrend, WaveTrend turned up
   members {'emas': 'ma.pair@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ALL(emas.order {'eq': 'fast_above'}; SEQ[wave.turned_up_from_oversold {'eq': True} THEN wave.direction {'eq': 'rising'} within 5])
3. [4h] Shortlist (4-hour) — EMA 20 above EMA 50 (4-hour)
   members {'emas': 'ma.pair@4h'} []
   rule emas.order {'eq': 'fast_above'}
4. [1h] Entry (1-hour) — Pullback entry (long, 1-hour)
   members {'emas': 'ma.pair@1h', 'ema20': 'ma.line@1h', 'candle': 'candle.shape@1h', 'volume': 'volume.relative@1h'} []
   rule ALL(emas.order {'eq': 'fast_above'}; ANY(ema20.retest_from_above {'eq': True}; ema20.crossed_up {'eq': True}); ANY(candle.close_vs_previous {'eq': 'higher'}; candle.colour {'eq': 'green'}); ANY(candle.close_vs_previous {'eq': 'higher'}; candle.body_vs_average {'gte': 1}); volume.value {'gte': 0.7})

### trend | equity | short | Trend equity shorts ▼ | pool None
1. [1W] Weekly — EMA 20 below EMA 50 (weekly)
   members {'emas': 'ma.pair@1W'} []
   rule emas.order {'eq': 'fast_below'}
2. [1D] Daily (trend + WaveTrend turn) — Daily downtrend, WaveTrend turned down
   members {'emas': 'ma.pair@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ALL(emas.order {'eq': 'fast_below'}; SEQ[wave.turned_down_from_overbought {'eq': True} THEN wave.direction {'eq': 'falling'} within 5])
3. [4h] Shortlist (4-hour) — EMA 20 below EMA 50 (4-hour)
   members {'emas': 'ma.pair@4h'} []
   rule emas.order {'eq': 'fast_below'}
4. [1h] Entry (1-hour) — Pullback entry (short, 1-hour)
   members {'emas': 'ma.pair@1h', 'ema20': 'ma.line@1h', 'candle': 'candle.shape@1h', 'volume': 'volume.relative@1h'} []
   rule ALL(emas.order {'eq': 'fast_below'}; ANY(ema20.retest_from_below {'eq': True}; ema20.crossed_down {'eq': True}); ANY(candle.close_vs_previous {'eq': 'lower'}; candle.colour {'eq': 'red'}); ANY(candle.close_vs_previous {'eq': 'lower'}; candle.body_vs_average {'gte': 1}); volume.value {'gte': 0.7})

### trend | commodity | long | Trend commodity longs ▲ | pool None
1. [1D] Daily trend — EMA 20 above EMA 50 (daily)
   members {'emas': 'ma.pair@1D'} []
   rule emas.order {'eq': 'fast_above'}
2. [1D] Daily (trend + WaveTrend turn) — Daily uptrend, WaveTrend turned up
   members {'emas': 'ma.pair@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ALL(emas.order {'eq': 'fast_above'}; SEQ[wave.turned_up_from_oversold {'eq': True} THEN wave.direction {'eq': 'rising'} within 5])
3. [12h] 12-hour — EMA 20 above EMA 50 (12-hour)
   members {'emas': 'ma.pair@12h'} []
   rule emas.order {'eq': 'fast_above'}
4. [4h] Shortlist (4-hour) — EMA 20 above EMA 50 (4-hour)
   members {'emas': 'ma.pair@4h'} []
   rule emas.order {'eq': 'fast_above'}
5. [1h] Entry (1-hour) — Pullback entry (long, 1-hour)
   members {'emas': 'ma.pair@1h', 'ema20': 'ma.line@1h', 'candle': 'candle.shape@1h', 'volume': 'volume.relative@1h'} []
   rule ALL(emas.order {'eq': 'fast_above'}; ANY(ema20.retest_from_above {'eq': True}; ema20.crossed_up {'eq': True}); ANY(candle.close_vs_previous {'eq': 'higher'}; candle.colour {'eq': 'green'}); ANY(candle.close_vs_previous {'eq': 'higher'}; candle.body_vs_average {'gte': 1}); volume.value {'gte': 0.7})

### trend | commodity | short | Trend commodity shorts ▼ | pool None
1. [1D] Daily trend — EMA 20 below EMA 50 (daily)
   members {'emas': 'ma.pair@1D'} []
   rule emas.order {'eq': 'fast_below'}
2. [1D] Daily (trend + WaveTrend turn) — Daily downtrend, WaveTrend turned down
   members {'emas': 'ma.pair@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ALL(emas.order {'eq': 'fast_below'}; SEQ[wave.turned_down_from_overbought {'eq': True} THEN wave.direction {'eq': 'falling'} within 5])
3. [12h] 12-hour — EMA 20 below EMA 50 (12-hour)
   members {'emas': 'ma.pair@12h'} []
   rule emas.order {'eq': 'fast_below'}
4. [4h] Shortlist (4-hour) — EMA 20 below EMA 50 (4-hour)
   members {'emas': 'ma.pair@4h'} []
   rule emas.order {'eq': 'fast_below'}
5. [1h] Entry (1-hour) — Pullback entry (short, 1-hour)
   members {'emas': 'ma.pair@1h', 'ema20': 'ma.line@1h', 'candle': 'candle.shape@1h', 'volume': 'volume.relative@1h'} []
   rule ALL(emas.order {'eq': 'fast_below'}; ANY(ema20.retest_from_below {'eq': True}; ema20.crossed_down {'eq': True}); ANY(candle.close_vs_previous {'eq': 'lower'}; candle.colour {'eq': 'red'}); ANY(candle.close_vs_previous {'eq': 'lower'}; candle.body_vs_average {'gte': 1}); volume.value {'gte': 0.7})

### trend | forex | long | Trend forex longs ▲ | pool None
1. [1D] Daily trend — EMA 20 above EMA 50 (daily)
   members {'emas': 'ma.pair@1D'} []
   rule emas.order {'eq': 'fast_above'}
2. [1D] Daily (trend + WaveTrend turn) — Daily uptrend, WaveTrend turned up
   members {'emas': 'ma.pair@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ALL(emas.order {'eq': 'fast_above'}; SEQ[wave.turned_up_from_oversold {'eq': True} THEN wave.direction {'eq': 'rising'} within 5])
3. [12h] 12-hour — EMA 20 above EMA 50 (12-hour)
   members {'emas': 'ma.pair@12h'} []
   rule emas.order {'eq': 'fast_above'}
4. [4h] Shortlist (4-hour) — EMA 20 above EMA 50 (4-hour)
   members {'emas': 'ma.pair@4h'} []
   rule emas.order {'eq': 'fast_above'}
5. [1h] Entry (1-hour) — Pullback entry (long, 1-hour)
   members {'emas': 'ma.pair@1h', 'ema20': 'ma.line@1h', 'candle': 'candle.shape@1h', 'volume': 'volume.relative@1h'} []
   rule ALL(emas.order {'eq': 'fast_above'}; ANY(ema20.retest_from_above {'eq': True}; ema20.crossed_up {'eq': True}); ANY(candle.close_vs_previous {'eq': 'higher'}; candle.colour {'eq': 'green'}); ANY(candle.close_vs_previous {'eq': 'higher'}; candle.body_vs_average {'gte': 1}); volume.value {'gte': 0.7})

### trend | forex | short | Trend forex shorts ▼ | pool None
1. [1D] Daily trend — EMA 20 below EMA 50 (daily)
   members {'emas': 'ma.pair@1D'} []
   rule emas.order {'eq': 'fast_below'}
2. [1D] Daily (trend + WaveTrend turn) — Daily downtrend, WaveTrend turned down
   members {'emas': 'ma.pair@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ALL(emas.order {'eq': 'fast_below'}; SEQ[wave.turned_down_from_overbought {'eq': True} THEN wave.direction {'eq': 'falling'} within 5])
3. [12h] 12-hour — EMA 20 below EMA 50 (12-hour)
   members {'emas': 'ma.pair@12h'} []
   rule emas.order {'eq': 'fast_below'}
4. [4h] Shortlist (4-hour) — EMA 20 below EMA 50 (4-hour)
   members {'emas': 'ma.pair@4h'} []
   rule emas.order {'eq': 'fast_below'}
5. [1h] Entry (1-hour) — Pullback entry (short, 1-hour)
   members {'emas': 'ma.pair@1h', 'ema20': 'ma.line@1h', 'candle': 'candle.shape@1h', 'volume': 'volume.relative@1h'} []
   rule ALL(emas.order {'eq': 'fast_below'}; ANY(ema20.retest_from_below {'eq': True}; ema20.crossed_down {'eq': True}); ANY(candle.close_vs_previous {'eq': 'lower'}; candle.colour {'eq': 'red'}); ANY(candle.close_vs_previous {'eq': 'lower'}; candle.body_vs_average {'gte': 1}); volume.value {'gte': 0.7})

### dip | crypto | long | Dip entry crypto ▲ | pool None
1. [1D] Money in (daily) — Money flowing in (daily)
   members {'flow': 'flow.money@1D'} []
   rule flow.value {'gte': 0.01}
2. [1D] Higher timeframes agree — Higher timeframes agree (up)
   members {'mtf': 'mtf.alignment@1D'} []
   rule mtf.trend_counts.up {'gte': 2}
3. [4h] 4-hour dip — Momentum low (4-hour)
   members {'srsi': 'osc.stoch_rsi@4h', 'wave': 'osc.wavetrend@4h'} []
   rule ANY(srsi.pair {'eq': 'both_low'}; srsi.cross_up_from_low_ago {'lte': 2}; wave.zone {'eq': 'oversold'})
4. [1h] Entry (1-hour confluence) — Bottom confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_green_dot_ago {'lte': 2}; srsi.cross_up_from_low_ago {'lte': 2}; candle.colour {'eq': 'green'})

### dip | crypto | short | Rally entry crypto ▼ | pool None
1. [1D] Money out (daily) — Money flowing out (daily)
   members {'flow': 'flow.money@1D'} []
   rule flow.value {'lte': -0.01}
2. [1D] Higher timeframes agree — Higher timeframes agree (down)
   members {'mtf': 'mtf.alignment@1D'} []
   rule mtf.trend_counts.down {'gte': 2}
3. [4h] 4-hour rally — Momentum high (4-hour)
   members {'srsi': 'osc.stoch_rsi@4h', 'wave': 'osc.wavetrend@4h'} []
   rule ANY(srsi.pair {'eq': 'both_high'}; srsi.cross_down_from_high_ago {'lte': 2}; wave.zone {'eq': 'overbought'})
4. [1h] Entry (1-hour confluence) — Top confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_red_dot_ago {'lte': 2}; srsi.cross_down_from_high_ago {'lte': 2}; candle.colour {'eq': 'red'})

### dip | equity | long | Dip entry equity ▲ | pool None
1. [1D] Money in (daily) — Money flowing in (daily)
   members {'flow': 'flow.money@1D'} []
   rule flow.value {'gte': 0.01}
2. [1D] Higher timeframes agree — Higher timeframes agree (up)
   members {'mtf': 'mtf.alignment@1D'} []
   rule mtf.trend_counts.up {'gte': 2}
3. [4h] 4-hour dip — Momentum low (4-hour)
   members {'srsi': 'osc.stoch_rsi@4h', 'wave': 'osc.wavetrend@4h'} []
   rule ANY(srsi.pair {'eq': 'both_low'}; srsi.cross_up_from_low_ago {'lte': 2}; wave.zone {'eq': 'oversold'})
4. [1h] Entry (1-hour confluence) — Bottom confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_green_dot_ago {'lte': 2}; srsi.cross_up_from_low_ago {'lte': 2}; candle.colour {'eq': 'green'})

### dip | equity | short | Rally entry equity ▼ | pool None
1. [1D] Money out (daily) — Money flowing out (daily)
   members {'flow': 'flow.money@1D'} []
   rule flow.value {'lte': -0.01}
2. [1D] Higher timeframes agree — Higher timeframes agree (down)
   members {'mtf': 'mtf.alignment@1D'} []
   rule mtf.trend_counts.down {'gte': 2}
3. [4h] 4-hour rally — Momentum high (4-hour)
   members {'srsi': 'osc.stoch_rsi@4h', 'wave': 'osc.wavetrend@4h'} []
   rule ANY(srsi.pair {'eq': 'both_high'}; srsi.cross_down_from_high_ago {'lte': 2}; wave.zone {'eq': 'overbought'})
4. [1h] Entry (1-hour confluence) — Top confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_red_dot_ago {'lte': 2}; srsi.cross_down_from_high_ago {'lte': 2}; candle.colour {'eq': 'red'})

### dip | commodity | long | Dip entry commodity ▲ | pool None
1. [1D] Money in (daily) — Money flowing in (daily)
   members {'flow': 'flow.money@1D'} []
   rule flow.value {'gte': 0.01}
2. [1D] Higher timeframes agree — Higher timeframes agree (up)
   members {'mtf': 'mtf.alignment@1D'} []
   rule mtf.trend_counts.up {'gte': 2}
3. [4h] 4-hour dip — Momentum low (4-hour)
   members {'srsi': 'osc.stoch_rsi@4h', 'wave': 'osc.wavetrend@4h'} []
   rule ANY(srsi.pair {'eq': 'both_low'}; srsi.cross_up_from_low_ago {'lte': 2}; wave.zone {'eq': 'oversold'})
4. [1h] Entry (1-hour confluence) — Bottom confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_green_dot_ago {'lte': 2}; srsi.cross_up_from_low_ago {'lte': 2}; candle.colour {'eq': 'green'})

### dip | commodity | short | Rally entry commodity ▼ | pool None
1. [1D] Money out (daily) — Money flowing out (daily)
   members {'flow': 'flow.money@1D'} []
   rule flow.value {'lte': -0.01}
2. [1D] Higher timeframes agree — Higher timeframes agree (down)
   members {'mtf': 'mtf.alignment@1D'} []
   rule mtf.trend_counts.down {'gte': 2}
3. [4h] 4-hour rally — Momentum high (4-hour)
   members {'srsi': 'osc.stoch_rsi@4h', 'wave': 'osc.wavetrend@4h'} []
   rule ANY(srsi.pair {'eq': 'both_high'}; srsi.cross_down_from_high_ago {'lte': 2}; wave.zone {'eq': 'overbought'})
4. [1h] Entry (1-hour confluence) — Top confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_red_dot_ago {'lte': 2}; srsi.cross_down_from_high_ago {'lte': 2}; candle.colour {'eq': 'red'})

### dip | forex | long | Dip entry forex ▲ | pool None
1. [1D] Money in (daily) — Money flowing in (daily)
   members {'flow': 'flow.money@1D'} []
   rule flow.value {'gte': 0.01}
2. [1D] Higher timeframes agree — Higher timeframes agree (up)
   members {'mtf': 'mtf.alignment@1D'} []
   rule mtf.trend_counts.up {'gte': 2}
3. [4h] 4-hour dip — Momentum low (4-hour)
   members {'srsi': 'osc.stoch_rsi@4h', 'wave': 'osc.wavetrend@4h'} []
   rule ANY(srsi.pair {'eq': 'both_low'}; srsi.cross_up_from_low_ago {'lte': 2}; wave.zone {'eq': 'oversold'})
4. [1h] Entry (1-hour confluence) — Bottom confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_green_dot_ago {'lte': 2}; srsi.cross_up_from_low_ago {'lte': 2}; candle.colour {'eq': 'green'})

### dip | forex | short | Rally entry forex ▼ | pool None
1. [1D] Money out (daily) — Money flowing out (daily)
   members {'flow': 'flow.money@1D'} []
   rule flow.value {'lte': -0.01}
2. [1D] Higher timeframes agree — Higher timeframes agree (down)
   members {'mtf': 'mtf.alignment@1D'} []
   rule mtf.trend_counts.down {'gte': 2}
3. [4h] 4-hour rally — Momentum high (4-hour)
   members {'srsi': 'osc.stoch_rsi@4h', 'wave': 'osc.wavetrend@4h'} []
   rule ANY(srsi.pair {'eq': 'both_high'}; srsi.cross_down_from_high_ago {'lte': 2}; wave.zone {'eq': 'overbought'})
4. [1h] Entry (1-hour confluence) — Top confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_red_dot_ago {'lte': 2}; srsi.cross_down_from_high_ago {'lte': 2}; candle.colour {'eq': 'red'})

### top | crypto | long | Bottom warning crypto ▲ | pool None
1. [1D] Daily momentum low — Momentum low (daily)
   members {'srsi': 'osc.stoch_rsi@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ANY(srsi.pair {'eq': 'both_low'}; srsi.cross_up_from_low_ago {'lte': 2}; wave.zone {'eq': 'oversold'})
2. [4h] Divergence or W shape — Bullish divergence or double bottom
   members {'div': 'divergence.mtf@1D', 'shape': 'shape.classic@4h'} []
   rule ANY(div.bullish_count {'gte': 1}; shape.double_bottom_ago {'lte': 10})
3. [1h] Bottom confluence (1-hour) — Bottom confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_green_dot_ago {'lte': 2}; srsi.cross_up_from_low_ago {'lte': 2}; candle.colour {'eq': 'green'})

### top | crypto | short | Top warning crypto ▼ | pool None
1. [1D] Daily momentum high — Momentum high (daily)
   members {'srsi': 'osc.stoch_rsi@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ANY(srsi.pair {'eq': 'both_high'}; srsi.cross_down_from_high_ago {'lte': 2}; wave.zone {'eq': 'overbought'})
2. [4h] Divergence or M shape — Bearish divergence or double top
   members {'div': 'divergence.mtf@1D', 'shape': 'shape.classic@4h'} []
   rule ANY(div.bearish_count {'gte': 1}; shape.double_top_ago {'lte': 10})
3. [1h] Top confluence (1-hour) — Top confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_red_dot_ago {'lte': 2}; srsi.cross_down_from_high_ago {'lte': 2}; candle.colour {'eq': 'red'})

### top | equity | long | Bottom warning equity ▲ | pool None
1. [1D] Daily momentum low — Momentum low (daily)
   members {'srsi': 'osc.stoch_rsi@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ANY(srsi.pair {'eq': 'both_low'}; srsi.cross_up_from_low_ago {'lte': 2}; wave.zone {'eq': 'oversold'})
2. [4h] Divergence or W shape — Bullish divergence or double bottom
   members {'div': 'divergence.mtf@1D', 'shape': 'shape.classic@4h'} []
   rule ANY(div.bullish_count {'gte': 1}; shape.double_bottom_ago {'lte': 10})
3. [1h] Bottom confluence (1-hour) — Bottom confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_green_dot_ago {'lte': 2}; srsi.cross_up_from_low_ago {'lte': 2}; candle.colour {'eq': 'green'})

### top | equity | short | Top warning equity ▼ | pool None
1. [1D] Daily momentum high — Momentum high (daily)
   members {'srsi': 'osc.stoch_rsi@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ANY(srsi.pair {'eq': 'both_high'}; srsi.cross_down_from_high_ago {'lte': 2}; wave.zone {'eq': 'overbought'})
2. [4h] Divergence or M shape — Bearish divergence or double top
   members {'div': 'divergence.mtf@1D', 'shape': 'shape.classic@4h'} []
   rule ANY(div.bearish_count {'gte': 1}; shape.double_top_ago {'lte': 10})
3. [1h] Top confluence (1-hour) — Top confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_red_dot_ago {'lte': 2}; srsi.cross_down_from_high_ago {'lte': 2}; candle.colour {'eq': 'red'})

### top | commodity | long | Bottom warning commodity ▲ | pool None
1. [1D] Daily momentum low — Momentum low (daily)
   members {'srsi': 'osc.stoch_rsi@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ANY(srsi.pair {'eq': 'both_low'}; srsi.cross_up_from_low_ago {'lte': 2}; wave.zone {'eq': 'oversold'})
2. [4h] Divergence or W shape — Bullish divergence or double bottom
   members {'div': 'divergence.mtf@1D', 'shape': 'shape.classic@4h'} []
   rule ANY(div.bullish_count {'gte': 1}; shape.double_bottom_ago {'lte': 10})
3. [1h] Bottom confluence (1-hour) — Bottom confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_green_dot_ago {'lte': 2}; srsi.cross_up_from_low_ago {'lte': 2}; candle.colour {'eq': 'green'})

### top | commodity | short | Top warning commodity ▼ | pool None
1. [1D] Daily momentum high — Momentum high (daily)
   members {'srsi': 'osc.stoch_rsi@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ANY(srsi.pair {'eq': 'both_high'}; srsi.cross_down_from_high_ago {'lte': 2}; wave.zone {'eq': 'overbought'})
2. [4h] Divergence or M shape — Bearish divergence or double top
   members {'div': 'divergence.mtf@1D', 'shape': 'shape.classic@4h'} []
   rule ANY(div.bearish_count {'gte': 1}; shape.double_top_ago {'lte': 10})
3. [1h] Top confluence (1-hour) — Top confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_red_dot_ago {'lte': 2}; srsi.cross_down_from_high_ago {'lte': 2}; candle.colour {'eq': 'red'})

### top | forex | long | Bottom warning forex ▲ | pool None
1. [1D] Daily momentum low — Momentum low (daily)
   members {'srsi': 'osc.stoch_rsi@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ANY(srsi.pair {'eq': 'both_low'}; srsi.cross_up_from_low_ago {'lte': 2}; wave.zone {'eq': 'oversold'})
2. [4h] Divergence or W shape — Bullish divergence or double bottom
   members {'div': 'divergence.mtf@1D', 'shape': 'shape.classic@4h'} []
   rule ANY(div.bullish_count {'gte': 1}; shape.double_bottom_ago {'lte': 10})
3. [1h] Bottom confluence (1-hour) — Bottom confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_green_dot_ago {'lte': 2}; srsi.cross_up_from_low_ago {'lte': 2}; candle.colour {'eq': 'green'})

### top | forex | short | Top warning forex ▼ | pool None
1. [1D] Daily momentum high — Momentum high (daily)
   members {'srsi': 'osc.stoch_rsi@1D', 'wave': 'osc.wavetrend@1D'} []
   rule ANY(srsi.pair {'eq': 'both_high'}; srsi.cross_down_from_high_ago {'lte': 2}; wave.zone {'eq': 'overbought'})
2. [4h] Divergence or M shape — Bearish divergence or double top
   members {'div': 'divergence.mtf@1D', 'shape': 'shape.classic@4h'} []
   rule ANY(div.bearish_count {'gte': 1}; shape.double_top_ago {'lte': 10})
3. [1h] Top confluence (1-hour) — Top confluence (1-hour)
   members {'marks': 'sonar.markers@1h', 'srsi': 'osc.stoch_rsi@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(marks.big_red_dot_ago {'lte': 2}; srsi.cross_down_from_high_ago {'lte': 2}; candle.colour {'eq': 'red'})

### breakout | crypto | long | Breakout crypto ▲ | pool {'top': 100}
1. [4h] 4-hour breakout — 4-hour breakout on heavy volume
   members {'vol': 'volume.relative@4h'} ['recent']
   rule ALL(group recent.recent {'eq': 'met'}; vol.value {'gte': 1.3})
2. [1h] 1-hour follow-through — 1-hour follow-through above the VWAP
   members {'vwap': 'level.avwap@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(vwap.position {'eq': 'above'}; candle.close_vs_previous {'eq': 'higher'})
3. [15m] 15-minute retest — 15-minute retest holds
   members {'vwap': 'level.avwap@15m', 'candle': 'candle.shape@15m'} []
   rule ALL(ANY(vwap.retest_from_above {'eq': True}; vwap.crossed_up {'eq': True}); candle.colour {'eq': 'green'})

### breakout | crypto | short | Breakdown crypto ▼ | pool {'top': 100}
1. [4h] 4-hour breakdown — 4-hour breakdown on heavy volume
   members {'vol': 'volume.relative@4h'} ['recent']
   rule ALL(group recent.recent {'eq': 'met'}; vol.value {'gte': 1.3})
2. [1h] 1-hour follow-through — 1-hour follow-through below the VWAP
   members {'vwap': 'level.avwap@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(vwap.position {'eq': 'below'}; candle.close_vs_previous {'eq': 'lower'})
3. [15m] 15-minute retest — 15-minute retest fails
   members {'vwap': 'level.avwap@15m', 'candle': 'candle.shape@15m'} []
   rule ALL(ANY(vwap.retest_from_below {'eq': True}; vwap.crossed_down {'eq': True}); candle.colour {'eq': 'red'})

### breakout | equity | long | Breakout equity ▲ | pool {'top': 100}
1. [4h] 4-hour breakout — 4-hour breakout on heavy volume
   members {'vol': 'volume.relative@4h'} ['recent']
   rule ALL(group recent.recent {'eq': 'met'}; vol.value {'gte': 1.3})
2. [1h] 1-hour follow-through — 1-hour follow-through above the VWAP
   members {'vwap': 'level.avwap@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(vwap.position {'eq': 'above'}; candle.close_vs_previous {'eq': 'higher'})
3. [15m] 15-minute retest — 15-minute retest holds
   members {'vwap': 'level.avwap@15m', 'candle': 'candle.shape@15m'} []
   rule ALL(ANY(vwap.retest_from_above {'eq': True}; vwap.crossed_up {'eq': True}); candle.colour {'eq': 'green'})

### breakout | equity | short | Breakdown equity ▼ | pool {'top': 100}
1. [4h] 4-hour breakdown — 4-hour breakdown on heavy volume
   members {'vol': 'volume.relative@4h'} ['recent']
   rule ALL(group recent.recent {'eq': 'met'}; vol.value {'gte': 1.3})
2. [1h] 1-hour follow-through — 1-hour follow-through below the VWAP
   members {'vwap': 'level.avwap@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(vwap.position {'eq': 'below'}; candle.close_vs_previous {'eq': 'lower'})
3. [15m] 15-minute retest — 15-minute retest fails
   members {'vwap': 'level.avwap@15m', 'candle': 'candle.shape@15m'} []
   rule ALL(ANY(vwap.retest_from_below {'eq': True}; vwap.crossed_down {'eq': True}); candle.colour {'eq': 'red'})

### breakout | commodity | long | Breakout commodity ▲ | pool {'top': 100}
1. [4h] 4-hour breakout — 4-hour breakout on heavy volume
   members {'vol': 'volume.relative@4h'} ['recent']
   rule ALL(group recent.recent {'eq': 'met'}; vol.value {'gte': 1.3})
2. [1h] 1-hour follow-through — 1-hour follow-through above the VWAP
   members {'vwap': 'level.avwap@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(vwap.position {'eq': 'above'}; candle.close_vs_previous {'eq': 'higher'})
3. [15m] 15-minute retest — 15-minute retest holds
   members {'vwap': 'level.avwap@15m', 'candle': 'candle.shape@15m'} []
   rule ALL(ANY(vwap.retest_from_above {'eq': True}; vwap.crossed_up {'eq': True}); candle.colour {'eq': 'green'})

### breakout | commodity | short | Breakdown commodity ▼ | pool {'top': 100}
1. [4h] 4-hour breakdown — 4-hour breakdown on heavy volume
   members {'vol': 'volume.relative@4h'} ['recent']
   rule ALL(group recent.recent {'eq': 'met'}; vol.value {'gte': 1.3})
2. [1h] 1-hour follow-through — 1-hour follow-through below the VWAP
   members {'vwap': 'level.avwap@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(vwap.position {'eq': 'below'}; candle.close_vs_previous {'eq': 'lower'})
3. [15m] 15-minute retest — 15-minute retest fails
   members {'vwap': 'level.avwap@15m', 'candle': 'candle.shape@15m'} []
   rule ALL(ANY(vwap.retest_from_below {'eq': True}; vwap.crossed_down {'eq': True}); candle.colour {'eq': 'red'})

### breakout | forex | long | Breakout forex ▲ | pool {'top': 100}
1. [4h] 4-hour breakout — 4-hour breakout on heavy volume
   members {'vol': 'volume.relative@4h'} ['recent']
   rule ALL(group recent.recent {'eq': 'met'}; vol.value {'gte': 1.3})
2. [1h] 1-hour follow-through — 1-hour follow-through above the VWAP
   members {'vwap': 'level.avwap@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(vwap.position {'eq': 'above'}; candle.close_vs_previous {'eq': 'higher'})
3. [15m] 15-minute retest — 15-minute retest holds
   members {'vwap': 'level.avwap@15m', 'candle': 'candle.shape@15m'} []
   rule ALL(ANY(vwap.retest_from_above {'eq': True}; vwap.crossed_up {'eq': True}); candle.colour {'eq': 'green'})

### breakout | forex | short | Breakdown forex ▼ | pool {'top': 100}
1. [4h] 4-hour breakdown — 4-hour breakdown on heavy volume
   members {'vol': 'volume.relative@4h'} ['recent']
   rule ALL(group recent.recent {'eq': 'met'}; vol.value {'gte': 1.3})
2. [1h] 1-hour follow-through — 1-hour follow-through below the VWAP
   members {'vwap': 'level.avwap@1h', 'candle': 'candle.shape@1h'} []
   rule ALL(vwap.position {'eq': 'below'}; candle.close_vs_previous {'eq': 'lower'})
3. [15m] 15-minute retest — 15-minute retest fails
   members {'vwap': 'level.avwap@15m', 'candle': 'candle.shape@15m'} []
   rule ALL(ANY(vwap.retest_from_below {'eq': True}; vwap.crossed_down {'eq': True}); candle.colour {'eq': 'red'})

### capitulation | crypto | long | Capitulation bounce crypto ▲ | pool {'top': 100}
1. [4h] 4-hour capitulation — 4-hour capitulation
   members {'bb': 'bollinger.position@4h', 'move': 'move.seven_day@4h', 'vol': 'volume.relative@4h'} []
   rule ALL(bb.position {'lte': 0.05}; move.move_in_expected_units {'lte': -2}; vol.value {'gte': 1.5})
2. [1h] 1-hour turn — 1-hour turn up
   members {'marks': 'sonar.markers@1h', 'press': 'osc.dot_pressure@1h'} ['recent']
   rule ANY(marks.big_green_dot_ago {'lte': 2}; press.building {'eq': 'green'}; group recent.recent {'eq': 'met'})
3. [15m] 15-minute VWAP reclaim — 15-minute VWAP reclaim
   members {'vwap': 'level.avwap@15m'} []
   rule ANY(vwap.crossed_up {'eq': True}; vwap.retest_from_above {'eq': True})

### capitulation | crypto | short | Blow-off top crypto ▼ | pool {'top': 100}
1. [4h] 4-hour blow-off — 4-hour blow-off
   members {'bb': 'bollinger.position@4h', 'move': 'move.seven_day@4h', 'vol': 'volume.relative@4h'} []
   rule ALL(bb.position {'gte': 0.95}; move.move_in_expected_units {'gte': 2}; vol.value {'gte': 1.5})
2. [1h] 1-hour turn — 1-hour turn down
   members {'marks': 'sonar.markers@1h', 'press': 'osc.dot_pressure@1h'} ['recent']
   rule ANY(marks.big_red_dot_ago {'lte': 2}; press.building {'eq': 'red'}; group recent.recent {'eq': 'met'})
3. [15m] 15-minute VWAP loss — 15-minute VWAP loss
   members {'vwap': 'level.avwap@15m'} []
   rule ANY(vwap.crossed_down {'eq': True}; vwap.retest_from_below {'eq': True})

### capitulation | equity | long | Capitulation bounce equity ▲ | pool {'top': 100}
1. [4h] 4-hour capitulation — 4-hour capitulation
   members {'bb': 'bollinger.position@4h', 'move': 'move.seven_day@4h', 'vol': 'volume.relative@4h'} []
   rule ALL(bb.position {'lte': 0.05}; move.move_in_expected_units {'lte': -2}; vol.value {'gte': 1.5})
2. [1h] 1-hour turn — 1-hour turn up
   members {'marks': 'sonar.markers@1h', 'press': 'osc.dot_pressure@1h'} ['recent']
   rule ANY(marks.big_green_dot_ago {'lte': 2}; press.building {'eq': 'green'}; group recent.recent {'eq': 'met'})
3. [15m] 15-minute VWAP reclaim — 15-minute VWAP reclaim
   members {'vwap': 'level.avwap@15m'} []
   rule ANY(vwap.crossed_up {'eq': True}; vwap.retest_from_above {'eq': True})

### capitulation | equity | short | Blow-off top equity ▼ | pool {'top': 100}
1. [4h] 4-hour blow-off — 4-hour blow-off
   members {'bb': 'bollinger.position@4h', 'move': 'move.seven_day@4h', 'vol': 'volume.relative@4h'} []
   rule ALL(bb.position {'gte': 0.95}; move.move_in_expected_units {'gte': 2}; vol.value {'gte': 1.5})
2. [1h] 1-hour turn — 1-hour turn down
   members {'marks': 'sonar.markers@1h', 'press': 'osc.dot_pressure@1h'} ['recent']
   rule ANY(marks.big_red_dot_ago {'lte': 2}; press.building {'eq': 'red'}; group recent.recent {'eq': 'met'})
3. [15m] 15-minute VWAP loss — 15-minute VWAP loss
   members {'vwap': 'level.avwap@15m'} []
   rule ANY(vwap.crossed_down {'eq': True}; vwap.retest_from_below {'eq': True})

### capitulation | commodity | long | Capitulation bounce commodity ▲ | pool {'top': 100}
1. [4h] 4-hour capitulation — 4-hour capitulation
   members {'bb': 'bollinger.position@4h', 'move': 'move.seven_day@4h', 'vol': 'volume.relative@4h'} []
   rule ALL(bb.position {'lte': 0.05}; move.move_in_expected_units {'lte': -2}; vol.value {'gte': 1.5})
2. [1h] 1-hour turn — 1-hour turn up
   members {'marks': 'sonar.markers@1h', 'press': 'osc.dot_pressure@1h'} ['recent']
   rule ANY(marks.big_green_dot_ago {'lte': 2}; press.building {'eq': 'green'}; group recent.recent {'eq': 'met'})
3. [15m] 15-minute VWAP reclaim — 15-minute VWAP reclaim
   members {'vwap': 'level.avwap@15m'} []
   rule ANY(vwap.crossed_up {'eq': True}; vwap.retest_from_above {'eq': True})

### capitulation | commodity | short | Blow-off top commodity ▼ | pool {'top': 100}
1. [4h] 4-hour blow-off — 4-hour blow-off
   members {'bb': 'bollinger.position@4h', 'move': 'move.seven_day@4h', 'vol': 'volume.relative@4h'} []
   rule ALL(bb.position {'gte': 0.95}; move.move_in_expected_units {'gte': 2}; vol.value {'gte': 1.5})
2. [1h] 1-hour turn — 1-hour turn down
   members {'marks': 'sonar.markers@1h', 'press': 'osc.dot_pressure@1h'} ['recent']
   rule ANY(marks.big_red_dot_ago {'lte': 2}; press.building {'eq': 'red'}; group recent.recent {'eq': 'met'})
3. [15m] 15-minute VWAP loss — 15-minute VWAP loss
   members {'vwap': 'level.avwap@15m'} []
   rule ANY(vwap.crossed_down {'eq': True}; vwap.retest_from_below {'eq': True})

### capitulation | forex | long | Capitulation bounce forex ▲ | pool {'top': 100}
1. [4h] 4-hour capitulation — 4-hour capitulation
   members {'bb': 'bollinger.position@4h', 'move': 'move.seven_day@4h', 'vol': 'volume.relative@4h'} []
   rule ALL(bb.position {'lte': 0.05}; move.move_in_expected_units {'lte': -2}; vol.value {'gte': 1.5})
2. [1h] 1-hour turn — 1-hour turn up
   members {'marks': 'sonar.markers@1h', 'press': 'osc.dot_pressure@1h'} ['recent']
   rule ANY(marks.big_green_dot_ago {'lte': 2}; press.building {'eq': 'green'}; group recent.recent {'eq': 'met'})
3. [15m] 15-minute VWAP reclaim — 15-minute VWAP reclaim
   members {'vwap': 'level.avwap@15m'} []
   rule ANY(vwap.crossed_up {'eq': True}; vwap.retest_from_above {'eq': True})

### capitulation | forex | short | Blow-off top forex ▼ | pool {'top': 100}
1. [4h] 4-hour blow-off — 4-hour blow-off
   members {'bb': 'bollinger.position@4h', 'move': 'move.seven_day@4h', 'vol': 'volume.relative@4h'} []
   rule ALL(bb.position {'gte': 0.95}; move.move_in_expected_units {'gte': 2}; vol.value {'gte': 1.5})
2. [1h] 1-hour turn — 1-hour turn down
   members {'marks': 'sonar.markers@1h', 'press': 'osc.dot_pressure@1h'} ['recent']
   rule ANY(marks.big_red_dot_ago {'lte': 2}; press.building {'eq': 'red'}; group recent.recent {'eq': 'met'})
3. [15m] 15-minute VWAP loss — 15-minute VWAP loss
   members {'vwap': 'level.avwap@15m'} []
   rule ANY(vwap.crossed_down {'eq': True}; vwap.retest_from_below {'eq': True})

### flush | crypto | long | Liquidation flush crypto ▲ | pool {'top': 100}
1. [1h] Long flush (1-hour) — 1-hour long flush, confirmed
   members {'sweep': 'positioning.liquidation_sweep@1h'} []
   rule ALL(sweep.long_swept {'eq': True}; sweep.long_confirmed {'eq': True})
2. [1h] Forced selling — One-sided selling forced out
   members {'liq': 'positioning.liquidations@1h'} []
   rule ALL(liq.longs_share_pct {'gte': 65}; liq.longs_vs_usual {'gte': 3})
3. [15m] 15-minute reclaim — 15-minute reclaim of the swept level
   members {'sweep': 'positioning.liquidation_sweep@1h', 'vwap': 'level.avwap@15m'} []
   rule ALL(sweep.long_reclaimed {'eq': True}; vwap.position {'eq': 'above'})

### flush | crypto | short | Short squeeze crypto ▼ | pool {'top': 100}
1. [1h] Short squeeze (1-hour) — 1-hour short squeeze, confirmed
   members {'sweep': 'positioning.liquidation_sweep@1h'} []
   rule ALL(sweep.short_swept {'eq': True}; sweep.short_confirmed {'eq': True})
2. [1h] Forced buying — One-sided buying forced out
   members {'liq': 'positioning.liquidations@1h'} []
   rule ALL(liq.longs_share_pct {'lte': 35}; liq.shorts_vs_usual {'gte': 3})
3. [15m] 15-minute rejection — 15-minute rejection of the swept level
   members {'sweep': 'positioning.liquidation_sweep@1h', 'vwap': 'level.avwap@15m'} []
   rule ALL(sweep.short_reclaimed {'eq': True}; vwap.position {'eq': 'below'})

### pullback | crypto | long | Fast trend pullback crypto ▲ | pool {'top': 100}
1. [4h] 4-hour uptrend — 4-hour uptrend, Sonar band rising
   members {'emas': 'ma.pair@4h', 'marks': 'sonar.markers@4h'} []
   rule ALL(emas.order {'eq': 'fast_above'}; marks.band_order {'eq': 'rising'})
2. [1h] 1-hour pullback — 1-hour pullback, momentum reset
   members {'srsi': 'osc.stoch_rsi@1h'} []
   rule ANY(srsi.pair {'eq': 'both_low'}; srsi.cross_up_from_low_ago {'lte': 2})
3. [15m] 15-minute push — 15-minute push up on volume
   members {'candle': 'candle.shape@15m', 'vol': 'volume.relative@15m'} []
   rule ALL(candle.colour {'eq': 'green'}; candle.close_vs_previous {'eq': 'higher'}; vol.value {'gte': 1.0})

### pullback | crypto | short | Fast trend rally crypto ▼ | pool {'top': 100}
1. [4h] 4-hour downtrend — 4-hour downtrend, Sonar band falling
   members {'emas': 'ma.pair@4h', 'marks': 'sonar.markers@4h'} []
   rule ALL(emas.order {'eq': 'fast_below'}; marks.band_order {'eq': 'falling'})
2. [1h] 1-hour rally — 1-hour rally, momentum reset
   members {'srsi': 'osc.stoch_rsi@1h'} []
   rule ANY(srsi.pair {'eq': 'both_high'}; srsi.cross_down_from_high_ago {'lte': 2})
3. [15m] 15-minute push — 15-minute push down on volume
   members {'candle': 'candle.shape@15m', 'vol': 'volume.relative@15m'} []
   rule ALL(candle.colour {'eq': 'red'}; candle.close_vs_previous {'eq': 'lower'}; vol.value {'gte': 1.0})

### pullback | equity | long | Fast trend pullback equity ▲ | pool {'top': 100}
1. [4h] 4-hour uptrend — 4-hour uptrend, Sonar band rising
   members {'emas': 'ma.pair@4h', 'marks': 'sonar.markers@4h'} []
   rule ALL(emas.order {'eq': 'fast_above'}; marks.band_order {'eq': 'rising'})
2. [1h] 1-hour pullback — 1-hour pullback, momentum reset
   members {'srsi': 'osc.stoch_rsi@1h'} []
   rule ANY(srsi.pair {'eq': 'both_low'}; srsi.cross_up_from_low_ago {'lte': 2})
3. [15m] 15-minute push — 15-minute push up on volume
   members {'candle': 'candle.shape@15m', 'vol': 'volume.relative@15m'} []
   rule ALL(candle.colour {'eq': 'green'}; candle.close_vs_previous {'eq': 'higher'}; vol.value {'gte': 1.0})

### pullback | equity | short | Fast trend rally equity ▼ | pool {'top': 100}
1. [4h] 4-hour downtrend — 4-hour downtrend, Sonar band falling
   members {'emas': 'ma.pair@4h', 'marks': 'sonar.markers@4h'} []
   rule ALL(emas.order {'eq': 'fast_below'}; marks.band_order {'eq': 'falling'})
2. [1h] 1-hour rally — 1-hour rally, momentum reset
   members {'srsi': 'osc.stoch_rsi@1h'} []
   rule ANY(srsi.pair {'eq': 'both_high'}; srsi.cross_down_from_high_ago {'lte': 2})
3. [15m] 15-minute push — 15-minute push down on volume
   members {'candle': 'candle.shape@15m', 'vol': 'volume.relative@15m'} []
   rule ALL(candle.colour {'eq': 'red'}; candle.close_vs_previous {'eq': 'lower'}; vol.value {'gte': 1.0})

### pullback | commodity | long | Fast trend pullback commodity ▲ | pool {'top': 100}
1. [4h] 4-hour uptrend — 4-hour uptrend, Sonar band rising
   members {'emas': 'ma.pair@4h', 'marks': 'sonar.markers@4h'} []
   rule ALL(emas.order {'eq': 'fast_above'}; marks.band_order {'eq': 'rising'})
2. [1h] 1-hour pullback — 1-hour pullback, momentum reset
   members {'srsi': 'osc.stoch_rsi@1h'} []
   rule ANY(srsi.pair {'eq': 'both_low'}; srsi.cross_up_from_low_ago {'lte': 2})
3. [15m] 15-minute push — 15-minute push up on volume
   members {'candle': 'candle.shape@15m', 'vol': 'volume.relative@15m'} []
   rule ALL(candle.colour {'eq': 'green'}; candle.close_vs_previous {'eq': 'higher'}; vol.value {'gte': 1.0})

### pullback | commodity | short | Fast trend rally commodity ▼ | pool {'top': 100}
1. [4h] 4-hour downtrend — 4-hour downtrend, Sonar band falling
   members {'emas': 'ma.pair@4h', 'marks': 'sonar.markers@4h'} []
   rule ALL(emas.order {'eq': 'fast_below'}; marks.band_order {'eq': 'falling'})
2. [1h] 1-hour rally — 1-hour rally, momentum reset
   members {'srsi': 'osc.stoch_rsi@1h'} []
   rule ANY(srsi.pair {'eq': 'both_high'}; srsi.cross_down_from_high_ago {'lte': 2})
3. [15m] 15-minute push — 15-minute push down on volume
   members {'candle': 'candle.shape@15m', 'vol': 'volume.relative@15m'} []
   rule ALL(candle.colour {'eq': 'red'}; candle.close_vs_previous {'eq': 'lower'}; vol.value {'gte': 1.0})

### pullback | forex | long | Fast trend pullback forex ▲ | pool {'top': 100}
1. [4h] 4-hour uptrend — 4-hour uptrend, Sonar band rising
   members {'emas': 'ma.pair@4h', 'marks': 'sonar.markers@4h'} []
   rule ALL(emas.order {'eq': 'fast_above'}; marks.band_order {'eq': 'rising'})
2. [1h] 1-hour pullback — 1-hour pullback, momentum reset
   members {'srsi': 'osc.stoch_rsi@1h'} []
   rule ANY(srsi.pair {'eq': 'both_low'}; srsi.cross_up_from_low_ago {'lte': 2})
3. [15m] 15-minute push — 15-minute push up on volume
   members {'candle': 'candle.shape@15m', 'vol': 'volume.relative@15m'} []
   rule ALL(candle.colour {'eq': 'green'}; candle.close_vs_previous {'eq': 'higher'}; vol.value {'gte': 1.0})

### pullback | forex | short | Fast trend rally forex ▼ | pool {'top': 100}
1. [4h] 4-hour downtrend — 4-hour downtrend, Sonar band falling
   members {'emas': 'ma.pair@4h', 'marks': 'sonar.markers@4h'} []
   rule ALL(emas.order {'eq': 'fast_below'}; marks.band_order {'eq': 'falling'})
2. [1h] 1-hour rally — 1-hour rally, momentum reset
   members {'srsi': 'osc.stoch_rsi@1h'} []
   rule ANY(srsi.pair {'eq': 'both_high'}; srsi.cross_down_from_high_ago {'lte': 2})
3. [15m] 15-minute push — 15-minute push down on volume
   members {'candle': 'candle.shape@15m', 'vol': 'volume.relative@15m'} []
   rule ALL(candle.colour {'eq': 'red'}; candle.close_vs_previous {'eq': 'lower'}; vol.value {'gte': 1.0})
