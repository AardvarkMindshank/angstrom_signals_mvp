"""
🕵️ What followed insider buying (6 Dec 2026, agreed with Angus). Asked once, fixed before looking at any result:

  1. opportunistic   an open-market purchase by a director or officer, outside their usual pattern, became public
  2. cluster         two or more different insiders' opportunistic purchases became public within 30 days
  3. routine         a purchase by an insider who bought in the same month in each of the 3 years before (the control:
                     the research says these predict almost nothing; if it "works" too, something is wrong)

Measured as What followed measures a Set (what_followed.py): from the close after the day the filing became public,
against the same stock's ordinary days in the same year on the same side of its 200-day average, pooled across
stocks by calendar date, corrected for the six tests (3 conditions × 2 measures) with Holm. Two horizons, each its
own run: 10 trading days (What followed's usual) and 21 (about a month, the research's horizon).

Stocks: the fixed Soundings sample (200 S&P 500 members at the start of 2016, later leavers included), prices to
29 Oct 2024. Nothing from the protected hold-out is read. The day used is the FILING date (when anyone could know),
never the trade date.

  python insider_study.py <purchases.csv.gz> <prices folder> <out folder>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import soundings_equity_prices as sep  # noqa: E402
import what_followed as wf  # noqa: E402
import what_followed_run as wr  # noqa: E402

START = "2016-01-01"
CLUSTER_DAYS = 30
SETS = {"insider:opportunistic": "Opportunistic insider purchase",
        "insider:cluster": "Two or more insiders buying (opportunistic)",
        "insider:routine": "Routine insider purchase (control)"}


def classify(p: pd.DataFrame) -> pd.DataFrame:
    """routine: the same insider (SEC person number) bought in the same calendar month in each of the 3 prior years.
    Only earlier years are looked at, so nothing later leaks in."""
    p = p.copy()
    t = pd.to_datetime(p["traded"])
    p["y"], p["m"] = t.dt.year, t.dt.month
    have = set(zip(p["owner_cik"], p["y"], p["m"]))
    p["routine"] = [all((o, y - k, m) in have for k in (1, 2, 3)) for o, y, m in zip(p["owner_cik"], p["y"], p["m"])]
    return p


def symbols_for(ticker: str) -> set[str]:
    """The ticker a price file is saved under, and the older tickers of the same company."""
    return {ticker} | {old.replace(".", "-") for old, new in sep.RENAMED.items() if new == ticker}


def answers(days: pd.DatetimeIndex, filed: pd.DataFrame, kind: str) -> pd.Series:
    """Yes / No for every trading day of one stock."""
    yes = pd.Series(False, index=days)
    if kind == "routine":
        hits = filed[filed["routine"]]
    else:
        hits = filed[~filed["routine"]]
    if hits.empty:
        return yes.map({True: "yes", False: "no"})
    # each filing counts from the first trading day on or after its filing date
    pos = days.searchsorted(pd.to_datetime(hits["filed"]))
    hits = hits.assign(day=[days[i] if i < len(days) else pd.NaT for i in pos]).dropna(subset=["day"])
    if kind == "cluster":
        for d in sorted(set(hits["day"])):
            recent = hits[(hits["day"] <= d) & (hits["day"] > d - pd.Timedelta(days=CLUSTER_DAYS))]
            if recent["owner_cik"].nunique() >= 2:
                yes[d] = True
    else:
        yes[sorted(set(hits["day"]))] = True
    return yes.map({True: "yes", False: "no"})


def main(argv=None) -> int:
    purchases, prices, out = (argv or sys.argv[1:])[:3]
    p = pd.read_csv(purchases, dtype=str)
    p = classify(p[p["owner_cik"].notna()])
    Path(out).mkdir(parents=True, exist_ok=True)
    tickers = wr.symbols(prices)
    per_horizon = {}
    for horizon in (10, 21):
        wf.HORIZON = horizon                         # test() sizes its resampling blocks from it
        per_set = {k: [] for k in SETS}
        matched, events = 0, {k: 0 for k in SETS}
        for sym in tickers:
            frame = wr.raw(prices, sym)
            table = wf.outcomes(frame, horizon=horizon)
            table.index = table.index.tz_localize(None).normalize() if table.index.tz is not None else table.index.normalize()
            days = table.index[table.index >= START]
            mine = p[p["ticker"].isin(symbols_for(sym))]
            if mine.empty:
                continue
            matched += 1
            for key in SETS:
                kind = key.split(":")[1]
                a = answers(days, mine, kind)
                events[key] += int((a == "yes").sum())
                rows = wf.differences(a, table.loc[days])
                if not rows.empty:
                    rows["asset"], rows["kind"] = sym, "equity"
                    per_set[key].append(rows)
        per_set = {k: (pd.concat(v, ignore_index=True) if v else pd.DataFrame()) for k, v in per_set.items()}
        result = wf.study(per_set, {k: "directional" for k in SETS})
        result.update({"horizon": horizon, "stocks": len(tickers), "stocks_with_purchases": matched,
                       "yes_days": events, "through": wr.CUT.strftime("%Y-%m-%d"), "start": START})
        for k, s in result["sets"].items():
            s["name"] = SETS[k]
        per_horizon[horizon] = result
        print(f"\n=== {horizon} trading days: {matched} of {len(tickers)} stocks had director/officer purchases ===")
        for k, s in result["sets"].items():
            print(f"\n{SETS[k]}: {s['verdict']} ({s.get('episodes', 0)} episodes, {s.get('weeks', 0)} weeks, "
                  f"{s.get('assets', 0)} stocks)")
            if s.get("plain"):
                print("  " + ", ".join(f"{a} {b:.3f}" for a, b in s["plain"].items()))
            for m, t in (s.get("tests") or {}).items():
                print(f"  {m}: estimate {t.get('estimate')}, 95% {t.get('ci95')}, p {t.get('p_two_sided')}, "
                      f"Holm {t.get('holm_passed')}, consistency {t.get('consistency')}")
    summary = {"purchases": int(len(p)), "routine_share": round(float(p["routine"].mean()), 3), "results": per_horizon}
    Path(out, "insider_study.json").write_text(json.dumps(summary, indent=1, default=float))
    print(f"\n{len(p)} purchases, {summary['routine_share']:.0%} routine")
    return 0


if __name__ == "__main__":
    sys.exit(main())
