# Group calibration, development data (to 31 Dec 2020)

| Group | Market | Readings | Unknown | Labels |
|---|---|---|---|---|
| breakout | crypto | 4927 | 0.0% | none 87%, broke_up 6%, broke_down 4%, turned_down 2%, turned_up 2%, both 0% |
| breakout | shares | 58099 | 0.0% | none 85%, broke_up 7%, broke_down 4%, turned_down 3%, turned_up 2%, both 0% |
| earnings-risk | shares | 58099 | 50.8% | clear 43%, due 4%, just_out 2% |
| highs-lows | crypto | 4927 | 5.5% | none 83%, near_52w_high 7%, new_55d_high 2%, new_55d_low 1%, new_52w_high 0%, listing_low 0%, new_52w_low 0%, listing_high 0% |
| highs-lows | shares | 58099 | 1.4% | none 58%, near_52w_high 34%, new_52w_high 2%, new_55d_high 2%, new_55d_low 2%, new_52w_low 1%, listing_high 0%, listing_low 0% |
| long-term-trend | crypto | 4927 | 39.9% | downtrend 21%, uptrend 21%, recovering 12%, weakening 5% |
| long-term-trend | shares | 58099 | 4.1% | uptrend 56%, downtrend 23%, weakening 11%, recovering 7% |
| pullback-rsi2 | crypto | 4927 | 0.1% | none 93%, pop_down 5%, dip_up 3% |
| pullback-rsi2 | shares | 58099 | 0.0% | none 91%, dip_up 5%, pop_down 3% |
| relative-strength | crypto | 4927 | 3.0% | weaker 55%, stronger 26%, mixed 15% |
| relative-strength | shares | 58099 | 2.4% | stronger 45%, weaker 42%, mixed 10% |
| trend | crypto | 4927 | 0.0% | neutral 41%, bearish 32%, bullish 27% |
| trend | shares | 58099 | 0.0% | bullish 44%, neutral 34%, bearish 22% |
| volatility | crypto | 4927 | 1.4% | normal 59%, squeeze 23%, expanded 16% |
| volatility | shares | 58099 | 0.0% | normal 58%, expanded 23%, squeeze 19% |

## Must-pass

- PASS: long-term-trend BTC 2018-10-31 to 2019-03-31, want ['downtrend'], read {'downtrend': 21}
- FAIL: long-term-trend BTC 2018-05-31 to 2018-09-30, want ['downtrend', 'weakening'], read {'unknown': 13, 'weakening': 4}
- PASS: long-term-trend BTC 2019-05-31 to 2019-08-31, want ['recovering', 'uptrend'], read {'uptrend': 13}
- PASS: volatility BTC 2020-03-12 to 2020-03-31, want ['expanded'], read {'expanded': 3}
- PASS: long-term-trend SPY 2008-11-30 to 2009-06-30, want ['downtrend'], read {'downtrend': 29}
- PASS: volatility SPY 2020-03-09 to 2020-03-31, want ['expanded'], read {'expanded': 3}
