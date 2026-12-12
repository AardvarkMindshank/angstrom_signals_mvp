"""
Smart trailing stop study (11 Dec 2026), Angus's design: no attempt to call the top or the bottom.
"A smart trailing stop on all positions. With a significant crash they all get sold. Then buy only at a lower price
after a rebound and don't wait too long."

Revised the same evening after two independent reviews (quant and senior multi-asset trader; see
docs/workstreams/research.md), before any result of this version was seen. Every rule below is fixed and not to be
tuned on the results.

What a member could actually hold (eToro-style, real assets, no leverage)
- Shares: SPY, QQQ, IWM (US), EWJ (Japan), EWU (UK), EWG (Germany), EWH (Hong Kong), EEM (emerging); bonds: TLT;
  property: VNQ; commodities: GLD, SLV, USO, CPER, DBA (funds, so roll costs are in the price); crypto: BTC, ETH;
  forex: EURUSD, GBPUSD, USDJPY, AUDJPY, tested both ways (long and short), since a crash depends on the side held.
- Breadth check: every share in today's S&P 500 (survivors only, so flattered).
- Daily open, high, low, close, dividend-adjusted. Cash earns the T-bill rate (crypto: nothing).
- Costs per trade, each way: crypto 1.0%; shares and funds 0.15%; forex 0.05%. Forex holding costs (overnight
  financing) are left out for holding and stops alike, and said so.
- Development before 2019, evaluation 2019 on (looked at once). One continuous run per asset.

The stop (George would place a resting stop order)
- Move size u: standard deviation of daily returns over the previous 60 days x sqrt(21) (crypto x sqrt(30)).
- Floor: the stop gap is never tighter than 2 x the median of u over the previous year (no selling on ordinary dips).
- Staged stop: half the position at gap1 = max(k x u, floor) below the highest close since the last buy, the rest at
  gap2 = 2 x gap1. Stops only move up. A stop fills at the stop price, or at the open if the price opens below it
  (gaps show); it is checked against the day's low.
- All-or-nothing stop (for comparison): the whole position at gap1.
- Plain stops (comparison): fixed 10% / 20% trailing stop, all or nothing.

Buying back cheaper (signals at the close, filled at the next open). Angus's rule exactly: only ever below the price
we sold at, once the crash has turned; "don't wait too long" = on the first confirmed turn, never chasing the price
back up. (11 Dec 2026: an earlier version also bought back when the price rose above the sale price; that was not
Angus's rule and is removed.)
- Staged: a third when the close is below the average sale price and has bounced m x u off the lowest close since
  selling (at least 5 trading days after the first sale); a third when, still below the sale price, fear has eased
  (own 20-day volatility below 60-day; for US assets also the VIX below its 63-day average); the last third when, still
  below the sale price, the close is back above its 50-day average (the trend has turned).
- All-or-nothing: everything at the bounce with fear easing, below the sale price. Plain: everything at a 5% bounce,
  below the sale price.
- False alarm (Angus: "If there's no crash it's a different situation. The stop was too close. You didn't lose your
  shirt, so you look for another attractive entry"): once the price closes back above the average sale price, the
  sale is a false alarm and the money looks for a fresh entry: everything back in on the first pullback of 1 x u from
  the highest close since then, while the close is above its 200-day average; and, so it never waits too long, at the
  latest 21 trading days after the false alarm began. Reported: false alarms per stop and how long the money waited.
- Stress-armed variant (in practice: once armed, a stop that had drifted above the price fills at the next open, so
  it acts like selling when the close goes below its 200-day average) (from the trader review): the staged stop rests only while the market is stressed: armed at a
  close below the 200-day average, or with 20-day volatility above 2 x its 252-day median; disarmed after 10 closes
  in a row above the 200-day average with the volatility test off. While disarmed no stop rests.
- A stop can fire again on the part bought back (a failed rebound is sold again).

Grid (revised after review, before any run of this version: k = 1.5 dropped as too tight): staged k = 2, 3, 4 with
m = 0.5, 1; staged and stress-armed k = 2, 3, 4 with m = 0.5; all-or-nothing k = 2, 3, 4 with m = 0.5; plain 10%, 20%.
A half position is in effect rebalanced daily for free (a small bias in the stops' favour). On a buy-back day the stop
is not checked on the part already held (a fall later that day can't sell it).
The 21-day cap only buys back if the close is above the sale price or above its 200-day average; otherwise the false
alarm is cancelled (a real fall began) and the staged buy-back applies, with bounces measured from that day.
Chosen in development by the median across assets of (growth a year / worst fall) minus Hold's (95% interval by
resampling assets); the evaluation reports it as it is.

Also reported: a portfolio (SPY 25%, TLT 25%, GLD 25%, BTC 25%, rebalanced daily) with each part under its own
stop, to show stop-outs arriving together; per event, crashes and bear markets separately (market_events.py), with
whether the crash low was a trap; and a plain walk-through of 2008 and 2020 on SPY: every sale and buy-back.

    python trailing_stop.py fetch <folder>          downloads (GitHub runner)
    python trailing_stop.py study <folder> <out>    writes <out>/report.md and <out>/summary.json
"""
from __future__ import annotations

