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


PLANT_ATR, PLANT_RET = 0.5, 0.01      # the planted edge: half a daily move (ret_atr cards) or 1% (return cards)


def _plant(tr, card, control, answer) -> float:
    """The planted-edge control: a known edge added to random Yes trades, so the tests' power can be measured."""
    if control != "planted" or answer != "y":
        return tr[0]
    if card["measure"] in ("ret_atr", "excess_pool_atr"):
        return tr[0] + PLANT_ATR * tr[1] if tr[1] == tr[1] else tr[0]
    return tr[0] + PLANT_RET


def _condition(s: str, a, rec: dict, key):
    """C1: the asset's side of its 200-day average; C2: its Long-term trend reading (up / down / other, Unknown in
    "other", as the card says). None for the other Sets."""
    if s == "pv:C1":
        f = a.f["close"]
        side = (f > f.rolling(200).mean()).map({True: "above", False: "below"})
        return lambda t: side.get(t, "below")
    if s == "pv:C2":
        lt, lts = _series(rec, key("pv:B1", "long")), _series(rec, key("pv:B1", "short"))
        if lt is None or lts is None:
            return lambda t: "other"
        lab = pd.Series(np.where(lt == "y", "up", np.where(lts == "y", "down", "other")), index=lt.index)
        return lambda t: lab.get(t, "other")
    return None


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
        if control in ("random", "planted"):          # the controls: same Yes rate, random days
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
                    rows.append((t, name, _plant(tr, card, control, x), tr[1], "set" if x == "y" else "cmp"))
        elif chart == "4h" and s == "pv:B2":
            dec = decisions(yes[inwin], card["decision_every"], pd.Timedelta(hours=4))
            for t, x in dec:
                tr = a.trade(t, h, sign)
                if tr:
                    rows.append((t, name, tr[0], tr[1], "set" if x == "y" else "cmp"))
        else:                                                   # event Sets
            eps = [t for t in episodes(yes) if lo <= t <= hi and _eligible(m, months, name, t)]
            cond = _condition(s, a, rec, key)              # C1/C2: the matched comparison's condition on a day
            for t in eps:
                tr = a.trade(t, h, sign)
                if tr:
                    rows.append((t, name, _plant(tr, card, control, "y"), tr[1], "set" + (f"|{cond(t)}" if cond else "")))
            # comparison pools (matched): every eligible day of the same asset with the card's condition
            if cond:                                       # every eligible day of the asset (no random draw)
                for t in yes.index[inwin]:
                    if _eligible(m, months, name, t):
                        tr = a.trade(t, h, sign)
                        if tr:
                            rows.append((t, name, tr[0], tr[1], f"cmp|{cond(t)}"))
            elif s in ("pv:C3", "pv:E3"):
                c2 = _series(rec, key("pv:C2"))
                other = _series(rec, key("pv:C3")) if s == "pv:C3" else _series(rec, key("pv:E3", "long"))
                if c2 is not None and other is not None:
                    for t in [t for t in episodes(c2) if lo <= t <= hi and _eligible(m, months, name, t)]:
                        if other.get(t) != "n":
                            continue                    # in the Set (Yes) or unreadable (Unknown): not a comparison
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
    df["cond"] = df["side"].str.partition("|")[2]
    df["side"] = df["side"].str.partition("|")[0]
    setr = df[df.side == "set"].copy()
    cmp_ = df[df.side != "set"]
    if setr.empty or cmp_.empty:
        return {"id": card["id"], "status": "no comparison", "n_set": int(len(setr)), "n_cmp": int(len(cmp_))}
    s = card["set"]
    if s == "pv:B6":                     # each return over the pool's average that window, in the asset's daily moves
        pool = df.groupby("t")["r"].mean()
        df["x"] = (df["r"] - df["t"].map(pool)) / df["atr"]
        setr, cmp_ = df[df.side == "set"].copy(), df[df.side != "set"]
    if s in ("pv:B1", "pv:B2", "pv:B5", "pv:B6"):                 # Yes vs No decisions on the same date
        mean_no = cmp_.groupby("t")["x"].mean()
        setr["base"] = setr["t"].map(mean_no)
    elif s in ("pv:C1", "pv:C2"):                               # same asset, same condition, same year
        base = cmp_.assign(year=cmp_.t.dt.year).groupby(["asset", "year", "cond"])["x"].mean()
        setr["base"] = [base.get((r.asset, r.t.year, r.cond), np.nan) for r in setr.itertuples()]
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


