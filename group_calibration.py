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
    ("starter:long-term-trend", "crypto", "BTC", ("2018-05-31", "2018-09-30"), {"weakening", "downtrend"}),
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


def labels_for(asset: str, market: str, frame: pd.DataFrame, months: set | None, others: dict | None = None) -> dict:
    """{group: [(day, label)]} on the sampled days (Fridays for shares, every 7th day for crypto)."""
    import provided
    import set_history as sh
    import signal_groups as sg
    kind = "equity" if market == "shares" else "crypto"
    days = frame.index[200:]                          # warm-up for the 200-day and 52-week readings
    days = days[days.dayofweek == 4] if market == "shares" else days[::7]
    if months is not None:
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


def run_shard(market: str, shard: int, shards: int, out_json: str, data_dir: str = "data_in") -> int:
    d = Path(data_dir)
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
    if market == "shares" and shard == 0 and "SPY" in bench:     # the must-pass index, from 1993 (not in the sample)
        res["SPY"] = labels_for("SPY", market, bench["SPY"], None, {})
    Path(out_json).write_text(json.dumps({"market": market, "assets": res}))
    print(f"{market} shard {shard}/{shards}: {len(res)} assets")
    return 0


def merge(out_dir: str) -> int:
    parts = [json.loads(p.read_text()) for p in sorted(Path(out_dir).glob("part_*.json"))]
    table: dict = defaultdict(lambda: defaultdict(Counter))
    by_asset: dict = defaultdict(dict)
    for part in parts:
        m = part["market"]
        for a, gs in part["assets"].items():
            by_asset[m][a] = gs
            for g, rows in gs.items():
                table[(g, m)]["all"].update(lab for _, lab in rows)
    cal = {}
    for (g, m), c in sorted(table.items()):
        n = sum(c["all"].values())
        cal[f"{g}|{m}"] = {"readings": n, "share": {k: round(v / n, 4) for k, v in c["all"].most_common()},
                           "unknown": round(c["all"].get("unknown", 0) / n, 4) if n else None}
    checks = []
    for g, m, a, (d0, d1), want in MUST_PASS:
        rows = [lab for day, lab in by_asset.get(m, {}).get(a, {}).get(g, []) if d0 <= day <= d1]
        hit = sum(lab in want for lab in rows)
        checks.append({"group": g, "market": m, "asset": a, "from": d0, "to": d1, "want": sorted(want),
                       "read": dict(Counter(rows)), "pass": bool(rows) and hit / len(rows) >= 0.5})
    out = {"dev_end": DEV_END, "calibration": cal, "must_pass": checks}
    Path(out_dir, "calibration.json").write_text(json.dumps(out, indent=1))
    lines = ["# Group calibration, development data (to 31 Dec 2020)", "", "| Group | Market | Readings | Unknown | Labels |",
             "|---|---|---|---|---|"]
    for k, v in cal.items():
        g, m = k.split("|")
        labs = ", ".join(f"{a} {b:.0%}" for a, b in v["share"].items() if a != "unknown")
        lines.append(f"| {g[8:]} | {m} | {v['readings']} | {v['unknown']:.1%} | {labs} |")
    lines += ["", "## Must-pass", ""] + [f"- {'PASS' if c['pass'] else 'FAIL'}: {c['group'][8:]} {c['asset']} "
                                         f"{c['from']} to {c['to']}, want {c['want']}, read {c['read']}" for c in checks]
    Path(out_dir, "calibration.md").write_text("\n".join(lines) + "\n")
    print(f"{len(cal)} group-market rows, {sum(c['pass'] for c in checks)}/{len(checks)} must-pass")
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "merge":
        sys.exit(merge(sys.argv[2]))
    sys.exit(run_shard(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]))
