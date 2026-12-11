"""
Tides: the macro layer (first built 12 Nov 2026; brief https://claude.ai/artifact/HLR3SoaRRuXE11EF5kzCxy).

Twelve currents, each read from public daily data, give two separate readings:
- the Tide: how supportive or defensive conditions are for risk-taking (coming in, slack, going out);
- the Sea state: how turbulent they are (calm, moderate, rough, storm).

Every rule below is fixed and written down before any testing (decisions 4 and 9 of the review):
- Each current: its latest value, 7- and 30-day change, a 0-100 score against its own last 5 years of daily
  readings (named bands, as Glassnode does), and a momentum reading: the 30-day change divided by the typical size
  of a 30-day change over those 5 years. Its contribution is sign x tanh(momentum), between -1 and +1, where the sign
  says which way is risk-supportive. Rising / falling / flat: momentum above 0.5, below -0.5, else flat.
- Currents with weight 0 are shown but do not vote: gold (rising gold is not automatically risk-off), oil (demand
  or supply shock), the yield curve (rates must not vote three times).
- Each family averages its voting currents; the Tide is the weighted sum of the families (weights below, declared,
  to be reviewed against what we learn). Above +0.20 coming in, below -0.20 going out, else slack. A new label
  counts only once it has held for 5 daily closes (no whipsaw).
- Sea state: the average of the VIX's and Bitcoin's 30-day volatility scores against their own 5 years:
  under 40 calm, 40 to 65 moderate, 65 to 85 rough, 85 and over storm.
- Headwind or tailwind for a market: the average contribution of the currents declared relevant to it.
- Crypto Fear & Greed is shown on its own and never votes (it already sits inside the sentiment score).

Preview limits, said on the page: history is reconstructed from today's data (point-in-time recording starts with
the daily record); CPI uses revised data, not first prints; real-rate, auction and Fed-odds readings come later.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

VERSION = 2                     # 2: each current's wave carries its dates (for the timeline)
YEARS = 5                       # each current is scored against its own last 5 years
MOMENTUM_DAYS = 30              # trading days
FLAT = 0.5                      # |momentum| below this = flat
TIDE_IN, TIDE_OUT = 0.20, -0.20
PERSIST = 5                     # daily closes a new Tide label must hold
# Sea state (brief v3, 12 Dec 2026): fixed levels, one reading for shares and one for crypto. Each band runs from
# its lower edge up to, but not including, the next. Commodities and forex use the shares reading (macro stress).
SEA_NAMES = ("calm", "moderate", "rough", "storm")
SEA_PLAIN = {"calm": "low volatility", "moderate": "normal volatility", "rough": "high volatility",
             "storm": "extreme volatility"}
SEA_VIX = (15, 20, 30)          # VIX close
SEA_VIX_STEP = 20               # VIX above its 3-month future and at least this: one band rougher
VIX3M_FROM = pd.Timestamp("2007-12-04")   # CBOE's first VIX3M (then VXV) value; earlier Yahoo rows are not used
SEA_DVOL = (61, 76, 97)         # Deribit DVOL (from 24 Mar 2021), same 2021-22 percentiles as the realised bands
SEA_BTC_RV = (40, 60, 90)       # Bitcoin 30-day realised volatility, % a year (365 days)
BANDS = ((20, "very low"), (40, "low"), (60, "normal"), (80, "high"), (101, "very high"))

FAMILIES = {   # key: (name, weight, icon)
    "money": ("Money and rates", 0.30, "🏦"),
    "havens": ("Safe havens and fear", 0.20, "🛡️"),
    "growth": ("Growth and credit", 0.30, "🏗️"),
    "rotation": ("Rotation", 0.20, "🔄"),
}

# key, name, family, icon, source, sign (+1: rising is risk-supportive), weight (0 = shown, does not vote), unit,
# what it measures, rising means, falling means
CURRENTS = (
    ("short_rates", "Short rates", "money", "⏱️", ("fred", "DGS2"), -1, 1, "pts",
     "2-year Treasury yield: where markets expect the Fed to take rates",
     "markets expect tighter money", "markets expect easier money"),
    ("long_rates", "Long rates", "money", "📏", ("yahoo", "^TNX"), -1, 1, "pts",
     "10-year Treasury yield: the cost of long-term borrowing",
     "borrowing costs rising, pressure on valuations", "borrowing costs easing"),
    ("curve", "Yield curve", "money", "〰️", ("fred", "T10Y2Y"), 1, 0, "pts",
     "10-year minus 2-year yield; below zero (inverted) has often come before recessions",
     "steepening", "flattening or inverting"),
    ("dollar", "US dollar", "money", "💵", ("yahoo", "DX-Y.NYB"), -1, 1, "%",
     "US dollar index against major currencies",
     "a stronger dollar, usually a weight on crypto, gold and global equities", "a weaker dollar"),
    ("inflation", "Inflation", "money", "🛒", ("fred_yoy", "CPIAUCSL"), -1, 1, "pts",
     "Consumer prices, change over 12 months (monthly release)",
     "more pressure on the Fed to keep rates high", "less pressure on the Fed"),
    ("gold", "Gold", "havens", "🥇", ("yahoo", "GC=F"), 1, 0, "%",
     "Gold price: fear, inflation worry or a weak dollar; hurt by rising real rates",
     "gold rising", "gold falling"),
    ("fear", "Fear (VIX)", "havens", "😨", ("yahoo", "^VIX"), -1, 1, "pts",
     "VIX: what traders pay to protect against stock-market swings",
     "fear rising", "fear easing"),
    ("copper_gold", "Copper vs gold", "growth", "🔶", ("ratio", "HG=F", "GC=F"), 1, 1, "%",
     "Copper against gold: growth expectations against fear",
     "growth hopes beating fear", "fear beating growth hopes"),
    ("oil", "Oil", "growth", "🛢️", ("yahoo", "CL=F"), 1, 0, "%",
     "WTI crude oil: demand (when copper agrees) or a supply shock (when it does not)",
     "oil rising", "oil falling"),
    ("credit", "Credit", "growth", "🏛️", ("ratio", "HYG", "IEF"), 1, 1, "%",
     "Riskier company bonds against safe Treasuries (HYG vs IEF); falls when stress builds",
     "credit calm, risk appetite healthy", "credit stress building"),
    ("equity_rotation", "Equities vs bonds", "rotation", "📈", ("ratio", "SPY", "TLT"), 1, 1, "%",
     "US equities against long Treasury bonds (SPY vs TLT)",
     "money rotating into equities", "money rotating into bonds"),
    ("crypto_rotation", "Crypto rotation", "rotation", "🪙", ("ratio", "ETH-USD", "BTC-USD"), 1, 1, "%",
     "Ether against Bitcoin: money moving out along the crypto risk curve",
     "money moving from Bitcoin towards altcoins", "money retreating to Bitcoin"),
)
CURRENT_KEYS = tuple(c[0] for c in CURRENTS)
SPEC = {c[0]: dict(zip(("key", "name", "family", "icon", "source", "sign", "weight", "unit", "measures",
                        "rising", "falling"), c)) for c in CURRENTS}

# Which currents bear on which market, declared (decision 7: headwind or tailwind is per market and direction).
MARKETS = {
    "crypto": ("Crypto longs", ("dollar", "long_rates", "fear", "credit", "crypto_rotation")),
    "equity": ("Equity longs", ("long_rates", "fear", "credit", "copper_gold", "equity_rotation")),
}

EXTRA_SYMBOLS = ("BTC-USD", "XLY", "XLP", "IWM", "^TYX", "HG=F", "^VIX3M")


# ------------------------------------------------------------------------------------------------ data


def mid(name: str) -> str:
    """A current's name inside a sentence: "Credit" → "credit", but "US dollar" and "VIX" keep their capitals (28 Nov
    2026: the snapshot card said "us dollar"). Languages that capitalise nouns (German) keep the name as written."""
    s = str(name or "")
    try:
        import i18n
        if str(i18n.current() or "").startswith("de"):
            return s
    except Exception:
        pass
    return s[:1].lower() + s[1:] if len(s) > 1 and s[1:2].islower() else s

def symbols_needed() -> tuple[set[str], set[str]]:
    yahoo, fred = set(EXTRA_SYMBOLS), set()
    for c in CURRENTS:
        src = c[4]
        if src[0] == "yahoo":
            yahoo.add(src[1])
        elif src[0] == "ratio":
            yahoo.update(src[1:])
        else:
            fred.add(src[1])
    return yahoo, fred


def fetch_yahoo(symbol: str, years: int = YEARS + 1) -> pd.Series:
    import yfinance as yf

    frame = yf.Ticker(symbol).history(period=f"{years}y", interval="1d", auto_adjust=False)
    if frame is None or frame.empty:
        return pd.Series(dtype=float)
    s = frame["Close"].dropna()
    s.index = pd.to_datetime(s.index).tz_localize(None).normalize() if s.index.tz is not None else \
        pd.to_datetime(s.index).normalize()
    return s[~s.index.duplicated(keep="last")].astype(float)


def fetch_fred(series_id: str, session=None) -> pd.Series:
    """FRED's public CSV download (no key). Missing values are '.'."""
    import io

    import requests

    get = (session or requests).get
    r = get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": series_id}, timeout=20)
    r.raise_for_status()
    frame = pd.read_csv(io.StringIO(r.text))
    frame.columns = ["date", "value"]
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    s = frame.dropna().set_index(pd.to_datetime(frame.dropna()["date"]))["value"]
    return s.astype(float)


