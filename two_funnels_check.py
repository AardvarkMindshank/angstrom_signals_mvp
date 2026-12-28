"""Two proposed funnels followed through past prices: docs/research/two_funnels_check_2026-12-28.md holds the rules. Percentages and dates only."""
import numpy as np
import pandas as pd

END = pd.Timestamp("2024-10-29")


def cut(df):
    df = df.copy()
    idx = pd.DatetimeIndex(pd.to_datetime(df.index, utc=True)).tz_localize(None).normalize()
    df.index = idx
    return df[df.index <= END]


def gate(c):
    """+1 / -1: last finished month's close above / below its 10-month average, known from the next month on."""
    m = c.resample("ME").last()
    if c.index[-1] < m.index[-1]:
        m = m.iloc[:-1]
    s = np.sign(m - m.rolling(10).mean()).shift(0)
    s.index = s.index + pd.Timedelta(days=1)
    return s.reindex(c.index, method="ffill").fillna(0)


def breaks(c, n=55):
    return (c > c.shift(1).rolling(n).max()).astype(int) - (c < c.shift(1).rolling(n).min()).astype(int)


def moves(c, up, down, both=True):
    """[(start, end, +1/-1, log size)] of finished turning moves: a rise of `up` ended by a fall of `down` (logs), and the reverse."""
    x, idx, out = np.log(c.values), c.index, []
    lo = hi = 0
    way = 0
    for i in range(1, len(x)):
        if way >= 0 and x[i] > x[hi]:
            hi = i
        if way <= 0 and x[i] < x[lo]:
            lo = i
        if way == 0:
            if x[i] - x[lo] >= up:
                way, hi = 1, i
            elif x[hi] - x[i] >= down:
                way, lo = -1, i
            else:
                hi = i if x[i] > x[hi] else hi
                lo = i if x[i] < x[lo] else lo
        elif way == 1 and x[hi] - x[i] >= down:
            out.append((idx[lo], idx[hi], 1, x[hi] - x[lo]))
            way, lo = -1, i
        elif way == -1 and x[i] - x[lo] >= up:
            out.append((idx[hi], idx[lo], -1, x[hi] - x[lo]))
            way, hi = 1, i
    if way == 1:
        out.append((idx[lo], idx[hi], 1, x[hi] - x[lo]))
    elif way == -1:
        out.append((idx[hi], idx[lo], -1, x[hi] - x[lo]))
    return [m for m in out if both or m[2] == 1]


def gone(c, position, start, end, way):
    """Share of the move gone when `position` (held at that day's close) first points its way; 0 if it did already; None if never."""
    p = position.loc[start:end]
    hit = p[p == way]
    if hit.empty:
        return None
    x = np.log(c)
    return float((x[hit.index[0]] - x[start]) / (x[end] - x[start]))


def held(want, every, first):
    """The position after each close when `want` (known at the close) is looked at every `every` days and acted on the next day."""
    look = pd.Series(np.nan, index=want.index)
    look.iloc[first::every] = want.iloc[first::every]
    return look.ffill().shift(1).fillna(0)


def trades(o, c, pos):
    """Each stretch of one position: from the open of its first day to the open of the day after its last."""
    out, start, way = [], None, 0
    for i, p in enumerate(pos.values):
        if p != way:
            if way:
                out.append((pos.index[start], pos.index[i], way, way * (o.iloc[i] / o.iloc[start] - 1)))
            start, way = i, p
    if way:
        out.append((pos.index[start], pos.index[-1], way, way * (c.iloc[-1] / o.iloc[start] - 1)))
    return out


def daily_returns(o, c, pos):
    """Open to open while held, so the entry and exit are at the prices really traded."""
    nxt = o.shift(-1).fillna(c.iloc[-1])
    return pos * (nxt / o - 1)


def worst(r):
    g = (1 + r).cumprod()
    return float((g / g.cummax().clip(lower=1) - 1).min())


def luck(rets, positions, runs=2000):
    """Share of slides that did worse: each position series slid to other dates (all markets by the same number of days, at least 60),
    so it keeps its time in the market, its trade lengths and its direction mix, and loses only its timing."""
    rng = np.random.default_rng(28)
    n = min(len(r) for r in rets)
    R, P = np.column_stack([np.asarray(r)[-n:] for r in rets]), np.column_stack([np.asarray(p)[-n:] for p in positions])
    real = (R * P).mean()
    slid = np.array([(R * np.roll(P, k, axis=0)).mean() for k in rng.integers(60, n - 60, runs)])
    return float((slid < real).mean()), float(real * 252), float(slid.mean() * 252)


