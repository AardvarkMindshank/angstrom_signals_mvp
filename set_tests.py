"""
The Set tests, step 2: trades, outcomes and the statistics for each claim card (set_claims.py), from the answers
(set_tests_answers.py) and the research prices. Plan: docs/research/set_tests_plan_2026-12-21.md.

    python set_tests.py run ANSWERS_DIR DATA_DIR OUT_DIR WINDOW [--cards first|later] [--control random|planted]

WINDOW is "dev" (development data, for the controls and the B trial) or "confirm" (looked at once, after the freeze).
Nothing on or after 30 Oct 2024 is read (research_guard.cut on every price file, and the answers end 29 Oct 2024).

Shared rules (set_claims): entry at the next candle's open after the Yes close, exit at the close of the horizon's last
candle; return in the trade's direction after the market cost on entry and exit (market_cost.daily_cost); event Sets
by episode (a fresh Yes after GAP No closes); state Sets by decision every N candles; crypto assets only in months they
were on the research list. Each card gives one "excess" per Set trade (its outcome minus its comparison) and the test
is the mean excess, with a moving block bootstrap over whole calendar weeks (blocks at least twice the horizon),
Student's t on (blocks - 1) degrees of freedom, standard error times kappa (kappa set by the random-Yes control).
"""

from __future__ import annotations

import gzip
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

import market_cost
import set_claims as SC

RUNS, SEED = 2000, 20261222
ATR_DAYS = 14


# ------------------------------------------------------------------------------------------------- loading


def load_answers(folder: str) -> dict:
    """{(market, chart): {asset: {"days"/"times": [...], key: letters}}} from the gzipped answer parts."""
    out: dict = defaultdict(dict)
    for p in sorted(Path(folder).rglob("*.json*")):
        raw = p.read_bytes()
        part = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        if not isinstance(part, dict) or "assets" not in part:
            continue
        out[(part["market"], part["chart"])].update(part["assets"])
    return out


def load_prices(market: str, data: Path) -> dict[str, pd.DataFrame]:
    from research_guard import cut
    folder = data / ("prices_equity" if market == "shares" else "research_1d")
    out = {}
    for p in sorted(folder.glob("*.csv.gz")):
        d = pd.read_csv(p)
        tcol = "time" if "time" in d.columns else "date"
        idx = pd.DatetimeIndex(pd.to_datetime(d[tcol]))
        d.index = idx.tz_localize("UTC") if idx.tz is None else idx
        cols = [c for c in ("open", "high", "low", "close", "volume") if c in d.columns]
        out[p.name.split(".csv")[0]] = cut(d[cols].astype(float))
    return out


def list_months(data: Path) -> dict[str, set]:
    cl = json.loads((data / "coin_list.json").read_text())
    out: dict = defaultdict(set)
    for m in cl["months"]:
        for c in m["coins"]:
            out[c["coin"]].add(m["month"])
    return out


# ------------------------------------------------------------------------------------------------- trades


def _series(rec: dict, key: str) -> pd.Series | None:
    if key not in rec:
        return None
    idx = pd.DatetimeIndex(pd.to_datetime(rec.get("days") or rec.get("times"))).tz_localize("UTC")
    return pd.Series(list(rec[key]), index=idx[: len(rec[key])])


def episodes(ans: pd.Series) -> list[pd.Timestamp]:
    """Fresh Yes closes: a Yes after at least GAP No (or unknown) closes."""
    out, quiet = [], SC.GAP
    for t, a in ans.items():
        if a == "y":
            if quiet >= SC.GAP:
                out.append(t)
            quiet = 0
        else:
            quiet += 1
    return out


EPOCH = pd.Timestamp("2013-01-01", tz="UTC")


def decisions(ans: pd.Series, every_days: int, step: pd.Timedelta = pd.Timedelta(days=1)) -> list[tuple[pd.Timestamp, str]]:
    """One decision on a shared calendar grid (every `every_days` steps from 1 Jan 2013), so every asset decides on
    the same dates and a Yes can be compared with the No decisions of that date: the asset's first candle on or after
    each grid date (within a few days), Yes or No (unknown skipped)."""
    if ans.empty:
        return []
    period = step * every_days
    first = EPOCH + period * math.ceil((ans.index[0] - EPOCH) / period)
    grid = pd.date_range(first, ans.index[-1], freq=period)
    pos = ans.index.searchsorted(grid)
    out = []
    for g, i in zip(grid, pos):
        if i < len(ans) and ans.index[i] - g <= pd.Timedelta(days=4) and ans.iloc[i] in ("y", "n"):
            out.append((g, ans.iloc[i], ans.index[i]))
    return [(t, a) for _, a, t in out]


