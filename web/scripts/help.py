"""📖 Help and guides for the new app, in every language: web/public/help/<code>.json, written before each build.

The topic texts are the classic app's own (its _render_help_guides, now in help_guides.py, read without running it), with their
translations, so the two apps explain things in the same words. "Start here" is written for the new app (below).
Each file is {"topics": [{"key", "title", "icon", "blocks": [markdown…]}], "videos": [series…]}.
"""
import ast
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import i18n  # noqa: E402
from i18n import mark  # noqa: E402

START = [mark("""**MarketNavi reads current market conditions for the crypto and equities you follow.** Each asset gets three
technical readings (Trend, Stretch and Flow), a news sentiment score, and tools to look closer. It is a research
tool, not financial advice: the readings describe conditions now, and none has been shown to predict which way
price goes next.

**One scale for every score.** All of them run from **-100 to +100**: 0 is neutral or mixed, above 0 is up or
positive, below 0 is down or negative, and the further from 0, the stronger. They measure different things, so
they are never added together.

**Finding your way**
- **Snapshot** is where the day starts: the daily video, the Morning Outlook and your Passage Plan, the
  Tides card, what changed since your last visit, your funnels and the main markets.
- **Watchlists** lists your watchlist (or a funnel's assets) with the readings you choose; click a name to open it.
- An **asset page** has the chart (Simple, Technical or Pro, with every indicator and the drawing tools), the
  readings, your Sets, the news, derivatives, conditions, your own activity and the community's comments.
- **Tides** is the macro picture; **Canvas** is your research workspace (Signal Groups, Signal Sets, Radar Scan
  and Funnels); the **Journal** holds your trading day: the Daily log (each day's video, Outlook and Passage Plan,
  today's course, your trades that day and the check-in), the Trade log of your own trades, and a Review.
- Search (Ctrl K) finds any asset, page or topic. **Social** and the **Navigator** open on the right; pin the panel
  to keep it beside the page on a wide screen. The bell shows your alerts; the gear opens Settings.
"""), mark("""**Your settings** are saved on your account and follow you to any device: language, day or night, your
watchlists, alerts and emails, the AI you prefer, and who can message you. Hover an icon or a reading for what
it means."""), mark("**Also worth knowing**\n- **Ripples** (top menu) shows the market news as it lands, linked to your positions and watchlist, with news alerts and a search.\n- The **Pro chart** and **Ripples** can pop out into a window of their own, for a second screen.\n- The whole app has a **day and a night** look (Settings → Display & language), and alerts can play a **sound** while the app is open (Settings → Alerts).")]