from research_guard import cut as _holdout_cut   # 🔒 data from 30 Oct 2024 on is never read (Angus, 12 Dec 2026)
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import market_events as me

SPLIT = pd.Timestamp("2019-01-01")
ASSETS = {  # symbol: (name, class)
    "SPY": ("US shares (S&P 500 fund)", "shares"), "QQQ": ("Nasdaq 100 fund", "shares"), "IWM": ("US small caps", "shares"),
    "EWJ": ("Japan", "shares"), "EWU": ("UK", "shares"), "EWG": ("Germany", "shares"), "EWH": ("Hong Kong", "shares"),
    "EEM": ("Emerging markets", "shares"), "TLT": ("Long Treasuries", "bonds"), "VNQ": ("REITs", "property"),
    "GLD": ("Gold", "commodities"), "SLV": ("Silver", "commodities"), "USO": ("Oil", "commodities"),
    "CPER": ("Copper", "commodities"), "DBA": ("Farm commodities", "commodities"),
    "BTC-USD": ("Bitcoin", "crypto"), "ETH-USD": ("Ether", "crypto"),
    "EURUSD=X": ("EUR/USD", "forex"), "GBPUSD=X": ("GBP/USD", "forex"), "USDJPY=X": ("USD/JPY", "forex"),
    "AUDJPY=X": ("AUD/JPY", "forex"),
}
US = {"SPY", "QQQ", "IWM", "TLT", "VNQ"}
COST = {"crypto": 0.01, "forex": 0.0005}
DEFAULT_COST = 0.0015
RULES = {"Hold": None}
for k in (2, 3, 4):
    for m in (0.5, 1):
        RULES[f"Staged {k}x, bounce {m}x"] = ("staged", k, m)
for k in (2, 3, 4):
    RULES[f"Staged {k}x, stress-armed"] = ("stress", k, 0.5)
for k in (2, 3, 4):
    RULES[f"All-or-nothing {k}x + fear easing"] = ("all", k, 0.5)
RULES["Plain 10%"] = ("plain", 0.10, 0.05)
RULES["Plain 20%"] = ("plain", 0.20, 0.05)
SEED, BOOT = 21, 2000


# ------------------------------------------------------------------------------------------------ data

def _save_ohlc(frame: pd.DataFrame, path: Path) -> int:
    f = frame[["Open", "High", "Low", "Close"]].dropna()
    idx = pd.to_datetime(f.index)
    f.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    f = f[~f.index.duplicated(keep="last")]
    f.columns = ["open", "high", "low", "close"]
    f.to_csv(path, index_label="date")
    return len(f)


def fetch(folder: Path) -> None:
    import yfinance as yf
    import equity_universe as eu

    folder.mkdir(parents=True, exist_ok=True)
    for sym in list(ASSETS) + ["^VIX", "^IRX"]:
        try:
            n = _save_ohlc(yf.Ticker(sym).history(start="1990-01-01", interval="1d", auto_adjust=not sym.startswith("^")),
                           folder / f"{sym}.csv.gz")
            print(f"{sym}: {n} days")
        except Exception as exc:
            print(f"{sym}: failed ({str(exc)[:80]})")
    try:
        members = [eu.yahoo_ticker(x["ticker"]) for x in eu.constituents()]
    except Exception as exc:
        print(f"S&P 500 list failed: {exc}")
        members = []
    (folder / "sp500.json").write_text(json.dumps(members))
    for sym in members:
        try:
            _save_ohlc(yf.Ticker(sym).history(start="1990-01-01", interval="1d", auto_adjust=True), folder / f"{sym}.csv.gz")
        except Exception as exc:
            print(f"{sym}: failed ({str(exc)[:80]})")