def fetch_dvol(start: str = "2021-03-24", end: str | None = None, session=None) -> pd.Series:
    """Deribit's Bitcoin volatility index (DVOL), daily closes. Public, no key. Empty if Deribit can't be read."""
    import requests

    get = (session or requests).get
    lo = int(pd.Timestamp(start).timestamp() * 1000)
    hi = int((pd.Timestamp(end) if end else pd.Timestamp.now()).timestamp() * 1000)
    rows = []
    for _ in range(40):                       # pages of up to ~1000 days, newest first
        r = get("https://www.deribit.com/api/v2/public/get_volatility_index_data",
                params={"currency": "BTC", "start_timestamp": lo, "end_timestamp": hi, "resolution": "1D"},
                timeout=20)
        r.raise_for_status()
        res = r.json().get("result") or {}
        data = res.get("data") or []
        rows += data
        cont = res.get("continuation")
        if not data or not cont or cont >= hi:
            break
        hi = cont
    if not rows:
        return pd.Series(dtype=float)
    s = pd.Series({pd.to_datetime(row[0], unit="ms").normalize(): float(row[4]) for row in rows}).sort_index()
    return s[~s.index.duplicated(keep="last")]


def fetch_all(log=print) -> dict[str, pd.Series]:
    yahoo, fred = symbols_needed()
    out = {}
    for sym in sorted(yahoo):
        try:
            out[sym] = fetch_yahoo(sym)
        except Exception as exc:
            log(f"Tides: {sym} not read ({str(exc)[:80]})")
    for sid in sorted(fred):
        try:
            out[f"fred:{sid}"] = fetch_fred(sid)
        except Exception as exc:
            log(f"Tides: FRED {sid} not read ({str(exc)[:80]})")
    try:
        start = (pd.Timestamp.now() - pd.Timedelta(days=90)).strftime("%Y-%m-%d")
        out["DVOL"] = fetch_dvol(start)
    except Exception as exc:
        log(f"Tides: DVOL not read ({str(exc)[:80]})")
    return out


