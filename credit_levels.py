"""Fix the Tide's credit levels and the crypto sea-state bands BEFORE any must-pass run (brief v3).

Credit (quant reviewer's rule): the 70th and 90th percentiles of 1997-2006 daily data, frozen.
  - High-yield spread (FRED BAMLH0A0HYM2) if FRED serves that history; it may only serve about 3 years now.
  - Baa spread (FRED BAA10Y): its own 1997-2006 percentiles, and the HY levels converted by a 1997-2006 fit.
Crypto: DVOL (Deribit) against Bitcoin's 30-day realised volatility, Apr 2021 - Dec 2022 only, so DVOL gets its own
bands at the same percentiles the realised bands sit at. Nothing after 2022 is looked at.

Prints a report only; nothing here is used by the app.
"""
from __future__ import annotations

import io
import math
import sys
import time

import numpy as np
import pandas as pd
import requests


def fred(series_id: str) -> pd.Series:
    r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": series_id}, timeout=30)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = ["date", "v"]
    df["date"] = pd.to_datetime(df["date"])
    df["v"] = pd.to_numeric(df["v"], errors="coerce")
    return df.dropna().set_index("date")["v"]


def credit() -> None:
    print("## Credit levels (frozen from 1997-2006)\n")
    hy = fred("BAMLH0A0HYM2")
    baa = fred("BAA10Y")
    print(f"- HY spread on FRED: {hy.index[0].date()} to {hy.index[-1].date()}, {len(hy)} days")
    print(f"- Baa spread on FRED: {baa.index[0].date()} to {baa.index[-1].date()}, {len(baa)} days\n")
    b = baa["1997":"2006"]
    print(f"- Baa 1997-2006: p70 {b.quantile(.7):.2f}%, p90 {b.quantile(.9):.2f}%")
    h = hy["1997":"2006"]
    if len(h) > 1000:
        both = pd.concat([h, b], axis=1, join="inner").dropna()
        both.columns = ["hy", "baa"]
        slope, icpt = np.polyfit(both["hy"], both["baa"], 1)
        p70, p90 = h.quantile(.7), h.quantile(.9)
        print(f"- HY 1997-2006: p70 {p70:.2f}%, p90 {p90:.2f}%")
        print(f"- Baa = {slope:.3f} x HY + {icpt:.3f} (1997-2006); HY levels as Baa: "
              f"{slope * p70 + icpt:.2f}%, {slope * p90 + icpt:.2f}%")
    else:
        print("- HY 1997-2006: NOT AVAILABLE on FRED (history cut); Baa only for history.")
    print("\nReadings at the reviewers' check dates (report only, not used to set anything):\n")
    for label, s in (("HY", hy), ("Baa", baa)):
        for a, z in (("2007-06-01", "2007-07-15"), ("2008-10-01", "2008-12-31"), ("2011-08-01", "2011-10-31"),
                     ("2016-01-15", "2016-02-29"), ("2020-03-01", "2020-04-15"), ("2022-01-01", "2022-12-31"),
                     ("2012-01-01", "2014-12-31"), ("2023-03-01", "2023-03-31"), ("2024-07-25", "2024-08-15")):
            w = s[a:z]
            if len(w):
                print(f"- {label} {a} to {z}: max {w.max():.2f}%, min {w.min():.2f}%")


def dvol() -> None:
    print("\n## Crypto: DVOL against realised volatility (Apr 2021 - Dec 2022 only)\n")
    rows, end = [], int(pd.Timestamp("2022-12-31").timestamp() * 1000)
    start = int(pd.Timestamp("2021-03-24").timestamp() * 1000)
    while end > start:
        r = requests.get("https://www.deribit.com/api/v2/public/get_volatility_index_data",
                         params={"currency": "BTC", "start_timestamp": start, "end_timestamp": end,
                                 "resolution": "1D"}, timeout=30)
        r.raise_for_status()
        res = r.json()["result"]
        data = res.get("data") or []
        if not data:
            break
        rows += data
        cont = res.get("continuation")
        if not cont or cont >= end:
            break
        end = cont
        time.sleep(0.3)
    if not rows:
        print("- DVOL: no data from Deribit")
        return
    dv = pd.Series({pd.to_datetime(t, unit="ms").normalize(): c for t, _o, _h, _l, c in rows}).sort_index()
    dv = dv[~dv.index.duplicated()]
    import yfinance as yf
    px = yf.download("BTC-USD", start="2020-12-01", end="2023-01-01", progress=False, auto_adjust=True)["Close"]
    px = px.squeeze()
    rv = np.log(px).diff().rolling(30).std() * math.sqrt(365) * 100
    rv.index = pd.to_datetime(rv.index).tz_localize(None).normalize()
    both = pd.concat([dv, rv], axis=1, join="inner").dropna()
    both.columns = ["dvol", "rv"]
    print(f"- {len(both)} days, {both.index[0].date()} to {both.index[-1].date()}")
    print(f"- median DVOL {both.dvol.median():.1f}, median realised {both.rv.median():.1f}")
    for lvl in (40, 60, 90):
        q = (both.rv < lvl).mean()
        print(f"- realised {lvl}% sits at percentile {q * 100:.0f}; DVOL at that percentile: "
              f"{both.dvol.quantile(q):.1f}")
    print(f"- DVOL 2021-05-19 to 2021-05-31 max {both.dvol['2021-05-19':'2021-05-31'].max():.1f}, "
          f"realised max {both.rv['2021-05-19':'2021-05-31'].max():.1f}")


if __name__ == "__main__":
    for step in (credit, dvol):
        try:
            step()
        except Exception as e:  # report and carry on
            print(f"\n{step.__name__} failed: {type(e).__name__}: {e}")
    sys.exit(0)