def load(folder: Path, sym: str, invert: bool = False) -> pd.DataFrame | None:
    p = folder / f"{sym}.csv.gz"
    if not p.exists():
        return None
    d = _holdout_cut(pd.read_csv(p, parse_dates=["date"]).set_index("date").sort_index())
    d = d[(d[["open", "high", "low", "close"]] > 0).all(axis=1)]
    # bad ticks: one-day moves over 50% that fully reverse
    r = d["close"].pct_change()
    d = d[~((r.abs() > 0.5) & (r.shift(-1).abs() > 0.3))]
    d["high"] = d[["open", "high", "close"]].max(axis=1)
    d["low"] = d[["open", "low", "close"]].min(axis=1)
    if invert:                                     # short side of a currency pair
        d = pd.DataFrame({"open": 1 / d["open"], "high": 1 / d["low"], "low": 1 / d["high"], "close": 1 / d["close"]}, d.index)
    return d


# ------------------------------------------------------------------------------------------------ the stop

def simulate(d: pd.DataFrame, cash_r: np.ndarray, calm: np.ndarray, rule, cost: float, crypto: bool):
    """Exposure path and wealth. Returns wealth, exposure at each close, trades [(day, kind, fraction, price)]."""
    o, h, l, c = (d[k].values for k in ("open", "high", "low", "close"))
    n = len(c)
    r = pd.Series(c).pct_change().values
    u = (pd.Series(r).rolling(60, min_periods=60).std() * np.sqrt(30 if crypto else 21)).values
    ma50 = pd.Series(c).rolling(50, min_periods=50).mean().values
    ma200 = pd.Series(c).rolling(200, min_periods=200).mean().values
    v20 = pd.Series(r).rolling(20, min_periods=20).std()
    hot = (v20 > 2 * v20.rolling(252, min_periods=120).median()).values
    armed = np.ones(n, bool)
    if rule is not None and rule[0] == "stress":
        state, calm_run = False, 0
        for t in range(n):
            below = np.isfinite(ma200[t]) and c[t] < ma200[t]
            if below or hot[t]:
                state, calm_run = True, 0
            elif state:
                calm_run += 1
                if calm_run >= 10:
                    state = False
            armed[t] = state
    hi_after, fa_start, false_alarms = None, None, []
    floor = 2 * pd.Series(u).rolling(252, min_periods=120).median().values
    wealth, expo = np.ones(n), np.ones(n)
    e, val = 1.0, 1.0
    high, s1, s2 = c[0], -np.inf, -np.inf
    sale_val, sale_amt, low_since, first_sale = 0.0, 0.0, None, None
    tranche, pending = 0, None           # pending: target exposure to buy at the next open
    trades = []
    for t in range(n):
        if t > 0:
            # 1) buy order from yesterday's close fills at today's open
            if pending is not None and pending > e:
                gap_r = o[t] / c[t - 1] - 1
                val *= 1 + e * gap_r + (1 - e) * cash_r[t]          # overnight to the open on the old exposure
                val *= 1 - (pending - e) * cost
                trades.append((t, "buy", pending - e, o[t]))
                e_new = pending
                val *= 1 + e_new * (c[t] / o[t] - 1)                # open to close on the new exposure
                e = e_new
                pending = None
                if fa_start is not None:
                    false_alarms.append((fa_start, t))
                    fa_start = None
                high, s1, s2, hi_after = c[t], -np.inf, -np.inf, None      # stops rebuilt from the buy-back price
                if e >= 0.999:
                    sale_val, sale_amt, low_since, first_sale, tranche = 0.0, 0.0, None, None, 0
            else:
                pending = None
                # 2) stops resting during the day
                start_e = e
                fills = []
                if rule is not None and np.isfinite(s1) and armed[t - 1]:
                    if e > 0.5 + 1e-9 and rule[0] in ("staged", "stress") and l[t] <= s1:
                        fills.append((min(o[t], s1), e - 0.5))
                        e = 0.5
                    if rule[0] in ("staged", "stress") and e > 0 and l[t] <= s2:
                        fills.append((min(o[t], s2), e))
                        e = 0.0
                    if rule[0] in ("all", "plain") and e > 0 and l[t] <= s1:
                        fills.append((min(o[t], s1), e))
                        e = 0.0
                if fills:
                    # value: held part runs to the fill price, sold part to cash
                    v = val * (1 - start_e)
                    for price, frac in fills:
                        v += val * frac * price / c[t - 1] * (1 - cost)
                        sale_val += frac * price
                        sale_amt += frac
                        trades.append((t, "sell", frac, price))
                    v += val * e * c[t] / c[t - 1]
                    val = v + val * (1 - start_e) * cash_r[t]
                    low_since, hi_after, tranche, first_sale = c[t], None, 0, t   # a new sale starts a fresh watch and ladder
                    if fa_start is not None:
                        false_alarms.append((fa_start, -t))          # ended by another sale (negative = re-sold)
                        fa_start = None
                else:
                    val *= 1 + e * r[t] + (1 - e) * cash_r[t]
        wealth[t], expo[t] = val, e
        if rule is None or not np.isfinite(u[t]):
            continue
        kind, a, m = rule
        # 3) move the stops up (they protect whatever is held)
        if e > 0:
            high = max(high, c[t])
            g1 = a if kind == "plain" else max(a * u[t], floor[t] if np.isfinite(floor[t]) else 0)
            s1 = max(s1, high * (1 - g1))
            s2 = max(s2, high * (1 - 2 * g1))
        # 4) buy-back signals for the next open
        if e < 0.999 and sale_amt > 0:
            low_since = min(low_since, c[t])
            ref = sale_val / sale_amt
            up_trend = np.isfinite(ma200[t]) and c[t] > ma200[t]
            if c[t] > ref:                                   # false alarm: no crash followed; look for a fresh entry
                if fa_start is None:
                    fa_start, low_since = t, c[t]            # bounces are measured from here on, not the old low
                hi_after = c[t] if hi_after is None else max(hi_after, c[t])
            if hi_after is not None:
                dip = c[t] <= hi_after * (1 - u[t]) and up_trend
                timed = t - fa_start >= 21
                if dip or (timed and (c[t] > ref or up_trend)):
                    pending, hi_after = 1.0, None
                    continue
                if timed:                                    # it turned into a real fall: back to the staged buy-back
                    fa_start, hi_after, low_since = None, None, c[t]
            bounce = c[t] >= low_since * (1 + (m * u[t] if kind != "plain" else m))
            cheap = c[t] < ref and t - first_sale >= 5
            if kind in ("staged", "stress"):
                if tranche == 0 and cheap and bounce:
                    pending, tranche = min(1.0, e + 1 / 3), 1
                elif tranche == 1 and cheap and calm[t]:
                    pending, tranche = min(1.0, e + 1 / 3), 2
                elif tranche == 2 and cheap and c[t] > ma50[t]:
                    pending, tranche = 1.0, 3
            elif kind == "all" and cheap and bounce and calm[t]:
                pending = 1.0
            elif kind == "plain" and cheap and bounce:
                pending = 1.0
    if fa_start is not None:
        false_alarms.append((fa_start, None))
    return wealth, expo, trades, false_alarms


