"""
Market data for the dashboard and the alert worker.

Crypto tries Yahoo Finance first, then CoinGecko OHLC.
Equities come from Yahoo Finance.
Both functions return (dataframe, error_message). error_message is None on success.
"""

from __future__ import annotations

import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

import requests
import pandas as pd


# CoinGecko ids are not Yahoo tickers. "polkadot" must become DOT-USD, not POLKADOT-USD.
YF_BY_COINGECKO_ID = {
    "bitcoin": "BTC-USD",
    "ethereum": "ETH-USD",
    "solana": "SOL-USD",
    "cardano": "ADA-USD",
    "ripple": "XRP-USD",
    "polkadot": "DOT-USD",
    "sui": "SUI-USD",
    "dogecoin": "DOGE-USD",
    "avalanche-2": "AVAX-USD",
    "chainlink": "LINK-USD",
    "litecoin": "LTC-USD",
    "tron": "TRX-USD",
    "shiba-inu": "SHIB-USD",
    "binancecoin": "BNB-USD",
    "the-open-network": "TON-USD",
    "stellar": "XLM-USD",
    "cosmos": "ATOM-USD",
    "uniswap": "UNI-USD",
    "near": "NEAR-USD",
    "aptos": "APT-USD",
    "internet-computer": "ICP-USD",
    "pepe": "PEPE-USD",
    "hedera-hashgraph": "HBAR-USD",
    "ethereum-classic": "ETC-USD",
    "bitcoin-cash": "BCH-USD",
    "arbitrum": "ARB-USD",
    "optimism": "OP-USD",
    "aave": "AAVE-USD",
    "maker": "MKR-USD",
    "filecoin": "FIL-USD",
    "injective-protocol": "INJ-USD",
    "sei-network": "SEI-USD",
    "bonk": "BONK-USD",
    "dogwifcoin": "WIF-USD",
    "floki": "FLOKI-USD",
    "matic-network": "MATIC-USD",
    "polygon-ecosystem-token": "POL-USD",
    "hyperliquid": "HYPE-USD",
    "render-token": "RENDER-USD",
    "fetch-ai": "FET-USD",
    "lido-dao": "LDO-USD",
    "mantle": "MNT-USD",
    "kaspa": "KAS-USD",
    "monero": "XMR-USD",
    "algorand": "ALGO-USD",
    "vechain": "VET-USD",
    "the-graph": "GRT-USD",
    "immutable-x": "IMX-USD",
    "bittensor": "TAO-USD",
    "jupiter-exchange-solana": "JUP-USD",
    "ondo-finance": "ONDO-USD",
    "worldcoin-wld": "WLD-USD",
}

# Yahoo retired the plain ticker for these. The number is Yahoo's own id.
YAHOO_TICKER_BY_ID = {
    "sui": "SUI20947-USD",
    "uniswap": "UNI7083-USD",
    "aptos": "APT21794-USD",
    # 25 Dec 2026: Yahoo's ARB-USD and JUP-USD are other coins; these match Binance on every shared day (1,373 and 1,059)
    "arbitrum": "ARB11841-USD",
    "jupiter-exchange-solana": "JUP29210-USD",
    "pepe": "PEPE24478-USD",
    "matic-network": "POL28321-USD",
    "polygon-ecosystem-token": "POL28321-USD",
    "hyperliquid": "HYPE32196-USD",
    "the-graph": "GRT6719-USD",
    "immutable-x": "IMX10603-USD",
    "bittensor": "TAO22974-USD",
}

# Tickers traders type, such as XLM, mapped back to the CoinGecko id used above.
COINGECKO_ID_BY_SYMBOL = {
    ticker.split("-")[0]: coin_id
    for coin_id, ticker in YF_BY_COINGECKO_ID.items()
}

# Common names whose CoinGecko id is not just the name with spaces turned into hyphens.
COINGECKO_ID_BY_NAME = {
    "avalanche": "avalanche-2",
    "binance": "binancecoin",
    "binance-coin": "binancecoin",
    "dogwifhat": "dogwifcoin",
    "fetch": "fetch-ai",
    "hedera": "hedera-hashgraph",
    "immutable": "immutable-x",
    "injective": "injective-protocol",
    "jupiter": "jupiter-exchange-solana",
    "lido": "lido-dao",
    "near-protocol": "near",
    "ondo": "ondo-finance",
    "polygon": "polygon-ecosystem-token",
    "render": "render-token",
    "sei": "sei-network",
    "shiba": "shiba-inu",
    "ton": "the-open-network",
    "toncoin": "the-open-network",
    "worldcoin": "worldcoin-wld",
}

_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; SignalsDashboard/1.0)"}


def _normalize_name(raw: str) -> str:
    text = (raw or "").strip().lower()
    text = text.replace("&", " and ")
    text = re.sub(r"[.']", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"[^a-z0-9-]", "", text)
    return re.sub(r"-+", "-", text).strip("-")


def _pretty_name(raw: str) -> str:
    return " ".join(part.capitalize() for part in re.split(r"[\s_-]+", (raw or "").strip()) if part)


def resolve_crypto_id(raw: str) -> str:
    """Accept a CoinGecko id (stellar), a ticker (XLM), or a name (Stellar)."""
    coin_id = (raw or "").strip().lower()
    if coin_id in YF_BY_COINGECKO_ID:
        return coin_id
    compact = re.sub(r"[^A-Za-z0-9]", "", coin_id).upper()
    if compact in COINGECKO_ID_BY_SYMBOL:
        return COINGECKO_ID_BY_SYMBOL[compact]
    name = _normalize_name(raw)
    if name in YF_BY_COINGECKO_ID:
        return name
    if name in COINGECKO_ID_BY_NAME:
        return COINGECKO_ID_BY_NAME[name]
    return coin_id


def find_crypto(raw: str) -> tuple[str, str] | None:
    """Resolve a ticker or name to (coin_id, label). None when nothing matches."""
    text = (raw or "").strip()
    if not text:
        return None
    coin_id = resolve_crypto_id(text)
    if coin_id in YF_BY_COINGECKO_ID:
        ticker = crypto_ticker(coin_id)
        if ticker and text.upper() == ticker:
            return coin_id, ticker
        return coin_id, _pretty_name(text)
    match = _search_coingecko(text)
    if not match:
        return None
    found_id, found_name, found_symbol = match
    if found_symbol and text.upper() == found_symbol.upper():
        return found_id, found_symbol.upper()
    return found_id, found_name or _pretty_name(text)


