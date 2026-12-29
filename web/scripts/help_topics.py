"""📖 Help v2 (10 Dec 2026, Angus: "extremely lengthy and difficult to read"; mock-up "Help rework mock-up", approved):
each topic is one line on what it is, its training video, then tabs. Each tab is up to 3 short points, one screenshot
of exactly that part of the app (taken by video/help_shots.js) and a little more under "More detail". The old long
text stays under "The full guide" at the bottom, so nothing is lost.

TOPICS: key -> {lead, open (the page it is about), video (a training-video slug), tabs: [(key, title, [points], more,
shot, video)]}. shot: (page hash, CSS selector to show at the top, or None for the top of the page).
"""
from i18n import mark

TOPICS = {
    "start": {
        "lead": mark("MarketNavi reads the conditions of the markets you follow and explains them in plain words. It describes; it never tells you to buy or sell."),
        "open": "snapshot", "video": "g1-welcome",
        "tabs": [
            ("overview", mark("Overview"), [
                mark("Every asset gets three readings: Trend, Stretch and Flow, plus a news sentiment score."),
                mark("Tides shows the big picture behind every chart; Ripples shows the news as it lands."),
                mark("Canvas is your workspace for building and testing your own signals."),
            ], mark("A research tool, not financial advice: the readings describe conditions now, and none has been shown to predict which way price goes next."),
                ("signals/crypto", None), None),
            ("scores", mark("One scale"), [
                mark("Every score runs from −100 to +100."),
                mark("0 is neutral or mixed; above 0 is up or positive, below 0 down or negative."),
                mark("The further from 0, the stronger. Different scores are never added together."),
            ], mark("Hover any reading or icon in the app for what it means."), ("asset/Crypto%7Cbitcoin/readings", 'section:has-text("Where the readings stand")'), None),
            ("way", mark("Finding your way"), [
                mark("The top menu: Snapshot, Watchlists, Tides, Ripples, Canvas and the Journal."),
                mark("Search (Ctrl K) finds any asset, page or topic."),
                mark("The bell holds your alerts; the gear opens Settings; Social and the Navigator open on the right."),
            ], mark("Pin the right-hand panel to keep it beside the page on a wide screen."), ("snapshot", None), "g4-search-alerts-help"),
            ("settings", mark("Your settings"), [
                mark("Language, day or night, watchlists, alerts and emails, the AI you prefer."),
                mark("They're saved on your account and follow you to any device."),
                mark("Who can message you is a setting too."),
            ], mark("Settings is the gear at the top right."), ("settings", None), "u3-settings"),
        ],
    },
    "snapshot": {
        "lead": mark("Snapshot is where the day starts: the daily video, the Morning Outlook, the Tides, what changed and your funnels."),
        "open": "snapshot", "video": "g2-snapshot",
        "tabs": [
            ("video", mark("The daily video"), [
                mark("A short narrated forecast each morning, by one of the crew."),
                mark("The Tides, the markets' mood, the story of the day and what's coming up."),
                mark("Read or listen to the full Morning Outlook and your Passage Plan below it."),
            ], mark("Each day's video and outlook are kept in the Journal's Daily log."), ("snapshot", 'section.media:has-text("Daily video")'), None),
            ("changes", mark("What changed"), [
                mark("What moved on your watchlist since your last visit."),
                mark("Readings that crossed a colour border, and new funnel Candidates."),
                mark("Click anything to open it."),
            ], mark("The changes are counted from your last visit, on finished daily candles."), ("snapshot", 'section.card:has(.changes)'), None),
            ("markets", mark("Markets and funnels"), [
                mark("Each market's news mood, with a 7-day line showing whether it's improving."),
                mark("The Tides card: the Tide, the sea and the next rocks ahead."),
                mark("Your funnels and their Candidates."),
            ], mark("Click a market card for its Market sentiment page."), ("snapshot", ".snapgrid"), None),
        ],
    },
    "signals": {
        "lead": mark("Watchlists shows your assets with their readings side by side, so you can compare them at a glance."),
        "open": "signals/crypto", "video": "g3-watchlists",
        "tabs": [
            ("readings", mark("The three readings"), [
                mark("Trend (weeks to months): which way price has been heading."),
                mark("Stretch (1 to 4 weeks): how far price has run up or down within its recent range."),
                mark("Flow (days to weeks): whether volume backs the move."),
            ], mark("Each is built from classic indicators and runs from −100 to +100. Stretched up is not a reason to sell: strong trends can stay stretched for weeks."),
                ("asset/Crypto%7Cbitcoin/readings", "section.mx", 'button:has-text("Last 30 days")'), "a2-readings"),
            ("table", mark("The table"), [
                mark("Click a column title to sort; hover a reading to read it."),
                mark("Click a reading for Why these readings, part by part."),
                mark("Choose which of your Groups and Sets show as columns."),
            ], mark("The icons beside each name say what it looks at: trend, momentum, volume, structure, volatility, news or positioning."),
                ("signals/crypto", "table"), None),
            ("funnels", mark("Funnel lists"), [
                mark("Switch the list to a funnel's assets instead of your watchlist."),
                mark("Table or Funnel view: the funnel drawn top to bottom, stage by stage."),
                mark("Your choice is remembered for each market."),
            ], mark("See the Funnels topic for how funnels work."), ("snapshot", 'section:has-text("Your funnels")'), None),
        ],
    },
    "asset": {
        "lead": mark("An asset's page has everything about one asset: its chart, readings, news, positioning and the community's view."),
        "open": "asset/Crypto%7Cbitcoin", "video": "a1-asset-page",
        "tabs": [
            ("page", mark("The page"), [
                mark("The chart at the top, then tabs: Readings, News, Derivatives or Earnings, Conditions and more."),
                mark("Commodities and currencies have a Drivers tab."),
                mark("Your own Sets and funnels show on the Sets & funnels tab."),
            ], mark("Open any asset by clicking its name, or with Search (Ctrl K)."), ("asset/Crypto%7Cbitcoin", None), None),
            ("readings", mark("Readings"), [
                mark("Trend, Stretch and Flow, each broken into its parts."),
                mark("Last 30 days: each reading beside the price, and how closely it lined up with what followed."),
                mark("Evidence: the long-run test of the Trend reading on this asset."),
                mark("Readings and levels use prices as traded, the same as the chart: adjusted for share splits, not for dividends. Tests of Sets on past share prices used dividend-adjusted ones."),
            ], mark("A plain verdict comes first, the figures under it."), ("asset/Crypto%7Cbitcoin/readings", 'section:has-text("Where the readings stand")'), "a2-readings"),
            ("news", mark("News and community"), [
                mark("The asset's news sentiment, its headlines and how it changed over time."),
                mark("What members think, and your own score if you disagree."),
            ], mark("See the Sentiment topic for how the score is made."), ("asset/Crypto%7Cbitcoin/news", 'section.card:has-text("Newest first")'), "a3-news-community"),
            ("derivatives", mark("Derivatives and conditions"), [
                mark("For coins: funding, open interest, liquidations and where they cluster."),
                mark("For stocks: earnings dates, options positioning, max pain and short interest."),
                mark("Conditions: the regime and volatility now."),
            ], mark("These describe positioning; none is a timing signal on its own."), ("asset/Crypto%7Cbitcoin/derivatives", 'section:has-text("Liquidation map")'), "a4-derivatives"),
        ],
    },
    "chart": {
        "lead": mark("Three chart styles, from simple to pro, with every indicator, Sonar and the drawing tools."),
        "open": "asset/Crypto%7Cbitcoin", "video": "c1-charts",
        "tabs": [
            ("styles", mark("Simple, Technical, Pro"), [
                mark("Simple: just the price. Technical: averages, bands, RSI, MACD and Sonar."),
                mark("Pro: every indicator, chart shapes and the drawing tools."),
                mark("Pop the Pro chart out into its own window for a second screen."),
            ], mark("In Pro, drag the bar under the chart to make it taller, and the lines between the lower panels to share the space."),
                ("asset/Crypto%7Cbitcoin", ".prochart"), None),
            ("indicators", mark("Indicators and Sonar"), [
                mark("Pick indicators from the icon row above the chart."),
                mark("Sonar draws a wave and markers where something happened: turns, dots and crosses."),
                mark("Hover any marker for what it means."),
            ], mark("Sonar's markers: a triangle is a trend turn, green and red dots bigger turns, a yellow cross a warning of a sharp flush."),
                ("asset/Crypto%7Cbitcoin", ".pro", 'button:has-text("Pro")'), "c2-indicators-sonar"),
            ("drawing", mark("Drawing"), [
                mark("Lines, shapes, a pen and a highlighter, from the drawing bar."),
                mark("Your drawings are saved for each asset."),
            ], mark("Zoom with the wheel or a pinch; drag sideways to go back in time; double-click the price scale to reset."),
                ("asset/Crypto%7Cbitcoin", ".prochart", 'button:has-text("Pro")'), "c3-drawing"),
            ("levels", mark("Levels and ladders"), [
                mark("Support and resistance zones drawn from where price turned before."),
                mark("Ladders: planned entries or exits in steps."),
            ], mark("Zones are estimates from past swings; price can break through them."), ("asset/Crypto%7Cbitcoin", 'section.card:has(.seg[aria-label="Chart style"])', 'button:has-text("Technical")'), "c4-levels-ladders"),
        ],
    },
    "sentiment": {
        "lead": mark("An AI reads recent headlines and scores the news mood of each asset and market, from −100 to +100."),
        "open": "mood/crypto", "video": "t4-market-sentiment",
        "tabs": [
            ("score", mark("The score"), [
                mark("Each headline is scored from −100 (very negative) to +100 (very positive)."),
                mark("The score is their average, from the last 7 days."),
                mark("It's separate from the technical readings and never added to them."),
            ], mark("Bullish coverage from +20, mildly bullish from +6, mixed, mildly bearish from −7, bearish from −21."),
                ("mood/crypto", None), None),
            ("time", mark("Over time"), [
                mark("Sentiment over time: one point a day, with the price faintly behind."),
                mark("A small 7-day line shows whether it's improving or worsening."),
                mark("Hollow dots mark days with thin news."),
            ], mark("Choose 1M, 3M or All, and point at a day for its score and articles."), ("mood/crypto", 'section:has-text("Sentiment over time")'), None),
            ("how", mark("How it's made"), [
                mark("The same steps for every asset: find the news, clean the list, score each headline."),
                mark("Promotional and duplicate headlines are removed first."),
                mark("Nothing is weighted by hand."),
            ], mark("The full method, step by step, is in the full guide below."), ("asset/Crypto%7Cbitcoin/news", 'section.card:has-text("Newest first")'), None),
        ],
    },
    "tides": {
        "lead": mark("The big money flows behind every chart, summed up each day in one picture: is money moving towards risk, or away from it?"),
        "open": "tides", "video": "t1-tides",
        "tabs": [
            ("overview", mark("Overview"), [
                mark("Tides reads 12 big currents each day: rates, the dollar, inflation, fear, credit and where money is rotating."),
                mark("It sums them up in sailing words: the Tide, the sea state, the winds and rocks ahead."),
                mark("It describes conditions. It never times trades or says buy or sell."),
            ], mark("The currents move slowly, but they set the conditions every asset trades in."), ("tides", None), None),
            ("tide", mark("The Tide"), [
                mark("Coming in: conditions help riskier assets like crypto and growth stocks."),
                mark("Going out: conditions favour caution and safe havens. Slack: mixed."),
                mark("A new Tide counts only after 5 daily closes the same way, so one noisy day can't flip it."),
            ], mark("Each family of currents is averaged, then weighted: money and rates 30%, safe havens and fear 20%, growth and credit 30%, rotation 20%. Above +0.20 is coming in, below −0.20 going out."),
                ("tides", ".thero"), "t3-currents"),
            ("sea", mark("Sea and winds"), [
                mark("The sea is how rough the water is: calm, moderate, rough or stormy."),
                mark("A tailwind helps a market and direction; a headwind works against it."),
                mark("A rising tide in a rough sea means a helpful backdrop with big swings."),
            ], mark("The sea is the rougher of shares (S&P 500) and crypto (Bitcoin) now: the size of their daily moves, up or down, over the last day and the last five days, against each one's long-run normal."), ("tides", ".tnote"), None),
            ("storms", mark("Rocks ahead"), [
                mark("Marks the big scheduled releases as rocks on the route: Fed decisions, inflation and jobs."),
                mark("Two rocks means major: prices can swing hard around it, whatever the charts say."),
                mark("Rocks ahead shows in the 24 hours before the release."),
            ], mark("The waves draw each current over time with past Fed, inflation and jobs days as dashed lines."), ("tides", 'section.card:has-text("Rocks ahead: the macro calendar")'), "t2-calendar-waves"),
            ("currents", mark("The currents"), [
                mark("Each current shows where it sits against its last 5 years, from very low to very high."),
                mark("And which way it is pulling: rising, falling or flat."),
                mark("Rising rates or a rising dollar pull risk down; rising credit appetite pulls it up."),
            ], mark("Nine currents vote in the Tide; gold, oil and the yield curve are shown for context only."), ("tides", 'section.card:has-text("The currents")'), "t3-currents"),
        ],
    },
    "ripples": {
        "lead": mark("Ripples shows the market news as it lands, as a live pond, tied to your positions and watchlist."),
        "open": "ripples", "video": "r1-ripples",
        "tabs": [
            ("pond", mark("The pond"), [
                mark("Each bubble is a story; bigger and brighter means more outlets carry it."),
                mark("Colour is its tone: green upbeat, red downbeat, grey mixed."),
                mark("Now is on the right, earlier on the left."),
            ], mark("Stories come from the outlets' own feeds and Google News every 10 minutes; one story is one event, however many outlets carry it."),
                ("ripples", None), None),
            ("yours", mark("Your assets"), [
                mark("Your positions and watchlist sit beside the pond."),
                mark("Tap one and gold lines run to its stories."),
                mark("For you: how much of your money the news touched, and each asset's tone."),
            ], mark("Settings → Ripples keeps your list in a fixed order or lets it reorder as you move through time."), ("ripples", ".rpyou"), "r2-your-assets"),
            ("find", mark("Finding stories"), [
                mark("Search by asset, outlet, topic or words, separated by commas."),
                mark("Press the bell beside the search to be alerted to new matches."),
            ], mark("Same kind means either one; different kinds mean both: \"BTC, ETH, CNBC\" shows BTC or ETH stories from CNBC."), ("ripples", ".rpsbox"), "r3-finding-stories"),
            ("replay", mark("Replay"), [
                mark("Drag the pond to go back up to 7 days."),
                mark("Replay plays a past day at the speed you choose."),
            ], mark("Back to now returns to the live pond."), ("ripples", ".rpreplay"), "r4-replay"),
        ],
    },
    "lattice": {
        "lead": mark("Canvas is your research workspace: build your own readings and Yes/No checks, scan your watchlist with them, and test them on history."),
        "open": "canvas/groups", "video": "v1-canvas",
        "tabs": [
            ("groups", mark("Signal Groups"), [
                mark("Combine signals into one score from −100 to +100."),
                mark("Give it labels with simple rules, for example Bullish at +30 or more."),
                mark("Trend, Stretch and Flow are starter Groups you can copy."),
            ], mark("Drag signals in, or tap + on a phone. Each signal can count towards the score, be used only in the rules, or be shown alongside."),
                ("canvas/groups", None), "v2-groups"),
            ("sets", mark("Signal Sets"), [
                mark("A Yes/No check: the lines that must all hold."),
                mark("For example: Trend is Bullish, and RSI is below 70."),
                mark("Study this Set: what followed its Yes days on history."),
            ], mark("Unknown means something needed is missing; it's never turned into Yes or No."), ("canvas/sets", None), "v3-sets"),
            ("radar", mark("Radar Scan"), [
                mark("Run a Set over your watchlist, now or on a schedule."),
                mark("Alerts when an asset turns Yes."),
                mark("Visualize History shows every Yes day as green bands on the chart."),
            ], mark("Drop assets or groups (Whole Watchlist, All crypto, All equities) onto a scan."), ("canvas/radar", None), "v4-radar"),
            ("funnels", mark("Funnels"), [
                mark("A funnel narrows a market down in stages, from the long timeframe to the hour. What's left are the Candidates."),
                mark("Each stage checks a Set; only the survivors go on. It reruns every hour."),
                mark("Ready-made funnels for trends, dips, rallies, tops and bottoms; fast ones (⚡) for day traders."),
                mark("On Watchlists, switch a funnel list to Funnel to see it drawn stage by stage."),
            ], mark("A Candidate matches your conditions. It is not a recommendation to trade."), ("canvas/funnels", None), "v5-funnels"),
            ("soundings", mark("Soundings"), [
                mark("Tests which conditions held up on history across many assets."),
                mark("The rules are fixed before a run, never loosened after."),
            ], mark("When nothing held up, it says so and lists the closest misses."), ("canvas/soundings", None), "v6-soundings"),
        ],
    },
    "funnels": {
        "lead": mark("A funnel narrows a market down in stages, by itself, from the long timeframe to the hour. What's left are the Candidates."),
        "open": "canvas/funnels", "video": "v5-funnels",
        "tabs": [
            ("how", mark("How it works"), [
                mark("Start from a pool, such as the top coins or the S&P 500."),
                mark("Each stage checks a Set; only the survivors go on to the next."),
                mark("It runs every hour and keeps the list current."),
            ], mark("A Candidate matches your conditions. It is not a recommendation to trade."), ("canvas/funnels", None), None),
            ("ready", mark("Ready-made funnels"), [
                mark("Trend, dip or rally entry, and top or bottom warnings."),
                mark("Fast funnels (⚡) for day traders: 4-hour, 1-hour and 15-minute stages."),
                mark("Open one, change it, save it as your own."),
            ], mark("Fast funnels check the top 100 coins every 15 minutes."), ("snapshot", 'section:has-text("Your funnels")'), None),
            ("view", mark("The funnel view"), [
                mark("On Watchlists, switch a funnel list to Funnel to see it drawn stage by stage."),
                mark("Click a band to chart its assets."),
                mark("Each asset's page says when it reached its place."),
            ], mark("A check more than two hours overdue is marked, so an old answer can't pass for a current one."), ("signals/crypto", None), None),
        ],
    },
    "journal": {
        "lead": mark("The Journal holds your trading day: the morning plan, your trades and an evening check-in, with weekly reviews."),
        "open": "journal", "video": "j1-journal",
        "tabs": [
            ("day", mark("Daily log"), [
                mark("Each day's video, Morning Outlook and Passage Plan."),
                mark("Chart today's course: a few points to keep to."),
                mark("Check in that evening: your mood, a few tags and a line about the day."),
            ], mark("Days you don't trade are days off; they never count against you."), ("journal/day", None), "j2-daily-log"),
            ("trades", mark("Trade log"), [
                mark("Connect eToro, Binance, Coinbase or Kraken with a read-only API key, and your trades arrive by themselves."),
                mark("The key can only read: MarketNavi can never place, change or close a trade. It is stored encrypted."),
                mark("Give each trade a purpose and a plan (take-profit, stop and how long to hold), and see it against that plan."),
            ], mark("Copied trades are left out, as they follow someone else's decisions. MarketNavi will never ask for a key by email or message."), ("journal/trades", None), "j3-trade-log"),
            ("review", mark("Overview and Review"), [
                mark("How your weeks and months are going, on the days you trade."),
                mark("A review each week and month, from your own numbers."),
                mark("It describes; it never tells you what to do."),
            ], mark("Carry a point from a review into today's course with one tap."), ("journal", None), None),
        ],
    },
    # ⛵ Trade (24 Dec 2026): being tested, admins only for now
    "trade": {
        "lead": mark("Trade plans a trade on an asset, sends it to eToro and looks after it. It is being tested: admins only, on the eToro demo."),
        "open": "trade", "video": None,
        "tabs": [
            ("ticket", mark("The ticket"), [
                mark("Pick Swing or Long-term, long or short, and up to 5 entry orders; drag any level on the chart."),
                mark("Every order is sent with a safety exit (eToro's Stop Loss). Take profit 1 is twice the risk away for swing trades; long-term trades only trail."),
                mark("Size comes from the risk you choose on the ticket (about 0.5%, 1% or 2% of your account), within your total risk limits."),
            ], mark("A safety exit isn't guaranteed: prices can jump past it."), ("trade", None), None),
            ("manage", mark("Orders and positions"), [
                mark("Orders waiting to fill show as steps: cancel one step, or all of them after a confirm."),
                mark("Your positions, newest first: move the safety exit closer, set a take profit, or close all or part."),
                mark("A change shows at once while eToro applies it, and goes back with a note if eToro doesn't."),
            ], mark("You get a note when waiting orders look stale: after 5 days (5 trading days for shares, 4 weeks long-term), or a close one daily range past the first order."), ("trade", None), None),
            ("settings", mark("Settings › Trading"), [
                mark("Move my safety exit automatically (Flotilla plans, eToro demo): after each close, closer behind the best close, never further away; for swing trades, from take profit 1."),
                mark("If a close is already past it, the position is closed, only if eToro's price agrees: crypto at once, shares at the next open."),
                mark("At take profit 1 (swing trades): take a third, take it all, or take none and trail it all."),
            ], mark("This follows standard risk practice: it limits what a trade can cost you; it doesn't make trades win. Not advice."), ("settings/trading", None), None),
        ],
    },
    "alerts": {
        "lead": mark("Alerts tell you when something you care about changes: a reading, a scan, a funnel or the news."),
        "open": "alerts", "video": "g4-search-alerts-help",
        "tabs": [
            ("kinds", mark("Kinds of alert"), [
                mark("Readings: when a Trend reading crosses a colour border you choose."),
                mark("Scans and funnels: when an asset turns Yes or becomes a Candidate."),
                mark("News: your assets in the news, coverage spikes and saved searches."),
            ], mark("A new colour counts only once it holds at the next daily close, so a one-day wobble never alerts."), ("alerts", None), None),
            ("where", mark("Where they arrive"), [
                mark("The bell at the top, in the app."),
                mark("Push notifications and email, if you switch them on."),
                mark("A sound while the app is open, if you choose one."),
            ], mark("Browsers only allow sound after you have clicked once on the page."), ("settings/alerts", 'section.sgroup:has-text("Notifications on this device")'), None),
            ("settings", mark("Choosing them"), [
                mark("Settings → Alerts & email: each kind on or off."),
                mark("Which borders, which news, how often."),
            ], mark("A saved search stays quiet for 3 hours after an alert."), ("settings/alerts", 'section.sgroup:has-text("Reading alerts")'), None),
        ],
    },
    "social": {
        "lead": mark("Social opens on the right of every page: members' comments and the chat."),
        "open": "snapshot", "video": "u1-social",
        "tabs": [
            ("social", mark("Social"), [
                mark("Comments on sentiment scores, newest first."),
                mark("Chat with everyone, your communities, or one person privately."),
                mark("Your social score grows with each thumbs up from others."),
            ], mark("Open it with the arrow on the right edge; Pin keeps it open beside the page."), ("snapshot", "aside.sidepanel.open", 'button.panelbtn:has-text("Social")'), None),
        ],
    },
}

