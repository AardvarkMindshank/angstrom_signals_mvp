"""
Group calibration check before the Set tests (settings-model plan v2.1, 19 Dec 2026; Set test plan, 21 Dec 2026,
section 6 step 1): for each provided Group the first-batch Sets use, on the daily chart, per market, on development
data only (before 1 Jan 2021): how often each label fires, and how often it reads Unknown. The must-pass dates are
read in the same run (labels only, never an outcome).

Groups: Long-term trend (M1, B1), Trend (B2), Relative strength (B5), Pullback RSI(2) (C1), New highs and lows (C2,
C3), Volatility state (C3, E3), Breakout (C4's daily parent days), Earnings risk (E1, shares only).
Universes: crypto, the frozen research coin list (a coin is read only in months it was on the list); shares, the
200-share sample (data/prices_equity, from 2013). Labels are read every Friday close (every 7th day for crypto) to
keep the run to a few hours; frequencies on a weekly sample are unbiased for a daily label's share of days.

Run in GitHub Actions, in shards:  python group_calibration.py MARKET SHARD SHARDS OUT_JSON
then:  python group_calibration.py merge OUT_DIR  (writes calibration.json and calibration.md)
Counts only in the log.
"""

from __future__ import annotations

import json
import sys
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

warnings.filterwarnings("ignore")

DEV_END = "2020-12-31"
GROUPS = ["starter:long-term-trend", "starter:trend", "starter:relative-strength", "starter:pullback-rsi2",
          "starter:highs-lows", "starter:volatility", "starter:breakout", "starter:earnings-risk"]
SHARES_ONLY = {"starter:earnings-risk"}
ROOT = Path(__file__).resolve().parent

# must-pass cases (labels only): (group, market, asset, date range, label(s) expected on most sampled days there)
MUST_PASS = [
    ("starter:long-term-trend", "crypto", "BTC", ("2018-10-31", "2019-03-31"), {"downtrend"}),
    # 22 Dec 2026 (quant review): was 31 May to 30 Sep 2018, but BTC's file starts 17 Aug 2017 and the 12-month reading
    # has no year-earlier month end until 31 Aug 2018, so May to Aug could not be read; re-scoped to the readable part
    ("starter:long-term-trend", "crypto", "BTC", ("2018-09-03", "2018-09-30"), {"weakening", "downtrend"}),
    ("starter:long-term-trend", "crypto", "BTC", ("2019-05-31", "2019-08-31"), {"recovering", "uptrend"}),
    ("starter:volatility", "crypto", "BTC", ("2020-03-12", "2020-03-31"), {"expanded"}),
    ("starter:long-term-trend", "shares", "SPY", ("2008-11-30", "2009-06-30"), {"downtrend"}),
    ("starter:volatility", "shares", "SPY", ("2020-03-09", "2020-03-31"), {"expanded"}),
]


def _frame(path: Path) -> pd.DataFrame:
    from research_guard import cut
    from scoring import calculate_indicators
    d = pd.read_csv(path)
    tcol = "time" if "time" in d.columns else "date"
    d.index = pd.DatetimeIndex(pd.to_datetime(d[tcol])).tz_localize("UTC") if pd.to_datetime(d[tcol]).dt.tz is None \
        else pd.DatetimeIndex(pd.to_datetime(d[tcol]))
    d = cut(d[["open", "high", "low", "close", "volume"]].astype(float))
    d = d[d.index <= pd.Timestamp(DEV_END, tz="UTC")]
    return calculate_indicators(d) if len(d) >= 60 else d.iloc[0:0]


def _members(market: str, data_dir: Path) -> dict[str, set | None]:
    """Asset -> months it may be read (crypto: months on the research list; shares: every month)."""
    if market == "shares":
        return {p.name.split(".csv")[0]: None for p in sorted((data_dir / "prices_equity").glob("*.csv.gz"))}
    cl = json.loads((data_dir / "coin_list.json").read_text())
    out: dict[str, set] = defaultdict(set)
    for m in cl["months"]:
        if m["month"] <= DEV_END[:7]:
            for c in m["coins"]:
                out[c["coin"]].add(m["month"])
    return dict(out)


def labels_for(asset: str, market: str, frame: pd.DataFrame, months: set | None, others: dict | None = None,
               only=None) -> dict:
    """{group: [(day, label)]} on the sampled days (Fridays for shares, every 7th day for crypto), or on every day
    from `only` (the must-pass windows are read daily)."""
    import provided
    import set_history as sh
    import signal_groups as sg
    kind = "equity" if market == "shares" else "crypto"
    days = frame.index[200:]                          # warm-up for the 200-day and 52-week readings
    days = days[days.dayofweek == 4] if market == "shares" else days[::7]
    if only is not None:
        days = frame.index[frame.index.isin(only)]
    if months is not None and only is None:
        days = days[[d.strftime("%Y-%m") in months for d in days]]
    groups = {g: sg.settings.plain_for_asset(provided.groups()[g][1], "group", kind, asset) for g in GROUPS
              if not (g in SHARES_ONLY and market != "shares")}
    out: dict = defaultdict(list)
    for day in days:
        try:
            ctx, last = sh.context_at(frame, kind, day, asset, others=others)
        except Exception:
            continue
        if pd.Timestamp(last) != pd.Timestamp(day):
            continue
        for g, doc in groups.items():
            try:
                r = sg.evaluate_group(doc, ctx)
                o = r.get("outcome") or {}
                lab = o.get("id") if r.get("status") == "ok" and o.get("status", "ok") == "ok" and o.get("id") else "unknown"
            except Exception:
                lab = "unknown"
            out[g].append((day.strftime("%Y-%m-%d"), lab))
    return dict(out)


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


