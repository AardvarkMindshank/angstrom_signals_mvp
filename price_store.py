"""Saved daily prices for every asset the funnels cover (data review step 6; ops/data_map.json "prices-all").

One private file per market in Supabase storage, written once a night, so a funnel check reads one file instead of asking
Yahoo for about 500 histories. Shares first (25 Dec 2026): equity_universe.py already downloaded 5 years of every S&P 500
share each weekday night and threw them away; now they are kept.

  prices/daily/equity-<id>.csv.gz   asset, day, open, high, low, close as traded (splits applied, dividends not), adj_close,
                                volume; finished sessions only
  prices/daily/equity.json          which file, made_at, last (the newest finished session), and per asset its newest day and how many

Each night is a new file, and the list, written last, says which one to read: a save that stops half way leaves the
earlier night in place, and the next one simply works. The bucket is
private: Yahoo's prices are not ours to publish. A night that fails keeps the file it had, and an asset that fails keeps
its own earlier days; both show as older days in the list, which readers and the daily check look at.
"""
from __future__ import annotations

import gzip
import io
import json
import math
import threading
from datetime import date, datetime, timedelta, timezone

import pandas as pd

BUCKET = "prices"
PRICES = ["open", "high", "low", "close"]
COLUMNS = [*PRICES, "adj_close", "volume"]
YEARS = 10                # weekly readings need up to 500 candles; the lists and gates still say how many days they saw
ENOUGH = 0.98             # share of a market's assets that must hold a session for the market to count as current
BENCHMARKS = {"equity": ("SPY",)}


def _file(market: str, digest: str) -> str:
    return f"daily/{market}-{digest}.csv.gz"


def _list(market: str) -> str:
    return f"daily/{market}.json"


def finished(kind: str = "Stock", now: datetime | None = None) -> date:
    from price_health import last_finished

    return last_finished(kind, now or datetime.now(timezone.utc))


# ---- writing

def bars_of(raw: pd.DataFrame | None, last: date) -> pd.DataFrame:
    """One asset's rows for the file from Yahoo's unadjusted answer (Open, High, Low, Close, Adj Close, Volume). Blank
    sessions and the one still trading are left out: a gap can be filled later, a wrong price can't be told apart."""
    if raw is None or raw.empty or "Close" not in raw.columns:
        return pd.DataFrame(columns=COLUMNS)
    out = pd.DataFrame({c: pd.to_numeric(raw[c.title()], errors="coerce") for c in PRICES})
    adj = raw["Adj Close"] if "Adj Close" in raw.columns else raw["Close"]
    out["adj_close"] = pd.to_numeric(adj, errors="coerce").fillna(out["close"])
    out["volume"] = pd.to_numeric(raw["Volume"], errors="coerce").fillna(0) if "Volume" in raw.columns else 0.0
    days = pd.DatetimeIndex(raw.index)
    out.index = (days.tz_localize(None) if days.tz is not None else days).normalize()
    out = out.dropna(subset=PRICES)
    out = out[(out[PRICES] > 0).all(axis=1) & (out.index <= pd.Timestamp(last))]
    return out[~out.index.duplicated(keep="last")].sort_index()


def merged(old: dict[str, pd.DataFrame], new: dict[str, pd.DataFrame], keep) -> dict[str, pd.DataFrame]:
    """Tonight's histories, and the earlier one of any asset still wanted that failed or came back shorter."""
    out = {}
    for asset in keep:
        a, b = old.get(asset), new.get(asset)
        have_a, have_b = a is not None and len(a), b is not None and len(b)
        # a cut-short answer (19 Dec 2026: one row for cocoa) never replaces years of history
        if have_b and (not have_a or (b.index[-1] >= a.index[-1] and len(b) >= 0.8 * len(a))):
            out[asset] = b
        elif have_a:
            out[asset] = a
    return out


def pack(frames: dict[str, pd.DataFrame]) -> bytes:
    parts = []
    for asset in sorted(frames):
        f = frames[asset][COLUMNS].copy()
        f.insert(0, "day", f.index.strftime("%Y-%m-%d"))
        f.insert(0, "asset", asset)
        parts.append(f)
    text = pd.concat(parts).to_csv(index=False, float_format="%.8g") if parts else ",".join(["asset", "day", *COLUMNS]) + "\n"
    return gzip.compress(text.encode(), mtime=0)


