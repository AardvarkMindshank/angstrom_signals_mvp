"""
Cycle finder study (11 Dec 2026): which shares, sectors and commodities move in cycles, where is each one in its
cycle now, and does "buy near the low of the cycle, sell near the high" work on prices it has not seen? Asked by
Angus for George ("a flexible sine wave": no fixed slope, no fixed period).

Every rule below was written down before any result was seen, and is not to be tuned on the results.

The fit (at each month-end, using only the prices up to that day)
- Work on the log of the price. For every trial period P from 60 to 378 trading days (about 3 to 18 months, 30
  steps evenly spaced on a log scale), fit, over the last max(2P, 252) days:
      log price = a + b t + c t^2 + A sin(2 pi t / P) + B cos(2 pi t / P)
  by least squares with weights rising linearly from the oldest day to today (recent days count more).
  The curve (a, b, c) is the flexible trend; the sine is the cycle. Fitting afresh every month lets the period,
  size and timing drift.
- Cycle strength: the share of what is left after the trend that the sine explains (partial R^2). The period with
  the highest strength is that month's cycle.
- Chance level: a random walk (no cycles at all) also shows a "best" sine. The same fit on 3,000 random walks gives
  the strength that pure chance reaches 95% of the time, for each window length. A month is "cyclic" only above it.
- Phase: where today sits on the fitted sine, 0-360 degrees (0 = rising through the middle, 90 = top, 180 = falling
  through the middle, 270 = bottom). Buy zone: 225-315 (around the bottom). Sell zone: 45-135 (around the top).
- Second chance level (added 11 Dec 2026 before the full run: a trial on 35 saved shares, 2016-2026, found fewer
  "cyclic" months than chance allows, 1% against 5%, so random walks are a poor yardstick for real prices): for each
  asset, the same fit on 300 series made by shuffling that asset's own daily moves (same sizes and fat tails, no
  order, so no cycles). "Cyclic (own)" = above that asset's own 95% level. Both are reported; the test tables use
  the original level and repeat the key line with the second.
- Projected move: A-and-B sine value a quarter of a period ahead minus today's, in log terms.

The test (does the cycle carry on?)
- Outcome: log return from the next close over the next quarter of the period (at least 15, at most 95 trading
  days), minus the average of the whole list over the same days (so a market-wide move doesn't count).
- Development: month-ends 2003-2018. Evaluation: 2019 to the latest (looked at once).
- Reported: average outcome in the buy zone minus the sell zone, for cyclic months and for all months; the rank
  correlation between projected move and outcome; 95% intervals from resampling whole months in blocks of 6.
- Is it more than "below the trend line comes back"? The same test with the simple gap between price and its trend
  (no sine), and the projected move's correlation after taking that gap out.
- Do cycles last? The 15 assets most often cyclic in development, and how their buy-minus-sell gap did in evaluation.
- Today: the cycle, phase and zone of every asset whose latest month is cyclic, for George.

    python cycle_finder.py fetch <folder>          downloads (needs the internet: GitHub runner)
    python cycle_finder.py study <folder> <out>    writes <out>/report.md, <out>/summary.json, <out>/today.json
"""
from __future__ import annotations

from research_guard import cut as _holdout_cut   # 🔒 data from 30 Oct 2024 on is never read (Angus, 12 Dec 2026)
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

UNIVERSE = {
    "sectors": ["XLE", "XLB", "XLI", "XLF", "XLK", "XLY", "XLP", "XLU", "XLV", "SMH", "XHB", "KRE", "XME", "IYT"],
    "commodities": ["GC=F", "SI=F", "CL=F", "NG=F", "HG=F", "ZC=F", "ZW=F", "ZS=F", "KC=F", "SB=F", "CT=F", "LE=F"],
    "cyclical shares": ["CAT", "DE", "FCX", "NUE", "AA", "LYB", "MOS", "MU", "AMAT", "LRCX", "INTC", "TXN", "F",
                        "LEN", "DHI", "PHM", "XOM", "CVX", "COP", "SLB", "HAL", "OXY", "NEM", "BA", "GE", "JPM",
                        "BAC", "C", "GS", "MS", "HD", "NKE", "MAR", "CCL", "RCL", "UNP", "CSX", "FDX", "UPS", "X"],
    "steady shares": ["KO", "PG", "JNJ", "PEP", "WMT", "MCD", "VZ", "T", "DUK", "SO", "CL", "MRK"],
    "growth shares": ["AAPL", "MSFT", "NVDA", "AMZN", "ORCL", "CSCO", "ADBE", "QCOM"],
}
START = "1999-01-01"
DEV_FROM, SPLIT = "2003-01-01", "2019-01-01"
PERIODS = np.unique(np.round(np.geomspace(60, 378, 30)).astype(int))
NULL_RUNS, OWN_RUNS, SEED, BLOCK, BOOT = 3000, 300, 11, 6, 2000
BUY, SELL = (225, 315), (45, 135)


