"""
Frozen Binance candles for research (12 Dec 2026; docs/research/brief_trend_funnel_sets_2026-12-12.md).

- `fetch_frozen` downloads 1D, 12h, 4h and 1h candles for a list of coins from Binance's public market-data mirror,
  with endTime set in EVERY request to the last moment before the hold-out (29 Oct 2024 23:59:59.999 UTC), so no
  hold-out candle is ever fetched. Files are gzip CSV with a manifest (hashes, rows, first candle, pair per coin).
- `FrozenBinanceCandles` reads them for research replays (signal_library.replay.ReplayRun in RESEARCH mode): rows on or
  after the hold-out start are dropped on read, before anything is returned, and every file read is recorded with its
  hash, as FrozenDailyCandles does for the daily research cache. It lives outside signal_library, so no certified file
  changes.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import time
from pathlib import Path

import pandas as pd

from research_guard import HOLDOUT_FROM

INTERVALS = {"1D": "1d", "12h": "12h", "4h": "4h", "1h": "1h"}
STEP_MS = {"1D": 86_400_000, "12h": 43_200_000, "4h": 14_400_000, "1h": 3_600_000}
START = pd.Timestamp("2020-06-01", tz="UTC")                   # warm-up before the 2021 check (EMA 50 daily, WaveTrend)
END_MS = int(pd.Timestamp(HOLDOUT_FROM, tz="UTC").timestamp() * 1000) - 1   # 29 Oct 2024 23:59:59.999 UTC
BASE = "https://data-api.binance.vision"
CUT_RULE = ("downloaded with endTime 2024-10-29 23:59:59.999 UTC in every request; on read, rows starting on or after "
            "2024-10-30 are dropped before the data is returned")


def _get(path: str, params: dict):
    import requests

    for attempt in range(5):
        r = requests.get(BASE + path, params=params, timeout=30,
                         headers={"User-Agent": "AngstromSignals/1.0 (market research)"})
        if r.status_code in (418, 429):
            time.sleep(2 + 5 * attempt)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"Binance kept refusing {path}")


def klines_until_holdout(pair: str, timeframe: str, get=_get) -> pd.DataFrame:
    """Every candle of `pair` from START to the hold-out start, never past it (endTime in every request)."""
    step = STEP_MS[timeframe]
    since = int(START.timestamp() * 1000)
    rows: list = []
    while since <= END_MS:
        part = get("/api/v3/klines", {"symbol": pair, "interval": INTERVALS[timeframe], "startTime": since,
                                      "endTime": END_MS, "limit": 1000})
        if not part:
            break
        rows.extend(part)
        if len(part) < 1000:
            break
        since = int(part[-1][0]) + step
    frame = pd.DataFrame({
        "open": [float(r[1]) for r in rows], "high": [float(r[2]) for r in rows], "low": [float(r[3]) for r in rows],
        "close": [float(r[4]) for r in rows], "volume": [float(r[7]) for r in rows],
    }, index=pd.to_datetime([int(r[0]) for r in rows], unit="ms", utc=True))
    frame.index.name = "start"
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    # a candle must also END before the hold-out: drop any whose close falls after it
    return frame[frame.index + pd.Timedelta(milliseconds=step) <= pd.Timestamp(HOLDOUT_FROM, tz="UTC")]


def fetch_frozen(coins: dict[str, str], out_dir, log=print, get=_get) -> dict:
    """coins: {coin id: Binance pair}. Writes <out_dir>/<pair>_<tf>.csv.gz and manifest.json; returns the manifest."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"downloaded_at": pd.Timestamp.now(tz="UTC").isoformat(), "end_ms": END_MS, "start": START.isoformat(),
                "cut_rule": CUT_RULE, "coins": {}, "files": {}}
    for coin, pair in coins.items():
        got = {}
        for tf in INTERVALS:
            try:
                frame = klines_until_holdout(pair, tf, get)
            except Exception as exc:
                log(f"{pair} {tf}: failed ({str(exc)[:80]})")
                continue
            if frame.empty:
                continue
            assert frame.index.max() < pd.Timestamp(HOLDOUT_FROM, tz="UTC")
            buf = io.BytesIO()
            with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
                gz.write(frame.to_csv().encode())
            data = buf.getvalue()
            name = f"{pair}_{tf}.csv.gz"
            (out / name).write_bytes(data)
            manifest["files"][f"{pair}|{tf}"] = {"file": name, "sha256": hashlib.sha256(data).hexdigest(),
                                                 "rows": int(len(frame)), "first": frame.index[0].isoformat(),
                                                 "last": frame.index[-1].isoformat()}
            got[tf] = len(frame)
        if got:
            manifest["coins"][coin] = pair
        log(f"{coin} ({pair}): " + ", ".join(f"{tf} {n}" for tf, n in got.items()))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    return manifest


