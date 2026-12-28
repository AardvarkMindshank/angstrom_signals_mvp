// Invented examples on real rules (docs/design/whole_trade.md, "Exact definitions"). Capital $50,000. Votes: F for, A against, M neither, U unknown.
export const QS = [
  { id: "trend", icon: "trending-up", name: "Trend", q: "Which way has it gone for months?", sig: ["200-day average", "50 and 200 averages", "Two moving averages", "Ichimoku cloud", "Trend direction", "Several charts agree"] },
  { id: "stage", icon: "gauge", name: "Stage", q: "How far along is the current move?", sig: ["MACD", "Momentum direction", "WaveTrend", "Sonar markers", "Market structure"] },
  { id: "money", icon: "dollar-sign", name: "Money", q: "Is money coming in now?", sig: ["Candle pressure", "Chaikin Money Flow", "Money Flow Index", "On-balance volume", "Volume-backed candle"] },
  { id: "crowd", icon: "users", name: "Crowd", q: "Is everyone already in?", sig: ["Crowding", "Funding rate", "Long/short accounts"] },
  { id: "reason", icon: "newspaper", name: "Reason", q: "Is there a reason outside the chart?", sig: ["News on the asset", "Headline sentiment", "Analyst momentum", "Earnings drift", "Room to target", "Insider buying", "Short interest"] },
  { id: "around", icon: "globe", name: "Surroundings", q: "Is the wider market helping?", sig: ["Its market's trend", "Tide"] },
];
// ans: question -> [when bought, now, votes now, Stage word when bought, Stage word now, extra line]
export const POS = [
  { id: "sol", sc: { trend: [.83, -.17], stage: [.8, -.8], money: [.6, -.2], crowd: [0, .33], reason: [0, 0], around: [1, .5] }, name: "Solana", at: "Binance", style: "swing", from: "Crypto breakout", act: "close", say: "Close it", size: 35, unit: "coins", entry: 140, orig: 126, stop: 126, px: 130, range: 7, rword: "daily", held: "Day 9 of 28",
    head: "The breakout has failed.", why: "It closed at $130, more than one usual day's range below the $138 level it broke.", then: "Sell all 35 at about $130, a loss of about $350. Waiting for the safety exit would lose about $490.", usd: 4550,
    pts: [118, 124, 121, 129, 126, 133, 131, 137, 140, 144, 149, 146, 143, 139, 136, 130], lines: [["Level it broke", 138, "lvl"], ["Failure line", 131, "bad"]],
    ans: { trend: ["F", "M", "FAAMFA"], stage: ["F", "A", "AAAAM", "Under way", "Failing", "RSI 41, so it isn't stretched"], money: ["F", "M", "AAMFM", "", "", "Volume today: 0.9 times usual"], crowd: ["M", "M", "MFM", "", "", "Open interest: down 6% this week"], reason: ["U", "U", "UU"], around: ["F", "M", "FM"] },
    fired: { close: ["Breakout failed"] }, info: { close: { "Chart turned": "1 of 2 four-hour candles so far", "Not working": "day 9 of 28" }, part: { "Over the size limit": "9% of your money", "Target reached": "target is $168" }, raise: { "No safety exit set": "safety exit is at $126", "Trail": "starts after the first third is sold" } }, warn: ["The case has weakened: +54 when you bought, −6 now."] },
  { id: "avax", sc: { trend: [.67, .83], stage: [.8, -.6], money: [.8, 0], crowd: [0, -.67], reason: [.5, 0], around: [1, .5] }, name: "Avalanche", at: "Binance", style: "swing", from: "Crypto breakout", act: "part", say: "Sell half", size: 110, unit: "coins", entry: 30, orig: 27, stop: 35.1, px: 38.4, range: 1.5, rword: "daily", held: "Day 48",
    head: "The move looks tired.", why: "It was stretched 8 days ago, and momentum has now turned down.", then: "Sell 55 of your 110 at about $38.40, a gain of about $462. Keep 55 with the safety exit at $35.10.", usd: 4224,
    pts: [26.2, 27.9, 28.6, 30, 31.4, 33, 32.6, 34.8, 36.4, 38.2, 39.4, 38, 36.5, 39.6, 39, 38.4], lines: [["Neckline", 36.5, "shp"], ["Points to", 33.4, "shp"]], shape: { from: 9, to: 15, name: "Double top, forming" },
    ans: { trend: ["F", "F", "FFFFFM"], stage: ["F", "A", "AAAAF", "Starting", "Failing", "RSI 58; it was 74 eight days ago. Chart shape: a double top is forming, which changes nothing until it is confirmed"], money: ["F", "M", "AMFMM", "", "", "Volume today: 0.7 times usual"], crowd: ["M", "A", "MAA", "", "", "Open interest: up 11% this week"], reason: ["F", "U", "UU"], around: ["F", "M", "FM"] },
    fired: { part: ["Tired move"] }, info: { close: { "Breakout failed": "well above the level it broke", "Chart turned": "no", "Not working": "profit is past 1 times the risk" }, part: { "Over the size limit": "8% of your money", "Target reached": "done: a third sold at $36" }, raise: { "No safety exit set": "safety exit is at $35.10", "First third sold": "done: the safety exit is above what you paid", "Trail": "already up to date" } }, warn: ["The case has weakened: +63 when you bought, +1 now.", "The crowd is now against it.", "A double top may be forming. A daily close below $36.50 would confirm it and point to about $33.40. Your safety exit at $35.10 would sell first."] },
  { id: "jpm", sc: { trend: [.83, 1], stage: [.8, .8], money: [.2, .6], reason: [.6, .45], around: [1, 1] }, name: "JPMorgan", at: "eToro", style: "long", from: "Equity breakout", act: "raise", say: "Raise safety exit", size: 16, unit: "shares", entry: 240, orig: 210, stop: 252, next: 258, px: 285, range: 10, rword: "weekly", held: "Week 19",
    head: "It has made a new best close.", why: "Its best weekly close is now $288. The safety exit follows three usual weekly ranges behind.", then: "Move the safety exit from $252 to $258. If it sells there, you keep about $288 of profit.", usd: 4560,
    pts: [214, 221, 218, 228, 233, 240, 246, 243, 252, 259, 256, 266, 272, 282, 288, 285], lines: [],
    ans: { trend: ["F", "F", "FFFFFF"], stage: ["F", "F", "FFFMF", "Under way", "Under way", "RSI 64, so it isn't stretched"], money: ["M", "F", "FFMFM", "", "", "Volume this week: 1.2 times usual"], crowd: null, reason: ["F", "F", "FMFFMMM"], around: ["F", "F", "FF"] },
    fired: { raise: ["Trail"] }, info: { close: { "Long trend gone": "well above its 10-month average", "Past its trail": "no" }, part: { "Over the size limit": "9% of your money" }, raise: { "No safety exit set": "safety exit is at $252" } }, warn: [] },
  { id: "cost", sc: { trend: [1, 1], stage: [.8, .2], money: [.6, 0], reason: [.3, -.05], around: [1, 1] }, name: "Costco", at: "eToro", style: "long", from: "Equity breakout", act: "hold", say: "Hold", size: 5, unit: "shares", entry: 900, orig: 810, stop: 850, px: 930, range: 30, rword: "weekly", held: "Week 7",
    head: "Nothing to do.", why: "The news has turned bad since you bought. Read it; the rules don't ask for a change.", then: "The safety exit stays at $850. The next report is in 24 days.", usd: 4650,
    pts: [812, 826, 820, 841, 855, 849, 868, 880, 900, 912, 905, 921, 940, 934, 926, 930], lines: [],
    ans: { trend: ["F", "F", "FFFFFF"], stage: ["F", "M", "AMFMF", "Under way", "Pausing", "RSI 55, so it isn't stretched"], money: ["F", "M", "MAMFM", "", "", "Volume this week: 0.8 times usual"], crowd: null, reason: ["F", "M", "AMFFMMM"], around: ["F", "F", "FF"] },
    fired: {}, info: { close: { "Long trend gone": "well above its 10-month average", "Past its trail": "no" }, part: { "Over the size limit": "9% of your money" }, raise: { "No safety exit set": "safety exit is at $850", "Trail": "already up to date" } }, warn: ["The news is now against it."] },
];
export const ACT = { close: ["Close", "x", "var(--bad)"], part: ["Part close", "minus", "var(--warn)"], raise: ["Raise the safety exit", "shield", "var(--t-blue)"], hold: ["Hold", "check", "var(--good)"] };
export const PLAT = [
  ["eToro", 7100, [["JPMorgan", 4560, 19, "jpm"], ["Costco", 4650, 3, "cost"], ["Gold", 5000, 14, "", "gold"], ["World share fund", 5000, 8, "core", "fund"]]],
  ["Binance", 2816, [["Solana", 4550, -7, "sol"], ["Avalanche", 4224, 28, "avax"], ["Ethereum", 3000, 6, "", "eth"], ["Bitcoin", 6000, 22, "core", "btc"]]],
  ["Coinbase", 1100, [["Chainlink", 2000, 4, "", "link"]]],
];
// Tab 2: the position funnels
export const PF = [
  { k: "close", line: "Any one of these is enough.", rows: [
    ["Breakout failed", "Swing", "The daily close is more than one usual daily range back through the level it broke."],
    ["Chart turned", "Swing", "On two finished 4-hour candles in a row, its structure has broken against you and the Trend Group agrees."],
    ["Not working", "Swing", "After 20 trading days (28 days for coins), the profit is still less than the amount risked."],
    ["Report due", "Swing equities", "Earnings are due on or before the next trading day."],
    ["Long trend gone", "Long-term", "The week closes below the 43-week (about 10-month) average, after closing above it at least once since you bought."],
    ["Rate gap gone", "Forex", "The interest rate gap no longer favours the trade."],
    ["Past its trail", "All but dips", "The safety exit would now belong at or beyond today's price."],
    ["Shape failed", "Bought on a shape", "The chart shape behind the trade has failed: the price closed beyond its peak or low."]] },
  { k: "part", line: "Each says how much to sell.", rows: [
    ["Over the size limit", "All", "One holding is above 22% of your money. Sell down to 20%."],
    ["Target reached", "Swing", "Profit is twice the amount risked. Sell a third."],
    ["Tired move", "Swing", "After that first third: Stage was Stretched, then within 10 days it turned to Failing, a divergence appeared, a chart shape was confirmed against you, or the price went sideways. Sell half of what's left, once."]] },
  { k: "raise", line: "For shorts, it moves down.", rows: [
    ["No safety exit set", "All", "Always shown first. Two usual daily ranges from the price for a swing, three weekly ranges for long-term."],
    ["First third sold", "Swing", "Move the safety exit to what you paid, or to the trail if that is better."],
    ["Trail", "Swing", "After the first third is sold: three usual daily ranges behind the best daily close."],
    ["Trail", "Long-term", "From the start: three usual weekly ranges behind the best weekly close."]] },
  { k: "hold", line: "Nothing above fired, so nothing to do. These only warn.", rows: [
    ["Case weakened", "All", "The score has fallen at least 30 points since you bought and is now below +20, on two checks in a row."],
    ["Newly against you", "All", "News, Crowd or Surroundings has turned against the trade."],
    ["Chart shape against you", "All", "A shape such as a double top is forming or confirmed against the trade. On its own it never closes a trade or moves a safety exit."],
    ["Rough water ahead", "All", "The Tide is rough or stormy, or a big release is due within a day."],
    ["Nearly too big", "All", "One holding is between 20% and 22% of your money."]] },
];
// Tab 3: the find funnels
export const FF = [
  ["Crypto breakout", "swing", "Real money for longs, paper for shorts", ["Among the strongest fifth of the 100 largest coins over 3 weeks", "Fresh breakout: just closed at a new 55-day, 52-week or all-time high"], ["Bitcoin below its 10-month average", "Among the weakest fifth over 3 weeks", "Fresh breakdown"], "111111"],
  ["Equity breakout", "long", "Real money for longs, paper for shorts", ["Among the strongest tenth of the S&P 500 over 12 months, leaving out the latest", "Fresh breakout", "No earnings due in the next 10 days"], ["S&P 500 below its 10-month average", "Among the weakest tenth", "Fresh breakdown", "No earnings due"], "111011"],
  ["Equity dip", "swing", "Paper", ["Sharp drop: in 5 trading days it fell at least 4.5 usual daily ranges, and it fell more than the S&P 500 over a month", "No earnings report in the past 7 days, and none due in the next 10"], null, "110010"],
  ["Commodities trend", "long", "Paper", ["Above its own 10-month average at the last month-end", "Fresh breakout"], ["Below its own 10-month average", "Fresh breakdown"], "111110"],
  ["Forex trend", "long", "Paper", ["Interest rates favour the trade by at least 1 point", "Fresh breakout"], ["Interest rates favour the short", "Fresh breakdown"], "110110"],
];
// Tab 4: how each question is answered
export const QA = {
  trend: { need: "4 of these 6 must agree.", rows: [["Moving average (200 days)", "Price above it, and it is rising", "Price below it, and it is falling"], ["Moving averages (50, 200)", "Score +0.3 or more", "Score −0.3 or less"], ["Two moving averages (20, 50)", "Fast above slow", "Fast below slow"], ["Ichimoku cloud", "Price above the cloud", "Price below the cloud"], ["Trend direction", "Up", "Down"], ["Multi-timeframe alignment", "At least 3 charts up", "At least 3 charts down"]] },
  stage: { need: "3 of these 5 must agree. RSI and Bollinger Bands then say whether it is stretched.", rows: [["MACD", "Above its signal line and rising", "Below it and falling"], ["Momentum direction", "Up", "Down"], ["WaveTrend momentum", "Rising", "Falling"], ["Sonar markers", "Bands rising", "Bands falling"], ["Market structure", "Higher highs and lows", "Lower highs and lows"], ["RSI with Bollinger Bands", "", "Stretched: RSI 70 or more, and at or above the top band"]],
    note: "One answer, the first that fits: Failing, Stretched, Starting (MACD crossed up in the last 5 candles), Under way, otherwise Pausing. Stretched counts against a new breakout, but not against a winner you hold. A dip is expected to be falling, so Failing is only Mixed there. A chart shape confirmed in the last 10 days (4 weeks for long-term) moves the answer one step, and its strength by 0.5. No shape, or one still forming, changes nothing." },
  money: { need: "3 of these 5 must agree (3 of 4 for commodities). Not asked for forex, which has no volume.", rows: [["Candle pressure", "Up", "Down"], ["Chaikin Money Flow", "+0.05 or more", "−0.05 or less"], ["Money Flow Index (not commodities)", "55 or more", "45 or less"], ["On-balance volume", "Score +0.3 or more", "Score −0.3 or less"], ["Volume-backed candle", "Score +0.3 or more", "Score −0.3 or less"]], note: "Relative volume is shown beside the answer. It has no vote, because high volume can be buying or selling." },
  crowd: { need: "Coins: 2 of the first 3 must agree. Commodities and forex: the last one decides. Not asked for equities.", rows: [["Crowding (12 large coins)", "Crowd is short: −50 or less", "Crowd is long: +50 or more"], ["Funding rate", "Crowded shorts", "Crowded longs"], ["Long/short account ratio", "More shorts than usual", "More longs than usual"], ["Speculator positioning", "−60 or less", "+60 or more"]], note: "Open interest is shown beside the answer, with no vote. The funding rate can't be used until its history passes our checks." },
  reason: { need: "News and Facts each give an answer. One for and none against makes it For.", rows: [["News: News on the asset, last 48 hours", "Good, or bad news already priced in", "Bad, or selling on good news"], ["News: Asset headline sentiment", "+30 or more", "−30 or less"], ["Facts: Analyst momentum", "+20 or more", "−20 or less"], ["Facts: Earnings drift", "+20 or more", "−20 or less"], ["Facts: Room to target", "+30 or more", "−30 or less"], ["Facts: Insider buying", "30 or more", "Never"], ["Facts: Short interest", "Never", "50 or more"]], note: "Facts needs 2 of its 5 to agree, with at least 3 known. Oil, gasoline and gas use stored supplies instead, and forex uses the change in the interest rate gap. Coins and other commodities have news only." },
  around: { need: "Both must agree. It is one opinion, and never blocks a trade.", rows: [["Its market's trend (S&P 500 or Bitcoin)", "Up", "Down"], ["Tide", "Tailwind", "Headwind"]], note: "Not asked for commodities, forex or Bitcoin itself. A dip isn't asked, because rebounds have paid more when markets were frightened." },
};
// Tab 5: chart shapes. pts on a 100 x 60 field (y down), neck = the level that confirms it
export const SHAPES = [
  ["Double top", "dn", 1, "Two peaks at about the same price. A close below the low between them points down.", [[2, 50], [26, 12], [46, 36], [66, 13], [84, 36], [98, 52]], [[26, 36], [98, 36]]],
  ["Double bottom", "up", 1, "Two lows at about the same price. A close above the high between them points up.", [[2, 10], [26, 48], [46, 24], [66, 47], [84, 24], [98, 8]], [[26, 24], [98, 24]]],
  ["Head and shoulders", "dn", 1, "Three peaks, the middle one highest. A close below the line under them points down.", [[2, 48], [18, 22], [32, 38], [48, 6], [64, 38], [78, 22], [88, 38], [98, 54]], [[14, 38], [98, 38]]],
  ["Inverse head and shoulders", "up", 1, "The same upside down. A close above the line points up.", [[2, 12], [18, 38], [32, 22], [48, 54], [64, 22], [78, 38], [88, 22], [98, 6]], [[14, 22], [98, 22]]],
  ["Triangles", "both", 0, "The swings get tighter. A rising one leans up, a falling one leans down, an even one follows the break.", [[2, 52], [16, 12], [32, 44], [46, 16], [60, 36], [72, 20], [82, 28], [98, 6]], [[12, 10], [86, 24]], [[4, 56], [86, 27]]],
  ["Rectangles", "both", 0, "The price bounces between two levels. It tends to follow the side that breaks.", [[2, 44], [16, 16], [32, 42], [48, 16], [64, 42], [80, 16], [98, 4]], [[8, 14], [98, 14]], [[8, 44], [90, 44]]],
  ["Flags and pennants", "both", 0, "A short pause after a sharp move. The move usually carries on the same way.", [[2, 58], [32, 12], [42, 24], [50, 16], [60, 30], [68, 22], [98, 2]], [[32, 10], [72, 21]], [[40, 26], [70, 34]]],
  ["Wedges", "both", 0, "Both edges slope the same way and close in. A rising one leans down, a falling one leans up.", [[2, 56], [18, 28], [30, 44], [46, 18], [58, 30], [72, 10], [80, 18], [98, 48]], [[14, 28], [80, 7]], [[6, 58], [84, 14]]],
  ["Cup and handle", "up", 0, "A rounded low, then a small dip. A close above the rim points up.", [[2, 14], [12, 32], [24, 46], [38, 50], [52, 44], [64, 28], [74, 14], [82, 24], [90, 18], [98, 4]], [[2, 14], [98, 14]]],
];