def _search_coingecko(query: str) -> tuple[str, str, str] | None:
    """Exact ticker, name, or id from CoinGecko search. Prefers the largest coin."""
    try:
        response = requests.get(
            "https://api.coingecko.com/api/v3/search",
            params={"query": query.strip()},
            headers=_HEADERS,
            timeout=15,
        )
    except requests.RequestException:
        return None
    if response.status_code != 200:
        return None
    coins = (response.json() or {}).get("coins") or []
    wanted_name = _normalize_name(query)
    wanted_symbol = re.sub(r"[^A-Za-z0-9]", "", query).upper()
    wanted_id = query.strip().lower()

    def rank(coin: dict) -> int:
        value = coin.get("market_cap_rank")
        return value if isinstance(value, int) else 10**9

    by_symbol = []
    by_name = []
    by_id = []
    for coin in coins:
        if not isinstance(coin, dict) or not coin.get("id"):
            continue
        symbol = str(coin.get("symbol") or "").upper()
        name = _normalize_name(str(coin.get("name") or ""))
        coin_id = str(coin.get("id") or "").lower()
        if wanted_symbol and symbol == wanted_symbol:
            by_symbol.append(coin)
        if wanted_name and name == wanted_name:
            by_name.append(coin)
        if coin_id in {wanted_id, wanted_name}:
            by_id.append(coin)
    pool = by_symbol or by_name or by_id
    if not pool:
        return None
    best = min(pool, key=rank)
    return str(best["id"]), str(best.get("name") or ""), str(best.get("symbol") or "").upper()


def crypto_ticker(raw: str) -> str | None:
    yahoo = YF_BY_COINGECKO_ID.get(resolve_crypto_id(raw))
    if not yahoo:
        return None
    return yahoo.split("-")[0]


def period_for_days(days: int) -> str:
    days = int(days or 200)
    if days <= 90:
        return "3mo"
    if days <= 180:
        return "6mo"
    if days <= 365:
        return "1y"
    if days <= 730:
        return "2y"
    if days <= 1825:
        return "5y"
    return "max"