# 📓 Written for the new app (30 Nov 2026): the Journal topic, and blocks added after the classic texts of a topic.
JOURNAL = [
    mark("**The Journal holds your trading day**, from the morning to the evening, in four tabs:\n"
         "- **Overview**: how your weeks and months are going, counted on the days you trade: trading days journaled, days traded, course kept, trades on a course day, trades with a purpose, trades closed within their plan, a calendar of your days, and your mood beside your trading.\n"
         "- **Daily log**: one day at a time. Each morning starts with the check-in on your last trading day, if it's still to do. Watch the daily video or listen to the Morning Outlook and your Passage Plan, **chart today's course** (a few points to keep to), see the market that day and your trades, then **check in**, that evening or the next morning: your mood, a few tags and a line about the day, typed or said. Days you don't trade are days off: they never count against you, and you can mark any day traded or not. The week strip at the top shows each day, with this week's trading days beside it.\n"
         "- **Trade log**: your own trades from the platforms you connect, with performance, edge, risk and exits, behaviour, open positions and every trade.\n"
         "- **Review**: what stood out in a week or a month."),
    mark("**A trade's purpose and plan.** For each new position, say what it is for (trend, dip, swing, long hold, hedge or punt) and, if you like, a take-profit, a stop, how long you mean to hold it (out by) and how sure you are. The Trade log then shows each trade against its plan: closed within its time, or ran past it (held more than a quarter longer than planned). Copied trades are left out of the Journal, as they follow someone else's decisions."),
    mark("**Reviews** are written for you at the end of each week (Monday morning) and each month (on the 1st), with the last 12 weeks and 6 months filled in. A week or month you didn't trade simply says so. Each shows only what your own numbers hold: trades that ran past their plan, the days you kept your course, how sure you were against how trades went, and tired days. It describes; it never tells you what to do. If you like, carry a point from it into today's course with one tap."),
    mark("**Your waypoints in the Passage Plan.** Each morning's Passage Plan includes **Your waypoints** from your Journal: yesterday's closed trades and how each ended against its plan; open positions past or near their out-by day, within a normal day's move of their take-profit or stop, or whose purpose the readings now run against; and positions with no purpose yet. It ends with the day's to-do: the check-in on your last trading day if it's still to do, then today's course. Money results appear only in the written plan, never in the spoken one. Switch it off in Settings → Logbook & podcasts."),
]
NEW_TOOLS = mark("**Where the classic tools are in the new app**\n"
             "- **Readings → Last 30 days** (the Signal matrix): the daily close, then Trend, Stretch, Flow, the news sentiment and your own Groups and Sets on the same dates, with how closely each lined up with the move that followed over the next 1, 3 or 7 days.\n"
             "- **Readings → Evidence**: the long-run test of the Trend reading on this asset, a plain verdict first and the figures under it.\n"
             "- **Earnings & options** (stocks): the earnings dates, options positioning (put/call ratios, call and put walls, gamma by strike and the gamma flip), Max pain and short interest.\n"
             "- **Derivatives** (crypto) links to CoinGlass's own liquidation heatmap under \"Where liquidations cluster\".\n"
             "- **Your own score**: on a sentiment reading's Community tab, and on Market sentiment, press Disagree and give the score you would have given. Members' average and spread show beside MarketNavi's.")