# ------------------------------------------------------------------------------------------------- 4-hour prices


def load_h4(data: Path, daily: dict) -> dict:
    """Crypto 4-hour candles (from the hourly research prices) as Assets; the market cost of a 4-hour trade is its
    day's cost (the daily asset's)."""
    from research_guard import cut
    out = {}
    for p in sorted((data / "research_1h").glob("*.csv.gz")):
        name = p.name.split(".csv")[0]
        d = pd.read_csv(p)
        d.index = pd.DatetimeIndex(pd.to_datetime(d["time"])).tz_localize("UTC")
        d = cut(d[["open", "high", "low", "close", "volume"]].astype(float))
        h4 = d.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last",
                                   "volume": "sum"}).dropna()
        if len(h4) < 200:
            continue
        h4.index = h4.index + pd.Timedelta(hours=4)          # keyed by the candle's close, as the answers are
        a = Asset.__new__(Asset)
        a.name, a.market, a.f = name, "crypto", h4
        a.pos = {t: i for i, t in enumerate(h4.index)}
        tr = pd.concat([h4["high"] - h4["low"], (h4["high"] - h4["close"].shift()).abs(),
                        (h4["low"] - h4["close"].shift()).abs()], axis=1).max(axis=1)
        a.atr_pct = (tr.rolling(ATR_DAYS).mean() / h4["close"]).to_numpy()
        day = daily.get(name)
        dc = pd.Series(day.cost, index=day.f.index.normalize()) if day is not None else None
        floor = market_cost.floor_for(name, "crypto")
        a.cost = (dc.reindex(h4.index.normalize()).fillna(floor).to_numpy() if dc is not None
                  else np.full(len(h4), floor))
        a.open, a.close = h4["open"].to_numpy(), h4["close"].to_numpy()
        out[name] = a
    return out


def run_b2_h4(card: dict, answers: dict, h4: dict, window: tuple, kappa: float, confirm: bool) -> dict:
    """B2 on 4-hour candles: decisions every 10 candles where B1 (daily, as known at that time) is Yes, Yes when Trend
    (4-hour) agrees; comparison: every entry of the same coin at the same UTC hour in the same month."""
    sign = 1 if card["direction"] == "long" else -1
    lo, hi = pd.Timestamp(window[0], tz="UTC"), pd.Timestamp(window[1], tz="UTC")
    A4, A1 = answers.get(("crypto", "4h"), {}), answers.get(("crypto", "1D"), {})
    rows = []
    for name, rec in A4.items():
        if name not in h4:
            continue
        a = h4[name]
        tr4 = _series(rec, f"pv:B2|{card['direction']}|4h")
        lt = _series(A1.get(name, {}), f"pv:B1|{card['direction']}|1D")
        if tr4 is None or lt is None:
            continue
        lt.index = lt.index + pd.Timedelta(days=1)        # a daily answer is known at its candle's close
        ltk = lt.reindex(tr4.index, method="ffill")
        both = pd.Series(np.where((ltk == "y") & (tr4 == "y"), "y", np.where(ltk == "y", "n", "-")), index=tr4.index)
        both = both[(both.index >= lo) & (both.index <= hi)]
        for t, x in decisions(both, card["decision_every"], pd.Timedelta(hours=4)):
            if x == "y":
                got = a.trade(t, card["horizon"], sign)
                if got:
                    rows.append((t, name, got[0], got[1], f"set|{t.hour}|{t:%Y-%m}"))
        for t in a.f.index[(a.f.index >= lo) & (a.f.index <= hi)]:
            got = a.trade(t, card["horizon"], sign)
            if got:
                rows.append((t, name, got[0], got[1], f"cmp|{t.hour}|{t:%Y-%m}"))
    if not rows:
        return {"id": card["id"], "status": "no trades"}
    df = pd.DataFrame(rows, columns=["t", "asset", "r", "atr", "side"])
    df["cond"] = df.side.str.partition("|")[2]
    df["side"] = df.side.str.partition("|")[0]
    df["x"] = df["r"] / df["atr"]
    setr, cmp_ = df[df.side == "set"].copy(), df[df.side == "cmp"]
    base = cmp_.groupby(["asset", "cond"])["x"].mean()
    setr["excess"] = [r.x - base.get((r.asset, r.cond), np.nan) for r in setr.itertuples()]
    setr = setr.dropna(subset=["excess"])
    hd = math.ceil(card["horizon"] * 4 / 24)
    edge = test(setr["excess"], np.ones(len(setr)), setr["t"].to_numpy(), hd, kappa)
    b = test(setr["r"].to_numpy(), (1 / setr["atr"]).to_numpy(), setr["t"].to_numpy(), hd, kappa)
    return _verdict(card, setr, edge, b, confirm, n_cmp=len(cmp_))


