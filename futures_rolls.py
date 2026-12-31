"""Commodity prices without the jump when one futures contract replaces the next (docs/design/commodity_rolls.md; Angus, 27 Dec 2026).

A future's contracts expire. Yahoo's continuous price (GC=F) moves to the next contract, which trades at another price, so its history jumps
at every switch; and its newest day, quote and intraday bars often follow another contract than the day before, so today's change was false
for days or weeks around each switch. Here every daily change is one contract's own change:

- one saved history per commodity (price_store's private file "commodity"), all of it on the scale of the contract used now: the busiest one;
- each night (futures-recorder.yml) that contract's finished sessions are added. When a later contract has been busier for three sessions,
  or the old one is near its end, the whole history is multiplied once by new close / old close of the same settled session, and the
  next session comes from the new contract. Finished days are never worked out again, only scaled;
- a reader takes the saved history and adds the same contract's newest bars. If either can't be read it raises: never jumps in silence.

Days before the first file (24 Dec 2026) come from Yahoo's continuous history. Oil, gas and crops: each old switch is taken out by a
yardstick, a later contract still trading then or a fund holding the commodity, with a measured error kept beside it (error_since).
Metals: Yahoo's history creeps up by the cost of carry, some 4-5% a year, a little every day (measured 27 Dec 2026), so each day's change is
that of a real contract instead; those go back 3 to 5 years.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

import futures_recorder as fr

MARKET = "commodity"
NY = "America/New_York"
KEEP_SECONDS = 600
LEAD_SESSIONS = 3                 # a later contract must be busier on each of these before it is used
YAHOO = ["Open", "High", "Low", "Close", "Volume"]
OHLC = ["open", "high", "low", "close"]
# A contract is left before holders can be asked to deliver, or, for oil and gas, this many sessions before its last day
LEAVE_BEFORE = 5
METALS = ("GC=F", "SI=F", "HG=F", "PL=F", "PA=F")
# The largest gap between two contracts that is ordinary; a bigger one is applied and reported (trader review, 27 Dec 2026)
ORDINARY = {**dict.fromkeys(("GC=F", "SI=F", "HG=F", "PL=F", "PA=F"), 0.03), "CL=F": 0.10, "BZ=F": 0.10, "RB=F": 0.20, "NG=F": 0.40,
            **dict.fromkeys(("ZW=F", "ZC=F", "ZS=F", "KC=F", "SB=F", "CC=F", "CT=F"), 0.25)}
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def covers(ticker) -> bool:
    return str(ticker or "").upper() in ORDINARY


# ---- calendars

def _holidays(y: int) -> set[date]:
    from pandas.tseries.holiday import GoodFriday, USFederalHolidayCalendar

    span = (f"{y - 1}-12-01", f"{y + 1}-01-31")
    days = USFederalHolidayCalendar().holidays(*span, return_name=True)
    out = {d.date() for d, n in days.items() if not n.startswith(("Columbus", "Veterans"))}          # the exchanges trade on those
    return out | {d.date() for d in GoodFriday.dates(*span)}


_DAYS: dict = {}


def sessions(y: int, m: int) -> list[date]:
    """The exchange's business days of a month."""
    if (y, m) not in _DAYS:
        off = _holidays(y)
        _DAYS[(y, m)] = [d.date() for d in pd.bdate_range(date(y, m, 1), pd.Timestamp(date(y, m, 1)) + pd.offsets.MonthEnd(0)) if d.date() not in off]
    return _DAYS[(y, m)]


def _back(y: int, m: int, k: int = 1) -> tuple[int, int]:
    q, r = divmod(y * 12 + m - 1 - k, 12)
    return q, r + 1


def last_trade(ticker: str, y: int, m: int) -> date:
    """The last trading day of the contract for delivery in month m of year y (the exchanges' rules)."""
    own, before = sessions(y, m), sessions(*_back(y, m))
    if ticker in ("ZW=F", "ZC=F", "ZS=F"):
        return [d for d in own if d.day < 15][-1]
    if ticker in ("SB=F", "RB=F"):
        return before[-1]
    if ticker == "BZ=F":
        return sessions(*_back(y, m, 2))[-1]
    if ticker == "NG=F":
        return before[-3]
    if ticker == "CL=F":
        early = [d for d in before if d.day < 25]          # three before the 25th, or before the last session ahead of it
        return early[-3] if any(d.day == 25 for d in before) else early[-4]
    if ticker == "KC=F":
        return own[-9]
    if ticker == "CC=F":
        return own[-12]
    if ticker == "CT=F":
        return own[-17]
    return own[-3]                                   # metals


