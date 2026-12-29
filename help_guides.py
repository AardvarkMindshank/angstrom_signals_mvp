"""📖 The Help and guides texts (moved from the classic app's app.py, 12 Dec 2026, when the classic app was retired).

This file is DATA, read without running it: web/scripts/help.py builds the new app's Help pages from it, advisor.py
gives it to the AI Advisor, and i18n_check.py finds its t("…") texts for translation. The function below is the classic
app's _render_help_guides exactly as it was; it is never called (Streamlit is not imported here).
"""
# flake8: noqa
# fmt: off

SENTIMENT_METHOD = f"""
Every step below is the same for every account and every asset. Nothing is weighted by hand.

**1. Finding the news**
- An **asset** is searched on Google News twice, by its name and by its ticker (for example *Ethereum
  cryptocurrency* and *ETH cryptocurrency*), over the last 7 days. The two result lists are merged.
- A **market** (crypto or stocks) is searched with one fixed set of words: *{MACRO_MOODS[0]["query"]}* and
  *{MACRO_MOODS[1]["query"]}*.

**2. Cleaning the list.** Headlines are removed, in this order, when they are:
- **Promotional or filler**: presales, airdrops, price predictions, prediction-market listings, live-chart pages,
  paid press-release wires and automated "fund raises its stake" filing notices.
- **Out of date**: no publication date, older than {news_filter.MAX_AGE_DAYS} days, or dated in the future.
- **Off topic** (assets only): the headline must name the asset or its ticker. The ticker must appear as a
  whole word in capitals, and a short form of the name needs its capital letter, so *stocks near record highs*
  is not counted as news about NEAR.
- **The same story again**: when two headlines share at least {int(news_filter.SAME_EVENT_SIMILARITY * 100)}% of their
  meaningful words (or one is almost contained in the other), only the newest is kept. It notes how many other
  outlets carried the story, so wide coverage of one event cannot outvote different news.
- **One publisher too often**: at most {news_filter.PER_SOURCE_MAX} headlines from any one publisher.

The {8} newest headlines left are scored.

**3. Scoring each headline**
- An AI model (xAI's Grok; the model used is recorded with every score) scores each headline on its own,
  and writes one sentence on it. The model answers on 0 to 100 (50 = mixed), the scale it handles most
  reliably; the site shows every score as -100 to +100 (the model's score minus 50, doubled), so 0 = mixed. It also writes a short summary and the Positive and Negative paragraphs. It is told to use only what
  the headlines say and to add no facts of its own.
- Its reply is checked before use. A score outside the model's 0 to 100 is thrown away, not rounded into range. A reply
  that scores fewer than {int(MIN_SCORED_SHARE * 100)}% of the headlines is rejected and the next model is asked.
- A headline already scored at an earlier update keeps that score (when the same model scored it), so the
  same story is not scored differently from one update to the next. For an asset, if none of the headlines
  has changed, the earlier result is reused without asking the model again.

**4. The score**
- **Asset sentiment** is the plain average of its headline scores, each headline counting once.
- **Market sentiment** is the plain average of its headline scores and its public readings (central banks,
  the dollar and yields, Fear & Greed, market breadth and others), each counting once. The model scores each
  public reading from the figure itself. Hover the market score to see the news and readings averages apart.

**5. How much to trust it**
- **⚠️ thin news** appears when the headlines cover fewer than {news_filter.COVERAGE_OK_EVENTS} separate stories
  or come from fewer than {news_filter.COVERAGE_OK_SOURCES} publishers.
- The **agreement strip** shows every headline's score; *split* means the average hides two camps.
- Sentiment describes how recent news reads. It has not been shown to predict prices.
- What is stored is the model's 0 to 100 score; the conversion to -100 to +100 happens only on screen and in
  emails, so the history is unaffected.

**6. What is kept.** Each update is stored permanently with its time, score, the model, the coverage and the
headlines it used (each headline is stored once and recognised again by its title and publisher). This lets
sentiment be followed over time. Community takes (👍 👎 and your own score) are kept apart and never change the score.
"""