def _verdict(card, setr, edge, b, confirm, n_cmp=None, extra=None) -> dict:
    need = SC.MIN_EPISODES_CONFIRM if confirm else SC.MIN_EPISODES
    short = []
    if len(setr) < need:
        short.append(f"{len(setr)} trades, fewer than {need}")
    if (edge.get("blocks") or 0) < SC.BLOCK_RULE["min_blocks"]:
        short.append(f"{edge.get('blocks') or 0} blocks, fewer than {SC.BLOCK_RULE['min_blocks']}")
    subs = []
    if confirm and "excess" in setr:
        periods = SC.SUBPERIODS_HOURLY if card["chart"] != "1D" else SC.SUBPERIODS
        for a, z in periods:
            part = setr[(setr.t >= pd.Timestamp(a, tz="UTC")) & (setr.t < pd.Timestamp(z, tz="UTC") + pd.Timedelta(days=1))]
            subs.append({"from": a, "to": z, "n": int(len(part)),
                         "mean_excess": float(part["excess"].mean()) if len(part) else None})
    return {"id": card["id"], "status": "not enough data" if short else "ok", "why": "; ".join(short),
            "subperiods": subs, "n_set": int(len(setr)), "n_cmp": n_cmp, "edge": edge,
            "B": b.get("estimate") if b else None, "B_low": b.get("low95") if b else None, **(extra or {})}


# ------------------------------------------------------------------------------------------------- C4 (4-hour entry)


def run_c4(card: dict, answers: dict, daily: dict, h4: dict, months: dict, window: tuple, kappa: float,
           confirm: bool) -> dict:
    """Parents: fresh C1 or C2 daily episodes (crypto). The Set enters at the first 4-hour close within 12 candles
    after the parent's Yes close where C4 reads Yes (or at the first 4-hour close at or after the daily entry if it
    already reads Yes then); the comparison enters the same parent at the next daily open. Both exit at the daily
    entry time + 7 days; a parent whose trigger never fires counts as zero. Paired per parent."""
    sign = 1 if card["direction"] == "long" else -1
    lo, hi = pd.Timestamp(window[0], tz="UTC"), pd.Timestamp(window[1], tz="UTC")
    A1, A4 = answers.get(("crypto", "1D"), {}), answers.get(("crypto", "4h"), {})
    rows = []
    for name, rec in A1.items():
        if name not in h4 or name not in daily or name not in A4:
            continue
        c4 = _series(A4[name], f"pv:C4|{card['direction']}|4h")
        if c4 is None:
            continue
        a4, a1 = h4[name], daily[name]
        parents = set()
        for s in ("pv:C1", "pv:C2"):
            y = _series(rec, f"{s}|{card['direction']}|1D")
            if y is not None:
                parents |= {t for t in episodes(y) if lo <= t <= hi and _eligible("crypto", months, name, t)}
        for t in sorted(parents):
            entry_time = t + pd.Timedelta(days=1)                         # the next daily open
            exit_time = entry_time + pd.Timedelta(days=7)
            i1 = a1.pos.get(t)
            j = a4.pos.get(exit_time)
            if i1 is None or i1 + 1 >= len(a1.open) or j is None:
                continue
            exit_px = a4.close[j]
            cmp_r = sign * (exit_px / a1.open[i1 + 1] - 1) - a1.cost[i1 + 1] - a4.cost[j]
            window4 = c4[(c4.index >= entry_time) & (c4.index <= t + pd.Timedelta(days=1, hours=4 * 12))]
            hit = window4[window4 == "y"]
            if len(hit):
                k = a4.pos.get(hit.index[0])
                set_r = (sign * (exit_px / a4.close[k] - 1) - a4.cost[k] - a4.cost[j]) if k is not None and k < j else 0.0
            else:
                set_r = 0.0                                              # no trade: zero, as the card says
            rows.append((t, name, set_r, cmp_r, a1.atr_pct[i1]))
    if not rows:
        return {"id": card["id"], "status": "no trades"}
    df = pd.DataFrame(rows, columns=["t", "asset", "r", "cmp", "atr"])
    df["excess"] = df["r"] - df["cmp"]
    edge = test(df["excess"], np.ones(len(df)), df["t"].to_numpy(), 7, kappa)
    b = test(df["r"].to_numpy(), np.ones(len(df)), df["t"].to_numpy(), 7, kappa)
    return _verdict(card, df, edge, b, confirm, n_cmp=len(df),
                    extra={"triggered": float((df["r"] != 0).mean())})