def unpack(data: bytes) -> dict[str, pd.DataFrame]:
    table = pd.read_csv(io.BytesIO(gzip.decompress(data)), dtype={"asset": str}, keep_default_na=False,
                        na_values={c: [""] for c in COLUMNS})
    table["day"] = pd.to_datetime(table["day"])
    return {a: g.set_index("day")[COLUMNS].astype(float) for a, g in table.groupby("asset", sort=False)}


def listing(frames: dict[str, pd.DataFrame], digest: str, now: datetime | None = None) -> dict:
    newest = {a: f"{f.index[-1]:%Y-%m-%d}" for a, f in frames.items() if len(f)}
    return {"made_at": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"), "file": digest,
            "last": max(newest.values(), default=None), "newest": newest, "bars": {a: len(f) for a, f in frames.items()}}


def _digest(data: bytes) -> str:
    import hashlib

    return hashlib.sha256(data).hexdigest()[:16]


def _bucket(db) -> None:
    try:
        got = db.storage.get_bucket(BUCKET)
    except Exception:
        db.storage.create_bucket(BUCKET, options={"public": False})
        return
    if getattr(got, "public", True):                     # never publish Yahoo's prices
        raise RuntimeError("the prices bucket is public")


def save(db, market: str, new: dict[str, pd.DataFrame], keep, extra: dict | None = None, fresh: bool = False) -> dict:
    """Write the market's file, then its list. new: tonight's histories (bars_of). extra: more to keep in the list. fresh: these histories as
    they are, whatever was saved before. Returns the list."""
    _bucket(db)
    keep = list(dict.fromkeys([*keep, *BENCHMARKS.get(market, ())]))
    try:
        old, before = load(db, market)
    except FileNotFoundError:
        old, before = {}, {}
    except Exception as exc:                              # a damaged file must never stop the next good one
        print(f"The earlier {market} prices were not readable ({type(exc).__name__}): saving without them")
        old, before = {}, {}
    frames = {a: new[a] for a in keep if a in new and len(new[a])} if fresh else merged(old, new, keep)
    if len(frames) < ENOUGH * len(keep):
        raise RuntimeError(f"only {len(frames)} of {len(keep)} assets have prices: the earlier file is kept")
    data = pack(frames)
    info = {**listing(frames, _digest(data)), **(extra or {})}
    opts = {"upsert": "true", "cache-control": "0"}
    db.storage.from_(BUCKET).upload(_file(market, info["file"]), data, {**opts, "content-type": "application/gzip"})
    db.storage.from_(BUCKET).upload(_list(market), json.dumps(info).encode(), {**opts, "content-type": "application/json"})
    _tidy(db, market, {info["file"], before.get("file")})
    return info


def _tidy(db, market: str, keep: set) -> None:
    """Only tonight's file and the one before stay (a check may still be reading that one)."""
    try:
        names = [f["name"] for f in db.storage.from_(BUCKET).list("daily") if str(f.get("name", "")).startswith(f"{market}-")]
        old = [f"daily/{n}" for n in names if n not in {f"{market}-{d}.csv.gz" for d in keep}]
        if old:
            db.storage.from_(BUCKET).remove(old)
    except Exception as exc:
        print(f"Older {market} price files not cleared ({type(exc).__name__})")


# ---- reading

def manifest(db, market: str) -> dict:
    try:
        return json.loads(db.storage.from_(BUCKET).download(_list(market)))
    except Exception as exc:
        if "not found" in str(exc).lower() or "404" in str(exc):
            raise FileNotFoundError(market) from None
        raise


def load(db, market: str, tries: int = 3, pause: float = 5) -> tuple[dict[str, pd.DataFrame], dict]:
    """(every asset's history, the list), asked again after a moment's failure. Raises when it can't be read."""
    import time

    for left in range(tries - 1, -1, -1):
        try:
            return _load(db, market)
        except FileNotFoundError:
            raise
        except Exception:
            if not left:
                raise
            time.sleep(pause)
    raise AssertionError


def _load(db, market: str) -> tuple[dict[str, pd.DataFrame], dict]:
    data, info = read(db, market)
    return unpack(data), info