# ------------------------------------------------------------------------------------------------ data

def fetch(folder: Path) -> None:
    import yfinance as yf

    folder.mkdir(parents=True, exist_ok=True)
    for group, syms in UNIVERSE.items():
        for sym in syms:
            try:
                f = yf.Ticker(sym).history(start=START, interval="1d", auto_adjust=True)
                s = f["Close"].dropna()
                idx = pd.to_datetime(s.index)
                s.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
                s = s[~s.index.duplicated(keep="last")].astype(float)
                s.rename("close").to_frame().to_csv(folder / f"{sym}.csv.gz", index_label="date")
                print(f"{group} {sym}: {len(s)} days from {s.index[0].date()}")
            except Exception as exc:
                print(f"{group} {sym}: failed ({str(exc)[:100]})")


def load(folder: Path, sym: str) -> pd.Series | None:
    p = folder / f"{sym}.csv.gz"
    if not p.exists():
        return None
    s = pd.read_csv(p, parse_dates=["date"]).set_index("date")["close"].sort_index()
    s = s[s > 0]
    r = s.pct_change()
    return _holdout_cut(s[~((r.abs() > 0.6) & (r.shift(-1).abs() > 0.35))])


# ------------------------------------------------------------------------------------------------ the fit

_design: dict = {}


def design(n: int, P: int):
    """Weighted design matrices for a window of n days ending today (t = 0 today, negative before)."""
    key = (n, P)
    if key not in _design:
        t = np.arange(-n + 1, 1, dtype=float)
        ts = t / n
        w = np.sqrt(np.linspace(1.0 / n, 1.0, n))
        trend = np.column_stack([np.ones(n), ts, ts ** 2])
        sc = np.column_stack([np.sin(2 * np.pi * t / P), np.cos(2 * np.pi * t / P)])
        Xt, Xf = trend * w[:, None], np.column_stack([trend, sc]) * w[:, None]
        _design[key] = (w, np.linalg.pinv(Xt), np.linalg.pinv(Xf), Xt, Xf)
    return _design[key]


def fit_one(y: np.ndarray, P: int) -> tuple[float, float, float, float]:
    """(strength, phase in degrees, projected move a quarter-period ahead, gap to trend today) for one period."""
    n = min(max(2 * P, 252), len(y))
    yy = y[-n:]
    w, pt, pf, Xt, Xf = design(n, P)
    yw = yy * w
    bt = pt @ yw
    rt = yw - Xt @ bt
    bf = pf @ yw
    rf = yw - Xf @ bf
    ss_t = float(rt @ rt)
    strength = 1 - float(rf @ rf) / ss_t if ss_t > 0 else 0.0
    A, B = bf[3], bf[4]
    theta = np.arctan2(B, A)                          # A sin x + B cos x = R sin(x + theta); today x = 0
    phase = float(np.degrees(theta) % 360)
    proj = float(np.hypot(A, B) * (np.sin(np.pi / 2 + theta) - np.sin(theta)))
    gap = float(yy[-1] - (bt[0] + bt[1] * 0 + bt[2] * 0))  # trend value today: ts = 0
    return strength, phase, proj, gap


def best_fit(y: np.ndarray) -> dict:
    best = None
    for P in PERIODS:
        if len(y) < min(max(2 * P, 252), 2 * P):
            continue
        s, ph, pr, gap = fit_one(y, int(P))
        if best is None or s > best["strength"]:
            best = {"period": int(P), "strength": s, "phase": ph, "proj": pr, "gap": gap}
    return best