def series_for(key: str, raw: dict[str, pd.Series]) -> pd.Series:
    """The daily series a current reads (business days, carried forward over gaps of up to 5 days)."""
    src = SPEC[key]["source"]
    if src[0] == "yahoo":
        s = raw.get(src[1])
    elif src[0] == "fred":
        s = raw.get(f"fred:{src[1]}")
    elif src[0] == "fred_yoy":
        m = raw.get(f"fred:{src[1]}")
        s = None if m is None or m.empty else (m / m.shift(12) - 1).dropna() * 100
        if s is not None:
            s = s.copy()
            s.index = s.index + pd.offsets.MonthEnd(1) + pd.Timedelta(days=12)   # roughly when it is released
    else:
        a, b = raw.get(src[1]), raw.get(src[2])
        s = None if a is None or b is None or a.empty or b.empty else (a / b).dropna()
    if s is None or s.empty:
        return pd.Series(dtype=float)
    today = pd.Timestamp.now().normalize()
    s = s[s.index <= today]           # never a date ahead of today (inflation's release-date shift can run ahead)
    if s.empty:
        return pd.Series(dtype=float)
    days = pd.bdate_range(s.index.min(), today)
    return s.reindex(s.index.union(days)).ffill(limit=40 if src[0] == "fred_yoy" else 5).reindex(days).dropna()