def _flatten_columns(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = df.columns.get_level_values(0)
    return df


def _ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    df = _flatten_columns(df)
    renamed = df.rename(columns={
        "Open": "open",
        "High": "high",
        "Low": "low",
        "Close": "close",
        "Volume": "volume",
    })
    if any(column not in renamed.columns for column in ("open", "high", "low", "close")):
        return pd.DataFrame()
    if "volume" not in renamed.columns:
        renamed = renamed.copy()
        renamed["volume"] = 0
    out = renamed[["open", "high", "low", "close", "volume"]].apply(pd.to_numeric, errors="coerce")
    return out.dropna(subset=["open", "high", "low", "close"])


def _yahoo():
    import yfinance as yf
    return yf


# Share changes the price source has not adjusted for: an ADS ratio change (a reverse split for a US-listed foreign
# share) is often missed, so the history jumps (9 Dec 2026: Canaan's 1-for-25 on 4 Dec 2026, $0.12 -> $2.54 overnight,
# which made its Trend and Stretch meaningless). ticker -> [(first day at the new ratio, how many old shares make one
# new)]. Applied only while the jump is still in the source's data, so it stops by itself once the source adjusts.
SHARE_CHANGES = {"CAN": [("2026-12-04", 25.0)]}


def adjust_share_changes(ticker: str, df: pd.DataFrame) -> pd.DataFrame:
    """Earlier bars of a SHARE_CHANGES ticker restated in today's shares (prices times the ratio, volume divided)."""
    changes = SHARE_CHANGES.get(str(ticker or "").upper())
    if not changes or df is None or df.empty or "close" not in df.columns:
        return df
    out = df.copy()
    days = pd.DatetimeIndex(out.index)
    days = (days.tz_localize(None) if days.tz is not None else days).normalize()
    for day, ratio in changes:
        before, after = out[days < pd.Timestamp(day)], out[days >= pd.Timestamp(day)]
        if before.empty or after.empty:
            continue
        jump = float(after["close"].iloc[:3].median()) / max(float(before["close"].iloc[-3:].median()), 1e-12)
        if jump < ratio / 3:                      # the source has adjusted already
            continue
        mask = days < pd.Timestamp(day)
        for c in ("open", "high", "low", "close"):
            out.loc[mask, c] = out.loc[mask, c] * ratio
        if "volume" in out.columns:
            out["volume"] = out["volume"].astype(float)      # whole numbers can't hold the divided ones (pandas 3)
            out.loc[mask, "volume"] = out.loc[mask, "volume"] / ratio
    return out


LATE_DAYS = 5          # how far back a late session is filled (older blanks are left to the price health check)


_LATE_OPENS: dict = {}      # (symbol, day) -> (open, when its last 5-minute bar began), so a running app asks once


def _five_minute_bars(symbol: str, zone) -> pd.DataFrame:
    bars = _ohlcv(_yahoo().Ticker(symbol).history(period="5d", interval="5m", auto_adjust=False, prepost=False))
    return bars.tz_convert(zone) if len(bars) and bars.index.tz is not None else pd.DataFrame()


def fill_late_session(symbol: str, raw: pd.DataFrame, meta: dict | None) -> pd.DataFrame:
    """Yahoo's daily rows with the newest finished session put back when Yahoo publishes it late.

    After New York closes Yahoo often keeps the day's row but leaves its prices blank for hours (16 Dec 2026: still
    blank at 06:50 UTC), so the app lost a day it had been showing. Yahoo's own quote has that session's official
    close, high and low all along; its open is the first 5-minute bar's. Only a quote of that very day is used.
    The dollar index's row can be left out altogether instead: that day is put together from its 5-minute bars, 18:00
    to 17:00 New York, which end within 0.02% of Yahoo's daily closes (11 and 14 Dec 2026).
    Prices and charts use Yahoo's own row again from the first refresh after Yahoo publishes it. raw is as Yahoo gave it
    (Open, High, Low, Close, Volume); on any doubt it is returned unchanged."""
    name = str(symbol or "").upper()
    if name.endswith("=F") and raw is not None and len(raw) and "Close" in raw.columns:
        return _rebuild_short_future(name, raw)
    if name.endswith("=X") and raw is not None and len(raw) and "Close" in raw.columns:
        return currency_days(name, raw, meta or {})
    if raw is None or raw.empty or "=" in name or name.endswith("-USD"):      # round-the-clock markets: no session
        return raw
    if "Close" not in raw.columns or getattr(raw.index, "tz", None) is None:
        return raw
    try:
        return _fill_dropped_day(name, raw) if name.endswith(".NYB") else _fill_blank_day(name, raw, meta or {})
    except Exception as exc:
        print(f"Late session of {name} not filled: {type(exc).__name__}: {str(exc)[:160]}")
        return raw


# 27 Dec 2026: Yahoo's daily row of a currency has the day's true open, high and low, but its close is the price as the day
# BEGINS (open and close are the same number), so every close was a day late: "24 December" was the evening of the 23rd.
# Measured on all 15 pairs over two years against Yahoo's own hourly prices, the Federal Reserve's noon rates (since 2010)
# and Binance's euro. The dollar index and futures are right. The fault shows in the rows themselves, so a row is only
# changed where the rows around it have it: older years that are right, or rows Yahoo corrects one day, are left alone.
def currency_days(symbol: str, raw: pd.DataFrame, meta: dict) -> pd.DataFrame:
    """Yahoo's daily rows of a currency pair with each day's own closing price: the next row's opening price, which is the
    same moment (midnight in London). A Friday takes its saved last price (currency_closes.py); one not saved yet takes
    Monday's open, kept within Friday's own high and low. The yuan's rows are mostly one price all day: there the high and
    low are widened to hold the close. The newest day takes Yahoo's quote of that same day, or its last hourly price.
    Weekend rows are only the last price again, so they are used for that and left out."""
    prices = ["Open", "High", "Low", "Close"]
    rows = raw[raw[prices].notna().all(axis=1)].sort_index()
    if len(rows) < 2:
        return raw
    body, span = (rows["Close"] - rows["Open"]).abs(), rows["High"] - rows["Low"]
    typical = lambda s: s.rolling(41, center=True, min_periods=1).median()        # noqa: E731
    late = typical(body) <= 0.12 * typical(span)                                  # a real day's body is about half its range
    following = rows["Open"].shift(-1)
    close = rows["Close"].where(~late | following.isna(), following)
    import currency_closes

    # A row whose next one isn't the next weekday (a blank row between, or the newest) has no opening price to borrow.
    ahead = pd.Series([(b.date() - a.date()).days for a, b in zip(rows.index, rows.index[1:])] + [None], index=rows.index, dtype=float)
    weekend = rows.index.dayofweek == 4
    lonely = late & (ahead.isna() | (ahead > pd.Series([3 if f else 1 for f in weekend], index=rows.index)))
    saved = currency_closes.fridays(symbol)
    known = pd.Series([saved.get(d.date().isoformat(), float("nan")) for d in rows.index], index=rows.index, dtype=float).where(late)
    close = known.fillna(close)
    zone, weekday = rows.index.tz or "UTC", (rows.index.dayofweek < 5).copy()
    today = pd.Timestamp.now(tz=zone).date()
    at, price = meta.get("regularMarketTime"), pd.to_numeric(meta.get("regularMarketPrice"), errors="coerce")
    if at is not None:
        at = pd.Timestamp(at, unit="s", tz="UTC") if isinstance(at, (int, float)) else pd.Timestamp(at)
        at = (at.tz_localize("UTC") if at.tzinfo is None else at).tz_convert(zone).date()
    for n in [k for k, wanted in enumerate((lonely & known.isna()).tolist()) if wanted][-3:]:
        day, newest = rows.index[n].date(), n == len(rows) - 1
        if not weekday[n] or not newest and (today - day).days > 7:                 # an older one keeps the next open
            continue
        if at == day and pd.notna(price) and price > 0:                             # Yahoo's quote, of that very day only
            close.iloc[n] = float(price)
            continue
        last = currency_closes.day_end(symbol, day, zone) if day < today else None
        if last:
            close.iloc[n] = last
        elif newest and day < today:
            print(f"{symbol}: no closing price for {day}, so that day is left out")
            weekday[n] = False
    out = rows.copy()
    out["Close"] = close.astype(float)
    changed = (late & (out["Close"] != rows["Close"])).to_numpy()
    friday = (rows.index.dayofweek == 4) & following.notna().to_numpy() & (span > 0).to_numpy() & known.isna().to_numpy()
    held = changed & friday
    out.loc[held, "Close"] = out.loc[held, "Close"].clip(out.loc[held, "Low"], out.loc[held, "High"])
    out.loc[changed, "High"] = out.loc[changed, ["High", "Close"]].max(axis=1)
    out.loc[changed, "Low"] = out.loc[changed, ["Low", "Close"]].min(axis=1)
    if "Adj Close" in out.columns:
        out["Adj Close"] = out["Close"]
    return out[weekday]


def _fill_blank_day(symbol: str, raw: pd.DataFrame, meta: dict) -> pd.DataFrame:
    prices = ["Open", "High", "Low", "Close"]
    blank = raw[prices].isna().any(axis=1)
    at = meta.get("regularMarketTime")
    if not blank.iloc[-2:].any() or at is None:
        return raw
    at = pd.Timestamp(at, unit="s", tz="UTC") if isinstance(at, (int, float)) else pd.Timestamp(at)
    if at.tzinfo is None:
        return raw
    at = at.tz_convert(raw.index.tz)
    rows = [d for d in raw.index[-2:][blank.iloc[-2:]] if d.date() == at.date()]      # the quote's own day only
    if not rows:
        return raw
    row = rows[-1]
    close, high, low = (pd.to_numeric(meta.get(k), errors="coerce")
                        for k in ("regularMarketPrice", "regularMarketDayHigh", "regularMarketDayLow"))
    if not 0 < low <= close <= high:                                # also refuses a missing number
        return raw
    before = raw["Close"][raw.index < row].dropna()
    if len(before) and not 0.55 < close / float(before.iloc[-1]) < 1.8:
        return raw                                                  # may be a share split: wait for Yahoo's own row
    key = (symbol, row.date())
    if key not in _LATE_OPENS:
        fine = _five_minute_bars(symbol, raw.index.tz)
        fine = fine[fine.index.date == row.date()] if len(fine) else fine
        if fine.empty:
            return raw
        found = (float(fine["open"].iloc[0]), fine.index[-1])
        if at < found[1]:
            return raw                                              # a quote from before the close isn't the close
        if pd.Timestamp.now(tz="UTC") - found[1] > pd.Timedelta(hours=1):      # the session is over: no more bars
            while len(_LATE_OPENS) >= 500:
                _LATE_OPENS.pop(next(iter(_LATE_OPENS)))
            _LATE_OPENS[key] = found
    else:
        found = _LATE_OPENS[key]
        if at < found[1]:
            return raw
    out = raw.copy()
    out[prices] = out[prices].astype(float)
    out.loc[row, prices] = [min(max(found[0], low), high), high, low, close]
    return out


def _fill_dropped_day(symbol: str, raw: pd.DataFrame) -> pd.DataFrame:
    from price_health import last_finished, trading_day

    now = pd.Timestamp.now(tz="UTC")
    last = last_finished("Stock", now.to_pydatetime())
    have = set(raw.index[raw["Close"].notna()].date)
    days = [d.date() for d in pd.date_range(end=pd.Timestamp(last), periods=LATE_DAYS)]
    lost = [d for d in days if trading_day(d) and d not in have and d > min(have, default=last)]
    if not lost:
        return raw
    fine = _five_minute_bars(symbol, "America/New_York")
    rows = {}
    for d in lost:
        end = pd.Timestamp(d).tz_localize("America/New_York") + pd.Timedelta(hours=17)
        if end > now:                                                             # still trading until 17:00
            continue
        day = fine[(fine.index >= end - pd.Timedelta(hours=23)) & (fine.index < end)] if len(fine) else fine
        if len(day) and day.index[-1] >= end - pd.Timedelta(minutes=30):          # traded up to its close
            rows[pd.Timestamp(d).tz_localize(raw.index.tz)] = {
                "Open": day["open"].iloc[0], "High": day["high"].max(), "Low": day["low"].min(),
                "Close": day["close"].iloc[-1], "Volume": 0}
    if not rows:
        return raw
    kept = raw[~raw.index.isin(list(rows))]
    return pd.concat([kept, pd.DataFrame.from_dict(rows, orient="index")]).sort_index()


# 19-20 Dec 2026: Yahoo's daily series for cocoa futures (CC=F) came back as a single row for every range, while its
# hourly bars were complete (Yahoo had just moved the continuous ticker from the March to the May contract). With one
# row the refresh refused the download, so the stored prices stopped at Friday. When a continuous future's daily series
# is that short, its daily bars are put together from the hourly ones (Yahoo keeps about 2 years of those). A futures
# session runs from 18:00 to 17:00 New York time and is dated by the day it ends. Yahoo's own daily rows are used
# again as soon as it gives enough of them.
SHORT_FUTURE_ROWS = 15


def _rebuild_short_future(symbol: str, raw: pd.DataFrame) -> pd.DataFrame:
    if raw["Close"].notna().sum() >= SHORT_FUTURE_ROWS or getattr(raw.index, "tz", None) is None:
        return raw
    try:
        hourly = _yahoo().Ticker(symbol).history(period="730d", interval="1h", auto_adjust=False, prepost=False)
    except Exception as exc:
        print(f"Hourly bars of {symbol} not read: {type(exc).__name__}: {str(exc)[:160]}")
        return raw
    daily = daily_from_hourly(hourly, raw.index.tz)
    if len(daily) < SHORT_FUTURE_ROWS:
        return raw
    print(f"{symbol}: Yahoo gave {len(raw)} daily rows; {len(daily)} put together from its hourly bars")
    return daily


def daily_from_hourly(hourly: pd.DataFrame, tz) -> pd.DataFrame:
    """Daily futures bars (Open, High, Low, Close, Volume) from hourly ones: 18:00 to 17:00 New York, dated by the day
    the session ends, at midnight in `tz` like Yahoo's daily rows."""
    if hourly is None or hourly.empty or getattr(hourly.index, "tz", None) is None:
        return pd.DataFrame()
    bars = _flatten_columns(hourly).dropna(subset=["Open", "High", "Low", "Close"])
    if bars.empty:
        return pd.DataFrame()
    ny = bars.index.tz_convert("America/New_York")
    day = (ny + pd.Timedelta(hours=6)).normalize().tz_localize(None)
    vol = bars["Volume"] if "Volume" in bars.columns else pd.Series(0, index=bars.index)
    out = pd.DataFrame({"Open": bars["Open"].groupby(day).first(), "High": bars["High"].groupby(day).max(),
                        "Low": bars["Low"].groupby(day).min(), "Close": bars["Close"].groupby(day).last(),
                        "Volume": vol.groupby(day).sum()})
    out = out[out.index.dayofweek < 5]
    out.index = pd.DatetimeIndex(out.index).tz_localize(tz)
    return out


def _history_from_yahoo(ticker: str, period: str, dividends: bool = False) -> pd.DataFrame:
    """Daily prices as traded: splits applied, dividends not, the same as the chart (price_basis.py). dividends: also
    adj_close, the close lowered for every later dividend, for working out what an owner earned."""
    import futures_rolls

    if futures_rolls.covers(ticker):                      # a commodity: one contract at a time, without the jumps between them
        out = _ohlcv(futures_rolls.daily(ticker, period=period))
        return out.assign(adj_close=out["close"]) if dividends else out
    source = _yahoo().Ticker(ticker)
    df = source.history(period=period, auto_adjust=False)
    if df is None or df.empty:
        return pd.DataFrame()
    filled = fill_late_session(ticker, df, getattr(source, "history_metadata", None))
    out = adjust_share_changes(ticker, _ohlcv(filled))
    if dividends and "Adj Close" in df.columns:
        raw = _flatten_columns(df)
        part = (raw["Adj Close"] / raw["Close"]).where(raw["Close"] > 0)
        part = part[~part.index.duplicated(keep="last")].reindex(out.index).ffill().fillna(1.0)     # a late day: none since
        out["adj_close"] = out["close"] * part
    return out


COIN_LIST_SYMBOLS: dict[str, str] = {}      # coin id -> symbol, from the crypto universe (shared_refresh.with_crypto_sources)


def _coingecko_symbol(coin_id: str) -> str | None:
    import binance_data as bn

    symbol = (bn.coingecko_coin(coin_id) or {}).get("symbol")         # one answer serves the symbol and the price check
    return str(symbol).upper() if symbol else None


def _coingecko_days(days: int) -> int:
    allowed = (1, 7, 14, 30, 90, 180, 365)
    return min(allowed, key=lambda choice: abs(choice - int(days or 180)))


def _coingecko_ohlc(coin_id: str, days: int) -> pd.DataFrame:
    """Real open/high/low/close candles. Volume is not included by this endpoint."""
    response = requests.get(
        f"https://api.coingecko.com/api/v3/coins/{coin_id}/ohlc",
        params={"vs_currency": "usd", "days": _coingecko_days(days)},
        headers=_HEADERS,
        timeout=15,
    )
    if response.status_code != 200:
        return pd.DataFrame()
    rows = response.json()
    if not isinstance(rows, list) or not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
    df = df.set_index("timestamp")
    df["volume"] = 0
    return _ohlcv(df)


SAME_COIN_TOLERANCE = 0.15     # Yahoo's and Binance's closes on the same days may differ this much (median)


def _plain(at) -> pd.Timestamp:
    at = pd.Timestamp(at)
    return at.tz_convert("UTC").tz_localize(None) if at.tzinfo else at


def _same_coin(df: pd.DataFrame, recent: pd.DataFrame | None) -> bool:
    """Whether Yahoo's history is the same coin as Binance's candles: their closes on the last shared days (up to 10)
    agree within SAME_COIN_TOLERANCE. With no Binance candles there is nothing to compare; with no shared day it is not
    confirmed, so no (25 Dec 2026: a dead coin's history that ended before this one was listed was taken for it)."""
    if recent is None or recent.empty or df is None or df.empty:
        return True
    def days(frame):
        c = frame["close"].copy()
        if getattr(c.index, "tz", None) is not None:
            c.index = pd.DatetimeIndex(c.index).tz_convert(None)
        c.index = pd.DatetimeIndex(c.index).normalize()
        return c
    y, b = days(df), days(recent)
    shared = y.index.intersection(b.index)
    shared = shared[:-1] if len(shared) > 1 else shared          # today's bar is still forming on both
    shared = shared[-10:]
    if not len(shared):
        return False
    yv = y[~y.index.duplicated(keep="last")].reindex(shared).astype(float)
    bv = b[~b.index.duplicated(keep="last")].reindex(shared).astype(float)
    ratio = (yv / bv).replace([float("inf"), -float("inf")], float("nan")).dropna()
    if ratio.empty:
        return True
    return abs(float(ratio.median()) - 1) <= SAME_COIN_TOLERANCE


def _fill_recent(df: pd.DataFrame, recent: pd.DataFrame | None) -> pd.DataFrame:
    """Yahoo's longer history with Binance's candles from Binance's first day on, when Yahoo has lost a recent day."""
    if recent is None or recent.empty or df.empty:
        return df
    if getattr(df.index, "tz", None) is not None:
        df = df.copy()
        df.index = pd.DatetimeIndex(df.index).tz_convert(None)
    days = pd.DatetimeIndex(df.index).normalize()
    tail = days[days >= days[-1] - pd.Timedelta(days=7)]
    if len(tail) >= len(pd.date_range(tail[0], tail[-1], freq="D")):
        return df                                                   # no day missing
    first = pd.Timestamp(recent.index[0])
    older = df[pd.DatetimeIndex(df.index) < first]
    return pd.concat([older, recent])


GAP_DAYS = 14          # how far back a lost day is filled from CoinGecko


def _missing_recent_days(df: pd.DataFrame, now: pd.Timestamp | None = None) -> list[pd.Timestamp]:
    """Finished UTC days in the last GAP_DAYS that the history doesn't hold (after its own first day)."""
    if df is None or df.empty:
        return []
    days = set(pd.DatetimeIndex(df.index).normalize())
    now = pd.Timestamp(now) if now is not None else pd.Timestamp.now(tz="UTC")
    today = (now.tz_convert(None) if now.tzinfo else now).normalize()
    if max(days) < today - pd.Timedelta(days=3):
        return []                       # a history that stopped long ago is not patched with recent days after a gap
    first = min(days)
    return [d for d in pd.date_range(today - pd.Timedelta(days=GAP_DAYS), today - pd.Timedelta(days=1), freq="D")
            if d >= first and d not in days]


def _coingecko_daily(coin_id: str) -> pd.DataFrame:
    """CoinGecko's last 14 days as whole UTC days: open, high, low and close from its 4-hour candles (a day counts
    only with all six), and the 24-hour volume in US dollars as it stood at the day's end."""
    candles = requests.get(f"https://api.coingecko.com/api/v3/coins/{coin_id}/ohlc",
                           params={"vs_currency": "usd", "days": GAP_DAYS}, headers=_HEADERS, timeout=15)
    if candles.status_code != 200 or not isinstance(candles.json(), list) or not candles.json():
        print(f"CoinGecko days for {coin_id}: HTTP {candles.status_code}")
        return pd.DataFrame()
    c = pd.DataFrame(candles.json(), columns=["t", "open", "high", "low", "close"])
    c["t"] = pd.to_datetime(c["t"], unit="ms")                       # each 4-hour candle is stamped at its close
    c["day"] = (c["t"] - pd.Timedelta(milliseconds=1)).dt.normalize()
    g = c.sort_values("t").groupby("day")
    out = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                        "close": g["close"].last(), "n": g.size()})
    out = out[out["n"] >= 6].drop(columns="n")
    out["volume"] = 0.0
    try:
        chart = requests.get(f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart",
                             params={"vs_currency": "usd", "days": GAP_DAYS, "interval": "daily"}, headers=_HEADERS, timeout=15)
        if chart.status_code == 200:
            for ms, vol in (chart.json() or {}).get("total_volumes") or []:
                day = (pd.to_datetime(ms, unit="ms") - pd.Timedelta(milliseconds=1)).normalize()
                if day in out.index and vol:
                    out.loc[day, "volume"] = float(vol)
    except Exception:
        pass
    return out