# ------------------------------------------------------------------------------------------------ scoring

def stats(w: np.ndarray, expo: np.ndarray, idx: pd.DatetimeIndex, ntrades: int) -> dict:
    w = pd.Series(w / w[0], idx)
    years = max((idx[-1] - idx[0]).days / 365.25, 1e-9)
    dd = w / w.cummax() - 1
    under = longest = 0
    for x in (dd < 0).values:
        under = under + 1 if x else 0
        longest = max(longest, under)
    yr = w.resample("D").last().ffill()
    worst12 = float((yr / yr.shift(365) - 1).min()) if len(yr) > 365 else float("nan")
    return {"growth": float(w.iloc[-1] ** (1 / years) - 1), "worst_fall": float(dd.min()), "worst_12m": worst12,
            "longest_under": int(longest), "invested": float(expo.mean()), "trades_yr": ntrades / years}


def calmar(s: dict) -> float:
    return s["growth"] / abs(s["worst_fall"]) if s["worst_fall"] < 0 else float("nan")


def event_scores(c: np.ndarray, expo: np.ndarray, events: list[dict]) -> list[dict]:
    lr = np.r_[0.0, np.diff(np.log(c))]
    held = np.r_[1.0, expo[:-1]]
    out = []
    for e in events:
        p, lo, b = e["peak"], e["low"], e["back"]
        end = b if b is not None else len(c) - 1
        down, up = lr[p + 1:lo + 1], lr[lo + 1:end + 1]
        dodged = float(-((1 - held[p + 1:lo + 1]) * down).sum() / -down.sum()) if down.sum() < 0 else float("nan")
        caught = float((held[lo + 1:end + 1] * up).sum() / up.sum()) if (b is not None and up.sum() > 0) else float("nan")
        sold = bool((expo[p:lo + 1] < 0.999).any())
        back_in = next((t for t in range(lo, end + 1) if expo[t] >= 0.999), None) if sold else None
        out.append({"dodged": dodged, "caught": caught, "sold": sold,
                    "days_after_low": (back_in - lo) if back_in is not None else None})
    return out


