"""Two proposed funnels followed through past prices: docs/research/two_funnels_check_2026-12-28.md holds the rules. Percentages and dates only."""
import numpy as np
import pandas as pd

END = pd.Timestamp("2024-10-29")


def cut(df):
    import research_guard

    df = df.copy()
    df.index = pd.DatetimeIndex(pd.to_datetime(df.index, utc=True)).tz_localize(None).normalize()
    df = research_guard.cut(df)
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
    return [m for m in out if both or m[2] == 1]


def gone(c, position, start, end, way):
    """Share of the move gone at the first entry its way AFTER it began; None if it never went in, "in" if it was in already."""
    p = position.loc[start:end]
    if p.iloc[0] == way:
        return "in"
    hit = p[p == way]
    if hit.empty:
        return None
    x = np.log(c)
    return float((x[hit.index[0]] - x[start]) / (x[end] - x[start]))


def caught(logs, pos, spans):
    """Average share of each move caught, less what was lost on the wrong side of it. logs = open-to-open log changes; spans = (first, last, way, size)."""
    p = logs * pos
    t = np.concatenate([[0], np.cumsum(p)])
    return [(t[b] - t[a]) / size for a, b, _way, size in spans]


def spans_of(idx, o, ms):
    x, out = np.log(np.asarray(o)), []
    for start, end, way, _size in ms:
        a, b = idx.get_loc(start), idx.get_loc(end)
        size = abs(x[b] - x[a])
        if size > 0:
            out.append((a, b, way, size))
    return out


def trail(o, c, signal, ranges, width):
    """Today's funnels' exit, simplified: in the day after a signal, out the day after a close more than `width` ranges back from the best close since."""
    pos, way, best = np.zeros(len(c)), 0, 0.0
    cv, rv, sv = c.values, ranges.values, signal.values
    for i in range(len(cv) - 1):
        if way:
            best = max(best, cv[i]) if way > 0 else min(best, cv[i])
            if way * (best - cv[i]) > width * rv[i]:
                way = 0
        if not way and sv[i] and np.isfinite(rv[i]):
            way, best = int(sv[i]), cv[i]
        pos[i + 1] = way
    return pd.Series(pos, index=c.index)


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


def luck(markets, runs=2000):
    """markets: [(rewards per day at full size, position, open-to-open logs, spans)]. The same positions slid to other dates, every market by the same
    count within its own dates. Returns what share of slides made less, what share caught less, and the slides' average catch."""
    rng = np.random.default_rng(28)
    longest = max(len(m[0]) for m in markets)
    score = lambda k: (sum(float((m[0] * np.roll(m[1], k % len(m[1]))).sum()) for m in markets),
                       float(np.mean([x for m in markets for x in caught(m[2], np.roll(m[1], k % len(m[1])), m[3])])))
    real = score(0)
    slid = np.array([score(int(k)) for k in rng.integers(60, longest - 60, runs)])
    return float((slid[:, 0] < real[0]).mean()), real[1], float((slid[:, 1] < real[1]).mean()), float(slid[:, 1].mean())


def show(label, ts):
    r = np.array([t[3] for t in ts])
    if not len(r):
        print(label, "no trades")
        return
    w, l = r[r > 0], r[r <= 0]
    print(f"{label}: trades {len(r)}, winners {len(w) / len(r):.0%}, average win {w.mean() if len(w) else 0:+.1%}, average loss {l.mean() if len(l) else 0:+.1%}, "
          f"average trade {r.mean():+.2%}, median trade {np.median(r):+.2%}, without the best trade {np.sort(r)[:-1].mean() if len(r) > 1 else 0:+.2%}")


def timing(label, rows, starts=1):
    late = [x for x in rows if isinstance(x, float)]
    n = len(rows)
    print(f"{label}: moves {n / starts:.0f}; already in {sum(x == 'in' for x in rows) / n:.0%}, never in {sum(x is None for x in rows) / n:.0%}, "
          f"went in during {len(late) / n:.0%}, then {np.median(late) if late else float('nan'):.0%} of it had gone (median)")


def verdict(label, made, catch, catch_luck, slid):
    print(f"{label}: caught {catch:+.0%} of a move on average (slid {slid:+.0%}); made more than {made:.0%} of the slides, caught more than {catch_luck:.0%} of them")