def _fill_from_coingecko(df: pd.DataFrame, coin_id: str, now: pd.Timestamp | None = None) -> pd.DataFrame:
    """A recent day neither Binance nor Yahoo has (29 Nov 2026: Monero and Maxxing lost 28 Nov at Yahoo's source, and
    neither is on Binance) is filled from CoinGecko. Only missing days are added; days already held are never changed."""
    if getattr(df.index, "tz", None) is not None:      # Yahoo's days carry UTC; CoinGecko's are plain UTC days
        df = df.copy()
        df.index = pd.DatetimeIndex(df.index).tz_convert(None)
    missing = _missing_recent_days(df, now)
    if not missing:
        return df
    try:
        cg = _coingecko_daily(coin_id)
    except Exception as exc:
        print(f"CoinGecko days for {coin_id}: {type(exc).__name__}")
        return df
    add = cg[cg.index.isin(missing)] if not cg.empty else cg
    if add.empty:
        return df
    return pd.concat([df, add[df.columns.intersection(add.columns)]]).sort_index()


def with_day_ticker(frame: pd.DataFrame, tick: dict | None) -> pd.DataFrame:
    """The latest price on today's (forming) daily bar, and the price 24 hours earlier beside it ("p24"), so the
    day's change is the last 24 hours (binance_data.day_tickers). Unchanged when the last bar isn't today's."""
    if not tick or frame is None or frame.empty:
        return frame
    last = frame.index[-1]
    today = pd.Timestamp(tick["at"]).tz_convert(None).normalize()
    if pd.Timestamp(last).normalize() != today:
        return frame
    out = frame.copy()
    i = out.index[-1]
    out.loc[i, "close"] = tick["last"]
    out.loc[i, "high"] = max(float(out.loc[i, "high"]), tick["last"])
    out.loc[i, "low"] = min(float(out.loc[i, "low"]), tick["last"])
    out["p24"] = float("nan")
    out.loc[i, "p24"] = tick["open"]
    return out