# ------------------------------------------------------------------------------------------------ maths

def band(score: float | None) -> str | None:
    if score is None:
        return None
    return next(name for top, name in BANDS if score < top)


def change(s: pd.Series, days: int, unit: str) -> float | None:
    if len(s) <= days:
        return None
    a, b = float(s.iloc[-1 - days]), float(s.iloc[-1])
    if unit == "pts":
        return b - a
    return (b / a - 1) * 100 if a else None


def percentile(s: pd.Series, value: float | None = None) -> float | None:
    hist = s.iloc[-YEARS * 252:]
    if len(hist) < 252:
        return None
    v = float(hist.iloc[-1]) if value is None else value
    return float((hist < v).mean() * 100 + (hist == v).mean() * 50)


def momentum_series(s: pd.Series, unit: str) -> pd.Series:
    """30-day change over its typical size in the past 5 years (a z-score), for every day."""
    move = s.diff(MOMENTUM_DAYS) if unit == "pts" else np.log(s).diff(MOMENTUM_DAYS)
    scale = move.rolling(YEARS * 252, min_periods=252).std()
    return (move / scale).replace([np.inf, -np.inf], np.nan)


def direction(m: float | None) -> str:
    if m is None or (isinstance(m, float) and math.isnan(m)):
        return "unknown"
    return "rising" if m > FLAT else "falling" if m < -FLAT else "flat"


def read_current(key: str, s: pd.Series) -> dict:
    spec = SPEC[key]
    if s.empty or len(s) < 300:
        return {"key": key, "status": "missing", "name": spec["name"]}
    mom = momentum_series(s, spec["unit"])
    m = mom.iloc[-1]
    m = None if pd.isna(m) else float(m)
    score = percentile(s)
    contrib = (mom.apply(math.tanh) * spec["sign"]).dropna()
    return {
        "key": key, "status": "ok", "name": spec["name"], "family": spec["family"], "icon": spec["icon"],
        "value": float(s.iloc[-1]), "as_of": s.index[-1].date().isoformat(),
        "change_7": change(s, 5, spec["unit"]), "change_30": change(s, 21, spec["unit"]), "unit": spec["unit"],
        "score": None if score is None else round(score, 1), "band": band(score),
        "momentum": None if m is None else round(m, 3), "direction": direction(m),
        "contribution": None if m is None else round(spec["sign"] * math.tanh(m), 3),
        "weight": spec["weight"], "sign": spec["sign"],
        "spark": [float(f"{float(v):.6g}") for v in s.iloc[-22:].tolist()],   # the same 30 days as change_30 (21 market days); 6 figures, so a small ratio (copper vs gold ≈ 0.0013) keeps its shape
        "history": contrib.iloc[-520:],      # for the waves view and the Tide history (not stored as is)
    }


def label_for(score: float) -> str:
    return "in" if score > TIDE_IN else "out" if score < TIDE_OUT else "slack"


