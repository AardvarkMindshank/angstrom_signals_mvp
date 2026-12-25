"""Step 5 of the data review (24 Dec 2026): the 5-minute job's daily prices from saved history plus the last few days,
instead of about 2 years per asset on every pass (docs/fixes_register.md R7).

join(held, recent) puts them together and says when it can't: a gap between the two, or a finished day whose prices have
changed (a split, a dividend, a correction), and then the asset is downloaded in full. The history travels between
passes as one file in GitHub's cache; without it, or with a damaged one, every asset is simply downloaded in full.

First it only watches (check_pass): the job goes on downloading everything, and each pass also builds what the new way
would have given and compares every bar. It takes over only after three days without a difference.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

import price_basis

COLUMNS = ["open", "high", "low", "close", "volume"]
RECENT_DAYS = 10          # calendar days the new way downloads
OPEN_BARS = 2             # the newest bars, which may still be moving: taken from the download, never compared
SAME = 1e-6               # finished prices closer than this (relative) are the same
KEEP_BARS = 760


def _days(frame: pd.DataFrame) -> pd.DatetimeIndex:
    days = pd.DatetimeIndex(frame.index)
    return (days.tz_localize(None) if days.tz is not None else days).normalize()


def tidy(frame: pd.DataFrame | None) -> pd.DataFrame:
    """The price columns by plain day, blank prices left out: a blank day must never be saved as history."""
    if frame is None or frame.empty or any(c not in frame.columns for c in COLUMNS[:4]):
        return pd.DataFrame(columns=COLUMNS)
    out = pd.DataFrame({c: pd.to_numeric(frame[c], errors="coerce") if c in frame.columns else 0.0 for c in COLUMNS})
    out.index = _days(frame)
    out["volume"] = out["volume"].fillna(0.0)
    out = out.dropna(subset=COLUMNS[:4])
    return out[~out.index.duplicated(keep="last")].sort_index().astype(float)


def _differs(a: float, b: float) -> bool:
    return not math.isclose(float(a), float(b), rel_tol=SAME, abs_tol=1e-12)


def join(held: pd.DataFrame | None, recent: pd.DataFrame | None) -> tuple[pd.DataFrame | None, str]:
    """(the whole history, "") or (None, why it must be downloaded in full)."""
    old, new = tidy(held), tidy(recent)
    if len(old) < 15:
        return None, "no saved history"
    if new.empty:
        return None, "nothing recent"
    both = old.index.intersection(new.index)
    # The saved history's newest bars may have been saved while they were still moving, so they prove nothing
    settled = both.intersection(old.index[:-OPEN_BARS]).intersection(new.index[:-OPEN_BARS])
    if len(settled) < 2:
        return None, "the saved history is too old to join"
    for day in settled:
        if any(_differs(old.at[day, c], new.at[day, c]) for c in COLUMNS[:4]):
            return None, "a finished day changed"
    inside = old.index[(old.index >= new.index[0]) & (old.index <= new.index[-1])]
    if len(inside.difference(new.index)):
        return None, "a saved day is missing from the download"
    return pd.concat([old[old.index < new.index[0]], new]).iloc[-KEEP_BARS:], ""


def differences(joined: pd.DataFrame, full: pd.DataFrame | None, bars: int = 500) -> list[str]:
    """Days on which the two histories don't agree, over the bars the readings use."""
    a, b = tidy(joined).iloc[-bars:], tidy(full).iloc[-bars:]
    start = max(a.index[0], b.index[0]) if len(a) and len(b) else None
    if start is None:
        return ["empty"]
    a, b = a[a.index >= start], b[b.index >= start]
    out = [f"{d:%Y-%m-%d} only in one" for d in a.index.symmetric_difference(b.index)]
    for day in a.index.intersection(b.index):
        bad = [c for c in COLUMNS if _differs(a.at[day, c], b.at[day, c])]
        if bad:
            out.append(f"{day:%Y-%m-%d} {'/'.join(bad)}")
    return sorted(out)


# ---- the history between passes