def fetch_crypto_data(coin_id: str, days: int = 200, symbol: str | None = None) -> tuple[pd.DataFrame, str | None]:
    df, err = _fetch_crypto(coin_id, days, symbol)
    if err is None and not df.empty:
        try:                    # the filler only ever adds days: anything going wrong in it leaves the prices as fetched
            df = _fill_from_coingecko(df, resolve_crypto_id((coin_id or "").strip()) or coin_id)
        except Exception as exc:
            print(f"CoinGecko days for {coin_id}: {type(exc).__name__}")
    return df, err


def _fetch_crypto(coin_id: str, days: int = 200, symbol: str | None = None) -> tuple[pd.DataFrame, str | None]:
    entered = (coin_id or "").strip()
    coin_id = resolve_crypto_id(entered)
    if not coin_id:
        return pd.DataFrame(), "Missing crypto id."

    period = period_for_days(days)
    ticker = YAHOO_TICKER_BY_ID.get(coin_id) or YF_BY_COINGECKO_ID.get(coin_id)
    guessed = ticker is None             # from here on a symbol alone: never believed without a price check (W9)
    yahoo_error = None

    if ticker is None:
        # 11 Dec 2026: CoinGecko often turns the worker away (429, too many requests from shared GitHub machines).
        # Its answer used to replace the symbol we were given, so a refusal left no symbol at all, no Binance pair was
        # tried, and Stacks and Midnight went unpriced on every pass. A refusal now keeps the symbol we already had.
        try:
            # 24 Dec 2026: the coin list's own symbol when it has the coin; CoinGecko is asked only for the rest. The
            # symbol we were given can come from a watchlist label, so it is only the last resort.
            symbol = COIN_LIST_SYMBOLS.get(coin_id) or _coingecko_symbol(coin_id) or symbol
        except Exception as exc:
            yahoo_error = str(exc)
        if symbol:
            ticker = f"{symbol}-USD"

    # Binance's own daily candles first (29 Nov 2026): exact UTC days, as the app says ("Prices from Binance"). Yahoo's
    # crypto days can lose a day for some hours after midnight UTC (28 Nov 2026: Bitcoin's bars went 27, 29, so the
    # readings stood on 27 Nov all day). Yahoo is used when Binance doesn't list the coin or has too short a history,
    # and then any missing recent days are filled from Binance.
    recent = None
    pair = None
    try:
        import binance_data as bn

        # The Binance pair from the coin's plain symbol: Yahoo's own ticker can carry a number (APT21794-USD for Aptos),
        # so the plain one (APT-USD), and the symbol on the watchlist ("Aptos (APT)"), are tried as well.
        # A symbol from the watchlist or CoinGecko counts only when the prices agree (binance_data.checked_pair).
        for cand in (None,) if guessed else (ticker, YF_BY_COINGECKO_ID.get(coin_id)):
            pair = pair or bn.checked_pair(coin_id, cand)
        if pair:
            raw = bn.klines(pair, "1D", pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=int(days) + 2))
            if raw is not None and len(raw) >= 16:
                raw.index = raw.index.tz_convert(None)
                recent = with_day_ticker(_ohlcv(raw), bn.day_ticker(pair))
                if len(recent) >= min(int(days) - 5, 500):
                    return recent, None
    except Exception as exc:
        yahoo_error = str(exc)

    if ticker:
        try:
            df = _history_from_yahoo(ticker, period)
            if len(df) >= 15 and not _same_coin(df, recent):
                # 12 Dec 2026: OpenEden (EDEN) is on Binance only since Sept 2025, so a long history fell back to Yahoo's
                # EDEN-USD, which is another coin (Eden Network, about $0.001 against OpenEden's $0.10), and its prices
                # were stored as OpenEden's. Yahoo is used only when it agrees with the coin's own Binance prices.
                yahoo_error = f"Yahoo's {ticker} is a different coin from Binance's {pair}."
            elif len(df) >= 15 and recent is None and (pd.Timestamp.now(tz="UTC").tz_localize(None) - _plain(df.index[-1])).days > 10:
                yahoo_error = f"Yahoo's {ticker} stopped on {df.index[-1]:%d %b %Y}."
            elif len(df) >= 15 and guessed and recent is None and bn.same_coin(coin_id, float(df["close"].iloc[-1])) is not True:
                yahoo_error = f"Yahoo's {ticker} could not be confirmed as this coin."
            elif len(df) >= 15:
                return _fill_recent(df, recent), None
            else:
                yahoo_error = f"Yahoo returned too little history for {ticker}."
        except Exception as exc:
            yahoo_error = str(exc)
    if recent is not None and len(recent) >= 15:
        return recent, None

    try:
        df = _coingecko_ohlc(coin_id, days)
        if len(df) >= 15:
            return df, None
    except Exception as exc:
        yahoo_error = str(exc)

    detail = f" ({yahoo_error})" if yahoo_error else ""
    return pd.DataFrame(), (
        f"No price history for '{entered or coin_id}'. Use a ticker such as XLM or a CoinGecko id such as stellar.{detail}"
    )