def persist(raw_labels: pd.Series, days: int = PERSIST) -> pd.Series:
    """Hysteresis: the shown label changes only when a new raw label has held for `days` closes."""
    shown, current, run, last = [], None, 0, None
    for lab in raw_labels:
        run = run + 1 if lab == last else 1
        last = lab
        if current is None or (lab != current and run >= days):
            current = lab
        shown.append(current)
    return pd.Series(shown, index=raw_labels.index)


def since(snap: dict | None) -> str | None:
    """The date the Tide's current reading began (its first close). Records saved before 13 Nov 2026 lack it: it is
    worked out from their score history with the same rules (label_for, persist)."""
    t = (snap or {}).get("tide") or {}
    if t.get("since"):
        return t["since"]
    hist = t.get("history") or []
    if not hist or t.get("label") is None:
        return None
    score = pd.Series([v for _, v in hist], index=pd.to_datetime([d for d, _ in hist]))
    shown = persist(score.apply(label_for))
    if shown.iloc[-1] != t["label"]:
        return None
    held = int((shown[::-1] != t["label"]).argmax()) if (shown != t["label"]).any() else len(shown)
    return shown.index[-held].date().isoformat()


def tide(readings: dict[str, dict]) -> dict:
    """Family scores, the Tide's score history, its shown label (with persistence) and how long it has held."""
    fam_hist, fam_now = {}, {}
    for fam in FAMILIES:
        members = [r for r in readings.values() if r.get("status") == "ok" and r["family"] == fam and r["weight"]]
        if not members:
            continue
        frame = pd.concat([r["history"] for r in members], axis=1)
        fam_hist[fam] = frame.mean(axis=1, skipna=True)
        fam_now[fam] = float(np.nanmean([r["contribution"] for r in members if r["contribution"] is not None]))
    if not fam_hist:
        return {"status": "missing"}
    weights = {f: FAMILIES[f][1] for f in fam_hist}
    frame = pd.concat(fam_hist, axis=1).dropna(how="all")
    w = pd.DataFrame({f: frame[f].notna() * weights[f] for f in frame})
    score = (frame.fillna(0) * pd.DataFrame(weights, index=frame.index)).sum(axis=1) / w.sum(axis=1)
    score = score.dropna()
    shown = persist(score.apply(label_for))
    now_label = shown.iloc[-1]
    held = int((shown[::-1] != now_label).argmax()) if (shown != now_label).any() else len(shown)
    raw_now = label_for(float(score.iloc[-1]))
    since = shown.index[-held].date().isoformat() if 0 < held <= len(shown) else shown.index[0].date().isoformat()
    return {"status": "ok", "score": round(float(score.iloc[-1]), 3), "label": now_label, "held_days": held,
            "since": since,
            "raw_label": raw_now, "pending": raw_now != now_label,
            "families": {f: round(v, 3) for f, v in fam_now.items()},
            "history": [[d.date().isoformat(), round(float(v), 3)] for d, v in score.iloc[-520:].items()],
            "labels": [[d.date().isoformat(), lab] for d, lab in shown.iloc[-520:].items()]}


def realised_vol(prices: pd.Series, days: int = 30) -> pd.Series:
    return np.log(prices).diff().rolling(days).std() * math.sqrt(365)


def sea_band(value: float | None, edges: tuple) -> int | None:
    """0 calm .. 3 storm; each band from its lower edge up to, but not including, the next."""
    if value is None or pd.isna(value):
        return None
    return sum(value >= e for e in edges)


def shares_sea(vix: float | None, vix3m: float | None = None) -> dict | None:
    band = sea_band(vix, SEA_VIX)
    if band is None:
        return None
    stepped = bool(vix3m is not None and not pd.isna(vix3m) and vix > vix3m and vix >= SEA_VIX_STEP and band < 3)
    state = SEA_NAMES[band + stepped]
    return {"state": state, "plain": SEA_PLAIN[state], "vix": round(float(vix), 2),
            "vix3m": None if vix3m is None or pd.isna(vix3m) else round(float(vix3m), 2), "stepped": stepped}