def leave_by(ticker: str, y: int, m: int) -> date:
    """The last session a contract is used here."""
    end = last_trade(ticker, y, m)
    if ticker in ("CL=F", "BZ=F", "NG=F", "RB=F"):
        days = [d for k in (2, 1, 0) for d in sessions(*_back(end.year, end.month, k)) if d < end]
        return days[-LEAVE_BEFORE]
    days = [d for k in (2, 1) for d in sessions(*_back(y, m, k))]        # delivery notices begin about the month's end before
    return days[-LEAVE_BEFORE]


def month_of(contract: str) -> tuple[int, int]:
    """(year, month) of a Yahoo contract name such as GCG27.CMX."""
    head = contract.split(".")[0]
    return 2000 + int(head[-2:]), fr.MONTH_CODES.index(head[-3]) + 1


def label(contract: str) -> str:
    y, m = month_of(contract)
    return f"{MONTHS[m - 1]} {y}"


# ---- the nightly step (pure)

def _stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def pick(ticker: str, using: str | None, volumes: pd.DataFrame, last: date) -> str:
    """The contract to use after session `last`: the one in use, unless it must be left, or a later one was busier on each of the last
    LEAD_SESSIONS sessions. Never an earlier delivery month. volumes: sessions x contracts, up to `last`."""
    names = sorted(volumes.columns, key=month_of)
    ahead = [c for c in names if (using is None or month_of(c) >= month_of(using)) and last < leave_by(ticker, *month_of(c))]
    if not ahead:
        raise RuntimeError(f"{ticker}: no contract to use after {last}")
    recent = volumes.tail(LEAD_SESSIONS).fillna(0)
    if ticker == "BZ=F":                                 # Yahoo's Brent is a thin copy: its volumes say little, so by date
        return using if using in ahead else ahead[0]
    if using in ahead:
        best = using
        for c in ahead:
            if len(recent) == LEAD_SESSIONS and (recent[c] > recent[best]).all() and recent[c].min() > 0:
                best = c
        return best
    return max(ahead[:4], key=lambda c: float(recent[c].sum()))


def step(ticker: str, saved: pd.DataFrame, state: dict, bars: dict[str, pd.DataFrame], last: date) -> tuple[pd.DataFrame, dict, list[str]]:
    """Tonight's history. saved: price_store columns, on the scale of state["contract"]. bars: contract -> its own daily bars (price_store
    columns), finished sessions only. Returns (history, state, notes)."""
    notes: list[str] = []
    state = {**state, "legs": [dict(x) for x in state["legs"]], "errors": list(state.get("errors") or [])}
    using, stop = state["contract"], pd.Timestamp(last)
    own = bars.get(using)
    if own is None or own.empty:
        raise RuntimeError(f"{ticker}: no prices for {using}")
    held = saved.index[-1]
    days = own.index[(own.index > held) & (own.index <= stop)]
    out = saved
    for day in days:
        before = out.index[-1]
        vol = pd.DataFrame({c: b["volume"].reindex(own.index) for c, b in bars.items() if len(b)})
        want = pick(ticker, using, vol[vol.index <= before], before.date())
        if want != using:                                 # both closes of the session before, which has settled since
            a, b = bars[using], bars[want]
            if before not in a.index or before not in b.index or day not in b.index:
                notes.append(f"{ticker}: the switch to {want} waits for both contracts' prices")
            else:
                factor = float(b.at[before, "close"] / a.at[before, "close"])
                if abs(factor - 1) > ORDINARY[ticker]:
                    notes.append(f"{ticker}: an unusual gap of {(factor - 1) * 100:+.1f}% between {using} and {want}")
                # the last sessions as they settled, then everything to the new contract's scale
                out = scaled(refresh(out, a, state), factor)
                state["legs"].append({"contract": want, "from": f"{day:%Y-%m-%d}", "factor": round(factor, 8), "at": _stamp()})
                state["contract"] = using = want
        src = bars[using]
        if day in src.index:
            out = pd.concat([out, src.loc[[day]]])
    # a session Yahoo left out earlier and has now
    src, first = bars[using], pd.Timestamp(state["legs"][-1]["from"])
    late = src.index[(src.index >= first) & (src.index <= stop)].difference(out.index)
    if len(late):
        out = pd.concat([out, src.loc[late]]).sort_index()
    lately = [d for d in pd.bdate_range(stop - pd.Timedelta(days=14), stop) if d > out.index[0] and d.date() in sessions(d.year, d.month) and d not in out.index]
    if lately:
        notes.append(f"{ticker}: no price for {', '.join(f'{d:%d %b}' for d in lately)}")
    return refresh(out, src, state), state, notes


