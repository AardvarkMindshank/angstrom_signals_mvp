"""Test only (branch george-ideas): the position funnels on real prices with made-up holdings. Prints timings, actions and which checks had no answer: no prices, no member data."""
import collections, os, resource, sys, time
sys.path.insert(0, os.getcwd())
from datetime import datetime, timezone
from supabase import create_client
import position_runner as pr
from service import george
db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
import tides_store; tides_store.configure(db)
now = datetime.now(timezone.utc); T = []
CASES = [("Stock|NVDA","long","long","2026-03-02"),("Stock|AAPL","long","swing","2026-11-16"),("Stock|SPY","long","hold","2025-06-02"),("Crypto|bitcoin","long","hold","2026-02-02"),("Crypto|solana","long","swing","2026-11-10"),("Crypto|ethereum","short","swing","2026-10-05"),("Stock|GC=F","long","long","2026-05-04"),("Stock|EURUSD=X","short","swing","2026-11-09"),("Stock|AMZN","long",None,"2026-09-01"),("Stock|XOM","short","long","2026-06-01"),("Crypto|chainlink","long","long","2026-08-03"),("Stock|JPM","long","swing","2026-07-06")]
rss=lambda: int(next(l for l in open("/proc/self/status") if l.startswith("VmRSS")).split()[1])//1024
print(f"after imports {rss()} MB")
for key, side, style, opened in CASES[:8]:
    if style: t=time.time(); george.case(db,key,side,style); print(f"without the funnels: {key} {time.time()-t:.1f}s, {rss()} MB")
keep=[]
for key, side, style, opened in CASES:
    t = time.time()
    try:
        shown, base = george.case(db, key, side, style, readings=True)
        d = next((b for b in base["daily"] if b[0].isoformat() >= opened), None)
        entry, price = d[4] if d else None, base["last"]; up = 1 if side == "long" else -1
        rows = [{"position_id":"1","entry":entry,"units":10,"stop":None if style=="hold" else entry*(1-up*.12),"leverage":1,"opened_at":opened+"T15:00:00+00:00","value":10*price}]
        h = {"id":"c|x","connection":"c","platform":"etoro","key":key,"name":"x","symbol":"x","side":side,"style":style,"price":price,"units":10,"entry":entry,"value":10*price,"controls":10*price,"pnl":up*10*(price-entry),"leverage":1,"rows":rows,"positions":["1"],"stops":[r["stop"] for r in rows if r["stop"]],"no_stop":int(style=="hold"),"opened_at":rows[0]["opened_at"],"fund":key=="Stock|SPY"}
        have = {"positions":{"money":{"total":150*price},"platforms":[{"id":"c","created_at":"2026-01-01T00:00:00+00:00"}],"holdings":[h]},"trips":[{"connection_id":"c","asset_key":"other","direction":"long","closed_at":"2026-01-02"}],"plans":[],"decisions":[],"asset":{key:10*price}}
        a = george.position(have, "c|x", base, shown, now)["advice"]; un = [r["key"]+": "+r["why"][:60] for f in a["funnels"] for r in f["rows"] if r["state"]=="unknown"]
        print(f"{key} {side} {style}: {time.time()-t:.1f}s, daily {len(base['daily'])}, weekly {len(base['weekly'])}, {a['act']} {a['reasons']}, warnings {a['warnings']}, off={a['extra']['off']!r}, unknown {un}, readings {[k for k,m in base['members'].items() if not m['available']]}, groups { {k:(v['status'],(v['outcome'] or {}).get('id')) for k,v in base['groups'].items()} }")
    except Exception as e:
        import traceback; print(key, style, "FAILED", type(e).__name__, traceback.format_exc().splitlines()[-3][:160])
    T.append(time.time()-t); keep.append(base); print(f"   now {rss()} MB")
print(f"mean {sum(T)/len(T):.1f}s, most {max(T):.1f}s, memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024} MB")
