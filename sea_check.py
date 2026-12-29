"""Calibration of the sea levels (docs/design/conditions.md). Everything is cut before the hold-out as it is read;
prints percentages, counts and constants only, never a price."""
import sys

import pandas as pd
import yfinance as yf

import sea_size as ss
from research_guard import HOLDOUT_FROM, cut

# Fixed before the run (quant-reviewer, 29 Dec 2026): kept if every mark passes; else set once, for both markets, to the 60th,
# 85th and 97th percentiles of the shares size (--fallback); if that fails too, the failure is reported and nothing is tuned.
BANDS = ((0.8, "calm"), (1.4, "moderate"), (2.5, "rough"), (float("inf"), "stormy"))
ORDER = ["calm", "moderate", "rough", "stormy"]


def closes(sym, start):
    f = yf.Ticker(sym).history(start=start, end=str(HOLDOUT_FROM.date()), interval="1d", auto_adjust=False)
    s = f["Close"].dropna()
    s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
    s = cut(s)
    assert s.index.max() < HOLDOUT_FROM
    return s


def band(x):
    return next(n for top, n in BANDS if x < top)


out = {}
for name, start in (("shares", "1993-01-29"), ("crypto", "2018-01-01")):
    s = closes(ss.MARKETS[name], start)
    r = ss.moves(s)
    normal = float(r.std())
    size = ss.sizes(s, normal)
    b = size.apply(band)
    if name == "shares" and "--fallback" in sys.argv:
        cuts = [round(float(size.quantile(q)), 2) for q in (.6, .85, .97)]
        BANDS = tuple(zip([*cuts, float("inf")], ORDER))
        b = size.apply(band)
        print("fallback bands", cuts)
    out[name] = b
    print(f"\n## {name}: {len(s)} days, {s.index.min().date()} to {s.index.max().date()}, normal {normal:.3f}%")
    print("quantiles of size:", {q: round(float(size.quantile(q)), 2) for q in (.5, .6, .75, .85, .9, .97)})
    print("days in each band %:", (b.value_counts(normalize=True).reindex(ORDER).fillna(0) * 100).round(1).to_dict())
    print("changes band day to day %:", round(float((b != b.shift()).iloc[1:].mean() * 100), 1))
    by = pd.crosstab(b.index.year, b, normalize="index").reindex(columns=ORDER).fillna(0) * 100
    print(by.round(0).astype(int).to_string())
    cases = {"shares": ["2008-10", "2011-08", "2015-08", "2018-02", "2020-03", "2023-03", "2024-08"],
             "crypto": ["2020-03", "2021-05", "2022-06", "2022-11", "2024-08"]}[name]
    for m in cases:
        print(f"{m}: largest size {size[m].max():.2f}, days {b[m].value_counts().to_dict()}")
def verdict(label, ok):
    print(("PASS " if ok else "FAIL ") + label)


print("\n## marks")
sh, cr = out["shares"], out["crypto"]
for m in ("2008-10", "2011-08", "2015-08", "2018-02", "2020-03"):
    verdict(f"shares stormy in {m}", (sh[m] == "stormy").any())
for m in ("2008-10", "2020-03"):
    verdict(f"shares stormy on half of {m}", (sh[m] == "stormy").mean() >= .5)
verdict("shares 2017: stormy under 2%, calm over 60%", (sh["2017"] == "stormy").mean() < .02 and (sh["2017"] == "calm").mean() > .6)
for m in ("2020-03", "2021-05", "2022-11"):
    verdict(f"crypto stormy in {m}", (cr[m] == "stormy").any())
for n, b in out.items():
    verdict(f"{n}: stormy 1-6%, calm 45-75%", .01 <= (b == "stormy").mean() <= .06 and .45 <= (b == "calm").mean() <= .75)
both = pd.concat({"shares": out["shares"], "crypto": out["crypto"]}, axis=1).sort_index()
both = both.asfreq("D")
both["shares"] = both["shares"].ffill()                    # shares keep their last session while shut
both = both.dropna()
idx = both.apply(lambda c: c.map(ORDER.index))
sea = idx.max(axis=1)
print("\n## combined (rougher), days %:", {ORDER[i]: round(float((sea == i).mean() * 100), 1) for i in range(4)})
print("changes day to day %:", round(float((sea != sea.shift()).iloc[1:].mean() * 100), 1),
      "| set by crypto alone %:", round(float((idx.crypto > idx.shares).mean() * 100), 1),
      "| by shares alone %:", round(float((idx.shares > idx.crypto).mean() * 100), 1))
v = closes("^VIX9D", "2011-01-01")
up = v / v.shift(5) - 1
print(f"\n## VIX9D: {len(v)} days from {v.index.min().date()}; percentiles 50/80/90/95:",
      [round(float(v.quantile(q)), 1) for q in (.5, .8, .9, .95)])
g = (v >= v.quantile(.9)) & (up >= .25)
print("gales days %:", round(float(g.mean() * 100), 1), "by year:", g.groupby(g.index.year).sum().to_dict())