# ------------------------------------------------------------------------------------------------- E1 (earnings)


def run_e1(card: dict, answers: dict, assets: dict, window: tuple, kappa: float, confirm: bool) -> dict:
    """Population: fresh C1 and C2 share episodes in the card's direction. Set: those where Earnings risk did not
    read due at entry (E1 Yes); comparison: those where it did (E1 No; Unknown left out). Measure: the worst 5% of
    returns (5th percentile), Set minus comparison: above zero means the filter cuts the bad tail."""
    sign = 1 if card["direction"] == "long" else -1
    lo, hi = pd.Timestamp(window[0], tz="UTC"), pd.Timestamp(window[1], tz="UTC")
    rows = []
    for name, rec in answers.get(("shares", "1D"), {}).items():
        if name not in assets:
            continue
        e1 = _series(rec, "pv:E1|long|1D")
        if e1 is None:
            continue
        eps = set()
        for s in ("pv:C1", "pv:C2"):
            y = _series(rec, f"{s}|{card['direction']}|1D")
            if y is not None:
                eps |= {t for t in episodes(y) if lo <= t <= hi}
        for t in sorted(eps):
            side = e1.get(t)
            if side not in ("y", "n"):
                continue
            got = assets[name].trade(t, card["horizon"], sign)
            if got:
                rows.append((t, name, got[0], "set" if side == "y" else "cmp"))
    if not rows:
        return {"id": card["id"], "status": "no trades"}
    df = pd.DataFrame(rows, columns=["t", "asset", "r", "side"])
    weeks, L = week_blocks(df["t"].to_numpy(), _hdays(card))
    q = lambda d: float(np.quantile(d, 0.05)) if len(d) >= 20 else np.nan
    st, cm = df[df.side == "set"], df[df.side == "cmp"]
    est = q(st["r"]) - q(cm["r"])
    rng = np.random.default_rng(SEED)
    nweeks = int(weeks.max()) + 1
    k = math.ceil(nweeks / L)
    by_week = defaultdict(list)
    for i, w in enumerate(weeks):
        by_week[w].append(i)
    draws = []
    for _ in range(RUNS):
        idx = [i for s0 in rng.integers(0, max(1, nweeks - L + 1), k) for w in range(s0, min(s0 + L, nweeks))
               for i in by_week.get(w, ())]
        d = df.iloc[idx]
        draws.append(q(d[d.side == "set"]["r"]) - q(d[d.side == "cmp"]["r"]))
    from scipy.stats import t as tdist
    se = float(np.nanstd(draws, ddof=1)) * kappa
    blocks = math.ceil(nweeks / L)
    df_ = max(1, blocks - 1)
    edge = {"n": int(len(st)), "n_due": int(len(cm)), "estimate": est, "se": se, "blocks": blocks, "block_weeks": L,
            "kappa": kappa, "p": float(tdist.sf(est / se, df_)) if se > 0 and est == est else None,
            "low95": est - float(tdist.ppf(0.95, df_)) * se if est == est else None,
            "tail5_set": q(st["r"]), "tail5_due": q(cm["r"])}
    st = st.assign(excess=st["r"] - cm["r"].mean())
    return _verdict(card, st, edge, None, confirm, n_cmp=len(cm))