def refresh(out: pd.DataFrame, own: pd.DataFrame, state: dict, count: int = 5) -> pd.DataFrame:
    """The last few sessions as the contract settled (Yahoo's newest bar can be a last trade), never before its first day."""
    first = pd.Timestamp(state["legs"][-1]["from"])
    days = [d for d in out.index[-count:] if d >= first and d in own.index]
    if not days:
        return out
    out = out.copy()
    out.loc[days] = own.loc[days, out.columns].to_numpy()
    return out


def scaled(frame: pd.DataFrame, factor) -> pd.DataFrame:
    out = frame.copy()
    out[OHLC] = out[OHLC].mul(factor, axis=0) if isinstance(factor, pd.Series) else out[OHLC] * factor
    return out                                          # adj_close stays: in this file it is the price as it traded that day


# ---- the history before the first file

FUNDS = {"CL=F": ("USO", "DBO"),
         "BZ=F": ("BNO",), "NG=F": ("UNG", "UNL"), "RB=F": ("UGA",), "ZW=F": ("WEAT",), "ZC=F": ("CORN",), "ZS=F": ("SOYB",),
         "KC=F": (), "SB=F": ("CANE",), "CT=F": ()}          # cocoa: one contract's own history (Yahoo's daily series is broken)
# 20-21 April 2020: the May crude contract closed below zero. Those two days are left out; 22 April is measured from 17 April on the June
# contract's own settlements ($25.03 and $13.78, CME).
APRIL_2020 = (date(2020, 4, 22), 13.78 / 25.03 - 1)


def by_contract(raw: pd.DataFrame, contracts: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, str]:
    """(metals' history with each day's change taken from the nearest contract that traded both days, the first day that has one)."""
    table = pd.DataFrame({c: contracts[c]["close"].reindex(raw.index) for c in sorted(contracts, key=month_of)})
    change = table.pct_change(fill_method=None).bfill(axis=1).iloc[:, 0]
    known = change.dropna().index
    # a stray early price is not a history: from the first day after which hardly any is missing
    first = next(d for d in known if change[d:].isna().mean() < 0.02)
    use = change.where(change.index >= first).fillna(raw["close"].pct_change(fill_method=None)).fillna(0.0)
    path = (1 + use).cumprod()
    want = path / path.iloc[-1] * raw["close"].iloc[-1]
    return scaled(raw, want / raw["close"]), f"{raw.index[raw.index.get_loc(first) - 1]:%Y-%m-%d}"


def switch_days(ticker: str, index: pd.DatetimeIndex) -> list[tuple[pd.Timestamp, str]]:
    """The first session Yahoo's continuous history is on a new contract, and that contract. Yahoo keeps a contract to its last day."""
    letters, suffix, months = fr.ROOTS[ticker]
    out = []
    for y in range(index[0].year - 1, index[-1].year + 2):
        for i, m in enumerate(months):
            ny, nm = (y, months[i + 1]) if i + 1 < len(months) else (y + 1, months[0])
            end = last_trade(ticker, y, m)
            later = index[index > pd.Timestamp(end)]
            if len(later) and index[0] <= pd.Timestamp(end):
                out.append((later[0], f"{letters}{fr.MONTH_CODES[nm - 1]}{ny % 100:02d}.{suffix}"))
    return out


def yardsticks(ticker: str, front: pd.Series, contracts: dict[str, pd.Series], funds: dict[str, pd.Series]) -> dict[str, pd.Series]:
    """name -> daily change of each thing that can stand beside the front contract."""
    table = pd.DataFrame({c: s.reindex(front.index) for c, s in sorted(contracts.items(), key=lambda kv: month_of(kv[0]))})
    change = table.pct_change(fill_method=None)
    out = {f: s.reindex(front.index).pct_change(fill_method=None) for f, s in funds.items() if len(s)}
    if change.shape[1]:
        # the nearest contract that isn't the front one itself (the same close)
        same = table.div(front, axis=0).sub(1).abs() < 1e-4
        out["contract"] = change.where(~same).bfill(axis=1).iloc[:, 0]
    return out


