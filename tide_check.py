"""The Tide's must-pass (brief v3, section 2), on the point-in-time history (tides_history.build), from 2002.

Every case needs the SHOWN label (5 closes to change) to hold for at least 5 straight trading days inside its window.
Runs twice: as specified, and with the Baa level not voting (the brief's fixed fail rule), and reports both.
Anything after 29 Oct 2024 (Apr 2025, today) is one look, reported. Prints a report; nothing is saved.
"""
from __future__ import annotations

import os
import sys

import pandas as pd

import tides as td
import tides_history as th

GOING_OUT = (("Oct 2008", "2008-10-01", "2008-10-31"), ("Aug 2011", "2011-08-01", "2011-08-31"),
             ("Aug 2015", "2015-08-01", "2015-08-31"), ("Dec 2018", "2018-12-01", "2018-12-31"),
             ("Mar 2020", "2020-03-01", "2020-03-31"), ("2022 Jan-Jun", "2022-01-01", "2022-06-30"),
             ("2022 Aug-Oct", "2022-08-01", "2022-10-31"), ("Mar 2023", "2023-03-01", "2023-03-31"),
             ("Aug 2024", "2024-08-01", "2024-08-31"))
COMING_IN = (("2013", "2013-01-01", "2013-12-31"), ("2017", "2017-01-01", "2017-12-31"),
             ("2023 H2", "2023-07-01", "2023-12-31"))
HOLD = 5


def longest_run(labels: pd.Series, want: str) -> int:
    best = run = 0
    for v in labels:
        run = run + 1 if v == want else 0
        best = max(best, run)
    return best


def report(table: pd.DataFrame, name: str) -> list[str]:
    fails = []
    print(f"\n## {name}")

    def case(label, a, z, want):
        w = table.loc[a:z]
        if not len(w):
            print(f"- NO DATA  {label}")
            fails.append(label)
            return
        n = longest_run(w["tide"], want)
        raw = int((w["tide_raw"] == want).sum())
        ok = n >= HOLD
        print(f"- {'PASS' if ok else 'FAIL'}  {label} {want}: longest shown run {n} days; raw '{want}' on {raw} of "
              f"{len(w)} days; score min {w['tide_score'].min():+.2f}, max {w['tide_score'].max():+.2f}")
        if not ok:
            fails.append(label)

    for label, a, z in GOING_OUT:
        case(label, a, z, "out")
    for label, a, z in COMING_IN:
        case(label, a, z, "in")
    y = table.loc["2017"]
    share = (y["tide"] == "out").mean()
    ok = share < 0.25
    print(f"- {'PASS' if ok else 'FAIL'}  2017 false alarms: out on {share:.0%} of days (limit under 25%)")
    if not ok:
        fails.append("2017 false alarms")

    print("\nOne look after 29 Oct 2024 (expected Apr 2025: going out):")
    w = table.loc["2025-04-01":"2025-04-30"]
    print(f"- Apr 2025: longest shown 'out' run {longest_run(w['tide'], 'out')} days; "
          f"states {w['tide'].value_counts().to_dict()}")
    print(f"- latest ({table.index[-1].date()}): {table['tide'].iloc[-1]} ({table['tide_score'].iloc[-1]:+.2f})")

    print("\nShare of days per year (in / slack / out), and flips back within 10 days:")
    for year, g in table.groupby(table.index.year):
        sh = g["tide"].value_counts(normalize=True)
        turns = g["tide"] != g["tide"].shift()
        idx = [i for i, t in enumerate(turns) if t][1:]
        quick = sum(1 for a, b in zip(idx, idx[1:]) if b - a <= 10)
        print(f"- {year}: in {sh.get('in', 0):.0%}, slack {sh.get('slack', 0):.0%}, out {sh.get('out', 0):.0%}; "
              f"{len(idx)} turns, {quick} reversed within 10 days")

    rules = [c for c in table.columns if c.endswith("_rule")]
    if rules:
        print("\nDays each rule bit: " + ", ".join(f"{c[:-5]} {int(table[c].notna().sum())}" for c in rules))
    print(f"\n{name}: {'ALL MUST-PASS CASES PASS' if not fails else 'FAILED: ' + ', '.join(fails)}")
    return fails


def main() -> int:
    end = (pd.Timestamp.now() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    raw = th.fetch(end, log=lambda m: None)
    for sym in ("HYG", "IEI", "XLI", "XLB", "XLY", "XLP", "XLU", "SPY", "ETH-USD", "^VIX3M"):
        s = raw.get(sym)
        print(f"- {sym}: from {s.index.min().date() if s is not None and len(s) else 'none'}")
    baa = raw.get("fred:BAA10Y")
    print(f"- Baa spread: from {baa.index.min().date() if baa is not None and len(baa) else 'none'}")
    table, _ = th.build(raw, end)
    fails = report(table, "As specified")
    keep = td.BAA_CAPS
    td.BAA_CAPS = ()
    try:
        table2, _ = th.build(raw, end)
    finally:
        td.BAA_CAPS = keep
    report(table2, "Baa level not voting (the brief's fail rule)")
    return 1 if fails else 0


if __name__ == "__main__":
    if not os.environ.get("FRED_API_KEY"):
        sys.exit("FRED_API_KEY is needed (inflation's first-release dates)")
    sys.exit(main())