def ranges_of(d, n=14):
    c = d["close"].astype(float)
    r = pd.concat([d["high"] - d["low"], (d["high"] - c.shift()).abs(), (d["low"] - c.shift()).abs()], axis=1).max(axis=1)
    return r.astype(float).ewm(alpha=1 / n, min_periods=n).mean()


def deepest(o, c, ts):
    """The worst point inside each trade, from its entry, at closes."""
    return min((float((t[2] * (c.loc[t[0]:t[1]] / o.loc[t[0]] - 1)).min()) for t in ts), default=0.0)


def crypto(load):
    share, joint = {k: [] for k in ("28-day", "today", "55-day alone")}, {"28-day": [], "today": [], "55-day alone": []}
    btc = cut(load("BTCUSDT"))["close"].astype(float)
    for name, pair in (("Bitcoin", "BTCUSDT"), ("Ether", "ETHUSDT")):
        d = cut(load(pair))
        o, c = d["open"].astype(float), d["close"].astype(float)
        r = c / c.shift(28) - 1
        line = r.expanding(365).quantile(2 / 3)
        want = ((r >= line) & line.notna()).astype(int)
        first = line.first_valid_index()
        n0 = c.index.get_loc(first)
        runs = [held(want, 5, n0 + k) for k in range(5)]
        g, b = gate(btc).reindex(c.index).ffill(), breaks(c)
        rng_ = ranges_of(d)
        now = trail(o, c, ((g > 0) & (b > 0)).astype(int), rng_, 3)
        alone = trail(o, c, (b > 0).astype(int), rng_, 3)
        print(f"\n== {name}: {first.date()} to {c.index[-1].date()}")
        ms = [m for m in moves(c, np.log(1.4), -np.log(.75), both=False) if m[0] >= first]
        f = lambda x: "never" if x is None else "already in" if x == "in" else f"{x:.0%}"
        for m in ms:
            g28 = [gone(c, p, *m[:3]) for p in runs]
            a, t = gone(c, alone, *m[:3]), gone(c, now, *m[:3])
            share["28-day"] += g28
            share["today"].append(t)
            share["55-day alone"].append(a)
            print(f"rise {m[0].date()} to {m[1].date()} {np.exp(m[3]) - 1:+.0%}: gone by entry: 28-day {[f(x) for x in g28]}, 55-day alone {f(a)}, today's {f(t)}")
        live = slice(first, None)
        base, logs = daily_returns(o, c, pd.Series(1, index=c.index)).loc[live], np.log(o.shift(-1).fillna(c.iloc[-1]) / o).loc[live].values
        sp = spans_of(c.loc[live].index, o.loc[live], ms)
        hold, yrs = base, len(base) / 365
        joint["28-day"].append((base.values, (sum(runs) / 5).loc[live].values, logs, sp))
        joint["today"].append((base.values, now.loc[live].values, logs, sp))
        joint["55-day alone"].append((base.values, alone.loc[live].values, logs, sp))
        for label, ps in (("28-day rule", runs), ("Today's breakout", [now]), ("Breakout without the 10-month check", [alone])):
            ts = [[t for t in trades(o, c, p) if t[0] >= first] for p in ps]
            show(f"{label} ({len(ps)} start days pooled, about {sum(map(len, ts)) / len(ps):.0f} trades each)", [t for x in ts for t in x])
            rr = [daily_returns(o, c, p).loc[live] for p in ps]
            print("   in the market", f"{np.mean([abs(p.loc[live]).mean() for p in ps]):.0%}", "| a year", f"{np.mean([(1 + x).prod() ** (1 / yrs) - 1 for x in rr]):+.0%}",
                  "against holding", f"{(1 + hold).prod() ** (1 / yrs) - 1:+.0%}", "| worst fall", f"{np.mean([worst(x) for x in rr]):.0%}", "against", f"{worst(hold):.0%}",
                  "| trades a year", round(sum(map(len, ts)) / len(ps) / yrs, 1), "| worst point inside a trade", f"{min(deepest(o, c, x) for x in ts):.0%}")
            print("   by year:", {y: f"{np.mean([(1 + x[x.index.year == y]).prod() - 1 for x in rr]):+.0%} / hold {(1 + hold[hold.index.year == y]).prod() - 1:+.0%}"
                                  for y in sorted(set(hold.index.year))})
        if name == "Bitcoin":
            for a, z in (("2018-12-01", "2019-07-31"), ("2020-03-01", "2020-06-30"), ("2021-11-01", "2022-11-30"), ("2023-04-01", "2023-09-30")):
                print(a, "to", z, [f"{t[0].date()}..{t[1].date()} {t[3]:+.1%}" for t in trades(o, c, runs[0]) if pd.Timestamp(a) <= t[0] <= pd.Timestamp(z)])
    print()
    for k, v in share.items():
        timing(f"Both coins, {k}", v, 5 if k == "28-day" else 1)
    for k, v in joint.items():
        verdict(f"Both coins, {k}", *luck(v))


