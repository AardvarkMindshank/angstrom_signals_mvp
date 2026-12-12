"""
Crash playbook study (11 Dec 2026): spot a crash on any asset class, step aside, and put the cash back to work as the
trend turns. Asked by Angus; it follows on from crash_study.py (whole-market cash rules for the risk dial).

Every rule below was written down before any result was seen, and is not to be tuned on the results.

Assets (Yahoo daily closes; funds and shares adjusted for dividends, indices are price only unless marked TR)
- Stocks: S&P 500 TR, Nasdaq, Japan (Nikkei), UK (FTSE 100), Germany (DAX, TR), Hong Kong (Hang Seng), emerging
  markets (EEM). Bonds: long Treasuries (VUSTX). Property: REITs (VGSIX). Commodities: gold, oil, copper.
  Crypto: Bitcoin, Ether. Single shares: 30 large US shares (today's survivors, so flattered; a breadth check only).
- Cash earns the 13-week T-bill rate (^IRX) for everything except crypto, where it earns nothing.

Windows
- Development: from each asset's first full year to 31 Dec 2018. Evaluation: 1 Jan 2019 to the latest close
  (2020, 2022, April 2025 and the Oct-Nov 2026 fall). The evaluation is looked at once and reported separately.

Definitions (causal: a day only uses data up to that day; a signal at a close is acted on at the NEXT close)
- r: daily return. Year swing: standard deviation of r over the previous 252 days x sqrt(252).
- MA50 / MA200: 50- and 200-day averages of the close. Volatility rank: today's 60-day sigma against the previous
  5 years (at least 1), 0-100, as in crash_study.py.
- Crash (for scoring only, uses hindsight): a fall from a high of at least the asset's year swing at the high, and
  never less than 15%. Peak, trough, and the day the old high is regained.

Step aside (exit) triggers
- E1 "below 200-day": close < MA200.
- E2 "storm": volatility rank >= 80 and close < MA200.
- E3 "fast fall": drawdown from the highest close of the last 252 days <= -0.5 x year swing, and close < MA50.

Back in (re-entry) triggers, checked only while out
- R1 "above 200-day": close > MA200.
- R2 "above 50-day": close > MA50.
- R3 "20-day breakout": close above every close of the previous 20 days.
- R4 "a third back": the close has regained a third of the fall from the last high before stepping aside to the
  lowest close since.

Plumbing (the same for every pair)
- After a re-entry, the exit trigger must first switch off once before it can fire again (so R2/R3 can buy below
  the 200-day without being thrown straight out). While waiting, a close below the lowest close of the last time
  out steps aside again (a new low means the turn failed).
- Cost 0.1% of the amount moved on every switch (0.2% for crypto).
- 12 playbooks (E x R) plus Hold. Chosen in development by the median across the 14 asset classes of
  (growth a year / worst fall) minus Hold's; ties go to fewer switches. The evaluation then reports it as it is.

Shelter check: while the chosen playbook is out of an asset, what did cash, gold and long Treasuries earn?

Reported per asset: growth a year, worst fall, worst 12 months, longest time under water, time invested, switches a
year; per crash: how much of the fall was dodged, how much of the climb back was caught, and how many days after the
low the money went back in.

    python crash_playbook.py fetch <folder>          downloads (needs the internet: GitHub runner)
    python crash_playbook.py study <folder> <out>    writes <out>/report.md and <out>/summary.json
"""
from __future__ import annotations

from research_guard import cut as _holdout_cut   # 🔒 data from 30 Oct 2024 on is never read (Angus, 12 Dec 2026)
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SPLIT = "2019-01-01"
ASSETS = {  # name: (Yahoo symbol, start, group)
    "US stocks (S&P 500 TR)": ("^SP500TR", "1988-01-01", "stocks"),
    "Nasdaq": ("^IXIC", "1985-01-01", "stocks"),
    "Japan (Nikkei)": ("^N225", "1970-01-01", "stocks"),
    "UK (FTSE 100)": ("^FTSE", "1984-01-01", "stocks"),
    "Germany (DAX)": ("^GDAXI", "1988-01-01", "stocks"),
    "Hong Kong (Hang Seng)": ("^HSI", "1987-01-01", "stocks"),
    "Emerging markets (EEM)": ("EEM", "2003-04-01", "stocks"),
    "Long Treasuries (VUSTX)": ("VUSTX", "1986-06-01", "bonds"),
    "REITs (VGSIX)": ("VGSIX", "1996-06-01", "property"),
    "Gold": ("GC=F", "2000-08-01", "commodities"),
    "Oil": ("CL=F", "2000-08-01", "commodities"),
    "Copper": ("HG=F", "2000-08-01", "commodities"),
    "Bitcoin": ("BTC-USD", "2014-09-15", "crypto"),
    "Ether": ("ETH-USD", "2017-11-09", "crypto"),
}
SHARES = ["AAPL", "MSFT", "AMZN", "INTC", "CSCO", "ORCL", "IBM", "TXN", "QCOM", "JPM", "BAC", "C", "WFC", "GS",
          "XOM", "CVX", "SLB", "CAT", "DE", "GE", "BA", "HD", "MCD", "NKE", "KO", "PG", "JNJ", "PFE", "WMT", "DIS"]
