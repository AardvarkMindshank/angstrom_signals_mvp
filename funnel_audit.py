"""Work branch only (score-example): today's readings for the worked example of the score by timescale. Reads, never writes.
Answers and votes only in the log, no prices."""
import json
from service import george
import signal_library as sl
from signal_library import engine, loaders
from market_store import *  # noqa: F401,F403
import os
from supabase import create_client

db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
import tides_store
tides_store.configure(db)
for key in ("Crypto|ethereum", "Stock|AAPL"):
    for style in ("swing", "long"):
        for side in ("long", "short"):
            try:
                c = george.case(db, key, side, style, "breakout")["case"]
                print("CASE", key, style, side, c["score"], c["band"], "known", c["known"], "of", c["asked"])
                if side == "long":
                    for q, r in c["questions"].items():
                        print("  Q", q, r["answer"], r["strength"], r.get("word"), r.get("parts"), "rvol", r.get("relative_volume"))
                        for v in r["votes"]:
                            print("     ", v["name"], v["vote"], v.get("why", ""), v.get("status", ""))
            except Exception as e:
                print("FAILED", key, style, side, type(e).__name__, str(e)[:200])
    head, aid = key.split("|")
    kind = "crypto" if head == "Crypto" else "equity"
    ctx = sl.DataContext(kind, aid, candle_loader=loaders.stored_candle_loader(db), derivatives_loader=loaders.derivatives_loader(db), news_loader=loaders.news_loader(db),
                         sentiment_loader=loaders.sentiment_loader(db), options_loader=loaders.options_loader(db))
    show = {"momentum.twelve_month": ("direction",), "strength.relative": None, "regime.state": None, "volatility.atr_trend": None, "positioning.funding": ("reading", "level", "state"),
            "positioning.oi_price": None, "insights.earnings_drift": None, "dates.earnings": None, "dates.rate_decision": None, "price.change": None, "rsi.level": None}
    for d in sl.REGISTRY.latest():
        if d.id in show:
            try:
                r = engine.evaluate_one(sl.SignalRef.make(d, d.timeframes[0] if "1D" not in d.timeframes else "1D"), ctx)
                v = r.value
                if isinstance(v, dict):
                    v = {k: x for k, x in v.items() if isinstance(x, (str, bool)) or k.startswith(('change_vs','vs_','excess','ratio','move','relative','rs_','return')) or k in ("adx", "strength", "percentile", "score", "days", "rsi")}
                print("  X", d.id, r.status, v if not isinstance(v, float) else round(v, 2), (r.notes or [""])[0][:120] if r.status != "ok" else "")
            except Exception as e:
                print("  X", d.id, "FAILED", type(e).__name__, str(e)[:150])