def fetch_stock_data(ticker: str, period: str = "1y", dividends: bool = False) -> tuple[pd.DataFrame, str | None]:
    ticker = (ticker or "").strip().upper()
    if not ticker:
        return pd.DataFrame(), "Missing ticker."
    try:
        df = _history_from_yahoo(ticker, period, **({"dividends": True} if dividends else {}))
    except Exception as exc:
        return pd.DataFrame(), f"Could not load {ticker}: {exc}"
    if len(df) < 15:
        return pd.DataFrame(), f"No price history for {ticker}. Check the ticker symbol."
    return df, None


def get_current_price_crypto(coin_id: str) -> float | None:
    coin_id = resolve_crypto_id(coin_id)
    try:
        response = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={"ids": coin_id, "vs_currencies": "usd"},
            headers=_HEADERS,
            timeout=5,
        )
        return response.json().get(coin_id, {}).get("usd")
    except Exception:
        return None


_LOGO_MISS: set[str] = set()
# Coins CoinGecko gave no logo for, or a failed lookup, and when. They are not asked again for an hour.
_CRYPTO_LOGO_MISS: dict[str, float] = {}
_CRYPTO_LOGO_RETRY_SECONDS = 3600


def _https_logo(url) -> str:
    if not isinstance(url, str):
        return ""
    cleaned = url.strip()
    if not cleaned.startswith("https://") or len(cleaned) > 500:
        return ""
    if any(mark in cleaned for mark in (" ", '"', "'", "<", ">", "\\")):
        return ""
    return cleaned


def finnhub_api_key() -> str:
    """Finnhub key from the environment, or from the Streamlit secrets."""
    key = (os.getenv("FINNHUB_API_KEY") or "").strip()
    if key:
        return key
    try:
        import streamlit as st
        key = str(st.secrets["finnhub"]["api_key"]).strip()
    except Exception:
        return ""
    if key:
        os.environ["FINNHUB_API_KEY"] = key
    return key