EXTRA = {
    "signals": [mark("**Watchlists** (the page in the top menu) shows your watchlist, or a dynamic funnel's assets, for crypto or equities, and remembers which you chose last. Sentiment, Trend, Stretch and Flow show as colour-coded pills: click the sentiment pill for the asset's News, or a reading for its breakdown.")],
    "chart": [mark("**In the new app** the chart has three styles, picked above it: **Simple**, **Technical** (moving averages, Bollinger bands, RSI, MACD, Sonar and News sentiment) and **Pro** (every indicator, Sonar and its markers, chart shapes and the drawing tools). In Pro, drag the bar under the chart to make the whole chart taller or shorter, and drag the lines between the lower panels to share the space between them."), mark("**Pop out the Pro chart** with the button beside the chart styles. It opens in a window of its own, signed in already, for a second monitor, with a full-screen button. While **Follow the main window** is on, it switches to whichever asset you open in the main window. On the Technical chart, ⟳ resets the view and → jumps to the latest candle."), NEW_TOOLS],
    "sentiment": [mark("**Over time and at a glance**\n"
                       "- Sentiment, and the Trend, Stretch and Flow readings, show as **colour-coded pills**: deep red through amber to deep green, stronger the further from 0.\n"
                       "- **Sentiment over time** on an asset's News tab and on Market sentiment: one point a day (the day's last score), with the price faintly behind; hollow dots mark days with thin news. Choose 1M, 3M or All, and point at a day for its score, articles and price.\n"
                       "- A small **7-day line** beside the sentiment pill on the Snapshot's market cards and in the Watchlists tables shows whether the sentiment is improving or worsening.\n"
                       "- The Technical and Pro charts can add a **News sentiment** panel with the asset's sentiment and its market's.\n"
                       "- The Journal's Daily log shows each asset's sentiment on that day.\n"
                       "Scores have been kept since 3 November 2026, so the history grows each day."), mark("**Ripples** shows the news itself as it lands, with each story's tone and the tone of the news on each of your assets. See the Ripples topic.")],
    "alerts": [mark("**News alerts (Ripples)**, each switched on or off in Settings → Alerts:\n- **Your assets in the news**: a new story two or more outlets carry names one of your positions or watchlist assets (at most once every 6 hours for each asset).\n- **Coverage spike**: one of your assets gets at least 4 stories in 2 hours, and at least 3 times its usual coverage.\n- **Tone turning**: the news on one of your assets swings clearly upbeat or downbeat (the last 6 hours against the 6 before).\n- **Big stories**: a story six or more outlets pick up within 3 hours, whatever it names.\n- **Topic exposure**: one topic in the day's news is tied to a quarter or more of your open money.\n- **Moved with no news**: one of your positions moved hard on its last daily close, and no story names it.\nYou get at most 4 news alerts an hour; any more come together in one note. Tapping one opens Ripples, searched for what it is about."), mark("**Saved searches.** In Ripples, search, then press the bell beside the search box (up to five searches). Every 10 minutes, the stories first seen in the last half hour are checked against each search, the same way the page does it: same kind, either one; different kinds, both. Any story counts, even one a single outlet carries, and assets are also spotted by name in stories the AI hasn't read yet. One new match is enough for an alert, which shows the headline and how many more matched. In Settings → Alerts you can make a search wait for 3 or 5 matches within 2 hours instead. After an alert, that search stays quiet for 3 hours; matches in that time are not saved up for later."), mark("**Sounds.** Settings → Alerts → Sounds plays a short sound when an alert arrives while MarketNavi is open in a browser tab. Pick one each for news alerts, reading alerts and other alerts (Ting, Chime, Drop, Pop or Bell), with a button to hear it. Browsers only allow sound after you have clicked once on the page. On a phone, or with the app closed, alerts arrive as notifications with the device's own sound.")],
    "funnels": [mark("**The funnel view.** On Watchlists, in Dynamic funnel, switch from **Table** to **Funnel** to see the funnel drawn top to bottom: the pool, each stage, then Candidates, with the assets' logos in each band. Click a band and its assets are charted beside it: the first large with daily candles, a thin strip for each of the rest, with green bands on the days the funnel's daily stage said Yes. Click a strip, or a logo in the funnel, to put that asset on top. Your choice of Table or Funnel is remembered for each market."), mark("**Every moment is spelled out, in your own time.** On an asset's Sets & funnels tab, each funnel says when the asset reached its place (\"Candidate since Fri 5 Dec, 04:00\"), the close each stage was checked at, when each began holding, and when the next check is (or that the market is closed until then). A check that is more than two hours overdue is marked, so an old answer can't pass for a current one. A Candidate or Flagged asset also gets a chart on the funnel's last timeframe with that moment marked and the price then against now; the funnel view marks it on its large chart too.")],
    "lattice": [mark("**When Soundings finds nothing.** A run can find no condition that held up, as for equity rises. The tab then says how many were tested and why none passed, and lists the closest misses, marked as not passing. The rules are fixed before a run and never loosened after seeing its result.")],
    "social": [mark("**Your social score** grows by 10 points for every thumbs up someone else gives your comments, replies and posts (your own don't count). Taking a thumbs up back takes the 10 points away again.")],
}

