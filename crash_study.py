"""
Market crash study (11 Dec 2026): does "raise cash on fear, put it back after the crash" earn its keep, and what
follows the market's worst days? Asked by Angus for George's risk dial (docs/backlog.md, "Risk dial").

It works on whole markets, not single assets: the S&P 500 (total return, so dividends count), the Nasdaq
Composite, VIX, and Bitcoin. Cash earns the 13-week T-bill rate (^IRX) on the stock side and nothing on the crypto
side. Gold (GC=F, from 2001) is used only in the "storm with gold" rule.

Every rule below was written down before any result was seen, and is not to be tuned on the results:

Windows
- Development: from the first full year of data (stocks 1990, Bitcoin 2015) to 29 Oct 2024.
- Evaluation: 30 Oct 2024 to the latest close. Looked at once, reported separately. It holds the April 2025 fall
  and the Oct-Dec 2026 fall, so it is the "never seen" test of whatever the development window suggests.

Definitions (all causal: a day only uses data up to that day)
- r: daily close-to-close return. sigma: standard deviation of r over the 60 days before (not including) the day.
- Big down day: r <= -2.5 sigma. Big up day: r >= +2.5 sigma.
- Volatility rank: today's sigma against the sigma of the previous 5 years (at least 1 year): a percentile 0-100.
- Storm: volatility rank >= 80 and the close below its 200-day average. Calm: rank < 50 or close above the 200-day.
- Drawdown: close against the highest close so far. Correction: 10% or more. Bear market: 20% or more.
- Outcomes are measured from the close of the day AFTER the event (lag 1: you see the event at the close and act the
  next day), over 1, 5, 20 and 60 trading days. "All days" is the baseline.
- Confidence intervals: circular block bootstrap over days (block = the horizon, at least 5), 2,000 draws.

Clustering check (is "the best days come right after the worst days" true here?)
- Of the 10 and 20 best days in a window, how many came within 10 trading days of one of the 10 / 20 worst days,
  against how many would if the best days fell at random dates (2,000 random draws).

Portfolio rules (weekly steps, every 5 trading days; 0.1% cost on every change; start fully at the target)
- Hold: 100% market.
- Fixed: 85% market, 15% cash.
- Storm cash: cash 15% normally, band 10-35%. In a storm, cash +5 points a week (to 35%); when calm, back 5 points a
  week to 15%.
- Buy the fall: cash 15%; cash drops to 10% at a 10% drawdown, 5% at 20%, 0% at 30%; back up 5 points a week to
  15% once the market is within 5% of its high.
- Storm then redeploy (George's proposal): storm cash as above, but once drawdown is 20% or more and the volatility
  rank has fallen below 60 (the panic is easing), cash goes down 5 points a week to 0%, staying there until the
  market is within 5% of its high, then back up 5 points a week to 15%.
- Storm with gold (stocks only, from 2001): storm cash, but half of the extra cash goes into gold.
- Storm, then buy the fall (added 11 Dec 2026, before the first full run): a first test on the saved 2016-2024 S&P
  prices showed "storm then redeploy" never fires, because a 60-day volatility rank stays above 60 through every
  20% fall, so it behaves exactly like "storm cash". This variant keeps storm cash but, as the fall deepens, caps
  cash at 10% (10% fall), 5% (20%) and 0% (30%), like "buy the fall"; back up 5 points a week to 15% near the high.
  The original rule stays in the report unchanged.
Reported: yearly growth, worst fall, longest time under water, the worst 12 months, and how much of the market was
held on its 10 best days.

    python crash_study.py fetch <folder>          downloads the series (needs the internet: GitHub runner)
    python crash_study.py study <folder> <out>    writes <out>/report.md and <out>/summary.json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

DEV_END = "2024-10-29"
SERIES = {  # file name: (Yahoo symbol, start)
    "sp500tr": ("^SP500TR", "1988-01-01"),
    "nasdaq": ("^IXIC", "1988-01-01"),
    "vix": ("^VIX", "1990-01-01"),
    "tbill": ("^IRX", "1988-01-01"),
    "gold": ("GC=F", "2000-08-01"),
    "btc": ("BTC-USD", "2014-09-15"),
}
MARKETS = {  # name: (series, first full year, cash series or None, has gold)
    "S&P 500": ("sp500tr", "1990-01-01", "tbill", True),
    "Nasdaq": ("nasdaq", "1990-01-01", "tbill", False),
    "Bitcoin": ("btc", "2015-01-01", None, False),
}
K_BIG, SIG_N, RANK_YEARS, MA_LONG = 2.5, 60, 5, 200
HORIZONS = (1, 5, 20, 60)
RUNS, SEED, COST = 2000, 7, 0.001
BASE_CASH, MAX_CASH, STEP = 0.15, 0.35, 0.05


# ------------------------------------------------------------------------------------------------ data

def fetch(folder: Path) -> None:
    import yfinance as yf

    folder.mkdir(parents=True, exist_ok=True)
    for name, (sym, start) in SERIES.items():
        frame = yf.Ticker(sym).history(start=start, interval="1d", auto_adjust=False)
        s = frame["Close"].dropna()
        idx = pd.to_datetime(s.index)
        s.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
        s = s[~s.index.duplicated(keep="last")].astype(float)
        s.rename("close").to_frame().to_csv(folder / f"{name}.csv.gz", index_label="date")
        print(f"{name}: {len(s)} days, {s.index[0].date()} to {s.index[-1].date()}")


def load(folder: Path, name: str) -> pd.Series:
    f = pd.read_csv(folder / f"{name}.csv.gz", parse_dates=["date"]).set_index("date")["close"]
    return f[f > 0].sort_index()


# ------------------------------------------------------------------------------------------------ features

def features(close: pd.Series) -> pd.DataFrame:
    d = pd.DataFrame({"close": close})
    d["r"] = close.pct_change()
    d["sigma"] = d["r"].rolling(SIG_N, min_periods=SIG_N).std().shift(1)
    win = 252 * RANK_YEARS
    d["vrank"] = d["sigma"].rolling(win, min_periods=252).apply(lambda a: (a[:-1] < a[-1]).mean() * 100 if len(a) > 1 else np.nan, raw=True)
    d["ma200"] = close.rolling(MA_LONG, min_periods=MA_LONG).mean()
    d["dd"] = close / close.cummax() - 1
    d["big_down"] = d["r"] <= -K_BIG * d["sigma"]
    d["big_up"] = d["r"] >= K_BIG * d["sigma"]
    d["storm"] = (d["vrank"] >= 80) & (close < d["ma200"])
    d["calm"] = (d["vrank"] < 50) | (close > d["ma200"])
    for h in HORIZONS:  # lag 1: from the next day's close
        d[f"f{h}"] = close.shift(-(1 + h)) / close.shift(-1) - 1
    d["absnext5"] = d["r"].abs().shift(-1).rolling(5).mean().shift(-4)
    return d


def boot_diff(values: np.ndarray, mask: np.ndarray, block: int) -> tuple[float, float, float]:
    """Mean of values on masked days minus mean on all days, with a circular block bootstrap 95% interval."""
    ok = ~np.isnan(values)
    v, m = values[ok], mask[ok]
    if m.sum() < 3:
        return float("nan"), float("nan"), float("nan")
    est = v[m].mean() - v.mean()
    n, rng, out = len(v), np.random.default_rng(SEED), []
    nb = math.ceil(n / block)
    for _ in range(RUNS):
        idx = ((rng.integers(0, n, nb)[:, None] + np.arange(block)) % n).ravel()[:n]
        mm = m[idx]
        if mm.sum() == 0:
            continue
        out.append(v[idx][mm].mean() - v[idx].mean())
    lo, hi = np.percentile(out, [2.5, 97.5])
    return float(est), float(lo), float(hi)


def clustering(d: pd.DataFrame, n: int) -> tuple[int, float]:
    r = d["r"].dropna()
    if len(r) < 4 * n:
        return 0, float("nan")
    pos = {t: i for i, t in enumerate(r.index)}
    worst = np.array([pos[t] for t in r.nsmallest(n).index])
    best = np.array([pos[t] for t in r.nlargest(n).index])
    near = lambda b: int(sum((np.abs(worst - x) <= 10).any() for x in b))
    rng = np.random.default_rng(SEED)
    rand = [near(rng.choice(len(r), n, replace=False)) for _ in range(RUNS)]
    return near(best), float(np.mean(rand))


# ------------------------------------------------------------------------------------------------ episodes

def episodes(d: pd.DataFrame, depth: float = 0.10) -> list[dict]:
    c, out, peak_i, i = d["close"].values, [], 0, 0
    idx = d.index
    while i < len(c):
        if c[i] >= c[peak_i]:
            peak_i = i
        elif c[i] / c[peak_i] - 1 <= -depth:
            j, trough_i = i, i
            while j < len(c) and c[j] < c[peak_i]:
                if c[j] < c[trough_i]:
                    trough_i = j
                j += 1
            seg = d.iloc[peak_i:trough_i + 1]
            out.append({"peak": str(idx[peak_i].date()), "trough": str(idx[trough_i].date()),
                        "depth": round((c[trough_i] / c[peak_i] - 1) * 100, 1), "days_down": trough_i - peak_i,
                        "recovered": str(idx[j].date()) if j < len(c) else None,
                        "days_to_recover": (j - trough_i) if j < len(c) else None,
                        "big_down_days": int(seg["big_down"].sum()),
                        "storm_first": str(seg.index[seg["storm"].values.argmax()].date()) if seg["storm"].any() else None})
            peak_i, i = j, j
            continue
        i += 1
    return out


# ------------------------------------------------------------------------------------------------ portfolio rules

def simulate(d: pd.DataFrame, cash_r: pd.Series | None, gold_r: pd.Series | None, rule: str) -> pd.DataFrame:
    r = d["r"].fillna(0).values
    cr = (cash_r.reindex(d.index).ffill().fillna(0).values if cash_r is not None else np.zeros(len(d)))
    gr = (gold_r.reindex(d.index).fillna(0).values if gold_r is not None else np.zeros(len(d)))
    storm, calm, dd, vr = d["storm"].values, d["calm"].values, d["dd"].values, d["vrank"].values
    cash = {"hold": 0.0}.get(rule, BASE_CASH)
    deploy, val, wealth, w_mkt, cash_hist = False, 1.0, [], [], []
    gold_w = 0.0
    for t in range(len(d)):
        if t > 0:  # today's return on yesterday's weights
            mkt_w = 1 - cash - gold_w
            val *= 1 + mkt_w * r[t] + (cash - 0) * cr[t] + gold_w * gr[t]
        if t % 5 == 0 and rule not in ("hold", "fixed"):
            old, old_g = cash, gold_w
            if rule == "storm_fall":
                cap = 0.0 if dd[t] <= -0.30 else 0.05 if dd[t] <= -0.20 else 0.10 if dd[t] <= -0.10 else None
                if cap is not None:
                    cash = min(cap, cash + STEP if storm[t] else cash)
                elif storm[t]:
                    cash = min(MAX_CASH, cash + STEP)
                elif calm[t] or dd[t] > -0.05:
                    cash = max(BASE_CASH, cash - STEP) if cash > BASE_CASH else min(BASE_CASH, cash + STEP)
            elif rule == "buy_fall":
                tgt = 0.0 if dd[t] <= -0.30 else 0.05 if dd[t] <= -0.20 else 0.10 if dd[t] <= -0.10 else None
                if tgt is not None:
                    cash = min(cash, tgt)
                elif dd[t] > -0.05:
                    cash = min(BASE_CASH, cash + STEP)
            else:
                if rule == "redeploy":
                    if dd[t] <= -0.20 and not np.isnan(vr[t]) and vr[t] < 60:
                        deploy = True
                    if dd[t] > -0.05:
                        deploy = False
                if rule == "redeploy" and deploy:
                    cash = max(0.0, cash - STEP)
                elif storm[t]:
                    cash = min(MAX_CASH, cash + STEP)
                elif calm[t]:
                    cash = max(BASE_CASH, cash - STEP) if cash > BASE_CASH else min(BASE_CASH, cash + STEP)
                if rule == "gold":
                    gold_w = max(0.0, (cash - BASE_CASH) / 2)
            val *= 1 - COST * (abs(cash - old) + abs(gold_w - old_g))
        wealth.append(val)
        w_mkt.append(1 - cash - (gold_w if rule == "gold" else 0))
        cash_hist.append(cash)
    return pd.DataFrame({"wealth": wealth, "w_mkt": w_mkt, "cash": cash_hist}, index=d.index)


def stats(sim: pd.DataFrame, d: pd.DataFrame) -> dict:
    w = sim["wealth"]
    years = (w.index[-1] - w.index[0]).days / 365.25
    cagr = w.iloc[-1] ** (1 / years) - 1 if years > 0 else float("nan")
    dd = w / w.cummax() - 1
    under, longest, cur = (w < w.cummax()).values, 0, 0
    for u in under:
        cur = cur + 1 if u else 0
        longest = max(longest, cur)
    best10 = d["r"].nlargest(10).index
    return {"growth_pa": round(cagr * 100, 2), "worst_fall": round(dd.min() * 100, 1),
            "longest_under_water_days": int(longest), "worst_12m": round((w / w.shift(252) - 1).min() * 100, 1),
            "held_on_best_10_days": round(sim["w_mkt"].shift(1).reindex(best10).mean() * 100, 1),
            "average_cash": round(sim["cash"].mean() * 100, 1)}


# ------------------------------------------------------------------------------------------------ report

RULES = [("hold", "Hold (100% market)"), ("fixed", "Fixed 85/15"), ("storm", "Storm cash"),
         ("buy_fall", "Buy the fall"), ("redeploy", "Storm then redeploy"),
         ("storm_fall", "Storm, then buy the fall"), ("gold", "Storm with gold")]


def study(folder: Path, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    data = {k: load(folder, k) for k in SERIES if (folder / f"{k}.csv.gz").exists()}
    tbill = data.get("tbill")
    cash_daily = (tbill / 100 / 252) if tbill is not None else None
    gold_r = data["gold"].pct_change() if "gold" in data else None
    lines, summary = ["# Market crash study", "", f"Development window ends {DEV_END}; evaluation after it (one look).", ""], {}
    for name, (key, first, cash_key, has_gold) in MARKETS.items():
        if key not in data:
            continue
        full = features(data[key])
        windows = {"development": full.loc[first:DEV_END], "evaluation": full.loc[pd.Timestamp(DEV_END) + pd.Timedelta(days=1):]}
        lines += [f"## {name}", ""]
        summary[name] = {}
        for wname, d in windows.items():
            if len(d) < 300:
                continue
            res = {"from": str(d.index[0].date()), "to": str(d.index[-1].date()), "days": len(d)}
            lines += [f"### {wname.capitalize()}: {res['from']} to {res['to']}", ""]
            # clustering
            for n in (10, 20):
                got, rand = clustering(d, n)
                res[f"best{n}_near_worst"] = [got, round(rand, 1)]
                lines.append(f"- Of the {n} best days, {got} came within 10 trading days of one of the {n} worst "
                             f"(random dates would give about {rand:.1f}).")
            # after big down days
            nb = int(d["big_down"].sum())
            lines += ["", f"After a big down day ({nb} days; r <= -{K_BIG} x the usual daily move), from the next close:", "",
                      "| Days later | After big down days | All days | Difference [95% interval] | Share up (after / all) |",
                      "| --- | --- | --- | --- | --- |"]
            res["after_big_down"] = {}
            for h in HORIZONS:
                v, m = d[f"f{h}"].values, d["big_down"].values
                est, lo, hi = boot_diff(v, m, max(5, h))
                a, b = np.nanmean(v[m]) if m.any() else np.nan, np.nanmean(v)
                up_a = np.nanmean(v[m] > 0) if m.any() else np.nan
                up_b = np.nanmean(v[~np.isnan(v)] > 0)
                res["after_big_down"][h] = {"mean": a, "all": b, "diff": est, "lo": lo, "hi": hi, "up": up_a, "up_all": up_b}
                lines.append(f"| {h} | {a*100:+.2f}% | {b*100:+.2f}% | {est*100:+.2f} [{lo*100:+.2f}, {hi*100:+.2f}] | "
                             f"{up_a*100:.0f}% / {up_b*100:.0f}% |")
            # split by regime
            lines += ["", "Split by where the market stood on the big down day (20 days later, from the next close):", ""]
            res["split"] = {}
            for label, mask in [("in a storm", d["storm"]), ("not in a storm", ~d["storm"]),
                                ("above its 200-day average", d["close"] > d["ma200"]), ("below its 200-day average", d["close"] <= d["ma200"])]:
                m = (d["big_down"] & mask).values
                v = d["f20"].values
                est, lo, hi = boot_diff(v, m, 20)
                res["split"][label] = {"n": int(m.sum()), "diff": est, "lo": lo, "hi": hi}
                lines.append(f"- {label}: {int(m.sum())} days, 20-day return vs all days {est*100:+.2f} points [{lo*100:+.2f}, {hi*100:+.2f}]")
            am = d["absnext5"].values
            bm = d["big_down"].values
            res["next5_size"] = [float(np.nanmean(am[bm])), float(np.nanmean(am))]
            size_line = (f"Average size of a daily move over the next 5 days: {np.nanmean(am[bm])*100:.2f}% after a big down "
                         f"day, {np.nanmean(am)*100:.2f}% on all days.")
            lines += ["", size_line, ""]
            # episodes
            eps = episodes(d)
            res["episodes"] = eps
            lines += ["Falls of 10% or more:", "", "| Peak | Trough | Fall | Days down | Back to the peak | Days to recover | Big down days | First storm day |",
                      "| --- | --- | --- | --- | --- | --- | --- | --- |"]
            for e in eps:
                lines.append(f"| {e['peak']} | {e['trough']} | {e['depth']}% | {e['days_down']} | {e['recovered'] or 'not yet'} | "
                             f"{e['days_to_recover'] if e['days_to_recover'] is not None else '-'} | {e['big_down_days']} | {e['storm_first'] or '-'} |")
            # rules
            cr = cash_daily if cash_key else None
            lines += ["", "Portfolio rules:", "", "| Rule | Growth a year | Worst fall | Longest under water (days) | Worst 12 months | Held on the 10 best days | Average cash |",
                      "| --- | --- | --- | --- | --- | --- | --- |"]
            res["rules"] = {}
            for rule, label in RULES:
                if rule == "gold" and not (has_gold and gold_r is not None):
                    continue
                dd_ = d if rule != "gold" else d.loc[str(max(pd.Timestamp("2001-01-01"), d.index[0]).date()):]
                sim = simulate(dd_, cr, gold_r, rule)
                s = stats(sim, dd_)
                res["rules"][rule] = s
                note = " (from 2001)" if rule == "gold" and dd_.index[0] != d.index[0] else ""
                lines.append(f"| {label}{note} | {s['growth_pa']:+.2f}% | {s['worst_fall']}% | {s['longest_under_water_days']} | "
                             f"{s['worst_12m']}% | {s['held_on_best_10_days']}% | {s['average_cash']}% |")
            lines.append("")
            summary[name][wname] = res
    (out / "report.md").write_text("\n".join(lines) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=lambda x: None if isinstance(x, float) and math.isnan(x) else float(x)))
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["fetch", "study"])
    ap.add_argument("folder")
    ap.add_argument("out", nargs="?")
    a = ap.parse_args(argv)
    if a.mode == "fetch":
        fetch(Path(a.folder))
    else:
        study(Path(a.folder), Path(a.out or "out/crash_study"))
        print((Path(a.out or "out/crash_study") / "report.md").read_text())
    return 0


if __name__ == "__main__":
    sys.exit(main())