# ------------------------------------------------------------------------------------------------- M1 (market timing)


def _pool_month_paths(assets: dict, months: dict | None, market: str, lo, hi):
    """Equal-weight pool, rebalanced at each month's first open: {month start: daily pool value path (Series, from
    1 at the open)} with the per-side market cost of switching."""
    closes = pd.DataFrame({k: a.f["close"] for k, a in assets.items()})
    opens = pd.DataFrame({k: a.f["open"] for k, a in assets.items()})
    cost = pd.DataFrame({k: pd.Series(a.cost, index=a.f.index) for k, a in assets.items()})
    idx = closes.index[(closes.index >= lo) & (closes.index <= hi)]
    starts = pd.Series(idx, index=idx).groupby(idx.to_period("M")).first()
    out = {}
    for per, first in starts.items():
        members = [k for k in closes.columns if pd.notna(opens.at[first, k]) and
                   (months is None or per.strftime("%Y-%m") in months.get(k, ()))]
        if not members:
            continue
        nxt = starts[starts > first]
        end = nxt.iloc[0] if len(nxt) else idx[-1]
        days = closes.index[(closes.index >= first) & (closes.index < end)]
        path = (closes.loc[days, members].ffill() / opens.loc[first, members]).mean(axis=1)
        out[first] = (path, float(cost.loc[first, members].mean()))
    return out