TRADE = [  # ⛵ written for the new app (24 Dec 2026; trader review): the Trade topic. Being tested, admins only for now
    mark("**Trade plans a trade on an asset, sends it, and looks after it.** It is being tested and is open to admins only for now; orders go to the eToro demo. Pick how you sail at the top: **Bareboat**, where you type every number and nothing is suggested, or **Flotilla**, where the ticket is filled in from MarketNavi's standard set-ups and you change any number. **Autopilot** is George's page: what you hold on your connected platforms and how strong the case for each is; his own trade ideas come later, and so does **Fully Fledged Skipper**."),
    mark("**The ticket**\n- **Style**: Swing (days to weeks) or Long-term (weeks to months). Long or short.\n- **Entry**: 1 order at one price, or a ladder of 2 to 5, placed by the daily move or by Fibonacci levels. Drag any level on the chart.\n- **Safety exit** (eToro's Stop Loss): just past the deepest order, or past the last swing (swing trades); 3 weekly ranges from your average entry (long-term). On eToro, crypto safety exits sit at least 10% from each order's price. Every order is sent with a safety exit. A safety exit isn't guaranteed: prices can jump past it.\n- **Take profit 1**: twice the risk away for swing trades. Long-term trades have no take profit 1; they only trail.\n- **Size**: Cautious 0.5%, Balanced 1% or Adventurous 2%: about what you lose if every order fills and the safety exits fill at their price, costs included. It is less if the 20% cap or a big event cuts the size. Limits: at most 5% of the account at risk across open trades and waiting orders, 3% across crypto, and 20% of the account in any one position."),
    mark("**Review and send.** The review shows each order, the total, the loss if the safety exits fill, and costs. If you already have orders waiting on the asset, a line says they stay as they are; the new plan is sent on its own. When you take a third at take profit 1, each order goes to eToro as two parts: one closes by itself there, the other stays open and trails (an order under $30 goes whole, without take profit 1)."),
    mark("**Orders waiting to fill** shows each step with its parts. **Cancel step** cancels both parts; **Cancel all** (with a confirm) cancels every waiting order on the asset. You get a note suggesting you cancel waiting orders when they look stale (after 5 days for crypto or 5 trading days for shares, 4 weeks for long-term trades, or after a close more than one daily range past the first order, a weekly range for long-term), and when a part closes at its safety exit or take profit 1 while orders still wait."),
    mark("**Your positions** lists what you hold, newest first, with the day each opened. Move the safety exit closer (🛡), set or change the take profit (🎯), or close all or part (✕); on the chart, drag a position's level. A change shows at once with a small grey spinner while eToro applies it. If eToro hasn't applied it after 40 seconds, the row goes back to what eToro has and a note says what didn't happen. While a row is waiting, its buttons are greyed."),
    mark("**Settings › Trading**\n- **Move my safety exit automatically** (eToro demo, on unless you switch it off). Swing trades: from take profit 1, once no orders are still waiting, after each daily close, to 2.5 daily ranges behind the best close so far, never behind your average entry plus costs. Long-term trades: after each weekly close, to 3 weekly ranges behind; your first safety exit stays until the trail passes your entry. Only ever closer, never further away. If a close is already past where it should be, the position is closed, only if eToro's own price agrees: crypto straight away, shares at the next open, at whatever price they open at. Long-term trades are also closed when a weekly close crosses the 10-month average. You get a note each time. If you widen or remove a safety exit yourself, it stops moving it, and stops closing the position for you, on that plan. It covers Flotilla plans sent from 23 Dec 2026 on, never Bareboat ones; switching it off stops it on every plan at once.\n- **At take profit 1** (swing trades): take a third (the default), take it all, or take none and trail it all. The three pictures show each."),
    mark("**What it is and isn't.** The ticket follows standard trading practice: size by risk, every order sent with a safety exit, a cap on total risk, some profit taken, the rest trailed. That limits what one trade, or a run of losers, can cost you; it doesn't make a trade win. None of MarketNavi's Sets showed an edge on returns when tested (24 Dec 2026); that isn't proof they have none. Nothing here is advice."),
]

