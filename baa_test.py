"""Baa level: vote ("keep") or shown only ("show only")? Decided on 2002 to 29 Oct 2024 only; the hold-out is not read.

Design (quant review, 12 Dec 2026), fixed before the run:
- Two variants only: tides_history.build as specified, and with tides.BAA_CAPS = ().
- Main yardstick, a fixed gate: SPY 100% on "in", 50% on "slack", 0% on "out", the rest in T-bills (FRED DTB3, lagged
  a day). The label known after day t's close is traded at day t+1's close; 5 bp per unit of weight changed.
- Halves: Apr 2007 (HYG's start: before it the two variants are the same) to 2012, and 2013 to 29 Oct 2024.
- Default: "show only" (Angus's rule: simpler unless the complex version is shown to be needed; the trader agrees).
  "Keep" wins only if, in BOTH halves, its gate Sharpe is higher with the 90% block-bootstrap interval (63-day
  blocks) clear of zero, and its maximum drawdown is no more than 2 points worse. Otherwise "show only".
- Reported, not deciding: the days the variants disagree (by episode, SPY's next 21 and 63 days from t+1's close);
  average forward returns by label; a 200-day-average trend gate on SPY; the equity wind against SPY and the crypto
  wind against BTC (30 and 90 calendar days, from 2015).
One run; prints a report; saves nothing.
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

import tides as td
import tides_history as th

END = "2024-10-29"                    # the hold-out starts the next day: nothing after this is read
HALVES = (("2007-04-11", "2012-12-31"), ("2013-01-01", END))
WEIGHT = {"in": 1.0, "slack": 0.5, "out": 0.0}
COST = 0.0005
BLOCK, DRAWS = 63, 2000


def cut(raw: dict) -> dict:
    out = {}
    for k, v in raw.items():
        if isinstance(v, pd.Series):
            out[k] = v[v.index <= pd.Timestamp(END)]
        elif isinstance(v, pd.DataFrame) and "released" in v:
            out[k] = v[v["released"] <= pd.Timestamp(END)]
        else:
            out[k] = v
    return out


def gate(weight: pd.Series, ret: pd.Series, bill: pd.Series) -> pd.Series:
    """Daily returns of the gate: the weight decided at t is traded at t+1's close, so it earns day t+2's return."""
    w = weight.reindex(ret.index).ffill().shift(2)
    turn = w.diff().abs().fillna(0)
    return (w * ret + (1 - w) * bill - turn * COST).dropna()


def stats(r: pd.Series, bill: pd.Series, w: pd.Series | None = None) -> dict:
    ex = r - bill.reindex(r.index)
    eq = (1 + r).cumprod()
    dd = float((eq / eq.cummax() - 1).min())
    worst63 = float((eq / eq.shift(63) - 1).min())
    years = len(r) / 252
    return {"ret": float(eq.iloc[-1] ** (1 / years) - 1), "sharpe": float(ex.mean() / ex.std() * np.sqrt(252)),
            "maxdd": dd, "worst63": worst63, "invested": None if w is None else float(w.reindex(r.index).mean())}


def sharpe_diff_ci(a: pd.Series, b: pd.Series, bill: pd.Series, seed: int = 7) -> tuple[float, float, float]:
    """Sharpe(a) - Sharpe(b), with a 90% moving-block bootstrap interval (the same blocks for both)."""
    idx = a.index.intersection(b.index)
    xa, xb = (a.reindex(idx) - bill.reindex(idx)).to_numpy(), (b.reindex(idx) - bill.reindex(idx)).to_numpy()
    sh = lambda x: x.mean() / x.std() * np.sqrt(252)   # noqa: E731
    rng, n = np.random.default_rng(seed), len(idx)
    starts = np.arange(n - BLOCK + 1)
    diffs = []
    for _ in range(DRAWS):
        pick = np.concatenate([np.arange(s, s + BLOCK) for s in rng.choice(starts, n // BLOCK + 1)])[:n]
        diffs.append(sh(xa[pick]) - sh(xb[pick]))
    return float(sh(xa) - sh(xb)), float(np.percentile(diffs, 5)), float(np.percentile(diffs, 95))


def fwd(px: pd.Series, days: int) -> pd.Series:
    """Return from t+1's close to t+1+days' close, on trading days."""
    return px.shift(-(1 + days)) / px.shift(-1) - 1


def main() -> int:
    raw = cut(th.fetch(END, log=lambda m: None))
    tables = {}
    keep_caps = td.BAA_CAPS
    tables["keep"], _ = th.build(raw, END)
    td.BAA_CAPS = ()
    try:
        tables["show only"], _ = th.build(raw, END)
    finally:
        td.BAA_CAPS = keep_caps
    last = max(t.index.max() for t in tables.values())
    assert last <= pd.Timestamp(END), "hold-out read"
    print(f"Data to {last.date()} (hold-out from 30 Oct 2024 not read).")

    spy = raw["SPY"].dropna()
    ret = spy.pct_change().dropna()
    bill = (td.fetch_fred("DTB3") / 100 / 252)
    bill = bill[bill.index <= pd.Timestamp(END)]
    bill = bill.reindex(bill.index.union(ret.index)).ffill().shift(1).reindex(ret.index).fillna(0)

    weights = {k: t["tide"].map(WEIGHT) for k, t in tables.items()}
    trend_w = (spy > spy.rolling(200).mean()).astype(float).where(spy.rolling(200).mean().notna())
    weights["200-day trend (baseline)"] = trend_w
    weights["SPY always"] = pd.Series(1.0, index=spy.index)
    gates = {k: gate(w, ret, bill) for k, w in weights.items()}

    decided = []
    for a, z in HALVES:
        print(f"\n## {a[:4]}-{z[:4]} (from {a})")
        print("| Gate | Return a year | Sharpe | Max drawdown | Worst 63 days | Average weight in SPY |")
        print("| --- | --- | --- | --- | --- | --- |")
        st = {}
        for k, g in gates.items():
            gg = g.loc[a:z]
            st[k] = stats(gg, bill, weights[k].shift(2))
            s = st[k]
            inv = "" if s["invested"] is None else f"{s['invested']:.0%}"
            print(f"| {k} | {s['ret']:.1%} | {s['sharpe']:.2f} | {s['maxdd']:.1%} | {s['worst63']:.1%} | {inv} |")
        d, lo, hi = sharpe_diff_ci(gates["keep"].loc[a:z], gates["show only"].loc[a:z], bill)
        keep_wins = lo > 0 and (st["keep"]["maxdd"] - st["show only"]["maxdd"]) >= -0.02
        decided.append(keep_wins)
        print(f"\nSharpe, keep minus show only: {d:+.2f} (90% interval {lo:+.2f} to {hi:+.2f}); "
              f"max drawdown, keep {st['keep']['maxdd']:.1%} vs show only {st['show only']['maxdd']:.1%}. "
              f"Keep wins this half: {'yes' if keep_wins else 'no'}")

    print("\n## Days the two variants disagree (by episode; SPY from t+1's close)")
    a_, b_ = tables["keep"]["tide"], tables["show only"]["tide"]
    diff = (a_ != b_) & a_.notna() & b_.notna()
    days = diff[diff].index
    f21, f63 = fwd(spy, 21), fwd(spy, 63)
    if len(days):
        gaps = pd.Series(days).diff().dt.days.fillna(999) > 7
        groups = gaps.cumsum().to_numpy()
        print("| Episode | Days | Keep says | Show only says | SPY next 21 days | SPY next 63 days |")
        print("| --- | --- | --- | --- | --- | --- |")
        for g in np.unique(groups):
            ds = days[groups == g]
            s = ds[0]
            print(f"| {s.date()} to {ds[-1].date()} | {len(ds)} | {a_.loc[ds].mode().iat[0]} | "
                  f"{b_.loc[ds].mode().iat[0]} | {f21.get(s, np.nan):+.1%} | {f63.get(s, np.nan):+.1%} |")
        for a, z in HALVES:
            n = len(np.unique(groups[(days >= a) & (days <= z)]))
            print(f"- episodes in {a[:4]}-{z[:4]}: {n}")

    print("\n## Average SPY return after each label (secondary)")
    for k, t in tables.items():
        for h, f in (("21d", f21), ("63d", f63)):
            m = f.reindex(t.index).groupby(t["tide"]).mean()
            print(f"- {k}, next {h}: " + ", ".join(f"{lab} {m.get(lab, np.nan):+.1%}" for lab in ("in", "slack", "out")))

    print("\n## Winds (reported, not deciding; from 2015, calendar days)")
    btc = raw["BTC-USD"].dropna()
    for k, t in tables.items():
        t15 = t.loc["2015":]
        for wind, px in (("wind_equity", spy), ("wind_crypto", btc)):
            for h in (30, 90):
                p = px.reindex(px.index.union(t15.index)).ffill()
                f = (p.shift(-h, freq="D").reindex(p.index) / p - 1).reindex(t15.index)
                m = f.groupby(t15[wind]).mean()
                print(f"- {k}, {wind}, next {h} days: " + ", ".join(f"{lab} {m.get(lab, np.nan):+.1%}"
                                                                    for lab in ("tailwind", "neither", "headwind")))

    verdict = "keep" if all(decided) else "show only"
    print(f"\nDECISION (rule fixed before the run): {verdict}")
    return 0


if __name__ == "__main__":
    if not os.environ.get("FRED_API_KEY"):
        sys.exit("FRED_API_KEY is needed (inflation's first-release dates)")
    sys.exit(main())
