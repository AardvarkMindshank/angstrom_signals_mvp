"""
Smart trailing stop study (11 Dec 2026), Angus's design: no attempt to call the top or the bottom.
"A smart trailing stop on all positions. With a significant crash they all get sold. Then buy only at a lower price
after a rebound and don't wait too long."

Every rule below was written down before any result was seen, and is not to be tuned on the results.

Assets: the 14 asset classes of crash_playbook.py, and every share in today's S&P 500 (so the list is flattered by
survivors; it is a breadth check, as in crash_playbook.py). Daily closes; cash earns the T-bill rate (crypto: nothing).
Windows: development before 1 Jan 2019, evaluation after (looked at once).

Rules (a signal at a close is acted on at the NEXT close, at that close's price)
- Move size u: the standard deviation of daily returns over the last 60 days x sqrt(20) (a typical month's move).
- Smart stop (k = 1.5, 2 or 3): while invested, the stop sits k x u below the highest close since buying, and it only
  ever moves up. Close below the stop: sell.
- Buy back cheaper (m = 0.5 or 1): while out, buy back when the close is below the price we sold at AND has bounced
  m x u off the lowest close since selling.
- Don't wait too long: if the close goes above the price we sold at, buy back anyway (the stop was a false alarm).
- Plain stops for comparison: a fixed 10% or 20% trailing stop, buy back on a 5% bounce while below the sale price,
  same safety valve.
- Cost 0.1% of the amount moved per trade (crypto 0.2%).
- Chosen in development as in crash_playbook.py: median across the asset classes of (growth a year / worst fall)
  minus Hold's. The evaluation reports it as it is.

Reported: growth, worst fall, worst 12 months, longest under water, time invested, trades a year; how often the buy
back was cheaper than the sale and by how much; days out; the share of each crash's fall dodged and climb caught.

    python trailing_stop.py fetch <folder>          downloads (GitHub runner)
    python trailing_stop.py study <folder> <out>    writes <out>/report.md and <out>/summary.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import crash_playbook as cp

SPLIT = cp.SPLIT
RULES = {"Hold": None,
         **{f"Smart {k}x, bounce {m}x": ("smart", k, m) for k in (1.5, 2, 3) for m in (0.5, 1)},
         "Plain 10%, bounce 5%": ("plain", 0.10, 0.05), "Plain 20%, bounce 5%": ("plain", 0.20, 0.05)}


def fetch(folder: Path) -> None:
    import yfinance as yf
    import equity_universe as eu

    cp.fetch(folder)
    try:
        members = [eu.yahoo_ticker(x["ticker"]) for x in eu.constituents()]
    except Exception as exc:
        print(f"S&P 500 list failed: {exc}")
        members = []
    (folder / "sp500.json").write_text(json.dumps(members))
    for sym in members:
        if (folder / f"{sym}.csv.gz").exists():
            continue
        try:
            cp._save(yf.Ticker(sym).history(start="1990-01-01", interval="1d", auto_adjust=True), folder / f"{sym}.csv.gz")
        except Exception as exc:
            print(f"{sym}: failed ({str(exc)[:80]})")
    print(f"S&P 500 shares: {len(members)}")


def simulate(close: pd.Series, cash_r: np.ndarray, rule, cost: float):
    c = close.values
    r = np.r_[0.0, c[1:] / c[:-1] - 1]
    u = (pd.Series(r).rolling(60, min_periods=60).std() * np.sqrt(20)).bfill().values
    n = len(c)
    wealth, inv = np.ones(n), np.ones(n, bool)
    invested, want, val = True, True, 1.0
    high, stop, sold_at, low = c[0], -np.inf, None, None
    trades, back = 0, []          # back: (sale price, buy price, days out)
    sold_day = 0
    for t in range(n):
        if t > 0:
            val *= 1 + (r[t] if invested else cash_r[t])
            if want != invested:
                val *= 1 - cost
                invested, trades = want, trades + 1
                if invested:
                    back.append((sold_at, c[t], t - sold_day))
                    high, stop = c[t], -np.inf
                else:
                    sold_at, low, sold_day = c[t], c[t], t
        wealth[t], inv[t] = val, invested
        if rule is None:
            continue
        kind, a, b = rule
        if invested and want:
            high = max(high, c[t])
            gap = a * u[t] if kind == "smart" else a
            stop = max(stop, high * (1 - gap))
            if c[t] < stop:
                want = False
        elif not invested and not want:
            low = min(low, c[t])
            bounce = b * u[t] if kind == "smart" else b
            if (c[t] < sold_at and c[t] >= low * (1 + bounce)) or c[t] > sold_at:
                want = True
    return wealth, inv, trades, back


def run(close: pd.Series, tbill, crypto: bool) -> dict:
    close = close.dropna()
    if len(close) < 600:
        return {}
    cash_all = (tbill.reindex(close.index).ffill().bfill().values / 100 / 252) if (tbill is not None and not crypto) else np.zeros(len(close))
    cost = 0.002 if crypto else 0.001
    feats = cp.features(close)
    out = {}
    for win in ("dev", "eval"):
        m = close.index < pd.Timestamp(SPLIT) if win == "dev" else close.index >= pd.Timestamp(SPLIT)
        sl = close[m].iloc[60:] if win == "dev" else close[m]
        if len(sl) < 400:
            continue
        cs = cash_all[close.index.get_indexer(sl.index)]
        fd = feats.loc[sl.index]
        eps = cp.crashes(fd)
        res = {"from": str(sl.index[0].date()), "to": str(sl.index[-1].date()), "rules": {}}
        for name, rule in RULES.items():
            w, inv, tr, back = simulate(sl, cs, rule, cost)
            s = cp.stats(w, inv, sl.index, tr)
            cheaper = [b for b in back if b[1] < b[0]]
            s.update({"buybacks": len(back), "cheaper_share": len(cheaper) / len(back) if back else float("nan"),
                      "median_saving": float(np.median([1 - b[1] / b[0] for b in back])) if back else float("nan"),
                      "median_days_out": float(np.median([b[2] for b in back])) if back else float("nan"),
                      "crashes": cp.crash_scores(fd, inv, eps)})
            res["rules"][name] = s
        out[win] = res
    return out


def study(folder: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    tbill = cp.load(folder, "^IRX")
    res = {}
    for name, (sym, _, group) in cp.ASSETS.items():
        s = cp.load(folder, sym)
        if s is not None:
            r = run(s, tbill, group == "crypto")
            if r:
                res[name] = r
    names = [k for k in RULES if k != "Hold"]
    score = {}
    for win in ("dev", "eval"):
        for k in names:
            d = [cp.calmar(v[win]["rules"][k]) - cp.calmar(v[win]["rules"]["Hold"]) for v in res.values() if win in v]
            score[(win, k)] = (float(np.nanmedian(d)), int(np.nansum(np.array(d) > 0)), len(d))
    chosen = sorted(names, key=lambda k: -score[("dev", k)][0])[0]
    P = cp.pct
    L = ["# Smart trailing stop study", "", f"Development before {SPLIT}; evaluation after (one look). Rules fixed before any "
         "result was seen (see trailing_stop.py).", "", "## Which stop", "",
         "Score: growth a year / worst fall, minus Hold's; median across the asset classes.", "",
         "| Stop | Score vs Hold (dev) | Beat Hold (dev) | Score vs Hold (eval) | Beat Hold (eval) |", "| --- | --- | --- | --- | --- |"]
    for k in sorted(names, key=lambda k: -score[("dev", k)][0]):
        a, b = score[("dev", k)], score[("eval", k)]
        L.append(f"| {k}{' **(chosen)**' if k == chosen else ''} | {a[0]:+.3f} | {a[1]} of {a[2]} | {b[0]:+.3f} | {b[1]} of {b[2]} |")
    L += ["", f"## Each asset class: Hold against the chosen stop ({chosen})", "",
          "| Asset | Window | Growth (hold / stop) | Worst fall (hold / stop) | Worst 12 months (hold / stop) | Invested | Trades a year | Bought back cheaper | Median saving | Median days out |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    summary = {"chosen": chosen, "score": {f"{w}|{k}": v for (w, k), v in score.items()}, "assets": {}}
    dodged = {"dev": [], "eval": []}
    for name, v in res.items():
        summary["assets"][name] = {}
        for win in ("dev", "eval"):
            if win not in v:
                continue
            h, s = v[win]["rules"]["Hold"], v[win]["rules"][chosen]
            L.append(f"| {name} | {win} | {P(h['growth'], True)} / {P(s['growth'], True)} | {P(h['worst_fall'])} / {P(s['worst_fall'])} | "
                     f"{P(h['worst_12m'], True)} / {P(s['worst_12m'], True)} | {P(s['invested'])} | {s['switches_yr']:.1f} | "
                     f"{P(s['cheaper_share'])} | {P(s['median_saving'], True)} | {s['median_days_out']:.0f} |")
            dodged[win] += s["crashes"]
            summary["assets"][name][win] = {k: {kk: vv for kk, vv in x.items() if kk != "crashes"} for k, x in v[win]["rules"].items()}
    L += ["", "Crashes (falls of at least a normal year's swing, and 15%), chosen stop:", "",
          "| Window | Crashes | Median share of the fall dodged | Median share of the climb back caught | Median days after the low, back in |",
          "| --- | --- | --- | --- | --- |"]
    for win, cr in dodged.items():
        if cr:
            caught = [x["caught"] for x in cr if x["caught"] == x["caught"]]
            days = [x["days_after_low"] for x in cr if x["days_after_low"] is not None]
            L.append(f"| {win} | {len(cr)} | {P(np.median([x['dodged'] for x in cr]))} | {P(np.median(caught))} | {np.median(days):.0f} |")
    # shares
    members = json.loads((folder / "sp500.json").read_text()) if (folder / "sp500.json").exists() else []
    agg = {w: {k: [] for k in RULES} for w in ("dev", "eval")}
    for sym in members:
        s = cp.load(folder, sym)
        if s is None:
            continue
        r = run(s, tbill, False)
        for win in agg:
            if win in r:
                for k in RULES:
                    agg[win][k].append(r[win]["rules"][k])
    L += ["", f"## Today's S&P 500 shares (breadth check; {len(members)} listed)", "",
          "| Window | Stop | Shares | Better score than holding | Smaller worst fall | Median growth (hold / stop) | Bought back cheaper |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    summary["shares"] = {}
    for win in agg:
        hold = agg[win]["Hold"]
        for k in names:
            rs = agg[win][k]
            if not rs:
                continue
            better = sum(cp.calmar(a) > cp.calmar(h) for a, h in zip(rs, hold))
            smaller = sum(a["worst_fall"] > h["worst_fall"] for a, h in zip(rs, hold))
            cheap = np.nanmedian([a["cheaper_share"] for a in rs])
            L.append(f"| {win} | {k}{' **(chosen)**' if k == chosen else ''} | {len(rs)} | {better} | {smaller} | "
                     f"{P(np.median([h['growth'] for h in hold]), True)} / {P(np.median([a['growth'] for a in rs]), True)} | {P(cheap)} |")
            summary["shares"][f"{win}|{k}"] = {"n": len(rs), "better": better, "smaller_fall": smaller}
    (out / "report.md").write_text("\n".join(L))
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    print("\n".join(L[:20]))


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["fetch", "study"])
    p.add_argument("folder")
    p.add_argument("out", nargs="?")
    a = p.parse_args(argv)
    if a.cmd == "fetch":
        fetch(Path(a.folder))
    else:
        study(Path(a.folder), Path(a.out or "out/trailing_stop"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