def fit(front: pd.Series, stick: pd.Series, near: pd.DatetimeIndex, span: int = 1) -> tuple[float, float, int]:
    """(beta, error over `span` sessions, how many sessions): the stick's usual relation to the front on ordinary days. The error is that of
    whole runs of `span` sessions, because a fund's differences come from closing at another hour and mostly cancel the next day."""
    j = pd.concat([front, stick], axis=1).reindex(near).dropna()
    if len(j) < 25:
        return 1.0, float("nan"), len(j)
    a, b = j.iloc[:, 0].to_numpy(), j.iloc[:, 1].to_numpy()
    keep = np.abs(a - b) <= np.quantile(np.abs(a - b), 0.9)
    var = float(np.var(b[keep]))
    beta = float(np.cov(a[keep], b[keep], bias=True)[0, 1] / var) if var > 0 else 1.0
    rest = pd.Series(a - beta * b)
    lo, hi = rest.quantile([0.025, 0.975])                # one bad print is not the usual error
    runs = rest.clip(lo, hi).rolling(span).sum().dropna()
    return beta, float(np.sqrt((runs ** 2).mean())), len(j)


def clean(ticker: str, raw: pd.DataFrame, contracts: dict[str, pd.DataFrame], funds: dict[str, pd.Series]) -> tuple[pd.DataFrame, list, list]:
    """(oil, gas and crops: history without its switch jumps, on the scale of its last row's contract; errors [[day, error]]; a line per
    switch). raw: Yahoo's continuous daily bars (price_store columns), which hold each contract to its last day. Here each contract is left
    when the nightly rule would leave it (leave_by): from then to Yahoo's switch the day's change is the yardstick's (the next contract
    itself where Yahoo still has it), so a squeeze in a contract's last days is not taken for a gain."""
    front, change = raw["close"], raw["close"].pct_change(fill_method=None)
    closes = {c: b["close"] for c, b in contracts.items()}
    sticks = yardsticks(ticker, front, closes, funds)
    days = switch_days(ticker, raw.index)
    letters, suffix, active = fr.ROOTS[ticker]
    if days:                                              # the switch in progress: Yahoo still holds a contract that must be left
        y, m = month_of(days[-1][1])
        if pd.Timestamp(leave_by(ticker, y, m)) < raw.index[-1] and days[-1][0] != raw.index[-1]:
            i = active.index(m)
            ny, nm = (y, active[i + 1]) if i + 1 < len(active) else (y + 1, active[0])
            days.append((raw.index[-1], f"{letters}{fr.MONTH_CODES[nm - 1]}{ny % 100:02d}.{suffix}"))
            if closes.get(days[-1][1]) is None:
                raise RuntimeError(f"{ticker}: no prices for {days[-1][1]}, which it should be on")
    windows = {}
    for d, new in days:
        y, m = month_of(new)
        i = active.index(m)
        oy, om = (y, active[i - 1]) if i else (y - 1, active[-1])
        left = pd.Timestamp(leave_by(ticker, oy, om))
        windows[d] = raw.index[(raw.index > left) & (raw.index <= d)]
    inside = pd.DatetimeIndex(sorted({x for w in windows.values() for x in w}))
    ordinary = raw.index.difference(inside)[1:]
    # one yardstick a commodity and calendar year: the quietest
    chosen: dict[int, str] = {}
    for y in sorted({d.year for d, _ in days}):
        noise = {n: fit(change, s, ordinary[ordinary.year == y]) for n, s in sticks.items()}
        noise = {n: v for n, (_, v, k) in noise.items() if v == v and k >= 40}
        if noise:
            chosen[y] = min(noise, key=noise.get)
    use, errors, lines, missing = change.fillna(0.0), [], [], None
    for d, new in days:
        w, how = windows[d], chosen.get(d.year)
        own = closes.get(new)
        own = own.reindex(raw.index).pct_change(fill_method=None).reindex(w) if own is not None else None
        if own is not None and own.notna().all():
            got, err, how = own, 0.0, "exact"
        elif how:
            beta, err, _ = fit(change, sticks[how], ordinary[ordinary >= d][:60], len(w))
            if err != err:
                beta, err, _ = fit(change, sticks[how], ordinary[ordinary < d][-60:], len(w))
            got = beta * sticks[how].reindex(w)
            got = got.where(got.notna() | (got.index == d), change.reindex(w))        # a holiday of the yardstick's own
            if ticker == "CL=F" and d.date() == APRIL_2020[0]:
                got[d] = APRIL_2020[1]
        else:
            got, err = None, float("nan")
        if got is None or got.isna().any() or err != err:
            missing = d
            lines.append((d, new, None, None, "none"))
            continue
        jump = float((1 + change.reindex(w)).prod() / (1 + got).prod() - 1)
        use.loc[w] = got
        errors.append([f"{d:%Y-%m-%d}", round(err, 5)])
        lines.append((d, new, jump, err, how))
    path = (1 + use).cumprod()
    out = scaled(raw, path / path.iloc[-1] * front.iloc[-1] / front)
    first = out.index[0] if missing is None else missing
    return out, [e for e in errors if e[0] > f"{first:%Y-%m-%d}"], lines + [(first, "", None, None, "clean_from")]


