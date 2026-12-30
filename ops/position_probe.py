"""Test only (branch george-ideas): where George's memory goes on real data, inside the data service's own process. Prints sizes and module names: no prices, no member data."""
import subprocess, sys as _y
if len(_y.argv) == 1: subprocess.run([_y.executable, "-m", "pip", "install", "-q", "-r", "service/requirements.txt"], check=False)
import ctypes, gc, os, sys, time, tracemalloc, warnings
warnings.filterwarnings("ignore"); sys.path.insert(0, os.getcwd())
rss = lambda k="VmRSS": int(next(l for l in open("/proc/self/status") if l.startswith(k)).split()[1]) // 1024
trim = lambda: (gc.collect(), ctypes.CDLL("libc.so.6").malloc_trim(0))
seen = set(sys.modules)
def new():
    global seen
    got = sorted({m.split(".")[0] for m in set(sys.modules) - seen if not m.startswith("_")}); seen = set(sys.modules); return " ".join(got)[:400]
def say(what): a = rss(); trim(); print(f"{what}: {a} MB, after trim {rss()} MB, highest {rss('VmHWM')} MB; new: {new()}", flush=True)
from supabase import create_client
db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]); say("client")
os.environ.setdefault("SUPABASE_ANON_KEY", "x")
import subprocess as _s
if "light" in sys.argv:
    from service import less_memory; print("light", less_memory.light())
import service.app; say("service.app")
if len(sys.argv) == 1:
    for how in ("full", "light"): print("=====", how, flush=True); _s.run([sys.executable, "-u", __file__, how])
    raise SystemExit
import tides_store; tides_store.configure(db); say("tides_store")
import trade_case, position_runner, signal_library, signal_groups; from service import george; say("signals")
if "trace" in sys.argv: tracemalloc.start(1)
for key, style in (("Stock|NVDA", "long"), ("Stock|AAPL", "swing"), ("Crypto|bitcoin", "hold"), ("Crypto|solana", "swing"), ("Crypto|ethereum", "swing"), ("Stock|GC=F", "long"), ("Stock|EURUSD=X", "swing"), ("Stock|SPY", "hold")):
    t = time.time(); out = george.case(db, key, "long", style, readings=True); say(f"{key} {style} {time.time() - t:.0f}s"); del out
if "trace" in sys.argv:
    snap = tracemalloc.take_snapshot()
    for s in snap.statistics("lineno")[:25]: print(f"  held {s.size / 1e6:.1f} MB {s.traceback[0].filename.split('site-packages/')[-1][-70:]}:{s.traceback[0].lineno}")
big = sorted(((sum(sys.getsizeof(x) for x in (v.values() if isinstance(v, dict) else v)) , f"{m.__name__}.{k}", len(v)) for m in list(sys.modules.values()) if getattr(m, "__file__", None) and "site-packages" not in m.__file__ and "/lib/python" not in m.__file__ for k, v in list(vars(m).items()) if isinstance(v, (dict, list)) and len(v) > 20), reverse=True)[:12]
for s in big: print("  store", s)