class FrozenBinanceCandles:
    """Research candles from the frozen Binance set. Asset ids are crypto coin ids (the funnel pool's ids)."""

    research_dataset = True

    def __init__(self, folder, *, location: str | None = None, reports_commit: str | None = None):
        self.folder = Path(folder)
        raw = (self.folder / "manifest.json").read_bytes()
        self.manifest = json.loads(raw)
        self.dataset = {"name": "frozen Binance candles (development data)",
                        "location": location or "reports branch: data/binance_frozen",
                        "reports_commit": reports_commit, "manifest_sha256": hashlib.sha256(raw).hexdigest(),
                        "downloaded_at": self.manifest.get("downloaded_at"), "cut_rule": CUT_RULE, "files_read": {}}
        self._cache: dict = {}

    def first_candle(self, coin: str, timeframe: str = "1D") -> pd.Timestamp | None:
        info = self.manifest["files"].get(f"{self.manifest['coins'].get(coin)}|{timeframe}")
        return pd.Timestamp(info["first"]) if info else None

    def _read(self, pair: str, tf: str) -> pd.DataFrame | None:
        key = (pair, tf)
        if key not in self._cache:
            info = self.manifest["files"].get(f"{pair}|{tf}")
            if not info:
                self._cache[key] = None
                return None
            data = (self.folder / info["file"]).read_bytes()
            with gzip.open(io.BytesIO(data), "rt") as fh:
                frame = pd.read_csv(fh, index_col="start", parse_dates=["start"])
            frame.index = pd.DatetimeIndex(frame.index).tz_convert("UTC") if frame.index.tz else \
                pd.DatetimeIndex(frame.index).tz_localize("UTC")
            frame = frame.loc[frame.index < pd.Timestamp(HOLDOUT_FROM, tz="UTC")]     # hold-out rows dropped on read
            frame = frame[["open", "high", "low", "close", "volume"]].astype(float).sort_index()
            self.dataset["files_read"][info["file"]] = {"sha256": hashlib.sha256(data).hexdigest(),
                                                        "rows_kept": int(len(frame))}
            self._cache[key] = frame
        return self._cache[key]

    def __call__(self, kind: str, asset_id: str, timeframe: str):
        from signal_library.replay import RECONSTRUCTED, CandleHistory

        if kind != "crypto":
            return {"error": "The frozen Binance set holds crypto only."}
        pair = self.manifest["coins"].get(asset_id)
        if not pair:
            return {"error": f"{asset_id} is not in the frozen Binance set."}
        if timeframe == "1W":
            import chart_data

            daily = self._read(pair, "1D")
            raw = chart_data.group_weekly(daily) if daily is not None and len(daily) else None
        elif timeframe in INTERVALS:
            raw = self._read(pair, timeframe)
        else:
            return {"error": f"The frozen Binance set has no {timeframe} candles."}
        if raw is None or raw.empty:
            return {"error": f"No {timeframe} candles for {asset_id} before the hold-out."}
        source = {"provider": "frozen Binance candles (downloaded once, ending before the hold-out)",
                  "quality": RECONSTRUCTED, "limitations": [], "pair": pair}
        return CandleHistory(raw, timeframe, "crypto", None, source)


def research_run(folder, **kwargs):
    from signal_library.replay import RESEARCH, ReplayRun

    candles = FrozenBinanceCandles(folder)
    return ReplayRun(RESEARCH, candles, dataset=candles.dataset, **kwargs)


def main() -> int:
    """Download the set for today's crypto pool (crypto_universe, included coins with a Binance pair)."""
    import os

    from supabase import create_client

    db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    rows = (db.table("crypto_universe").select("coin_id, pair, rank").eq("included", True).order("rank")
            .execute().data or [])
    coins = {r["coin_id"]: r["pair"] for r in rows if r.get("pair")}
    print(f"{len(coins)} coins with a Binance pair")
    m = fetch_frozen(coins, os.environ.get("OUT", "out/binance_frozen"))
    print(f"done: {len(m['coins'])} coins, {len(m['files'])} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