RIPPLES = [  # 🌊 written for the new app (4 Dec 2026): the Ripples topic
    mark("**Ripples shows the market news as it lands**, as a live pond: every story we read in the last hours, flowing from now on the right to earlier on the left. It is in the top menu, between Tides and Canvas. Stories come from the outlets' own feeds and from Google News every 10 minutes, and one story is one event, however many outlets carry it."),
    mark("**Reading the pond**\n- Each **bubble** is a story, on its rail: Crypto, Stocks, or Markets & policy. The **bigger and brighter** it is, the more outlets carry it.\n- **Colour** is the story's tone: green upbeat, red downbeat, grey mixed. AI reads every story two or more outlets carry (it also names the assets and topics, and writes a short summary when three or more carry it). Until then a story takes a rough tone from its headline's words, shown with a **dashed** edge.\n- **Heat** is the glow under busy stories; the Heat button turns it on and off.\n- The rows at the bottom are the **assets and topics** in the news, each at the middle of its stories in time. Faint lines tie each one to its stories, and **dashed arcs** join stories about the same event.\n- On the left: **your positions and watchlist**, with how many stories name each in the time on screen."),
    mark("**Touching it**\n- **Tap a story**: a ripple runs out from it, and the stories linked to it light up as it reaches them. Small bubbles fan out for each outlet that carried it; tap one to read that outlet's article.\n- **Tap an asset or a topic**, in the rows or in your positions and watchlist: everything else dims, and gold lines run from your list to its stories.\n- **Drag** the pond left or right, with a finger or the mouse (or Shift and the mouse wheel), to go back in time, up to 7 days. **Back to now** returns.\n- **Replay** plays a past day at the speed you choose, with a slider to move through it.\n- A new story of substance (two or more outlets) ripples as it lands."),
    mark("**Narrowing it down**\n- **All, Crypto, Stocks, Markets & policy** show one rail or all of them. **Positions** and **Watchlist** can be added on top, either or both, to keep only the stories that name your assets.\n- The **search** box takes anything, separated by commas. Each entry becomes a chip that says what it was taken as: an **asset** (BTC, Apple), an **outlet** (CNBC), a **topic** (Inflation) or **words** to find in headlines. Entries of the same kind mean either one, and different kinds mean both: \"BTC, ETH, CNBC\" shows BTC or ETH stories from CNBC. Everything else fades to a ghost.\n- Suggestions offer only what is in view, with how many stories match. The search is kept in the page's address, so a bookmark or a pop-out window opens with it. Esc clears it."),
    mark("**Under the pond**\n- **For you** (fold it open or shut; it stays as you left it): how many of your open positions and watchlist assets the news touched; how much of your open money sits in assets tied to one topic; tiles for the asset most covered, most downbeat, most upbeat and changing fastest; and a bar for each of your assets showing the tone of its news from downbeat to upbeat, with an arrow when it is turning (the later half of the time on screen against the earlier half).\n- Below it, the **articles** on the left (every story in view, or the picked asset's, with outlet, date and time) and **the one you pick** on the right: its summary, assets, linked stories, and every outlet that reported it, each with a link. Drag the divider to share the width between them.\nEverything here is described from the news; none of it is advice."),
    mark("**Your way**\n- The **pop-out** button opens Ripples in a window of its own, for a second screen, filling the window's height.\n- Ripples follows the app's **day or night** look.\n- **Settings → Ripples**: keep your positions and watchlist in a fixed order (the ones in the news first, set when the page opens) or let them reorder as you move through time; hide the quiet ones; choose how bold the ripples are and how far the heat haze spreads.\n- **Settings → Alerts** has the news alerts that Ripples drives (see the Alerts topic)."),
]

TABS = [  # (key, the classic tab's variable, title, icon)
    ("start", "tab_start", mark("🚀 Start here"), "rocket"),         # the classic tab names (the page drops the emoji)
    ("signals", "tab_scores", mark("📈 Watchlists"), "trending-up"),
    ("chart", "tab_chart", mark("📊 Chart & tools"), "chart-column"),
    ("sentiment", "tab_sentiment", mark("📰 Sentiment"), "newspaper"),
    ("tides", "tab_tides", "🌊 Tides", "waves-horizontal"),
    ("ripples", None, mark("📡 Ripples"), "radio"),
    ("journal", None, mark("📓 Journal"), "book-open"),
    ("trade", None, mark("⛵ Trade"), "ship"),
    ("lattice", "tab_lattice", mark("⛵ Canvas & Radar"), "sailboat"),
    ("funnels", "tab_funnels", mark("🔻 Funnels"), "funnel"),
    ("alerts", "tab_alerts", mark("🔔 Alerts"), "bell"),
    ("social", "tab_social", mark("💬 Social"), "message-circle"),
]


# Paragraphs of the classic texts that describe the classic layout, replaced for the new app (topic, block, paragraph):
# the rest of each block stays the classic app's own words and translations.
NEW_APP = {
    ("lattice", 0, 0): mark("""**Canvas** is the research workspace, a page of its own in the bar at the top. Pick a part from its tabs:
Signal Groups, Signal Sets, Radar Scan, Funnels and Soundings; hover a tab for what it does. Anything it draws on a
chart (such as Visualize History) shows right there in Canvas. Like the rest of the app, it describes conditions;
nothing in it is a forecast or advice."""),
    ("sentiment", 0, 2): mark("""**Where it shows**
- **Market sentiment – Crypto / Stocks** (from the Snapshot or Search): the whole market, from headlines plus
  public readings (central banks, the dollar and yields, Fear & Greed, market breadth and more).
- The **News** tab of each asset's page: the headlines for that asset, newest first, each with its score and a
  one-line summary, plus Positive and Negative paragraphs.
- The **Sentiment** column in the tables."""),
}