class Asset:
    """One asset's prices with what a trade needs: next open, close after h candles, ATR %, market cost."""

    def __init__(self, name: str, market: str, f: pd.DataFrame):
        self.name, self.market, self.f = name, market, f
        self.pos = {t: i for i, t in enumerate(f.index)}
        tr = pd.concat([f["high"] - f["low"], (f["high"] - f["close"].shift()).abs(),
                        (f["low"] - f["close"].shift()).abs()], axis=1).max(axis=1)
        self.atr_pct = (tr.rolling(ATR_DAYS).mean() / f["close"]).to_numpy()
        f2 = f.assign(volume=f.get("volume", pd.Series(0, index=f.index)))
        self.cost = market_cost.daily_cost(f2, name, market).reindex(f.index).fillna(
            market_cost.floor_for(name, market)).to_numpy()
        self.open, self.close = f["open"].to_numpy(), f["close"].to_numpy()

    def trade(self, t: pd.Timestamp, h: int, sign: int) -> tuple[float, float] | None:
        """(return after market cost, ATR % at the signal close) for a Yes close at t held h candles, or None."""
        i = self.pos.get(t)
        if i is None or i + h >= len(self.close):
            return None
        entry, exit_ = self.open[i + 1], self.close[i + h]
        if not (entry > 0 and exit_ > 0):
            return None
        r = sign * (exit_ / entry - 1) - self.cost[i + 1] - self.cost[i + h]
        a = self.atr_pct[i]
        return float(r), float(a) if a == a and a > 0 else float("nan")


# ------------------------------------------------------------------------------------------------- statistics


def week_blocks(dates: np.ndarray, horizon_days: int) -> tuple[np.ndarray, int]:
    """Week number of each row (from the first row's week) and the block length in weeks."""
    w = pd.DatetimeIndex(dates).tz_localize(None).to_period("W-SUN")
    first = w.min()
    weeks = np.array([(x - first).n for x in w])
    return weeks, max(2, math.ceil(2 * max(horizon_days, 7) / 7))


def boot_mean(vals: np.ndarray, weights: np.ndarray, weeks: np.ndarray, L: int, runs: int = RUNS,
              seed: int = SEED) -> np.ndarray:
    """Moving block bootstrap of a weighted mean over whole calendar weeks."""
    rng = np.random.default_rng(seed)
    nweeks = int(weeks.max()) + 1
    num = np.bincount(weeks, weights=vals * weights, minlength=nweeks)
    den = np.bincount(weeks, weights=weights, minlength=nweeks)
    starts = max(1, nweeks - L + 1)
    k = math.ceil(nweeks / L)
    cn, cd = np.concatenate([[0], np.cumsum(num)]), np.concatenate([[0], np.cumsum(den)])
    out = np.empty(runs)
    for r in range(runs):
        s = rng.integers(0, starts, k)
        e = np.minimum(s + L, nweeks)
        d = (cd[e] - cd[s]).sum()
        out[r] = (cn[e] - cn[s]).sum() / d if d > 0 else np.nan
    return out


def test(vals, weights, dates, horizon_days: int, kappa: float) -> dict:
    """One-sided test of a positive weighted mean (vals already signed so that the claim is "above zero")."""
    from scipy.stats import t as tdist
    vals, weights = np.asarray(vals, float), np.asarray(weights, float)
    ok = np.isfinite(vals) & np.isfinite(weights) & (weights > 0)
    vals, weights, dates = vals[ok], weights[ok], np.asarray(dates)[ok]
    if len(vals) < 10:
        return {"n": int(len(vals)), "estimate": None}
    weeks, L = week_blocks(dates, horizon_days)
    blocks = math.ceil((int(weeks.max()) + 1) / L)
    est = float((vals * weights).sum() / weights.sum())
    draws = boot_mean(vals, weights, weeks, L)
    se = float(np.nanstd(draws, ddof=1)) * kappa
    df = max(1, blocks - 1)
    return {"n": int(len(vals)), "estimate": est, "se": se, "blocks": blocks, "block_weeks": L, "kappa": kappa,
            "p": float(tdist.sf(est / se, df)) if se > 0 else None,
            "low95": est - float(tdist.ppf(0.95, df)) * se}


