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
DATA_END = pd.Timestamp("2024-10-29", tz="UTC")          # the last day before the hold-out


def _exit_cost(frame: pd.DataFrame, name: str, market: str, entry_cost: np.ndarray) -> np.ndarray:
    """One side's cost for an exit at a day's close: the same frozen half-spread, scaled by that day's own range
    (known at the close), not the day before's as for an entry at the open (trader review, 22 Dec 2026)."""
    try:
        rng = np.log(frame["high"].astype(float) / frame["low"].astype(float))
        med = market_cost.previous_month(rng, "median")
        scale = (rng / med).clip(lower=1.0, upper=market_cost.SCALE_CAP).fillna(1.0)
        base = market_cost.half_spread(frame, name, market)
        return (base * scale).reindex(frame.index).fillna(market_cost.floor_for(name, market)).to_numpy()
    except Exception:
        return entry_cost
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
        chart = part["chart"] + ("-shifts" if part.get("kind") == "shifts" else "")
        if part.get("kind") == "shifts":                   # shifts the signal itself can't take (named in the run)
            out[(part["market"], "refused_shifts")].update({x: True for x in part.get("refused_shifts", [])})
        for asset, rec in part["assets"].items():          # parts of the same asset add keys (a later run wins)
            out[(part["market"], chart)].setdefault(asset, {}).update(rec)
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
        if m["month"] > DATA_END.strftime("%Y-%m"):
            continue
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
        elif a == "n":                       # only No closes count towards the gap (an Unknown day is no answer)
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
        self.exit_cost = _exit_cost(f2, name, market, self.cost)
        self.dead = len(f) > 0 and f.index[-1] < DATA_END - pd.Timedelta(days=7)

    def trade(self, t: pd.Timestamp, h: int, sign: int, end: pd.Timestamp | None = None):
        """(return after market cost, ATR % at the signal close, exit time) for a Yes close at t held h candles, or
        None. The exit must fall inside the window (`end`): a development trade never reads later prices (trader
        review, 22 Dec 2026). A coin whose history ends inside the holding period (delisted, dead) exits at its last
        close, as the plan says; only the data's own end (29 Oct 2024) drops a trade."""
        i = self.pos.get(t)
        if i is None or i + 1 >= len(self.close):
            return None
        j = i + h
        if j >= len(self.close):
            if not self.dead:
                return None
            j = len(self.close) - 1
        if end is not None and self.f.index[j] > end:
            return None
        entry, exit_ = self.open[i + 1], self.close[j]
        if not (entry > 0 and exit_ > 0):
            return None
        a = self.atr_pct[i]
        if self.market == "shares" and a == a and a < SC.ATR_FLOOR:
            return None                                  # stale prices (set_claims.ATR_FLOOR)
        r = sign * (exit_ / entry - 1) - self.cost[i + 1] - self.exit_cost[j]
        return float(r), float(a) if a == a and a > 0 else float("nan"), self.f.index[j]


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
    # blocks that hold trades (quant review: empty weeks must not count towards the blocks or the degrees of freedom)
    blocks = len(np.unique(weeks // L))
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
        avg = f.rolling(200).mean()
        side = pd.Series(np.where(avg.isna(), None, np.where(f > avg, "above", "below")), index=f.index)
        return lambda t: side.get(t)           # None before 200 days (trader review): left out of both sides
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


SHORTABLE: dict = {}         # coin -> first month with a Binance perpetual (crypto_shortable.json), set by main


def _eligible(market, months, asset, t, direction: str = "long") -> bool:
    """Crypto: the coin was on the research list that month; a short also needs its perpetual to exist by then
    (set_claims.SHORTABLE_RULE). Shares: always."""
    if market != "crypto":
        return True
    month = t.strftime("%Y-%m")
    if month not in months.get(asset, ()):
        return False
    if direction == "short":
        first = SHORTABLE.get(asset)
        return first is not None and month >= first
    return True


def _roll(rec: dict, k: int) -> dict:
    """The random-Yes control (quant review, 22 Dec 2026): every answer of the asset moved k candles along in time
    (circularly), the same k for every asset in the market, so spells, their timing across assets and the episode
    count are kept while their link to later prices is broken."""
    out = dict(rec)
    for key_, v in rec.items():
        if key_ not in ("days", "times") and isinstance(v, str) and len(v):
            kk = k % len(v)
            out[key_] = v[-kk:] + v[:-kk] if kk else v
    return out


def state_spells(readings: dict, L_weeks: int) -> dict:
    """set_claims.SPELLS_ON: Yes and No spells summed over the assets, and the bootstrap blocks that hold a decision
    date with at least 3 Yes and 3 No assets (the claim compares Yes with No on the same date)."""
    out = {"y": 0, "n": 0, "mixed_blocks": 0}
    if not readings:
        return out
    for w in readings.values():
        for x in ("y", "n"):
            flag = (w == x).to_numpy()
            if len(flag):
                out[x] += int(flag[0]) + int(((~flag[:-1]) & flag[1:]).sum())
    df = pd.DataFrame(readings)
    mixed = df.index[((df == "y").sum(axis=1) >= 3) & ((df == "n").sum(axis=1) >= 3)]
    if len(mixed):
        weeks, _ = week_blocks(mixed.to_numpy(), 7)
        out["mixed_blocks"] = int(len(np.unique(weeks // L_weeks)))
    return out


def control_shift(market: str, seed: int) -> int:
    """The control's shift for a market and run: at least a year, at most four (calendar days for crypto, trading days
    for shares)."""
    days = int(np.random.default_rng([seed, 1 if market == "crypto" else 2]).integers(365, 4 * 365))
    return days if market == "crypto" else round(days * 5 / 7)


def run_card(card: dict, answers: dict, assets: dict, months: dict, window: tuple, kappa: float,
             control: str | None = None, seed: int = SEED, confirm: bool = False) -> dict:
    """The trades and the test for one daily card on one window."""
    m, d, chart = card["market"], card["direction"], card["chart"]
    s = card["set"]
    sign = 1 if d == "long" else -1
    h = card["horizon"]
    lo, hi = pd.Timestamp(window[0], tz="UTC"), pd.Timestamp(window[1], tz="UTC")
    A = answers.get((m, chart), {})
    rows = []                         # (signal close, asset, outcome, ATR %, side[|condition], exit time)
    rng = np.random.default_rng(seed)
    overlaps, readings = 0, {}
    shift = control_shift(m, seed) if control else 0
    filt = s in ("pv:E3",)                        # filters are stored once, on the long side

    def key(setk, dd=d):
        return f"{setk}|{dd}|{chart}"

    for name, rec in A.items():
        if name == "MARKET" or name not in assets:
            continue
        a = assets[name]
        real = rec                                 # conditions for matching come from the real readings
        lab = key(s, "long" if filt else d)
        if shift and s in ("pv:C3", "pv:E3"):      # their control moves only the label; the C2 episodes stay real
            if lab in rec:
                rec = {**rec, lab: _roll({lab: rec[lab]}, shift)[lab]}
        elif shift:
            rec = _roll(rec, shift)
        yes = _series(rec, lab)
        if yes is None:
            continue
        inwin = (yes.index >= lo) & (yes.index <= hi)
        if s in ("pv:B1", "pv:B2", "pv:B5", "pv:B6"):
            every = round(card["decision_every"] * 7 / 5)     # trading days -> calendar days, both markets
            if s == "pv:B2":                                   # Trend added to Long-term trend; Unknown left out
                lt = _series(rec, key("pv:B1"))
                if lt is None:
                    continue
                state = pd.Series(np.where((lt == "y") & (yes == "y"), "y",
                                           np.where((lt == "y") & (yes == "n"), "n", "-")), index=yes.index)
            else:
                state = yes
            w = state[inwin]
            readings[name] = w
            for t, x in decisions(w, every):
                if not _eligible(m, months, name, t, d):
                    continue
                tr = a.trade(t, h, sign, hi)
                if tr:
                    rows.append((t, name, _plant(tr, card, control, x), tr[1], "set" if x == "y" else "cmp", tr[2]))
        elif s in ("pv:C3", "pv:E3"):
            # population: fresh C2 episodes in the card's direction; Set = C3 (squeeze before) / E3 (not Expanded)
            # reads Yes, comparison = No, Unknown left out. The control shuffles the labels among the population.
            c2 = _series(rec, key("pv:C2"))
            if c2 is None:
                continue
            pop, busy = [], None
            for t in episodes(c2):
                if not (lo <= t <= hi and _eligible(m, months, name, t, d)) or yes.get(t) not in ("y", "n"):
                    continue
                if busy is not None and t < busy:
                    overlaps += 1
                    continue
                tr = a.trade(t, h, sign, hi)
                if tr:
                    busy = tr[2]
                    pop.append((t, tr, yes.get(t)))
            for (t, tr, x) in pop:
                rows.append((t, name, _plant(tr, card, control, x), tr[1], "set" if x == "y" else "cmp", tr[2]))
        else:                                                   # C1, C2: event Sets with a matched comparison
            eps = [t for t in episodes(yes) if lo <= t <= hi and _eligible(m, months, name, t, d)]
            cond = _condition(s, a, real, key)
            busy = None                        # one position at a time per asset and direction (trader review)
            for t in eps:
                if busy is not None and t < busy:
                    overlaps += 1
                    continue
                if cond(t) is None:
                    continue
                tr = a.trade(t, h, sign, hi)
                if tr:
                    busy = tr[2]
                    rows.append((t, name, _plant(tr, card, control, "y"), tr[1], f"set|{cond(t)}", tr[2]))
            for t in yes.index[inwin]:                 # every eligible day of the asset (no random draw)
                if _eligible(m, months, name, t, d) and cond(t) is not None:
                    tr = a.trade(t, h, sign, hi)
                    if tr:
                        rows.append((t, name, tr[0], tr[1], f"cmp|{cond(t)}", tr[2]))
    spells = state_spells(readings, week_blocks(np.array([lo.to_datetime64()]), _hdays(card))[1]) if s.startswith("pv:B") else None
    out = summarise(card, rows, kappa, confirm, spells)
    out["skipped_overlapping"] = overlaps
    return out


def summarise(card: dict, rows: list, kappa: float, confirm: bool = False, spells: dict | None = None) -> dict:
    """Excess per Set trade against its comparison, the test, and B / B-low."""
    if not rows:
        return {"id": card["id"], "status": "no trades"}
    df = pd.DataFrame(rows, columns=["t", "asset", "r", "atr", "side", "exit"])
    atr_based = card["measure"] in ("ret_atr", "excess_pool_atr")
    df["x"] = df["r"] / df["atr"] if atr_based else df["r"]
    df["cond"] = df["side"].str.partition("|")[2]
    df["side"] = df["side"].str.partition("|")[0]
    setr = df[df.side == "set"].copy()
    cmp_ = df[df.side != "set"]
    if setr.empty or cmp_.empty:
        return {"id": card["id"], "status": "not enough data", "why": "no comparison trades",
                "n_set": int(len(setr)), "n_cmp": int(len(cmp_))}
    s = card["set"]
    if s == "pv:B6":                     # each return over the pool's average that window, in the asset's daily moves
        pool = df.groupby("t")["r"].mean()
        df["x"] = (df["r"] - df["t"].map(pool)) / df["atr"]
        setr, cmp_ = df[df.side == "set"].copy(), df[df.side != "set"]
    if s in ("pv:B1", "pv:B2"):
        # the same asset's own No decisions, each return first taken over that date's average of every decision
        # (23 Dec 2026, quant review: a pooled same-date comparison let Yes lean on shares that stay strong for years,
        # which random labels showed as +0.12 daily moves; this compares timing within each asset, as the card says)
        # the date's average over the No decisions only: an average that includes the Yes trades would take part of
        # a real edge away (the planted-edge control showed it: 22% coverage on B2 shares)
        day = df[df.side != "set"].groupby("t")["x"].mean()
        df["res"] = df["x"] - df["t"].map(day)
        own_no = df[df.side != "set"].groupby("asset")["res"].mean()
        setr = df[df.side == "set"].copy()
        setr["base"] = setr["asset"].map(own_no) + setr["t"].map(day)
    elif s in ("pv:B5", "pv:B6"):                               # Yes vs No assets on the same date
        mean_no = cmp_.groupby("t")["x"].mean()
        setr["base"] = setr["t"].map(mean_no)
    elif s in ("pv:C1", "pv:C2"):                               # same asset, same condition, same year
        # the same date and condition across every eligible asset: known at the signal (quant review, 22 Dec 2026)
        base = cmp_.groupby(["t", "cond"])["x"].mean()
        setr["base"] = [base.get((r.t, r.cond), np.nan) for r in setr.itertuples()]
    else:                    # C3, E3: the No episodes of the same asset and year only (23 Dec 2026: the pooled
        cy = cmp_.assign(year=cmp_.t.dt.year)              # fallback let random labels gain +0.3 daily moves)
        own = cy.groupby(["asset", "year"])["x"].mean()
        setr["base"] = [own.get((r.asset, r.t.year), np.nan) for r in setr.itertuples()]
    setr = setr.dropna(subset=["base", "x"])
    setr["excess"] = setr["x"] - setr["base"]
    hd = _hdays(card)
    edge = test(setr["excess"], np.ones(len(setr)), setr["t"].to_numpy(), hd, kappa)
    # B: the Set's own mean return per trade after market cost, in % (daily-move claims as the 1/sigma-weighted mean)
    w = (1.0 / setr["atr"]).to_numpy() if atr_based else np.ones(len(setr))
    b = test(setr["r"].to_numpy(), w, setr["t"].to_numpy(), hd, kappa)
    cb = test(cmp_["r"].to_numpy(), (1.0 / cmp_["atr"]).to_numpy() if atr_based else np.ones(len(cmp_)),
              cmp_["t"].to_numpy(), hd, kappa)
    res = _verdict(card, setr, edge, b, confirm, n_cmp=len(cmp_), spells=spells,
                   extra={"_trades": df[["t", "exit", "asset", "side", "cond", "r", "atr"]],
                          "B_comparison": cb.get("estimate")})
    both = pd.concat([setr[["t", "x"]].assign(s=True), cmp_[["t", "x"]].assign(s=False)])
    res["risk"] = tail_test(both["t"].to_numpy(), both["x"].to_numpy(), both["s"].to_numpy(), hd, kappa)
    if confirm and res["risk"].get("estimate") is not None:
        subs = []
        for a_, z_ in (SC.SUBPERIODS_HOURLY if card["chart"] != "1D" else SC.SUBPERIODS):
            m_ = (both.t >= pd.Timestamp(a_, tz="UTC")) & (both.t < pd.Timestamp(z_, tz="UTC") + pd.Timedelta(days=1))
            part = both[m_]
            ps, pc = part[part.s]["x"], part[~part.s]["x"]
            v = (np.quantile(ps, 0.05) - np.quantile(pc, 0.05)) if len(ps) >= 20 and len(pc) >= 20 else None
            subs.append({"from": a_, "to": z_, "tail_difference": None if v is None else float(v)})
        res["risk"]["subperiods"] = subs
        res["risk"]["subperiods_same_sign"] = all((x_["tail_difference"] or 0) > 0 for x_ in subs)
    need = SC.MIN_EPISODES_CONFIRM if confirm else SC.MIN_EPISODES
    if s in ("pv:C3", "pv:E3") and len(cmp_) < need:          # set_claims.COMPARISON_MIN
        res["status"] = "not enough data"
        res["why"] = "; ".join(x for x in (res["why"], f"{len(cmp_)} comparison episodes, fewer than {need}") if x)
    return res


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
        dx = pd.Series(day.exit_cost, index=day.f.index.normalize()) if day is not None else None
        a.exit_cost = (dx.reindex((h4.index - pd.Timedelta(seconds=1)).normalize()).fillna(floor).to_numpy()
                       if dx is not None else a.cost)          # the exit day's own range (trader review)
        a.dead = h4.index[-1] < DATA_END - pd.Timedelta(days=7)
        out[name] = a
    return out


def run_b2_h4(card: dict, answers: dict, h4: dict, window: tuple, kappa: float, confirm: bool,
              months: dict | None = None) -> dict:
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
            if x == "y" and (months is None or _eligible("crypto", months, name, t, card["direction"])):
                got = a.trade(t, card["horizon"], sign, hi)
                if got:
                    rows.append((t, name, got[0], got[1], "set|", got[2]))
        for t in ltk.index[(ltk == "y") & (ltk.index >= lo) & (ltk.index <= hi)]:   # entries where B1 reads Yes
            if months is not None and not _eligible("crypto", months, name, t, card["direction"]):
                continue
            got = a.trade(t, card["horizon"], sign, hi)
            if got:
                rows.append((t, name, got[0], got[1], "cmp|", got[2]))
    if not rows:
        return {"id": card["id"], "status": "no trades"}
    df = pd.DataFrame(rows, columns=["t", "asset", "r", "atr", "side", "exit"])
    df["cond"] = df.side.str.partition("|")[2]
    df["side"] = df.side.str.partition("|")[0]
    df["x"] = df["r"] / df["atr"]
    setr, cmp_ = df[df.side == "set"].copy(), df[df.side == "cmp"]
    base = cmp_.groupby("t")["x"].mean()            # every B1-Yes coin at the same 4-hour close
    setr["excess"] = setr["x"] - setr["t"].map(base)
    setr = setr.dropna(subset=["excess"])
    hd = math.ceil(card["horizon"] * 4 / 24)
    edge = test(setr["excess"], np.ones(len(setr)), setr["t"].to_numpy(), hd, kappa)
    b = test(setr["r"].to_numpy(), (1 / setr["atr"]).to_numpy(), setr["t"].to_numpy(), hd, kappa)
    res = _verdict(card, setr, edge, b, confirm, n_cmp=len(cmp_), extra={"_trades": df.drop(columns=["x"])})
    both = pd.concat([setr[["t", "x"]].assign(s=True), cmp_[["t", "x"]].assign(s=False)])
    res["risk"] = tail_test(both["t"].to_numpy(), both["x"].to_numpy(), both["s"].to_numpy(), hd, kappa)
    return res


def _verdict(card, setr, edge, b, confirm, n_cmp=None, extra=None, spells=None) -> dict:
    """The shared rules: enough spells (state Sets) or episodes (event Sets), enough blocks, and in the confirmation
    window the same sign in each sub-period. The threshold shifts and Holm are applied in the report step."""
    short = []
    if spells is not None:
        for x, word in (("y", "Yes"), ("n", "No")):
            if spells.get(x, 0) < SC.MIN_SPELLS:
                short.append(f"{spells.get(x, 0)} {word} spells, fewer than {SC.MIN_SPELLS}")
        if "mixed_blocks" in spells and spells["mixed_blocks"] < SC.BLOCK_RULE["min_blocks"]:
            short.append(f"{spells['mixed_blocks']} blocks with 3 Yes and 3 No assets on a date, fewer than "
                         f"{SC.BLOCK_RULE['min_blocks']}")
    else:
        need = SC.MIN_EPISODES_CONFIRM if confirm else SC.MIN_EPISODES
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
    same_sign = all((x["mean_excess"] or 0) > 0 for x in subs) if subs else None
    return {"id": card["id"], "status": "not enough data" if short else "ok", "why": "; ".join(short),
            "subperiods": subs, "subperiods_same_sign": same_sign, "spells": spells, "n_set": int(len(setr)), "n_cmp": n_cmp, "edge": edge,
            "B": b.get("estimate") if b else None, "B_low": b.get("low95") if b else None, **(extra or {})}


# ------------------------------------------------------------------------------------------------- C4 (4-hour entry)


def run_c4(card: dict, answers: dict, daily: dict, h4: dict, months: dict, window: tuple, kappa: float,
           confirm: bool, trigger: int = 12) -> dict:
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
                parents |= {t for t in episodes(y) if lo <= t <= hi and _eligible("crypto", months, name, t, card["direction"])}
        busy = None                                   # one position at a time per coin (trader review)
        for t in sorted(parents):
            if busy is not None and t < busy:
                continue
            entry_time = t + pd.Timedelta(days=1)                         # the next daily open
            exit_time = entry_time + pd.Timedelta(days=7)
            i1 = a1.pos.get(t)
            j = a4.pos.get(exit_time)
            if j is None and a4.dead and exit_time > a4.f.index[-1] and a4.f.index[-1] > entry_time:
                j = len(a4.close) - 1                 # the coin stopped trading inside the 7 days: its last close
            if i1 is None or i1 + 1 >= len(a1.open) or j is None or exit_time > hi:
                continue
            busy = exit_time
            exit_px = a4.close[j]
            cmp_r = sign * (exit_px / a1.open[i1 + 1] - 1) - a1.cost[i1 + 1] - a4.exit_cost[j]
            window4 = c4[(c4.index >= entry_time) & (c4.index <= t + pd.Timedelta(days=1, hours=4 * trigger))]
            hit = window4[window4 == "y"]
            k = a4.pos.get(hit.index[0]) if len(hit) else None
            if k is not None and k < j:
                set_r, set_in = sign * (exit_px / a4.close[k] - 1) - a4.cost[k] - a4.exit_cost[j], hit.index[0]
            else:
                set_r, set_in = 0.0, None                               # no trade: zero, as the card says
            rows.append((t, name, set_r, cmp_r, a1.atr_pct[i1], set_in, entry_time, exit_time))
    if not rows:
        return {"id": card["id"], "status": "no trades"}
    df = pd.DataFrame(rows, columns=["t", "asset", "r", "cmp", "atr", "set_entry", "cmp_entry", "exit"])
    df["excess"] = df["r"] - df["cmp"]
    edge = test(df["excess"], np.ones(len(df)), df["t"].to_numpy(), 7, kappa)
    b = test(df["r"].to_numpy(), np.ones(len(df)), df["t"].to_numpy(), 7, kappa)
    res = _verdict(card, df, edge, b, confirm, n_cmp=len(df),
                   extra={"triggered": float(df["set_entry"].notna().mean()), "_trades": df})
    tt = np.concatenate([df["t"].to_numpy(), df["t"].to_numpy()])
    res["risk"] = tail_test(tt, np.concatenate([df["r"].to_numpy(), df["cmp"].to_numpy()]),
                            np.r_[np.ones(len(df), bool), np.zeros(len(df), bool)], 7, kappa)
    return res


# ------------------------------------------------------------------------------------------------- E1 (earnings)


def tail_test(t, x, is_set, horizon_days: int, kappa: float, q: float = 0.05, bins: int = 4000) -> dict:
    """The risk question (22 Dec 2026, Angus: good decisions show up as fewer bad outcomes): the worst 5% of the Set's
    trades against the worst 5% of the comparison's (the 5th percentile, Set minus comparison; above zero means the
    Set's bad trades are less bad). Week-block bootstrap as test(), done on per-week histograms so large comparison
    pools stay fast."""
    from scipy.stats import t as tdist
    t, x, is_set = np.asarray(t), np.asarray(x, float), np.asarray(is_set, bool)
    ok = np.isfinite(x)
    t, x, is_set = t[ok], x[ok], is_set[ok]
    n_s, n_c = int(is_set.sum()), int((~is_set).sum())
    if n_s < SC.MIN_TAIL or n_c < SC.MIN_TAIL:
        return {"n_set": n_s, "n_cmp": n_c, "estimate": None, "why": f"each side needs {SC.MIN_TAIL} trades"}
    weeks, L = week_blocks(t, horizon_days)
    lo_, hi_ = np.quantile(x, 0.001), np.quantile(x, 0.999)
    edges = np.linspace(lo_, hi_, bins + 1)
    b = np.clip(np.searchsorted(edges, x) - 1, 0, bins - 1)
    nweeks = int(weeks.max()) + 1
    hs, hc = np.zeros((nweeks, bins)), np.zeros((nweeks, bins))
    np.add.at(hs, (weeks[is_set], b[is_set]), 1)
    np.add.at(hc, (weeks[~is_set], b[~is_set]), 1)
    cs, cc = np.vstack([np.zeros(bins), np.cumsum(hs, 0)]), np.vstack([np.zeros(bins), np.cumsum(hc, 0)])
    mid = (edges[:-1] + edges[1:]) / 2

    def qh(h):
        tot = h.sum()
        return mid[np.searchsorted(np.cumsum(h), q * tot)] if tot >= 20 else np.nan

    est = float(np.quantile(x[is_set], q) - np.quantile(x[~is_set], q))
    rng = np.random.default_rng(SEED)
    k = math.ceil(nweeks / L)
    draws = []
    for _ in range(RUNS // 2):
        s0 = rng.integers(0, max(1, nweeks - L + 1), k)
        e0 = np.minimum(s0 + L, nweeks)
        draws.append(qh((cs[e0] - cs[s0]).sum(0)) - qh((cc[e0] - cc[s0]).sum(0)))
    se = float(np.nanstd(draws, ddof=1)) * kappa
    blocks = len(np.unique(weeks // L))
    df_ = max(1, blocks - 1)
    return {"n_set": n_s, "n_cmp": n_c, "estimate": est, "se": se, "blocks": blocks, "block_weeks": L, "kappa": kappa,
            "p": float(tdist.sf(est / se, df_)) if se > 0 else None, "low95": est - float(tdist.ppf(0.95, df_)) * se,
            "tail5_set": float(np.quantile(x[is_set], q)), "tail5_cmp": float(np.quantile(x[~is_set], q))}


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
        busy = None
        for t in sorted(eps):
            side = e1.get(t)
            if side not in ("y", "n") or (busy is not None and t < busy):
                continue
            got = assets[name].trade(t, card["horizon"], sign, hi)
            if got:
                busy = got[2]
                rows.append((t, name, got[0], "set" if side == "y" else "cmp", got[2]))
    if not rows:
        return {"id": card["id"], "status": "no trades"}
    df = pd.DataFrame(rows, columns=["t", "asset", "r", "side", "exit"])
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
    blocks = len(np.unique(weeks // L))
    df_ = max(1, blocks - 1)
    edge = {"n": int(len(st)), "n_due": int(len(cm)), "estimate": est, "se": se, "blocks": blocks, "block_weeks": L,
            "kappa": kappa, "p": float(tdist.sf(est / se, df_)) if se > 0 and est == est else None,
            "low95": est - float(tdist.ppf(0.95, df_)) * se if est == est else None,
            "tail5_set": q(st["r"]), "tail5_due": q(cm["r"])}
    res = _verdict(card, st.assign(excess=np.nan), edge, None, confirm, n_cmp=len(cm), extra={"_trades": df})
    if len(cm) < SC.MIN_TAIL or len(st) < SC.MIN_TAIL:   # a 5% tail needs at least 3 trades in it (quant review)
        res["status"] = "not enough data"
        res["why"] = "; ".join(x for x in (res["why"], f"{len(st)} clear and {len(cm)} due trades, each needs "
                                                         f"{SC.MIN_TAIL}") if x)
    if confirm:                                       # sub-periods on the measure itself (the 5% tail difference)
        subs = []
        for a, z in SC.SUBPERIODS:
            part = df[(df.t >= pd.Timestamp(a, tz="UTC")) & (df.t < pd.Timestamp(z, tz="UTC") + pd.Timedelta(days=1))]
            v = q(part[part.side == "set"]["r"]) - q(part[part.side == "cmp"]["r"])
            subs.append({"from": a, "to": z, "n": int(len(part)), "tail_difference": None if v != v else v})
        res["subperiods"] = subs
        res["subperiods_same_sign"] = all((x["tail_difference"] or 0) > 0 for x in subs)
    return res


# ------------------------------------------------------------------------------------------------- M1 (market timing)


def _m1_series(assets: dict, months: dict | None, sig: pd.Series, d: str, lo, hi, rf: pd.Series | None):
    """Daily returns of the equal-weight pool held throughout (rebalanced at each month's first open) and of the
    Set's position (long: the pool while the reading at the month end before was Yes, else cash; short: short the pool
    while Yes). A position carried into a new month keeps the overnight move from the last close to the first open;
    a switch trades at the first open and pays the market cost on the amount traded, as does each rebalance (trader
    and quant review, 22 Dec 2026). rf: the cash rate per day (credited to cash, or None for nothing)."""
    closes = pd.DataFrame({k: a.f["close"] for k, a in assets.items()})
    opens = pd.DataFrame({k: a.f["open"] for k, a in assets.items()})
    cost = pd.DataFrame({k: pd.Series(a.cost, index=a.f.index) for k, a in assets.items()})
    idx = closes.index[(closes.index >= lo) & (closes.index <= hi)]
    starts = list(pd.Series(idx, index=idx).groupby(idx.to_period("M")).first())
    hold, pos, ons = [], [], []
    prev_on, prev_w, prev_members = None, None, None
    for n, first in enumerate(starts):
        per = first.strftime("%Y-%m")
        members = [k for k in closes.columns if pd.notna(opens.at[first, k]) and
                   (months is None or per in months.get(k, ())) and
                   (d == "long" or months is None or (SHORTABLE.get(k) or "9999") <= per)]
        if not members:
            continue
        end = starts[n + 1] if n + 1 < len(starts) else idx[-1] + pd.Timedelta(days=1)
        days = closes.index[(closes.index >= first) & (closes.index < end)]
        cl = closes.loc[days, members].ffill()
        op = opens.loc[first, members]
        before = sig[sig.index < first]
        on = bool(len(before)) and before.iloc[-1] == "y"
        c = float(cost.loc[first, members].mean())
        w = pd.Series(1 / len(members), index=members)
        # turnover at this open: from last month's drifted weights to equal weights on this month's members
        if prev_w is not None:
            allk = w.index.union(prev_w.index)
            traded = float((w.reindex(allk, fill_value=0) - prev_w.reindex(allk, fill_value=0)).abs().sum())
        else:
            traded = 1.0
        # the overnight move into this month (last close to this open), on last month's drifted holdings
        if prev_w is not None and (closes.index < first).any():
            held = list(prev_w.index)
            pc = closes.loc[closes.index < first, held].ffill().iloc[-1]
            moved = (opens.loc[first, held] / pc).where(lambda x: x > 0).fillna(1.0) - 1   # no open: no move
            gap = float((prev_w * moved).sum())
        else:
            gap = 0.0
        path = (cl / op).mean(axis=1)
        r = path / path.shift(1) - 1
        r.iloc[0] = path.iloc[0] - 1
        moved_in = r.copy()
        moved_in.iloc[0] = (1 + gap) * (1 + r.iloc[0]) - 1
        h = moved_in.copy()
        h.iloc[0] -= traded * c                       # the rebalance is always a cost, whatever the side
        hold.append(h)
        cash = (rf.reindex(days).ffill().fillna(0) if rf is not None else pd.Series(0.0, index=days))
        sgn = 1 if d == "long" else -1
        if on and prev_on:
            sr = sgn * moved_in
            sr.iloc[0] -= traded * c
        elif on:                                      # switched on at the open: no overnight move, pays full entry
            sr = sgn * r - c
        elif prev_on:                                 # switched off at the open: the overnight move, then the exit
            sr = cash.copy()
            sr.iloc[0] = sgn * gap - c + cash.iloc[0]
        else:
            sr = cash
        pos.append(sr)
        ons.append((first, on))
        v = (cl.iloc[-1] / op).fillna(1.0)
        prev_w, prev_on, prev_members = (w * v) / float((w * v).sum()), on, members
    if not hold:
        return None
    return pd.concat(hold), pd.concat(pos), ons


def run_m1(card: dict, answers: dict, assets: dict, months: dict, window: tuple, kappa: float, confirm: bool,
           rf: pd.Series | None = None) -> dict:
    """Long: the pool only while M1 read Yes, against holding the pool; passes when the worst fall is smaller and the
    yearly return lags by no more than the budget (p = the larger of the two). Short: short the pool while the short
    reading was Yes; passes when the mean monthly return is above zero. Crypto also shows a Bitcoin-only line."""
    m, d = card["market"], card["direction"]
    lo, hi = pd.Timestamp(window[0], tz="UTC"), pd.Timestamp(window[1], tz="UTC")
    rec = answers.get((m, "1D"), {}).get("MARKET")
    sig = _series(rec or {}, f"pv:M1|{d}|1D")
    if sig is None:
        return {"id": card["id"], "status": "no answers"}
    per_year = 365 if m == "crypto" else 252
    out = {"id": card["id"]}
    variants = [("pool", assets, months if m == "crypto" else None, None)]
    if rf is not None:
        variants.append(("pool, cash earning the T-bill rate", assets, months if m == "crypto" else None, rf))
    if m == "crypto" and "BTC" in assets:
        variants.append(("Bitcoin only", {"BTC": assets["BTC"]}, None, None))
    for label, pool, mon, cash in variants:
        got = _m1_series(pool, mon, sig, d, lo, hi, cash)
        if got is None:
            continue
        H, S, ons = got
        flags = np.array([o for _, o in ons])
        spells = {"y": int(flags[0]) + int(((~flags[:-1]) & flags[1:]).sum()) if len(flags) else 0,
                  "n": int(not flags[0]) + int((flags[:-1] & ~flags[1:]).sum()) if len(flags) else 0}
        res = _m1_test(H, S, d, m, card, per_year, kappa, ons)
        res["spells"] = spells
        short = [f"{spells[x]} {w} spells, fewer than {SC.MIN_SPELLS}" for x, w in (("y", "Yes"), ("n", "No"))
                 if spells[x] < SC.MIN_SPELLS]
        if (res.get("blocks") or 0) < SC.BLOCK_RULE["min_blocks"]:
            short.append(f"{res.get('blocks') or 0} blocks, fewer than {SC.BLOCK_RULE['min_blocks']}")
        res["status"] = "not enough data" if short else "ok"
        res["why"] = "; ".join(short)
        if label == "pool":
            out.update(res)
            out["edge"] = {k: res.get(k) for k in ("estimate", "p", "p_dd", "p_lag", "blocks", "block_weeks", "kappa",
                                                   "estimate_dd_saving", "estimate_lag", "se", "low95") if k in res}
            out["_trades"] = pd.DataFrame({"pool": H, "set": S})
        else:
            out.setdefault("also", {})[label] = {k: v for k, v in res.items() if k != "_series"}
    return out


def _m1_test(H: pd.Series, S: pd.Series, d: str, m: str, card: dict, per_year: int, kappa: float, ons) -> dict:
    L = SC.BLOCK_RULE["m1_weeks"]
    weeks = ((S.index - S.index[0]).days // 7).to_numpy()
    blocks = len(np.unique(weeks // L))
    if d == "short":                          # the mean monthly return of the short position (months it was on)
        mon = S.groupby(S.index.to_period("M")).apply(lambda x: float((1 + x).prod() - 1))
        on_months = {f.to_period("M") for f, o in ons if o}
        mm = mon[mon.index.isin(on_months)]
        if len(mm) < 3:
            return {"blocks": blocks, "estimate": None}
        t = pd.DatetimeIndex([p.to_timestamp() for p in mm.index]).tz_localize("UTC")
        e = test(mm.to_numpy(), np.ones(len(mm)), t, 7 * L // 2, kappa)
        return {**e, "months_short": int(len(mm))}

    def dd(x):
        v = np.cumprod(1 + x)
        return float((1 - v / np.maximum.accumulate(v)).max())

    def yearly(x):                                     # by the number of trading (shares) or calendar (crypto) days
        return float(np.prod(1 + x) ** (per_year / max(len(x), 1)) - 1)

    h, s_ = H.to_numpy(), S.to_numpy()
    budget = card["lag_budget_points"][m] / 100
    est_dd, est_lag = dd(h) - dd(s_), yearly(h) - yearly(s_)
    nweeks = int(weeks.max()) + 1
    k = math.ceil(nweeks / L)
    rng = np.random.default_rng(SEED)
    pos = defaultdict(list)
    for i, w in enumerate(weeks):
        pos[w].append(i)
    d_dd, d_lag = [], []
    for _ in range(RUNS // 4):
        ix = np.array([i for s0 in rng.integers(0, max(1, nweeks - L + 1), k) for w in range(s0, min(s0 + L, nweeks))
                       for i in pos[w]], dtype=int)
        d_dd.append(dd(h[ix]) - dd(s_[ix]))
        d_lag.append(yearly(h[ix]) - yearly(s_[ix]))
    d_dd, d_lag = np.array(d_dd), np.array(d_lag)
    # kappa widens the spread around the estimate, as the standard errors are widened elsewhere
    d_dd = est_dd + kappa * (d_dd - np.nanmean(d_dd))
    d_lag = est_lag + kappa * (d_lag - np.nanmean(d_lag))
    p_dd = float(np.mean(d_dd <= 0))                  # the worst fall is smaller: the saving above zero
    p_lag = float(np.mean(d_lag > budget))            # the lag within the budget
    return {"estimate_dd_saving": est_dd, "estimate_lag": est_lag, "p_dd": p_dd, "p_lag": p_lag,
            "p": max(p_dd, p_lag), "estimate": est_dd, "blocks": blocks, "block_weeks": L, "kappa": kappa,
            "worst_fall_pool": dd(h), "worst_fall_set": dd(s_), "yearly_pool": yearly(h), "yearly_set": yearly(s_),
            "lag_budget": budget}


def control_runs(control, cards, answers, prices, months, win, runs, out_dir, shard, kappa, kappas=None) -> int:
    """Raw results of `runs` control runs (seeds from shard * runs), saved for control_merge."""
    got = []
    for r in range(runs):
        seed = SEED + 1 + shard * runs + r
        for c in cards:
            if c["set"] in ("pv:M1", "pv:C4", "pv:E1") or c["chart"] != "1D" or (c["set"], c["market"]) in SC.NOT_TESTED:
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
            if rate <= rule["max_false_pass"] or k >= 5:
                break
            k = round(k + rule["step"], 2)
        out[market] = {"kappa": k, "false_pass_rate": float(rate), "cards_run": len(runs),   # plain types for JSON
                       "converged": bool(rate <= rule["max_false_pass"])}
    # then per card (23 Dec 2026, quant review): a card whose own false passes at its market's kappa are above the
    # limit (B6 long shares: 15%, as shifted labels keep each share's lasting strength) gets its own larger kappa
    by_card: dict = defaultdict(list)
    for x in rows["random"]:
        by_card[(x["market"], x["card"])].append((x["estimate"], x["se"], x["df"]))
    cards_k, biased = {}, {}
    for (market, card), runs in sorted(by_card.items()):
        k = out[market]["kappa"]
        if len(runs) < rule["card_min_runs"]:
            continue
        ests = np.array([e for e, _, _ in runs], float)
        if abs(ests.mean()) > rule["max_bias_sd"] * ests.std():
            biased[card] = float(ests.mean())   # a shifted centre is a biased comparison: kappa can't fix it
            continue
        while sum(tdist.sf(est / (se * k), df) < SC.ALPHA_FIRST for est, se, df in runs) / len(runs) > rule["max_false_pass"] and k < 5:
            k = round(k + rule["step"], 2)
        if k > out[market]["kappa"]:
            cards_k[card] = k
    if cards_k:
        out["cards"] = cards_k
    if biased:
        out["biased"] = biased
    Path(folder, "kappa.json").write_text(json.dumps(out, indent=1))
    per_card: dict = defaultdict(lambda: [0, 0])          # each card's false passes at its market's kappa
    for x in rows["random"]:
        k = out.get("cards", {}).get(x["card"], out.get(x["market"], {}).get("kappa", 1.0))
        per_card[x["card"]][0] += tdist.sf(x["estimate"] / (x["se"] * k), x["df"]) < SC.ALPHA_FIRST
        per_card[x["card"]][1] += 1
    Path(folder, "false_pass_by_card.json").write_text(json.dumps(
        {c: {"false_passes": int(a), "runs": b, "rate": float(a / b)} for c, (a, b) in sorted(per_card.items())}, indent=1))
    power: dict = defaultdict(lambda: [0, 0])
    for x in rows["planted"]:
        k = out.get("cards", {}).get(x["card"], out.get(x["market"], {}).get("kappa", 1.0))
        power[x["card"]][0] += tdist.sf(x["estimate"] / (x["se"] * k), x["df"]) < SC.ALPHA_FIRST
        power[x["card"]][1] += 1
    # coverage (quant review): the 90% interval should hold the planted edge plus the card's own random-label mean
    # (shifted labels keep each asset's lasting strength) in about 90% of runs, and B-low sit below it in about 95%
    null = defaultdict(list)
    for x in rows["random"]:
        null[x["card"]].append(x["estimate"])
    cov: dict = defaultdict(lambda: [0, 0, 0])
    for x in rows["planted"]:
        if x.get("estimate") is None or x.get("se") is None:
            continue
        k = out.get("cards", {}).get(x["card"], out.get(x["market"], {}).get("kappa", 1.0))
        plant = PLANT_ATR if SC.SPEC[x["card"].split("|")[0]]["measure"] in ("ret_atr", "excess_pool_atr") else PLANT_RET
        true = plant + float(np.mean(null[x["card"]])) if null[x["card"]] else plant
        q = tdist.ppf(0.95, x["df"]) * x["se"] * k
        cov[x["card"]][0] += x["estimate"] - q <= true <= x["estimate"] + q
        cov[x["card"]][1] += x["estimate"] - q <= true
        cov[x["card"]][2] += 1
    tot = [sum(v[i] for v in cov.values()) for i in range(3)]
    Path(folder, "coverage.json").write_text(json.dumps(
        {"all": {"covered": tot[0] / max(tot[2], 1), "b_low_below": tot[1] / max(tot[2], 1), "runs": tot[2]},
         **{c: {"covered": a / n, "b_low_below": b / n, "runs": n} for c, (a, b, n) in sorted(cov.items())}}, indent=1))
    Path(folder, "power.json").write_text(json.dumps({c: {"detected": int(a), "runs": b, "power": float(a / b)}
                                                      for c, (a, b) in sorted(power.items())}, indent=1))
    print(json.dumps(out))
    return 0


def _code_hash() -> str:
    import hashlib
    root = Path(__file__).resolve().parent
    h = hashlib.sha256()
    for name in ("set_tests.py", "set_claims.py", "market_cost.py", "set_tests_answers.py", "set_history.py",
                 "group_readings.py", "research_guard.py", "provided.py", "scoring.py", "group_library.py", "prism.py",
                 "funnel_templates.py", ".github/workflows/set-tests.yml", ".github/scripts/save_to_reports.sh"):
        if (root / name).exists():
            h.update((root / name).read_bytes().replace(b"\r\n", b"\n"))
    for p in sorted((root / "signal_groups").glob("*.py")):    # what provided.py builds the Sets from
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    from signal_library import certification         # the signal code itself (the certified files)
    h.update(certification.code_hash().encode())
    return h.hexdigest()


def with_shift(answers: dict, market: str, shift_key: str, base_key: str) -> dict:
    """The answers with one card's base answer replaced by a shifted one (confirmation window days only)."""
    sh = answers.get((market, "1D-shifts"), {})
    base = answers.get((market, "1D"), {})
    new = {}
    for asset, rec in base.items():
        srec = sh.get(asset, {})
        if shift_key not in srec or not srec.get("days") or len(srec[shift_key]) != len(srec["days"]):
            new[asset] = rec      # no shifted answer for this asset (too short a history): it keeps its base answers,
            continue              # so each shifted run has the same assets as the base run (quant review)
        # the base answers before the shifted days, then the shifted ones: episodes before the window stay as they
        # were, so the window's first day can't open an episode the base run doesn't have (quant review)
        first = srec["days"][0] if srec.get("days") else None
        letters = rec.get(base_key, "")
        shifted = dict(zip(srec["days"], srec[shift_key]))
        new[asset] = {**rec, base_key: "".join(shifted.get(d, letters[i] if d < first else "u")
                                               for i, d in enumerate(rec.get("days", [])))}
    out = dict(answers)
    out[(market, "1D")] = new
    return out


def expected_shift_keys(card: dict, answers: dict) -> set:
    """The shifted answers a 1D card must have: each threshold moved down and up (set_claims.shifts_for), less a shift
    that rounds back to the value and one the shift run refused as impossible for the signal (listed in its files)."""
    refused = answers.get((card["market"], "refused_shifts"), {})
    d = "long" if card["set"] == "pv:E3" else card["direction"]
    out = set()
    for i, sh_ in enumerate(SC.shifts_for(card)):
        for side, v in zip(("lo", "hi"), sh_["shifted"]):
            if v == sh_["value"] or any(x.startswith(f"{card['set']} {sh_['path']} = {v}: ") for x in refused):
                continue
            out.add(f"{card['set']}|{d}|1D|shift{i}{side}")
    return out


def shift_checks(card: dict, answers: dict, prices, months, w, kappa) -> list[dict]:
    """The +-20% check: the card's estimate with each threshold moved, from the shifted answers (confirmation)."""
    base_key = f"{card['set']}|{'long' if card['set'] == 'pv:E3' else card['direction']}|1D"
    keys = sorted({k for rec in answers.get((card["market"], "1D-shifts"), {}).values() for k in rec
                   if k.startswith(f"{card['set']}|{card['direction'] if card['set'] != 'pv:E3' else 'long'}|1D|shift")})
    out = []
    missing = sorted(expected_shift_keys(card, answers) - set(keys))
    for k in missing:                 # a shift that should have run and didn't: the card can't pass (quant review)
        out.append({"shift": k.rsplit("|", 1)[1], "estimate": None, "p": None, "holds": False, "risk_estimate": None,
                    "risk_holds": False, "status": "shift answers missing"})
    for k in keys:
        alt = with_shift(answers, card["market"], k, base_key)
        if card["set"] == "pv:M1":
            r = run_m1(card, alt, prices[card["market"]], months, w, kappa, True)
        else:
            r = run_card(card, alt, prices[card["market"]], months, w, kappa, confirm=True)
        e = r.get("edge") or {}
        holds = ((e.get("estimate_dd_saving") or 0) > 0 and (e.get("estimate_lag") or 0) <= card["lag_budget_points"][card["market"]] / 100
                 if card["set"] == "pv:M1" and card["direction"] == "long" else (e.get("estimate") or 0) > 0)
        rk = (r.get("risk") or {}).get("estimate")
        out.append({"shift": k.rsplit("|", 1)[1], "estimate": e.get("estimate"), "p": e.get("p"), "holds": holds,
                    "risk_estimate": rk, "risk_holds": None if rk is None else rk > 0,
                    "status": r.get("status")})
    return out


def final_verdicts(results: list[dict], alpha: float) -> None:
    """set_claims.VERDICT_RULE, in the frozen code: Holm's step-down over every card of the batch (Not enough data
    and missing p count as p = 1), then the sub-period and threshold-shift checks. Adds "verdict" to each result."""
    ps = [((r.get("edge") or {}).get("p") if r.get("status") == "ok" else None) for r in results]
    ps = [1.0 if p is None else float(p) for p in ps]
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    m, holm = len(ps), [False] * len(ps)
    for rank, i in enumerate(order):
        if ps[i] <= alpha / (m - rank):
            holm[i] = True
        else:
            break                                     # step-down: the first failure stops it
    for r, ok in zip(results, holm):
        r["holm_pass"] = ok
        if r.get("status") == "not tested":
            r["verdict"] = "Not tested in this batch"
        elif r.get("status") != "ok":
            r["verdict"] = "Not enough data"
        elif ok and r.get("subperiods_same_sign") is not False and (r.get("shifts_same_sign") is True or r.get("shift_exempt")):
            r["verdict"] = "Edge holds"
        else:
            r["verdict"] = "No edge"
    # The risk question: its own Holm family over the cards that have it (every trade card)
    risky = [r for r in results if "risk" in r]
    rp = [1.0 if (r["risk"].get("p") is None or r.get("status") == "not enough data" and r["risk"].get("estimate") is None)
          else float(r["risk"]["p"]) for r in risky]
    order = sorted(range(len(rp)), key=lambda i: rp[i])
    rh = [False] * len(rp)
    for rank, i in enumerate(order):
        if rp[i] <= alpha / (len(rp) - rank):
            rh[i] = True
        else:
            break
    for r, ok in zip(risky, rh):
        k = r["risk"]
        k["holm_pass"] = ok
        if k.get("estimate") is None:
            k["verdict"] = "Not enough data"
        elif ok and k.get("subperiods_same_sign") is not False and (k.get("shifts_same_sign") is True or k.get("shift_exempt")):
            k["verdict"] = "Cuts losses"
        else:
            k["verdict"] = "No difference in losses"


def _hash_files(paths) -> str:
    import hashlib
    h = hashlib.sha256()
    for p in sorted(paths, key=str):
        h.update(Path(p).name.encode())
        h.update(Path(p).read_bytes())
    return h.hexdigest()


def load_kappa(path: str | None) -> dict:
    """{market: kappa} from control_merge's kappa.json (1.0 for a market it lacks, and with no file)."""
    if not path or not Path(path).exists():
        return {}
    got = json.loads(Path(path).read_text())
    cards = got.pop("cards", {})
    got.pop("biased", None)
    out = {m: float(v["kappa"]) for m, v in got.items()}
    if out and any(v.get("cards_run", 0) < 6 * 20 for v in got.values()):   # few cards behind a market's kappa:
        out = {m: max(out.values()) for m in out}                          # use the larger (quant review)
    out.update({c: max(float(k), out.get(c.split("|")[-1], 1.0)) for c, k in cards.items()})   # a card's own, if larger
    return out


def load_rf(data: Path) -> pd.Series | None:
    """The 3-month T-bill rate per day (IRX.csv.gz, annual %; per trading day), or None."""
    p = data / "IRX.csv.gz"
    if not p.exists():
        return None
    d = pd.read_csv(p)
    idx = pd.DatetimeIndex(pd.to_datetime(d["date"]))
    s = pd.Series(d["close"].astype(float).to_numpy() / 100 / 252, index=idx.tz_localize("UTC") if idx.tz is None else idx)
    return s[s.index <= DATA_END]


def freeze_state(cards, answer_files, data_dir, kappa_file) -> tuple[dict, list]:
    """The hashes the confirmation run is checked against (cards, code, kappa, answers, prices), and what is wrong."""
    import set_tests_answers as STA
    k_ok = bool(kappa_file and Path(kappa_file).exists()) and all(
        v.get("converged") for m, v in json.loads(Path(kappa_file).read_text()).items() if m not in ("cards", "biased"))
    stamps = set()
    for p in answer_files:
        raw = p.read_bytes()
        stamps.add(json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw).get("code"))
    price_files = [p for sub in ("research_1d", "prices_equity", "research_1h") for p in (Path(data_dir) / sub).glob("*.csv.gz")]
    price_files += [p for p in (Path(data_dir) / n for n in ("coin_list.json", "IRX.csv.gz", "crypto_shortable.json")) if p.exists()]
    now = {"cards": SC.freeze(cards)["sha256"], "code": _code_hash(),
           "kappa": _hash_files([kappa_file]) if k_ok else None,
           "answers": _hash_files(answer_files), "prices": _hash_files(price_files)}
    problems = []
    if not k_ok:
        problems.append("kappa missing or not converged")
    else:   # a biased card passes only when it is not tested, or its bias is against the Set and accepted (quant review)
        bad = [c for c, m in json.loads(Path(kappa_file).read_text()).get("biased", {}).items()
               if ("pv:" + c.split("|")[0], c.split("|")[-1]) not in SC.NOT_TESTED
               and not (c in SC.ACCEPTED_BIAS and m < 0 and SC.ACCEPTED_BIAS[c] < 0)]
        if bad:
            problems.append("controls found biased comparisons: " + ", ".join(bad))
    if stamps != {STA.answers_code_hash()}:
        problems.append("answers not all made by the current answers code")
    if not any((Path(data_dir) / "research_1h").glob("*.csv.gz")):
        problems.append("no hourly prices")
    irx = Path(data_dir) / "IRX.csv.gz"
    try:
        d = pd.read_csv(irx)
        if len(d) < 3000 or str(d["date"].iloc[-1])[:10] < "2024-10-01":
            problems.append(f"T-bill file short ({len(d)} rows to {str(d['date'].iloc[-1])[:10]})")
    except Exception as exc:  # noqa: BLE001
        problems.append(f"T-bill file unreadable ({type(exc).__name__})")
    return now, problems


def main(argv) -> int:
    def arg(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default

    answers_dir, data_dir, out_dir, window = argv[:4]
    cards = SC.LATER if arg("--cards") == "later" else SC.FIRST
    skip = set(filter(None, (arg("--skip") or "").split(",")))
    if skip:                         # e.g. M1 and B1 held out of the development run while their window is decided
        cards = [c for c in cards if c["set"] not in skip]
    control = arg("--control")
    kappa_file = arg("--kappa-file")
    kappas = load_kappa(kappa_file)
    win = SC.DEV_DAILY if window == "dev" else SC.CONFIRM_DAILY
    answer_files = [p for p in Path(answers_dir).rglob("*.json*")]
    if window == "hashes":            # the freeze: what set_tests_frozen.json must hold; reads no outcome at all
        now, problems = freeze_state(cards, answer_files, data_dir, kappa_file)
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        (Path(out_dir) / "freeze_now.json").write_text(json.dumps({**now, "problems": problems}, indent=1))
        print(json.dumps({**now, "problems": problems}, indent=1))
        return 1 if problems else 0
    if window != "dev":
        # The confirmation window is read once, only with the frozen cards, code, kappa and answers (quant review).
        frozen = Path(__file__).resolve().parent / "docs" / "research" / "set_tests_frozen.json"
        want = json.loads(frozen.read_text()) if frozen.exists() else {}
        now, problems = freeze_state(cards, answer_files, data_dir, kappa_file)
        if not want or any(want.get(k) != v for k, v in now.items()) or control or problems:
            print("Refused:", "; ".join(problems))
            print(f"Refused: the confirmation window needs the frozen cards, code, kappa and answers "
                  f"({frozen.name}); now {now}")
            return 2
        if "--gate-only" in argv:     # the workflow marks the one run as used before any outcome is read
            print("Gate passed")
            return 0
    data = Path(data_dir)
    answers = load_answers(answers_dir)
    months = list_months(data)
    prices = {m: {k: Asset(k, m, f) for k, f in load_prices(m, data).items() if len(f) > 60
                  and not (m == "shares" and k in SC.SHARE_EXCLUDE)}
              for m in ("crypto", "shares")}
    sf = data / "crypto_shortable.json"
    if sf.exists():
        SHORTABLE.update({k: v["from"] for k, v in json.loads(sf.read_text())["coins"].items()})
    elif any(c["market"] == "crypto" and c["direction"] == "short" for c in cards):
        print("Note: no crypto_shortable.json, so crypto short cards have no trades")
    if control in ("random", "planted") and "--runs" in argv:   # the controls: many runs on development data
        return control_runs(control, cards, answers, prices, months, win, int(arg("--runs")), out_dir,
                            int(arg("--shard", "0")), 1.0, kappas)
    rf = load_rf(data)
    out, h4 = [], None
    for c in cards:
        kappa = kappas.get(c["id"], kappas.get(c["market"], 1.0))
        w = (SC.DEV_HOURLY if window == "dev" else SC.CONFIRM_HOURLY) if c["chart"] != "1D" else win
        confirm = window != "dev"
        if c["chart"] == "4h" and window == "dev":
            # The hourly development years (2021-22) lie inside the daily confirmation window, so no 4-hour outcome
            # is worked out before the confirmation run (quant review): the 4-hour cards use the crypto kappa.
            out.append({"id": c["id"], "status": "no development run",
                        "why": "Hourly data starts in 2021, inside the daily confirmation window."})
            continue
        if (c["set"], c["market"]) in SC.NOT_TESTED:
            out.append({"id": c["id"], "status": "not tested", "why": SC.NOT_TESTED[(c["set"], c["market"])]})
            continue
        if control and (c["set"] in ("pv:M1", "pv:C4", "pv:E1") or c["chart"] != "1D"):
            continue                                   # the controls are for the trade-by-trade daily cards
        if c["chart"] == "4h" and h4 is None:
            h4 = load_h4(data, prices["crypto"])
        if c["set"] == "pv:M1":
            r = run_m1(c, answers, prices[c["market"]], months, w, kappa, confirm, rf if c["market"] == "shares" else None)
        elif c["set"] == "pv:E1":
            r = run_e1(c, answers, prices["shares"], w, kappa, confirm)
        elif c["set"] == "pv:C4":
            r = run_c4(c, answers, prices["crypto"], h4, months, w, kappa, confirm)
        elif c["chart"] == "4h":
            r = run_b2_h4(c, answers, h4, w, kappa, confirm, months)
        else:
            r = run_card(c, answers, prices[c["market"]], months, w, kappa, control, confirm=confirm)
        if confirm and not control and c["set"] == "pv:C4":            # its +-20%: the trigger window 10 and 14
            r["shifts"] = []
            for n in (10, 14):
                rr = run_c4(c, answers, prices["crypto"], h4, months, w, kappa, True, n)
                e, rk = rr.get("edge") or {}, (rr.get("risk") or {}).get("estimate")
                r["shifts"].append({"shift": f"trigger {n}", "estimate": e.get("estimate"), "p": e.get("p"),
                                    "risk_estimate": rk, "risk_holds": None if rk is None else rk > 0})
            r["shifts_same_sign"] = all((x["estimate"] or 0) > 0 for x in r["shifts"])
            if r.get("risk"):           # the risk question with the trigger moved too (quant review)
                r["risk"]["shifts_same_sign"] = all(x["risk_holds"] is True for x in r["shifts"])
        if confirm and not control and (c["set"], c["chart"]) in SC.SHIFT_EXEMPT:
            r["shift_exempt"] = SC.SHIFT_EXEMPT[(c["set"], c["chart"])]
            if r.get("risk"):
                r["risk"]["shift_exempt"] = r["shift_exempt"]
        if confirm and not control and c["chart"] == "1D" and c["set"] != "pv:E1":
            r["shifts"] = shift_checks(c, answers, prices, months, w, kappa)
            r["shifts_same_sign"] = all(x["holds"] for x in r["shifts"]) if r["shifts"] else None
            if r.get("risk"):
                # every shift needs its own risk answer: one with none (too few trades) is not a pass (quant review)
                r["risk"]["shifts_same_sign"] = (all(x["risk_holds"] is True for x in r["shifts"]) if r["shifts"] else None)
        if c["id"] in SC.CARD_NOTES:
            r["note"] = SC.CARD_NOTES[c["id"]]
        tr = r.pop("_trades", None)
        if tr is not None and not control:          # every trade, Set and comparison: the platform step reads these
            Path(out_dir, "trades").mkdir(parents=True, exist_ok=True)
            tr.to_csv(Path(out_dir, "trades", c["id"].replace("|", "_") + ".csv.gz"))
        out.append(r)
        e = r.get("edge") or {}
        print(c["id"], r.get("status"), r.get("n_set"), e.get("estimate"), e.get("p"))
    if not control:
        final_verdicts(out, SC.ALPHA_LATER if cards is SC.LATER else SC.ALPHA_FIRST)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    Path(out_dir, f"results_{window}_{control or 'cards'}.json").write_text(json.dumps(out, default=str))
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "merge-controls":
        sys.exit(control_merge(sys.argv[2]))
    sys.exit(main(sys.argv[2:] if sys.argv[1] == "run" else sys.argv[1:]))