def start(ticker: str, history: pd.DataFrame, raw_close: pd.Series, errors: list, clean_from: str, bars: dict[str, pd.DataFrame],
          last: date) -> tuple[pd.DataFrame, dict]:
    """The first file: the cleaned history up to the session before `last`, then the busiest contract's own bar of `last`."""
    day = pd.Timestamp(last)
    before = history.index[history.index < day][-1]
    vol = pd.DataFrame({c: b["volume"] for c, b in bars.items() if len(b)})
    use = pick(ticker, None, vol[vol.index <= before], before.date())
    own = bars[use]
    if before not in own.index or day not in own.index:
        raise RuntimeError(f"{ticker}: {use} has no price for {before:%Y-%m-%d} or {last}")
    out = scaled(history[history.index <= before], float(own.at[before, "close"] / history.at[before, "close"]))
    out = pd.concat([out, own.loc[[day]]])
    first = float(own.at[before, "close"] / raw_close[before])
    return out, {"contract": use, "clean_from": clean_from, "errors": errors,
                 "legs": [{"contract": use, "from": f"{day:%Y-%m-%d}", "factor": round(first, 8), "at": _stamp()}]}


# ---- reading

_HELD: dict = {"at": 0.0, "frames": {}, "info": {}}
_LOCK = threading.RLock()


def _db():
    from supabase import create_client

    url, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        raise RuntimeError("no storage sign-in for the saved commodity prices")
    return create_client(url, key)


def _load(db) -> tuple[dict, dict]:
    """The saved file; from this machine's price_cache folder when the list still names the same one (the 5-minute worker is a new
    process each time, and the file is about a megabyte)."""
    from pathlib import Path

    import price_store

    info = price_store.manifest(db, MARKET)
    kept = Path("price_cache") / f"{MARKET}-{info['file']}.csv.gz"
    try:
        data = kept.read_bytes()
        if price_store._digest(data) == info["file"]:
            return price_store.unpack(data), info
    except OSError:
        pass
    data, info = price_store.read(db, MARKET)
    try:
        kept.parent.mkdir(exist_ok=True)
        for old in kept.parent.glob(f"{MARKET}-*.csv.gz"):
            old.unlink()
        (kept.parent / f"{MARKET}-{info['file']}.csv.gz").write_bytes(data)
    except OSError:
        pass
    return price_store.unpack(data), info


def held(db=None) -> tuple[dict, dict]:
    """(every commodity's saved history, its states), kept ten minutes. A failed read keeps what is held for a day, then raises."""
    import price_store

    with _LOCK:
        age = time.time() - _HELD["at"]
        if not _HELD["frames"] or age > KEEP_SECONDS:
            try:
                if _HELD["frames"]:                       # the small list first: usually nothing has changed
                    info = price_store.manifest(db or _db(), MARKET)
                    if info.get("file") == _HELD["info"].get("file"):
                        _HELD["at"] = time.time()
                        return _HELD["frames"], _HELD["info"]["rolls"]
                frames, info = _load(db or _db())
                _HELD.update(at=time.time(), frames=frames, info=info)
            except Exception:
                if not _HELD["frames"] or age > 86400:
                    raise
                print("Saved commodity prices not read just now: the ones held are used", flush=True)
        return _HELD["frames"], _HELD["info"]["rolls"]


FIXED: dict | None = None          # certification and tests: states to use instead of the saved ones


def state(ticker: str) -> dict:
    return (FIXED if FIXED is not None else held()[1])[str(ticker).upper()]


def _fetch(symbol: str, **kw) -> pd.DataFrame:
    from data_fetchers import _flatten_columns, _yahoo

    raw = _yahoo().Ticker(symbol).history(auto_adjust=False, **kw)
    return raw if raw is None or raw.empty else _flatten_columns(raw)


