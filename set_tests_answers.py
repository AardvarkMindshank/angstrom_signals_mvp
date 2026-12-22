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
    python set_tests_answers.py shifts MARKET SHARD SHARDS DATA_DIR OUT_JSON [SETS]
        the +-20% threshold check (set_claims.shifts_for): each threshold of each daily card moved down and up, one at
        a time, answers over the confirmation window only; keys "<set>|<dir>|1D|shift<i><lo|hi>". SETS (comma list)
        limits it to the Sets whose base result passed.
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
    Path(out_json).write_text(json.dumps({"market": market, "chart": "1D", "assets": out, "code": answers_code_hash()}))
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
    Path(out_json).write_text(json.dumps({"market": "crypto", "chart": "4h", "assets": out, "code": answers_code_hash()}))
    print(f"crypto 4h shard {shard}/{shards}: {len(out)} coins in {time.time() - t0:.0f}s")
    return 0


def _param_refused(doc: dict, path: str, value) -> str | None:
    """Why a shifted signal parameter can't be used (the signal's own allowed values), or None."""
    import re
    m = re.search(r"^(.*)\.ref\.params\.(\w+)$", path)
    if not m:
        return None
    import signal_library as sl
    node = doc
    for part in m.group(1).split("."):
        mm = re.match(r"^([^\[]+)((?:\[\d+\])*)$", part)
        node = node[mm.group(1)]
        for i in re.findall(r"\[(\d+)\]", mm.group(2)):
            node = node[int(i)]
    ref = node["ref"]
    p = sl.REGISTRY.get(ref["id"], ref.get("version")).params.get(m.group(2))
    if p is None:
        return "no such parameter"
    if p.kind == "choice" and value not in p.choices:
        return f"the signal offers only {', '.join(map(str, p.choices))}"
    if p.minimum is not None and value < p.minimum or p.maximum is not None and value > p.maximum:
        return f"outside {p.minimum} to {p.maximum}"
    return None


def allow_choice(doc: dict, path: str, value) -> None:
    """For a shift run only: let a choice parameter take the shifted value (in this process; the engine cache is
    cleared after each shift)."""
    import dataclasses
    import re
    m = re.search(r"^(.*)\.ref\.params\.(\w+)$", path)
    if not m:
        return
    import signal_library as sl
    node = doc
    for part in m.group(1).split("."):
        mm = re.match(r"^([^\[]+)((?:\[\d+\])*)$", part)
        node = node[mm.group(1)]
        for i in re.findall(r"\[(\d+)\]", mm.group(2)):
            node = node[int(i)]
    d = sl.REGISTRY.get(node["ref"]["id"], node["ref"].get("version"))
    p = d.params.get(m.group(2))
    if p is not None and p.kind == "choice" and value not in p.choices:
        d.params[m.group(2)] = dataclasses.replace(p, choices=tuple(p.choices) + (value,))


def answers_code_hash() -> str:
    """The code the answers depend on: stamped on every part, checked by the confirmation gate (quant review)."""
    import hashlib
    from signal_library import certification
    root = Path(__file__).resolve().parent
    h = hashlib.sha256()
    for name in ("set_tests_answers.py", "set_history.py", "group_readings.py", "provided.py", "scoring.py",
                 "signal_groups/settings.py", "research_guard.py", "earnings_dates.py"):
        p = root / name
        if p.exists():
            h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    h.update(certification.code_hash().encode())
    return h.hexdigest()


def set_path(doc: dict, path: str, value) -> dict:
    """A copy of the document with the number at `path` (as set_claims._numbers writes it) replaced."""
    import copy
    import re
    out = copy.deepcopy(doc)
    tokens = []
    for part in path.split("."):
        m = re.match(r"^([^\[]+)((?:\[\d+\])*)$", part)
        tokens.append(m.group(1))
        tokens += [int(x) for x in re.findall(r"\[(\d+)\]", m.group(2))]
    node = out
    for t in tokens[:-1]:
        node = node[t]
    old = node[tokens[-1]]
    node[tokens[-1]] = type(old)(value) if isinstance(old, (int, float)) and not isinstance(old, bool) else value
    return out


def momentum_months(average: int | None = None, momentum: int | None = None):
    """The +-20% check for momentum.twelve_month's own windows (a harness parameter, not a Set field): the 10-month
    average and the 12-month change, set for this process only. Clears the engine's result cache."""
    import signal_library.engine as eng
    import signal_library.signals_trend as st
    import ta_core
    if average is not None:
        st.FABER_MONTHS = int(average)
    if momentum is not None:
        st.MONTHS = int(momentum)
        months = int(momentum)

        def month_end_change(close, crypto):
            s_ = pd.Series(close.dropna().to_numpy(dtype=float), index=st._naive(close.dropna().index))
            ends = ta_core.month_end_closes(s_, crypto)
            if ends.empty:
                return None
            last = ends.index[-1]
            then = (pd.Timestamp(last) - pd.DateOffset(months=months))
            before = ends[(ends.index.year == then.year) & (ends.index.month == then.month)]
            return None if before.empty else (float(ends.iloc[-1]) / float(before.iloc[0]) - 1) * 100
        st.month_end_change = month_end_change
    eng.clear_cache()