def show(label, ts):
    r = np.array([t[3] for t in ts])
    if not len(r):
        print(label, "no trades")
        return
    w, l = r[r > 0], r[r <= 0]
    print(f"{label}: trades {len(r)}, winners {len(w) / len(r):.0%}, average win {w.mean() if len(w) else 0:+.1%}, average loss {l.mean() if len(l) else 0:+.1%}, "
          f"average trade {r.mean():+.2%}, median trade {np.median(r):+.2%}, without the best trade {np.sort(r)[:-1].mean() if len(r) > 1 else 0:+.2%}")


def timing(label, rows):
    got = [x for x in rows if x is not None]
    print(f"{label}: moves {len(rows)}, never in {sum(x is None for x in rows)}, already in {sum(x == 0 for x in got)}, "
          f"median share gone {np.median([1 if x is None else x for x in rows]):.0%} (missed counted as all gone)")


def crypto(load):
    share = {k: [] for k in ("28-day", "today", "55-day alone")}
    for name, pair in (("Bitcoin", "BTCUSDT"), ("Ether", "ETHUSDT")):
        d = cut(load(pair))
        o, c = d["open"].astype(float), d["close"].astype(float)
        r = c / c.shift(28) - 1
        line = r.expanding(365).quantile(2 / 3)
        want = ((r >= line) & line.notna()).astype(int)
        first = line.first_valid_index()
        n0 = c.index.get_loc(first)
        runs = [held(want, 5, n0 + k) for k in range(5)]
        g, b = gate(btc_close(load)).reindex(c.index).ffill(), breaks(c)
        now = ((g > 0) & (b > 0)).astype(int).shift(1).fillna(0)
        alone = (b > 0).astype(int).shift(1).fillna(0)
        print(f"\n== {name}: {first.date()} to {c.index[-1].date()}")
        ms = [m for m in moves(c, np.log(1.4), -np.log(.75), both=False) if m[0] >= first]
        for m in ms:
            g28 = [gone(c, p, *m[:3]) for p in runs]
            g28 = [1 if x is None else x for x in g28]
            a, t = gone(c, alone, *m[:3]), gone(c, now, *m[:3])
            share["28-day"].append(float(np.mean(g28)))
            share["today"].append(t)
            share["55-day alone"].append(a)
            f = lambda x: "never" if x is None else f"{x:.0%}"
            print(f"rise {m[0].date()} to {m[1].date()} {np.exp(m[3]) - 1:+.0%}: gone by entry: 28-day {np.mean(g28):.0%}, 55-day alone {f(a)}, today's {f(t)}")
        allt = [t for p in runs for t in trades(o, c, p)]
        show("28-day rule, all five start days", allt)
        rr = [daily_returns(o, c, p).loc[first:] for p in runs]
        hold = daily_returns(o, c, pd.Series(1, index=c.index)).loc[first:]
        yrs = len(hold) / 365
        print("in the market", f"{np.mean([p.loc[first:].mean() for p in runs]):.0%}", "| a year", f"{np.mean([(1 + x).prod() ** (1 / yrs) - 1 for x in rr]):+.0%}",
              "against holding", f"{(1 + hold).prod() ** (1 / yrs) - 1:+.0%}", "| worst fall", f"{np.mean([worst(x) for x in rr]):.0%}", "against", f"{worst(hold):.0%}",
              "| trades a year", round(len(allt) / 5 / yrs, 1))
        base = daily_returns(o, c, pd.Series(1, index=c.index)).loc[first:]
        print("luck check: did better than", f"{luck([base], [(sum(runs) / 5).loc[first:]])[0]:.0%}", "of the same trades slid to other dates")
        print("by year:", {y: f"{np.mean([(1 + x[x.index.year == y]).prod() - 1 for x in rr]):+.0%} / hold {(1 + hold[hold.index.year == y]).prod() - 1:+.0%}"
                           for y in sorted(set(hold.index.year))})
        if name == "Bitcoin":
            for a, z in (("2018-12-01", "2019-07-31"), ("2020-03-01", "2020-06-30"), ("2021-11-01", "2022-11-30"), ("2023-04-01", "2023-09-30")):
                print(a, "to", z, [f"{t[0].date()}..{t[1].date()} {t[3]:+.1%}" for t in trades(o, c, runs[0]) if t[0] >= pd.Timestamp(a) and t[0] <= pd.Timestamp(z)])
    print()
    for k, v in share.items():
        timing(f"Both coins, {k}", v)