def _no_zeros(live: pd.DataFrame, contract: str, fetch) -> pd.DataFrame:
    """Yahoo's daily rows without a price of 0. Its row for the session still trading can hold only the newest price, with 0 for the open,
    high and low (31 Dec 2026: 12 commodities showed a 52-week low of $0). Those three come from the contract's own hourly bars of that
    session, or from the newest price when there are none. A row with no close is left out, as before."""
    prices = ["Open", "High", "Low", "Close"]
    live = live[live["Close"].notna() & (live["Close"] != 0)].copy()
    bad = live.index[(live[prices] == 0).any(axis=1)]
    if len(bad):
        live[prices] = live[prices].astype(float)
        try:
            hours = fetch(contract, period="5d", interval="1h", prepost=False)
            hours = hours[(hours[prices] > 0).all(axis=1)] if hours is not None and len(hours) else None
            # a session runs from 18:00 New York the evening before
            session = (hours.index.tz_convert(NY) + pd.Timedelta(hours=6)).tz_localize(None).normalize() if hours is not None else None
            why = "none sent"
        except Exception as exc:      # noqa: BLE001  (the newest price alone is still a true price)
            hours, why = None, type(exc).__name__
        for at in bad:
            close = float(live.at[at, "Close"])
            day = pd.Timestamp(at).tz_localize(None).normalize()
            own = hours[session == day] if hours is not None and len(hours) else None
            if own is None or not len(own):
                print(f"  {contract}: Yahoo's row for {day:%d %b} has no open, high or low, and no hourly bars ({why}): shown at its newest price")
            got = (float(own["Open"].iloc[0]), float(own["High"].max()), float(own["Low"].min())) if own is not None and len(own) else (close,) * 3
            live.loc[at, prices] = [got[0], max(got[1], close), min(got[2], close), close]
    return live.dropna(subset=prices)


def daily(ticker: str, start_day: str | None = None, period: str | None = None, fetch=None) -> pd.DataFrame:
    """Daily bars shaped like Yahoo's (Open..Volume, New York midnights): the saved history, then the same contract's own newer days."""
    ticker = str(ticker).upper()
    frames, states = held()
    saved, now = frames[ticker], states[ticker]
    live = (fetch or _fetch)(now["contract"], period="1mo", interval="1d")
    if live is None or live.empty:
        raise RuntimeError(f"Yahoo has no prices for {ticker}'s contract ({now['contract']})")
    whole = {pd.Timestamp(d).tz_localize(None).normalize() for d in live.index[(live[["Open", "High", "Low", "Close"]] != 0).all(axis=1)]}
    live = _no_zeros(live, now["contract"], fetch or _fetch)
    zone = live.index.tz or NY
    days = pd.DatetimeIndex(live.index).tz_localize(None).normalize()
    newer = live[days > saved.index[-1]]
    base = saved[[*OHLC, "volume"]].set_axis(YAHOO, axis=1)
    # the last sessions as they settled: a bar saved in the evening can be a last trade
    fresh = live[YAHOO].set_axis(days)
    again = [d for d in base.index[-5:] if d in fresh.index and d in whole and d >= pd.Timestamp(now["legs"][-1]["from"])]
    base.loc[again] = fresh.loc[again].to_numpy(dtype=float)
    base.index = pd.DatetimeIndex(base.index).rename(None).tz_localize(zone)
    out = pd.concat([base, newer[YAHOO]]).astype(float)
    if start_day is None and period and period != "max":
        n, unit = int("".join(c for c in period if c.isdigit())), "".join(c for c in period if c.isalpha())
        off = {"d": pd.DateOffset(days=n), "mo": pd.DateOffset(months=n), "y": pd.DateOffset(years=n)}[unit]
        start_day = f"{pd.Timestamp.now(tz='UTC') - off:%Y-%m-%d}"
    return out[out.index >= pd.Timestamp(start_day).tz_localize(zone)] if start_day else out


def intraday(ticker: str, interval: str, start_day: str | None = None, period: str | None = None, fetch=None) -> pd.DataFrame:
    """Shorter bars of the same contract, so they meet the daily ones. Before it was the busy one its own trades are few: older hourly bars
    are Yahoo's continuous ones, brought to its scale where the two meet (their own contract changes stay in them)."""
    ticker = str(ticker).upper()
    now = state(ticker)
    kw = {"interval": interval, "prepost": False, **({"start": start_day} if start_day else {"period": period or "max"})}
    ask = fetch or _fetch
    own = ask(now["contract"], **kw)
    if own is None or own.empty:
        raise RuntimeError(f"Yahoo has no {interval} prices for {ticker}'s contract ({now['contract']})")
    join = max(own.index[0], pd.Timestamp(now["legs"][-1]["from"]).tz_localize(own.index.tz) - pd.Timedelta(days=30))
    own = own[own.index >= join]
    if start_day and own.index[0] <= pd.Timestamp(start_day).tz_localize(own.index.tz) + pd.Timedelta(days=4):
        return own
    old = ask(ticker, **kw)
    if old is None or old.empty:
        return own
    old = old.copy()
    both = old.index.intersection(own.index)[:5]
    if len(both):
        old[["Open", "High", "Low", "Close"]] *= float((own["Close"].reindex(both) / old["Close"].reindex(both)).median())
    return pd.concat([old[old.index < own.index[0]], own])