def null_levels() -> dict:
    """95th percentile of the best strength on random walks, by window set (the fit uses windows set by P)."""
    rng = np.random.default_rng(SEED)
    vals = []
    for _ in range(NULL_RUNS):
        y = np.cumsum(rng.standard_t(4, 800) * 0.01)
        vals.append(best_fit(y)["strength"])
    return {"p95": float(np.percentile(vals, 95)), "p50": float(np.percentile(vals, 50))}


def own_levels(logp: pd.DataFrame) -> dict:
    """Each asset's own 95% level: the best strength on its daily moves shuffled (800 days each)."""
    rng, out = np.random.default_rng(SEED + 1), {}
    for s in logp.columns:
        r = logp[s].diff().dropna().values
        vals = [best_fit(np.cumsum(rng.choice(r, 800, replace=True)))["strength"] for _ in range(OWN_RUNS)]
        out[s] = float(np.percentile(vals, 95))
    return out


# ------------------------------------------------------------------------------------------------ study

def zone(phase: float) -> str:
    if BUY[0] <= phase < BUY[1]:
        return "buy"
    if SELL[0] <= phase < SELL[1]:
        return "sell"
    return "between"


def block_boot(df: pd.DataFrame, stat) -> tuple[float, float, float]:
    months = np.array(sorted(df["month"].unique()))
    if len(months) < 12:
        return float("nan"), float("nan"), float("nan")
    est = stat(df)
    groups = {m: g for m, g in df.groupby("month")}
    rng, out = np.random.default_rng(SEED), []
    nb = int(np.ceil(len(months) / BLOCK))
    for _ in range(BOOT):
        starts = rng.integers(0, len(months), nb)
        pick = [months[(s + k) % len(months)] for s in starts for k in range(BLOCK)][:len(months)]
        v = stat(pd.concat([groups[m] for m in pick], ignore_index=True))
        if np.isfinite(v):
            out.append(v)
    lo, hi = np.percentile(out, [2.5, 97.5]) if out else (float("nan"), float("nan"))
    return float(est), float(lo), float(hi)


def gap_stat(df):
    b, s = df.loc[df["zone"] == "buy", "out"], df.loc[df["zone"] == "sell", "out"]
    return b.mean() - s.mean() if len(b) > 5 and len(s) > 5 else float("nan")


def corr_stat(col):
    def f(df):
        return df[col].rank().corr(df["out"].rank()) if len(df) > 20 else float("nan")
    return f


def partial_stat(df):
    """Rank correlation of projected move and outcome after taking out the gap to trend (both ranked)."""
    if len(df) < 30:
        return float("nan")
    x, z, y = df["proj"].rank().values, df["gap"].rank().values, df["out"].rank().values
    Z = np.column_stack([np.ones(len(z)), z])
    rx = x - Z @ np.linalg.lstsq(Z, x, rcond=None)[0]
    ry = y - Z @ np.linalg.lstsq(Z, y, rcond=None)[0]
    return float(np.corrcoef(rx, ry)[0, 1])