def run(d: pd.DataFrame, cls: str, tbill: pd.Series | None, vix: pd.Series | None, us: bool) -> dict:
    if d is None or len(d) < 600:
        return {}
    idx, c = d.index, d["close"].values
    crypto = cls == "crypto"
    tb = np.nan_to_num(tbill.reindex(idx).ffill().values / 100 / 252) if tbill is not None else np.zeros(len(c))
    cash = np.zeros(len(c)) if crypto else tb
    rr = d["close"].pct_change()
    calm = (rr.rolling(20).std() < rr.rolling(60).std()).values
    if us and vix is not None:
        v = vix.reindex(idx).ffill()
        calm = calm & (v < v.rolling(63, min_periods=40).mean()).fillna(False).values
    cost = COST.get(cls, DEFAULT_COST)
    start = 61
    d, cash, calm = d.iloc[start:], cash[start:], calm[start:]
    idx, c = d.index, d["close"].values
    close = pd.Series(c, idx)
    crashes, bears = me.crashes(close, crypto), me.bears(close, crypto)
    masks = {"dev": idx < SPLIT, "eval": idx >= SPLIT}
    out = {"crashes": [me.label(close, e) for e in crashes], "bears": [me.label(close, e) for e in bears], "rules": {}, "paths": {}}
    for name, rule in RULES.items():
        w, expo, trades, fals = simulate(d, cash, calm, rule, cost, crypto)
        res = {}
        for win, m in masks.items():
            if m.sum() < 400:
                continue
            tr = [x for x in trades if m[x[0]]]
            s = stats(w[m], expo[m], idx[m], len(tr))
            sells = [x for x in tr if x[1] == "sell"]
            buys = [x for x in tr if x[1] == "buy"]
            s["sells"], s["buys"] = len(sells), len(buys)
            res[win] = s
        sells_ = [x for x in trades if x[1] == "sell"]
        waits = [(e_ - s_) for s_, e_ in fals if e_ is not None and e_ > 0]
        fa = len(fals)
        res["false_alarms"] = {"sales": len(sells_), "false": fa, "median_wait_days": float(np.median(waits)) if waits else float("nan"),
                               "still_out": bool(expo[-1] < 0.999)}
        res["crash_scores"] = event_scores(c, expo, crashes)
        res["bear_scores"] = event_scores(c, expo, bears)
        res["_trades"] = [(str(idx[t].date()), k, round(f, 3), float(p)) for t, k, f, p in trades]
        out["rules"][name] = res
        out["paths"][name] = pd.Series(expo, idx)
        out.setdefault("wealth", {})[name] = pd.Series(w, idx)
    out["close"] = close
    return out


def pct(x, signed=False):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    return f"{x * 100:+.1f}%" if signed else f"{x * 100:.1f}%"


# ------------------------------------------------------------------------------------------------ study