def new_app(code: str, key: str, blocks: list) -> list:
    """The classic blocks with NEW_APP's paragraphs swapped in (only when the paragraphs line up as expected)."""
    out = list(blocks)
    with i18n.using(code):
        for (k, b, para), text in NEW_APP.items():
            if k != key or b >= len(out):
                continue
            parts = out[b].strip().split("\n\n")
            if para < len(parts):
                parts[para] = i18n.t(text)
                out[b] = "\n\n".join(parts)
    return out


def classic_blocks() -> dict:
    """{tab variable: [(text, kwargs-name or None)]}: the t("…") texts each classic help tab shows, in order."""
    tree = ast.parse(open(os.path.join(ROOT, "help_guides.py"), encoding="utf-8").read())
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_render_help_guides")
    out = {}
    for w in [n for n in fn.body if isinstance(n, ast.With)]:
        tab = w.items[0].context_expr.id
        blocks = []
        for n in ast.walk(w):
            if not (isinstance(n, ast.Call) and getattr(n.func, "attr", None) in ("markdown", "caption") and n.args):
                continue
            a = n.args[0]
            # The classic site's video headings ("🎬 Worked examples", ...) name videos the new app doesn't have; its
            # own videos are listed from training_videos.APP_SERIES (7 Dec 2026).
            if isinstance(a, ast.Call) and a.args and isinstance(a.args[0], ast.Constant) \
                    and str(a.args[0].value).startswith("**🎬"):
                continue
            if isinstance(a, ast.Call) and getattr(a.func, "id", None) == "t" and a.args:
                x = a.args[0]
                if isinstance(x, ast.Constant) and isinstance(x.value, str):
                    blocks.append((x.value, a.keywords[0].arg if a.keywords else None))
                elif isinstance(x, ast.Attribute) and x.attr == "EXPLAINER":
                    blocks.append(("@EXPLAINER", None))
            elif isinstance(a, ast.Name) and a.id == "SENTIMENT_METHOD":
                blocks.append(("@SENTIMENT_METHOD", None))
            elif isinstance(a, ast.BinOp) and "Current | Family" in ast.unparse(a):
                blocks.append(("@CURRENTS", None))
        out[tab] = blocks
    return out


def _sentiment_method() -> str:
    tree = ast.parse(open(os.path.join(ROOT, "help_guides.py"), encoding="utf-8").read())
    for n in tree.body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "SENTIMENT_METHOD":
            # An f-string of fixed numbers, evaluated with the few names it uses (it is English in both apps).
            import news_filter
            import sentiment

            names = {"news_filter": news_filter, "MACRO_MOODS": sentiment.MACRO_MOODS,
                     "MIN_SCORED_SHARE": getattr(sentiment, "MIN_SCORED_SHARE", None), "int": int}
            return eval(compile(ast.Expression(n.value), "help_guides.py", "eval"), names)   # noqa: S307
    return ""


def new_app_paths(text: str) -> str:
    """The classic app's menu path to the alert settings (the bell → Configure Alert Rules) as the new app has it
    (Settings → Alerts & email), in the language being written (4 Dec 2026)."""
    import re

    t = i18n.t
    where = f"{t('Settings')} → {t('Alerts & email')}"
    return re.sub(rf"(?:{re.escape(t('Notifications'))}|🔔)\s*→\s*{re.escape(t('Configure Alert Rules'))}", where, text)


