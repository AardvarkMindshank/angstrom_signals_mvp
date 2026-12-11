"""Sea state must-pass (brief v3, section 3), using the same functions as the app (tides.shares_sea, tides.crypto_sea).

Shares: storm at some point in Oct 2008, Aug 2011, Aug 2015, Feb 2018, Mar 2020; Mar 2023 at least rough; storm on under
5% of 2017's trading days; 2021 report-only. Crypto: storm in Mar 2020; storm on under 5% of 2023's days; May 2021,
Jun 2022 and Nov 2022 reported (in-sample for the DVOL bands). Apr 2025 and today: one look, reported.
Prints a report; exits 1 if a must-pass case fails.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

import tides as td
import tides_history as th

END = (pd.Timestamp.now() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")


def main() -> int:
    vix = th.fetch_yahoo("^VIX", "2007-01-01", END)
    v3m = th.fetch_yahoo("^VIX3M", "2007-01-01", END)
    btc = th.fetch_yahoo("BTC-USD", "2014-01-01", END)
    dvol = td.fetch_dvol("2021-03-24", END)
    print(f"VIX {vix.index[0].date()}..{vix.index[-1].date()}, VIX3M on Yahoo from {v3m.index[0].date()} "
          f"(used from {td.VIX3M_FROM.date()}, CBOE's start), "
          f"BTC from {btc.index[0].date()}, DVOL {len(dvol)} days from {dvol.index[0].date() if len(dvol) else '-'}")

    now = pd.Timestamp.now(tz="UTC").tz_localize(None)
    if now.hour < 22:                          # today's VIX close isn't final until after the US close
        vix = vix[vix.index < now.normalize()]
    print(f"VIX3M rows before CBOE's start ({td.VIX3M_FROM.date()}) dropped: {(v3m.index < td.VIX3M_FROM).sum()}")
    v3m = v3m[v3m.index >= td.VIX3M_FROM]
    days = vix.index
    v3 = v3m.reindex(days.union(v3m.index)).ffill(limit=5).reindex(days)
    print("\n## VIX and VIX3M closes on spot-check days")
    for a, z in (("2023-03-09", "2023-03-17"), ("2021-11-24", "2021-12-03"), ("2024-08-01", "2024-08-09")):
        for d in vix[a:z].index:
            print(f"- {d.date()}: VIX {vix[d]:.2f}, VIX3M {v3[d]:.2f}" + ("  (VIX above)" if vix[d] > v3[d] else ""))
    shares = pd.DataFrame([td.shares_sea(a, b) for a, b in zip(vix, v3)], index=days)

    cdays = btc.index
    rv = (td.realised_vol(btc) * 100).shift(1, freq="D").reindex(cdays)      # previous day's close, as in history
    dv = dvol.shift(1, freq="D").reindex(cdays) if len(dvol) else pd.Series(np.nan, index=cdays)
    crypto = pd.DataFrame([td.crypto_sea(d, r) if (pd.notna(d) or pd.notna(r)) else
                           {"state": None, "measure": None, "value": None} for d, r in zip(dv, rv)], index=cdays)

    fails = []

    def check(name, ok, detail):
        print(f"- {'PASS' if ok else 'FAIL'}  {name}: {detail}")
        if not ok:
            fails.append(name)

    print("\n## Shares")
    for label, a, z in (("Oct 2008", "2008-10-01", "2008-10-31"), ("Aug 2011", "2011-08-01", "2011-08-31"),
                        ("Aug 2015", "2015-08-01", "2015-08-31"), ("Feb 2018", "2018-02-01", "2018-02-28"),
                        ("Mar 2020", "2020-03-01", "2020-03-31")):
        w = shares[a:z]
        check(f"{label} storm", (w["state"] == "storm").any(),
              f"{(w['state'] == 'storm').sum()} storm days, VIX max {w['vix'].max():.1f}")
    w = shares["2023-03-01":"2023-03-31"]
    check("Mar 2023 at least rough", w["state"].isin(["rough", "storm"]).any(),
          f"states {w['state'].value_counts().to_dict()}, VIX max {w['vix'].max():.1f}, "
          f"stepped days {int(w['stepped'].sum())}")
    print("  Note: the VIX stayed just under VIX3M all month, so the sea reached only rough; the 'going out' signal in"
          " Mar 2023 rests on the Tide (credit momentum and fear), not the sea state.")
    y = shares.loc["2017"]
    share = (y["state"] == "storm").mean()
    check("2017 storm under 5% of days", share < 0.05, f"{(y['state'] == 'storm').sum()} of {len(y)} ({share:.1%})")
    y = shares.loc["2021"]
    print(f"- REPORT  2021: {(y['state'] == 'storm').sum()} storm days of {len(y)} "
          f"({(y['state'] == 'storm').mean():.1%}), of which {int((y['stepped'] & (y['state'] == 'storm')).sum())} "
          f"through the VIX3M step")
    print("  Note: the brief expected about 10-13 (both reviewers accepted it); that estimate was wrong. The VIX stayed"
          " under VIX3M through late Nov 2021 and was already 30+ on 1 Dec, so the real count is the one above.")

    print("\n## Crypto")
    w = crypto["2020-03-01":"2020-03-31"]
    check("Mar 2020 storm", (w["state"] == "storm").any(),
          f"{(w['state'] == 'storm').sum()} storm days ({w['measure'].dropna().unique().tolist()}), "
          f"max {w['value'].max():.0f}")
    y = crypto.loc["2023"]
    share = (y["state"] == "storm").mean()
    check("2023 storm under 5% of days", share < 0.05, f"{(y['state'] == 'storm').sum()} of {len(y)} ({share:.1%})")
    for label, a, z in (("May 2021", "2021-05-01", "2021-05-31"), ("Jun 2022", "2022-06-01", "2022-06-30"),
                        ("Nov 2022", "2022-11-01", "2022-11-30")):
        w = crypto[a:z]
        print(f"- REPORT (in-sample)  {label}: {w['state'].value_counts().to_dict()}, max {w['value'].max():.0f} "
              f"({w['measure'].dropna().unique().tolist()})")

    print("\n## One look: Apr 2025 and today")
    for name, frame in (("shares", shares), ("crypto", crypto)):
        w = frame["2025-04-01":"2025-04-30"]
        print(f"- {name} Apr 2025: {w['state'].value_counts().to_dict()}")
        last = frame.dropna(subset=["state"]).iloc[-1]
        print(f"- {name} today ({frame.dropna(subset=['state']).index[-1].date()}): {last['state']}")

    print("\n## Storm days per year")
    for name, frame in (("shares", shares), ("crypto", crypto)):
        per = frame.groupby(frame.index.year)["state"].apply(lambda s: int((s == "storm").sum()))
        print(f"- {name}: " + ", ".join(f"{y} {n}" for y, n in per.items()))
    st = shares.groupby(shares.index.year)["stepped"].sum()
    print("- shares days stepped up by the VIX3M rule: " + ", ".join(f"{y} {int(n)}" for y, n in st.items()))

    print(f"\n{'ALL MUST-PASS CASES PASS' if not fails else 'FAILED: ' + ', '.join(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