def study(folder: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    tb, vx = load(folder, "^IRX"), load(folder, "^VIX")
    tbill = tb["close"] if tb is not None else None
    vix = vx["close"] if vx is not None else None
    L = ["# Smart trailing stop study", "",
         f"Development before {SPLIT.date()}; evaluation after (one look). Rules fixed before any result of this version was "
         "seen, after independent quant and trader reviews (see trailing_stop.py). Assets are what a member can hold: "
         "funds, crypto and currency pairs, with eToro-like costs (crypto 1% each way). Stops fill at the stop or at a worse "
         "opening price when the market gaps through. Prices are dividend-adjusted, so they are lower than the price on "
         "a chart for older dates. 1987 is not covered (the funds start in 1993). Forex overnight financing is left out "
         "(it would change carry pairs such as AUD/JPY), for holding and stops alike.", ""]
    spy = load(folder, "SPY")
    if spy is not None:
        L += ["## Must-pass checks (crash and bear-market detection, on SPY from 1993)", ""]
        L += [f"- {st}: {n}" for n, st in me.must_pass_sp500(spy["close"])]
        qqq = load(folder, "QQQ")
        if qqq is not None:
            qb = [me.label(qqq["close"], e) for e in me.bears(qqq["close"])]
            ok = any(pd.Timestamp(x["peak"]) <= pd.Timestamp("2008-06-01") <= pd.Timestamp(x["back"] or "2100-01-01") and x["peak"] >= "2007-01-01" for x in qb)
            L.append(f"- {'PASS' if ok else 'FAIL'}: 2007-09 is its own bear market on QQQ (not hidden inside 2000-02)")
        L.append(f"- Data to {spy.index[-1].date()}.")
        L.append("")
    res = {}
    for sym, (name, cls) in ASSETS.items():
        sides = [(name, False)] if cls != "forex" else [(f"{name} long", False), (f"{name} short", True)]
        for label_, inv in sides:
            r = run(load(folder, sym, invert=inv), cls, tbill, vix, sym in US)
            if r:
                r["class"], r["sym"] = cls, sym
                res[label_] = r
    names = [k for k in RULES if k != "Hold"]
    rng = np.random.default_rng(SEED)

    def score(win, k, subset=None):
        d = np.array([calmar(v["rules"][k][win]) - calmar(v["rules"]["Hold"][win]) for n_, v in res.items()
                      if win in v["rules"][k] and (subset is None or v["class"] in subset)])
        d = d[np.isfinite(d)]
        if len(d) < 3:
            return (float(np.median(d)) if len(d) else float("nan"), float("nan"), float("nan"), int((d > 0).sum()), len(d))
        bs = [np.median(rng.choice(d, len(d))) for _ in range(BOOT)]
        return float(np.median(d)), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)), int((d > 0).sum()), len(d)
    sc = {(w, k): score(w, k) for w in ("dev", "eval") for k in names}
    chosen = sorted(names, key=lambda k: -sc[("dev", k)][0])[0]
    f3 = lambda t: f"{t[0]:+.3f} [{t[1]:+.3f}, {t[2]:+.3f}]"
    L += ["## Which stop", "", "Score = growth a year divided by the worst fall (more growth per unit of pain), minus Hold's. "
          "Median across all assets, with a 95% interval; then how many assets it beat Hold on.", "",
          "| Stop | Score vs Hold, dev | Beat Hold, dev | Score vs Hold, eval | Beat Hold, eval |", "| --- | --- | --- | --- | --- |"]
    for k in sorted(names, key=lambda k: -sc[("dev", k)][0]):
        a, b = sc[("dev", k)], sc[("eval", k)]
        L.append(f"| {k}{' **(chosen)**' if k == chosen else ''} | {f3(a)} | {a[3]} of {a[4]} | {f3(b)} | {b[3]} of {b[4]} |")
    L += ["", "By asset class, chosen stop (score vs Hold, median; assets beating Hold):", "",
          "| Class | Dev | Eval |", "| --- | --- | --- |"]
    summary = {"chosen": chosen, "score": {f"{w}|{k}": v for (w, k), v in sc.items()}, "assets": {}, "classes": {}}
    for cls in ("shares", "bonds", "property", "commodities", "crypto", "forex"):
        a, b = score("dev", chosen, {cls}), score("eval", chosen, {cls})
        summary["classes"][cls] = {"dev": a, "eval": b}
        fm = lambda t: (f"{t[0]:+.3f} ({t[3]} of {t[4]})" + (" (too few assets for an interval)" if t[4] < 3 else "")) if t[4] else "-"
        L.append(f"| {cls} | {fm(a)} | {fm(b)} |")
    L += ["", f"## Each asset: Hold against the chosen stop ({chosen})", "",
          "| Asset | Window | Growth a year (hold / stop) | Worst fall (hold / stop) | Worst 12 months (hold / stop) | Average invested | Sales / buy-backs a window |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    for name, v in res.items():
        for win in ("dev", "eval"):
            if win not in v["rules"]["Hold"]:
                continue
            h, s = v["rules"]["Hold"][win], v["rules"][chosen][win]
            L.append(f"| {name} | {win} | {pct(h['growth'], True)} / {pct(s['growth'], True)} | {pct(h['worst_fall'])} / {pct(s['worst_fall'])} | "
                     f"{pct(h['worst_12m'], True)} / {pct(s['worst_12m'], True)} | {pct(s['invested'])} | {s['sells']} / {s['buys']} |")
        summary["assets"][name] = {k: {w: x for w, x in r.items() if w in ("dev", "eval")} for k, r in v["rules"].items()}
    # false alarms by stop width (all assets)
    L += ["", "## False alarms by stop", "", "| Stop | Sales | False alarms | Share |", "| --- | --- | --- | --- |"]
    for k in names:
        tot = sum(v["rules"][k]["false_alarms"]["sales"] for v in res.values())
        fal = sum(v["rules"][k]["false_alarms"]["false"] for v in res.values())
        L.append(f"| {k} | {tot} | {fal} | {fal / tot * 100:.0f}% |" if tot else f"| {k} | 0 | 0 | - |")
    # false alarms
    L += ["", f"## False alarms (chosen stop: {chosen})", "", "A false alarm: after a sale the price closed back above the average "
          "sale price (no crash followed). The money then buys back on the first pullback in an uptrend, or after 21 trading "
          "days at the latest. 'Waited' counts trading days from the false alarm to that buy (false alarms ended by another sale are counted but not in the wait).", "", "| Asset | Sales | False alarms | Median days the money waited | Still out today |", "| --- | --- | --- | --- | --- |"]
    for name, v in res.items():
        fa = v["rules"][chosen]["false_alarms"]
        if fa["sales"]:
            L.append(f"| {name} | {fa['sales']} | {fa['false']} | {fa['median_wait_days']:.0f} | {'yes' if fa['still_out'] else 'no'} |")
    # events
    for kind, key, lab in (("crashes", "crash_scores", "Crashes (fast falls)"), ("bears", "bear_scores", "Bear markets (slow falls)")):
        L += ["", f"## {lab}, chosen stop", "", "Dodged = share of the fall avoided; caught = share of the climb back "
              "to the old high that was held; back in = trading days after the low until fully invested again.", "",
              "| Asset | Peak | Low | Fall | Low was a trap | Dodged | Caught | Back in |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for name, v in res.items():
            for i, e in enumerate(v[kind]):
                x = v["rules"][chosen][key][i]
                back = x["days_after_low"] if x["days_after_low"] is not None else ("never sold" if not x["sold"] else "not yet")
                trap = ("yes" if e.get("went_lower") else "no") if kind == "crashes" else "-"
                L.append(f"| {name} | {e['peak']} | {e['low']} | {pct(e['fall'])} | {trap} | {pct(x['dodged'])} | {pct(x['caught'])} | {back} |")
    # walk-through
    if "US shares (S&P 500 fund)" in res:
        v = res["US shares (S&P 500 fund)"]
        L += ["", f"## Walk-through on SPY, chosen stop ({chosen})", ""]
        for title, a, b in (("2008", "2007-10-01", "2010-06-30"), ("2020", "2020-01-15", "2020-12-31"), ("2022", "2022-01-01", "2023-12-31")):
            tr = [x for x in v["rules"][chosen]["_trades"] if a <= x[0] <= b]
            cl = v["close"]
            seg = cl[a:b]
            if seg.empty:
                continue
            evs = [e for e in v["crashes"] + v["bears"] if a <= e["peak"] <= b]
            ev = max(evs, key=lambda e: -e["fall"]) if evs else None
            head = (f"peak {cl[ev['peak']]:.2f} on {ev['peak']}, low {cl[ev['low']]:.2f} on {ev['low']} ({ev['fall'] * 100:.0f}%)"
                    if ev else f"highest {seg.max():.2f}, lowest {seg.min():.2f}")
            L.append(f"**{title}** (SPY {head}; dividend-adjusted prices):")
            L += [f"- {x[0]}: {'sold' if x[1] == 'sell' else 'bought back'} {x[2] * 100:.0f}% of the position at {x[3]:.2f}" for x in tr] or ["- no trades"]
            L.append("")
    # portfolio
    parts = {"SPY": 0.25, "TLT": 0.25, "GLD": 0.25, "BTC-USD": 0.25}
    lookup = {v["sym"]: v for v in res.values() if v["class"] != "forex"}
    if all(p in lookup for p in parts):
        idx = lookup["SPY"]["close"].index
        for p in parts:
            idx = idx.intersection(lookup[p]["close"].index)
        L += ["## Portfolio: SPY, TLT, GLD, BTC, 25% each", "",
              f"From {idx[0].date()}. Each part under the chosen stop; daily rebalanced; idle cash earns the T-bill rate.", "",
              "| Window | Growth a year (hold / stop) | Worst fall (hold / stop) | Largest share in cash on one day | Days with half or more in cash |",
              "| --- | --- | --- | --- | --- |"]
        tbr = np.nan_to_num(tbill.reindex(idx).ffill().values / 100 / 252) if tbill is not None else np.zeros(len(idx))
        ph = np.zeros(len(idx))
        pr = np.zeros(len(idx))
        cash_share = np.zeros(len(idx))
        for p, wgt in parts.items():
            wh_ = lookup[p]["wealth"]["Hold"].reindex(idx).ffill()
            wr_ = lookup[p]["wealth"][chosen].reindex(idx).ffill()
            ph += wgt * wh_.pct_change().fillna(0).values
            pr += wgt * wr_.pct_change().fillna(0).values          # the stop's own path: costs, fills and cash included
            ex = lookup[p]["paths"][chosen].reindex(idx).ffill().fillna(1).values
            cash_share += wgt * (1 - ex)
        for win, m in (("dev", idx < SPLIT), ("eval", idx >= SPLIT)):
            if m.sum() < 250:
                continue
            wh, wr = np.cumprod(1 + ph[m]), np.cumprod(1 + pr[m])
            sh, sr = stats(wh, np.ones(m.sum()), idx[m], 0), stats(wr, 1 - cash_share[m], idx[m], 0)
            L.append(f"| {win} | {pct(sh['growth'], True)} / {pct(sr['growth'], True)} | {pct(sh['worst_fall'])} / {pct(sr['worst_fall'])} | "
                     f"{pct(cash_share[m].max())} | {int((cash_share[m] >= 0.5).sum())} |")
        L.append("")
    # shares
    members = json.loads((folder / "sp500.json").read_text()) if (folder / "sp500.json").exists() else []
    agg = {w: {k: [] for k in RULES} for w in ("dev", "eval")}
    for sym in members:
        r = run(load(folder, sym), "shares", tbill, vix, True)
        for win in agg:
            if r and win in r["rules"]["Hold"]:
                for k in RULES:
                    agg[win][k].append(r["rules"][k][win])
    L += [f"## Today's S&P 500 shares (breadth check; {len(members)} listed, survivors only, so flattered)", "",
          "| Window | Stop | Shares | Better score than holding | Smaller worst fall | Median growth a year (hold / stop) |",
          "| --- | --- | --- | --- | --- | --- |"]
    summary["shares"] = {}
    for win in agg:
        hold = agg[win]["Hold"]
        for k in names:
            rs = agg[win][k]
            if not rs:
                continue
            better = sum(calmar(a) > calmar(h) for a, h in zip(rs, hold))
            smaller = sum(a["worst_fall"] > h["worst_fall"] for a, h in zip(rs, hold))
            L.append(f"| {win} | {k}{' **(chosen)**' if k == chosen else ''} | {len(rs)} | {better} | {smaller} | "
                     f"{pct(np.median([h['growth'] for h in hold]), True)} / {pct(np.median([a['growth'] for a in rs]), True)} |")
            summary["shares"][f"{win}|{k}"] = {"n": len(rs), "better": better, "smaller_fall": smaller}
    (out / "report.md").write_text("\n".join(L))
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    print("\n".join(L[:12]))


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