def run_shard(market: str, shard: int, shards: int, out_json: str, data_dir: str = "data_in") -> int:
    d = Path(data_dir)
    print("research earnings file:", use_research_earnings(d))
    members = _members(market, d)
    names = sorted(members)[shard::shards]
    folder = d / ("prices_equity" if market == "shares" else "research_1d")
    # the benchmark for relative strength, cut at each day by context_at: Bitcoin for coins, SPY for shares
    bench = {}
    if market == "crypto" and (folder / "BTC.csv.gz").exists():
        b = _frame(folder / "BTC.csv.gz")
        bench = {"bitcoin": b, "BTC-USD": b}
    elif market == "shares" and (d / "SPY.csv.gz").exists():
        bench = {"SPY": _frame(d / "SPY.csv.gz")}
    res = {}
    for a in names:
        p = folder / f"{a}.csv.gz"
        if not p.exists():
            continue
        f = _frame(p)
        if len(f) < 260:
            continue
        res[a] = labels_for(a, market, f, members[a], bench)
    daily = {}                     # the must-pass windows, every day (SPY is read only here, never in the table)
    for g, m, a, (d0, d1), _ in MUST_PASS:
        if m != market or not (a in names or (a == "SPY" and shard == 0)):
            continue
        f = bench["SPY"] if a == "SPY" and "SPY" in bench else _frame(folder / f"{a}.csv.gz")
        if f is None or not len(f):
            continue
        window = pd.date_range(d0, d1, tz="UTC")
        got = labels_for(a, market, f, None, bench if a != "SPY" else {}, only=window)
        daily[f"{g}|{a}|{d0}"] = got.get(g, [])
    Path(out_json).write_text(json.dumps({"market": market, "assets": res, "must_pass_daily": daily}))
    print(f"{market} shard {shard}/{shards}: {len(res)} assets")
    return 0


def merge(out_dir: str) -> int:
    parts = [json.loads(p.read_text()) for p in sorted(Path(out_dir).glob("part_*.json"))]
    table: dict = defaultdict(lambda: defaultdict(Counter))
    daily: dict = {}
    for part in parts:
        m = part["market"]
        daily.update(part.get("must_pass_daily") or {})
        for a, gs in part["assets"].items():
            if a == "SPY":                    # the index itself is read only for the must-pass cases
                continue
            for g, rows in gs.items():
                table[(g, m)]["all"].update(lab for _, lab in rows)
                for day, lab in rows:
                    table[(g, m)][day[:4]][lab == "unknown"] += 1
    cal = {}
    for (g, m), c in sorted(table.items()):
        n = sum(c["all"].values())
        known = n - c["all"].get("unknown", 0)
        cal[f"{g}|{m}"] = {"readings": n,
                           "share_of_readable": {k: round(v / known, 4) for k, v in c["all"].most_common()
                                                 if k != "unknown" and known},
                           "unknown": round(c["all"].get("unknown", 0) / n, 4) if n else None,
                           "unknown_by_year": {y: round(c[y][True] / (c[y][True] + c[y][False]), 3)
                                               for y in sorted(k for k in c if k != "all")}}
    checks = []
    for g, m, a, (d0, d1), want in MUST_PASS:
        rows = [lab for day, lab in daily.get(f"{g}|{a}|{d0}", []) if d0 <= day <= d1]
        known = [lab for lab in rows if lab != "unknown"]
        hit = sum(lab in want for lab in known)
        # Unknown days (too little history) are "not assessable", never misses; at least 5 readable days to judge
        verdict = "not assessable" if len(known) < 5 else "pass" if hit / len(known) >= 0.5 else "fail"
        checks.append({"group": g, "market": m, "asset": a, "from": d0, "to": d1, "want": sorted(want),
                       "read": dict(Counter(rows)), "verdict": verdict, "pass": verdict == "pass"})
    out = {"dev_end": DEV_END, "calibration": cal, "must_pass": checks}
    Path(out_dir, "calibration.json").write_text(json.dumps(out, indent=1))
    lines = ["# Group calibration, development data (to 31 Dec 2020)", "",
             "Label shares are of the readable (not Unknown) days. SPY is read only for the must-pass cases.", "",
             "| Group | Market | Readings | Unknown | Unknown by year | Labels (of readable days) |",
             "|---|---|---|---|---|---|"]
    for k, v in cal.items():
        g, m = k.split("|")
        labs = ", ".join(f"{a} {b:.0%}" for a, b in v["share_of_readable"].items())
        years = ", ".join(f"{y} {u:.0%}" for y, u in v["unknown_by_year"].items())
        lines.append(f"| {g[8:]} | {m} | {v['readings']} | {v['unknown']:.1%} | {years} | {labs} |")
    lines += ["", "## Must-pass (read every day in the window)", ""] + [
        f"- {c['verdict'].upper()}: {c['group'][8:]} {c['asset']} {c['from']} to {c['to']}, want {c['want']}, "
        f"read {c['read']}" for c in checks]
    Path(out_dir, "calibration.md").write_text("\n".join(lines) + "\n")
    print(f"{len(cal)} group-market rows, {sum(c['pass'] for c in checks)}/{len(checks)} must-pass")
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "merge":
        sys.exit(merge(sys.argv[2]))
    sys.exit(run_shard(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], *sys.argv[5:6]))