def shifts(market: str, shard: int, shards: int, data_dir: str, out_json: str, only: str | None = None) -> int:
    """Answers with each threshold moved 20% either way, over the confirmation window (warm-up from before it)."""
    import provided
    import set_claims as SC
    import set_history as sh
    import signal_library.engine as eng
    data = Path(data_dir)
    print("research earnings file:", use_research_earnings(data))
    kind = "equity" if market == "shares" else "crypto"
    sets = provided.sets()
    assets = _assets(market, data)
    bench_id, bench_path = ("SPY", data / "SPY.csv.gz") if market == "shares" else ("bitcoin", assets.get("BTC"))
    bench = _frame(bench_path) if bench_path and Path(bench_path).exists() else None
    others = {bench_id: bench, "BTC-USD": bench} if bench is not None else {}
    subjects = {(kind, bench_id): bench} if bench is not None else {}
    wanted = set(only.split(",")) if only else None
    jobs = []                                         # (set, direction, shift index, side, value, path)
    seen, refused = set(), set()
    for c in SC.FIRST:
        if c["market"] != market or c["chart"] != "1D" or c["set"] in ("pv:E1",):
            continue
        if wanted and c["set"] not in wanted:
            continue
        for i, sh_ in enumerate(c["shifts"]):
            for side, v in zip(("lo", "hi"), sh_["shifted"]):
                if v == sh_["value"]:
                    continue                         # a shift that rounds back to the value is no shift
                why = _param_refused(sets[c["set"]], sh_["path"], v)
                if why and not why.startswith("the signal offers only"):
                    refused.add(f"{c['set']} {sh_['path']} = {v}: {why}")
                    continue
                # a length the signal only offers as fixed choices (breakout.channel: 20, 55, 252) is allowed for
                # the shift run only, as momentum_months does for the momentum windows (quant review, 22 Dec 2026)
                k = (c["set"], c["direction"], i, side)
                if k not in seen:
                    seen.add(k)
                    jobs.append((c["set"], c["direction"], i, side, v, sh_["path"]))
    names = sorted(assets)[shard::shards]
    if shard == 0 and bench is not None and any(j[0] == "pv:M1" for j in jobs):
        names = ["__market__"] + names
    start = pd.Timestamp(SC.CONFIRM_DAILY[0], tz="UTC")
    out, t0 = {}, time.time()
    import signal_library.signals_trend as st
    base_months = (st.FABER_MONTHS, st.MONTHS, st.month_end_change)
    for a in names:
        f = bench if a == "__market__" else _frame(assets[a])
        aid = bench_id if a == "__market__" else a
        if f is None or len(f) < 260 or f.index[-1] < start:
            continue
        rec: dict = {}
        for s, d, i, side, v, path in jobs:
            if (a == "__market__") != (s == "pv:M1"):
                continue
            doc = sets[s]
            if path.startswith("momentum.twelve_month"):
                momentum_months(average=v if path.endswith("average") else None,
                                momentum=v if path.endswith("momentum") else None)
            else:
                doc = set_path(doc, path, v)
                allow_choice(sets[s], path, v)
            try:
                ans = sh.daily_answers(doc, f, kind, aid, start=start, subjects=subjects, direction=d, others=others)
            except Exception as exc:
                print(f"{s} {d} shift {i}{side}: {type(exc).__name__}")
                ans = []
            finally:
                st.FABER_MONTHS, st.MONTHS, st.month_end_change = base_months
                eng.clear_cache()
            if "days" not in rec and ans:
                rec["days"] = [day for day, _ in ans]
            rec[f"{s}|{d}|1D|shift{i}{side}"] = "".join(LETTER.get(x, "u") for _, x in ans)
        out["MARKET" if a == "__market__" else a] = rec
    Path(out_json).write_text(json.dumps({"market": market, "chart": "1D", "kind": "shifts", "assets": out, "code": answers_code_hash(),
                                          "refused_shifts": sorted(refused)}))
    for r in sorted(refused):
        print("shift not possible:", r)
    print(f"{market} shifts shard {shard}/{shards}: {len(out)} assets, {len(jobs)} shifted answers each, "
          f"{time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "daily":
        sys.exit(daily(a[2], int(a[3]), int(a[4]), a[5], a[6]))
    if a[1] == "shifts":
        sys.exit(shifts(a[2], int(a[3]), int(a[4]), a[5], a[6], a[7] if len(a) > 7 else None))
    sys.exit(h4(int(a[2]), int(a[3]), a[4], a[5]))