def btc_close(load, _keep={}):
    if "c" not in _keep:
        _keep["c"] = cut(load("BTCUSDT"))["close"].astype(float)
    return _keep["c"]


def commodities(frames):
    rules = ("two of three", "all three")
    slides = {k: ([], []) for k in rules}
    books, tr, share = {k: [] for k in rules}, {k: [] for k in rules}, {k: [] for k in (*rules, "today", "55-day alone")}
    for name, d in frames.items():
        d = cut(d)
        o, c = d["open"].astype(float), d["close"].astype(float)
        s = sum(np.sign(c / c.shift(n) - 1) for n in (21, 63, 252))
        ok = c.shift(252).notna()
        want = {"two of three": np.sign(s).where(ok, 0), "all three": (s / 3).where(ok & (s.abs() == 3), 0)}
        first = ok.idxmax()
        n0 = c.index.get_loc(first)
        vol = np.log(c).diff().std() * np.sqrt(21)
        g, b = gate(c), breaks(c)
        now = b.where((g == b) & (b != 0), 0).shift(1).fillna(0)
        alone = b.shift(1).fillna(0)
        ms = [m for m in moves(c, 4 * vol, 4 * vol) if m[0] >= first]
        for k in rules:
            runs = [held(want[k], 5, n0 + j) for j in range(5)]
            size = (.10 / np.sqrt(252)) / np.log(c).diff().ewm(halflife=60).std().shift(1).clip(lower=.004)
            books[k].append((sum(daily_returns(o, c, p) for p in runs) / 5 * size).loc[first:].rename(name))
            slides[k][0].append((daily_returns(o, c, pd.Series(1, index=c.index)) * size).loc[first:].fillna(0))
            slides[k][1].append((sum(runs) / 5).loc[first:])
            tr[k] += [t for p in runs for t in trades(o, c, p)]
            for m in ms:
                x = [gone(c, p, *m[:3]) for p in runs]
                share[k].append(float(np.mean([1 if v is None else v for v in x])))
        share["today"] += [gone(c, now, *m[:3]) for m in ms]
        share["55-day alone"] += [gone(c, alone, *m[:3]) for m in ms]
        if name in ("CL=F", "NG=F"):
            p = held(want["all three"], 5, n0)
            print(name, "2020-2022, all three:", [f"{t[0].date()}..{t[1].date()} {'long' if t[2] > 0 else 'short'} {t[3]:+.0%}" for t in trades(o, c, p) if 2020 <= t[0].year <= 2022])
    print("markets", len(frames))
    for k in rules:
        print(f"\n== Commodities, {k}")
        show("both ways", tr[k])
        show("long", [t for t in tr[k] if t[2] > 0])
        show("short", [t for t in tr[k] if t[2] < 0])
        b = pd.concat(books[k], axis=1).mean(axis=1)
        y = len(b) / 252
        a, v = b.mean() * 252, b.std() * np.sqrt(252)
        print(f"equal-risk book {b.index[0].date()} to {b.index[-1].date()}: a year {a:+.1%}, swings {v:.1%}, return per unit of risk {a / v:+.2f} (chance range about +/- {2 / np.sqrt(y):.2f}), worst fall {worst(b):.0%}")
        print("by year:", {yr: f"{b[b.index.year == yr].sum():+.1%}" for yr in sorted(set(b.index.year))})
        print("luck check: did better than", f"{luck(*slides[k])[0]:.0%}", "of the same trades slid to other dates")
        print("markets that made money:", sum(x.sum() > 0 for x in books[k]), "of", len(books[k]))
    print()
    for k, v in share.items():
        timing(f"Commodities, {k}", v)


if __name__ == "__main__":
    import os

    import binance_data as bn
    import futures_rolls as fr
    from supabase import create_client

    memo = {}
    load = lambda pair: memo.setdefault(pair, bn.klines(pair, "1d", None))
    crypto(load)
    frames, _state = fr.held(create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]))
    commodities({k: v for k, v in frames.items() if k != "CC=F"})