# The AI Navigator, its own topic (10 Dec 2026): it was hidden inside Social.
TOPICS["navigator"] = {
    "lead": mark("The AI Navigator answers questions about MarketNavi: what a reading means, where to find something, or how to test an idea."),
    "open": "snapshot", "video": "u2-navigator",
    "tabs": [
        ("ask", mark("Asking"), [
            mark("Open it with the Navigator button at the top right of any page."),
            mark("Or type a question in Search (Ctrl K) and choose Ask the AI Navigator."),
            mark("It knows which page you're on, so a short \"why?\" is about what you see."),
        ], mark("Your recent questions are kept on this device; open one again, or forget them."), ("tides", "aside.sidepanel.open", 'button.panelbtn:has-text("Navigator")', "aside.sidepanel.open .sptabs button.nav"), None),
        ("can", mark("What it can do"), [
            mark("Explain an asset's readings, the Tides and the calendar, from the app's own figures."),
            mark("Check which of your Sets say Yes on an asset, or draft a new Set from an idea."),
            mark("Open the training video that shows the answer."),
        ], mark("It describes conditions; it never gives buy or sell calls. There is a daily limit on questions."), ("tides", ".tnote"), "u2-navigator"),
    ],
}
ORDER = ["start", "snapshot", "signals", "asset", "chart", "sentiment", "tides", "ripples", "lattice",
         "journal", "trade", "alerts", "social", "navigator"]
TITLES = {"navigator": (mark("✨ AI Navigator"), "sparkles"), "snapshot": (mark("📷 Snapshot"), "camera"), "asset": (mark("🔎 An asset's page"), "search")}
NO_FULL_GUIDE = {"start"}
# Funnels live on the Canvas page, so their Help is the Canvas topic's Funnels tab; the old Funnels guide joins Canvas's full guide.
MERGED = {"lattice": ["funnels"]}
