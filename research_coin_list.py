"""
The research coin list, rebuilt month by month as it stood at the time (plan v2.1, section e; approved 18 Dec 2026).

For each month from January 2018 to October 2024, the 100 coins a trader could have picked at 00:00 UTC on the first
day, using only closed days before then. Built from Binance's public archive (data.binance.vision), which keeps
delisted and renamed pairs (step 0, data-probe run 50374414266). Nothing on or after the hold-out start
(30 Oct 2024) is kept: every row is cut as it is read (research_guard.HOLDOUT_FROM).

Rules (a coin is eligible at a month's start when):
1. its Binance spot USDT pair traded on the last closed day, or that day fell in an announced swap pause (the entry
   then names the new pair and, if it opens later, tradable_from);
2. it has at least 200 daily candles on Binance (any of its USDT or BTC pairs, under the symbol map; not applied to
   Bitcoin);
3. its median daily volume over the last 90 closed days is at least $250,000 (USDT-pair volume plus BTC-pair volume
   converted at that day's BTC/USDT close; ETH and BNB pairs left out);
4. its USDT pairs (all of them, joined) have no missing or zero-volume day in the last 30 closed days; the days a
   rename or redenomination paused trading don't count;
5. no more than 5% of its USDT pairs' last 168 hourly candles had no trade; hours missing on BTCUSDT too (an exchange-
   wide gap in the archive) and pause days don't count, and with fewer than 84 hours left the hourly check is skipped;
6. it is not a stablecoin, fiat, wrapped, staked, gold, leveraged or fan token, and not a coin that had already
   collapsed or was known to be manipulated (FAILED, each from a dated public event).
The 100: ranked by rule 3's volume; Bitcoin always counts inside the 100 (rules 2, 3 and 5 are not applied to it).

Each month's entry stores the ticker traded at the month's start, its ratio to the coin then, the hourly quiet share and 10th-percentile hourly dollar volume, and two tiers:
"swing" (median volume at least $1M) and "day" (at least $20M, no quiet hour, 10th-percentile hour at least $100k).
The file also gives each listed coin's price schedule ("coins" -> segments: from each day on, which pair to read and
its ratio; a study's price of one coin is that pair's close x ratio, and a switch can fall inside a month), its last
trading day (for exits on delisting), a check of every rename ratio against the prices either side of the switch
(flagged for a person beyond 1.5 times), likely renames the map lacks (a coin leaving while a new pair starts within
21 days), and the ±75% daily moves of each coin's joined, adjusted price.
Spin-offs (Bitcoin Cash's Nov 2018 fork) scale the old prices by the kept coin's share; delistings give their
announcement date; long trading halts are listed per coin. (Coin list reviews, 19 Dec 2026: quant and trader.)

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
# An entry with the same old and new base is a redenomination under one ticker: before its day, prices are in old
# units. For a new ticker the day is only a label (the builder's map check reports the real switchover from the data).
SYMBOL_MAP = [
    ("VEN", "VET", 0.01, "2018-07-25"),        # 1 VEN = 100 VET
    ("BCC", "BCHABC", 1.0, "2018-11-16"),      # Bitcoin Cash, the ABC side of the Nov 2018 fork (ratio: SPINOFFS)
    ("BCHABC", "BCH", 1.0, "2019-12-02"),      # renamed back to BCH
    ("LEND", "AAVE", 100.0, "2020-10-22"),     # 100 LEND = 1 AAVE
    ("ERD", "EGLD", 1000.0, "2020-09-03"),     # 1,000 ERD = 1 EGLD
    ("XZC", "FIRO", 1.0, "2020-11-30"),        # rebrand, same balance
    ("STRAT", "STRAX", 1.0, "2020-11-13"),     # Stratis rebrand, same balance
    ("AGI", "AGIX", 1.0, "2021-02-01"),        # SingularityNET ticker change, same balance
    ("BQX", "VGX", 1.0, "2021-02-01"),         # Ethos rebrand to Voyager, same balance
    ("ANY", "MULTI", 1.0, "2022-01-01"),       # Anyswap rebrand to Multichain, same balance
    ("NPXS", "PUNDIX", 1000.0, "2021-04-06"),  # 1,000 NPXS = 1 PUNDIX
    ("NANO", "XNO", 1.0, "2021-11-01"),        # Nano ticker change, same balance
    ("GXS", "REI", 0.1, "2022-05-04"),         # 1 GXS = 10 REI (GXChain to REI Network)
    ("BZRX", "OOKI", 0.1, "2021-12-20"),       # 1 BZRX = 10 OOKI
    ("EPS", "EPX", 1 / 88, "2022-04-01"),      # 1 EPS = 88 EPX
    ("BTT", "BTTC", 0.001, "2022-02-15"),      # 1 BTTOLD = 1,000 new BTT, traded on Binance as BTTC
    ("MFT", "HIFI", 100.0, "2023-02-22"),      # 100 MFT = 1 HIFI
    ("COCOS", "COMBO", 1.0, "2023-02-20"),     # Cocos-BCX rebrand to COMBO
    ("MC", "BEAMX", 0.01, "2023-11-14"),       # 1 MC = 100 BEAMX
    ("TOMO", "VIC", 1.0, "2023-12-07"),        # TomoChain rebrand to Viction, same balance
    ("GAL", "G", 1 / 60, "2024-07-19"),        # 1 GAL = 60 G
    ("RNDR", "RENDER", 1.0, "2024-07-27"),     # Render ticker change, same balance
    ("FRONT", "SLF", 1.0, "2024-08-30"),       # Frontier rebrand to Self Chain, 1 FRONT = 1 SLF
    ("MATIC", "POL", 1.0, "2024-09-13"),       # 1 MATIC = 1 POL
    # redenominations under the same ticker (the day is the first close in new units, seen in the archive)
    ("COCOS", "COCOS", 1000.0, "2021-01-23"),  # 1,000 old = 1 new
    ("DREP", "DREP", 100.0, "2021-04-02"),     # 100 old = 1 new
    ("SUN", "SUN", 0.001, "2021-06-18"),       # 1 old = 1,000 new
    ("VIDT", "VIDT", 0.1, "2022-11-09"),       # 1 old = 10 new
    ("BNX", "BNX", 0.01, "2023-02-22"),        # 1 old = 100 new
    ("QUICK", "QUICK", 0.001, "2023-07-21"),   # 1 old = 1,000 new
    ("STRAX", "STRAX", 0.1, "2024-03-28"),     # 1 old = 10 new
]
SYMBOL_SOURCES = {
    "VEN": "https://www.binance.com/en/support/announcement/information-regarding-the-upcoming-ven-vet-mainnet-swap-360007439672",
    "ERD": "https://www.binance.com/en/support/articles/24feffc4fccf446f9c97fe527cf379be",
    "MATIC": "https://www.binance.com/en/support/articles/6a6de383727f4659a3050f7982e1620f",
    "LEND": "https://kucoin.com/news/en-kucoin-will-support-the-token-swap-of-aave-protocol-from-lend-to-aave",
    "NPXS": "https://medium.com/pundix/step-by-step-guide-for-npxs-onchain-swap-to-pundix-26c32dab7a42",
    "BTT": "https://webdev.bittorrent.com/blog/2022/03/17/important-information-about-the-btt-redenomination-plan-swap-from-bttold-to-btt",
    "XZC": "https://firo.org/2020/11/30/rebrand-is-live.html",
    "STRAX": "https://www.binance.com/en/support/announcement/033618992939455aa64fd113a2c1e76f",
    "GXS": "https://www.binance.com/en/support/announcement/bdfb52830f2f4bfcba496f3f92876b5c",
    "FRONT": "https://www.binance.com/en/support/articles/3ab5488a00e04d4fb338c77ea28326a8",
    "BZRX": "https://ooki.gitbook.io/ooki/tokenomics/token-migration",
    "EPS": "https://docs.ellipsis.finance/ellipsis-2.0/migrating-eps-to-epx",
    "MFT": "https://www.kucoin.com/announcement/en-kucoin-will-support-the-mainframe-mft-token-swap-from-mft-to-hifi-20230221",
    "COCOS": "https://www.binance.com/en/support/announcement/binance-will-support-the-cocos-bcx-cocos-token-swap-rebranding-plan-to-combo-combo-45852dc155b641bc9e1c23bc41d8ded6",
    "MC": "https://www.binance.com/sl/square/post/2023-11-14-binance-completes-merit-circle-mc-token-swap-and-rebranding-to-beam-beamx-1758106",
    "GAL": "https://kucoin.com/announcement/en-kucoin-will-support-the-galxe-gal-token-swap-to-gravity-g-20240718",
    "VIDT": "https://www.kucoin.com/announcement/en-kucoin-token-swap-of-vidt-datalink-vidt-and-completed-deposit-servie-now-open-20221128",
    "SUN": "https://kucoin.com/news/en-kucoin-will-support-the-token-redenomination-and-pgrade-of-sun",
    "BNX": "https://www.mexc.com/support/articles/15437179306777",
    "KEEP": "https://docs.threshold.network/resources/upgrade-nu-and-keep-to-t",
    "NU": "https://docs.threshold.network/resources/upgrade-nu-and-keep-to-t",
}
# Two coins under one symbol: the old LUNA (renamed LUNC) and the new LUNA from 31 May 2022; Red Pulse and Phoenix
# under PHB (the Nov 2021 swap, ratio unconfirmed, so kept as two coins). KEEP and NU merged into T, and AGIX and
# OCEAN into FET: two coins became one, so the merged coin keeps only its own history (the old ones end on their last
# trading day, given in the file's "coins" section).
# The reason given when a merged coin leaves the list (its value carried on in the other coin).
MERGED = {"KEEP": "T", "NU": "T", "AGIX": "FET", "OCEAN": "FET"}
# Spin-offs: a holder of the old coin got both new coins, so the old coin's prices are scaled by the kept coin's share
# of the two on the first day both traded (as shares are adjusted for a spin-off). Replaces the map's ratio at build.
SPINOFFS = [("BCC", "BCHABC", "BCHSV")]
# Delistings from the USDT market (rule 1 exits that are not renames or merges): when Binance announced it, and where.
DELISTED = {
    "HNT": ("2022-10-06", "https://cointelegraph.com/news/no-basis-for-binance-s-partial-delisting-of-hnt-helium-coo"),
    "BTCST": (None, ("USDT pair removed after 2022-11-28 (announcement not found); full delisting announced "
                     "2022-12-15: https://tokeninsight.com/zh/news/binance-will-delist-mith-tribe-rep-and-btcst")),
    "XMR": ("2024-02-06", "https://www.binance.com/en/support/articles/f73b083ba6834771b07dbe5319917ae5"),
    "WAVES": ("2024-06-03", "https://www.theblock.co/news/markets/2024-06-03-binance-to-delist-waves-omg-and-xem-on-june-17-sparking-price-plunges-298063"),
}
SPLITS = {"LUNA": "2022-05-28", "PHB": "2021-11-05"}
MAX_PAUSE = 21                                            # longest swap pause (days) that rule 4 lets through

# Rule 6, dated: coins out of the list from the day their issuer or core platform failed in public (bankruptcy, a lost
# peg, an exploit that drained the platform, or sanctions). Manipulation alone is not a collapse (BTCST stays in).
FAILED = {
    "LUNA-OLD": ("2022-05-09", "Terra collapse (UST lost its peg)"),
    "ANC": ("2022-05-09", "Terra collapse"),
    "MIR": ("2022-05-09", "Terra collapse"),
    "TORN": ("2022-08-08", "Tornado Cash sanctioned by the US Treasury (OFAC)"),
    "FTT": ("2022-11-08", "FTX collapse"),
    "MULTI": ("2023-07-07", "Multichain bridge exploit and team arrest"),
    "SRM": ("2022-11-11", "FTX collapse (Serum's upgrade keys held by FTX)"),
}
FAN_TOKENS = {"ALPINE", "LAZIO", "PORTO", "SANTOS", "OG", "PSG", "JUV", "ACM", "CITY", "BAR", "ATM", "ASR"}
SWING_VOLUME, DAY_VOLUME, DAY_P10_HOUR = 1_000_000, 20_000_000, 100_000

STABLE_OR_FIAT = {"USDT", "USDC", "BUSD", "BKRW", "TUSD", "PAX", "USDP", "USDS", "USDSB", "DAI", "FDUSD", "UST", "USTC",
                  "SUSD", "EUR", "GBP", "AUD", "BIDR", "BVND", "IDRT", "TRY", "BRL", "RUB", "NGN", "UAH", "ZAR",
                  "PLN", "RON", "ARS", "JPY", "MXN", "COP", "CZK", "EURI", "USDE", "AEUR", "XUSD", "USD1", "BFUSD"}
GOLD = {"PAXG", "XAUT"}
WRAPPED_OR_STAKED = {"WBTC", "WBETH", "BETH", "STETH", "WSTETH", "BNSOL", "BTCB", "WETH", "WBNB", "CBETH", "RETH"}
LEVERAGED = re.compile(r"^(?P<base>[A-Z0-9]+?)(UP|DOWN|BULL|BEAR)$")


def excluded(base: str, bases: set, day: pd.Timestamp | None = None) -> str | None:
    """Why a token (or coin identity) is left out by rule 6 on a day, or None. Leveraged tokens are a listed base plus
    UP/DOWN/BULL/BEAR (so JUP is not one)."""
    if base in FAILED and (day is None or day >= pd.Timestamp(FAILED[base][0], tz="UTC")):
        return "failed: " + FAILED[base][1]
    base = base.replace("-OLD", "")
    if base in FAN_TOKENS:
        return "fan token"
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
    for _ in range(len(SYMBOL_MAP) + 1):
        # a redenomination under this ticker first (COCOS in Jan 2021, before its rename to COMBO), then any rename
        for old, new, per, when in SYMBOL_MAP:
            if old == new == ident and day < pd.Timestamp(when, tz="UTC"):
                ratio *= per
        step = next(((new, per) for old, new, per, _when in SYMBOL_MAP if old == ident and old != new), None)
        if step is None:
            break
        ident, ratio = step[0], ratio * step[1]
    return ident, ratio


def with_spinoffs(daily: dict[str, pd.DataFrame], symbol_map: list) -> tuple[list, list]:
    """symbol_map with each spin-off's ratio set to kept / (kept + spun) on the first day both USDT pairs closed;
    plus notes of what was set (or why not)."""
    out, notes = list(symbol_map), []
    for old, kept, spun in SPINOFFS:
        a, b = daily.get(kept + "USDT"), daily.get(spun + "USDT")
        if a is None or b is None or a.empty or b.empty:
            notes.append(f"SPIN-OFF {old}: no {kept} or {spun} USDT prices, ratio left at the map's")
            continue
        both = a[["close"]].join(b[["close"]].rename(columns={"close": "close_spun"}), how="inner")
        both = both[(both["close"] > 0) & (both["close_spun"] > 0)]
        if both.empty:
            notes.append(f"SPIN-OFF {old}: {kept} and {spun} never closed on the same day, ratio left at the map's")
            continue
        day, row = both.index[0], both.iloc[0]
        share = float(row["close"] / (row["close"] + row["close_spun"]))
        out = [(o, n, share if (o, n) == (old, kept) else per, w) for o, n, per, w in out]
        notes.append(f"SPIN-OFF {old}->{kept}: {spun} split off; ratio {share:.4f} from closes on {day:%Y-%m-%d}")
    return out, notes


def halts(c: dict) -> list[list[str]]:
    """Gaps longer than a swap pause after which the coin's USDT trading came back (LUNA-OLD in 2022): a study must not
    carry a price across one."""
    return [[p[0].strftime("%Y-%m-%d"), q[0].strftime("%Y-%m-%d")] for p, q in zip(c["usdt"], c["usdt"][1:])
            if (q[0] - p[0]).days - 1 > MAX_PAUSE]


def daily_table(daily: dict[str, pd.DataFrame]) -> tuple[dict, pd.Series]:
    """coin identity -> {usdt: [(day, close, dollars, trades, pair, ratio)], vol: daily dollar volume, days: set of
    days with any candle, bases, pause: days a swap paused trading}; plus BTC/USDT closes."""
    btc = daily["BTCUSDT"]["close"]
    coins: dict = {}
    for pair, frame in daily.items():
        if frame.empty:
            continue
        quote = "USDT" if pair.endswith("USDT") else "BTC"
        base = pair[: -len(quote)]
        for day, row in frame.iterrows():
            if not (row["close"] > 0 and row["quote_volume"] > 0 and row["trades"] > 0):
                continue                     # a zero close (VENUSDT after its swap) or a flat halt candle: no trading
            ident, ratio = identity(base, day)
            c = coins.setdefault(ident, {"usdt": [], "vol": {}, "days": set(), "bases": set(), "pair_days": {}})
            c["days"].add(day)
            c["bases"].add(base)
            dollars = row["quote_volume"] if quote == "USDT" else row["quote_volume"] * btc.get(day, float("nan"))
            if dollars == dollars:
                c["vol"][day] = c["vol"].get(day, 0.0) + dollars
            if quote == "USDT":
                c["pair_days"].setdefault(pair, set()).add(day)
                c["usdt"].append((day, row["close"], row["quote_volume"], row["trades"], pair, ratio))
    for c in coins.values():           # one row per day, in date order (a renamed coin has two pairs, 5 Dec review)
        by_day = {}
        for row in sorted(c["usdt"], key=lambda u: u[0]):
            prev = by_day.get(row[0])
            by_day[row[0]] = row if prev is None or row[2] > prev[2] else prev
        c["usdt"] = list(by_day.values())
        c["pause"] = pause_days(c["usdt"], c["bases"])
        c["swap_edges"] = swap_edges(c["usdt"], c["bases"])
    return coins, btc


def pause_days(usdt: list, bases: set) -> set:
    """Missing days in a gap of up to MAX_PAUSE days where trading moved to a new ticker, or around a redenomination
    under the same ticker: a swap pause, not a coin that stopped trading."""
    same = [pd.Timestamp(when, tz="UTC") for old, new, _per, when in SYMBOL_MAP if old == new and old in bases]
    out = set()
    for prev, cur in zip(usdt, usdt[1:]):
        gap = (cur[0] - prev[0]).days - 1
        if 0 < gap <= MAX_PAUSE and (prev[4] != cur[4] or any(prev[0] - pd.Timedelta(days=3) <= w
                                                                <= cur[0] + pd.Timedelta(days=3) for w in same)):
            out.update(prev[0] + pd.Timedelta(days=k) for k in range(1, gap + 1))
    return out


def swap_edges(usdt: list, bases: set) -> set:
    """The last day on the old pair and the first day on the new one around a ticker change or a redenomination:
    trading stops and starts part-way through these days, so the hourly check leaves them out (rule 4 does not)."""
    same = [pd.Timestamp(when, tz="UTC") for old, new, _per, when in SYMBOL_MAP if old == new and old in bases]
    out = set()
    for prev, cur in zip(usdt, usdt[1:]):
        gap = (cur[0] - prev[0]).days - 1
        moved = prev[4] != cur[4]
        near = any(prev[0] - pd.Timedelta(days=3) <= w <= cur[0] + pd.Timedelta(days=3) for w in same)
        if 0 <= gap <= MAX_PAUSE and (moved or (gap > 0 and near)):
            out.update({prev[0], cur[0]})
    return out


# ----------------------------------------------------------------------------------------------- the monthly list

def month_list(coins: dict, month: pd.Timestamp, bases: set, hourly_check, previous: set | None = None) -> dict:
    """The month's list. hourly_check(pairs, month, pause_days) gives {"quiet", "p10", "counted"} for the coin's
    joined USDT pairs (or a bare quiet share). previous: last month's coins, to say why any of them left."""
    last = month - pd.Timedelta(days=1)
    rows, why_out = [], {}
    for ident, c in coins.items():
        why = excluded(ident, bases, last)
        if why:
            why_out[ident] = "rule 6: " + why
            continue
        usdt = [u for u in c["usdt"] if u[0] <= last]
        swapping = last in c.get("pause", ())                   # inside an announced swap pause: not a lost coin
        if not usdt or (usdt[-1][0] != last and not swapping) or usdt[-1][2] <= 0:
            if ident in MERGED and usdt and usdt[-1][0] < last:
                why_out[ident] = "merged into " + MERGED[ident]
            elif ident in DELISTED:
                when = DELISTED[ident][0]
                why_out[ident] = "rule 1: delisted from USDT" + (f" (announced {when})" if when else "")
            else:
                why_out[ident] = "rule 1: no USDT trade on the last day"
            continue
        if ident != "BTC" and sum(1 for d in c["days"] if d <= last) < MIN_DAYS:
            why_out[ident] = "rule 2: under 200 days"
            continue
        window = [last - pd.Timedelta(days=i) for i in range(MEDIAN_DAYS)]
        median = float(pd.Series([c["vol"].get(d, 0.0) for d in window]).median())
        if median < MIN_VOLUME and ident != "BTC":
            why_out[ident] = "rule 3: volume"
            continue
        have = {u[0]: u for u in usdt[-2 * GAP_DAYS:]}
        days = [last - pd.Timedelta(days=i) for i in range(GAP_DAYS)]
        if any(d not in c.get("pause", ()) and (d not in have or have[d][2] <= 0 or have[d][3] <= 0) for d in days):
            why_out[ident] = "rule 4: a missing or zero-volume day"
            continue
        recent = sorted(p for p, ds in c.get("pair_days", {u[4]: {u[0]} for u in usdt}).items()
                        if any(last - pd.Timedelta(days=8) < d <= last for d in ds))
        # the pair a trader can use from the month's start: after a swap that pair is the new one, open from its first day
        nxt = next((u for u in c["usdt"] if u[0] > last), None)
        pair, ratio, start = usdt[-1][4], usdt[-1][5], None
        if nxt is not None and (nxt[4], nxt[5]) != (pair, ratio):
            pair, ratio = nxt[4], nxt[5]
            if nxt[0] > month:
                start = nxt[0].strftime("%Y-%m-%d")
        rows.append((ident, median, pair, ratio, recent, start))
    rows.sort(key=lambda r: (r[0] != "BTC", -r[1]))                    # Bitcoin first: it always counts
    picked, quiet_out, fallback = [], [], []
    for ident, median, pair, ratio, recent, start in rows:
        if len(picked) >= TOP:
            why_out.setdefault(ident, "outside the top 100")
            continue
        got = hourly_check(recent, month, coins[ident].get("pause", set()) | coins[ident].get("swap_edges", set()))
        if not isinstance(got, dict):
            got = {"quiet": got, "p10": None, "counted": HOURS if got is not None else 0}
        quiet, p10 = got["quiet"], got["p10"]
        if got["counted"] < HOURS // 2:
            fallback.append(ident)                                         # too few hours to judge: daily rules only
        elif ident != "BTC" and quiet is None:
            quiet_out.append(ident)
            why_out[ident] = "rule 5: no hourly data"
            continue
        elif ident != "BTC" and quiet > MAX_QUIET:
            quiet_out.append(ident)
            why_out[ident] = "rule 5: quiet hours"
            continue
        entry = {"coin": ident, "pair": pair, "ratio": float(ratio), "median_volume": round(median),
                 "quiet_share": None if quiet is None else round(quiet, 4),
                 "p10_hour_volume": None if p10 is None else round(p10)}
        if start:
            entry["tradable_from"] = start                                 # no trading until then (a swap pause)
        entry["tiers"] = [t for t, ok in (
            ("swing", median >= SWING_VOLUME),
            ("day", median >= DAY_VOLUME and quiet == 0 and p10 is not None and p10 >= DAY_P10_HOUR
             and got["counted"] >= HOURS // 2)) if ok]
        picked.append(entry)
    picked.sort(key=lambda p: -p["median_volume"])
    out = {"month": month.strftime("%Y-%m"), "coins": picked, "eligible": len(rows),
           "left_out_quiet_hours": quiet_out, "hourly_check_skipped": fallback}
    if previous is not None:
        now = {p["coin"] for p in picked}
        out["left"] = {k: why_out.get(k, "no longer trading") for k in sorted(previous - now)}
    return out


def hour_stats(hourly: pd.DataFrame, month: pd.Timestamp, skip: set | None = None) -> dict:
    """Over the last 168 hours before the month, leaving out the skip hours: the share with no trade (a missing hour
    counts as no trade), the 10th-percentile hourly dollar volume, and how many hours were counted."""
    want = pd.date_range(month - pd.Timedelta(hours=HOURS), month - pd.Timedelta(hours=1), freq="h", tz="UTC")
    want = want[~want.isin(list(skip or ()))]
    if hourly.empty or not len(want):
        return {"quiet": None, "p10": None, "counted": len(want)}
    got = hourly.reindex(want)
    dead = (got["trades"].fillna(0) <= 0) | (got["volume"].fillna(0) <= 0)
    dollars = got["quote_volume"].fillna(0) if "quote_volume" in got else pd.Series(0.0, index=want)
    return {"quiet": float(dead.mean()), "p10": float(dollars.quantile(0.10)), "counted": len(want)}


def week_hours(month: pd.Timestamp) -> pd.DatetimeIndex:
    return pd.date_range(month - pd.Timedelta(hours=HOURS), month - pd.Timedelta(hours=1), freq="h", tz="UTC")


def exchange_gaps(btc_hourly: pd.DataFrame, month: pd.Timestamp) -> set:
    """Hours missing or tradeless on BTCUSDT too: an exchange-wide gap in the archive, not a quiet coin."""
    want = week_hours(month)
    got = btc_hourly.reindex(want) if not btc_hourly.empty else pd.DataFrame({"trades": float("nan")}, index=want)
    return set(want[(got["trades"].fillna(0) <= 0).to_numpy()])


def joined_hour_stats(frames: list, month: pd.Timestamp, gaps: set, pause: set) -> dict:
    """hour_stats over a coin's USDT pairs joined (an hour traded on any of them counts), leaving out exchange-wide
    gap hours and the hours of swap-pause days."""
    frames = [f for f in frames if not f.empty]
    joined = (pd.concat(frames).groupby(level=0)[["trades", "volume", "quote_volume"]].sum() if frames
              else pd.DataFrame(columns=["trades", "volume", "quote_volume"]))
    skip = set(gaps) | {t for t in week_hours(month) if t.normalize() in pause}
    return hour_stats(joined, month, skip)


def quiet_share(hourly: pd.DataFrame, month: pd.Timestamp, skip: set | None = None) -> float | None:
    """Share of the last 168 hourly candles before the month with no trade (missing hours count as no trade)."""
    return hour_stats(hourly, month, skip)["quiet"]


def segments(c: dict) -> list[dict]:
    """The coin's price schedule: from each listed day on, the pair to read and its ratio (price = close x ratio)."""
    out = []
    for u in c["usdt"]:
        if not out or out[-1]["pair"] != u[4] or out[-1]["ratio"] != float(u[5]):
            out.append({"from": u[0].strftime("%Y-%m-%d"), "pair": u[4], "ratio": float(u[5])})
    return out


def rename_candidates(lists: list, coins: dict, first_day: dict) -> list[dict]:
    """Coins that left the list as no longer trading (rule 1, rule 4 or gone) while a new USDT pair started within
    21 days of their last trade: likely a rename the map lacks, for a person to check."""
    out = []
    for x in lists:
        for k, why in x.get("left", {}).items():
            if not why.startswith(("rule 1", "rule 4", "no longer")) or k not in coins:
                continue
            end = coins[k]["usdt"][-1][0]
            near = sorted(p for p, d in first_day.items() if p.endswith("USDT") and
                          end - pd.Timedelta(days=MAX_PAUSE) <= d <= end + pd.Timedelta(days=MAX_PAUSE)
                          and p not in coins[k].get("pair_days", {}))
            if near:
                out.append({"month": x["month"], "coin": k, "last_day": end.strftime("%Y-%m-%d"), "new_pairs": near})
    return out


def _plain(x):
    """JSON for numpy numbers; anything else unknown is an error, never quietly text (a "False" string reads as true)."""
    import numpy as np
    if isinstance(x, (np.bool_, np.integer, np.floating)):
        return x.item()
    raise TypeError(f"not JSON: {type(x).__name__}")


def adjusted_rows(c: dict) -> list[tuple]:
    """(day, price of one unit of the coin, pair) from the coin's joined USDT rows."""
    return [(u[0], u[1] * u[5], u[4]) for u in c["usdt"]]


def map_checks(coins: dict) -> list[dict]:
    """Each rename or redenomination checked against the prices either side of the switch: the coin's adjusted close
    on the first day in new units over the last day in old units. Beyond 1.5 times either way is flagged for a person
    (a real one-day move or a wrong ratio); beyond 3 times, the ratio or the date is almost surely wrong. ok None: the
    coin never had a USDT pair on one side (fine only if that is so in the archive)."""
    out = []
    for old, new, per, when in SYMBOL_MAP:
        c = coins.get(identity(new, HOLDOUT)[0])                 # the coin as it ends up (COCOS -> COMBO)
        rows = adjusted_rows(c) if c else []
        if old == new:
            rows = [r for r in rows if r[2] == old + "USDT"]
        if old != new:
            before = [r for r in rows if r[2] == old + "USDT"]
            after = [r for r in rows if r[2] == new + "USDT" and before and r[0] > before[-1][0] - pd.Timedelta(days=1)]
        else:
            w = pd.Timestamp(when, tz="UTC")
            before = [r for r in rows if r[0] < w]
            after = [r for r in rows if r[0] >= w]
        if not before or not after:
            out.append({"old": old, "new": new, "ratio": per, "ok": None, "note": "no USDT prices on one side"})
            continue
        step = float(after[0][1] / before[-1][1])
        out.append({"old": old, "new": new, "ratio": per, "old_last": before[-1][0].strftime("%Y-%m-%d"),
                    "new_first": after[0][0].strftime("%Y-%m-%d"), "step": round(step, 3),
                    "ok": bool(1 / 1.5 < step < 1.5), "wrong": bool(not 1 / 3 < step < 3)})
    return out


def jumps(coins: dict, listed: dict, bases: set = frozenset()) -> list[dict]:
    """Daily moves beyond ±75% in each coin's joined, adjusted USDT price (stablecoins, gold, wrapped and leveraged
    tokens left out). listed: coin -> months it was in the list; in_list marks a move in such a month."""
    out = []
    for ident, c in coins.items():
        why = excluded(ident, bases)
        if why and not why.startswith(("failed", "fan")):
            continue
        rows = adjusted_rows(c)
        for prev, cur in zip(rows, rows[1:]):
            ch = cur[1] / prev[1] - 1
            if ch > JUMP or ch < -JUMP:
                month = cur[0].strftime("%Y-%m")
                out.append({"coin": ident, "pair": cur[2], "day": cur[0].strftime("%Y-%m-%d"),
                            "change": round(float(ch), 3),
                            "in_list": month in listed.get(ident, ())})
    return sorted(out, key=lambda x: (not x["in_list"], x["coin"], x["day"]))


def main(out_dir: str) -> int:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    names = pairs()
    print(f"{len(names)} USDT and BTC pairs in the archive")
    with ThreadPoolExecutor(8) as pool:
        daily = dict(zip(names, pool.map(lambda p: klines(p, "1d"), names)))
    daily = {p: f for p, f in daily.items() if not f.empty}
    print(f"{len(daily)} pairs with daily candles before the hold-out")
    global SYMBOL_MAP
    SYMBOL_MAP, spin_notes = with_spinoffs(daily, SYMBOL_MAP)
    for n in spin_notes:
        print(n)
    coins, _btc = daily_table(daily)
    bases = {p[:-4] if p.endswith("USDT") else p[:-3] for p in daily}
    cache: dict = {}

    def hourly(pair, month):
        wanted = sorted({(month - pd.Timedelta(hours=h)).strftime("%Y-%m") for h in (1, HOURS)})
        for m in wanted:
            if (pair, m) not in cache:
                cache[(pair, m)] = klines(pair, "1h", [m])
        return pd.concat([cache[(pair, m)] for m in wanted]).sort_index()

    def gaps(month):
        return exchange_gaps(hourly("BTCUSDT", month), month)

    def hourly_check(pairs_now, month, pause):
        return joined_hour_stats([hourly(p, month) for p in pairs_now], month, gaps(month), pause)

    months = pd.date_range(FIRST_MONTH, LAST_MONTH, freq="MS", tz="UTC")
    lists, previous = [], None
    for m in months:
        x = month_list(coins, m, bases, hourly_check, previous)
        x["exchange_gap_hours"] = len(gaps(m))
        lists.append(x)
        previous = {p["coin"] for p in x["coins"]}
    for x in lists:
        print(f"{x['month']}: {len(x['coins'])} coins ({x['eligible']} eligible before the hourly check; "
              f"{x['exchange_gap_hours']} exchange-wide gap hours; hourly check skipped for "
              f"{len(x['hourly_check_skipped'])})")
    listed: dict = {}
    for x in lists:
        for p in x["coins"]:
            listed.setdefault(p["coin"], set()).add(x["month"])
    checks = map_checks(coins)
    for ck in checks:
        flag = "WRONG" if ck.get("wrong") else "review" if not ck["ok"] else "ok"
        print(f"MAP CHECK {flag}: {ck['old']}->{ck['new']} ratio {ck['ratio']:.6g} "
              f"{ck.get('old_last', '-')} -> {ck.get('new_first', '-')} step {ck.get('step', ck.get('note'))}")
    first_day = {p: f.index.min() for p, f in daily.items()}
    candidates = rename_candidates(lists, coins, first_day)
    for r in candidates:
        print(f"RENAME? {r['month']} {r['coin']} last {r['last_day']}: new pairs {', '.join(r['new_pairs'][:8])}")
    big_left = [(x["month"], k, why) for i, x in enumerate(lists[1:], 1)
                for k, why in x.get("left", {}).items()
                if k in {p["coin"] for p in sorted(lists[i - 1]["coins"], key=lambda p: -p["median_volume"])[:50]}]
    for month, k, why in big_left:
        print(f"TOP-50 LEFT {month} {k}: {why}")
    coin_info = {}
    for k in sorted(listed):
        c = coins[k]
        spans: dict = {}
        for u in c["usdt"]:
            spans.setdefault(u[4], [u[0], u[0]])[1] = u[0]
        coin_info[k] = {"pairs": {p: [a.strftime("%Y-%m-%d"), b.strftime("%Y-%m-%d")] for p, (a, b) in spans.items()},
                        "segments": segments(c),
                        "last_day": c["usdt"][-1][0].strftime("%Y-%m-%d"),
                        "months_listed": len(listed[k])}
        if halts(c):
            coin_info[k]["halts"] = halts(c)
        if k in DELISTED:
            coin_info[k]["delisting"] = {"announced": DELISTED[k][0], "source": DELISTED[k][1]}
        if k in MERGED:
            coin_info[k]["merged_into"] = MERGED[k]
    rules = {k: v for k, v in globals().items() if k in ("MIN_DAYS", "MEDIAN_DAYS", "MIN_VOLUME", "GAP_DAYS", "HOURS",
                                                          "MAX_QUIET", "TOP", "SYMBOL_MAP", "SPLITS", "MAX_PAUSE",
                                                          "SWING_VOLUME", "DAY_VOLUME", "DAY_P10_HOUR")}
    body = {"built_at": pd.Timestamp.now(tz="UTC").isoformat(), "holdout_from": str(HOLDOUT_FROM), "rules": rules,
            "symbol_sources": SYMBOL_SOURCES,
            "exclusions": {"stable_or_fiat": sorted(STABLE_OR_FIAT), "gold": sorted(GOLD),
                           "wrapped_or_staked": sorted(WRAPPED_OR_STAKED), "leveraged": LEVERAGED.pattern,
                           "fan_tokens": sorted(FAN_TOKENS), "failed": FAILED},
            "map_checks": checks, "rename_candidates": candidates, "top50_left": [{"month": m, "coin": k, "why": w} for m, k, w in big_left],
            "coins": coin_info, "months": lists, "spinoffs": spin_notes,
            "full_top100_from": next((x["month"] for x in lists if len(x["coins"]) >= TOP), None),
            "notes": [
                ("Before the full top 100, the list is every coin that met the rules, not a top 100: through 2018 and "
                 "2019 most Binance coins traded only against BTC, and rule 1 needs a USDT pair (2018-01 holds only "
                 "Bitcoin, as ETH had under 200 days on Binance). A study over those months must say it covers a "
                 "small set of large coins."),
                "The swing tier is a $1M median-volume floor; from 2021 every listed coin passes it.",
                "tradable_from: the coin is in a swap pause at the month's start and opens on its new pair that day.",
                "FAILED dates keep a coin out of later lists; they are not exit signals for a coin already held."]}
    text = json.dumps(body, indent=1, sort_keys=True, default=_plain)
    (out / "coin_list.json").write_text(text)
    (out / "jumps.json").write_text(json.dumps(jumps(coins, listed, bases), indent=1, default=_plain))
    digest = hashlib.sha256(text.encode()).hexdigest()
    (out / "coin_list.sha256").write_text(digest + "\n")
    in_list = [j for j in json.loads((out / "jumps.json").read_text()) if j["in_list"]]
    for j in in_list:
        print(f"JUMP IN LIST {j['coin']} {j['day']} {j['change']:+.1%} ({j['pair']})")
    print(f"frozen: sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "out/coin_list"))