def error_since(ticker: str, day, until=None) -> float:
    """The likely error (one standard deviation, as a share) of a price change from `day` to `until` (now), from the switches measured by a
    yardstick between them. Infinite before the history is clean."""
    return float(errors_since(ticker, pd.DatetimeIndex([pd.Timestamp(day)]), until)[0])


def errors_since(ticker: str, days: pd.DatetimeIndex, until=None) -> np.ndarray:
    """error_since for each of these days."""
    s = state(ticker)
    end = f"{pd.Timestamp(until):%Y-%m-%d}" if until is not None else "9999"
    joins = [(at, e) for at, e in s.get("errors") or [] if e and at <= end]
    at = pd.DatetimeIndex([a for a, _ in joins])
    squares = np.array([e * e for _, e in joins], dtype=float)
    names = pd.DatetimeIndex(days)
    names = (names.tz_localize(None) if names.tz is not None else names).normalize()
    out = np.sqrt((squares[None, :] * (at.to_numpy()[None, :] > names.to_numpy()[:, None])).sum(axis=1)) if joins else np.zeros(len(names))
    return np.where(names < pd.Timestamp(s["clean_from"]), np.inf, out)


def as_traded(ticker: str, closes: dict[str, float]) -> dict[str, float]:
    """{day: close} back in the prices of each day (a position's value beside its own entry price). The file's adj_close column holds them."""
    f = held()[0][str(ticker).upper()]
    ratio = (f["adj_close"] / f["close"]).set_axis([f"{d:%Y-%m-%d}" for d in f.index]).to_dict()
    return {d: c * ratio.get(d, 1.0) for d, c in closes.items()}


def clean_from(ticker: str) -> str:
    return state(ticker)["clean_from"]


def changed_since(ticker: str, checked_at) -> bool:
    """Has this commodity's price come from another contract since then (or within the quarter of an hour after, while a check that began
    before the change may still be writing)? A price alert last checked before it starts afresh: the change is not a move."""
    import price_basis

    switch = max(price_basis.COMMODITY_SINCE, datetime.fromisoformat(state(ticker)["legs"][-1]["at"])) + timedelta(minutes=15)
    return price_basis.saved_before(checked_at, switch) and datetime.now(timezone.utc) >= switch - timedelta(minutes=15)


# ---- the job

def _bars(raw, last: date) -> pd.DataFrame:
    import price_store

    return price_store.bars_of(raw, last)


def _download(symbols: list[str], period: str) -> dict[str, pd.DataFrame]:
    import yfinance as yf

    out: dict = {}
    for left in range(3):
        need = [s for s in symbols if s not in out]
        if not need:
            break
        frame = yf.download(need, period=period, interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=False)
        for s in need:
            try:
                sub = frame[s].dropna(subset=["Close"])
            except (KeyError, TypeError):
                continue
            if len(sub):
                out[s] = sub
        time.sleep(3)
    return out


def _raw_row(raw, last: date) -> str:
    """Yahoo's own row for a day, as sent, before bars_of leaves out a blank or part-filled one (31 Dec 2026: the
    session of 30 Dec was missing for 12 commodities on both evening runs and complete by morning)."""
    if raw is None or len(raw) == 0:
        return "no answer"
    days = pd.DatetimeIndex(raw.index)
    days = (days.tz_localize(None) if days.tz is not None else days).normalize()
    rows = raw[days == pd.Timestamp(last)]
    if not len(rows):
        return "no row"
    r = rows.iloc[-1]
    return ", ".join(f"{c.lower()} {r[c]:g}" if r[c] == r[c] else f"{c.lower()} blank"
                     for c in ("Open", "High", "Low", "Close", "Volume") if c in rows.columns)


def _listed(ticker: str, today: date, count: int = 6) -> list[str]:
    return [c for c, _ in fr.contracts(ticker, today)][:count]