def run_m1(card: dict, answers: dict, assets: dict, months: dict, window: tuple, kappa: float, confirm: bool) -> dict:
    """Long: hold the pool only while M1 read Yes at the month end before, cash otherwise, against holding the pool;
    passes when the worst fall is smaller and the yearly return lags by no more than the budget (p = the larger of
    the two). Short: short the pool while the short reading was Yes; passes when the mean monthly return > 0."""
    from scipy.stats import t as tdist
    m, d = card["market"], card["direction"]
    lo, hi = pd.Timestamp(window[0], tz="UTC"), pd.Timestamp(window[1], tz="UTC")
    rec = answers.get((m, "1D"), {}).get("MARKET")
    sig = _series(rec or {}, f"pv:M1|{d}|1D")
    if sig is None:
        return {"id": card["id"], "status": "no answers"}
    paths = _pool_month_paths(assets, months if m == "crypto" else None, m, lo, hi)
    strat, hold, monthly, flips, prev = [], [], [], 0, None
    for first, (path, c) in paths.items():
        before = sig[sig.index < first]
        on = bool(len(before)) and before.iloc[-1] == "y"
        flips += int(prev is not None and on != prev)
        r = path.pct_change().fillna(path.iloc[0] - 1)
        hold.append(r)
        if d == "long":
            sr = r if on else r * 0
            if on != prev and prev is not None:
                sr = sr.copy()
                sr.iloc[0] -= c
            strat.append(sr)
        else:
            mret = (-(path.iloc[-1] - 1) - 2 * c) if on else 0.0
            monthly.append((first, mret, on))
        prev = on
    if d == "short":
        mm = pd.DataFrame(monthly, columns=["t", "r", "on"])
        mm = mm[mm.on.astype(bool)]
        if len(mm) < SC.MIN_SPELLS:
            return {"id": card["id"], "status": "not enough data", "why": f"{len(mm)} short months"}
        edge = test(mm["r"], np.ones(len(mm)), mm["t"].to_numpy(), 7 * SC.BLOCK_RULE["m1_weeks"] // 2, kappa)
        ok = (edge.get("blocks") or 0) >= SC.BLOCK_RULE["min_blocks"]
        return {"id": card["id"], "status": "ok" if ok else "not enough data",
                "why": "" if ok else f"{edge.get('blocks') or 0} blocks, fewer than {SC.BLOCK_RULE['min_blocks']}",
                "edge": edge, "months_short": int(len(mm)), "switches": flips}
    S, H = pd.concat(strat), pd.concat(hold)
    def dd(x):
        v = (1 + x).cumprod()
        return float((1 - v / v.cummax()).max())
    def cagr(x):
        years = max((x.index[-1] - x.index[0]).days / 365.25, 1e-9)
        return float((1 + x).prod() ** (1 / years) - 1)
    budget = card["lag_budget_points"][m] / 100
    est_dd, est_lag = dd(H) - dd(S), cagr(H) - cagr(S)
    weeks = ((S.index - S.index[0]).days // 7).to_numpy()
    L = SC.BLOCK_RULE["m1_weeks"]
    nweeks = int(weeks.max()) + 1
    k = math.ceil(nweeks / L)
    rng = np.random.default_rng(SEED)
    pos = defaultdict(list)
    for i, w in enumerate(weeks):
        pos[w].append(i)
    d_dd, d_lag = [], []
    for _ in range(RUNS // 4):
        ix = [i for s0 in rng.integers(0, max(1, nweeks - L + 1), k) for w in range(s0, min(s0 + L, nweeks)) for i in pos[w]]
        s_, h_ = S.iloc[ix].reset_index(drop=True), H.iloc[ix].reset_index(drop=True)
        s_.index = h_.index = S.index[: len(ix)] if len(ix) <= len(S) else pd.date_range(S.index[0], periods=len(ix))
        d_dd.append(dd(h_) - dd(s_))
        d_lag.append(cagr(h_) - cagr(s_))
    p_dd = float(np.mean(np.array(d_dd) <= 0))           # smaller worst fall: the drawdown saving above zero
    p_lag = float(np.mean(np.array(d_lag) > budget))     # lag within the budget
    blocks = k
    out = {"id": card["id"], "status": "ok" if blocks >= SC.BLOCK_RULE["min_blocks"] and flips >= SC.MIN_SPELLS else
           "not enough data", "why": "" if flips >= SC.MIN_SPELLS else f"{flips} switches, fewer than {SC.MIN_SPELLS}",
           "edge": {"estimate_dd_saving": est_dd, "estimate_lag": est_lag, "p_dd": p_dd, "p_lag": p_lag,
                    "p": max(p_dd, p_lag), "blocks": blocks, "block_weeks": L, "kappa": kappa},
           "worst_fall_pool": dd(H), "worst_fall_set": dd(S), "yearly_pool": cagr(H), "yearly_set": cagr(S),
           "switches": flips}
    return out


def control_runs(control, cards, answers, prices, months, win, runs, out_dir, shard, kappa) -> int:
    """Raw results of `runs` control runs (seeds from shard * runs), saved for control_merge."""
    got = []
    for r in range(runs):
        seed = SEED + 1 + shard * runs + r
        for c in cards:
            if c["set"] in ("pv:M1", "pv:C4", "pv:E1") or c["chart"] != "1D":
                continue
            res = run_card(c, answers, prices[c["market"]], months, win, 1.0, control, seed=seed)
            e = res.get("edge") or {}
            if res.get("status") == "ok" and e.get("se"):
                got.append({"card": c["id"], "market": c["market"], "seed": seed, "estimate": e["estimate"],
                            "se": e["se"], "df": max(1, e["blocks"] - 1)})
        print(f"{control} run {r + 1}/{runs}", flush=True)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    Path(out_dir, f"{control}_{shard}.json").write_text(json.dumps(got))
    return 0


def control_merge(folder: str) -> int:
    """kappa.json from the random runs (SC.KAPPA_RULE) and power.json from the planted runs at that kappa."""
    from scipy.stats import t as tdist
    rows = {k: [x for p in Path(folder).glob(f"{k}_*.json") for x in json.loads(p.read_text())]
            for k in ("random", "planted")}
    got: dict = defaultdict(list)
    for x in rows["random"]:
        got[x["market"]].append((x["estimate"], x["se"], x["df"]))
    rule, out = SC.KAPPA_RULE, {}
    for market, runs in got.items():
        k = rule["start"]
        while True:
            passes = sum(tdist.sf(est / (se * k), df) < SC.ALPHA_FIRST for est, se, df in runs)
            rate = passes / len(runs)
            if rate <= rule["max_false_pass"] or k > 5:
                break
            k = round(k + rule["step"], 2)
        out[market] = {"kappa": k, "false_pass_rate": rate, "cards_run": len(runs)}
    Path(folder, "kappa.json").write_text(json.dumps(out, indent=1))
    power: dict = defaultdict(lambda: [0, 0])
    for x in rows["planted"]:
        k = out.get(x["market"], {}).get("kappa", 1.0)
        power[x["card"]][0] += tdist.sf(x["estimate"] / (x["se"] * k), x["df"]) < SC.ALPHA_FIRST
        power[x["card"]][1] += 1
    Path(folder, "power.json").write_text(json.dumps({c: {"detected": int(a), "runs": b, "power": a / b}
                                                      for c, (a, b) in sorted(power.items())}, indent=1))
    print(json.dumps(out))
    return 0


def _code_hash() -> str:
    import hashlib
    root = Path(__file__).resolve().parent
    h = hashlib.sha256()
    for name in ("set_tests.py", "set_claims.py", "market_cost.py", "set_tests_answers.py"):
        h.update((root / name).read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def main(argv) -> int:
    answers_dir, data_dir, out_dir, window = argv[:4]
    cards = SC.LATER if "--cards" in argv and argv[argv.index("--cards") + 1] == "later" else SC.FIRST
    control = argv[argv.index("--control") + 1] if "--control" in argv else None
    kappa = float(argv[argv.index("--kappa") + 1]) if "--kappa" in argv else 1.0
    win = SC.DEV_DAILY if window == "dev" else SC.CONFIRM_DAILY
    if window != "dev":                    # the confirmation window is read once, only with the frozen cards and code
        frozen = Path(__file__).resolve().parent / "docs" / "research" / "set_tests_frozen.json"
        want = json.loads(frozen.read_text()) if frozen.exists() else {}
        now = {"cards": SC.freeze(cards)["sha256"], "code": _code_hash()}
        if not want or any(want.get(k) != v for k, v in now.items()) or control:
            print(f"Refused: the confirmation window needs the frozen cards and code ({frozen.name}); now {now}")
            return 2
    data = Path(data_dir)
    answers = load_answers(answers_dir)
    months = list_months(data)
    prices = {m: {k: Asset(k, m, f) for k, f in load_prices(m, data).items() if len(f) > 60}
              for m in ("crypto", "shares")}
    if control in ("random", "planted") and "--runs" in argv:   # the controls: many runs on development data
        shard = argv[argv.index("--shard") + 1] if "--shard" in argv else "0"
        return control_runs(control, cards, answers, prices, months, win, int(argv[argv.index("--runs") + 1]),
                            out_dir, int(shard), kappa)
    out, h4 = [], None
    for c in cards:
        w = (SC.DEV_HOURLY if window == "dev" else SC.CONFIRM_HOURLY) if c["chart"] != "1D" else win
        confirm = window != "dev"
        if c["chart"] == "4h" and h4 is None:
            h4 = load_h4(data, prices["crypto"])
        if control and c["set"] in ("pv:M1", "pv:C4", "pv:E1"):
            continue                                   # the random-Yes control is for the trade-by-trade cards
        if c["set"] == "pv:M1":
            r = run_m1(c, answers, prices[c["market"]], months, w, kappa, confirm)
        elif c["set"] == "pv:E1":
            r = run_e1(c, answers, prices["shares"], w, kappa, confirm)
        elif c["set"] == "pv:C4":
            r = run_c4(c, answers, prices["crypto"], h4, months, w, kappa, confirm)
        elif c["chart"] == "4h":
            r = run_b2_h4(c, answers, h4, w, kappa, confirm)
        else:
            r = run_card(c, answers, prices[c["market"]], months, w, kappa, control, confirm=confirm)
        r.pop("trades", None) if control else None
        out.append(r)
        e = r.get("edge") or {}
        print(c["id"], r.get("status"), r.get("n_set"), e.get("estimate"), e.get("p"))
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    Path(out_dir, f"results_{window}_{control or 'cards'}.json").write_text(json.dumps(out, default=str))
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "merge-controls":
        sys.exit(control_merge(sys.argv[2]))
    sys.exit(main(sys.argv[2:] if sys.argv[1] == "run" else sys.argv[1:]))