def crypto_sea(dvol: float | None, realised: float | None) -> dict | None:
    """DVOL when there is one, else Bitcoin's realised volatility; each against its own bands."""
    if dvol is not None and not pd.isna(dvol):
        measure, value, band = "dvol", float(dvol), sea_band(dvol, SEA_DVOL)
    elif realised is not None and not pd.isna(realised):
        measure, value, band = "realised", float(realised), sea_band(realised, SEA_BTC_RV)
    else:
        return None
    state = SEA_NAMES[band]
    return {"state": state, "plain": SEA_PLAIN[state], "measure": measure, "value": round(value, 1)}


def _last(s: pd.Series | None, max_age_days: int = 5) -> float | None:
    if s is None or not len(s.dropna()):
        return None
    s = s.dropna()
    if (pd.Timestamp.now().normalize() - pd.Timestamp(s.index[-1])).days > max_age_days + 3:
        return None
    return float(s.iloc[-1])


def sea_state(raw: dict[str, pd.Series]) -> dict:
    """Two readings at fixed levels: shares (VIX, VIX3M step) and crypto (DVOL, else realised). The top-level state is
    the shares reading, which commodities and forex also use; a crypto asset reads sea_for(sea, "crypto"). With no
    shares reading the top level is missing (crypto's reading is still in sea["crypto"])."""
    vix = raw.get("^VIX")
    shares = shares_sea(_last(vix), _last(raw.get("^VIX3M")))
    btc = raw.get("BTC-USD")
    rv = None
    if btc is not None and len(btc.dropna()) > 31:
        rv = float(realised_vol(btc.dropna()).iloc[-1]) * 100
    crypto = crypto_sea(_last(raw.get("DVOL"), 3), rv)
    # The top level is the shares reading only: never crypto's weather under a shares, commodity or forex heading.
    if not shares:
        return {"status": "missing", "shares": None, "crypto": crypto, "btc_vol": None if rv is None else round(rv, 1)}
    return {"status": "ok", "state": shares["state"], "plain": shares["plain"], "of": "shares",
            "shares": shares, "crypto": crypto, "btc_vol": None if rv is None else round(rv, 1)}


def sea_for(sea: dict | None, market: str) -> dict | None:
    """The reading for one market: crypto reads crypto, everything else reads shares."""
    if not sea:
        return None
    return sea.get("crypto" if market == "crypto" else "shares") or None


def winds(readings: dict[str, dict]) -> dict[str, dict]:
    out = {}
    for market, (name, keys) in MARKETS.items():
        vals = [readings[k]["contribution"] for k in keys
                if readings.get(k, {}).get("status") == "ok" and readings[k]["contribution"] is not None]
        if not vals:
            continue
        v = float(np.mean(vals))
        word = "tailwind" if v > 0.2 else "headwind" if v < -0.2 else "neither"
        sign = 1 if v >= 0 else -1          # drivers = the currents pushing the same way as the wind
        pushing = sorted(((readings[k]["contribution"], k) for k in keys
                          if (readings.get(k, {}).get("contribution") or 0) * sign > 0), key=lambda x: -abs(x[0]))
        against = [k for k in keys if (readings.get(k, {}).get("contribution") or 0) * sign < -0.2]
        out[market] = {"name": name, "score": round(v, 3), "wind": word,
                       "drivers": [k for _, k in pushing[:2]], "against": against}
    return out


def extras(raw: dict[str, pd.Series]) -> dict:
    """Readings shown beside their current but not voting: 30-year yield, copper alone, sector and size rotation."""
    out = {}
    for key, sym, unit in (("long_30y", "^TYX", "pts"), ("copper", "HG=F", "%")):
        s = raw.get(sym)
        if s is not None and len(s) > 30:
            out[key] = {"value": float(s.iloc[-1]), "change_30": change(s, 21, unit)}
    for key, a, b in (("cyclical_defensive", "XLY", "XLP"), ("small_large", "IWM", "SPY")):
        if raw.get(a) is not None and raw.get(b) is not None and len(raw[a]) > 30:
            r = (raw[a] / raw[b]).dropna()
            out[key] = {"change_30": change(r, 21, "%"), "score": percentile(r)}
    return out


