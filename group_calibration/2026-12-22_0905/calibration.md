# Group calibration, development data (to 31 Dec 2020)

Label shares are of the readable (not Unknown) days. SPY is read only for the must-pass cases.

| Group | Market | Readings | Unknown | Unknown by year | Labels (of readable days) |
|---|---|---|---|---|---|
| breakout | crypto | 4927 | 0.0% | 2018 0%, 2019 0%, 2020 0% | none 87%, broke_up 6%, broke_down 4%, turned_down 2%, turned_up 2%, both 0% |
| breakout | shares | 56731 | 0.0% | 2013 0%, 2014 0%, 2015 0%, 2016 0%, 2017 0%, 2018 0%, 2019 0%, 2020 0% | none 85%, broke_up 7%, broke_down 4%, turned_down 3%, turned_up 2%, both 0% |
| earnings-risk | shares | 56731 | 4.7% | 2013 6%, 2014 6%, 2015 5%, 2016 5%, 2017 5%, 2018 4%, 2019 4%, 2020 4% | clear 86%, due 10%, just_out 4% |
| highs-lows | crypto | 4927 | 5.5% | 2018 7%, 2019 5%, 2020 6% | none 88%, near_52w_high 7%, new_55d_high 2%, new_55d_low 2%, new_52w_high 0%, listing_low 0%, new_52w_low 0%, listing_high 0% |
| highs-lows | shares | 56731 | 1.4% | 2013 0%, 2014 10%, 2015 0%, 2016 0%, 2017 0%, 2018 0%, 2019 0%, 2020 0% | none 59%, near_52w_high 34%, new_52w_high 2%, new_55d_high 2%, new_55d_low 2%, new_52w_low 1%, listing_high 0%, listing_low 0% |
| long-term-trend | crypto | 4927 | 39.9% | 2018 80%, 2019 45%, 2020 35% | downtrend 36%, uptrend 35%, recovering 21%, weakening 8% |
| long-term-trend | shares | 56731 | 4.2% | 2013 100%, 2014 8%, 2015 0%, 2016 0%, 2017 0%, 2018 0%, 2019 0%, 2020 0% | uptrend 58%, downtrend 24%, weakening 11%, recovering 7% |
| pullback-rsi2 | crypto | 4927 | 0.1% | 2018 1%, 2019 0%, 2020 0% | none 93%, pop_down 5%, dip_up 3% |
| pullback-rsi2 | shares | 56731 | 0.0% | 2013 0%, 2014 0%, 2015 0%, 2016 0%, 2017 0%, 2018 0%, 2019 0%, 2020 0% | none 91%, dip_up 5%, pop_down 3% |
| relative-strength | crypto | 4927 | 3.0% | 2018 18%, 2019 4%, 2020 2% | weaker 57%, stronger 27%, mixed 16% |
| relative-strength | shares | 56731 | 0.0% | 2013 0%, 2014 0%, 2015 0%, 2016 0%, 2017 0%, 2018 0%, 2019 0%, 2020 0% | weaker 46%, stronger 43%, mixed 11% |
| trend | crypto | 4927 | 0.0% | 2018 0%, 2019 0%, 2020 0% | neutral 41%, bearish 32%, bullish 27% |
| trend | shares | 56731 | 0.0% | 2013 0%, 2014 0%, 2015 0%, 2016 0%, 2017 0%, 2018 0%, 2019 0%, 2020 0% | bullish 44%, neutral 34%, bearish 22% |
| volatility | crypto | 4927 | 1.4% | 2018 0%, 2019 2%, 2020 2% | normal 60%, squeeze 23%, expanded 16% |
| volatility | shares | 56731 | 0.0% | 2013 0%, 2014 0%, 2015 0%, 2016 0%, 2017 0%, 2018 0%, 2019 0%, 2020 0% | normal 58%, expanded 23%, squeeze 19% |

## Must-pass (read every day in the window)

- PASS: long-term-trend BTC 2018-10-31 to 2019-03-31, want ['downtrend'], read {'downtrend': 152}
- PASS: long-term-trend BTC 2018-09-03 to 2018-09-30, want ['downtrend', 'weakening'], read {'weakening': 28}
- PASS: long-term-trend BTC 2019-05-31 to 2019-08-31, want ['recovering', 'uptrend'], read {'uptrend': 93}
- PASS: volatility BTC 2020-03-12 to 2020-03-31, want ['expanded'], read {'expanded': 20}
- PASS: long-term-trend SPY 2008-11-30 to 2009-06-30, want ['downtrend'], read {'downtrend': 145, 'recovering': 1}
- PASS: volatility SPY 2020-03-09 to 2020-03-31, want ['expanded'], read {'expanded': 17}
