"""Work branch only (score-example): a few more readings for the worked example. Reads, never writes."""
import os
import provided, tides_store, trade_case
import signal_library as sl
from signal_library import engine, loaders
from supabase import create_client
db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
tides_store.configure(db)
for kind, aid in (("crypto", "ethereum"), ("equity", "AAPL")):
    ctx = sl.DataContext(kind, aid, candle_loader=loaders.stored_candle_loader(db), derivatives_loader=loaders.derivatives_loader(db), news_loader=loaders.news_loader(db),
                         sentiment_loader=loaders.sentiment_loader(db), options_loader=loaders.options_loader(db))
    for d in sl.REGISTRY.latest():
        if d.id in ("strength.relative", "dates.earnings", "dates.rate_decision", "shape.classic", "insights.squeeze", "insights.target_room", "insights.analyst_momentum", "insights.insider_buying", "tides.storm"):
            r = engine.evaluate_one(sl.SignalRef.make(d, "1D"), ctx)
            v = r.value
            if isinstance(v, dict):
                v = {k: x for k, x in v.items() if k.startswith("change_") or k.endswith(("_stage", "_ago")) or k in ("score", "days_to", "days", "days_until", "next", "date", "in_days", "above_200_average", "day")}
            print(aid, d.id, r.status, v)