def snapshot(raw: dict[str, pd.Series], btc_dominance: float | None = None, fear_greed: float | None = None,
             now: datetime | None = None) -> dict:
    """Everything the panel shows, from the raw series. JSON-ready (the histories are cut to lists)."""
    readings = {k: read_current(k, series_for(k, raw)) for k in CURRENT_KEYS}
    t = tide(readings)
    out = {"computed_at": (now or datetime.now(timezone.utc)).isoformat(), "version": VERSION, "tide": t,
           "sea": sea_state(raw), "winds": winds(readings), "extras": extras(raw),
           "btc_dominance": btc_dominance, "fear_greed": fear_greed, "currents": {}}
    for k, r in readings.items():
        hist = r.pop("history", None)
        if hist is not None:
            r["wave"] = [[d.date().isoformat(), round(float(v), 3)] for d, v in hist.iloc[-520:].items()]
        out["currents"][k] = r
    return out


# ------------------------------------------------------------------------------------------------ words

TIDE_WORDS = {"in": ("Tide coming in", "risk-supportive", "🌊⬆"),
              "slack": ("Slack tide", "mixed", "🌊↔"),
              "out": ("Tide going out", "risk-defensive", "🌊⬇")}


def summary(snap: dict, upcoming: list[dict] | None = None, now: datetime | None = None) -> list[str]:
    """The factual daily note, from fixed templates (decision 16: facts from templates, checked for accuracy), in
    the visit's language (i18n.t)."""
    from i18n import t as tr

    lines = []
    t, sea = snap.get("tide") or {}, snap.get("sea") or {}
    if t.get("status") == "ok":
        name, plain, _ = TIDE_WORDS[t["label"]]
        line = tr("{name} ({plain}) for {n} trading days.", name=tr(name), plain=tr(plain), n=t["held_days"])
        if t.get("pending"):
            line += " " + tr("Readings now point to {where}; it changes once that holds 5 closes.",
                             where=tr(TIDE_WORDS[t["raw_label"]][0]).lower())
        lines.append(line)
    if sea.get("status") == "ok":
        lines.append(tr("Sea state {state} ({plain}).", state=tr(sea["state"]), plain=tr(sea["plain"])))
    cur = [c for c in (snap.get("currents") or {}).values() if c.get("status") == "ok" and c.get("weight")]
    strong = sorted(cur, key=lambda c: -abs(c.get("contribution") or 0))[:3]
    if strong:
        bits = []
        for c in strong:
            meaning = (tr(SPEC[c["key"]][c["direction"]]) if c["direction"] in ("rising", "falling")
                       else tr("little change"))
            pull = tr("risk-supportive") if (c["contribution"] or 0) > 0 else tr("risk-defensive")
            bits.append(tr("{name} {direction}: {meaning} ({pull})", name=tr(c["name"]), direction=tr(c["direction"]),
                           meaning=meaning, pull=pull))
        lines.append(tr("Strongest currents.") + " " + ". ".join(bits) + ".")
    for w in (snap.get("winds") or {}).values():
        if w["wind"] != "neither":
            led = tr(" and ").join(mid(tr(SPEC[k]["name"])) for k in w["drivers"])
            line = (tr("A headwind for {who}, led by {led}", who=tr(w["name"]).lower(), led=led) if w["wind"] == "headwind"
                    else tr("A tailwind for {who}, led by {led}", who=tr(w["name"]).lower(), led=led))
            if w.get("against"):
                line += tr("; pushing the other way: {what}",
                           what=", ".join(mid(tr(SPEC[k]["name"])) for k in w["against"]))
            lines.append(line + ".")
    ahead = [e for e in (upcoming or []) if e["at"] >= now]      # "next" is never one that has passed (11 Dec 2026)
    if ahead:
        import macro_calendar as mc

        e = ahead[0]
        ref = str(e.get("reference") or "").strip()
        if not ref or ref.lower() == str(e["name"]).strip().lower():     # a one-off event has no other reference:
            lines.append(tr("Next scheduled event: {name}, {when}.", name=tr(e["name"]),   # don't say its name twice
                            when=mc.when_words(e["at"], now)))
        else:
            lines.append(tr("Next scheduled event: {name} ({ref}), {when}.", name=tr(e["name"]), ref=ref,
                            when=mc.when_words(e["at"], now)))
    return lines