def commodities(frames):
    rules = ("two of three", "all three", "today")
    books, tr, share, joint = ({k: [] for k in rules} for _ in range(4))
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
        now = trail(o, c, b.where((g == b) & (b != 0) & ok, 0), ranges_of(d), 3 * np.sqrt(5))       # 3 weekly ranges
        ms = [m for m in moves(c, 4 * vol, 4 * vol) if m[0] >= first]
        live = slice(first, None)
        size = (.10 / np.sqrt(252)) / np.log(c).diff().ewm(halflife=60).std().shift(1).clip(lower=.004)
        reward = (daily_returns(o, c, pd.Series(1, index=c.index)) * size).loc[live].fillna(0)
        logs, sp = np.log(o.shift(-1).fillna(c.iloc[-1]) / o).loc[live].values, spans_of(c.loc[live].index, o.loc[live], ms)
        for k in rules:
            runs = [held(want[k], 5, n0 + j) for j in range(5)] if k in want else [now]
            p = (sum(runs) / len(runs)).loc[live]
            books[k].append((reward * p).rename(name))
            joint[k].append((reward.values, p.values, logs, sp))
            tr[k] += [t for q in runs for t in trades(o, c, q) if t[0] >= first]
            share[k] += [gone(c, q, *m[:3]) for m in ms for q in runs]
        if name in ("CL=F", "NG=F"):
            p = held(want["two of three"], 5, n0)
            print(name, "2020-2022, two of three:", [f"{t[0].date()}..{t[1].date()} {'long' if t[2] > 0 else 'short'} {t[3]:+.0%}" for t in trades(o, c, p) if 2020 <= t[0].year <= 2022])
    print("markets", len(frames))
    for k in rules:
        n = 1 if k == "today" else 5
        print(f"\n== Commodities, {k} ({n} start days pooled, about {len(tr[k]) / n:.0f} trades each)")
        show("both ways", tr[k])
        show("long", [t for t in tr[k] if t[2] > 0])
        show("short", [t for t in tr[k] if t[2] < 0])
        every = pd.concat(books[k], axis=1)
        b = every.sum(axis=1) / len(books[k])                    # a market that isn't trading that day counts as nothing
        b = b[b.index >= every.dropna(how="all").index[0]]
        y = len(b) / 252
        a, v = b.mean() * 252, b.std() * np.sqrt(252)
        print(f"equal-risk book {b.index[0].date()} to {b.index[-1].date()}: a year {a:+.1%}, swings {v:.1%}, return per unit of risk {a / v:+.2f} (chance range about +/- {2 / np.sqrt(y):.2f}), worst fall {worst(b):.0%}")
        print("by year:", {yr: f"{b[b.index.year == yr].sum():+.1%}" for yr in sorted(set(b.index.year))})
        print("markets that made money:", sum(x.sum() > 0 for x in books[k]), "of", len(books[k]))
    print()
    for k in rules:
        timing(f"Commodities, {k}", share[k], 1 if k == "today" else 5)
    for k in rules:
        verdict(f"Commodities, {k}", *luck(joint[k]))


if __name__ == "__main__":
    import os

    import binance_data as bn
    import futures_rolls as fr
    from supabase import create_client

    memo = {}
    load = lambda pair: memo.setdefault(pair, bn.klines(pair, "1D", None))
    crypto(load)
    frames, states = fr.held(create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]))
    clean = {k: v[pd.DatetimeIndex(v.index).tz_localize(None) >= pd.Timestamp(states[k]["clean_from"])] for k, v in frames.items() if k != "CC=F"}
    print("\nclean from:", {k: str(states[k]["clean_from"])[:10] for k in clean})
    commodities({k: v for k, v in clean.items() if (pd.DatetimeIndex(v.index).tz_localize(None) <= END).sum() > 700})
