"""⚡ What followed the fast funnels on hourly history (7 Dec 2026): the test behind the Breakout, Capitulation bounce
and Fast trend pullback funnels' descriptions (the flush funnel's is sweep_study.py).

Saved hourly candles of the 30 most traded coins (reports branch data/prices_1h, Jan 2021 to 29 Oct 2024, before the
protected hold-out), with 4-hour candles built from them. Every hour, as the funnel job would: stage 1 is the provided
Set's answer at the last closed 4-hour candle, stage 2 its answer at the hour's close. We have no saved 15-minute
history, so stage 3 is read on the 1-hour candles instead (the same Set, 15-minute members moved to 1 hour): a stand-in,
said so in the results. An entry is the first hour every stage says Yes after a day without one; its price change
after 6, 12, 24 and 48 hours (the funnel's way: up for ▲, down for ▼) is compared with every coin-hour in the same
period. A description of what followed in this sample, not a forecast.

    python fast_study.py run <prices_1h dir> <out dir> <shard>/<shards>
    python fast_study.py summary <out dir>
"""
from __future__ import annotations

import io
import json
import statistics as st
import sys
import time
from pathlib import Path

import pandas as pd

KINDS = ("breakout", "capitulation", "pullback")
HORIZONS = (6, 12, 24, 48)
GAP_HOURS = 24
KEEP = 500                 # candles each check sees (the app's charts load a few hundred)
START = pd.Timestamp("2021-03-01", tz="UTC")
HOLDOUT = pd.Timestamp("2024-10-30", tz="UTC")


def _raw(path: Path) -> pd.DataFrame:
    raw = pd.read_csv(path, compression="gzip", parse_dates=["time"], index_col="time")
    raw.index = raw.index.tz_localize("UTC") if raw.index.tz is None else raw.index
    return raw[raw.index < HOLDOUT].astype(float)


def _proxy(doc: dict) -> dict:
    """The stage-3 Set read on 1-hour candles (no saved 15-minute history)."""
    return json.loads(json.dumps(doc).replace('"timeframe": "15m"', '"timeframe": "1h"'))


def coin_events(path: Path) -> tuple[dict, dict]:
    """{funnel: [events]} and {horizon: [baseline changes]} for one coin."""
    import funnel_templates as ft
    import prism
    import signal_groups as sg
    from scoring import calculate_indicators
    from signal_library import DataContext

    raw = _raw(path)
    h1 = calculate_indicators(raw)
    h4 = calculate_indicators(raw.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last",
                                                      "volume": "sum"}).dropna())
    ends1 = h1.index + pd.Timedelta(hours=1)
    ends4 = h4.index + pd.Timedelta(hours=4)
    close = h1["close"]

    def ctx_at(t):
        f1 = h1[ends1 <= t].iloc[-KEEP:].assign(forming=False)
        f4 = h4[ends4 <= t].iloc[-KEEP:].assign(forming=False)
        got = {"1h": {"frame": f1, "session": None, "source": "saved"}, "4h": {"frame": f4, "session": None, "source": "saved"}}
        return DataContext("crypto", path.name.split("-")[0].lower(), now=t + pd.Timedelta(minutes=5),
                           candle_loader=lambda k, a, tf: got.get(tf) or {"error": f"no saved {tf}"})

    def yes(doc, t):
        try:
            return prism.row("", sg.evaluate_set(doc, ctx_at(t)), "")["answer"] == "yes"
        except Exception:
            return False

    hours = [t for t in ends1 if t >= START]
    out: dict = {}
    for kind in KINDS:
        for d in ("long", "short"):
            s1, s2, s3 = ft.fast_set(kind, 1, d), ft.fast_set(kind, 2, d), _proxy(ft.fast_set(kind, 3, d))
            tf1 = ft.FAST_TIMEFRAMES[kind][0]
            step = pd.Timedelta(hours=4 if tf1 == "4h" else 1)
            last1, ans1 = None, False
            events, last_two, last_three = [], None, None
            for t in hours:
                if last1 is None or t - last1 >= step and (t.hour % 4 == 0 if tf1 == "4h" else True):
                    ans1, last1 = yes(s1, t), t
                if not ans1 or not yes(s2, t):
                    continue
                i = h1.index.get_loc(t - pd.Timedelta(hours=1))
                after = {h: (float(close.iloc[i + h] / close.iloc[i] - 1) * 100 if i + h < len(close) else None)
                         for h in HORIZONS}
                if last_two is None or t - last_two >= pd.Timedelta(hours=GAP_HOURS):
                    events.append({"t": t.isoformat(), "stages": 2, **{f"after_{h}h": v for h, v in after.items()}})
                last_two = t
                if yes(s3, t):
                    if last_three is None or t - last_three >= pd.Timedelta(hours=GAP_HOURS):
                        events.append({"t": t.isoformat(), "stages": 3, **{f"after_{h}h": v for h, v in after.items()}})
                    last_three = t
            out[f"{kind}_{d}"] = events
    base = {}
    for h in HORIZONS:
        c = close[close.index + pd.Timedelta(hours=1) >= START]
        base[h] = [round(float(x), 4) for x in ((c.shift(-h) / c - 1) * 100).dropna().iloc[::6]]   # every 6th hour
    return out, base


