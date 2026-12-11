"""
Smart trailing stop study (11 Dec 2026), Angus's design: no attempt to call the top or the bottom.
"A smart trailing stop on all positions. With a significant crash they all get sold. Then buy only at a lower price
after a rebound and don't wait too long." Revised the same evening after an independent quant review (see
docs/workstreams/research.md): crashes and bear markets told apart (market_events.py), a fair comparison with holding,
a fear-easing buy-back, results per event, intervals.

Every rule below was written down before any result was seen, and is not to be tuned on the results.

Assets: the 14 asset classes of crash_playbook.py, and every share in today's S&P 500 (survivors only, so flattered:
a breadth check). Daily closes. Each asset is simulated once over its whole history; development (before 2019) and
evaluation (2019 on, looked at once) are read off that one run.

Fair comparison: income is earned while invested, the same for holding and for every stop: price-only indices get
their typical dividend (Nasdaq 1%, Nikkei 1.5%, FTSE 100 3.5%, Hang Seng 3%; the S&P 500 and DAX series already include
dividends; funds and shares are dividend-adjusted); futures (gold, oil, copper) earn the T-bill rate on the cash behind
them. While out, cash earns the T-bill rate (crypto: nothing).

Rules (a signal at a close is acted on at the NEXT close, at that close's price)
- Move size u: standard deviation of daily returns over the previous 60 days x sqrt(21) (crypto: x sqrt(30)): a
  typical month's move, from past prices only.
- Smart stop (k = 1.5, 2 or 3): while invested, the stop sits k x u below the highest close since buying, and only
  ever moves up. Close below it: sell.
- Buy back cheaper, bounce only (m = 0.5 or 1): while out, buy back when the close is below the sale price AND has
  bounced m x u off the lowest close since selling, at least 5 trading days after selling.
- Buy back cheaper, bounce and fear easing: the same, and fear has eased: the asset's own 20-day volatility is below
  its 60-day volatility, and for US shares and US indices also the VIX is below its 63-day average.
- Don't wait too long (all rules): a close above the sale price buys back anyway (the stop was a false alarm).
- Plain stops for comparison: fixed 10% / 20% trailing stop, buy back on a 5% bounce below the sale price.
- Cost 0.1% of the amount moved per trade (crypto 0.2%). Daily closes cannot show overnight gaps through a stop: a real
  stop can fill worse.
- Chosen in development: median across the asset classes of (growth a year / worst fall) minus Hold's; 95% interval
  by resampling the asset classes.

Reported: per rule and window, the score; per asset, growth, worst fall, worst 12 months, invested, trades; buy-backs
split into cheaper (the rule worked) and safety valve (bought back higher); and per event, crashes and bear markets
separately (market_events.py): share of the fall dodged, share of the climb back caught, days after the low back in
(only when the rule did sell), whether the crash low was a trap.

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
import market_events as me

SPLIT = pd.Timestamp("2019-01-01")
DIVIDEND = {"^IXIC": 0.010, "^N225": 0.015, "^FTSE": 0.035, "^HSI": 0.030}
FUTURES = {"GC=F", "CL=F", "HG=F"}
US = {"^SP500TR", "^IXIC"}
RULES = {"Hold": None}
for k in (1.5, 2, 3):
    for m in (0.5, 1):
        RULES[f"Smart {k}x, bounce {m}x"] = ("smart", k, m, False)
        RULES[f"Smart {k}x, bounce {m}x + fear easing"] = ("smart", k, m, True)
RULES["Plain 10%, bounce 5%"] = ("plain", 0.10, 0.05, False)
RULES["Plain 20%, bounce 5%"] = ("plain", 0.20, 0.05, False)
SEED, BOOT = 21, 2000


def fetch(folder: Path) -> None:
    import yfinance as yf
    import equity_universe as eu

    cp.fetch(folder)
    try:
        cp._save(yf.Ticker("^VIX").history(start="1990-01-01", interval="1d", auto_adjust=False), folder / "^VIX.csv.gz")
    except Exception as exc:
        print(f"VIX failed: {exc}")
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


def simulate(c: np.ndarray, income: np.ndarray, cash_r: np.ndarray, calm: np.ndarray, u: np.ndarray, rule, cost: float):
    n = len(c)
    r = np.r_[0.0, c[1:] / c[:-1] - 1]
    wealth, inv = np.ones(n), np.ones(n, bool)
    invested, want, val = True, True, 1.0
    high, stop, sold_at, low, sold_day = c[0], -np.inf, None, None, 0
    trades, back = 0, []
    for t in range(n):
        if t > 0:
            val *= 1 + (r[t] + income[t] if invested else cash_r[t])
            if want != invested:
                val *= 1 - cost
                invested, trades = want, trades + 1
                if invested:
                    back.append((sold_at, c[t], t - sold_day, t))
                    high, stop = c[t], -np.inf
                else:
                    sold_at, low, sold_day = c[t], c[t], t
        wealth[t], inv[t] = val, invested
        if rule is None or not np.isfinite(u[t]):
            continue
        kind, a, b, fear = rule
        if invested and want:
            high = max(high, c[t])
            stop = max(stop, high * (1 - (a * u[t] if kind == "smart" else a)))
            if c[t] < stop:
                want = False
        elif not invested and not want:
            low = min(low, c[t])
            bounce = b * u[t] if kind == "smart" else b
            cheap = c[t] < sold_at and c[t] >= low * (1 + bounce) and t - sold_day >= 5 and (calm[t] or not fear)
            if cheap or c[t] > sold_at:
                want = True
    return wealth, inv, trades, back


def window_stats(wealth, inv, idx, trades_mask, mask) -> dict:
    w = wealth[mask] / wealth[mask][0]
    s = cp.stats(w, inv[mask], idx[mask], int(trades_mask[mask].sum()))
    return s


def event_scores(c: np.ndarray, inv: np.ndarray, events: list[dict]) -> list[dict]:
    lr = np.r_[0.0, np.diff(np.log(c))]
    held = np.r_[True, inv[:-1]]
    out = []
    for e in events:
        p, lo, b = e["peak"], e["low"], e["back"]
        end = b if b is not None else len(c) - 1
        down, up = lr[p + 1:lo + 1], lr[lo + 1:end + 1]
        dodged = float(-(down[~held[p + 1:lo + 1]]).sum() / -down.sum()) if down.sum() < 0 else float("nan")
        caught = float(up[held[lo + 1:end + 1]].sum() / up.sum()) if up.sum() > 0 else float("nan")
        sold = bool((~inv[p:lo + 1]).any())
        back_in = next((t for t in range(lo, end + 1) if inv[t]), None) if sold else None
        out.append({"dodged": dodged, "caught": caught, "sold": sold,
                    "days_after_low": (back_in - lo) if back_in is not None else None})
    return out


def run(close: pd.Series, sym: str, tbill, vix, crypto: bool, us: bool = False) -> dict:
    close = close.dropna()
    if len(close) < 600:
        return {}
    idx, c = close.index, close.values
    rr = pd.Series(np.r_[np.nan, c[1:] / c[:-1] - 1], idx)
    u = (rr.rolling(60, min_periods=60).std() * np.sqrt(30 if crypto else 21)).values
    tb = (tbill.reindex(idx).ffill().values / 100 / 252) if tbill is not None else np.zeros(len(c))
    tb = np.nan_to_num(tb)
    cash = np.zeros(len(c)) if crypto else tb
    income = tb if sym in FUTURES else np.full(len(c), DIVIDEND.get(sym, 0.0) / 252)
    calm = (rr.rolling(20).std() < rr.rolling(60).std()).values
    if (us or sym in US) and vix is not None and not crypto:     # US index or US share
        v = vix.reindex(idx).ffill()
        calm = calm & (v < v.rolling(63, min_periods=40).mean()).fillna(False).values
    cost = 0.002 if crypto else 0.001
    start = int(np.argmax(np.isfinite(u)))
    c, idx, u, cash, income, calm = c[start:], idx[start:], u[start:], cash[start:], income[start:], calm[start:]
    crashes, bears = me.crashes(pd.Series(c, idx), crypto), me.bears(pd.Series(c, idx), crypto)
    masks = {"dev": idx < SPLIT, "eval": idx >= SPLIT}
    out = {"crashes": [me.label(pd.Series(c, idx), e) for e in crashes],
           "bears": [me.label(pd.Series(c, idx), e) for e in bears], "rules": {}}
    for name, rule in RULES.items():
        w, inv, tr, back = simulate(c, income, cash, calm, u, rule, cost)
        tmask = np.zeros(len(c), bool)
        for x in back:
            tmask[x[3]] = True
        res = {}
        for win, m in masks.items():
            if m.sum() < 400:
                continue
            s = window_stats(w, inv, idx, tmask, m)
            bk = [x for x in back if m[x[3]]]
            cheap = [x for x in bk if x[1] < x[0]]
            s.update({"buybacks": len(bk), "cheaper": len(cheap), "valve": len(bk) - len(cheap),
                      "median_saving": float(np.median([1 - x[1] / x[0] for x in cheap])) if cheap else float("nan"),
                      "median_valve_cost": float(np.median([x[1] / x[0] - 1 for x in bk if x[1] >= x[0]])) if len(bk) > len(cheap) else float("nan"),
                      "median_days_out": float(np.median([x[2] for x in bk])) if bk else float("nan")})
            res[win] = s
        res["crash_scores"] = event_scores(c, inv, crashes)
        res["bear_scores"] = event_scores(c, inv, bears)
        out["rules"][name] = res
    out["masks_from"] = {"dev": str(idx[0].date()), "eval": str(SPLIT.date())}
    return out


def study(folder: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    tbill, vix = cp.load(folder, "^IRX"), cp.load(folder, "^VIX")
    P = cp.pct
    L = ["# Smart trailing stop study", "", f"Development before {SPLIT.date()}; evaluation after (one look). Rules fixed "
         "before any result was seen (see trailing_stop.py). Revised after an independent quant review.", ""]
    sp = cp.load(folder, "^SP500TR")
    if sp is not None:
        checks = me.must_pass_sp500(sp)
        L += ["## Must-pass checks (crash and bear-market detection on the S&P 500)", ""]
        L += [f"- {'PASS' if ok else 'FAIL'}: {name}" for name, ok in checks] + [""]
    res = {}
    for name, (sym, _, group) in cp.ASSETS.items():
        s = cp.load(folder, sym)
        if s is not None:
            r = run(s, sym, tbill, vix, group == "crypto")
            if r:
                res[name] = r
    names = [k for k in RULES if k != "Hold"]
    rng = np.random.default_rng(SEED)

    def score(win, k):
        d = np.array([cp.calmar(v["rules"][k][win]) - cp.calmar(v["rules"]["Hold"][win]) for v in res.values()
                      if win in v["rules"][k]])
        d = d[np.isfinite(d)]
        if len(d) < 3:
            return (float("nan"),) * 3 + (0, 0)
        bs = [np.median(rng.choice(d, len(d))) for _ in range(BOOT)]
        return float(np.median(d)), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)), int((d > 0).sum()), len(d)
    sc = {(w, k): score(w, k) for w in ("dev", "eval") for k in names}
    chosen = sorted(names, key=lambda k: -sc[("dev", k)][0])[0]
    L += ["## Which stop", "", "Score: growth a year / worst fall, minus Hold's; median across asset classes, 95% interval.", "",
          "| Stop | Score vs Hold, dev | Beat Hold, dev | Score vs Hold, eval | Beat Hold, eval |", "| --- | --- | --- | --- | --- |"]
    f3 = lambda t: f"{t[0]:+.3f} [{t[1]:+.3f}, {t[2]:+.3f}]"
    for k in sorted(names, key=lambda k: -sc[("dev", k)][0]):
        a, b = sc[("dev", k)], sc[("eval", k)]
        L.append(f"| {k}{' **(chosen)**' if k == chosen else ''} | {f3(a)} | {a[3]} of {a[4]} | {f3(b)} | {b[3]} of {b[4]} |")
    L += ["", f"## Each asset class: Hold against the chosen stop ({chosen})", "",
          "| Asset | Window | Growth (hold / stop) | Worst fall (hold / stop) | Worst 12 months (hold / stop) | Invested | Trades a year | Bought back cheaper / safety valve | Median saving / valve cost |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    summary = {"chosen": chosen, "score": {f"{w}|{k}": v for (w, k), v in sc.items()}, "assets": {}}
    for name, v in res.items():
        for win in ("dev", "eval"):
            if win not in v["rules"]["Hold"]:
                continue
            h, s = v["rules"]["Hold"][win], v["rules"][chosen][win]
            L.append(f"| {name} | {win} | {P(h['growth'], True)} / {P(s['growth'], True)} | {P(h['worst_fall'])} / {P(s['worst_fall'])} | "
                     f"{P(h['worst_12m'], True)} / {P(s['worst_12m'], True)} | {P(s['invested'])} | {s['switches_yr']:.1f} | "
                     f"{s['cheaper']} / {s['valve']} | {P(s['median_saving'])} / {P(s['median_valve_cost'])} |")
        summary["assets"][name] = {k: {w: x for w, x in r.items() if w in ("dev", "eval")} for k, r in v["rules"].items()}
    # events
    for kind, key, lab in (("crashes", "crash_scores", "Crashes (fast falls)"), ("bears", "bear_scores", "Bear markets (slow falls)")):
        L += ["", f"## {lab}, chosen stop and the best fear-easing stop", ""]
        fear = sorted([k for k in names if "fear" in k], key=lambda k: -sc[("dev", k)][0])[0]
        cols = [chosen] if "fear" in chosen else [chosen, fear]
        L += ["| Asset | Peak | Low | Fall | Low was a trap | " + " | ".join(f"{c}: dodged / caught / back in (days after low)" for c in cols) + " |",
              "| --- | --- | --- | --- | --- | " + " | ".join("---" for _ in cols) + " |"]
        for name, v in res.items():
            for i, e in enumerate(v[kind]):
                cells = []
                for c_ in cols:
                    x = v["rules"][c_][key][i]
                    cells.append(f"{P(x['dodged'])} / {P(x['caught'])} / {x['days_after_low'] if x['days_after_low'] is not None else ('never sold' if not x['sold'] else 'not yet')}")
                trap = ("yes" if e.get("went_lower") else "no") if kind == "crashes" else "-"
                L.append(f"| {name} | {e['peak']} | {e['low']} | {P(e['fall'])} | {trap} | " + " | ".join(cells) + " |")
    # shares
    members = json.loads((folder / "sp500.json").read_text()) if (folder / "sp500.json").exists() else []
    agg = {w: {k: [] for k in RULES} for w in ("dev", "eval")}
    for sym in members:
        s = cp.load(folder, sym)
        if s is None:
            continue
        r = run(s, sym, tbill, vix, False, us=True)
        for win in agg:
            if r and win in r["rules"]["Hold"]:
                for k in RULES:
                    agg[win][k].append(r["rules"][k][win])
    L += ["", f"## Today's S&P 500 shares (breadth check; {len(members)} listed, survivors only)", "",
          "| Window | Stop | Shares | Better score than holding | Smaller worst fall | Median growth (hold / stop) |",
          "| --- | --- | --- | --- | --- | --- |"]
    summary["shares"] = {}
    for win in agg:
        hold = agg[win]["Hold"]
        for k in names:
            rs = agg[win][k]
            if not rs:
                continue
            better = sum(cp.calmar(a) > cp.calmar(h) for a, h in zip(rs, hold))
            smaller = sum(a["worst_fall"] > h["worst_fall"] for a, h in zip(rs, hold))
            L.append(f"| {win} | {k}{' **(chosen)**' if k == chosen else ''} | {len(rs)} | {better} | {smaller} | "
                     f"{P(np.median([h['growth'] for h in hold]), True)} / {P(np.median([a['growth'] for a in rs]), True)} |")
            summary["shares"][f"{win}|{k}"] = {"n": len(rs), "better": better, "smaller_fall": smaller}
    (out / "report.md").write_text("\n".join(L))
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    print("\n".join(L[:30]))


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
