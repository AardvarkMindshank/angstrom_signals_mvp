"""
Business-cycle study (11 Dec 2026): the redo of cycle_finder.py, after Angus: "There are known cyclicals. Why
aren't we finding them. And why are we only testing 85 assets?"

Why the first study could not find them: it looked for cycles of 3-18 months in 3-year windows, while steel,
chemicals, chips and homebuilders follow the business cycle (3-10 years); its trend curve swallowed those waves, and
known cyclicals turn with the economy, not on a clock. This study looks for exactly that.

Every rule below was written down before any result was seen, and is not to be tuned on the results.

Universe (about 1,000): today's S&P 500 and S&P 400 (so survivors only: today's members, not the ones that fell
out), 30 industry funds, 12 commodity futures. Monthly closes (dividend-adjusted) from 1990 where they exist.
Economy (FRED): the Chicago Fed National Activity Index, 3-month average (CFNAIMA3: 0 = trend growth, below -0.7 =
recession risk), the 10-year minus 3-month Treasury spread (T10Y3M), and copper / gold from Yahoo.
CFNAI is used one month late (it is published about 3 weeks after the month) and is the revised series, so it is a
little kinder than what was known at the time; this is said in the report.

Windows: development 1990-2012, evaluation 2013 to now (looked at once).

A. Long price cycles (the flexible sine, done for long cycles)
- On monthly log prices, at each month-end, for periods P of 12 to 96 months (15 steps, log-spaced): weighted least
  squares (weights rising linearly to today) of log price = a + b t + A sin + B cos over the last 2P months
  (at least 1.5P; the trend is a straight line, refitted every month, so slope and timing drift).
  Strength = share of the after-trend wiggle the sine explains; the best P is the month's cycle.
- Chance level: the same fit on 2,000 random walks (95th percentile); and each asset's own shuffled monthly moves
  (200 shuffles). "Cyclic" = above both.
- Test: buy zone (phase 225-315, near the bottom) minus sell zone (45-135, near the top), relative return over the
  next quarter period (3 to 24 months), cyclic months only; rank correlation of projected move and outcome.

B. Which shares really are cyclical?
- Cycle sensitivity: the slope of an asset's monthly return relative to the whole list against the monthly change in
  CFNAIMA3 (same month), fitted separately on development and evaluation.
- Reported: does it last (rank correlation of the two windows' slopes across assets)? The 30 most cyclical in each
  window; the average slope by sector.

C. Can the economy's phase time them?
- Each month-end, from the previous 120 months only: rank every asset by cycle sensitivity; cyclical basket = top
  fifth, defensive basket = bottom fifth (equal weight). Spread = cyclical minus defensive, next 1, 3 and 6 months.
- Phase known at that month-end: CFNAIMA3 (last month's) above or below 0, and rising or falling over 3 months:
  recovery (below 0, rising), expansion (above, rising), slowdown (above, falling), contraction (below, falling).
  Also the curve steepening or flattening over 3 months, and copper/gold above or below its 12-month average.
- Expected before looking (the textbook): cyclicals lead in recovery and expansion, lag in slowdown and contraction.
- A rule: hold the cyclical basket in recovery and expansion, the defensive basket otherwise; against holding both
  equally. 95% intervals by resampling months in blocks of 6.

D. Today: the phase, and the 30 most cyclical shares and funds (whole history).

    python business_cycle.py fetch <folder>          downloads (GitHub runner)
    python business_cycle.py study <folder> <out>    writes report.md, summary.json, today.json
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SPLIT = "2013-01-01"
FUNDS = {"XME": "Metals & mining", "SLX": "Steel", "SMH": "Semiconductors", "SOXX": "Semiconductors (iShares)",
         "XHB": "Homebuilders", "ITB": "Home construction", "XLE": "Energy", "XOP": "Oil & gas producers",
         "OIH": "Oil services", "KBE": "Banks", "KRE": "Regional banks", "IYT": "Transport", "XRT": "Retail",
         "XLB": "Materials", "XLI": "Industrials", "XLY": "Consumer discretionary", "XLP": "Consumer staples",
         "XLU": "Utilities", "XLV": "Health care", "XLF": "Financials", "XLK": "Technology", "COPX": "Copper miners",
         "GDX": "Gold miners", "XAR": "Aerospace & defence", "IBB": "Biotech", "VNQ": "Property (REITs)",
         "PKB": "Building & construction", "XTN": "Transport (equal weight)", "IYM": "Basic materials", "IGE": "Natural resources"}
FUTURES = {"GC=F": "Gold", "SI=F": "Silver", "CL=F": "Oil", "NG=F": "Natural gas", "HG=F": "Copper", "ZC=F": "Corn",
           "ZW=F": "Wheat", "ZS=F": "Soybeans", "KC=F": "Coffee", "SB=F": "Sugar", "CT=F": "Cotton", "LE=F": "Cattle"}
FRED = ("CFNAIMA3", "T10Y3M")
PERIODS = np.unique(np.round(np.geomspace(12, 96, 15)).astype(int))
SEED, BOOT, BLOCK = 13, 2000, 6
BUY, SELL = (225, 315), (45, 135)


# ------------------------------------------------------------------------------------------------ data

def sp400() -> list[dict]:
    import requests
    html = requests.get("https://en.wikipedia.org/wiki/List_of_S%26P_400_companies",
                        headers={"User-Agent": "AngstromSignals/1.0 (market research)"}, timeout=30).text
    for t in pd.read_html(io.StringIO(html)):
        cols = {c.lower(): c for c in map(str, t.columns)}
        sym = next((cols[c] for c in cols if "symbol" in c or "ticker" in c), None)
        sec = next((cols[c] for c in cols if "sector" in c), None)
        if sym and sec and len(t) > 300:
            return [{"ticker": str(r[sym]), "sector": str(r[sec])} for _, r in t.iterrows()]
    return []


def fetch(folder: Path) -> None:
    import requests
    import yfinance as yf
    import equity_universe as eu

    folder.mkdir(parents=True, exist_ok=True)
    meta = {}
    try:
        for x in eu.constituents():
            meta[eu.yahoo_ticker(x["ticker"])] = {"group": "S&P 500", "sector": x.get("sector") or ""}
    except Exception as exc:
        print(f"S&P 500 list failed: {exc}")
    try:
        for x in sp400():
            meta.setdefault(eu.yahoo_ticker(x["ticker"]), {"group": "S&P 400", "sector": x["sector"]})
    except Exception as exc:
        print(f"S&P 400 list failed: {exc}")
    for s, n in FUNDS.items():
        meta[s] = {"group": "fund", "sector": n}
    for s, n in FUTURES.items():
        meta[s] = {"group": "commodity", "sector": n}
    got = 0
    for sym in meta:
        try:
            f = yf.Ticker(sym).history(start="1990-01-01", interval="1mo", auto_adjust=True)
            s = f["Close"].dropna()
            idx = pd.to_datetime(s.index)
            s.index = (idx.tz_localize(None) if idx.tz is not None else idx).to_period("M").to_timestamp("M")
            s = s[~s.index.duplicated(keep="last")]
            if len(s) >= 36:
                s.rename("close").to_frame().to_csv(folder / f"{sym}.csv.gz", index_label="date")
                got += 1
        except Exception as exc:
            print(f"{sym}: failed ({str(exc)[:80]})")
    (folder / "meta.json").write_text(json.dumps(meta))
    for sid in FRED:
        try:
            txt = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=60).text
            (folder / f"fred_{sid}.csv").write_text(txt)
            print(f"FRED {sid}: {len(txt.splitlines())} rows")
        except Exception as exc:
            print(f"FRED {sid}: failed ({exc})")
    print(f"assets: {got} of {len(meta)}")


def monthly(folder: Path, sym: str) -> pd.Series | None:
    p = folder / f"{sym}.csv.gz"
    if not p.exists():
        return None
    s = pd.read_csv(p, parse_dates=["date"]).set_index("date")["close"].sort_index()
    s = s[s > 0]
    s.index = s.index.to_period("M").to_timestamp("M")
    return s[~s.index.duplicated(keep="last")]


def fred(folder: Path, sid: str) -> pd.Series | None:
    p = folder / f"fred_{sid}.csv"
    if not p.exists():
        return None
    d = pd.read_csv(p)
    d.columns = ["date", "v"]
    d["v"] = pd.to_numeric(d["v"], errors="coerce")
    s = d.dropna().set_index(pd.to_datetime(d.dropna()["date"]))["v"]
    return s.resample("ME").last()


# ------------------------------------------------------------------------------------------------ A: long cycles

_des: dict = {}


def fit(y: np.ndarray, P: int):
    n = min(2 * P, len(y))
    if n < 1.5 * P:
        return None
    key = (n, P)
    if key not in _des:
        t = np.arange(-n + 1, 1, dtype=float)
        w = np.sqrt(np.linspace(1.0 / n, 1.0, n))
        Xt = np.column_stack([np.ones(n), t / n]) * w[:, None]
        Xf = np.column_stack([np.ones(n), t / n, np.sin(2 * np.pi * t / P), np.cos(2 * np.pi * t / P)]) * w[:, None]
        _des[key] = (w, Xt, np.linalg.pinv(Xt), Xf, np.linalg.pinv(Xf))
    w, Xt, pt, Xf, pf = _des[key]
    yw = y[-n:] * w
    rt, bf = yw - Xt @ (pt @ yw), pf @ yw
    rf = yw - Xf @ bf
    ss = float(rt @ rt)
    if ss <= 0:
        return None
    th = np.arctan2(bf[3], bf[2])
    return 1 - float(rf @ rf) / ss, float(np.degrees(th) % 360), float(np.hypot(bf[2], bf[3]) * (np.cos(th) - np.sin(th)))


def best(y: np.ndarray):
    out = None
    for P in PERIODS:
        f = fit(y, int(P))
        if f and (out is None or f[0] > out[0]):
            out = (f[0], f[1], f[2], int(P))
    return out


def chance(rets: np.ndarray, runs: int, n: int, rng) -> float:
    vals = []
    for _ in range(runs):
        b = best(np.cumsum(rng.choice(rets, n, replace=True)))
        if b:
            vals.append(b[0])
    return float(np.percentile(vals, 95)) if vals else 1.0


def zone(ph):
    return "buy" if BUY[0] <= ph < BUY[1] else "sell" if SELL[0] <= ph < SELL[1] else "between"


def boot(df: pd.DataFrame, stat, key="month"):
    months = np.array(sorted(df[key].unique()))
    if len(months) < 12:
        return (float("nan"),) * 3
    est = stat(df)
    groups = {m: g for m, g in df.groupby(key)}
    rng, vals = np.random.default_rng(SEED), []
    nb = int(np.ceil(len(months) / BLOCK))
    for _ in range(BOOT):
        st = rng.integers(0, len(months), nb)
        pick = [months[(s + k) % len(months)] for s in st for k in range(BLOCK)][:len(months)]
        v = stat(pd.concat([groups[m] for m in pick], ignore_index=True))
        if np.isfinite(v):
            vals.append(v)
    lo, hi = np.percentile(vals, [2.5, 97.5]) if vals else (float("nan"),) * 2
    return float(est), float(lo), float(hi)


def gap(df):
    b, s = df.loc[df["zone"] == "buy", "out"], df.loc[df["zone"] == "sell", "out"]
    return b.mean() - s.mean() if len(b) > 5 and len(s) > 5 else float("nan")


# ------------------------------------------------------------------------------------------------ study

def study(folder: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    meta = json.loads((folder / "meta.json").read_text())
    px = {s: monthly(folder, s) for s in meta}
    px = {s: p for s, p in px.items() if p is not None and len(p) >= 60}
    lp = pd.DataFrame({s: np.log(p) for s, p in px.items()}).sort_index()
    rets = lp.diff()
    mkt = rets.mean(axis=1)
    rel = rets.sub(mkt, axis=0)
    cf, curve = fred(folder, "CFNAIMA3"), fred(folder, "T10Y3M")
    cg = None
    if "HG=F" in px and "GC=F" in px:
        cg = (px["HG=F"] / px["GC=F"]).dropna()
    fmt = lambda t, k=100: f"{t[0] * k:+.2f} [{t[1] * k:+.2f}, {t[2] * k:+.2f}]"
    L = ["# Business-cycle study", "",
         f"{len(px)} assets with at least 5 years of monthly prices ({sum(meta[s]['group'] in ('S&P 500', 'S&P 400') for s in px)} shares, "
         f"{sum(meta[s]['group'] == 'fund' for s in px)} industry funds, {sum(meta[s]['group'] == 'commodity' for s in px)} commodities). "
         f"Development before {SPLIT}, evaluation after (one look). Today's index members only, so the list is flattered. "
         "Rules fixed before any result was seen (see business_cycle.py).", ""]
    summary = {"assets": len(px)}

    # ---- A
    rng = np.random.default_rng(SEED)
    walk = chance(rng.standard_normal(5000) * 0.07, 2000, 200, rng)
    rows = []
    months = lp.index
    for s in lp.columns:
        y_all = lp[s]
        r = rets[s].dropna().values
        if len(r) < 120:
            continue
        own = chance(r, 200, min(len(r), 200), rng)
        level = max(walk, own)
        for i in range(len(months)):
            y = y_all.iloc[:i + 1].dropna().values
            if len(y) < 1.5 * PERIODS[0] + 24:
                continue
            b = best(y)
            if not b or b[0] <= level:
                continue
            h = int(min(max(round(b[3] / 4), 3), 24))
            if i + h >= len(months):
                o = np.nan
            else:
                o = float(rel[s].iloc[i + 1:i + 1 + h].sum())
            rows.append({"month": months[i], "asset": s, "strength": b[0], "phase": b[1], "proj": b[2], "period": b[3],
                         "zone": zone(b[1]), "out": o})
    A = pd.DataFrame(rows)
    counted = lp.notna().sum().sum()
    L += ["## A. Long price cycles (1 to 8 years)", "",
          f"Chance level from random walks: {walk:.2f}; each asset must also beat its own shuffled moves. "
          f"Cyclic asset-months: {len(A)} of about {int(counted)} ({len(A) / counted * 100:.1f}%; chance alone gives about 5%).", ""]
    summary["A"] = {"cyclic_months": int(len(A)), "asset_months": int(counted), "walk_level": walk}
    if len(A):
        A["group"] = A["asset"].map(lambda s: meta[s]["group"])
        L += ["| Group | Cyclic asset-months | Assets with any | Typical cycle (months) |", "| --- | --- | --- | --- |"]
        for g, d in A.groupby("group"):
            L.append(f"| {g} | {len(d)} | {d['asset'].nunique()} | {d['period'].median():.0f} |")
        done = A.dropna(subset=["out"])
        L += ["", "| Window | Cyclic asset-months | Buy minus sell, points over the next quarter cycle | Projected move vs outcome (rank correlation) |",
              "| --- | --- | --- | --- |"]
        for name, part in (("Development", done[done["month"] < pd.Timestamp(SPLIT)]), ("Evaluation", done[done["month"] >= pd.Timestamp(SPLIT)])):
            g = boot(part, gap)
            c = boot(part, lambda d: d["proj"].rank().corr(d["out"].rank()) if len(d) > 20 else float("nan"))
            L.append(f"| {name} | {len(part)} | {fmt(g)} | {fmt(c, 1)} |")
            summary["A"][name] = {"gap": g, "corr": c, "n": int(len(part))}
    L.append("")

    # ---- B
    L += ["## B. Which assets really are cyclical?", ""]
    if cf is None:
        L += ["The economy series (FRED) could not be downloaded; B and C are skipped.", ""]
    else:
        dcf = cf.diff()
        slopes = {}
        for win, m in (("dev", rel.index < pd.Timestamp(SPLIT)), ("eval", rel.index >= pd.Timestamp(SPLIT))):
            x = dcf.reindex(rel.index)[m]
            sl = {}
            for s in rel.columns:
                d = pd.concat([rel[s][m], x], axis=1).dropna()
                if len(d) >= 48 and d.iloc[:, 1].std() > 0:
                    sl[s] = float(np.polyfit(d.iloc[:, 1], d.iloc[:, 0], 1)[0])
            slopes[win] = pd.Series(sl)
        both = pd.concat(slopes, axis=1).dropna()
        rho = both["dev"].rank().corr(both["eval"].rank())
        L += [f"Cycle sensitivity = extra monthly return against the list for each 1-point change in CFNAIMA3. "
              f"Assets with both windows: {len(both)}. Does it last? Rank correlation between the windows: {rho:+.2f} "
              "(0 = no link, 1 = the same order).", ""]
        summary["B"] = {"persistence": float(rho), "n": int(len(both))}
        sec = pd.DataFrame({"slope": both.mean(axis=1), "sector": [meta[s]["sector"] if meta[s]["group"] != "commodity" else "Commodities" for s in both.index],
                            "group": [meta[s]["group"] for s in both.index]})
        shares = sec[sec["group"].isin(["S&P 500", "S&P 400"])]
        L += ["By sector (shares, average of both windows, percentage points per point of CFNAIMA3):", "",
              "| Sector | Shares | Sensitivity, dev | Sensitivity, eval |", "| --- | --- | --- | --- |"]
        for g in shares.groupby("sector")["slope"].mean().sort_values(ascending=False).index:
            ids = shares.index[shares["sector"] == g]
            L.append(f"| {g} | {len(ids)} | {both.loc[ids, 'dev'].mean() * 100:+.2f} | {both.loc[ids, 'eval'].mean() * 100:+.2f} |")
        L += ["", "Industry funds and commodities:", "", "| Asset | Sensitivity, dev | Sensitivity, eval |", "| --- | --- | --- |"]
        for s in sec[~sec["group"].isin(["S&P 500", "S&P 400"])].sort_values("slope", ascending=False).index:
            L.append(f"| {meta[s]['sector']} ({s}) | {both.loc[s, 'dev'] * 100:+.2f} | {both.loc[s, 'eval'] * 100:+.2f} |")
        top = sec.sort_values("slope", ascending=False).head(30)
        L += ["", "The 30 most cyclical (both windows averaged):", "", "| Asset | Group | Sector | Dev | Eval |", "| --- | --- | --- | --- | --- |"]
        for s in top.index:
            L.append(f"| {s} | {meta[s]['group']} | {meta[s]['sector']} | {both.loc[s, 'dev'] * 100:+.2f} | {both.loc[s, 'eval'] * 100:+.2f} |")
        L.append("")

        # ---- C
        known = cf.shift(1)                                     # last month's figure is what's known at month-end
        phase = pd.Series(index=rel.index, dtype=object)
        lvl, chg = known.reindex(rel.index), known.diff(3).reindex(rel.index)
        phase[(lvl < 0) & (chg > 0)] = "recovery"
        phase[(lvl >= 0) & (chg > 0)] = "expansion"
        phase[(lvl >= 0) & (chg <= 0)] = "slowdown"
        phase[(lvl < 0) & (chg <= 0)] = "contraction"
        steep = curve.diff(3).reindex(rel.index) > 0 if curve is not None else None
        cgu = (cg > cg.rolling(12).mean()).reindex(rel.index) if cg is not None else None
        recs = []
        R = rets.values
        for i in range(120, len(rel) - 1):
            m = rel.index[i]
            x = dcf.reindex(rel.index).iloc[i - 119:i + 1].values
            win = rel.iloc[i - 119:i + 1]
            ok = np.isfinite(x)
            if ok.sum() < 60:
                continue
            xs = x[ok] - x[ok].mean()
            ys = win.values[ok]
            have = np.isfinite(ys).sum(axis=0) >= 60
            ysz = np.where(np.isfinite(ys), ys, 0) - np.nanmean(np.where(np.isfinite(ys), ys, np.nan), axis=0)
            beta = (xs @ np.nan_to_num(ysz)) / (xs @ xs)
            cols = np.where(have & np.isfinite(R[i + 1]))[0]
            if len(cols) < 50:
                continue
            b = beta[cols]
            q_hi, q_lo = np.quantile(b, 0.8), np.quantile(b, 0.2)
            cyc, dfn = cols[b >= q_hi], cols[b <= q_lo]
            row = {"month": m, "phase": phase.iloc[i], "steep": bool(steep.iloc[i]) if steep is not None and pd.notna(steep.iloc[i]) else None,
                   "cg_up": bool(cgu.iloc[i]) if cgu is not None and pd.notna(cgu.iloc[i]) else None}
            for h in (1, 3, 6):
                if i + h < len(rel):
                    fr = np.nansum(R[i + 1:i + 1 + h], axis=0)
                    row[f"cyc{h}"], row[f"def{h}"] = float(np.nanmean(fr[cyc])), float(np.nanmean(fr[dfn]))
                    row[f"s{h}"] = row[f"cyc{h}"] - row[f"def{h}"]
            recs.append(row)
        C = pd.DataFrame(recs)
        L += ["## C. Can the economy's phase time them?", "",
              "Each month, the most cyclical fifth (by the last 10 years) minus the least cyclical fifth: average "
              "spread over the next 3 months, in percentage points, by the phase known at the time.", "",
              "| Phase | Months (dev / eval) | Spread next 3 months, dev | Spread next 3 months, eval |", "| --- | --- | --- | --- |"]
        summary["C"] = {}
        dv, ev = C[C["month"] < pd.Timestamp(SPLIT)], C[C["month"] >= pd.Timestamp(SPLIT)]
        mean3 = lambda d: d["s3"].mean() if len(d) > 5 else float("nan")
        for ph in ("recovery", "expansion", "slowdown", "contraction"):
            a, b = dv[dv["phase"] == ph].dropna(subset=["s3"]), ev[ev["phase"] == ph].dropna(subset=["s3"])
            ga, gb = boot(a, mean3), boot(b, mean3)
            L.append(f"| {ph} | {len(a)} / {len(b)} | {fmt(ga)} | {fmt(gb)} |")
            summary["C"][ph] = {"dev": ga, "eval": gb, "n": [int(len(a)), int(len(b))]}
        for label, col in (("Yield curve steepening", "steep"), ("Copper/gold above its 12-month average", "cg_up")):
            for val in (True, False):
                a = dv[dv[col] == val].dropna(subset=["s3"])
                b = ev[ev[col] == val].dropna(subset=["s3"])
                L.append(f"| {label}: {'yes' if val else 'no'} | {len(a)} / {len(b)} | {fmt(boot(a, mean3))} | {fmt(boot(b, mean3))} |")
        # the rule
        C["rule"] = np.where(C["phase"].isin(["recovery", "expansion"]), C["cyc1"], C["def1"])
        C["both"] = (C["cyc1"] + C["def1"]) / 2
        L += ["", "Rule: cyclical basket in recovery and expansion, defensive basket otherwise; against holding both equally (monthly).", "",
              "| Window | Growth a year (rule / both) | Worst fall (rule / both) |", "| --- | --- | --- |"]
        for name, part in (("Development", C[C["month"] < pd.Timestamp(SPLIT)]), ("Evaluation", C[C["month"] >= pd.Timestamp(SPLIT)])):
            part = part.dropna(subset=["rule", "both"])
            if len(part) < 12:
                continue
            res = []
            for col in ("rule", "both"):
                w = np.exp(part[col].cumsum())
                yrs = len(part) / 12
                res.append((float(w.iloc[-1] ** (1 / yrs) - 1), float((w / w.cummax() - 1).min())))
            L.append(f"| {name} | {res[0][0] * 100:+.1f}% / {res[1][0] * 100:+.1f}% | {res[0][1] * 100:.1f}% / {res[1][1] * 100:.1f}% |")
            summary["C"][f"rule_{name}"] = res
        L.append("")
        # ---- D
        now_phase = phase.dropna().iloc[-1] if phase.notna().any() else "unknown"
        L += ["## D. Today", "", f"Phase (CFNAIMA3 for {known.dropna().index[-1]:%b %Y}: {known.dropna().iloc[-1]:+.2f}, "
              f"3-month change {known.diff(3).dropna().iloc[-1]:+.2f}): **{now_phase}**.", ""]
        (out / "today.json").write_text(json.dumps({"phase": now_phase, "cfnai": float(known.dropna().iloc[-1]),
                                                    "most_cyclical": [{"asset": s, "group": meta[s]["group"], "sector": meta[s]["sector"],
                                                                       "sensitivity": float(sec.loc[s, "slope"])} for s in top.index]}, indent=1))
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
        study(Path(a.folder), Path(a.out or "out/business_cycle"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