def load(path) -> dict[str, pd.DataFrame]:
    """{asset key: history}. Anything wrong with the file reads as no history, said out loud."""
    try:
        data = json.loads(Path(path).read_text())
        if data.get("basis") != price_basis.BASIS:
            print("Saved price history is on the old share prices: starting again")
            return {}
        out = {}
        for key, rows in data["assets"].items():
            frame = pd.DataFrame(rows["v"], columns=COLUMNS, index=pd.to_datetime(rows["d"]))
            out[key] = frame.astype(float)
        return out
    except FileNotFoundError:
        return {}
    except Exception as exc:
        print(f"Saved price history not readable ({type(exc).__name__}): starting again")
        return {}


def save(path, frames: dict[str, pd.DataFrame]) -> None:
    assets = {}
    for key, frame in frames.items():
        f = tidy(frame).iloc[-KEEP_BARS:]
        if len(f) >= 15:
            assets[key] = {"d": [d.strftime("%Y-%m-%d") for d in f.index], "v": f[COLUMNS].values.tolist()}
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_text(json.dumps({"basis": price_basis.BASIS, "assets": assets}))
    part.replace(path)


def check_pass(held: dict, fetched: dict, short=None, log=print) -> dict:
    """Watch only: for each asset downloaded in full on this pass, what the new way would have given. short(key) -> its
    real short download, tried for a few assets a pass; for the rest the full download's last days stand in for it.
    Returns the history to keep for the next pass."""
    joined = again = wrong = 0
    keep, why = {}, {}
    for key, full in fetched.items():
        whole = tidy(full)
        if len(whole) < 15:
            continue
        recent = whole[whole.index > whole.index[-1] - pd.Timedelta(days=RECENT_DAYS)]
        real = short(key) if short else None
        if real is not None:
            recent = real
        got, reason = join(held.get(key), recent)
        if got is None:
            again += 1
            why[reason] = why.get(reason, 0) + 1
            keep[key] = whole
            continue
        joined += 1
        # its real short download was made moments after the full one, so today's bar may have moved in between
        settled = -1 if real is not None else None
        diff = differences(got.iloc[:settled], whole.iloc[:settled])
        if diff:
            wrong += 1
            log(f"Price join DIFFERS: {key}: {len(diff)} days, e.g. {'; '.join(diff[-3:])}")
        keep[key] = got if not diff else whole
    log(f"Price join check: {joined} joined, {again} would be downloaded in full"
        + (f" ({', '.join(f'{n} {w}' for w, n in sorted(why.items()))})" if why else "") + f", {wrong} differ")
    return keep


def recent_from_provider(key: tuple) -> pd.DataFrame | None:
    """The new way's own download for one share, fund or currency: the last RECENT_DAYS days, treated exactly as the full
    one is (data_fetchers._history_from_yahoo). None for coins and futures, not tried here yet, or when it fails."""
    import data_fetchers as df

    kind, ticker = key
    if kind != "Stock" or str(ticker).endswith("=F"):
        return None
    source = df._yahoo().Ticker(ticker)
    raw = source.history(start=(pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=RECENT_DAYS)).strftime("%Y-%m-%d"),
                         auto_adjust=False)
    if raw is None or raw.empty:
        return None
    raw = df.fill_late_session(ticker, raw, getattr(source, "history_metadata", None))
    return df.adjust_share_changes(ticker, df._ohlcv(raw))


HISTORY_FILE = "price_cache/history.json"
REAL_TRIES = 4            # short downloads really made each pass, in turn, while watching


def watch(frames: dict, path=HISTORY_FILE, log=print) -> None:
    """After the 5-minute job has priced everything the old way. frames: {(kind, id): its full download}. Changes
    nothing the app shows; a fault here never reaches the pass."""
    try:
        fetched = {k: f for k, f in dict(frames).items() if f is not None and len(f) >= 15}
        names = {f"{k}|{a}": (k, a) for k, a in fetched}
        turn = sorted(n for n, key in names.items() if key[0] == "Stock" and not str(key[1]).endswith("=F"))
        start = int(pd.Timestamp.now(tz="UTC").timestamp() // 300) * REAL_TRIES
        real = {turn[(start + i) % len(turn)] for i in range(REAL_TRIES)} if turn else set()

        def short(name):
            if name not in real:
                return None
            try:
                return recent_from_provider(names[name])
            except Exception as exc:
                log(f"Price join: the short download of {name} failed ({type(exc).__name__})")
                return None
        save(path, check_pass(load(path), {n: fetched[key] for n, key in names.items()}, short, log))
    except Exception as exc:
        log(f"Price join check skipped: {type(exc).__name__}: {str(exc)[:160]}")
