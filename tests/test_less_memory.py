"""🧠 The service without numba (service/less_memory.py): the same answers, and it is really gone."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = """
import sys, warnings; warnings.filterwarnings("ignore"); sys.path.insert(0, %r)
if sys.argv[1] == "light":
    from service import less_memory; assert less_memory.light() and not less_memory.light(); less_memory.trim()
import numpy as np, pandas as pd
from scoring import calculate_indicators
import pandas_ta as ta
r = np.random.default_rng(5); n = 900; c = 100 * np.exp(np.cumsum(r.normal(0, .02, n)))
f = pd.DataFrame({"open": c * (1 + r.normal(0, .004, n)), "high": c * 1.012, "low": c * .988, "close": c, "volume": r.uniform(1e6, 2e6, n)}, index=pd.date_range(end="2026-12-29", periods=n, tz="UTC"))
out = [calculate_indicators(f.copy()), ta.sma(f["close"], 20), ta.mom(f["close"]), ta.roc(f["close"]), ta.mfi(f["high"], f["low"], f["close"], f["volume"]), ta.obv(f["close"], f["volume"]), ta.bbands(f["close"], 20), ta.adx(f["high"], f["low"], f["close"])]
import hashlib; print(hashlib.sha256(b"".join(pd.DataFrame(x).select_dtypes("number").to_numpy("float64").tobytes() for x in out)).hexdigest(), "llvmlite" in sys.modules)
"""


def run(how: str) -> list[str]:
    got = subprocess.run([sys.executable, "-c", CODE % ROOT, how], capture_output=True, text=True, cwd=ROOT)
    assert got.returncode == 0, got.stderr[-800:]
    return got.stdout.split()


def test_the_same_answers_without_the_compiler():
    full, light = run("full"), run("light")
    assert full[0] == light[0] and light[1] == "False"


def test_the_service_starts_without_it():
    env = {**os.environ, "SUPABASE_URL": "http://127.0.0.1:1", "SUPABASE_ANON_KEY": "x"}
    got = subprocess.run([sys.executable, "-c", "import service.app, scoring, pandas_ta, sys; print('llvmlite' in sys.modules, hasattr(sys.modules['numba'], 'njit'))"], capture_output=True, text=True, cwd=ROOT, env=env)
    assert got.stdout.split()[-2:] == ["False", "True"], got.stderr[-800:]