def _render_help_guides() -> None:
    """📖 Help and guides: the tabs. Drawn in the sidebar, or alone in its own window (?view=help_guides)."""
    (
        tab_start, tab_scores, tab_chart, tab_sentiment, tab_tides, tab_lattice, tab_funnels, tab_alerts, tab_social,
        tab_layout,
    ) = st.tabs([t(x) for x in (
        i18n.mark("🚀 Start here"), i18n.mark("📈 Signals"), i18n.mark("📊 Chart & tools"), i18n.mark("📰 Sentiment"),
        "🌊 Tides", i18n.mark("⛵ Canvas & Radar"), "🔻 Funnels", i18n.mark("🔔 Alerts"), i18n.mark("💬 Social"),
        i18n.mark("🧭 Layout & settings"),
    )])

    with tab_start:
        st.markdown(t("""
**MarketNavi reads current market conditions for the crypto and stocks on your watchlists.**
Each asset gets three technical readings (📈 Trend, 🎯 Stretch, 🔊 Flow), a 📰 news sentiment score, and
tools to look closer. It is a research tool, not financial advice. The readings and sentiment describe
conditions now; none has been shown to predict which way price goes next.

**One scale for every score.** All of them run from **-100 to +100**: 0 is neutral or mixed, above 0 is up
or positive, below 0 is down or negative, and the further from 0, the stronger. Each keeps its own icon,
because they measure different things and are never added together.

**A quick tour**
1. **Snapshot** opens with 🌍 **Markets**: the major indices, VIX, the US 10-year yield, the dollar,
   gold, oil and crypto totals, each with the change since the previous daily close and a 30-day line (a green dot means that exchange is
   open; hover a card for what it measures). Under it: the 🌊 **Tides line** (tide, sea state and the next big
   event; click it for the Tides panel), 🔻 **your funnels** (Candidates, Flagged, the stage counts and what came in
   or left since your last visit; click one to open its table), and 📈📉 the **highest and lowest Trend** in
   your own watchlist, whatever your tables show. Then *What changed*: Trend readings that crossed a colour border you
   alert on, and the biggest Trend moves, each with the reading before and now, the price and the change since the previous daily close, a 7-day line, and
   badges for 📅 earnings within two weeks, 📰 headline sentiment and 🎯 how close it is to an alert line.
2. **Crypto Signals** and **Equity Signals** list your watchlists, strongest Trend first. The reading columns are
   the Groups and Sets you choose with the column icon in the table header (📈 Trend, 🎯 Stretch and 🔊 Flow to start). Click a name to open it
   on the chart.
   The asset's 📰 Market sentiment sits under these tables (in the wide layout, in the left column under the
   market sentiments).
3. **Interactive Chart** shows the asset with the indicators you pick. Underneath sit 🔍 Why these readings,
   Max pain, Leverage & liquidations and Signal matrix, all for that asset.
4. **Notifications**, in the sidebar, holds your alerts and their settings.
5. The arrow on the right edge opens **Social signals and chat**.
6. **⛵ Canvas** (preview), right under the chart, is your research workspace: build your own readings
   and rules from the same signals, scan your watchlist with them in **Radar**, now or on a schedule with alerts,
   and study what followed a Set's Yes in the past. See the ⛵ Canvas & Radar tab.
7. **✨ AI**, the handle on the right edge just under the social arrow, slides out the AI Navigator on every page:
   ask where things are, how to use them or what a reading means, or get step-by-step help building and testing
   an idea. Paste a screenshot (Ctrl+V), drop one on the panel or tap 🖼 to add one, and ask what you're looking at.
   It links the right training video when there is one. It knows the whole app, your watchlist, Groups, Sets and
   funnels, today's Tides readings and the asset you have selected, so you can ask it anything. The conversation
   stays when you close the panel. It explains; you do the clicks.
8. **🌊 Tides** is the macro layer: twelve currents (rates, the dollar, inflation, gold, fear, copper
   against gold, oil, credit, equities against bonds, crypto rotation), each scored against its own last 5 years.
   Together they give the **Tide** (coming in = risk-supportive, slack = mixed, going out = risk-defensive; a change
   counts after 5 daily closes) and, separately, the **Sea state** (calm to storm = low to extreme volatility).
   Headwind or tailwind is shown per market. Rocks ahead marks a major scheduled release (Fed, CPI, jobs) in the
   24 hours before it: an event is near, not a forecast. The waves show each current over time
   (3M to 2Y), with past Fed, CPI and jobs dates as dashed lines. The **✨ AI** panel answers questions about the
   currents from the readings; **Today's AI Passage Plan** (in Snapshot and the Logbook) charts
   today's conditions, the week's events and the winds for your own watchlist and funnels, with things to watch:
   one plan a day, kept in your logbook. Descriptions, never buy or sell calls.
"""))
        st.markdown(t("**🎬 Training videos**: short videos with captions, about a minute or two each. Each opens in "
                    "its own window beside the app; Back, Next and Start move through a series, and 📌 Keep on top "
                    "floats the video above your other windows while you follow along."))
        _training.all_links(st, key="start")
        if st.button(t("🚀 Show the getting-started checklist"), key="onboarding_show_again",
                     help=t("Brings back the checklist at the top of the page.")):
            _onboarding.show_again(prefs.get("settings") or {}, save_account_settings)
            st.rerun()

        def _band_row(title, bands):
            st.markdown(title)
            bands = list(reversed(bands))       # negative on the left, positive on the right, like a number line
            for column, (name, span, color, background) in zip(st.columns(len(bands)), bands):
                column.markdown(
                    f"<div style='background:{background};color:{color};border-radius:8px;padding:12px 14px;'>"
                    f"<div style='font-size:0.8rem;font-weight:600;'>{name}</div>"
                    f"<div style='font-size:1.2rem;font-weight:700;line-height:1.2;'>{span}</div></div>",
                    unsafe_allow_html=True,
                )

        _band_row(t("**📈 Trend · 🎯 Stretch · 🔊 Flow**"), [
            ("Strongly up", "+50 and above", *reading_tone(60)[:2]),
            ("Up", "+20 to +49", *reading_tone(30)[:2]),
            ("Mixed", "-19 to +19", *reading_tone(0)[:2]),
            ("Down", "-49 to -20", *reading_tone(-30)[:2]),
            ("Strongly down", "-50 and below", *reading_tone(-60)[:2]),
        ])
        _s = SENTIMENT_SHOWN_STEPS
        _band_row("**📰 Sentiment**", [
            ("Strongly positive", f"{_s['strong_up']:+d} and above", *sentiment_tone(sentiment_stored(_s["strong_up"]))[:2]),
            ("Positive", f"{_s['up']:+d} to {_s['strong_up'] - 1:+d}", *sentiment_tone(sentiment_stored(_s["up"]))[:2]),
            ("Mixed", f"{_s['mixed']:+d} to {_s['up'] - 1:+d}", *sentiment_tone(sentiment_stored(0))[:2]),
            ("Negative", f"{_s['down']:+d} to {_s['mixed'] - 1:+d}", *sentiment_tone(sentiment_stored(_s["down"]))[:2]),
            ("Strongly negative", f"{_s['down'] - 1:+d} and below", *sentiment_tone(sentiment_stored(_s["down"] - 2))[:2]),
        ])
        st.caption(
            t("Both use the same five shades, here and in the emails, but each keeps its own lines: sentiment's "
            "categories are the ones it has always had, converted to the -100 to +100 scale, so a mildly positive "
            "news reading is not held to the technical readings' bar. Indicators with their own well-known scale "
            "keep it so they match other sites: RSI and Stochastic (0 to 100) on the chart, and Fear & Greed "
            "(0 to 100) in market sentiment.")
        )

    with tab_scores:
        st.markdown(t(signals_view.EXPLAINER))
        st.markdown(t("""
**The tables**
- Click a column title to sort. Hover any reading to read it; click it to open **🔍 Why these readings** for
  that asset at that column, part by part.
- The **column icon**, in the row above the column titles, chooses which Groups and Sets the tables show (yours,
  and the ones provided by MarketNavi) and their order (↑ ↓).
  The icons beside each name say what it looks at (📈 trend, 🎯 momentum or stretch, 🔊 volume, 🧱 support,
  resistance or structure, 🌊 volatility or regime, 🔭 another asset, 💬 news, 🏦 positioning or flows).
  Fold the Groups or the Sets sideways with ◂ in their first column title: folded Groups show a row of coloured
  dots, one per Group; folded Sets show how many say Yes.
- A Set shows ✓ (Yes: conditions met), ✕ (No: a condition failed) or ? (Unknown: nothing failed, but some data
  is missing). Its hover adds how complete the data was (● complete, ◐ partly missing, ○ none) and what its
  study found: 🔬 not yet studied, ⚖️ no clear difference, 〰️ some difference, not established, 🧭 a consistent
  difference (in the past; never a forecast).
- Columns that read 4-hour or hourly candles are worked out in the background at each close: the hover says when,
  ⏳ means a newer close has passed since, and **—** means the first answer hasn't arrived yet.
- **Extra metrics** (Settings) add 7d %, Market Cap, ATR % (typical daily move) and Vol (volume versus its
  20-day average). Another tick box adds 1d % and 30d %.
- **Watching** shows how many accounts follow the asset. **30-day trend** is a small price line.

**🔻 Dynamic funnel.** Above the crypto and equity tables, switch **My Watchlist** (the assets you picked) to
**Dynamic funnel**: the assets one of your funnels has narrowed down for you, kept up to date every hour. See the
**🔻 Funnels** tab of this guide.

**The asset card** above the chart notes a *pullback inside an uptrend* or a *rally inside a downtrend* when the
provided Sets of those names say Yes, and shows context chips (🌊 daily range, 💪 trend strength, 🧭 regime,
🔈 volume against usual) read from the Regime (ADX), Trend direction, Volatility vs its average and Relative
volume signals. They describe how the asset
is moving, never which way it will go.

**Freshness.** Prices are saved about every 5 minutes and sentiment about every 12 hours, for everyone.
The readings use the last *finished* daily bar (crypto: the UTC day; stocks: after the New York close),
so they change once a day; price, the change since the previous daily close and RSI in the table are live.
"""))

    with tab_chart:
        st.markdown(t("""
**Interactive Chart.** Candles with SMA 20 and 50 and Bollinger Bands, plus volume underneath.
The icon row adds more:
- 📏 SMA 200 · ☁️ Ichimoku cloud · 📡 Sonar · 🛰️ Sonar markers · 🌡️ RSI · 〰️ MACD · 🎚️ Stochastic · 🎛️ Stoch RSI · 🧭 ADX · 📊 OBV
- 🛰️ **Sonar markers** draw a grey band of eight moving averages over the candles, with symbols where something
  happened: 🔺 a trend turn, 🟢 / 🔴 dots (a bigger turn up or down), ❌ red cross, ♦️ red diamond (the wave turned
  down), 🩸 blood diamond (both together) and ⚠️ yellow cross (the wave turned down while already oversold: a warning
  of a sharp flush). On the 📡 Sonar strip, a soft halo marks **snake eyes**: two dots of one colour close
  together (the wave turned, dipped and turned again). Point at a candle to see what its symbols mean, and choose which ones show. The same symbols are
  signals in Canvas, so a Set can ask for one "in the last N candles": the diamonds and the yellow cross are Sonar
  markers, the trend turn, dots and red cross are Two moving averages, and the big pings and snake eyes are WaveTrend (its turns from beyond ±53).
- 📐 **Chart shapes** outline classic shapes found by code: head and shoulders and double tops (red, possible turn
  down), their mirrors, the inverse head and shoulders and double bottoms (green, possible turn up). A dashed outline
  with "?" is still forming; a solid one closed through its neckline (the dashed line), with a short dotted line at
  the usual first target; grey ones failed. Gold ★ marks a golden cross (the 50 average crossing above the 200),
  a slate ★ a death cross. Point at a shape to read about it. The same shapes are Chart shapes signals in Canvas
  ("an inverse head and shoulders confirmed in the last 3 candles"), and the crosses are Two moving averages (SMA 50
  against SMA 200: "a golden cross in the last 10").
- 📡 **Sonar** (a strip between the price chart and volume) reads what is moving under the price, using the
  published open-source formulas: the light-blue and blue **waves** (WaveTrend momentum), the yellow **VWAP** area
  (the gap between the two waves), the green or red **candle pressure** area and the bar along the bottom (candles
  closing above or below their opens; it uses no volume), the magenta **RSI** and the green or red **Stoch RSI**. **Pings** mark the waves turning: a small
  green ping where they cross up (a possible entry), a small red one where they cross down (a possible exit). A
  **big green ping** is a cross up from deep down (−53 or lower), a strong possible entry; a **big red ping** along
  the top is the mirror, a cross down from high up (+53 or higher), a strong possible exit. Readings describe
  momentum; they are not trade calls.
- 🎛️ **Stoch RSI** is set up as on TradingView with K 3, D 3, RSI length 14, Stochastic length 14 and RSI source
  (O + H + L + C)/4: where the RSI sits in its own range over the last 14 candles, 0 to 100. %K is blue, %D orange;
  above 80 the RSI is near the top of its recent range, below 20 near the bottom.
- 🔥 **Liquidation levels** (crypto): estimated prices where leveraged positions would be force-closed,
  red below the price for longs, green above for shorts. Brighter means more money.
- **CoinGlass liquidation heatmap ↗** (crypto), under the icons, opens CoinGlass's own heatmap in a new tab.
- **Overlay** draws RSI, Stochastic, Stoch RSI and ADX on the price chart; **earnings dates** (stocks) mark report days.
- **Rate decisions, CPI and jobs days** draws dashed lines on the big scheduled releases (red Fed, amber CPI, purple
  jobs, as on the 🌊 Tides waves), plus teal lines for the asset's own central bank: a currency pair's two banks
  (EURJPY: ECB and BoJ), a share listed abroad its home bank. The next ones within two weeks appear ahead of the last
  candle with their date. Emergency meetings that weren't on the calendar are not shown. A currency without a bank
  in our table (the Chinese yuan, the Hong Kong dollar) shows the Fed only. Not covered yet: OPEC+ meetings, oil
  stocks and crop reports for commodities, crypto options expiry, and other countries' own inflation and jobs figures.
  On by default; untick it to hide them. Your choice is saved.

- **Show a Set on the chart** colours the background on every past day the Set said Yes (green) or couldn't
  tell (amber), across the whole history. 🕰️ Visualize History in Radar opens the same view.

Your choices are saved on your account.
"""))
        with st.expander(t("Two chart styles: TradingView or Plotly")):
            st.markdown(t("""
Pick the chart style in **⚙️ Settings → Price chart**. Both use the same indicator icons, overlay and
earnings choices, and both save to your account.

**TradingView** (TradingView's free Lightweight Charts library):
- **Zoom** with the mouse wheel or a two-finger pinch; **drag** sideways to go back in time; drag the
  price scale to stretch it and double-click it to reset. ⟲ goes back to the chosen range, ⇥ jumps to
  the newest candle. Where you have zoomed to is kept when you change indicators or the page refreshes.
- ✏️ **Drawing** (top right of the chart) opens the drawing toolbar above the chart: ✋ move the chart, ✏️ pen,
  🖍️ highlighter, 🧽 eraser (tap a drawing to remove it, or drag across several), ╱ trend line, ↗ ray, ━ horizontal
  line (with its price), ┃ vertical line, ⫽ parallel channel (drag the first line, then tap where the parallel one
  goes), ➚ arrow, ▭ box or zone, ◯ circle, ✖ markers (✖ ✔ ★ ▲ ▼ ● ? !), 🔤 text notes, 📐 Fibonacci retracement
  (drag from swing low to swing high; the golden pocket, 0.618 to 0.65, is shaded), 📏 measure (% change and number
  of candles) and 🎯 long / short position (drag from the entry to the stop, then tap the target; it shows the
  risk-to-reward). Pick a colour and a thickness; ↶ undoes, 🗑 clears this asset's drawings (press twice). A
  two-point tool also works tap, tap. Choose ✋ to pan and zoom the chart again.
- Drawings belong to the **asset**, so they show on every candle size, and they're **saved to your account** as you
  draw, so they're there on your other devices too. 👁 hides or shows them.
- 📤 **Share** sends the chart and your drawings to one or more of your communities, with a short note. Members get
  a notification that opens the chart with your drawings on it; **Copy to my drawings** keeps them.
- **Candle size**: 15m · 30m · 1h · 4h · 12h · 1D · 1W · 1Mo (monthly). **Range**: 7D · 1M · 3M · 1Y · All,
  which is where the chart opens. You can still scroll further back. A range marked ⊘ doesn't work with that
  candle size: weekly candles need 3 months or more and monthly ones 1 year or more (fewer candles than that are
  too few to read), and 15- and 30-minute candles only go back about 60 days.
- **Where the candles come from:** crypto from **Binance** (spot, priced in USDT, every candle size Binance's
  own, UTC); a coin Binance doesn't list falls back to Yahoo Finance. Equities come from **Yahoo Finance**. The chart
  names its source underneath. Binance's USDT prices sit about 0.1% from Yahoo's US-dollar prices, which is normal.
- Yahoo keeps 15-minute candles for about 60 days and hourly candles for about 2 years, so longer ranges
  are marked ⊘ for those sizes and the chart says so instead of showing something else.
- **4-hour candles** are built from hourly ones: crypto in fixed UTC blocks (00:00, 04:00, 08:00 ...), shares
  from the market open (US: 09:30 to 13:30 and 13:30 to 16:00 New York time), so a candle never spans the
  overnight gap. This matches TradingView. **Weekly** candles run Monday to Sunday.
- Intraday share candles cover regular trading hours only and show the exchange's own clock; crypto shows UTC.
  Weekends and holidays have no candles, so the chart closes the gap.
- The **newest candle** is drawn faded while it is still forming. The legend shows the last *closed* candle
  until you point at another.
- The indicators are worked out on the candles you are looking at, with the same formulas as the readings,
  so RSI on 1h candles is the hourly RSI. They are for looking only: 📈 Trend, 🎯 Stretch, 🔊 Flow, alerts and the
  evidence always use finished daily bars and do not change with the chart.
- Chart by TradingView Lightweight Charts™ (Apache 2.0 licence; the logo in the corner links to TradingView).

**Plotly** is the original chart: daily candles over the last year, with the drag bar under
it for height. Pinch zoom on an iPad is unreliable with Plotly, which is why the TradingView style was added.
"""))
        st.markdown(t("""

**🔍 Why these readings** has one folded block for each column in the tables. A Group block shows every part
with its own reading in plain words and its share of the score; a Set block shows each line with ✓ or ✕ and
the reason for its answer, with the three status marks (answer, data ●◐○, and its study: 🔬 ⚖️ 〰️ 🧭). The :material/hub:
**Open in Canvas** button in a block shows how it is built (a provided Set opens in Radar, where it is run).
Columns that read 4-hour or hourly candles show their latest answer and when it was worked out.

**🎯 Max pain** (stocks, Bitcoin, Ethereum): the options strike where open contracts would be worth the
least at expiry. It opens on the next expiry after today; one with almost no open contracts says so.
It is not a price target.
A **Max pain** signal (Canvas, under Positioning) lets a Set use it: how far price is from max pain (%),
above / below / at, days to expiry, expiry week, monthly expiry and the put/call ratio. Its history is our
own snapshots (Bitcoin and Ethereum every 4 hours; watched and funnel equities once per trading day), so it
answers Unknown before November 2026 and for coins other than Bitcoin and Ethereum.

**🔥 Leverage & liquidations** (crypto): open interest, funding rate, long/short ratio and the last 24
hours of liquidations, a ladder and table of the estimated liquidation levels with their change since
the last update, and 7 days of hourly charts. Estimated from Coinalyze data, refreshed about hourly.

**▦ Signal matrix** lines up price with each signal over recent weeks, and shows how each one has lined
up with the price change that followed. The evidence view shows the long-run test for this asset.

None of these tools change the technical readings.
"""))

    with tab_sentiment:
        st.markdown(t("""
**What it is.** An AI reads recent headlines and scores each one from -100 (very negative) to +100 (very
positive), with 0 meaning mixed or unclear. The sentiment score is their average. It is separate from the
technical readings and never added to them. The lines between its categories are its own: **positive** from
+6, **strongly positive** from +40, **mixed** between -6 and +5, and the same below zero. The words under a
score (**bullish** coverage from +20, **mildly bullish** from +6, **mixed**, **mildly bearish** from -7,
**bearish** from -21) and the Positive / Mixed / Negative filters in the social panel use the same scale.

**Which headlines count.** Recent news (last 7 days) that is actually about the asset. The same story from
several outlets counts once, no single publisher dominates, and promotional filler is left out.
**⚠️ thin news** beside a score means it rests on too few separate stories or publishers: treat it as a weak
reading. The full method is under *How a sentiment score is built* below.

**Where it shows**
- **Market sentiment – Crypto / Stocks**: the whole market, from headlines plus public readings
  (central banks, the dollar and yields, Fear & Greed, market breadth and more).
- **Market sentiment – asset**, above the chart (in the wide layout, in the left column): the headlines
  for that asset, newest first, each with its score and a one-line summary, plus Positive and Negative
  paragraphs.
- The **Sentiment** column in the tables.

**How much the articles agree.** Beside each sentiment score, a strip shows one dot per article on a
-100 to +100 line, with the average marked. The word says how spread out they are: **agree** (within about
20 points), **mixed** (20 to 40) or **split** (more than 40, so the average hides two camps). Hover it
for the details.

**Your take.** 👍 if you agree, 👎 if you don't, then pick your own score from -100 to +100 and add a short
comment. The **Community** box shows everyone's average; hover the 👎 for how spread out they are.
A new sentiment update clears the takes, because they belonged to the old score.

Sentiment updates about every 12 hours for everyone. The 🕒 line under each sentiment section's title shows
when it was last updated and when the next update is due; prices and the chart (every 5 minutes) have the
same line under the asset's name in the chart section.
"""))
        with st.expander(t("🔬 How a sentiment score is built (full method)")):
            st.markdown(SENTIMENT_METHOD)

    with tab_tides:
        import tides as _td

        _training.link(st, "u1-tides", key="tv_tides_live")
        _training.link(st, "t1-tides", key="tv_tides_01")
        st.markdown(t("""
**🌊 Tides is the macro layer: the big money flows that sit behind every chart.** Rates, the dollar, inflation,
fear, credit and where money is rotating move slowly, but they set the conditions every asset trades in. Tides
reads twelve of them each day and sums them up in sailing words, with the normal trading words beside them.
It describes conditions; it does not time trades and it never says buy or sell.

**The four readings, top of the panel**
- **🌊 The Tide** is the overall direction: **coming in** = *risk-supportive* (conditions help riskier assets
  such as crypto and growth equities), **slack** = *mixed*, **going out** = *risk-defensive* (conditions favour
  caution and safe havens). A new Tide counts only once the readings have pointed that way for **5 daily closes**,
  so it doesn't flip on one noisy day; until then the panel says it is *turning*.
- **⛵ The Sea state** is how rough the water is, separately from its direction: **calm, moderate, rough, stormy**
  = low, normal, high, extreme volatility. It is the rougher of shares and crypto now: how much each
  has moved over the last day and the last five days, against its own long-run normal. A rising tide in a rough sea means a helpful backdrop with big swings.
- **🧭 Winds** apply the currents to each market: a **tailwind** helps that market and direction, a **headwind**
  works against it. Hover a wind for the currents behind it and those pushing the other way.
- **🪨 Rocks ahead** marks scheduled events from the official calendars: 🪨🪨 Fed decisions, CPI (inflation) and
  the jobs report, 🪨 producer prices, 🟥 deadlines (such as a government funding date). The warning shows in the 24
  hours before a major release: an event is near, not a forecast of what it will do.
"""))
        st.markdown(t("**The twelve currents**"))
        # A plain table (not a data grid): it follows the light or dark theme, shows every row without scrolling,
        # and wraps the longer descriptions.
        st.markdown(
            t("| Current | Family | What it measures | Votes in the Tide |") + "\n|---|---|---|---|\n"
            + "\n".join(f"| {c['icon']} **{t(c['name'])}** | {_td.FAMILIES[c['family']][2]} {t(_td.FAMILIES[c['family']][0])} "
                        f"| {t(c['measures']).replace('|', '/')} | {t('✅ yes') if c['weight'] else t('shown only')} |"
                        for c in _td.SPEC.values()))
        fam = ", ".join(f"{icon} {t(name)} {weight:.0%}" for name, weight, icon in _td.FAMILIES.values())
        st.markdown(t("\n**How each current is read** (fixed rules, the same for everyone)\n- **Band**: where today's level sits against its own last 5 years, from 0 to 100: very low (under 20), low,\n  normal, high, very high (80 and over). Glassnode and similar tools use the same idea.\n- **Pull**: its 30-day move against the usual size of such a move. A move bigger than half the usual size is\n  **rising** or **falling**; anything smaller is **flat**, and a flat current is always *neutral*. Whether rising is\n  risk-supportive or risk-defensive depends on the current (rising rates or a rising dollar pull risk down;\n  rising credit appetite pulls it up). The line under each current's name says this in words.\n- **The Tide's score**: each family averages its voting currents, then the families are weighted: {fam}. Above\n  +0.20 is coming in, below -0.20 going out, in between slack. Gold, oil and the yield curve are shown for context\n  but don't vote. Crypto Fear & Greed is shown on its own and never votes.\n\n**The waves** draw each current over time (3 months to 2 years; your choice is saved on your account), with past\nFed decisions, CPI and jobs days as dashed lines, so you can see how a current behaved around an event.\n\n**✨ AI Navigator** (the pull-out on the right edge) and **📜 Today's AI Passage Plan** (in Snapshot and the Logbook). The Navigator answers questions about the currents, the tide and the calendar from these readings only, quoting\nthe reading behind each statement. The Passage Plan charts today's conditions, the week's events, the winds for\nyour own watchlist and funnels, hazards and things to watch, each expectation labelled with what would show it\nright or wrong. One plan a day, kept in your logbook. Facts stay apart from expectations; never buy or sell calls.\n\n**👍 Your take**, beside the daily note: agree or disagree with the Tide's current reading; on 👎 give your own Tide\nscore (−100 going out to +100 coming in), and add a short comment. Tides moves slowly, so takes and comments stay\nuntil the Tide changes to another reading, then start afresh. Comments show in the social panel under 🌊 Tides.\n\n**How often it updates**: a fresh reading every 6 hours (most currents use daily closes, so it changes once a day\nin practice). Event dates come from the official Fed and US Bureau of Labor Statistics schedules.\n\n**Limits**: macro conditions frame risk over weeks; they don't say what any one asset does tomorrow. Nobody has yet\ntested what usually followed each Tide, so treat it as context, not a signal. The 🌊 Tides line in Snapshot\nis the one-glance version.\n", fam=fam))

    with tab_lattice:
        st.markdown(t("""
**Canvas** (preview) is the research workspace right under the chart. Open it and pick a part from
the bar at the top; hover the bar for what each part does. ↗ opens it in its own window, and anything it opens on
a chart (such as Visualize History) shows on the main window's chart. The ✨ AI handle on the right edge opens the Navigator.
Drag the dividers between the library, the editor and the checks to give each more room. Like the rest of the app, it describes
conditions; nothing in it is a forecast or advice.

**Provided by MarketNavi:** the starter Groups, the provided Sets and the built-in alerts sit in a folded
section of that name at the top of each part. To keep only your own, switch off ⚙️ Settings → Show provided
starters and examples (one setting for all three). Hiding changes nothing else: your Groups and Sets built from a
starter keep working, and built-in alerts that are on keep running.

- **Icons** beside every Group and Set say what it looks at, worked out from its ingredients: 📈 trend,
  🎯 momentum or stretch, 🔊 volume, 🧱 support, resistance or structure, 🌊 volatility or regime, 🔭 another asset
  or the wider market, 💬 news sentiment, 🏦 positioning or fund flows. In Radar, tap an icon above the list to show
  only the Sets that use it; tap it again to show all.
- Each provided item has a one-line description and **more…**: what it measures, why traders watch it, and what
  it doesn't prove, and its study mark: **🔬** not yet studied (it describes conditions only), or the study's
  verdict (⚖️ 〰️ 🧭).
- **🔍 Look inside** on a provided Set (in Radar, on its chip or on a scan) shows the Groups and signals it is made
  of, in plain words. **Open in Signal Sets** opens it there as your own copy, to change and save; the provided
  one stays as it is.
- **📡 Sonar oscillators** (signals you can use in Groups and Sets): **WaveTrend** (the momentum
  wave, overbought and oversold, its turns), **Candle pressure** (candles closing above their opens, green, or below,
  red; no volume) and the
  **Stochastic** (on the close, or on OHLC4 as the Sonar uses it). They use the published open-source defaults; every
  setting can be changed with ⚙.
- **Divergence** (a signal of its own): regular and hidden divergence between price swings and RSI, MACD or
  WaveTrend (chosen with ⚙); counted across timeframes in the provided divergence Groups.
- The provided Sets include *Pullback in an uptrend*, *Rally in a downtrend*, *Trend alignment* (daily and
  weekly), *Breakout with volume*, *Volatility squeeze*, *Oversold in a range*, *Near support in a range*,
  *Bitcoin trend filter* and *Overextended*. Any of them can also be a column in the tables.
- **🔻 Funnels** (the part after Radar Scan): build and change funnels that narrow a market down in stages, from
  the longest timeframe to the hour. See the **🔻 Funnels** tab of this guide.
"""))
        _training.link(st, "01-angstrom-lattice-at-a-glance", key="tv_lat_01")
        _training.link(st, "02-signals", key="tv_lat_02")
        st.markdown(t("""
**🧩 Signal Groups: your own reading.** Combine signals into one score from -100 to +100, then give it labels.
- Start from a starter Group (📈 Trend, 🎯 Stretch, 🔊 Flow and the other provided Groups; the
  dashboard's three readings *are* the first three) or a new one. Drag signals in, or tap **+** on a phone or
  tablet.
- Each signal is **Score** (counts towards the score), **Condition** (used only in the rules), **Levels**
  (price levels for later strategies) or **Context** (shown alongside, changes nothing).
- **Rules** give the labels, checked top to bottom: the first that matches wins (for example *Bullish* when the
  score is at least +30). **Otherwise** is the label when none match; **Unknown** when a rule can't be checked
  because a reading is missing.
- **Confirmations and vetoes** (optional): a confirmation is reported as met or not met; a veto that fires turns
  every label into *Vetoed*.
- **Checks** say what blocks saving (⛔) and what is only a warning (⚠️). The description is written
  automatically. Save as a new Group, or as a new version of yours; earlier versions stay as they were. Names
  must be unique among yours. **✏️ Rename** changes the name everywhere at once; **🗑 Delete** removes every version,
  only when nothing else uses it.
"""))
        _training.link(st, "03-signal-groups", key="tv_lat_03")
        st.markdown(t("""
**🗂️ Signal Sets: a Yes / No decision.** Combine saved Groups and single signals, then write the lines that must
hold, for example *Trend is Bullish* and *RSI is below 70*.
- **Answer:** Yes (every line holds), No (at least one fails, even if other data is missing) or Unknown (nothing
  fails, but something needed is missing). Unknown is never turned into Yes or No.
- Each line can read a **📌 fixed asset**, for example *Trend on COIN is Bullish* while the Set runs on each crypto
  being scanned. Both are read at the same moment.
- Lines can test single signals directly, including **Regime (ADX)** (trending, ranging, transitional),
  **Relative volume** (times the usual volume) and the **nearest support or resistance** (its distance in % or in
  typical daily moves).
- **+ ⏭ THEN box** adds an order in time: **1 · First** (lines that held on an earlier daily close), **2 · Then,
  within** N closes (lines that hold now), and an optional **3 · Cancel if** (a reading after First that cancels
  it). The Set says Yes when Then holds today and First held within the last N closes. At most 2 THEN boxes; First
  and Then on the same close don't count (use ordinary lines for "both at once").
- A Set needs a decision before Radar can scan it. Saving, versions, ✏️ Rename and 🗑 Delete work as for Groups.
- **🔬 What followed:** press **Study this Set** to see what happened after it turned Yes in the past (Sep 2014 to
  Oct 2024, on every studied coin and equity), against comparable ordinary days. The verdict is one of *Too few to
  judge*, *No clear difference*, *Some difference, not established* or *Consistent difference*. Under it: coins and
  equities on their own, the three periods side by side, and asset by asset with a luck check (with many assets,
  some always look unusual by chance, so an unusual asset is a place to look closer, not proof). Past patterns
  before costs, never a forecast.
"""))
        _training.link(st, "04-signal-sets", key="tv_lat_04")
        st.markdown(t("""
**📡 Radar Scan: scan your watchlist.** Your saved scans, each a Set plus its assets, schedule and alerts.
- **Start a scan:** drag a saved Set onto the board, or tap **+**. It starts on your whole watchlist and runs
  only when you press ▶. **🔍 Look inside** shows the Set a scan uses; **⧉ Duplicate** copies the scan (same
  Set) for other assets, a schedule or alerts.
- **Assets:** drop single assets, or the groups that follow your watchlist (**Whole Watchlist**, **All crypto**,
  **All equities**), onto a scan; remove one with ×. Adding **All crypto** takes in the single coins already there (likewise
  **All equities**), and adding anything replaces a lone **Whole Watchlist**.
- **Results** list each asset's answer with its data mark (● complete, ◐ partly missing, ○ none) and the line
  that decided it, with the Set's study mark beside the title (🔬 not yet studied). A Set with a THEN box shows
  **⏭ N** beside a No when the first step was seen and the next can still come within N closes (*Armed*: not a
  match yet).
- **🕰️ Visualize History** shows the scan's Set on every past day for each asset, as bands on a chart under the
  scans; tap an asset to open it on the main chart.
- **Each scan's row** shows the Yes / No / ? counts from its last scheduled run, a dot per recent run (green had a
  Yes, orange all No, grey mostly Unknown, red ring failed) and when it runs next. Click the arrow, or **Expand
  all**, for the details.
- **▶ Run now** checks up to 40 assets on the latest finished candles (one run every 20 seconds). **⏪ Past
  moment** rebuilds what was known at a date and time you choose, from today's data providers (a
  reconstruction, not a record of what was shown then). **⏸ Pause**, **⧉ Duplicate**, and **✕ Delete** (press
  twice).
- **Runs:** only when you press ▶, or at each 4-hour, daily or weekly close, or at set times in your time zone.
  At most **5 scheduled scans**; paused and Play-only scans don't count. Each run uses only finished candles.
- **Alerts:** Instant (app and email), Daily digest, App only, or Off; for when an asset **turns Yes** (on by
  default), **turns No**, or when a run **can't run** properly. An asset alerts once when it turns Yes and not
  again until it has said No. **Snooze** one asset on one scan for 1, 3 or 7 days. Resuming a paused scan is
  quiet: its first run records the answers without alerting.
- **"vN available"** appears when you have saved a newer version of the scan's Set; tap it to switch. Until
  then the scan keeps the version it was saved with.
"""))
        _training.link(st, "05-prism-scan", key="tv_lat_05")
        st.markdown(t("**🎬 Worked examples**: one recognisable setup each, built and scanned from start to finish."))
        for _slug in ("w1-trend-with-volume", "w2-overextended-rally", "w3-breakout-with-volume", "w4-breakout-fading"):
            _training.link(st, _slug, key=f"tv_lat_{_slug}")
        st.markdown(t("**🎬 Reading the evidence**: the Sets MarketNavi provides, a Set's answer on every past "
                    "day, and what usually followed its Yes."))
        for _slug in ("06-provided-library", "07-visualize-history", "08-what-followed"):
            _training.link(st, _slug, key=f"tv_lat_{_slug}")
        st.markdown(t("""
**Coming next:** a Set score and counting (*at least 2 of these 4*). **🛣️ Strategies** (later): tracking your own
plans from a Set or THEN box, with entries, exits and ladders.
"""))

    with tab_funnels:
        _training.link(st, "f1-funnels", key="tv_funnels_01")
        _training.link(st, "d5-first-funnel", key="tv_funnels_own")
        _training.link(st, "u4-dynamic-funnel", key="tv_funnels_dynamic")
        st.markdown(t("""
**🔻 Funnels narrow a market down in stages, by themselves.** A funnel starts from a pool (the top coins, or the
S&P 500), checks every asset against a first Set on a long timeframe, then checks only the survivors against the
next Set on a shorter timeframe, and so on down to the hour. What's left at the bottom are the **Candidates**.
It runs every hour and keeps the list current; you don't press anything.

A Candidate means an asset matches your selected conditions. It is not a recommendation to trade. Each provided
Set was tested once (24 Dec 2026, on 2021 to 29 Oct 2024) and none showed an edge on its own, so a funnel is a screen:
it selects what fits each step, and promises nothing about what follows. Each Set's card says what its test showed.

**Words you'll see**
- **Stage**: one step of the funnel, a Set checked at each close of its timeframe (for example *every 4 hours*).
- **When it's checked**: every hour, a few minutes after the hour. Saving, restarting or resuming a funnel also
  starts a check of that funnel straight away, so it fills in within a few minutes instead of at the next hour.
- **🚩 Flagged**: every stage holds but the last: on the shortlist, waiting for the entry conditions.
- **✅ Candidate**: every stage holds, including the last.
- **❔ Pending**: data was missing at the last check. A pending asset never moves up or alerts; after three
  missing checks in a row it drops back.
- **Fails twice to leave**: an asset joins a stage on its first Yes, but leaves only after two No answers in a row,
  so it doesn't flicker in and out near a line. The last stage (the entry) is the exception: one No ends it, so a
  Candidate always means the entry conditions hold now. When an earlier stage stops holding, the later ones drop at
  once.
- **Not checked**: an asset that hasn't reached a stage is never counted as a No there.

**Provided funnels and your own** (the same idea as provided Groups and Sets)
- MarketNavi provides four: **Trend crypto longs ▲**, **Trend crypto shorts ▼**, **Trend equity longs ▲** and
  **Trend equity shorts ▼**. They can't be changed or deleted. To use one, press **Make my own copy**: your copy
  runs for your account, with its own places and alerts. Longs and shorts are separate funnels.
- **Crypto:** daily trend (wide) → daily WaveTrend turn → 12-hour → 4-hour (the shortlist) → 1-hour entry.
  **Equities:** weekly → daily → 4-hour →
  1-hour entry (equities trade 6½ hours a day, so a 12-hour candle would just be the daily one).
- The trend stages ask for **EMA 20 above EMA 50** (below, for shorts). The **daily** stage also asks for
  **WaveTrend** (the 📡 Sonar momentum wave) to have turned up from oversold within the last 5 days and
  still be rising (for shorts: turned down from overbought, still falling): a pullback inside the trend whose
  momentum has turned back. Funnels made before 11 Nov used the Stochastic for this; ⚙️ Funnels → *Update to the
  latest ready-made version* switches yours over. The **1-hour entry** is a pullback setup:
  the candle came back to the EMA 20 and closed on the trend's side (or crossed back), momentum agrees, and volume
  is at least 0.7 times usual. Each stage's Set is a provided Set you can open in Canvas or Radar.
- Your copy is labelled *Your copy of a provided funnel* until you change it, then *Customised*; one built from
  your own Sets is *My funnel*. Changed funnels are not reviewed or tested by MarketNavi.

**On the tables: Dynamic funnel**
- Above the crypto or equity table, switch **My Watchlist** to **Dynamic funnel** (your choice is saved). Each of
  that market's funnels is one row.
- The **stage chips** show how many assets hold each stage, then 🚩 Flagged and ✅ Candidates. Click a chip to show
  that stage's assets in the table, and +n marks Candidates new since your last visit.
- The **Stage** column: ▲ long or ▼ short, then 👁 first stage, 🔷 second, 📋 shortlist, 🚩 or ✅. **Hover it** for
  each stage's last answer and when it was checked, where the candles come from, and (equities) earnings within
  two weeks.
- The table shows the 30 largest by market cap at the chosen stage. **➕** after an asset's name adds it to My
  Watchlist.
- **Open candidates in chart** (beside the line that says what is showing) shows the 12 largest the
  Visualize History way: one large chart on top, a thin row for each underneath, with the daily stage drawn as
  green bands. Tap a row to put it on top, then **Open on the main price chart**. 3Y, 10Y and All open one after
  another as the older years are worked out.

**Changing a funnel: Canvas → 🔻 Funnels**
- The picker lists your funnels, then the provided ones (marked *provided*, read-only).
- For yours: the **name**, **direction**, the **leave rule** (two No closes in a row, or the first No) and
  **alerts**. Pause and resume a funnel from its row on the Dynamic funnel page.
- **Pool:** all eligible, or the top 50 / 100 / 200 / 500 by market cap; a minimum traded a day; or **only my
  watchlist**.
- **Stages:** each stage's **Set** (any provided Set or one of yours) and when it's **checked** (each
  15 minutes to each week); add, remove or move stages (3 to 5). The stage's timeframe sets *when* it's checked;
  the Set's readings keep their own timeframes. To change a threshold, edit a copy of the Set in Signal Sets, then
  pick it here. **⬆ Upgrade** appears when a stage's Set has a newer version.
- Warnings appear for odd but allowed choices (stages not running from longest to shortest); mistakes block saving
  (fewer than 3 stages, a Set without a Yes/No decision, a 12-hour stage on equities).
- Nothing changes until **Save and activate**, which first says what a save will reset. Changing the stages or the
  pool starts every asset again from the pool, **quietly**: the first run sets the places without alerts for
  everything that already qualifies (switch on *…including the first run* if you want them).
- **Duplicate** makes a copy to experiment with; **Delete** removes your funnel (never a provided one). At most 6.

**The pools**
- **Crypto:** the top 500 coins by market cap, without stablecoins, wrapped, staked, bridged or gold tokens,
  tokenised shares or funds, and other exchanges' own tokens. Candles come from **Binance** spot (at least about
  $250k traded a day, no hours without trades, 200 days of history). A real coin Binance doesn't list comes from
  **Yahoo Finance** if it trades at least $1M a day across exchanges with complete hourly candles. Rebuilt daily.
- **Equities:** the **S&P 500**: price at least $5, at least about $20M traded a day, about 3 years of history (for
  the weekly stage), from Yahoo Finance. Checked at New York closes only; weekends and market holidays are skipped,
  and the 4-hour candles run from the open (09:30–13:30 and 13:30–16:00).
- An asset that drops out of the pool is recorded as *left the pool*, never as failing a stage, and never alerts.

**Alerts and the daily summary**
- One note per hourly run, only when assets **newly** become Candidates; an asset alerts again only after it has
  left and come back. Click the note to see its Candidates in the table.
- Each funnel's *Alert me on new Candidates* decides for that funnel; **🔔 → Configure Alert Rules → 🔻 Funnel
  alerts** switches them all off or on.
- New Candidates get a fresh news-sentiment reading, kept up to date while they stay Candidates.
- The **📬 daily summary** email can include **🔻 Your funnels today**: each funnel's Candidates (largest first),
  how many are Flagged, and the stage counts.

**Behind the scenes:** each Set's answer for an asset at a close is worked out once and shared by every funnel
that checks the same Set, so funnels stay quick as more people use them.
"""))

    with tab_alerts:
        _training.link(st, "u5-alerts", key="tv_alerts_01")
        st.markdown(t("""
**Setting up** (Notifications → Configure Alert Rules)
- 📈 **Trend alerts** (on by default): an alert when an asset's Trend reading crosses one of the colour borders
  you tick, the same borders the tables colour by (−50, −20, +20, +50). Each reading shows its five colour boxes,
  from strongly bearish to strongly bullish, with ▲ (rises past) and ▼ (falls past) on each border, plus
  **Flips** for a jump from one side straight to the other. Ticked to start: leaving neutral either way, getting
  strongly bullish or bearish, and flips.
- A new colour counts once it **holds at the next daily close**, so a one-day wobble across a border never
  alerts. Readings use finished daily bars, checked once at each daily close: crypto at 00:10 UTC, equities 10
  minutes after the New York close on weekdays.
- 🎯 **Stretch alerts** and 🔊 **Flow alerts** (off until you switch them on): the same boxes for the Stretch
  reading (ticked to start: getting strongly stretched and easing back from it) and the Flow reading (leaving
  neutral and flips). Switching one on notes the current colours quietly; only new crossings alert.
- 🌐 **Market sentiment alerts**: the same for the crypto or stock market sentiment (default ±30), for the
  markets you trade. Updated about every 12 hours.
- **Emails**: ⚡ **Instant** (one email per alert, straight away) and/or 📬 **Daily alerts summary** (one
  email a day at your chosen hour and time zone). Each alert shows the price, the asset's sentiment and its
  market's sentiment.
- 📱 **Phone and desktop notifications**: every notification (alerts, funnel Candidates, shared charts, community
  news) can also pop up on your phone or computer, within a few minutes. Turn them on **per device** with 🔔 under
  Notifications, and use 📨 to send yourself a test. On an **iPhone or iPad**, first add MarketNavi to your Home Screen
  (Safari → Share → **Add to Home Screen**, iOS 16.4 or later), open it from the new icon and turn them on there.
  On a computer or Android phone they work straight from the browser, and Chrome and Edge also offer to install
  MarketNavi as an app (the install icon in the address bar).
- 📋 **Include watchlist summary** (under the daily summary, on by default): adds a colour-coded look at your
  watchlist with price, the change since the previous daily close, the Trend, Stretch and Flow readings and sentiment for your strongest
  and weakest Trends. With it on,
  the email comes every day; with it off, only on days with alerts.

- 🔻 **Include funnels summary** (under the daily summary, on by default): each of your funnels with its
  Candidates now (largest first), how many are Flagged, and the stage counts. It's sent on days a funnel has
  Candidates.

- 📡 **Radar scan alerts** are set on each scan in **Canvas → Radar Scan**: instant, in the daily
  summary (its own *Radar scans* section), in the app only, or off. See the ⛵ Canvas & Radar tab.

- 🔻 **Funnel alerts**: a note when assets newly become Candidates in one of your funnels (one per hourly run;
  a new or changed funnel starts quietly). Off stops them for every funnel; on, each funnel's own *Alert me on new
  Candidates* in Canvas → Funnels decides. Click a note to see its Candidates in the table.

- 🔬 **Study finished**: when a *What followed* study you started is ready (or couldn't finish), a note arrives
  here. Click it to open that Set in Signal Sets, with the study.

**No repeats on a wobble.** After an alert, the same one can only fire again once the score has moved 20 points
back (for example back to +30 after a +50 alert) and then crosses again. This applies to every alert.

**The Alert Feed**
- It collects every kind of alert: your watchlist's Trend, Stretch and Flow lines, market sentiment, Radar scan
  matches, 🔻 funnel Candidates and 🔬 finished studies.
- Unread alerts sit at the top. Click one to open it: an asset opens on the chart, a market alert opens
  that market's sentiment, a funnel note shows its Candidates in the table, a study note opens its Set. Clicking marks it read.
- ✅ marks all as read · 🧹 clears read alerts · 🗑️ clears all. Group invites stay until you answer them.

**Built-in Radar scans.** The Trend, Stretch and Flow alerts are six built-in scans in ⛵ Canvas →
Radar Scan (*Trend turns up*, *Trend turns down*, and so on), listed under 🔔 Built-in alerts there. They work like
your own scans, on the same readings as the dashboard, and don't count towards your 5 scheduled scans.

**Always on.** Alerts are checked in the background, whether or not this page is open. Emails go only
to your account's address; the digest also lists market sentiment and your strongest and weakest assets.
"""))

    with tab_social:
        _training.link(st, "u3-social", key="tv_social_01")
        st.markdown(t("""
**Open it** with the arrow on the right edge, or a 💬 speech balloon. Drag its left edge to resize,
drag the bar in the middle to split it, and 📌 **Pin** keeps it open while you use the page.

**Social signals** (top): comments on sentiment scores, newest first, kept for 12 hours with their
replies. Filter by Positive / Negative / Mixed, by asset or watchlist, and by person: Me, your communities,
or your ⭐ favourites.

**General chat** (bottom): choose who you're talking to in **Person**: 🌐 everyone (public), one of your 👥
communities (only its members see it), or one person 🔒 (private, just the two of you). Click a name, or use
🔍 Find a person, to start a private chat. The line above the box always says who a message goes to, and a reply
stays with its thread. Enter posts; Shift+Enter adds a line. In 👤 Account → Private messages, choose who can
message you privately.

**On any note**: 👍 / 👎 · ↩ reply · ⭐ add the person to favourites · 👥 invite them to a community ·
🚩 report a comment that breaks the socials policy · 🚫 block the person · 🗑️ delete your own note.

**Search**, at the top, filters both halves by words, names or assets.
"""))

    with tab_layout:
        st.markdown(t("""
**Sections.** Every section folds open or shut from its header. **Open all** and **Collapse all** sit
by the page title. Each section's ↗ opens it in its own window, which follows the asset you pick. **📖 Help and
guides** has one too: open it beside the app and read while you work.

**Layout.** ▢ stacks everything in one column; the wide layout puts the tables on top, then the chart and
⛵ Canvas across the full width, then market sentiment on the left and the chart's tools on the right.
Drag the line between the columns to resize.

**Windows of their own.** 🎬 Training videos open in a small window beside the app, so they never cover what you're
working on; opening another reuses the same window. In Chrome, Edge or Safari, 📌 Keep on top floats a video above
every other window. On Windows, the free PowerToys *Always on Top* (Windows + Ctrl + T) keeps any window on top. On a
phone they open as tabs. The ✨ AI Navigator slides out from the right edge instead, on every page.

**Chart height.** Drag the small bar under the chart up or down to make the price chart shorter or taller
(the panels below keep their size). Your height is saved to your account. Double-click the bar to reset.

**Settings** (sidebar)
- **I trade cryptos / equities / both** hides the markets you don't trade.
- **Watchlists** add or remove assets; **Account** holds your name, picture and bio.
- **Feedback** sends us an issue or an idea.

**❓ Explain mode** (Settings → Help): while it is on, tapping or clicking anything with an explanation shows
it instead of doing it. Without it, on a phone or tablet, a tap on an icon or reading shows what it means, and a
long press explains a button without pressing it.

**Canvas** works on a phone too: tap **+** where a computer would drag. Changes inside it redraw
only that section.

**Saved on your account**: layout, open sections, chart choices, alert settings, the social
panel, the asset on the chart, and your Groups, Sets and Radar Scans. They come back on any device.

**Keep me signed in** (at login) remembers you on this device for 30 days. Logging out forgets it.

**🤖 AI choices** (Settings): pick which AI answers as your ✨ AI Navigator and writes your Passage Plan (Claude
by default; others when they are switched on). The 📰 news summaries and sentiment scores are shared by everyone, so
the admin picks that AI for the whole app; Settings shows which one is used.
"""))
