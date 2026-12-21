"""
Research prices for the Set tests (plan: docs/research/set_tests_plan_2026-12-21.md, section 6).

Builds one daily and one hourly price history per coin of the frozen research coin list (coin_list.json, 19 Dec 2026,
sha256 c0fa1524...), from Binance's public archive, following each coin's price schedule: from each segment's first
day, that pair's candles, prices multiplied by the segment's ratio (renames and redenominations), base volume divided
by it; the dollar volume (quote_volume) is kept as it is. Nothing on or after the hold-out start (30 Oct 2024) is read:
research_coin_list.klines cuts every file as it is read and never downloads the hold-out's days.

Hourly candles start in January 2021 (the 4-hour and 1-hour claims' development years are 2021-22 and their
confirmation window 2023 to 29 Oct 2024; plan v2.1, section d).

Run in GitHub Actions (the archive isn't reachable from the build sandbox):
    python research_prices.py COIN_LIST_JSON OUT_DIR
Writes OUT_DIR/1d/<COIN>.csv.gz, OUT_DIR/1h/<COIN>.csv.gz and OUT_DIR/manifest.json (the coin list's sha256, each
file's rows, first and last time). Counts only in the log.
"""

from __future__ import annotations

import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

import research_coin_list as rcl
from research_guard import HOLDOUT_FROM, cut

FROZEN_SHA = "c0fa152438cd5f707b10f6a2ec334da7fb7fd3705bf83e8ac8b3079e4c52b3b3"
HOURLY_FROM = pd.Timestamp("2021-01-01", tz="UTC")
COLUMNS = ["open", "high", "low", "close", "volume", "quote_volume", "trades"]


def months_between(start: pd.Timestamp, end: pd.Timestamp) -> list[str]:
    """Calendar months from start's to end's (both inclusive), as YYYY-MM, never past the hold-out's month."""
    end = min(end, pd.Timestamp(HOLDOUT_FROM, tz="UTC") - pd.Timedelta(days=1))
    if end < start:
        return []
    return [m.strftime("%Y-%m") for m in pd.period_range(start.tz_convert(None), end.tz_convert(None), freq="M")]


def schedule(coin: dict) -> list[tuple[str, float, pd.Timestamp, pd.Timestamp]]:
    """(pair, ratio, from, to) for each segment: to is the day before the next segment starts, or the coin's last day."""
    segs = coin["segments"]
    last = pd.Timestamp(coin["last_day"], tz="UTC") + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
    out = []
    for i, s in enumerate(segs):
        start = pd.Timestamp(s["from"], tz="UTC")
        end = pd.Timestamp(segs[i + 1]["from"], tz="UTC") - pd.Timedelta(seconds=1) if i + 1 < len(segs) else last
        out.append((s["pair"], float(s["ratio"]), start, end))
    return out


def adjusted(frame: pd.DataFrame, ratio: float) -> pd.DataFrame:
    """A segment's candles in the coin's units: prices x ratio, base volume / ratio, dollar volume unchanged."""
    f = frame.copy()
    for c in ("open", "high", "low", "close"):
        f[c] = f[c] * ratio
    f["volume"] = f["volume"] / ratio
    return f


def history(coin: dict, interval: str, fetch=rcl.klines, start_floor: pd.Timestamp | None = None) -> pd.DataFrame:
    """The coin's joined, adjusted candles for one interval ("1d" or "1h"), cut before the hold-out."""
    parts = []
    for pair, ratio, start, end in schedule(coin):
        if start_floor is not None:
            start = max(start, start_floor)
        months = months_between(start, end)
        if not months:
            continue
        raw = fetch(pair, interval, months)
        if raw is None or raw.empty:
            continue
        raw = raw[(raw.index >= start) & (raw.index <= end)]
        parts.append(adjusted(raw[COLUMNS], ratio))
    if not parts:
        return pd.DataFrame(columns=COLUMNS)
    out = pd.concat(parts).sort_index()
    out = out[~out.index.duplicated(keep="last")]
    return cut(out)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(frame: pd.DataFrame, path: Path, fmt: str) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    if frame.empty:
        return {"rows": 0}                                 # e.g. a coin delisted before hourly candles start
    f = frame.copy()
    f.index = f.index.tz_convert(None).strftime(fmt)
    f.index.name = "time"
    f.to_csv(path, compression="gzip", float_format="%.10g")
    if frame.empty:
        return {"rows": 0}
    return {"rows": int(len(frame)), "first": str(frame.index[0])[:16], "last": str(frame.index[-1])[:16]}


def main(list_path: str, out_dir: str) -> int:
    src = Path(list_path)
    got = sha256(src)
    if got != FROZEN_SHA:
        print(f"coin list sha256 {got[:12]}... is not the frozen list {FROZEN_SHA[:12]}...: stopped")
        return 2
    coins = json.loads(src.read_text())["coins"]
    out = Path(out_dir)
    manifest = {"coin_list_sha256": got, "holdout_from": str(HOLDOUT_FROM)[:10], "hourly_from": "2021-01-01",
                "source": "data.binance.vision spot monthly klines, joined by the coin list's segments", "files": {}}

    def one(name):
        c = coins[name]
        d = history(c, "1d")
        h = history(c, "1h", start_floor=HOURLY_FROM)
        return name, write(d, out / "1d" / f"{name}.csv.gz", "%Y-%m-%d"), write(h, out / "1h" / f"{name}.csv.gz",
                                                                                "%Y-%m-%d %H:%M")

    with ThreadPoolExecutor(8) as pool:
        for name, d, h in pool.map(one, sorted(coins)):
            manifest["files"][name] = {"1d": d, "1h": h}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    n_d = sum(1 for v in manifest["files"].values() if v["1d"]["rows"])
    n_h = sum(1 for v in manifest["files"].values() if v["1h"]["rows"])
    print(f"{len(coins)} coins: {n_d} with daily candles, {n_h} with hourly candles (from 2021)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "out/research_prices"))
