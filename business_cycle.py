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

Revised the same evening after an independent quant review, before any result was read:
- Must-pass first: the cyclical industry funds (steel, chips, homebuilders, energy, materials) must show more economy
  sensitivity than staples and utilities; reported at the top, PASS or FAIL.
- Sensitivity also measured with prices LEADING the economy by 3 months (shares move before the data); part C ranks by
  that lead measure, using only pairs published by the month-end.
- Part C beta fixed (each asset fitted only on months where it has prices); CFNAI one month late (2 months as a check,
  with how often the phase differs); costs 0.1% per unit of basket turnover and 0.2% per switch between baskets;
  basket returns from simple returns; the number of separate phase spells reported; the unfinished latest month dropped.
- Part A chance level from fat-tailed random walks only (an asset's own shuffled moves used later prices).
- Finer industries for shares (GICS sub-industry from the index lists).

Revised again after an independent senior-trader review, before any result was read:
- Part C is run on the 49 industry portfolios of Fama and French (Ken French's data library, monthly since 1926,
  including companies that later failed, so no survivor bias), from 1967 (when CFNAI starts): rolling 10-year lead
  sensitivity; development 1977-2005, evaluation 2006 on (2008 and 2020 in it). Benchmark: the whole US market
  (total return). A member would trade it with industry funds.
- The phase has a dead band (CFNAIMA3 must pass +0.2 / -0.2 to change side) and must hold two months running before
  a switch.
- Must-pass on the industries too: steel, mining, chips, autos, building materials and machinery above utilities,
  food, tobacco, beer and drugs.
- Forex pairs (AUDJPY, AUDUSD, NZDUSD, USDCAD, USDJPY, USDCHF) and Bitcoin added to part B as descriptive rows.
- Part A (price sine-fitting) is research only and not for members.

    python business_cycle.py fetch <folder>          downloads (GitHub runner)
    python business_cycle.py study <folder> <out>    writes report.md, summary.json, today.json
"""
from __future__ import annotations

from research_guard import cut as _holdout_cut   # 🔒 data from 30 Oct 2024 on is never read (Angus, 12 Dec 2026)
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
FOREX = {"AUDJPY=X": "AUD/JPY", "AUDUSD=X": "AUD/USD", "NZDUSD=X": "NZD/USD", "USDCAD=X": "USD/CAD",
         "USDJPY=X": "USD/JPY", "USDCHF=X": "USD/CHF", "BTC-USD": "Bitcoin"}
FF = {"ind49": "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_CSV.zip",
      "factors": "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip"}
FF_CYC = ["Steel", "Mines", "Chips", "Autos", "BldMt", "Mach"]
FF_DEF = ["Util", "Food", "Smoke", "Beer", "Drugs"]
FRED = ("CFNAIMA3", "T10Y3M")
PERIODS = np.unique(np.round(np.geomspace(12, 96, 15)).astype(int))
SEED, BOOT, BLOCK = 13, 2000, 6
BUY, SELL = (225, 315), (45, 135)


# ------------------------------------------------------------------------------------------------ data

def wiki_list(url: str) -> list[dict]:
    import requests
    html = requests.get(url, headers={"User-Agent": "AngstromSignals/1.0 (market research)"}, timeout=30).text
    for t in pd.read_html(io.StringIO(html)):
        cols = {c.lower(): c for c in map(str, t.columns)}
        sym = next((cols[c] for c in cols if "symbol" in c or "ticker" in c), None)
        sec = next((cols[c] for c in cols if "sector" in c), None)
        sub = next((cols[c] for c in cols if "sub-industry" in c or "sub industry" in c), None)
        if sym and sec and len(t) > 300:
            return [{"ticker": str(r[sym]), "sector": str(r[sec]), "sub": str(r[sub]) if sub else ""} for _, r in t.iterrows()]
    return []


def fetch(folder: Path) -> None:
    import requests
    import yfinance as yf
    import equity_universe as eu

    folder.mkdir(parents=True, exist_ok=True)
    meta = {}
    for grp, url in (("S&P 500", "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"),
                     ("S&P 400", "https://en.wikipedia.org/wiki/List_of_S%26P_400_companies")):
        try:
            for x in wiki_list(url):
                meta.setdefault(eu.yahoo_ticker(x["ticker"]), {"group": grp, "sector": x["sector"], "sub": x["sub"]})
        except Exception as exc:
            print(f"{grp} list failed: {exc}")
    if not any(m["group"] == "S&P 500" for m in meta.values()):
        for x in eu.constituents():
            meta[eu.yahoo_ticker(x["ticker"])] = {"group": "S&P 500", "sector": x.get("sector") or "", "sub": ""}
    for s, n in FUNDS.items():
        meta[s] = {"group": "fund", "sector": n}
    for s, n in FUTURES.items():
        meta[s] = {"group": "commodity", "sector": n}
    for s, n in FOREX.items():
        meta[s] = {"group": "forex" if s.endswith("=X") else "crypto", "sector": n}
    for key, url in FF.items():
        try:
            (folder / f"ff_{key}.zip").write_bytes(requests.get(url, timeout=60).content)
            print(f"Fama-French {key}: saved")
        except Exception as exc:
            print(f"Fama-French {key}: failed ({exc})")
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
    s = _holdout_cut(pd.read_csv(p, parse_dates=["date"]).set_index("date")["close"].sort_index())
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
    s = _holdout_cut(d.dropna().set_index(pd.to_datetime(d.dropna()["date"]))["v"])
    return s.resample("ME").last()


def ff_monthly(folder: Path, key: str) -> pd.DataFrame | None:
    """The first (monthly) table of a Ken French CSV zip, as decimal returns indexed by month-end."""
    import zipfile
    p = folder / f"ff_{key}.zip"
    if not p.exists():
        return None
    with zipfile.ZipFile(p) as z:
        txt = z.read(z.namelist()[0]).decode("latin-1").splitlines()
    head = next(i for i, ln in enumerate(txt) if ln.strip().startswith(",") and len(ln.split(",")) > 2)
    cols = [c.strip() for c in txt[head].split(",")][1:]
    rows = []
    for ln in txt[head + 1:]:
        parts = [x.strip() for x in ln.split(",")]
        if len(parts[0]) != 6 or not parts[0].isdigit():
            break
        rows.append([parts[0]] + parts[1:len(cols) + 1])
    d = pd.DataFrame(rows, columns=["ym"] + cols)
    d.index = pd.to_datetime(d.pop("ym"), format="%Y%m") + pd.offsets.MonthEnd(0)
    d = d.apply(pd.to_numeric, errors="coerce").replace([-99.99, -999], np.nan) / 100
    return d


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


def boot(df: pd.DataFrame, stat, key="month", block=BLOCK):
    months = np.array(sorted(df[key].unique()))
    if len(months) < 12:
        return (float("nan"),) * 3
    est = stat(df)
    groups = {m: g for m, g in df.groupby(key)}
    rng, vals = np.random.default_rng(SEED), []
    nb = int(np.ceil(len(months) / block))
    for _ in range(BOOT):
        st = rng.integers(0, len(months), nb)
        pick = [months[(s + k) % len(months)] for s in st for k in range(block)][:len(months)]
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
    lp = lp[lp.index < pd.Timestamp.today().to_period("M").to_timestamp("M")]      # drop the unfinished month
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
    walk = chance(rng.standard_t(4, 20000) * 0.05, 2000, 200, rng)
    rows, scanned = [], 0
    months = lp.index
    for s in lp.columns:
        y_all = lp[s]
        r = rets[s].dropna().values
        if len(r) < 120:
            continue
        level = walk
        for i in range(len(months)):
            y = y_all.iloc[:i + 1].dropna().values
            if len(y) < 1.5 * PERIODS[0] + 24:
                continue
            scanned += 1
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
    counted = max(scanned, 1)
    L += ["## A. Long price cycles (1 to 8 years)", "",
          f"Chance level from fat-tailed random walks: {walk:.2f}. "
          f"Cyclic asset-months: {len(A)} of {int(counted)} scanned ({len(A) / counted * 100:.1f}%; chance alone gives about 5%).", ""]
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
            g = boot(part, gap, block=24)
            c = boot(part, lambda d: d["proj"].rank().corr(d["out"].rank()) if len(d) > 20 else float("nan"), block=24)
            L.append(f"| {name} | {len(part)} | {fmt(g)} | {fmt(c, 1)} |")
            summary["A"][name] = {"gap": g, "corr": c, "n": int(len(part))}
    L.append("")

    # ---- B
    L += ["## B. Which assets really are cyclical?", ""]
    if cf is None:
        L += ["The economy series (FRED) could not be downloaded; B and C are skipped.", ""]
    else:
        dcf = cf.diff().reindex(rel.index)

        def slope(y, x):
            d = pd.concat([y, x], axis=1).dropna()
            if len(d) < 48 or d.iloc[:, 1].std() == 0:
                return np.nan
            return float(np.polyfit(d.iloc[:, 1], d.iloc[:, 0], 1)[0])
        sl = {}
        for lead in (0, 3):
            x = dcf.shift(-lead)                         # lead 3: this month's price move against the economy 3 months on
            for win, m in (("dev", rel.index < pd.Timestamp(SPLIT)), ("eval", rel.index >= pd.Timestamp(SPLIT))):
                sl[(lead, win)] = pd.Series({s_: slope(rel[s_][m], x[m]) for s_ in rel.columns})
        S = pd.DataFrame({f"{l}|{w}": v for (l, w), v in sl.items()})
        S["all0"] = pd.Series({s_: slope(rel[s_], dcf) for s_ in rel.columns})
        S["all3"] = pd.Series({s_: slope(rel[s_], dcf.shift(-3)) for s_ in rel.columns})
        # must-pass
        cyc_funds, def_funds = ["SLX", "SMH", "SOXX", "XHB", "ITB", "XLE", "XLB", "XME"], ["XLP", "XLU"]
        mp = []
        for col, lab in (("all0", "same month"), ("all3", "prices 3 months ahead of the economy")):
            cv = S.loc[[f for f in cyc_funds if f in S.index], col].dropna()
            dv = S.loc[[f for f in def_funds if f in S.index], col].dropna()
            ok = len(cv) >= 4 and len(dv) == 2 and bool((cv > dv.max()).all())     # charter: EACH above both
            mp.append((lab, ok, cv, dv))
        L += ["### Must-pass: known cyclicals above known defensives (each cyclical fund above both staples and utilities)", ""]
        for lab, ok, cv, dv in mp:
            L.append(f"- {'PASS' if ok else 'FAIL'} ({lab}): cyclical funds median {cv.median() * 100:+.2f}, staples/utilities "
                     + ", ".join(f"{k} {v * 100:+.2f}" for k, v in dv.items()) + "; each: "
                     + ", ".join(f"{k} {v * 100:+.2f}" for k, v in cv.items()))
        L.append("")
        summary["B"] = {"must_pass": {lab: bool(ok) for lab, ok, _, _ in mp}}
        for lead in (0, 3):
            both = S[[f"{lead}|dev", f"{lead}|eval"]].dropna()
            rho = both.iloc[:, 0].rank().corr(both.iloc[:, 1].rank())
            summary["B"][f"persistence_lead{lead}"] = float(rho)
            L.append(f"- Does it last ({'same month' if lead == 0 else 'prices 3 months ahead'})? Rank correlation of the "
                     f"development and evaluation sensitivities across {len(both)} assets: {rho:+.2f} (0 = no link, 1 = same order).")
        L += ["", "Sensitivity = extra monthly return against the list, in percentage points, per 1-point change in CFNAIMA3 "
              "(the economy's activity index). 'Lead' = the price move 3 months before the economic change.", ""]
        S["group"] = [meta[x]["group"] for x in S.index]
        S["sector"] = [meta[x]["sector"] if meta[x]["group"] != "commodity" else "Commodities" for x in S.index]
        S["sub"] = [meta[x].get("sub", "") for x in S.index]
        shares = S[S["group"].isin(["S&P 500", "S&P 400"])]
        L += ["By sector (shares):", "", "| Sector | Shares | Same month, dev / eval | Lead 3 months, dev / eval |", "| --- | --- | --- | --- |"]
        for g in shares.groupby("sector")["all3"].mean().sort_values(ascending=False).index:
            d = shares[shares["sector"] == g]
            L.append(f"| {g} | {len(d)} | {d['0|dev'].mean() * 100:+.2f} / {d['0|eval'].mean() * 100:+.2f} | {d['3|dev'].mean() * 100:+.2f} / {d['3|eval'].mean() * 100:+.2f} |")
        subs = shares[shares["sub"] != ""].groupby("sub").filter(lambda d: len(d) >= 4).groupby("sub")["all3"].agg(["mean", "count"])
        if len(subs):
            subs = subs.sort_values("mean", ascending=False)
            L += ["", "Industries (at least 4 shares), most and least cyclical by the lead measure:", "", "| Industry | Shares | Lead 3 months, whole history |", "| --- | --- | --- |"]
            for g, r in pd.concat([subs.head(15), subs.tail(10)]).iterrows():
                L.append(f"| {g} | {int(r['count'])} | {r['mean'] * 100:+.2f} |")
        L += ["", "Industry funds and commodities:", "", "| Asset | Same month, whole history | Lead 3 months, whole history |", "| --- | --- | --- |"]
        for x in S[~S["group"].isin(["S&P 500", "S&P 400"])].sort_values("all3", ascending=False).index:
            L.append(f"| {meta[x]['sector']} ({x}) | {S.loc[x, 'all0'] * 100:+.2f} | {S.loc[x, 'all3'] * 100:+.2f} |")
        long_hist = [x for x in S.index if lp[x].notna().sum() >= 180]
        top = S.loc[long_hist].dropna(subset=["all3"]).sort_values("all3", ascending=False).head(30)
        L += ["", "The 30 most cyclical with at least 15 years of prices (lead measure, whole history; research only, not for members):", "", "| Asset | Group | Sector | Industry | Lead 3 months |", "| --- | --- | --- | --- | --- |"]
        for x in top.index:
            L.append(f"| {x} | {meta[x]['group']} | {meta[x]['sector']} | {meta[x].get('sub', '')} | {S.loc[x, 'all3'] * 100:+.2f} |")
        L.append("")

        # ---- C (on the Fama-French 49 industries)
        ind, fac = ff_monthly(folder, "ind49"), ff_monthly(folder, "factors")
        cfm = cf.copy()
        steep = (curve.resample("ME").last().diff(3) > 0) if curve is not None else None
        cgu = (cg > cg.rolling(12).mean()) if cg is not None else None

        def confirmed_phase(lag):
            known = cfm.shift(lag).dropna()
            side, raw = None, {}
            for t, v in known.items():
                if side is None:
                    side = "up" if v >= 0 else "down"
                elif side == "down" and v > 0.2:
                    side = "up"
                elif side == "up" and v < -0.2:
                    side = "down"
                chg = v - known.shift(3).get(t, np.nan)
                if not np.isfinite(chg):
                    continue
                raw[t] = {"down": {True: "recovery", False: "contraction"}, "up": {True: "expansion", False: "slowdown"}}[side][chg > 0]
            raw = pd.Series(raw)
            conf, cur, cand, n = {}, None, None, 0
            for t, ph in raw.items():
                if cur is None:
                    cur = ph
                elif ph != cur:
                    cand, n = (ph, n + 1) if ph == cand else (ph, 1)
                    if n >= 2:
                        cur, cand, n = ph, None, 0
                else:
                    cand, n = None, 0
                conf[t] = cur
            return pd.Series(conf)
        if ind is None or fac is None:
            L += ["## C. Can the economy's phase time cyclical industries?", "", "The Fama-French industry data could not be downloaded; C is skipped.", ""]
            phase = confirmed_phase(1)
        else:
            mkt = (fac["Mkt-RF"] + fac["RF"]).rename("mkt")
            ind = ind.loc["1960-01-01":]
            phase, phase2 = confirmed_phase(1), confirmed_phase(2)
            common = phase.index.intersection(phase2.index)
            agree = float((phase[common] == phase2[common]).mean())
            spells = int((phase != phase.shift()).sum())
            relind = ind.sub(mkt.reindex(ind.index), axis=0)
            dcfm = cfm.diff().reindex(ind.index)
            # must-pass on industries: whole-history lead-3 sensitivity
            lead = pd.Series({k: slope(relind[k], dcfm.shift(-3)) for k in ind.columns})
            cy = lead.reindex([k for k in FF_CYC if k in lead.index]).dropna()
            de = lead.reindex([k for k in FF_DEF if k in lead.index]).dropna()
            ok_ind = len(cy) >= 4 and len(de) >= 3 and cy.median() > de.median() and (cy > de.median()).sum() >= 4
            L += ["## C. Can the economy's phase time cyclical industries?", "",
                  "### Must-pass: cyclical industries above defensive ones (Fama-French 49, prices 3 months ahead of the economy)", "",
                  f"- {'PASS' if ok_ind else 'FAIL'}: cyclical " + ", ".join(f"{k} {v * 100:+.2f}" for k, v in cy.items())
                  + "; defensive " + ", ".join(f"{k} {v * 100:+.2f}" for k, v in de.items()), "",
                  "Industries ranked (whole history, lead measure): most cyclical " + ", ".join(lead.sort_values(ascending=False).head(10).index)
                  + "; least cyclical " + ", ".join(lead.sort_values().head(10).index) + ".", "",
                  f"Phase from CFNAIMA3 one month late, with a dead band (must pass +/-0.2 to change side) and two months running "
                  f"before a switch. With two months late the phase agrees {agree * 100:.0f}% of the time. {spells} separate phase spells "
                  "since 1967. CFNAI is the revised series (a little kinder than what was known at the time).", ""]
            summary["C"] = {"must_pass_industries": bool(ok_ind), "phase_agree_2m": agree, "spells": spells}
            R = ind.values
            X = dcfm.values
            recs, prev = [], {"cyc": set(), "def": set()}
            for i in range(124, len(ind) - 1):
                t_hi, t_lo = i - 4, i - 4 - 119
                if t_lo < 0:
                    continue
                x = X[t_lo + 3:t_hi + 4]
                Y = relind.values[t_lo:t_hi + 1]
                betas = np.full(Y.shape[1], np.nan)
                for j in range(Y.shape[1]):
                    ok = np.isfinite(Y[:, j]) & np.isfinite(x)
                    if ok.sum() >= 60:
                        xc = x[ok] - x[ok].mean()
                        if xc @ xc > 0:
                            betas[j] = (xc @ (Y[ok, j] - Y[ok, j].mean())) / (xc @ xc)
                cols = np.where(np.isfinite(betas) & np.isfinite(R[i + 1]))[0]
                if len(cols) < 30:
                    continue
                b = betas[cols]
                cyc, dfn = set(cols[b >= np.quantile(b, 0.8)]), set(cols[b <= np.quantile(b, 0.2)])
                turn = {k: (len(v ^ prev[k]) / max(len(v), 1)) if prev[k] else 1.0 for k, v in (("cyc", cyc), ("def", dfn))}
                prev = {"cyc": cyc, "def": dfn}
                m_ = ind.index[i]
                row = {"month": m_, "phase": phase.get(m_), "turn_cyc": turn["cyc"], "turn_def": turn["def"],
                       "steep": bool(steep.get(m_)) if steep is not None and pd.notna(steep.get(m_)) else None,
                       "cg_up": bool(cgu.get(m_)) if cgu is not None and pd.notna(cgu.get(m_)) else None}
                for h in (1, 3, 6):
                    if i + h < len(ind):
                        g = np.nanprod(1 + R[i + 1:i + 1 + h], axis=0) - 1
                        row[f"cyc{h}"], row[f"def{h}"] = float(np.nanmean(g[list(cyc)])), float(np.nanmean(g[list(dfn)]))
                        row[f"s{h}"] = row[f"cyc{h}"] - row[f"def{h}"]
                        row[f"mkt{h}"] = float(np.prod(1 + mkt.reindex(ind.index).values[i + 1:i + 1 + h]) - 1)
                recs.append(row)
            C = pd.DataFrame(recs)
            split_c = pd.Timestamp("2006-01-01")
            dv, ev = C[C["month"] < split_c], C[C["month"] >= split_c]
            mean3 = lambda d: d["s3"].mean() if len(d) > 5 else float("nan")
            L += ["Each month: the most cyclical fifth of industries (last 10 years, published data only) minus the least "
                  "cyclical fifth. Average spread over the next 3 months, percentage points, by the phase known then. "
                  f"Development {C['month'].min():%b %Y} to Dec 2005, evaluation 2006 on." if len(C) else "", "",
                  "| Phase | Months (dev / eval) | Spread next 3 months, dev | Spread next 3 months, eval |", "| --- | --- | --- | --- |"]
            for ph in ("recovery", "expansion", "slowdown", "contraction"):
                a_, b_ = dv[dv["phase"] == ph].dropna(subset=["s3"]), ev[ev["phase"] == ph].dropna(subset=["s3"])
                ga, gb = boot(a_, mean3), boot(b_, mean3)
                L.append(f"| {ph} | {len(a_)} / {len(b_)} | {fmt(ga)} | {fmt(gb)} |")
                summary["C"][ph] = {"dev": ga, "eval": gb, "n": [int(len(a_)), int(len(b_))]}
            for label_, col in (("Yield curve steepening", "steep"), ("Copper/gold above its 12-month average", "cg_up")):
                for val in (True, False):
                    a_ = dv[dv[col] == val].dropna(subset=["s3"])
                    b_ = ev[ev[col] == val].dropna(subset=["s3"])
                    L.append(f"| {label_}: {'yes' if val else 'no'} | {len(a_)} / {len(b_)} | {fmt(boot(a_, mean3))} | {fmt(boot(b_, mean3))} |")
            C = C.dropna(subset=["cyc1", "def1", "mkt1"]).reset_index(drop=True)
            on = C["phase"].isin(["recovery", "expansion"]).values
            rule = np.where(on, C["cyc1"] - C["turn_cyc"] * 0.002, C["def1"] - C["turn_def"] * 0.002)
            switch = np.r_[False, on[1:] != on[:-1]]
            C["rule"] = rule - switch * 0.002
            C["market"] = C["mkt1"]
            L += ["", "Rule: hold the cyclical industries in recovery and expansion, the defensive ones otherwise; against "
                  "simply holding the whole US market. Costs: 0.1% each way on industries that change, 0.2% per switch.", "",
                  "| Window | Growth a year (rule / market) | Worst fall (rule / market) | Switches |", "| --- | --- | --- | --- |"]
            for name, m in (("Development", C["month"] < split_c), ("Evaluation", C["month"] >= split_c)):
                part = C[m]
                if len(part) < 12:
                    continue
                res = []
                for col in ("rule", "market"):
                    w = (1 + part[col]).cumprod()
                    res.append((float(w.iloc[-1] ** (12 / len(part)) - 1), float((w / w.cummax() - 1).min())))
                L.append(f"| {name} | {res[0][0] * 100:+.1f}% / {res[1][0] * 100:+.1f}% | {res[0][1] * 100:.1f}% / {res[1][1] * 100:.1f}% | {int(switch[m.values].sum())} |")
                summary["C"][f"rule_{name}"] = res
            L.append("")
        # ---- D
        known = cf.shift(1)
        now_phase = phase.dropna().iloc[-1] if len(phase.dropna()) else "unknown"
        lv = float(cf.dropna().iloc[-1])
        plain = ("growth near its normal pace" if abs(lv) < 0.2 else "growth above its normal pace" if lv >= 0.2
                 else "growth below its normal pace" if lv > -0.7 else "recession risk (below -0.7)")
        L += ["## D. Today", "", f"CFNAIMA3 for {cf.dropna().index[-1]:%b %Y}: {lv:+.2f} ({plain}; 0 = normal growth, below -0.7 = "
              f"recession risk), 3-month change {cf.diff(3).dropna().iloc[-1]:+.2f}. The study's confirmed phase (with its dead band "
              f"and two-month rule, built from the month before): {now_phase}. Data to {lp.index[-1]:%b %Y}.", ""]
        (out / "today.json").write_text(json.dumps({"phase": now_phase, "cfnai": float(cf.dropna().iloc[-1]),
                                                    "most_cyclical": [{"asset": x, "group": meta[x]["group"], "sector": meta[x]["sector"],
                                                                       "industry": meta[x].get("sub", ""), "lead3": float(S.loc[x, "all3"])} for x in top.index]}, indent=1))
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
