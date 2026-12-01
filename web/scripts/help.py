"""📖 Help and guides for the new app, in every language: web/public/help/<code>.json, written before each build.

The topic texts are the classic app's own (its _render_help_guides in app.py, read without running it), with their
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
- **Quick Snapshot** is where the day starts: the daily video, the Morning Outlook and your Passage Plan, the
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
it means.""")]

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
EXTRA = {
    "signals": [mark("**Watchlists** (the page in the top menu) shows your watchlist, or a dynamic funnel's assets, for crypto or equities, and remembers which you chose last. Sentiment, Trend, Stretch and Flow show as colour-coded pills: click the sentiment pill for the asset's News, or a reading for its breakdown.")],
    "chart": [mark("**In the new app** the chart has three styles, picked above it: **Simple**, **Technical** (moving averages, Bollinger bands, RSI, MACD, Sonar and News sentiment) and **Pro** (every indicator, Sonar and its markers, chart shapes and the drawing tools). In Pro, drag the bar under the chart to make the whole chart taller or shorter, and drag the lines between the lower panels to share the space between them.")],
    "sentiment": [mark("**Over time and at a glance**\n"
                       "- Sentiment, and the Trend, Stretch and Flow readings, show as **colour-coded pills**: deep red through amber to deep green, stronger the further from 0.\n"
                       "- **Sentiment over time** on an asset's News tab and on Market sentiment: one point a day (the day's last score), with the price faintly behind; hollow dots mark days with thin news. Choose 1M, 3M or All, and point at a day for its score, articles and price.\n"
                       "- A small **7-day line** beside the sentiment pill on the Quick Snapshot's market cards and in the Watchlists tables shows whether the mood is improving or worsening.\n"
                       "- The Technical and Pro charts can add a **News sentiment** panel with the asset's sentiment and its market's.\n"
                       "- The Journal's Daily log shows each asset's sentiment on that day.\n"
                       "Scores have been kept since 3 November 2026, so the history grows each day.")],
    "social": [mark("**Your social score** grows by 10 points for every thumbs up someone else gives your comments, replies and posts (your own don't count). Taking a thumbs up back takes the 10 points away again.")],
}

TABS = [  # (key, the classic tab's variable, title, icon)
    ("start", "tab_start", mark("🚀 Start here"), "rocket"),         # the classic tab names (the page drops the emoji)
    ("signals", "tab_scores", mark("📈 Watchlists"), "trending-up"),
    ("chart", "tab_chart", mark("📊 Chart & tools"), "chart-column"),
    ("sentiment", "tab_sentiment", mark("📰 Sentiment"), "newspaper"),
    ("tides", "tab_tides", "🌊 Tides", "waves-horizontal"),
    ("journal", None, mark("📓 Journal"), "book-open"),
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
- **Market sentiment – Crypto / Stocks** (from the Quick Snapshot or Search): the whole market, from headlines plus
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
    tree = ast.parse(open(os.path.join(ROOT, "app.py"), encoding="utf-8").read())
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_render_help_guides")
    out = {}
    for w in [n for n in fn.body if isinstance(n, ast.With)]:
        tab = w.items[0].context_expr.id
        blocks = []
        for n in ast.walk(w):
            if not (isinstance(n, ast.Call) and getattr(n.func, "attr", None) in ("markdown", "caption") and n.args):
                continue
            a = n.args[0]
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
    tree = ast.parse(open(os.path.join(ROOT, "app.py"), encoding="utf-8").read())
    for n in tree.body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "SENTIMENT_METHOD":
            # An f-string of fixed numbers, evaluated with the few names it uses (it is English in both apps).
            import news_filter
            import sentiment

            names = {"news_filter": news_filter, "MACRO_MOODS": sentiment.MACRO_MOODS,
                     "MIN_SCORED_SHARE": getattr(sentiment, "MIN_SCORED_SHARE", None), "int": int}
            return eval(compile(ast.Expression(n.value), "app.py", "eval"), names)   # noqa: S307
    return ""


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
                        "blocks": new_app(code, key, texts) + [t(x) for x in EXTRA.get(key, [])]})
    return out


def videos() -> list:
    import training_videos as tv

    return [{"key": k, "name": name, "videos": [{"slug": s, "title": title, "length": length, "url": tv.BASE_URL + s + ".mp4"}
                                                for s, title, length in vids]} for k, (name, vids) in tv.SERIES.items()]


def main() -> None:
    out_dir = os.path.join(ROOT, "web", "public", "help")
    os.makedirs(out_dir, exist_ok=True)
    blocks = classic_blocks()
    vids = videos()
    codes = ["en"] + [x["code"] for x in i18n.LANGUAGES if x.get("status") == "live" and x["code"] != "en"]
    for code in codes:
        with open(os.path.join(out_dir, f"{code}.json"), "w", encoding="utf-8") as fh:
            json.dump({"topics": topics(code, blocks), "videos": vids}, fh, ensure_ascii=False)
    print("help written for", len(codes), "languages")


if __name__ == "__main__":
    main()