def topics(code: str, blocks: dict) -> list:
    import signals_view
    import tides as td

    out = []
    with i18n.using(code):
        t = i18n.t
        for key, var, title, icon in TABS:
            if key == "start":
                texts = [t(x) for x in START]
            elif key == "journal":
                texts = [t(x) for x in JOURNAL]
            elif key == "ripples":
                texts = [t(x) for x in RIPPLES]
            elif key == "trade":
                texts = [t(x) for x in TRADE]
            else:
                texts = []
                for text, kw in blocks.get(var, []):
                    if text == "@EXPLAINER":
                        texts.append(t(signals_view.EXPLAINER))
                    elif text == "@SENTIMENT_METHOD":
                        try:
                            texts.append(_sentiment_method())
                        except Exception:
                            pass
                    elif text == "@CURRENTS":
                        texts.append(t("| Current | Family | What it measures | Votes in the Tide |") + "\n|---|---|---|---|\n" + "\n".join(
                            f"| {c['icon']} **{t(c['name'])}** | {td.FAMILIES[c['family']][2]} {t(td.FAMILIES[c['family']][0])} "
                            f"| {t(c['measures']).replace('|', '/')} | {t('✅ yes') if c['weight'] else t('shown only')} |"
                            for c in td.SPEC.values()))
                    elif kw == "fam":
                        fam = ", ".join(f"{t(name)} {weight:.0%}" for name, weight, _icon in td.FAMILIES.values())
                        texts.append(t(text, fam=fam))
                    elif kw is None:
                        texts.append(t(text))
            out.append({"key": key, "title": t(title), "icon": icon,
                        "blocks": [new_app_paths(b) for b in new_app(code, key, texts)] + [t(x) for x in EXTRA.get(key, [])]})
    return out


def videos() -> list:
    import training_videos as tv

    return [{"key": k, "name": name, "videos": [{"slug": s, "title": title, "length": length, "url": tv.BASE_URL + s + ".mp4"}
                                                for s, title, length in vids]} for k, (name, vids) in tv.APP_SERIES.items()]


def main() -> None:
    out_dir = os.path.join(ROOT, "web", "public", "help")
    os.makedirs(out_dir, exist_ok=True)
    blocks = classic_blocks()
    vids = videos()
    codes = ["en"] + [x["code"] for x in i18n.LANGUAGES if x.get("status") == "live" and x["code"] != "en"]
    for code in codes:
        with open(os.path.join(out_dir, f"{code}.json"), "w", encoding="utf-8") as fh:
            json.dump({"topics": topics_v2(code, topics(code, blocks)), "videos": vids}, fh, ensure_ascii=False)
    with open(os.path.join(out_dir, "shots.json"), "w", encoding="utf-8") as fh:     # for video/help_shots.js
        json.dump(shots(), fh, ensure_ascii=False, indent=1)
    print("help written for", len(codes), "languages")


def shots() -> dict:
    """{shot id: {page, sel, click}}: each tab's screenshot, taken by video/help_shots.js (day and night, desktop and phone)."""
    import help_topics as ht

    return {f"{key}_{tab[0]}": {"page": tab[4][0], "sel": tab[4][1], "click": list(tab[4][2:])}
            for key in ht.ORDER if key != "trade" for tab in ht.TOPICS[key]["tabs"]}  # Trade: admins only until it opens


def topics_v2(code: str, old: list) -> list:
    """Help v2 (10 Dec 2026): each topic's lead, video and tabs (help_topics.py), in the topics' new order, with the old
    long text kept as the topic's full guide ("blocks")."""
    import help_topics as ht

    by_key = {x["key"]: x for x in old}
    out = []
    with i18n.using(code):
        t = i18n.t
        for key in ht.ORDER:
            spec = ht.TOPICS[key]
            base = by_key.get(key) or {"key": key, "title": t(ht.TITLES[key][0]), "icon": ht.TITLES[key][1], "blocks": []}
            for other in ht.MERGED.get(key, []):         # e.g. the old Funnels guide, now under Canvas
                if other in by_key:
                    base = {**base, "blocks": list(base.get("blocks") or []) + list(by_key[other].get("blocks") or [])}
            if key in ht.NO_FULL_GUIDE:                   # its tabs say it all; the old text would only repeat them
                base = {**base, "blocks": []}
            out.append({**base, "lead": t(spec["lead"]), "open": spec["open"], "video": spec["video"],
                        "tabs": [{"key": k, "title": t(title), "points": [t(p) for p in points], "more": t(more),
                                  "shot": f"{key}_{k}", "video": video}
                                 for k, title, points, more, _shot, video in spec["tabs"]]})
    return out


if __name__ == "__main__":
    main()
