"""Test only (branch george-ideas): the ideas through the live service's own route, on the live code. Counts only."""
import os, sys, subprocess, time, traceback
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", "service/requirements.txt", "httpx"], check=False)
sys.path.insert(0, os.getcwd()); os.environ.setdefault("SUPABASE_ANON_KEY", "x")
import service.app as app
from fastapi.testclient import TestClient
who = type("W", (), {"id": "x", "token": "t", "db": type("D", (), {"rpc": lambda s, *a: type("Q", (), {"execute": lambda q: type("R", (), {"data": True})})()})()})()
app.app.dependency_overrides[app.member] = lambda: who
t = time.time()
try:
    r = TestClient(app.app).get("/george/ideas"); print("route", r.status_code, len(r.content), "bytes", round(time.time() - t, 1), "s", r.text[:80] if r.status_code != 200 else "")
except Exception: traceback.print_exc()
from service import crowding, george
try: print("direct", len(str(george.ideas(crowding._db()))))
except Exception: traceback.print_exc()
k = os.environ["SUPABASE_SERVICE_ROLE_KEY"]; print("key kind", "new" if k.startswith("sb_secret_") else "old")
# again
