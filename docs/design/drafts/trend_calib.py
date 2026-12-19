"""Is Trend's scaling the same on 1h and 4h as on daily? Saved crypto hourly history (reports branch), cut before the
hold-out (2024-10-30). Prints, per timeframe, the share of Bullish (>= 0.3), Bearish (<= -0.3) and Neutral, and the
quantiles of |score| and of each part. Scratch only."""
import glob
import json
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/claude/angstrom_signals_mvp")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import scoring  # noqa: E402
import signals_v2 as v2  # noqa: E402

HOLDOUT = pd.Timestamp("2024-10-30", tz="UTC")
DIR = "/tmp/claude-0/-home-claude/fbe68486-e513-52ac-8d7e-c043ff0245f5/scratchpad/h1/data/prices_1h/"
RULE = {"1h": None, "4h": "4h", "1D": "1D"}
STEP = {"1h": 3, "4h": 1, "1D": 1}


import research_guard  # noqa: E402

START = pd.Timestamp("2022-01-01", tz="UTC")     # the same dates on every timeframe (after every warm-up)


def load(path):
    d = pd.read_csv(path)
    d["time"] = pd.to_datetime(d["time"], utc=True)
    d = research_guard.cut(d.set_index("time").sort_index())
    return d[["open", "high", "low", "close", "volume"]].astype(float)


def frames(h):
    out = {"1h": h}
    for tf in ("4h", "1D"):
        out[tf] = h.resample(RULE[tf], label="left", closed="left").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    return out


def scores(frame, step):
    f = scoring.calculate_indicators(frame.copy())
    rows = []
    for i in range(250, len(f), step):
        if f.index[i] < START:
            continue
        r = f.iloc[i]
        parts = [v2.component_moving_averages(r, f)[0], v2.component_ichimoku(r, f)[0], v2.component_macd(r, f)[0]]
        parts = [max(-1, min(1, p)) for p in parts if p is not None]
        if len(parts) == 3:
            rows.append(parts + [sum(parts) / 3])
    return np.array(rows)


if __name__ == "__main__":
    res = {tf: [] for tf in RULE}
    for path in sorted(glob.glob(DIR + "*.csv.gz")):
        fr = frames(load(path))
        for tf, f in fr.items():
            if len(f) > 400:
                res[tf].append(scores(f, STEP[tf]))
        print("done", path.split("/")[-1], file=sys.stderr)
    out = {}
    for tf, parts in res.items():
        a = np.vstack([p for p in parts if len(p)])
        s = a[:, 3]
        q = lambda x: [round(float(v), 3) for v in np.quantile(np.abs(x), [0.25, 0.5, 0.75, 0.9])]  # noqa: E731
        out[tf] = {"n": int(len(s)), "bullish": round(float((s >= 0.3).mean()) * 100, 1),
                   "bearish": round(float((s <= -0.3).mean()) * 100, 1),
                   "abs_score_q25_50_75_90": q(s), "ma": q(a[:, 0]), "ichimoku": q(a[:, 1]), "macd": q(a[:, 2])}
        print(tf, json.dumps(out[tf]))
    json.dump(out, open(DIR + "../../../trend_calib2.json", "w"), indent=1)