# ------------------------------------------------------------------------------------------------- the cards


def _hdays(card) -> int:
    h = card["horizon"] or 21
    return h if card["market"] == "crypto" else math.ceil(h * 7 / 5)


def _eligible(market, months, asset, t) -> bool:
    return market != "crypto" or t.strftime("%Y-%m") in months.get(asset, ())


def run_card(card: dict, answers: dict, assets: dict, months: dict, window: tuple, kappa: float,
             control: str | None = None, seed: int = SEED, confirm: bool = False) -> dict:
    """The trades and the test for one card on one window."""
    m, d, chart = card["market"], card["direction"], card["chart"]
    s = card["set"]
    sign = 1 if d == "long" else -1
    h = card["horizon"]
    lo, hi = pd.Timestamp(window[0], tz="UTC"), pd.Timestamp(window[1], tz="UTC")
    A = answers.get((m, chart), {})
    rows = []                                        # (date, asset, outcome, atr, side) side: "set" | "cmp"
    rng = np.random.default_rng(seed)

    def key(setk, dd=d):
        return f"{setk}|{dd}|{chart}"

    for name, rec in A.items():
        if name == "MARKET" or name not in assets:
            continue
        a = assets[name]
        yes = _series(rec, key(s))
        if yes is None:
            continue
        if control == "random":                       # the random-Yes control: same Yes rate, random days
            rate = (yes == "y").mean()
            yes = pd.Series(np.where(rng.random(len(yes)) < rate, "y", "n"), index=yes.index)
        inwin = (yes.index >= lo) & (yes.index <= hi)
        if card["set"] in ("pv:B1", "pv:B2", "pv:B5", "pv:B6") and chart == "1D":
            every = round(card["decision_every"] * 7 / 5) if m == "shares" else card["decision_every"]
            if s == "pv:B2":                                     # Trend added to Long-term trend
                lt = _series(rec, key("pv:B1"))
                if lt is None:
                    continue
                both = pd.Series(np.where((lt == "y") & (yes == "y"), "y", np.where(lt == "y", "n", "-")), index=yes.index)
                dec = [(t, x) for t, x in decisions(both[inwin], every) if x in ("y", "n")]
            else:
                dec = decisions(yes[inwin], every)
            for t, x in dec:
                if not _eligible(m, months, name, t):
                    continue
                tr = a.trade(t, h, sign)
                if tr:
                    rows.append((t, name, tr[0], tr[1], "set" if x == "y" else "cmp"))
        elif chart == "4h" and s == "pv:B2":
            dec = decisions(yes[inwin], card["decision_every"], pd.Timedelta(hours=4))
            for t, x in dec:
                tr = a.trade(t, h, sign)
                if tr:
                    rows.append((t, name, tr[0], tr[1], "set" if x == "y" else "cmp"))
        else:                                                   # event Sets
            eps = [t for t in episodes(yes) if lo <= t <= hi and _eligible(m, months, name, t)]
            for t in eps:
                tr = a.trade(t, h, sign)
                if tr:
                    rows.append((t, name, tr[0], tr[1], "set"))
            # comparison pools (matched): every eligible day of the same asset with the card's condition
            if s == "pv:C1":
                f = a.f["close"]
                side = (f > f.rolling(200).mean())
                pool = [t for t in yes.index[inwin] if _eligible(m, months, name, t)]
                for t in pool[:: max(1, len(pool) // 400)]:      # every eligible day, thinned evenly for speed
                    tr = a.trade(t, h, sign)
                    if tr:
                        rows.append((t, name, tr[0], tr[1], "cmp:" + ("up" if bool(side.get(t, False)) else "down")))
            elif s == "pv:C2":
                lt = _series(rec, key("pv:B1", "long"))
                lts = _series(rec, key("pv:B1", "short"))
                if lt is not None and lts is not None:
                    lab = pd.Series(np.where(lt == "y", "up", np.where(lts == "y", "down", "other")), index=lt.index)
                    pool = [t for t in yes.index[inwin] if _eligible(m, months, name, t)]
                    for t in pool[:: max(1, len(pool) // 400)]:
                        tr = a.trade(t, h, sign)
                        if tr:
                            rows.append((t, name, tr[0], tr[1], "cmp:" + lab.get(t, "other")))
            elif s in ("pv:C3", "pv:E3"):
                c2 = _series(rec, key("pv:C2"))
                other = _series(rec, key("pv:C3")) if s == "pv:C3" else _series(rec, key("pv:E3", "long"))
                if c2 is not None and other is not None:
                    for t in [t for t in episodes(c2) if lo <= t <= hi and _eligible(m, months, name, t)]:
                        if other.get(t) == "y":
                            continue                                  # in the Set: already counted
                        tr = a.trade(t, h, sign)
                        if tr:
                            rows.append((t, name, tr[0], tr[1], "cmp"))
                if s == "pv:E3":                                      # E3's tested trades are C2 episodes on calm days
                    rows = [r for r in rows if not (r[1] == name and r[4] == "set")]
                    if c2 is not None and other is not None:
                        for t in [t for t in episodes(c2) if lo <= t <= hi and _eligible(m, months, name, t)]:
                            if other.get(t) == "y":
                                tr = a.trade(t, h, sign)
                                if tr:
                                    rows.append((t, name, tr[0], tr[1], "set"))
    return summarise(card, rows, kappa, confirm)


def summarise(card: dict, rows: list, kappa: float, confirm: bool = False) -> dict:
    """Excess per Set trade against its comparison, the test, and B / B-low."""
    if not rows:
        return {"id": card["id"], "status": "no trades"}
    df = pd.DataFrame(rows, columns=["t", "asset", "r", "atr", "side"])
    atr_based = card["measure"] in ("ret_atr", "excess_pool_atr")
    df["x"] = df["r"] / df["atr"] if atr_based else df["r"]
    setr = df[df.side == "set"].copy()
    cmp_ = df[df.side != "set"]
    if setr.empty or cmp_.empty:
        return {"id": card["id"], "status": "no comparison", "n_set": int(len(setr)), "n_cmp": int(len(cmp_))}
    s = card["set"]
    if s in ("pv:B1", "pv:B2", "pv:B5", "pv:B6"):                 # Yes vs No decisions on the same date
        mean_no = cmp_.groupby("t")["x"].mean()
        setr["base"] = setr["t"].map(mean_no)
    elif s in ("pv:C1", "pv:C2"):                               # same asset, same condition, same year
        cmp_ = cmp_.assign(year=cmp_.t.dt.year)
        base = cmp_.groupby(["asset", "year", "side"])["x"].mean()
        if s == "pv:C1":
            def cond(r):
                return "cmp:" + ("up" if card["direction"] == "long" else "down")
        else:
            def cond(r):
                return "cmp:" + ("up" if card["direction"] == "long" else "down")
        setr["base"] = [base.get((r.asset, r.t.year, cond(r)), np.nan) for r in setr.itertuples()]
    else:                                                        # C3, E3: pooled comparison, same year
        base = cmp_.assign(year=cmp_.t.dt.year).groupby("year")["x"].mean()
        setr["base"] = setr.t.dt.year.map(base)
    setr = setr.dropna(subset=["base", "x"])
    setr["excess"] = setr["x"] - setr["base"]
    hd = _hdays(card)
    edge = test(setr["excess"], np.ones(len(setr)), setr["t"].to_numpy(), hd, kappa)
    # B: the Set's own mean return per trade after market cost, in % (daily-move claims as the 1/sigma-weighted mean)
    w = (1.0 / setr["atr"]).to_numpy() if atr_based else np.ones(len(setr))
    b = test(setr["r"].to_numpy(), w, setr["t"].to_numpy(), hd, kappa)
    cb = test(cmp_["r"].to_numpy(), (1.0 / cmp_["atr"]).to_numpy() if atr_based else np.ones(len(cmp_)),
              cmp_["t"].to_numpy(), hd, kappa)
    # the shared rules: enough episodes, enough blocks, and (confirmation window) the sign in each sub-period
    need = SC.MIN_EPISODES_CONFIRM if confirm else SC.MIN_EPISODES
    short = []
    if len(setr) < need:
        short.append(f"{len(setr)} trades, fewer than {need}")
    if (edge.get("blocks") or 0) < SC.BLOCK_RULE["min_blocks"]:
        short.append(f"{edge.get('blocks') or 0} blocks, fewer than {SC.BLOCK_RULE['min_blocks']}")
    subs = []
    if confirm:
        periods = SC.SUBPERIODS_HOURLY if card["chart"] != "1D" else SC.SUBPERIODS
        for a, b in periods:
            part = setr[(setr.t >= pd.Timestamp(a, tz="UTC")) & (setr.t <= pd.Timestamp(b, tz="UTC") + pd.Timedelta(days=1))]
            subs.append({"from": a, "to": b, "n": int(len(part)),
                         "mean_excess": float(part["excess"].mean()) if len(part) else None})
    return {"id": card["id"], "status": "not enough data" if short else "ok", "why": "; ".join(short),
            "subperiods": subs, "n_set": int(len(setr)), "n_cmp": int(len(cmp_)),
            "edge": edge, "B": b.get("estimate"), "B_low": b.get("low95"), "B_comparison": cb.get("estimate"),
            "trades": setr[["t", "asset", "r"]].assign(t=setr.t.dt.strftime("%Y-%m-%d %H:%M")).values.tolist()}


def kappa_runs(cards, answers, prices, months, win, runs: int, out_dir: str) -> int:
    """SC.KAPPA_RULE: random-Yes runs (same Yes rate, random days) on development data. Per market, the smallest kappa
    from 1.0 (step 0.1) at which at most 5% of the random runs' cards would pass at the first batch's alpha."""
    from scipy.stats import t as tdist
    got: dict = defaultdict(list)                     # market -> [(estimate, se, df)]
    for r in range(runs):
        for c in cards:
            if c["set"] in ("pv:M1", "pv:C4", "pv:E1") or c["chart"] != "1D":
                continue
            res = run_card(c, answers, prices[c["market"]], months, win, 1.0, "random", seed=SEED + 1 + r)
            e = res.get("edge") or {}
            if res.get("status") == "ok" and e.get("se"):
                got[c["market"]].append((e["estimate"], e["se"], max(1, e["blocks"] - 1)))
        print(f"random run {r + 1}/{runs}", flush=True)
    rule, out = SC.KAPPA_RULE, {}
    for market, rows in got.items():
        k = rule["start"]
        while True:
            passes = sum(tdist.sf(est / (se * k), df) < SC.ALPHA_FIRST for est, se, df in rows)
            rate = passes / len(rows)
            if rate <= rule["max_false_pass"] or k > 5:
                break
            k = round(k + rule["step"], 2)
        out[market] = {"kappa": k, "false_pass_rate": rate, "cards_run": len(rows)}
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    Path(out_dir, "kappa.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out))
    return 0


def main(argv) -> int:
    answers_dir, data_dir, out_dir, window = argv[:4]
    cards = SC.LATER if "--cards" in argv and argv[argv.index("--cards") + 1] == "later" else SC.FIRST
    control = argv[argv.index("--control") + 1] if "--control" in argv else None
    kappa = float(argv[argv.index("--kappa") + 1]) if "--kappa" in argv else 1.0
    win = SC.DEV_DAILY if window == "dev" else SC.CONFIRM_DAILY
    data = Path(data_dir)
    answers = load_answers(answers_dir)
    months = list_months(data)
    prices = {m: {k: Asset(k, m, f) for k, f in load_prices(m, data).items() if len(f) > 60}
              for m in ("crypto", "shares")}
    if control == "random" and "--runs" in argv:          # the kappa rule: many random-Yes runs on development data
        return kappa_runs(cards, answers, prices, months, win, int(argv[argv.index("--runs") + 1]), out_dir)
    out = []
    for c in cards:
        if c["set"] in ("pv:M1", "pv:C4", "pv:E1"):
            out.append({"id": c["id"], "status": "separate path"})
            continue
        if c["chart"] == "4h":
            continue
        w = (SC.DEV_HOURLY if window == "dev" else SC.CONFIRM_HOURLY) if c["chart"] != "1D" else win
        r = run_card(c, answers, prices[c["market"]], months, w, kappa, control, confirm=window != "dev")
        r.pop("trades", None) if control else None
        out.append(r)
        e = r.get("edge") or {}
        print(c["id"], r.get("status"), r.get("n_set"), e.get("estimate"), e.get("p"))
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    Path(out_dir, f"results_{window}_{control or 'cards'}.json").write_text(json.dumps(out, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[2:] if sys.argv[1] == "run" else sys.argv[1:]))