EXITS = {"E1": "below 200-day", "E2": "storm", "E3": "fast fall"}
ENTRIES = {"R1": "above 200-day", "R2": "above 50-day", "R3": "20-day breakout", "R4": "a third back"}


# ------------------------------------------------------------------------------------------------ data

def _save(frame: pd.DataFrame, path: Path) -> pd.Series:
    s = frame["Close"].dropna()
    idx = pd.to_datetime(s.index)
    s.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    s = s[~s.index.duplicated(keep="last")].astype(float)
    s.rename("close").to_frame().to_csv(path, index_label="date")
    return s


def fetch(folder: Path) -> None:
    import yfinance as yf

    folder.mkdir(parents=True, exist_ok=True)
    wanted = {name: (sym, start) for name, (sym, start, _) in ASSETS.items()}
    wanted.update({s: (s, "1990-01-01") for s in SHARES})
    wanted["tbill"] = ("^IRX", "1970-01-01")
    for name, (sym, start) in wanted.items():
        try:
            s = _save(yf.Ticker(sym).history(start=start, interval="1d", auto_adjust=True), folder / f"{sym}.csv.gz")
            print(f"{name}: {len(s)} days, {s.index[0].date()} to {s.index[-1].date()}")
        except Exception as exc:
            print(f"{name}: failed ({str(exc)[:120]})")


def load(folder: Path, sym: str) -> pd.Series | None:
    p = folder / f"{sym}.csv.gz"
    if not p.exists():
        return None
    f = pd.read_csv(p, parse_dates=["date"]).set_index("date")["close"]
    f = f[f > 0].sort_index()
    # bad ticks (oil went below zero in April 2020; futures rolls): drop one-day moves over 60% that fully reverse
    r = f.pct_change()
    bad = (r.abs() > 0.6) & (r.shift(-1).abs() > 0.35)
    return _holdout_cut(f[~bad])


# ------------------------------------------------------------------------------------------------ features

def features(close: pd.Series) -> pd.DataFrame:
    d = pd.DataFrame({"close": close})
    d["r"] = close.pct_change()
    d["swing"] = d["r"].rolling(252, min_periods=200).std() * np.sqrt(252)
    sig = d["r"].rolling(60, min_periods=60).std()
    d["vrank"] = sig.rolling(1260, min_periods=252).apply(lambda a: (a[:-1] < a[-1]).mean() * 100, raw=True)
    d["ma50"] = close.rolling(50, min_periods=50).mean()
    d["ma200"] = close.rolling(200, min_periods=200).mean()
    d["dd252"] = close / close.rolling(252, min_periods=50).max() - 1
    d["hi20"] = close.shift(1).rolling(20, min_periods=20).max()
    d["E1"] = close < d["ma200"]
    d["E2"] = (d["vrank"] >= 80) & (close < d["ma200"])
    d["E3"] = (d["dd252"] <= -0.5 * d["swing"]) & (close < d["ma50"])
    return d


def simulate(d: pd.DataFrame, cash_r: np.ndarray, exit_k: str | None, entry_k: str | None, cost: float):
    """Daily wealth and invested flag. Signals at close t act at close t+1."""
    c, r = d["close"].values, d["r"].fillna(0).values
    ex = d[exit_k].fillna(False).values if exit_k else np.zeros(len(d), bool)
    ma50, ma200, hi20 = d["ma50"].values, d["ma200"].values, d["hi20"].values
    n = len(d)
    wealth, inv = np.ones(n), np.ones(n, bool)
    invested, armed, val = True, True, 1.0
    peak_before, low_out, guard = c[0], np.inf, -np.inf
    switches = 0
    want = True
    for t in range(n):
        if t > 0:
            val *= 1 + (r[t] if invested else cash_r[t])
            if want != invested:           # act at this close on yesterday's signal
                val *= 1 - cost
                invested = want
                switches += 1
        wealth[t], inv[t] = val, invested
        if exit_k is None:
            continue
        # signal at today's close for tomorrow
        if invested:
            peak_before = max(peak_before, c[t])
            if not armed and not ex[t]:
                armed = True
            fire = (armed and ex[t]) or (not armed and c[t] < guard)
            if fire:
                want, low_out, armed = False, c[t], True
                peak_at_exit = peak_before
        else:
            low_out = min(low_out, c[t])
            if entry_k == "R1":
                back = c[t] > ma200[t]
            elif entry_k == "R2":
                back = c[t] > ma50[t]
            elif entry_k == "R3":
                back = c[t] > hi20[t]
            else:
                back = c[t] >= low_out + (peak_at_exit - low_out) / 3
            if back:
                want, guard, peak_before = True, low_out, c[t]
                armed = not ex[t]
    return wealth, inv, switches