// Three months, for the small charts (invented)
export const M3 = {
  sol: [112, 108, 115, 121, 117, 124, 119, 126, 123, 129, 133, 130, 137, 141, 148, 130], avax: [24.5, 25.8, 25, 24.2, 25.6, 26.2, 28.6, 30, 32, 33, 35.5, 38.8, 39.4, 36.8, 39.6, 38.4],
  jpm: [250, 256, 253, 259, 262, 258, 264, 269, 266, 273, 277, 281, 284, 288, 286, 285], cost: [842, 836, 851, 860, 848, 866, 880, 900, 912, 905, 921, 940, 931, 926, 934, 930],
  gold: [100, 101, 103, 102, 104, 107, 106, 108, 107, 110, 109, 111, 113, 112, 114, 114], fund: [100, 101, 100, 102, 103, 102, 104, 104, 105, 104, 106, 107, 106, 107, 108, 108],
  btc: [100, 97, 99, 103, 101, 105, 109, 106, 110, 113, 111, 115, 117, 114, 118, 116], link: [100, 104, 98, 95, 99, 103, 101, 97, 94, 98, 102, 105, 101, 99, 103, 104], eth: [100, 98, 96, 99, 97, 101, 100, 103, 101, 104, 103, 105, 104, 107, 106, 109],
};
export const TOTAL = 50000, RISK0 = 1100;
// New ideas: long only here, because shorts and three of the funnels are paper only. votes as above.
export const IDEAS = [
  { id: "cat", name: "Caterpillar", style: "long", fun: "sb", at: "eToro", kind: "equity", px: 640, day: 0.019, week: 0.041, trend: 0.16, seed: 3, rank: "12th strongest of 500",
    votes: { trend: "FFFFFF", stage: "FFFFM", money: "FFMFM", crowd: null, reason: "FMFFMMM", around: "FF" }, stage: "Under way", extra: { stage: "RSI 63, so it isn't stretched", money: "Volume today: 1.6 times usual" } },
  { id: "wmt", name: "Walmart", style: "long", fun: "sb", at: "eToro", kind: "equity", px: 118, day: 0.012, week: 0.027, trend: 0.11, seed: 5, rank: "31st strongest of 500",
    votes: { trend: "FFFFFM", stage: "FFMFM", money: "FMMFF", crowd: null, reason: "UUFFMMM", around: "FF" }, stage: "Under way", extra: { stage: "RSI 60, so it isn't stretched", money: "Volume today: 1.3 times usual" } },
  { id: "eth", name: "Ethereum", style: "swing", fun: "cb", at: "Binance", kind: "crypto", px: 3420, day: 0.034, week: 0.081, trend: 0.09, seed: 11, rank: "15th strongest of 100", held: 3000,
    votes: { trend: "FFFFFM", stage: "FFFFM", money: "FFMFM", crowd: "MAM", reason: "FM", around: "FM" }, stage: "Starting", extra: { stage: "RSI 61, so it isn't stretched", crowd: "Open interest: up 4% this week" } },
  { id: "v", name: "Visa", style: "long", fun: "sb", at: "eToro", kind: "equity", px: 355, day: 0.011, week: 0.024, trend: 0.08, seed: 8, rank: "47th strongest of 500",
    votes: { trend: "FFFFMM", stage: "FFMFA", money: "MFMAM", crowd: null, reason: "AMFFMMM", around: "FF" }, stage: "Starting", extra: { stage: "RSI 57, so it isn't stretched", reason: "The news is against it: read it first" } },
  { id: "sui", name: "Sui", style: "swing", fun: "cb", at: "Binance", kind: "crypto", px: 3.85, day: 0.052, week: 0.12, trend: 0.2, seed: 21, rank: "4th strongest of 100",
    votes: { trend: "FFMFFM", stage: "FFFMM", money: "FMFMF", crowd: "AMM", reason: "UU", around: "FM" }, stage: "Under way", extra: { stage: "RSI 66, so it isn't stretched", crowd: "Open interest: up 9% this week" } },
];
// What each find funnel did today
export const FIND = [
  { k: "sb", name: "Equity breakout", n: 3, steps: [["S&P 500 equities", 500], ["Strongest tenth over 12 months", 50], ["Fresh breakout", 4], ["No earnings due", 3], ["Score +20 or more", 3]] },
  { k: "cb", name: "Crypto breakout", n: 2, steps: [["Largest coins", 100], ["Strongest fifth over 3 weeks", 20], ["Fresh breakout", 3], ["Score +20 or more", 2]] },
  { k: "paper", name: "Paper only", sub: "Dips, commodities, forex, all shorts" },
];

export const WHY_NOT = {
  idea: ["Too risky for me", "Bad timing", "I own enough like it", "I don't trust the reason", "I don't know it well enough", "I'd rather use the money elsewhere"],
  pos: ["I still believe in it", "Too soon", "The news will pass", "I'll do it myself, my way", "I don't agree with the rule", "Tax or platform reasons"],
};
