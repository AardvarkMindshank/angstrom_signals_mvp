"""Test only (branch george-ideas): can the service read George's ideas? Counts only."""
import os, sys, time, traceback
sys.path.insert(0, os.getcwd())
os.environ.setdefault("SUPABASE_ANON_KEY", "x")
from service import crowding, george
t = time.time()
try:
    out = george.ideas(crowding._db())
    print("read in", round(time.time() - t, 1), "s", {m: (b["status"], b["day"], b["want"], b["late"], len(b["ideas"])) for m, b in out["markets"].items()})
    import json; print("bytes", len(json.dumps(out, allow_nan=False)))
except Exception: traceback.print_exc()