def stats(wealth: np.ndarray, inv: np.ndarray, idx: pd.DatetimeIndex, switches: int) -> dict:
    w = pd.Series(wealth, idx)
    years = max((idx[-1] - idx[0]).days / 365.25, 1e-9)
    dd = w / w.cummax() - 1
    under, longest = 0, 0
    for x in (dd < 0).values:
        under = under + 1 if x else 0
        longest = max(longest, under)
    yr = w.resample("D").last().ffill()
    worst12 = float((yr / yr.shift(365) - 1).min()) if len(yr) > 365 else float("nan")
    return {"growth": float(w.iloc[-1] ** (1 / years) - 1), "worst_fall": float(dd.min()), "worst_12m": worst12,
            "longest_under": int(longest), "invested": float(inv.mean()), "switches_yr": switches / years}


def crashes(d: pd.DataFrame) -> list[dict]:
    c, sw, idx = d["close"].values, d["swing"].values, d.index
    out, peak_i, i = [], 0, 0
    while i < len(c):
        if c[i] >= c[peak_i]:
            peak_i = i
        else:
            need = max(0.15, sw[peak_i] if np.isfinite(sw[peak_i]) else 0.15)
            if c[i] / c[peak_i] - 1 <= -need:
                j, tr = i, i
                while j < len(c) and c[j] < c[peak_i]:
                    if c[j] < c[tr]:
                        tr = j
                    j += 1
                out.append({"peak": peak_i, "trough": tr, "back": j if j < len(c) else None})
                peak_i, i = j, j
                continue
        i += 1
    return out


def crash_scores(d: pd.DataFrame, inv: np.ndarray, eps: list[dict]) -> list[dict]:
    """Day by day: the return on day t is earned if invested at close t-1. Dodged = the part of the fall (in log terms)
    that happened while out; caught = the part of the climb back to the old high that happened while in."""
    c, idx, rows = d["close"].values, d.index, []
    lr = np.r_[0.0, np.diff(np.log(c))]
    held = np.r_[True, inv[:-1]]                    # invested over day t
    for e in eps:
        p, tr, b = e["peak"], e["trough"], e["back"]
        end = b if b is not None else len(c) - 1
        down = lr[p + 1:tr + 1]
        dodged = float(-(down[~held[p + 1:tr + 1]]).sum() / -down.sum()) if down.sum() < 0 else 0.0
        up = lr[tr + 1:end + 1]
        caught = float(up[held[tr + 1:end + 1]].sum() / up.sum()) if up.sum() > 0 else float("nan")
        back_in = next((t for t in range(tr, end + 1) if inv[t]), None)
        rows.append({"peak": str(idx[p].date()), "trough": str(idx[tr].date()), "fall": float(c[tr] / c[p] - 1),
                     "dodged": dodged, "caught": caught, "days_after_low": None if back_in is None else back_in - tr,
                     "regained": str(idx[b].date()) if b is not None else None})
    return rows


# ------------------------------------------------------------------------------------------------ study

def run_asset(close: pd.Series, tbill: pd.Series | None, crypto: bool, start_full: str | None = None) -> dict:
    d = features(close)
    first = d["ma200"].first_valid_index()
    if first is None:
        return {}
    first = max(first, d["vrank"].first_valid_index() or first)
    d = d.loc[first:]
    cash = (tbill.reindex(d.index).ffill().bfill().values / 100 / 252) if (tbill is not None and not crypto) else np.zeros(len(d))
    cost = 0.002 if crypto else 0.001
    out = {}
    for win, (a, b) in {"dev": (None, SPLIT), "eval": (SPLIT, None)}.items():
        sl = d.loc[a:b] if b is None else d.loc[a:pd.Timestamp(b) - pd.Timedelta(days=1)]
        if len(sl) < 400:
            continue
        cs = cash[d.index.get_indexer(sl.index)]
        eps = crashes(sl)
        res = {"from": str(sl.index[0].date()), "to": str(sl.index[-1].date()), "rules": {}}
        for ek in [None, *EXITS]:
            for rk in ([None] if ek is None else ENTRIES):
                w, inv, sw = simulate(sl, cs, ek, rk, cost)
                key = "Hold" if ek is None else f"{ek}+{rk}"
                res["rules"][key] = {**stats(w, inv, sl.index, sw), "crashes": crash_scores(sl, inv, eps),
                                     "_inv": inv}
        out[win] = res
    out["_frame"] = d
    return out


