"""
The Set tests, step 1: every tested Set's daily (and crypto 4-hour) answers over the whole history before the hold-out
(Set test plan, docs/research/set_tests_plan_2026-12-21.md; claim cards set_claims.py). Answers are labels only: no
outcome is computed here, so this can run before the cards are frozen.

Daily: B1, B2, B5, B6, C1, C2, C3 long and short; E1 (shares) and E3 (filters, one reading); M1 on the market itself
(Bitcoin, the S&P 500 fund SPY). Crypto 4-hour: B2 and C4, long and short, from Jan 2021 (hourly research prices,
4-hour candles on UTC boundaries, as the certification). Relative strength reads its benchmark (Bitcoin or SPY) cut at
the same close (set_history.context_at, others=).

Run in GitHub Actions, in shards:
    python set_tests_answers.py daily MARKET SHARD SHARDS DATA_DIR OUT_JSON
    python set_tests_answers.py h4 SHARD SHARDS DATA_DIR OUT_JSON
Output per asset: {"days": [...], "<set>|<dir>|<chart>": "yynu..."} (y yes, n no, u unknown, one letter a day).
Counts only in the log.
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

import pandas as pd

warnings.filterwarnings("ignore")

DAILY_SETS = ["pv:B1", "pv:B2", "pv:B5", "pv:B6", "pv:C1", "pv:C2", "pv:C3"]
FILTERS = {"pv:E3": ("crypto", "shares"), "pv:E1": ("shares",)}
H4_SETS = ["pv:B2", "pv:C4"]
LETTER = {"yes": "y", "no": "n", "unknown": "u"}
END = "2024-10-29"
KEEP = 500


def _frame(path: Path) -> pd.DataFrame:
    from research_guard import cut
    from scoring import calculate_indicators
    d = pd.read_csv(path)
    tcol = "time" if "time" in d.columns else "date"
    idx = pd.DatetimeIndex(pd.to_datetime(d[tcol]))
    d.index = idx.tz_localize("UTC") if idx.tz is None else idx
    d = cut(d[["open", "high", "low", "close", "volume"]].astype(float))
    return calculate_indicators(d[d.index <= pd.Timestamp(END, tz="UTC")]) if len(d) >= 60 else d.iloc[0:0]


def _assets(market: str, data: Path) -> dict[str, Path]:
    folder = data / ("prices_equity" if market == "shares" else "research_1d")
    return {p.name.split(".csv")[0]: p for p in sorted(folder.glob("*.csv.gz"))}


def use_research_earnings(data_dir) -> bool:
    """The research earnings file (every sample share, from 2012; research-earnings-fetch.yml) in place of the app's,
    when it is in the data folder. The app's own file and code are untouched (22 Dec 2026)."""
    from pathlib import Path as _P
    f = _P(data_dir) / "earnings_8k_research.csv.gz"
    if not f.exists():
        return False
    import earnings_dates as ed
    ed.FILE = f
    ed._file_filings.cache_clear()
    for name in ("_reports",):
        fn = getattr(ed, name, None)
        if hasattr(fn, "cache_clear"):
            fn.cache_clear()
    return True


def daily(market: str, shard: int, shards: int, data_dir: str, out_json: str) -> int:
    import provided
    import set_history as sh
    data = Path(data_dir)
    print("research earnings file:", use_research_earnings(data))
    kind = "equity" if market == "shares" else "crypto"
    sets = provided.sets()
    assets = _assets(market, data)
    bench_id, bench_path = ("SPY", data / "SPY.csv.gz") if market == "shares" else ("bitcoin", assets.get("BTC"))
    bench = _frame(bench_path) if bench_path and Path(bench_path).exists() else None
    others = {bench_id: bench, "BTC-USD": bench} if bench is not None else {}
    subjects = {(kind, bench_id): bench} if bench is not None else {}
    names = sorted(assets)[shard::shards]
    if shard == 0 and bench is not None:
        names = ["__market__"] + names                       # M1 on the market itself
    out, t0 = {}, time.time()
    for a in names:
        f = bench if a == "__market__" else _frame(assets[a])
        aid = bench_id if a == "__market__" else a
        if f is None or len(f) < 260:
            continue
        rec: dict = {}
        jobs = ([("pv:M1", d) for d in ("long", "short")] if a == "__market__" else
                [(s, d) for s in DAILY_SETS for d in ("long", "short")] +
                [(s, "long") for s, mk in FILTERS.items() if market in mk])
        for s, d in jobs:
            try:
                ans = sh.daily_answers(sets[s], f, kind, aid, warmup=200, subjects=subjects, direction=d, others=others)
            except Exception as exc:
                print(f"{s} {d}: {type(exc).__name__}")
                continue
            if "days" not in rec:
                rec["days"] = [day for day, _ in ans]
            rec[f"{s}|{d}|1D"] = "".join(LETTER.get(x, "u") for _, x in ans)
        out["MARKET" if a == "__market__" else a] = rec
    Path(out_json).write_text(json.dumps({"market": market, "chart": "1D", "assets": out}))
    print(f"{market} daily shard {shard}/{shards}: {len(out)} assets in {time.time() - t0:.0f}s")
    return 0


def h4(shard: int, shards: int, data_dir: str, out_json: str) -> int:
    """Crypto 4-hour answers at every 4-hour close from Jan 2021 (warm-up from the hourly start)."""
    import prism
    import signal_groups as sg
    from research_guard import cut
    from scoring import calculate_indicators
    from signal_library import DataContext
    data = Path(data_dir) / "research_1h"
    sets = {(s, d): sg.settings.settle_set(__import__("provided").sets()[s], "4h", d, "crypto")
            for s in H4_SETS for d in ("long", "short")}
    out, t0 = {}, time.time()
    for p in sorted(data.glob("*.csv.gz"))[shard::shards]:
        d = pd.read_csv(p)
        d.index = pd.DatetimeIndex(pd.to_datetime(d["time"])).tz_localize("UTC")
        d = cut(d[["open", "high", "low", "close", "volume"]].astype(float))
        if len(d) < 24 * 60:
            continue
        h4f = calculate_indicators(d.resample("4h").agg({"open": "first", "high": "max", "low": "min",
                                                         "close": "last", "volume": "sum"}).dropna())
        ends = h4f.index + pd.Timedelta(hours=4)
        coin = p.name.split(".csv")[0]
        rec: dict = {"times": [t.strftime("%Y-%m-%d %H:%M") for t in ends[100:]]}
        for (s, dr), doc in sets.items():
            letters = []
            for i in range(100, len(h4f)):
                f = h4f.iloc[max(0, i + 1 - KEEP): i + 1].assign(forming=False)
                got = {"4h": {"frame": f, "session": None, "source": "saved"}}
                ctx = DataContext("crypto", coin.lower(), now=ends[i] + pd.Timedelta(minutes=5),
                                  candle_loader=lambda k, a, tf, g=got: g.get(tf) or {"error": f"no saved {tf}"})
                try:
                    a = prism.row("", sg.evaluate_set(doc, ctx), "")["answer"]
                except Exception:
                    a = "unknown"
                letters.append(LETTER.get(a, "u"))
            rec[f"{s}|{dr}|4h"] = "".join(letters)
        out[coin] = rec
    Path(out_json).write_text(json.dumps({"market": "crypto", "chart": "4h", "assets": out}))
    print(f"crypto 4h shard {shard}/{shards}: {len(out)} coins in {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "daily":
        sys.exit(daily(a[2], int(a[3]), int(a[4]), a[5], a[6]))
    sys.exit(h4(int(a[2]), int(a[3]), a[4], a[5]))