def _finite_cap(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number <= 0:
        return None
    return number


def format_market_cap(value) -> str:
    """Compact dollar size, such as $1.65T or $4.10B. A dash when unknown."""
    number = _finite_cap(value)
    if number is None:
        return "—"
    for suffix, scale in (("T", 1e12), ("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if number >= scale:
            shown = number / scale
            if shown >= 100:
                text = f"{shown:.0f}"
            elif shown >= 10:
                text = f"{shown:.1f}"
            else:
                text = f"{shown:.2f}"
            return f"${text}{suffix}"
    return f"${number:,.0f}"


def parse_crypto_stats(payload) -> dict[str, dict]:
    """Market cap and market-cap rank for each coin in a CoinGecko markets answer."""
    found = {}
    for item in payload or []:
        if not isinstance(item, dict):
            continue
        coin_id = str(item.get("id") or "").strip().lower()
        if not coin_id:
            continue
        cap = _finite_cap(item.get("market_cap"))
        rank = item.get("market_cap_rank")
        rank = rank if isinstance(rank, int) and not isinstance(rank, bool) and rank > 0 else None
        if cap is not None or rank is not None:
            found[coin_id] = {"cap": cap, "rank": rank}
    return found


def crypto_market_stats(coin_ids) -> dict[str, dict]:
    """Latest USD market cap and rank from CoinGecko. One request for the whole list."""
    ids = []
    for coin_id in coin_ids or []:
        cleaned = str(coin_id or "").strip().lower()
        if cleaned and cleaned not in ids:
            ids.append(cleaned)
    if not ids:
        return {}
    try:
        response = requests.get(
            "https://api.coingecko.com/api/v3/coins/markets",
            params={
                "vs_currency": "usd",
                "ids": ",".join(ids),
                "per_page": min(len(ids), 250),
                "page": 1,
                "sparkline": "false",
            },
            headers=_HEADERS,
            timeout=15,
        )
    except Exception:
        return {}
    if response.status_code != 200:
        return {}
    try:
        return parse_crypto_stats(response.json())
    except ValueError:
        return {}


def crypto_market_caps(coin_ids) -> dict[str, float]:
    """Latest USD market cap from CoinGecko. One request for the whole list."""
    return {
        coin_id: stats["cap"]
        for coin_id, stats in crypto_market_stats(coin_ids).items()
        if stats.get("cap") is not None
    }


def _stock_market_cap(symbol: str) -> float | None:
    try:
        value = _yahoo().Ticker(symbol).fast_info.market_cap
    except Exception:
        return None
    return _finite_cap(value)


def stock_market_caps(tickers) -> dict[str, float]:
    """Latest USD market cap from Yahoo. Missing tickers are left out."""
    symbols = []
    for ticker in tickers or []:
        symbol = str(ticker or "").strip().upper()
        if symbol and symbol not in symbols:
            symbols.append(symbol)
    if not symbols:
        return {}
    found = {}
    workers = min(6, len(symbols))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for symbol, cap in zip(symbols, pool.map(_stock_market_cap, symbols)):
            if cap is not None:
                found[symbol] = cap
    return found


def crypto_logo_urls(coin_ids) -> dict[str, str]:
    """Small CoinGecko image for each coin. One request for the whole list."""
    ids = []
    for coin_id in coin_ids or []:
        cleaned = str(coin_id or "").strip().lower()
        if cleaned and cleaned not in ids:
            if time.time() - _CRYPTO_LOGO_MISS.get(cleaned, 0.0) < _CRYPTO_LOGO_RETRY_SECONDS:
                continue
            ids.append(cleaned)
    if not ids:
        return {}
    asked = time.time()
    try:
        response = requests.get(
            "https://api.coingecko.com/api/v3/coins/markets",
            params={
                "vs_currency": "usd",
                "ids": ",".join(ids),
                "per_page": min(len(ids), 250),
                "page": 1,
                "sparkline": "false",
            },
            headers=_HEADERS,
            timeout=15,
        )
    except Exception:
        for coin_id in ids:
            _CRYPTO_LOGO_MISS[coin_id] = asked
        return {}
    if response.status_code != 200:
        for coin_id in ids:
            _CRYPTO_LOGO_MISS[coin_id] = asked
        return {}
    found = {}
    for item in response.json() or []:
        if not isinstance(item, dict):
            continue
        url = _https_logo(item.get("image"))
        coin_id = str(item.get("id") or "").strip().lower()
        if coin_id and url:
            found[coin_id] = url
    for coin_id in ids:
        if coin_id not in found:
            _CRYPTO_LOGO_MISS[coin_id] = asked
    return found


PARQET_LOGO = "https://assets.parqet.com/logos/symbol/{symbol}?format=png"


def _parqet_logo(symbol: str) -> str:
    """Parqet's free logo by Yahoo-style symbol (SIE.DE, MANTA.HE, AAPL), kept only when it really is a picture
    (a missing one answers 404). Covers European listings that Finnhub's free plan doesn't."""
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9.\-]{0,19}", symbol):
        return ""
    url = PARQET_LOGO.format(symbol=symbol)
    try:
        response = requests.get(url, headers=_HEADERS, timeout=10)
    except Exception:
        return ""
    kind = str(response.headers.get("content-type") or "").lower()
    if response.status_code != 200 or not kind.startswith("image/") or len(response.content or b"") < 300:
        return ""
    return url


def stock_logo_url(ticker: str) -> str:
    """Logo address from Finnhub's company profile (US shares on the free plan), else Parqet's logo for the symbol.
    Empty when neither has one."""
    symbol = str(ticker or "").strip().upper()
    if not symbol or symbol in _LOGO_MISS:
        return ""
    logo = ""
    key = finnhub_api_key()
    if key:
        try:
            response = requests.get(
                "https://finnhub.io/api/v1/stock/profile2",
                params={"symbol": symbol, "token": key},
                timeout=10,
            )
            if response.status_code == 200:
                logo = _https_logo((response.json() or {}).get("logo"))
        except Exception:
            logo = ""
    if not logo:
        logo = _parqet_logo(symbol)
    if not logo:
        _LOGO_MISS.add(symbol)
    return logo


def get_current_price_stock(ticker: str) -> float | None:
    try:
        stock = _yahoo().Ticker(ticker)
        return stock.fast_info.get("last_price") or stock.info.get("regularMarketPrice")
    except Exception:
        return None


# ---------------------------------------------------------------- asset search
# Used by the Add crypto and Add stock boxes: type a few letters, pick from real matches.
_SEARCH_CACHE: dict = {}
_SEARCH_CACHE_SECONDS = 600


def _cached_search(kind: str, query: str, fetch):
    token = (kind, query.strip().lower())
    stored = _SEARCH_CACHE.get(token)
    if stored and time.time() - stored[0] < _SEARCH_CACHE_SECONDS:
        return stored[1]
    found = fetch()
    if found:
        if len(_SEARCH_CACHE) > 500:
            _SEARCH_CACHE.clear()
        _SEARCH_CACHE[token] = (time.time(), found)
    return found


def parse_crypto_matches(payload, limit: int = 8) -> list[dict]:
    """Coins from a CoinGecko search answer, largest first."""
    coins = (payload or {}).get("coins") if isinstance(payload, dict) else None
    found = []
    for coin in coins or []:
        if not isinstance(coin, dict) or not coin.get("id"):
            continue
        rank = coin.get("market_cap_rank")
        found.append({
            "id": str(coin["id"]).strip().lower(),
            "name": " ".join(str(coin.get("name") or "").split()),
            "symbol": str(coin.get("symbol") or "").strip().upper(),
            "rank": rank if isinstance(rank, int) else None,
        })
    found.sort(key=lambda item: item["rank"] if item["rank"] is not None else 10**9)
    return found[:limit]


def search_crypto_matches(query: str, limit: int = 8) -> list[dict]:
    """Up to a few coins matching what was typed. Empty when nothing matches or CoinGecko is out of reach."""
    text = (query or "").strip()
    if len(text) < 2:
        return []

    def fetch():
        try:
            response = requests.get(
                "https://api.coingecko.com/api/v3/search",
                params={"query": text},
                headers=_HEADERS,
                timeout=10,
            )
        except requests.RequestException:
            return []
        if response.status_code != 200:
            return []
        try:
            return parse_crypto_matches(response.json(), limit)
        except ValueError:
            return []

    return _cached_search("crypto", text, fetch)


_STOCK_TYPES = {"EQUITY": "Stock", "ETF": "ETF"}


def parse_yahoo_matches(payload, limit: int = 8) -> list[dict]:
    """Stocks and ETFs from a Yahoo Finance search answer."""
    quotes = (payload or {}).get("quotes") if isinstance(payload, dict) else None
    found = []
    for quote in quotes or []:
        if not isinstance(quote, dict):
            continue
        kind = _STOCK_TYPES.get(str(quote.get("quoteType") or "").upper())
        symbol = str(quote.get("symbol") or "").strip().upper()
        if not kind or not symbol:
            continue
        name = " ".join(str(quote.get("shortname") or quote.get("longname") or "").split())
        found.append({
            "symbol": symbol,
            "name": name or symbol,
            "exchange": " ".join(str(quote.get("exchDisp") or quote.get("exchange") or "").split()),
            "type": kind,
        })
    return found[:limit]


def parse_finnhub_matches(payload, limit: int = 8) -> list[dict]:
    """Stocks and ETFs from a Finnhub search answer."""
    rows = (payload or {}).get("result") if isinstance(payload, dict) else None
    found = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        kind = str(row.get("type") or "").lower()
        symbol = str(row.get("symbol") or "").strip().upper()
        if not symbol or ("common stock" not in kind and "etp" not in kind and "etf" not in kind):
            continue
        name = " ".join(str(row.get("description") or "").title().split())
        found.append({
            "symbol": symbol,
            "name": name or symbol,
            "exchange": "",
            "type": "ETF" if ("etp" in kind or "etf" in kind) else "Stock",
        })
    return found[:limit]


def search_stock_matches(query: str, limit: int = 8) -> list[dict]:
    """Up to a few stocks or ETFs matching a ticker or company name. Yahoo first, Finnhub as backup."""
    text = (query or "").strip()
    if len(text) < 1:
        return []

    def fetch():
        found = []
        try:
            response = requests.get(
                "https://query2.finance.yahoo.com/v1/finance/search",
                params={"q": text, "quotesCount": 10, "newsCount": 0, "lang": "en-US"},
                headers=_HEADERS,
                timeout=10,
            )
            if response.status_code == 200:
                found = parse_yahoo_matches(response.json(), limit)
        except (requests.RequestException, ValueError):
            found = []
        if found:
            return found
        key = finnhub_api_key()
        if not key:
            return []
        try:
            response = requests.get(
                "https://finnhub.io/api/v1/search",
                params={"q": text, "token": key},
                timeout=10,
            )
            if response.status_code == 200:
                return parse_finnhub_matches(response.json(), limit)
        except (requests.RequestException, ValueError):
            pass
        return []

    return _cached_search("stock", text, fetch)


# ---------------------------------------------------------------- earnings dates
def _as_date(value):
    """A date from text like 2026-10-30, from a date, or from a timestamp. None when it is neither."""
    from datetime import date, datetime
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()[:10]
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def earliest_upcoming(dates, today) -> str | None:
    """The soonest date that is today or later, as YYYY-MM-DD. None when there is none."""
    upcoming = []
    for value in dates or []:
        day = _as_date(value)
        if day is not None and day >= today:
            upcoming.append(day)
    return min(upcoming).isoformat() if upcoming else None


def parse_finnhub_earnings(payload, today) -> str | None:
    """The next report date from a Finnhub earnings calendar answer."""
    rows = (payload or {}).get("earningsCalendar") if isinstance(payload, dict) else None
    return earliest_upcoming([row.get("date") for row in rows or [] if isinstance(row, dict)], today)


def _earnings_from_finnhub(symbol: str, today) -> str | None:
    key = finnhub_api_key()
    if not key:
        return None
    from datetime import timedelta
    try:
        response = requests.get(
            "https://finnhub.io/api/v1/calendar/earnings",
            params={
                "symbol": symbol,
                "from": today.isoformat(),
                "to": (today + timedelta(days=120)).isoformat(),
                "token": key,
            },
            timeout=10,
        )
        if response.status_code != 200:
            return None
        return parse_finnhub_earnings(response.json(), today)
    except (requests.RequestException, ValueError):
        return None


def _earnings_from_yahoo(symbol: str, today) -> tuple[str | None, bool]:
    """(date, answered). answered is False when the lookup itself failed, so a failure is not read as "no date"."""
    try:
        calendar = _yahoo().Ticker(symbol).calendar
    except Exception:
        return None, False
    dates = []
    if isinstance(calendar, dict):
        raw = calendar.get("Earnings Date")
        dates = list(raw) if isinstance(raw, (list, tuple)) else [raw]
    return earliest_upcoming(dates, today), True


def stock_dividend(symbol: str, today=None) -> dict | None:
    """💵 A stock's dividend (6 Dec 2026), from Yahoo Finance: the next ex-dividend and payment dates when announced,
    the last dividend per share and its ex-date, and the dividends of the last 12 months. {"pays": False} for a stock
    that has paid none in two years; None when Yahoo couldn't be read (so a bad moment never wipes what is saved)."""
    from datetime import date, datetime as _dt, timedelta as _td
    today = today or date.today()

    def day(v):
        try:
            if v is None:
                return None
            if isinstance(v, (list, tuple)):
                v = v[0] if v else None
            if isinstance(v, _dt):
                return v.date()
            if isinstance(v, date):
                return v
            return _dt.fromisoformat(str(v)[:10]).date()
        except Exception:
            return None
    try:
        t = _yahoo().Ticker(symbol)
        divs = t.dividends
        cal = t.calendar
    except Exception:
        return None
    paid = []
    try:
        for when, amount in divs.items():
            d = when.date() if hasattr(when, "date") else day(when)
            if d and float(amount) > 0:
                paid.append((d, float(amount)))
    except Exception:
        paid = []
    paid.sort()
    recent = [p for p in paid if p[0] >= today - _td(days=730)]
    ex_next = day(cal.get("Ex-Dividend Date")) if isinstance(cal, dict) else None
    pay_next = day(cal.get("Dividend Date")) if isinstance(cal, dict) else None
    if not recent and not (ex_next and ex_next >= today):
        return {"pays": False}
    year = [a for d, a in paid if d > today - _td(days=365)]
    last_d, last_a = (recent[-1] if recent else (None, None))
    per_year = len(year) or None
    out = {"pays": True, "last_ex": last_d.isoformat() if last_d else None,
           "last_amount": round(last_a, 6) if last_a else None,
           "year_total": round(sum(year), 6) if year else None, "per_year": per_year,
           "next_ex": ex_next.isoformat() if ex_next and ex_next >= today else None,
           "next_pay": pay_next.isoformat() if pay_next and pay_next >= today else None}
    if out["next_ex"] and last_d and ex_next <= last_d:          # Yahoo's "next" is the one just paid
        out["next_ex"] = None
    return out


def stock_dividends(tickers, today=None) -> dict[str, dict]:
    """stock_dividend for each stock; a stock Yahoo couldn't answer for is left out."""
    symbols = list(dict.fromkeys(str(x or "").strip().upper() for x in tickers or [] if str(x or "").strip()))
    if not symbols:
        return {}
    with ThreadPoolExecutor(max_workers=min(4, len(symbols))) as pool:
        got = dict(zip(symbols, pool.map(lambda s: stock_dividend(s, today), symbols)))
    return {s: d for s, d in got.items() if d is not None}


def stock_next_earnings(tickers, today=None) -> dict[str, str | None]:
    """Next report date for each stock, as YYYY-MM-DD, or None when the sources answered and none is known (an ETF, say).
    A stock whose lookup failed on every source is left out, so a bad moment never wipes a saved date."""
    from datetime import date
    today = today or date.today()
    symbols = []
    for ticker in tickers or []:
        symbol = str(ticker or "").strip().upper()
        if symbol and symbol not in symbols:
            symbols.append(symbol)
    if not symbols:
        return {}

    def one(symbol):
        found = _earnings_from_finnhub(symbol, today)
        if found:
            return symbol, found, True
        found, answered = _earnings_from_yahoo(symbol, today)
        return symbol, found, bool(found) or answered

    with ThreadPoolExecutor(max_workers=min(4, len(symbols))) as pool:
        return {symbol: found for symbol, found, answered in pool.map(one, symbols) if answered}