# ------------------------------------------------------------------------------------------------ the daily record

REFRESH_HOURS = 6


def extra_inputs(supabase) -> tuple[float | None, float | None]:
    """Bitcoin's share of the crypto market and crypto Fear & Greed, from the saved market overview."""
    try:
        import market_overview

        items = (market_overview.load_overview(supabase) or {}).get("items") or {}
    except Exception:
        return None, None
    dom = (items.get("btc_dom") or {}).get("value")
    fng = (items.get("fng") or {}).get("value")
    return (float(dom) if dom is not None else None), (float(fng) if fng is not None else None)


def latest(supabase) -> dict | None:
    try:
        rows = (supabase.table("tides_snapshots").select("body, computed_at").order("computed_at", desc=True)
                .limit(1).execute().data or [])
    except Exception:
        return None
    return rows[0]["body"] if rows and isinstance(rows[0].get("body"), dict) else None


def age_hours(snap: dict | None, now: datetime | None = None) -> float:
    if not snap:
        return float("inf")
    try:
        at = datetime.fromisoformat(str(snap["computed_at"]).replace("Z", "+00:00"))
    except (KeyError, ValueError):
        return float("inf")
    return ((now or datetime.now(timezone.utc)) - at).total_seconds() / 3600


def build(supabase=None, log=print) -> dict:
    dom, fng = extra_inputs(supabase) if supabase is not None else (None, None)
    return snapshot(fetch_all(log), btc_dominance=dom, fear_greed=fng)


def last_close(now: datetime | None = None) -> datetime:
    """The latest weekday 21:30 UTC at or before now: half an hour after the US close in winter (20:00 in summer), by
    when the day's closing prices are in."""
    now = now or datetime.now(timezone.utc)
    at = now.replace(hour=21, minute=30, second=0, microsecond=0)
    if at > now:
        at -= timedelta(days=1)
    while at.weekday() >= 5:
        at -= timedelta(days=1)
    return at


def refresh_since_close(supabase, now: datetime | None = None, log=print) -> bool:
    """Before the Morning Outlook and the daily video: a new snapshot when the newest one is from before the latest
    close, so "held for N trading days" counts yesterday too (25 Nov 2026: the video said 25 days, from a snapshot made
    before Tuesday's close, while the Tides panel said 26)."""
    return refresh_due(supabase, log, before=last_close(now))


def refresh_due(supabase, log=print, before: datetime | None = None) -> bool:
    """Background worker: save a new snapshot when the latest is older than REFRESH_HOURS (or than `before`)."""
    try:      # only the time and version of the newest snapshot, not its body (17 Nov 2026: data out)
        rows = (supabase.table("tides_snapshots").select("computed_at, version").order("computed_at", desc=True)
                .limit(1).execute().data or [])
    except Exception as exc:
        log(f"Tides skipped (run sql/2026-11-23_tides.sql): {str(exc)[:120]}")
        return False
    last = rows[0] if rows else None
    fresh = age_hours(last) < REFRESH_HOURS - 0.25
    if before is not None:
        fresh = age_hours(last, before) < 0 if last else False      # made after `before`
    if fresh and (last or {}).get("version") == VERSION:
        return False
    snap = build(supabase, log)
    if (snap.get("tide") or {}).get("status") != "ok":
        log("Tides: not enough data for a snapshot")
        return False
    supabase.table("tides_snapshots").insert({"computed_at": snap["computed_at"], "version": snap["version"],
                                              "body": snap}).execute()
    t = snap["tide"]
    log(f"Tides saved: tide {t['label']} ({t['score']:+.2f}), sea {snap['sea'].get('state')}")
    return True
