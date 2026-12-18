"""
The research coin list, rebuilt month by month as it stood at the time (plan v2.1, section e; approved 18 Dec 2026).

For each month from January 2018 to October 2024, the 100 coins a trader could have picked at 00:00 UTC on the first
day, using only closed days before then. Built from Binance's public archive (data.binance.vision), which keeps
delisted and renamed pairs (step 0, data-probe run 50374414266). Nothing on or after the hold-out start
(30 Oct 2024) is kept: every row is cut as it is read (research_guard.HOLDOUT_FROM).

Rules (a coin is eligible at a month's start when):
1. its Binance spot USDT pair traded on the last closed day;
2. it has at least 200 daily candles on Binance (any of its USDT or BTC pairs, under the symbol map);
3. its median daily volume over the last 90 closed days is at least $250,000 (USDT-pair volume plus BTC-pair volume
   converted at that day's BTC/USDT close; ETH and BNB pairs left out);
4. its USDT pair has no missing or zero-volume day in the last 30 closed days;
5. no more than 5% of its USDT pair's last 168 hourly candles had no trade;
6. it is not a stablecoin, fiat, wrapped, staked, bridged, gold or leveraged token, as the token was known then.
The 100: ranked by rule 3's volume; Bitcoin always counts inside the 100 (rules 3 and 5 are not applied to it).

Run in GitHub Actions (the archive isn't reachable from the build sandbox):  python research_coin_list.py OUT_DIR
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

from research_guard import HOLDOUT_FROM

S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
FILES = "https://data.binance.vision"
FIRST_MONTH = pd.Timestamp("2018-01-01", tz="UTC")
HOLDOUT = pd.Timestamp(HOLDOUT_FROM, tz="UTC")
LAST_MONTH = pd.Timestamp("2024-10-01", tz="UTC")        # the last month whose list is built before the hold-out
MIN_DAYS, MEDIAN_DAYS, MIN_VOLUME, GAP_DAYS = 200, 90, 250_000, 30
HOURS, MAX_QUIET = 168, 0.05
TOP = 100
JUMP = 0.75                                               # a daily close moving more than ±75% is listed for review

# Renames and redenominations (Step 1): (old base, new base, old units per new unit, first day of the new base).
# Sources: Binance's own announcements where it gave one, else the project's (each linked in SYMBOL_SOURCES).
SYMBOL_MAP = [
    ("VEN", "VET", 0.01, "2018-07-25"),        # 1 VEN = 100 VET
    ("BCC", "BCHABC", 1.0, "2018-11-16"),      # Bitcoin Cash, the ABC side of the Nov 2018 fork
    ("BCHABC", "BCH", 1.0, "2019-12-02"),      # renamed back to BCH
    ("LEND", "AAVE", 100.0, "2020-10-22"),     # 100 LEND = 1 AAVE
    ("ERD", "EGLD", 1000.0, "2020-09-03"),     # 1,000 ERD = 1 EGLD
    ("XZC", "FIRO", 1.0, "2020-11-30"),        # rebrand, same balance
    ("NPXS", "PUNDIX", 1000.0, "2021-04-06"),  # 1,000 NPXS = 1 PUNDIX
    ("BTT", "BTT", 1000.0, "2022-02-15"),      # 1,000 BTTOLD = 1 new BTT (same ticker on Binance)
    ("MATIC", "POL", 1.0, "2024-09-13"),       # 1 MATIC = 1 POL
]
SYMBOL_SOURCES = {
    "VEN": "https://www.binance.com/en/support/announcement/information-regarding-the-upcoming-ven-vet-mainnet-swap-360007439672",
    "ERD": "https://www.binance.com/en/support/articles/24feffc4fccf446f9c97fe527cf379be",
    "MATIC": "https://www.binance.com/en/support/articles/6a6de383727f4659a3050f7982e1620f",
    "LEND": "https://kucoin.com/news/en-kucoin-will-support-the-token-swap-of-aave-protocol-from-lend-to-aave",
    "NPXS": "https://medium.com/pundix/step-by-step-guide-for-npxs-onchain-swap-to-pundix-26c32dab7a42",
    "BTT": "https://webdev.bittorrent.com/blog/2022/03/17/important-information-about-the-btt-redenomination-plan-swap-from-bttold-to-btt",
    "XZC": "https://firo.org/2020/11/30/rebrand-is-live.html",
    "KEEP": "https://docs.threshold.network/resources/upgrade-nu-and-keep-to-t",
    "NU": "https://docs.threshold.network/resources/upgrade-nu-and-keep-to-t",
}
# Two coins under one symbol: the old LUNA (renamed LUNC) and the new LUNA from 31 May 2022. KEEP and NU merged into
# T at about 4.78 and 3.26 T each (approximate supply ratios): two coins became one, so T keeps only its own
# history (KEEP and NU are not mapped).
SPLITS = {"LUNA": "2022-05-28"}

STABLE_OR_FIAT = {"USDT", "USDC", "BUSD", "TUSD", "PAX", "USDP", "USDS", "USDSB", "DAI", "FDUSD", "UST", "USTC",
                  "SUSD", "EUR", "GBP", "AUD", "BIDR", "BVND", "IDRT", "TRY", "BRL", "RUB", "NGN", "UAH", "ZAR",
                  "PLN", "RON", "ARS", "JPY", "MXN", "COP", "CZK", "EURI", "USDE", "AEUR", "XUSD", "USD1", "BFUSD"}
GOLD = {"PAXG", "XAUT"}
WRAPPED_OR_STAKED = {"WBTC", "WBETH", "BETH", "STETH", "WSTETH", "BNSOL", "BTCB", "WETH", "WBNB", "CBETH", "RETH"}
LEVERAGED = re.compile(r"^(?P<base>[A-Z0-9]+?)(UP|DOWN|BULL|BEAR)$")


def excluded(base: str, bases: set) -> str | None:
    """Why a token is left out by rule 6, or None. Leveraged tokens are a listed base plus UP/DOWN/BULL/BEAR (so JUP is
    not one)."""
    if base in STABLE_OR_FIAT:
        return "stablecoin or fiat"
    if base in GOLD:
        return "gold"
    if base in WRAPPED_OR_STAKED:
        return "wrapped or staked"
    m = LEVERAGED.match(base)
    if m and m.group("base") in bases:
        pair = {"UP": "DOWN", "DOWN": "UP", "BULL": "BEAR", "BEAR": "BULL"}[base[len(m.group("base")):]]
        if m.group("base") + pair in bases:          # leveraged tokens come in pairs (BTCUP and BTCDOWN); JUP does not
            return "leveraged"
    return None


# ----------------------------------------------------------------------------------------------- the archive

def _session():
    """Retries dropped connections and busy replies (the first run lost a connection after 14 minutes)."""
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    s = requests.Session()
    s.headers["User-Agent"] = "marketnavi-research"
    retry = Retry(total=8, connect=8, read=8, backoff_factor=1.5, status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET",))
    s.mount("https://", HTTPAdapter(max_retries=retry, pool_maxsize=16))
    return s


def _list(prefix: str, delimiter: str | None = None) -> tuple[list[str], list[str]]:
    keys, prefixes, marker, s = [], [], "", _session()
    while True:
        params = {"prefix": prefix, "marker": marker, **({"delimiter": delimiter} if delimiter else {})}
        r = s.get(S3, params=params, timeout=60)
        r.raise_for_status()
        k = re.findall(r"<Key>([^<]+)</Key>", r.text)
        p = re.findall(r"<Prefix>([^<]+)</Prefix>", r.text)[1:]
        keys += k
        prefixes += p
        if "<IsTruncated>true</IsTruncated>" not in r.text:
            return keys, prefixes
        marker = (k or p)[-1]


def pairs() -> list[str]:
    """Every spot pair the archive keeps, quoted in USDT or BTC."""
    _keys, prefixes = _list("data/spot/monthly/klines/", "/")
    names = [p.rstrip("/").split("/")[-1] for p in prefixes]
    return sorted(n for n in names if n.endswith("USDT") or n.endswith("BTC"))


COLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume", "trades"]


def _read_zip(data: bytes) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        raw = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=range(9))
    if not str(raw.iloc[0, 0]).lstrip("-").isdigit():           # some files carry a header row
        raw = raw.iloc[1:]
    raw.columns = COLS
    t = pd.to_numeric(raw["open_time"])
    unit = "us" if t.max() > 10 ** 14 else "ms"                    # 2025 files use microseconds
    raw.index = pd.to_datetime(t, unit=unit, utc=True)
    out = raw[["open", "high", "low", "close", "volume", "quote_volume", "trades"]].astype(float)
    return out[out.index < HOLDOUT]                                # the hold-out cut, as the file is read


def klines(pair: str, interval: str, months: list[str] | None = None) -> pd.DataFrame:
    keys, _ = _list(f"data/spot/monthly/klines/{pair}/{interval}/")
    keys = [k for k in keys if k.endswith(".zip")]
    if months is not None:
        keys = [k for k in keys if re.search(r"(\d{4}-\d{2})\.zip$", k).group(1) in months]
    cut_month = HOLDOUT.strftime("%Y-%m")
    keys = [k for k in keys if re.search(r"(\d{4}-\d{2})\.zip$", k).group(1) < cut_month]
    # The hold-out's own month is read day by day, only up to the day before it: its rows are never downloaded.
    before = (HOLDOUT.replace(day=1) - pd.Timedelta(days=1)).strftime("%Y-%m")
    traded_before = any(k.endswith(f"{before}.zip") for k in keys) or months is not None
    if (months is None or cut_month in months) and traded_before:
        first = HOLDOUT.replace(day=1)
        keys += [f"data/spot/daily/klines/{pair}/{interval}/{pair}-{interval}-{d:%Y-%m-%d}.zip"
                 for d in pd.date_range(first, HOLDOUT - pd.Timedelta(days=1), freq="D")]
    s, frames = _session(), []
    for k in keys:
        r = s.get(f"{FILES}/{k}", timeout=60)
        if r.status_code == 200:
            frames.append(_read_zip(r.content))
    if not frames:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume", "quote_volume", "trades"])
    out = pd.concat(frames).sort_index()
    return out[~out.index.duplicated(keep="last")]


# ----------------------------------------------------------------------------------------------- identities

def identity(base: str, day: pd.Timestamp) -> tuple[str, float]:
    """(coin identity, units of this base per one unit of the identity) for a base asset on a day."""
    if base == "LUNC" or (base in SPLITS and day < pd.Timestamp(SPLITS[base], tz="UTC")):
        return ("LUNA" if base == "LUNC" else base) + "-OLD", 1.0
    ident, ratio = base, 1.0
    changed = True
    while changed:
        changed = False
        for old, new, per, when in SYMBOL_MAP:
            if ident == old and (old != new or day < pd.Timestamp(when, tz="UTC")):
                ident, ratio = new, ratio * per
                changed = old != new
                break
    return ident, ratio


def daily_table(daily: dict[str, pd.DataFrame]) -> tuple[dict, pd.Series]:
    """coin identity -> {usdt: frame or None, volume: daily dollar volume, days: set of days with any candle};
    plus BTC/USDT closes."""
    btc = daily["BTCUSDT"]["close"]
    coins: dict = {}
    for pair, frame in daily.items():
        if frame.empty:
            continue
        quote = "USDT" if pair.endswith("USDT") else "BTC"
        base = pair[: -len(quote)]
        for day, row in frame.iterrows():
            ident, _ratio = identity(base, day)
            c = coins.setdefault(ident, {"usdt": [], "vol": {}, "days": set(), "bases": set()})
            c["days"].add(day)
            c["bases"].add(base)
            dollars = row["quote_volume"] if quote == "USDT" else row["quote_volume"] * btc.get(day, float("nan"))
            if dollars == dollars:
                c["vol"][day] = c["vol"].get(day, 0.0) + dollars
            if quote == "USDT":
                c["usdt"].append((day, row["close"], row["quote_volume"], row["trades"], pair))
    for c in coins.values():           # one row per day, in date order (a renamed coin has two pairs, 5 Dec review)
        by_day = {}
        for row in sorted(c["usdt"], key=lambda u: u[0]):
            prev = by_day.get(row[0])
            by_day[row[0]] = row if prev is None or row[2] > prev[2] else prev
        c["usdt"] = list(by_day.values())
    return coins, btc


# ----------------------------------------------------------------------------------------------- the monthly list

def month_list(coins: dict, month: pd.Timestamp, bases: set, hourly_quiet) -> dict:
    last = month - pd.Timedelta(days=1)
    rows = []
    for ident, c in coins.items():
        why = excluded(ident.replace("-OLD", ""), bases)
        if why:
            continue
        usdt = [u for u in c["usdt"] if u[0] <= last]
        if not usdt or usdt[-1][0] != last or usdt[-1][2] <= 0:
            continue                                                       # rule 1
        if sum(1 for d in c["days"] if d <= last) < MIN_DAYS:
            continue                                                       # rule 2
        window = [last - pd.Timedelta(days=i) for i in range(MEDIAN_DAYS)]
        vols = pd.Series([c["vol"].get(d, 0.0) for d in window])
        median = float(vols.median())
        if median < MIN_VOLUME and ident != "BTC":
            continue                                                       # rule 3
        recent = {u[0]: u for u in usdt if u[0] > last - pd.Timedelta(days=GAP_DAYS)}
        if len(recent) < GAP_DAYS or any(u[2] <= 0 or u[3] <= 0 for u in recent.values()):
            continue                                                       # rule 4
        rows.append((ident, median, usdt[-1][4]))
    rows.sort(key=lambda r: (r[0] != "BTC", -r[1]))                    # Bitcoin first: it always counts
    picked, quiet_out = [], []
    for ident, median, pair in rows:
        if len(picked) >= TOP:
            break
        q = 0.0 if ident == "BTC" else hourly_quiet(pair, month)
        if q is None or q > MAX_QUIET:
            quiet_out.append(ident)
            continue                                                       # rule 5
        picked.append({"coin": ident, "pair": pair, "median_volume": round(median)})
    picked.sort(key=lambda p: -p["median_volume"])
    return {"month": month.strftime("%Y-%m"), "coins": picked,
            "eligible": len(rows), "left_out_quiet_hours": quiet_out[:50]}


def quiet_share(hourly: pd.DataFrame, month: pd.Timestamp) -> float | None:
    """Share of the last 168 hourly candles before the month with no trade (missing hours count as no trade)."""
    want = pd.date_range(month - pd.Timedelta(hours=HOURS), month - pd.Timedelta(hours=1), freq="h", tz="UTC")
    if hourly.empty:
        return None
    got = hourly.reindex(want)
    return float(((got["trades"].fillna(0) <= 0) | (got["volume"].fillna(0) <= 0)).mean())


def jumps(daily: dict[str, pd.DataFrame]) -> list[dict]:
    """Daily closes moving more than ±75% (redenominations show as jumps of 100 or 1000 times): for a person to
    confirm against the symbol map."""
    out = []
    for pair, f in daily.items():
        if len(f) < 2:
            continue
        ch = f["close"].pct_change()
        for day, v in ch[(ch > JUMP) | (ch < -JUMP)].items():
            out.append({"pair": pair, "day": day.strftime("%Y-%m-%d"), "change": round(float(v), 3)})
    return out


def main(out_dir: str) -> int:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    names = pairs()
    print(f"{len(names)} USDT and BTC pairs in the archive")
    with ThreadPoolExecutor(8) as pool:
        daily = dict(zip(names, pool.map(lambda p: klines(p, "1d"), names)))
    daily = {p: f for p, f in daily.items() if not f.empty}
    print(f"{len(daily)} pairs with daily candles before the hold-out")
    coins, _btc = daily_table(daily)
    bases = {p[:-4] if p.endswith("USDT") else p[:-3] for p in daily}
    cache: dict = {}

    def hourly_quiet(pair, month):
        wanted = sorted({(month - pd.Timedelta(hours=h)).strftime("%Y-%m") for h in (1, HOURS)})
        for m in wanted:
            if (pair, m) not in cache:
                cache[(pair, m)] = klines(pair, "1h", [m])
        return quiet_share(pd.concat([cache[(pair, m)] for m in wanted]).sort_index(), month)

    months = pd.date_range(FIRST_MONTH, LAST_MONTH, freq="MS", tz="UTC")
    lists = [month_list(coins, m, bases, hourly_quiet) for m in months]
    for x in lists:
        print(f"{x['month']}: {len(x['coins'])} coins ({x['eligible']} eligible before the hourly check)")
    rules = {k: v for k, v in globals().items() if k in ("MIN_DAYS", "MEDIAN_DAYS", "MIN_VOLUME", "GAP_DAYS", "HOURS",
                                                          "MAX_QUIET", "TOP", "SYMBOL_MAP", "SPLITS")}
    body = {"built_at": pd.Timestamp.now(tz="UTC").isoformat(), "holdout_from": str(HOLDOUT_FROM), "rules": rules,
            "symbol_sources": SYMBOL_SOURCES,
            "exclusions": {"stable_or_fiat": sorted(STABLE_OR_FIAT), "gold": sorted(GOLD),
                           "wrapped_or_staked": sorted(WRAPPED_OR_STAKED), "leveraged": LEVERAGED.pattern},
            "months": lists}
    text = json.dumps(body, indent=1, sort_keys=True, default=str)
    (out / "coin_list.json").write_text(text)
    (out / "jumps.json").write_text(json.dumps(jumps(daily), indent=1))
    digest = hashlib.sha256(text.encode()).hexdigest()
    (out / "coin_list.sha256").write_text(digest + "\n")
    print(f"frozen: sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "out/coin_list"))