def run(prices: str, out: str, shard: str) -> int:
    i, n = (int(x) for x in shard.split("/"))
    files = sorted(Path(prices).glob("*.csv.gz"))
    Path(out).mkdir(parents=True, exist_ok=True)
    for j, path in enumerate(files):
        if j % n != i:
            continue
        t0 = time.time()
        events, base = coin_events(path)
        (Path(out) / f"{path.name[:-7]}.json").write_text(json.dumps({"events": events, "base": base}))
        print(f"{path.name[:-7]}: {sum(len(v) for v in events.values())} entries in {time.time() - t0:.0f}s", flush=True)
    return 0


def _line(rows: list[dict], h: int, up: bool, base: float) -> str:
    vals = [r[f"after_{h}h"] for r in rows if r.get(f"after_{h}h") is not None]
    if not vals:
        return "–"
    signed = [v if up else -v for v in vals]
    right = sum(1 for v in signed if v > 0) / len(signed)
    edge = st.mean(signed) - (base if up else -base)
    return f"{st.mean(signed):+.2f}% ({edge:+.2f} vs usual) · {right:.0%} right way · n={len(vals)}"


def summary(out: str) -> int:
    import funnel_templates as ft

    parts = [json.loads(p.read_text()) for p in sorted(Path(out).glob("*.json")) if p.name != "summary.json"]
    base = {h: st.mean([x for p in parts for x in p["base"][str(h)]]) for h in HORIZONS}
    lines = ["# What followed the fast funnels", "",
             f"{len(parts)} coins, hourly, 1 Mar 2021 to 29 Oct 2024 (UTC), before the protected hold-out. Stage 1 on "
             "4-hour candles built from the hourly ones, stage 2 on 1-hour; stage 3 has no saved 15-minute history, so "
             "it is read on 1-hour candles instead (a stand-in). Entry: the first hour every stage says Yes after a day "
             "without one. Each row: the average price change the funnel's way, against the usual change of a coin-hour "
             "over the same span, how often it went the funnel's way, and the number of entries. A description of this "
             "sample, not a forecast.", "",
             "Usual change of a coin-hour: " + ", ".join(f"{h}h {base[h]:+.2f}%" for h in HORIZONS), ""]
    result = {"base": base, "funnels": {}}
    for kind in KINDS:
        for d in ("long", "short"):
            key = f"{kind}_{d}"
            name = f"{ft.FAST_NAMES[kind][0 if d == 'long' else 1]} {'▲' if d == 'long' else '▼'}"
            lines += [f"## {name}", "", "| Stages | " + " | ".join(f"{h}h after" for h in HORIZONS) + " |",
                      "|---|" + "---|" * len(HORIZONS)]
            result["funnels"][key] = {}
            for stages, label in ((2, "4-hour and 1-hour"), (3, "all three (15-minute read on 1-hour)")):
                rows = [e for p in parts for e in p["events"][key] if e["stages"] == stages]
                lines.append(f"| {label} | " + " | ".join(_line(rows, h, d == "long", base[h]) for h in HORIZONS) + " |")
                up = d == "long"
                sig = {h: [(e[f"after_{h}h"] if up else -e[f"after_{h}h"]) for e in rows if e.get(f"after_{h}h") is not None]
                       for h in HORIZONS}
                result["funnels"][key][str(stages)] = {
                    str(h): {"n": len(v), "mean": round(st.mean(v), 3) if v else None,
                             "edge": round(st.mean(v) - (base[h] if up else -base[h]), 3) if v else None,
                             "right": round(sum(1 for x in v if x > 0) / len(v), 3) if v else None}
                    for h, v in sig.items()}
            lines.append("")
    (Path(out) / "fast_study.md").write_text("\n".join(lines), encoding="utf-8")
    (Path(out) / "summary.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["run"] and len(a) == 4:
        raise SystemExit(run(a[1], a[2], a[3]))
    if a[:1] == ["summary"] and len(a) == 2:
        raise SystemExit(summary(a[1]))
    print(__doc__)
    raise SystemExit(2)