def nightly(db, now_ny: datetime, log=print) -> list[str]:
    """Adds the finished sessions. Returns what a person should look at; raises when a commodity could not be done."""
    import price_store

    frames, info = price_store.load(db, MARKET)
    states, last, notes, failed = info["rolls"], fr.last_final_day(now_ny), [], []
    want = {t: list(dict.fromkeys([states[t]["contract"], *_listed(t, now_ny.date())])) for t in frames}
    got = _download(sorted({c for v in want.values() for c in v}), "1mo")
    new, new_states = {}, {}
    for t in frames:
        try:
            bars = {c: _bars(got[c], last) for c in want[t] if c in got}
            new[t], new_states[t], said = step(t, frames[t], states[t], bars, last)
            if new[t].index[-1] < pd.Timestamp(last):     # what Yahoo sent for it, to tell a blank row from a missing one
                said = [f"{n} (Yahoo's row for {last:%d %b}: {_raw_row(got.get(new_states[t]['contract']), last)})"
                        if n.startswith(f"{t}: no price for") else n for n in said]
            notes += said
        except Exception as exc:
            failed.append(f"{t}: {type(exc).__name__}: {str(exc)[:120]}")
            new[t], new_states[t] = frames[t], states[t]
    price_store.save(db, MARKET, new, list(new), extra={"rolls": new_states, "failed": failed, "notes": notes}, fresh=True)
    turned = [f"{t} to {new_states[t]['contract']}" for t in new if new_states[t]["contract"] != states[t]["contract"]]
    log(f"Commodity prices saved to {max(f.index[-1] for f in new.values()):%Y-%m-%d}; {len(turned)} changed contract {turned}")
    for n in [*notes, *failed]:
        log(f"  {n}")
    if failed:
        raise SystemExit(f"{len(failed)} commodities not brought up to date")
    return notes


def build(log=print, now_ny: datetime | None = None, tickers=None) -> tuple[dict, dict, dict]:
    """(histories, states, the raw continuous bars) for the first file. Writes nothing."""
    from zoneinfo import ZoneInfo

    now_ny = now_ny or datetime.now(ZoneInfo(NY))
    last, frames, states, raws = fr.last_final_day(now_ny), {}, {}, {}
    for t in tickers or ORDINARY:
        names = list(dict.fromkeys([*_listed(t, now_ny.date(), 8), *[c for c, _ in fr.contracts(t, now_ny.date())]]))
        got = _download(list(dict.fromkeys(names)), "5y")
        bars = {c: _bars(b, last) for c, b in got.items()}
        bars = {c: b for c, b in bars.items() if len(b) and b.index[-1] >= pd.Timestamp(last) - pd.Timedelta(days=7)}
        active = {c: b for c, b in bars.items() if month_of(c)[1] in fr.ROOTS[t][2]}
        last_day = max(b.index[-1] for b in active.values()).date()
        if t == "CC=F":
            vol = pd.DataFrame({c: b["volume"] for c, b in active.items()})
            use = pick(t, None, vol[vol.index < pd.Timestamp(last_day)], (pd.Timestamp(last_day) - pd.Timedelta(days=1)).date())
            hist, errors, first, raw = active[use], [], f"{active[use].index[0]:%Y-%m-%d}", active[use]
            lines = []
        else:
            raw = _bars(_download([t], "11y").get(t), last)
            if len(raw) < 1000:
                raise RuntimeError(f"{t}: only {len(raw)} days from Yahoo")
            raw = raw[raw.index < pd.Timestamp(last_day)]        # its newest row is on another contract than the rest
            if t in METALS:
                hist, first = by_contract(raw, active)
                errors, lines = [], []
            else:
                funds = {f: b["Close"].set_axis(pd.DatetimeIndex(b.index).tz_localize(None).normalize()) for f, b in _download(list(FUNDS[t]), "11y").items()} if FUNDS[t] else {}
                hist, errors, lines = clean(t, raw, bars, funds)
                first = f"{lines[-1][0]:%Y-%m-%d}"
        frames[t], states[t] = start(t, hist, raw["close"], errors, first, active, last_day)
        raws[t] = raw
        done = [x for x in lines if x[4] not in ("clean_from", "none")]
        year = [e for d, e in errors if d >= f"{pd.Timestamp(last) - pd.DateOffset(years=1):%Y-%m-%d}"]
        log(f"{t}: {len(frames[t])} days, uses {states[t]['contract']}, clean from {first}, {len(done)} switches "
            f"({sum(x[4] == 'exact' for x in done)} exact), 12-month error {np.sqrt(sum(e * e for e in year)) * 100:.1f}%")
    return frames, states, raws


def main() -> int:
    from zoneinfo import ZoneInfo

    db = _db()
    if "--build" in sys.argv:
        import price_store

        frames, states, _ = build()
        price_store.save(db, MARKET, frames, list(frames), extra={"rolls": states, "failed": [], "notes": []}, fresh=True)
        print("Saved the first commodity file")
        return 0
    nightly(db, datetime.now(ZoneInfo(NY)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