def study(folder: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    groups = {s: g for g, ss in UNIVERSE.items() for s in ss}
    prices = {s: load(folder, s) for s in groups}
    prices = {s: p for s, p in prices.items() if p is not None and len(p) > 600}
    logp = pd.DataFrame({s: np.log(p) for s, p in prices.items()}).sort_index()
    days = logp.index
    month_ends = pd.Series(days, index=days).groupby(days.to_period("M")).last().values
    month_ends = [pd.Timestamp(m) for m in month_ends if pd.Timestamp(m) >= pd.Timestamp(DEV_FROM)]
    level = null_levels()
    own = own_levels(logp)
    pos = {d: i for i, d in enumerate(days)}
    daily = logp.diff()
    mkt = daily.mean(axis=1, skipna=True).fillna(0).cumsum()      # the list's average, in log terms

    rows = []
    for m in month_ends:
        i = pos[m]
        for s in logp.columns:
            y = logp[s].iloc[:i + 1].dropna().values
            if len(y) < 2 * PERIODS[0] + 252 or not np.isfinite(logp[s].iloc[i]):
                continue
            f = best_fit(y)
            if f is None:
                continue
            h = int(min(max(round(f["period"] / 4), 15), 95))
            j0, j1 = i + 1, i + 1 + h
            o = np.nan
            if j1 < len(days) and np.isfinite(logp[s].iloc[j0]) and np.isfinite(logp[s].iloc[j1]):
                o = (logp[s].iloc[j1] - logp[s].iloc[j0]) - (mkt.iloc[j1] - mkt.iloc[j0])
            rows.append({"month": m, "asset": s, "group": groups[s], **f, "cyclic": f["strength"] > level["p95"],
                         "cyclic_own": f["strength"] > own[s],
                         "zone": zone(f["phase"]), "h": h, "out": o})
    df = pd.DataFrame(rows)
    done = df.dropna(subset=["out"])
    dev = done[done["month"] < pd.Timestamp(SPLIT)]
    ev = done[done["month"] >= pd.Timestamp(SPLIT)]

    L = ["# Cycle finder study", "",
         f"{len(prices)} assets; month-ends from {DEV_FROM}; development before {SPLIT}, evaluation after (one look). "
         "Rules fixed before any result was seen (see cycle_finder.py).", "",
         f"Chance level: a random walk reaches a cycle strength of {level['p95']:.2f} 5% of the time "
         f"(median {level['p50']:.2f}). Months above {level['p95']:.2f} count as cyclic.", ""]
    summary = {"chance": level, "assets": len(prices)}

    L += ["## How often things look cyclic", "",
          "| Group | Asset-months | Share cyclic (dev) | Share cyclic (eval) | Share cyclic, own level (dev / eval) | Typical period (days) |", "| --- | --- | --- | --- | --- | --- |"]
    for g in UNIVERSE:
        a, b = dev[dev["group"] == g], ev[ev["group"] == g]
        allg = done[done["group"] == g]
        if len(allg):
            L.append(f"| {g} | {len(allg)} | {a['cyclic'].mean() * 100:.0f}% | {b['cyclic'].mean() * 100:.0f}% | "
                     f"{a['cyclic_own'].mean() * 100:.0f}% / {b['cyclic_own'].mean() * 100:.0f}% | "
                     f"{allg.loc[allg['cyclic'], 'period'].median() if allg['cyclic'].any() else float('nan'):.0f} |")
    L += ["", "(5% would be expected from chance alone.)", ""]

    L += ["## Does the cycle carry on?", "",
          "Outcome: return over the next quarter of the cycle, against the whole list. Buy zone = near the bottom of "
          "the fitted cycle, sell zone = near the top. Differences are in percentage points; brackets are 95% intervals.", "",
          "| Window | Months | Buy minus sell (cyclic months) | Buy minus sell (all months) | Projected move vs outcome, rank correlation (cyclic) | Gap below trend vs outcome (cyclic) | Projected move after taking out the gap (cyclic) |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    summary["test"] = {}
    for name, part in (("Development", dev), ("Evaluation", ev)):
        cyc = part[part["cyclic"]]
        g1 = block_boot(cyc, gap_stat)
        g2 = block_boot(part, gap_stat)
        c1 = block_boot(cyc, corr_stat("proj"))
        c2 = block_boot(cyc.assign(gap=-cyc["gap"]), corr_stat("gap"))
        c3 = block_boot(cyc, partial_stat)
        fmt = lambda t, k=100: f"{t[0] * k:+.2f} [{t[1] * k:+.2f}, {t[2] * k:+.2f}]"
        L.append(f"| {name} | {part['month'].nunique()} | {fmt(g1)} | {fmt(g2)} | {fmt(c1, 1)} | {fmt(c2, 1)} | {fmt(c3, 1)} |")
        summary["test"][name] = {"buy_minus_sell_cyclic": g1, "buy_minus_sell_all": g2, "corr_proj": c1,
                                 "corr_gap": c2, "partial_proj": c3, "n_cyclic": int(len(cyc)), "n_all": int(len(part))}
    L += ["", "With each asset's own chance level instead (cyclic-own months):", "",
          "| Window | Asset-months | Buy minus sell | Projected move vs outcome | Projected move after taking out the gap |",
          "| --- | --- | --- | --- | --- |"]
    for name, part in (("Development", dev), ("Evaluation", ev)):
        cyc = part[part["cyclic_own"]]
        g1, c1, c3 = block_boot(cyc, gap_stat), block_boot(cyc, corr_stat("proj")), block_boot(cyc, partial_stat)
        fmt = lambda t, k=100: f"{t[0] * k:+.2f} [{t[1] * k:+.2f}, {t[2] * k:+.2f}]"
        L.append(f"| {name} | {len(cyc)} | {fmt(g1)} | {fmt(c1, 1)} | {fmt(c3, 1)} |")
        summary["test"][name + " (own level)"] = {"buy_minus_sell": g1, "corr_proj": c1, "partial_proj": c3, "n": int(len(cyc))}
    L += ["", "By group (cyclic months, buy minus sell, percentage points):", "",
          "| Group | Development | Evaluation |", "| --- | --- | --- |"]
    for g in UNIVERSE:
        a = dev[(dev["group"] == g) & dev["cyclic"]]
        b = ev[(ev["group"] == g) & ev["cyclic"]]
        L.append(f"| {g} | {gap_stat(a) * 100:+.2f} ({len(a)}) | {gap_stat(b) * 100:+.2f} ({len(b)}) |")
    L.append("")

    # persistence
    share = dev.groupby("asset")["cyclic"].mean().sort_values(ascending=False)
    top = list(share.index[:15])
    L += ["## Do cycles last?", "",
          "The 15 assets most often cyclic in development, and how their buy-minus-sell gap did in evaluation.", "",
          "| Asset | Group | Cyclic (dev) | Cyclic (eval) | Typical period | Buy minus sell, dev | Buy minus sell, eval |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    pers = []
    for s in top:
        a, b = dev[dev["asset"] == s], ev[ev["asset"] == s]
        ga, gb = gap_stat(a[a["cyclic"]]), gap_stat(b[b["cyclic"]])
        pers.append({"asset": s, "dev_share": float(share[s]), "eval_share": float(b["cyclic"].mean()) if len(b) else None,
                     "gap_dev": ga, "gap_eval": gb})
        per = a.loc[a["cyclic"], "period"].median()
        L.append(f"| {s} | {groups[s]} | {share[s] * 100:.0f}% | {b['cyclic'].mean() * 100:.0f}% | {per:.0f} | "
                 f"{ga * 100:+.2f} | {gb * 100:+.2f} |")
    top_ev = ev[ev["asset"].isin(top) & ev["cyclic"]]
    rest_ev = ev[~ev["asset"].isin(top) & ev["cyclic"]]
    tg, rg = block_boot(top_ev, gap_stat), block_boot(rest_ev, gap_stat)
    L += ["", f"Evaluation, cyclic months, buy minus sell: these 15 {tg[0] * 100:+.2f} [{tg[1] * 100:+.2f}, {tg[2] * 100:+.2f}]; "
          f"all others {rg[0] * 100:+.2f} [{rg[1] * 100:+.2f}, {rg[2] * 100:+.2f}].", ""]
    summary["persistence"] = {"top": pers, "top_eval_gap": tg, "rest_eval_gap": rg}

    # today
    last = df[df["month"] == df["month"].max()]
    now = last[last["cyclic"] | last["cyclic_own"]].sort_values("strength", ascending=False)
    L += [f"## Today (month-end {pd.Timestamp(df['month'].max()).date()})", "",
          "| Asset | Group | Cycle (days) | Strength | Own 95% level | Phase | Zone |", "| --- | --- | --- | --- | --- | --- | --- |"]
    today = []
    for _, r in now.iterrows():
        L.append(f"| {r['asset']} | {r['group']} | {r['period']} | {r['strength']:.2f} | {own[r['asset']]:.2f} | {r['phase']:.0f} | {r['zone']} |")
        today.append({k: (r[k].isoformat() if k == "month" else r[k]) for k in ("asset", "group", "period", "strength", "phase", "zone", "month")})
    L.append("")

    (out / "report.md").write_text("\n".join(L))
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    (out / "today.json").write_text(json.dumps(today, indent=1, default=str))
    print("\n".join(L[:60]))


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["fetch", "study"])
    p.add_argument("folder")
    p.add_argument("out", nargs="?")
    a = p.parse_args(argv)
    if a.cmd == "fetch":
        fetch(Path(a.folder))
    else:
        study(Path(a.folder), Path(a.out or "out/cycle_finder"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