def calmar(s: dict) -> float:
    return s["growth"] / abs(s["worst_fall"]) if s["worst_fall"] < 0 else float("nan")


def pct(x, signed=False):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    return f"{x * 100:+.1f}%" if signed else f"{x * 100:.1f}%"


def study(folder: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    tbill = load(folder, "^IRX")
    gold, bonds = load(folder, "GC=F"), load(folder, "VUSTX")
    results, lines = {}, ["# Crash playbook study", "",
                          f"Development before {SPLIT}; evaluation from {SPLIT} (looked at once). Rules fixed before any "
                          "result was seen (see crash_playbook.py).", ""]
    for name, (sym, _, group) in ASSETS.items():
        s = load(folder, sym)
        if s is None or len(s) < 800:
            lines.append(f"- {name}: no data")
            continue
        results[name] = run_asset(s, tbill, group == "crypto")
        results[name]["_group"] = group
    rule_keys = ["Hold"] + [f"{e}+{r}" for e in EXITS for r in ENTRIES]

    def label(k):
        if k == "Hold":
            return "Hold"
        e, r = k.split("+")
        return f"{EXITS[e]} -> {ENTRIES[r]}"

    # choose in development
    score = {}
    for k in rule_keys[1:]:
        diffs, sws = [], []
        for name, res in results.items():
            dv = res.get("dev")
            if not dv:
                continue
            diffs.append(calmar(dv["rules"][k]) - calmar(dv["rules"]["Hold"]))
            sws.append(dv["rules"][k]["switches_yr"])
        score[k] = (float(np.nanmedian(diffs)), float(np.nanmedian(sws)), int(np.nansum(np.array(diffs) > 0)), len(diffs))
    chosen = sorted(score, key=lambda k: (-score[k][0], score[k][1]))[0]

    lines += ["## Which playbook", "",
              "Score: growth a year divided by the worst fall (higher is better), minus Hold's, median across the asset "
              "classes in development.", "",
              "| Playbook | Median score vs Hold (dev) | Beat Hold (dev) | Median score vs Hold (eval) | Beat Hold (eval) | Switches a year (dev) |",
              "| --- | --- | --- | --- | --- | --- |"]
    ev_score = {}
    for k in rule_keys[1:]:
        diffs = [calmar(r["eval"]["rules"][k]) - calmar(r["eval"]["rules"]["Hold"]) for r in results.values() if r.get("eval")]
        ev_score[k] = (float(np.nanmedian(diffs)), int(np.nansum(np.array(diffs) > 0)), len(diffs))
    for k in sorted(rule_keys[1:], key=lambda k: -score[k][0]):
        mark = " **(chosen)**" if k == chosen else ""
        lines.append(f"| {label(k)}{mark} | {score[k][0]:+.3f} | {score[k][2]} of {score[k][3]} | {ev_score[k][0]:+.3f} | "
                     f"{ev_score[k][1]} of {ev_score[k][2]} | {score[k][1]:.1f} |")
    lines.append("")

    summary = {"chosen": chosen, "chosen_label": label(chosen), "score_dev": score, "score_eval": ev_score, "assets": {}}
    for name, res in results.items():
        lines += [f"## {name}", ""]
        summary["assets"][name] = {}
        for win in ("dev", "eval"):
            r = res.get(win)
            if not r:
                continue
            lines += [f"### {'Development' if win == 'dev' else 'Evaluation'}: {r['from']} to {r['to']}", "",
                      "| Playbook | Growth a year | Worst fall | Worst 12 months | Longest under water (days) | Invested | Switches a year |",
                      "| --- | --- | --- | --- | --- | --- | --- |"]
            for k in ["Hold", chosen] + [x for x in rule_keys[1:] if x != chosen]:
                s = r["rules"][k]
                mark = " **(chosen)**" if k == chosen else ""
                lines.append(f"| {label(k)}{mark} | {pct(s['growth'], True)} | {pct(s['worst_fall'])} | {pct(s['worst_12m'], True)} | "
                             f"{s['longest_under']} | {pct(s['invested'])} | {s['switches_yr']:.1f} |")
            cr = r["rules"][chosen]["crashes"]
            if cr:
                lines += ["", f"Crashes, with the chosen playbook ({label(chosen)}):", "",
                          "| Peak | Low | Fall | Share of the fall dodged | Share of the climb back caught | Back in, days after the low | Old high regained |",
                          "| --- | --- | --- | --- | --- | --- | --- |"]
                for x in cr:
                    lines.append(f"| {x['peak']} | {x['trough']} | {pct(x['fall'])} | {pct(x['dodged'])} | {pct(x['caught'])} | "
                                 f"{x['days_after_low'] if x['days_after_low'] is not None else 'not yet'} | {x['regained'] or 'not yet'} |")
            lines.append("")
            summary["assets"][name][win] = {k: {kk: vv for kk, vv in v.items() if not kk.startswith("_")} for k, v in r["rules"].items()}

    # shelter check for the chosen playbook
    lines += ["## Where to shelter", "",
              f"While the chosen playbook ({label(chosen)}) was out of an asset, the average yearly rate earned by each "
              "shelter over those days (whole history; crypto cash earns nothing).", "",
              "| Asset | Days out | Cash (T-bill) | Gold | Long Treasuries |", "| --- | --- | --- | --- | --- |"]
    summary["shelter"] = {}
    for name, res in results.items():
        d = res["_frame"]
        days = []
        for win in ("dev", "eval"):
            if res.get(win):
                inv = res[win]["rules"][chosen]["_inv"]
                sl = d.loc[res[win]["from"]:res[win]["to"]]
                days += list(sl.index[~inv])
        if len(days) < 20:
            continue
        di = pd.DatetimeIndex(days)

        def rate(series, is_rate=False):
            if series is None:
                return float("nan")
            if is_rate:
                v = series.reindex(di).ffill().dropna() / 100
                return float(v.mean()) if len(v) else float("nan")
            rr = series.pct_change().reindex(di).dropna()
            return float((1 + rr).prod() ** (252 / len(rr)) - 1) if len(rr) > 20 else float("nan")
        crypto = res["_group"] == "crypto"
        row = {"days": len(di), "cash": 0.0 if crypto else rate(tbill, True),
               "gold": rate(gold) if name != "Gold" else float("nan"),
               "bonds": rate(bonds) if not name.startswith("Long") else float("nan")}
        summary["shelter"][name] = row
        lines.append(f"| {name} | {row['days']} | {pct(row['cash'], True)} | {pct(row['gold'], True)} | {pct(row['bonds'], True)} |")
    lines.append("")

    # single shares: breadth check of the chosen playbook
    lines += ["## Single shares (breadth check)", "",
              f"30 large US shares that exist today (so the list is flattered), the chosen playbook ({label(chosen)}) "
              "against holding.", "", "| Window | Shares | Better score | Smaller worst fall | Median growth a year (hold / playbook) |",
              "| --- | --- | --- | --- | --- |"]
    summary["shares"] = {}
    agg = {"dev": [], "eval": []}
    for sym in SHARES:
        s = load(folder, sym)
        if s is None or len(s) < 800:
            continue
        res = run_asset(s, tbill, False)
        for win in agg:
            if res.get(win):
                h, c = res[win]["rules"]["Hold"], res[win]["rules"][chosen]
                agg[win].append((calmar(c) > calmar(h), c["worst_fall"] > h["worst_fall"], h["growth"], c["growth"]))
    for win, rows in agg.items():
        if not rows:
            continue
        a = np.array(rows, dtype=float)
        summary["shares"][win] = {"n": len(rows), "better_score": int(a[:, 0].sum()), "smaller_fall": int(a[:, 1].sum()),
                                  "median_growth_hold": float(np.median(a[:, 2])), "median_growth_rule": float(np.median(a[:, 3]))}
        lines.append(f"| {'Development' if win == 'dev' else 'Evaluation'} | {len(rows)} | {int(a[:, 0].sum())} | {int(a[:, 1].sum())} | "
                     f"{pct(np.median(a[:, 2]), True)} / {pct(np.median(a[:, 3]), True)} |")
    lines.append("")

    (out / "report.md").write_text("\n".join(lines))
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    print("\n".join(lines[:40]))


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["fetch", "study"])
    p.add_argument("folder")
    p.add_argument("out", nargs="?")
    a = p.parse_args(argv)
    if a.cmd == "fetch":
        fetch(Path(a.folder))
    else:
        study(Path(a.folder), Path(a.out or "out/crash_playbook"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