def read(db, market: str) -> tuple[bytes, dict]:
    """(the file as saved, the list), checked against each other."""
    info = manifest(db, market)
    data = db.storage.from_(BUCKET).download(_file(market, info["file"]))
    if _digest(data) != info["file"]:
        raise RuntimeError(f"the saved {market} prices are damaged")
    return data, info


def current(info: dict | None, day: date) -> bool:
    """Does the market hold this session for enough of its assets?"""
    newest = (info or {}).get("newest") or {}
    return bool(newest) and sum(d >= day.isoformat() for d in newest.values()) >= ENOUGH * len(newest)


def held_by_enough(info: dict | None) -> str | None:
    """The newest day that enough of the assets hold."""
    days = sorted(((info or {}).get("newest") or {}).values(), reverse=True)
    return days[max(0, math.ceil(ENOUGH * len(days)) - 1)] if days else None


class Reader:
    """One job's view of a market's saved prices: the file is downloaded once, when first needed. `fetch` has the shape
    chart_data.load_candles takes, so saved days go through exactly the steps a download does."""

    LIVE_AT_MOST = 25          # assets missing from the file that may be downloaded instead, per job

    def __init__(self, db, market: str = "equity", live=None):
        self.db, self.market, self._live = db, market, live
        self._frames: dict | None = None
        self.info: dict = {}
        self.live_used = 0
        self._got: dict = {}                   # what those live downloads gave, kept for the job
        self.problem = ""
        self.need: date | None = None          # the session a check needs; None: the newest finished one
        self._lock = threading.RLock()         # candles are loaded by several threads at once

    def newest(self) -> dict:
        """The list alone (small): enough to know whether a session is in, without the prices."""
        with self._lock:
            if not self.info:
                try:
                    self.info = manifest(self.db, self.market)
                except Exception as exc:
                    self.problem = f"{type(exc).__name__}: {str(exc)[:120]}"
            return self.info

    def open(self) -> bool:
        with self._lock:
            return self._open()

    def _open(self) -> bool:
        if self._frames is None:
            try:
                self._frames, self.info = load(self.db, self.market)
            except Exception as exc:
                self._frames, self.problem = {}, f"{type(exc).__name__}: {str(exc)[:120]}"
                print(f"Saved {self.market} prices not read ({self.problem})", flush=True)
        return bool(self._frames)

    def has(self, asset: str, day: date) -> bool:
        f = self._frames.get(asset) if self.open() else None
        return f is not None and len(f) > 0 and f.index[-1] >= pd.Timestamp(day)

    def fetch(self, symbol: str, yahoo_interval: str, start: str | None, period: str | None):
        if yahoo_interval == "1d" and self.has(symbol, self.need or finished()):
            f = self._frames[symbol]
            f = f[f.index >= pd.Timestamp(start)] if start else f
            bars = f[[*PRICES, "volume"]].copy()
            bars.index = pd.DatetimeIndex(bars.index).rename(None).tz_localize("America/New_York")
            from data_fetchers import adjust_share_changes       # share changes the source missed, as for a download

            return adjust_share_changes(symbol, bars), {"exchangeTimezoneName": "America/New_York"}
        if yahoo_interval != "1d":
            return self._download(symbol, yahoo_interval, start, period)
        key = (symbol, start, period)
        with self._lock:
            if key in self._got:                 # two funnels ask once
                return self._got[key]
            if self.live_used >= self.LIVE_AT_MOST:
                raise RuntimeError("not in the saved prices, and this job's live downloads are used up")
            self.live_used += 1
        got = self._download(symbol, yahoo_interval, start, period)
        self._got[key] = got
        return got

    def _download(self, symbol, yahoo_interval, start, period):
        import chart_data

        return self._live(symbol, yahoo_interval, start, period) if self._live else \
            chart_data._asked(chart_data._yahoo_fetch, symbol, yahoo_interval, start, period)

from signal_library.market_hours import close_of, week_close      # noqa: E402,F401  (one calendar: 25 Dec 2026)


def session_at(cutoff: pd.Timestamp) -> date:
    """The newest New York session that had closed by then."""
    from price_health import trading_day

    at = pd.Timestamp(cutoff).tz_convert("America/New_York")
    day = at.date()
    while not trading_day(day) or close_of(day) > at:
        day -= timedelta(days=1)
    return day
