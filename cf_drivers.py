"""🧭 What drives commodities and currencies (phase 2 of Commodities and Forex, 10 Dec 2026; mock-up "Commodities and
Forex: Drivers (phase 2)"). Once a day, from free public sources:

- Positioning: the CFTC's weekly Commitments of Traders (legacy, futures only): how many contracts big speculators
  ("non-commercial") hold long and short, for each commodity future and the major currency futures. A currency pair
  quoted against the dollar the other way round (USD/JPY) reads the yen future upside down.
- Interest rates: each currency's 3-month interbank rate from FRED (OECD, monthly), and for a pair the gap between
  its two currencies and how that gap has changed.
- US oil stocks: the EIA's weekly crude and gasoline stocks through FRED, against the five years before for the same
  week of the year.

Written to the public briefings bucket as drivers/cf_drivers.json (public government data, nothing personal), which
the data service reads for the asset page's Drivers tab and the driver signals. Seasonality and the links to Bitcoin,
the S&P 500 and the dollar are worked out from prices by the data service itself (cf_drivers_view.py).

  python cf_drivers.py            # fetch and publish
  python cf_drivers.py --probe    # fetch and print counts only (series names and dates), nothing published
Logs print counts, names of public series and dates only.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, timedelta, timezone

BUCKET, PATH = "briefings", "drivers/cf_drivers.json"     # the public bucket the briefings use
HISTORY_PATH = "drivers/cf_drivers_history.json"          # every value with when it was first seen (13 Dec 2026)
HISTORY_KEEP = 520                                         # values kept per asset and driver (a new one only when it changes)
# What each history value keeps: what the signals read (signal_library/signals_drivers.py), not the long lists.
HISTORY_FIELDS = ("as_of", "reading", "first_seen_at", "percentile", "long_pct", "gap", "change_3m", "vs_normal_pct",
                  "base", "quote", "kind", "contract")
COT_URL = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"     # legacy report, futures only
COT_WEEKS = 156                       # three years
RATES_STALE_DAYS = 150

# ticker -> (CFTC contract market code, sign): sign -1 when the pair is quoted the other way round from the future
COT = {
    "GC=F": ("088691", 1), "SI=F": ("084691", 1), "PL=F": ("076651", 1), "PA=F": ("075651", 1),
    "HG=F": ("085692", 1), "CL=F": ("067651", 1), "BZ=F": ("06765T", 1), "NG=F": ("023651", 1),
    "RB=F": ("111659", 1), "ZW=F": ("001602", 1), "ZC=F": ("002602", 1), "ZS=F": ("005602", 1),
    "KC=F": ("083731", 1), "SB=F": ("080732", 1), "CC=F": ("073732", 1), "CT=F": ("033661", 1),
    "EURUSD=X": ("099741", 1), "GBPUSD=X": ("096742", 1), "AUDUSD=X": ("232741", 1), "NZDUSD=X": ("112741", 1),
    "USDJPY=X": ("097741", -1), "USDCHF=X": ("092741", -1), "USDCAD=X": ("090741", -1), "USDMXN=X": ("095741", -1),
    "DX-Y.NYB": ("098662", 1),
}
# currency -> FRED rate series (percent): the Fed's target top and the ECB's deposit rate daily, the others the OECD's
# monthly 3-month interbank rate. A series older than RATES_STALE_DAYS is left out rather than shown as current.
# 24 Dec 2026 (fixes register R3): each currency lists its series in order of preference; the first one that answers
# with a current value is used, and which one it was is recorded. The OECD stopped the UK 3-month rate in Jan 2026
# and India's failed to load: the UK uses the OECD overnight interbank rate, India the OECD 3-month series' new name.
RATES = {"USD": ["DFEDTARU"], "EUR": ["ECBDFR"], "JPY": ["IR3TIB01JPM156N"],
         "GBP": ["IRSTCI01GBM156N", "IR3TIB01GBM156N"],   # UK: overnight interbank (OECD, current); 3-month ended Jan 2026
         "AUD": ["IR3TIB01AUM156N"], "CAD": ["IR3TIB01CAM156N"], "CHF": ["IR3TIB01CHM156N"], "NZD": ["IR3TIB01NZM156N"],
         "MXN": ["IR3TIB01MXM156N"], "INR": ["INDIR3TIB01STM", "IRSTCI01INM156N"],   # IR3TIB01INM156N no longer exists at FRED (25 Dec 2026)
         "CNY": ["IR3TIB01CNM156N"]}
PAIRS = {"EURUSD=X": ("EUR", "USD"), "USDJPY=X": ("USD", "JPY"), "GBPUSD=X": ("GBP", "USD"), "AUDUSD=X": ("AUD", "USD"),
         "USDCHF=X": ("USD", "CHF"), "USDCAD=X": ("USD", "CAD"), "NZDUSD=X": ("NZD", "USD"), "EURGBP=X": ("EUR", "GBP"),
         "EURJPY=X": ("EUR", "JPY"), "GBPJPY=X": ("GBP", "JPY"), "AUDJPY=X": ("AUD", "JPY"), "USDCNY=X": ("USD", "CNY"),
         "USDMXN=X": ("USD", "MXN"), "USDINR=X": ("USD", "INR")}
# ticker -> the EIA's weekly stocks series and what it is: crude (excluding the strategic reserve) and gasoline in
# thousand barrels, natural gas in working storage in billion cubic feet. Read from the EIA's public history files
# (since about 10 Dec 2026 eia.gov refuses these file downloads with 403: fixes register R3), so the EIA's own data
# service comes first (free key, secret EIA_API_KEY, 24 Dec 2026). A failure is recorded in the file's problems list.
STOCKS = {"CL=F": ("WCESTUS1", "crude"), "BZ=F": ("WCESTUS1", "crude"), "RB=F": ("WGTSTUS1", "gasoline"),
          "NG=F": ("NW2_EPG0_SWO_R48_BCF", "gas")}
EIA_XLS = {"WCESTUS1": "https://www.eia.gov/dnav/pet/hist_xls/WCESTUS1w.xls",
           "WGTSTUS1": "https://www.eia.gov/dnav/pet/hist_xls/WGTSTUS1w.xls",
           "NW2_EPG0_SWO_R48_BCF": "https://www.eia.gov/dnav/ng/hist_xls/NW2_EPG0_SWO_R48_BCFw.xls"}


EIA_API = {"WCESTUS1": "PET.WCESTUS1.W", "WGTSTUS1": "PET.WGTSTUS1.W", "NW2_EPG0_SWO_R48_BCF": "NG.NW2_EPG0_SWO_R48_BCF.W"}
# The data service sometimes takes over a minute to answer (30-31 Dec 2026: one or more of the three series timed out on
# three runs in a row, each loading on another run), so a timeout, a dropped connection or a busy answer is asked again.
EIA_TRIES = 3
EIA_WAIT = 15                                              # seconds between tries


def fetch_eia_api(series_id: str, start: str, key: str | None = None, get=None) -> list[tuple[str, float]]:
    """(date, value) from the EIA's own data service (API v2, its route for the older series names), with the free
    key Angus made on 24 Dec 2026 (secret EIA_API_KEY). The key never appears in logs."""
    import requests

    key = key if key is not None else os.environ.get("EIA_API_KEY", "")
    if not key:
        raise RuntimeError("no EIA_API_KEY")
    r = (get or requests.get)(f"https://api.eia.gov/v2/seriesid/{EIA_API[series_id]}", timeout=60,
                              params={"api_key": key, "start": start[:10]})
    r.raise_for_status()
    rows = (r.json().get("response") or {}).get("data") or []
    out = [(str(x["period"])[:10], float(x["value"])) for x in rows if x.get("value") not in (None, "")]
    return sorted(x for x in out if x[0] >= start)


def fetch_eia_api_retrying(series_id: str, start: str, fetch=None, tries: int | None = None,
                           wait: float | None = None) -> list[tuple[str, float]]:
    """fetch_eia_api, asked again after a timeout, a dropped connection or a busy answer (429 or 5xx); any other error
    (no key, a refused key, a wrong series) at once. The last error is raised when every try failed."""
    import time

    import requests

    fetch, tries = fetch or fetch_eia_api, tries or EIA_TRIES
    wait = EIA_WAIT if wait is None else wait
    for attempt in range(tries):
        try:
            return fetch(series_id, start)
        except (requests.Timeout, requests.ConnectionError) as exc:
            last = exc
        except requests.HTTPError as exc:
            if exc.response is None or exc.response.status_code not in (429, 500, 502, 503, 504):
                raise
            last = exc
        if attempt < tries - 1:
            time.sleep(wait)
    raise last


def fetch_eia(series_id: str, start: str) -> list[tuple[str, float]]:
    """(date, value) from the EIA's weekly history file for a series (sheet "Data 1": dates, then the values)."""
    import io

    import pandas as pd
    import requests

    r = requests.get(EIA_XLS[series_id], timeout=90, headers={"User-Agent": "MarketNavi data"})
    r.raise_for_status()
    frame = pd.read_excel(io.BytesIO(r.content), sheet_name="Data 1", skiprows=2)
    frame = frame.iloc[:, :2].dropna()
    out = [(pd.Timestamp(d).date().isoformat(), float(v)) for d, v in frame.itertuples(index=False)]
    return [x for x in out if x[0] >= start]


def clamp(v: float, lo: float = -100, hi: float = 100) -> float:
    return max(lo, min(hi, v))


# ---------------------------------------------------------------------------------------------------- positioning

def fetch_cot(codes: list[str], since: date, get=None) -> dict[str, list[dict]]:
    """code -> [{date, long, short, name}] oldest first."""
    import requests

    get = get or requests.get
    quoted = ",".join(f"'{c}'" for c in codes)
    r = get(COT_URL, timeout=90, params={
        "$select": "cftc_contract_market_code,market_and_exchange_names,report_date_as_yyyy_mm_dd,"
                   "noncomm_positions_long_all,noncomm_positions_short_all",
        "$where": f"cftc_contract_market_code in ({quoted}) and report_date_as_yyyy_mm_dd >= '{since.isoformat()}'",
        "$order": "report_date_as_yyyy_mm_dd", "$limit": 50000})
    r.raise_for_status()
    out: dict[str, list[dict]] = {}
    for row in r.json():
        try:
            out.setdefault(row["cftc_contract_market_code"], []).append({
                "date": row["report_date_as_yyyy_mm_dd"][:10], "name": row.get("market_and_exchange_names", ""),
                "long": float(row["noncomm_positions_long_all"]), "short": float(row["noncomm_positions_short_all"])})
        except (KeyError, TypeError, ValueError):
            continue
    return out


def one_a_week(rows: list[dict]) -> list[dict]:
    """The newest report and one for each week before it. Since 16 Dec 2026 the CFTC publishes twice a week (Monday's and
    Wednesday's positions), so counting reports is no longer counting weeks (27 Dec 2026: "4 weeks in a row" was 2)."""
    rows = sorted(rows, key=lambda r: r["date"])
    kept = rows[-1:]
    for r in reversed(rows[:-1]):
        if (date.fromisoformat(kept[-1]["date"]) - date.fromisoformat(r["date"])).days >= 6:
            kept.append(r)
    return kept[::-1]


def positioning(rows: list[dict], sign: int = 1) -> dict | None:
    """The Positioning card and reading from a contract's weekly rows: net (long minus short) against its own last three
    years, as a percentile and a reading from -100 (most short) to +100 (most long)."""
    rows = one_a_week(rows)[-COT_WEEKS:]
    if len(rows) < 26:
        return None
    if sign < 0:
        rows = [{**r, "long": r["short"], "short": r["long"]} for r in rows]
    nets = [r["long"] - r["short"] for r in rows]
    now = nets[-1]
    pct = 100 * sum(1 for n in nets if n <= now) / len(nets)
    total = rows[-1]["long"] + rows[-1]["short"]
    up = nets[-1] > nets[-2]
    streak = 0                                 # weeks in a row the net has moved the way it moved this week
    for i in range(len(nets) - 1, 0, -1):
        if nets[i] != nets[i - 1] and (nets[i] > nets[i - 1]) == up:
            streak += 1
        else:
            break
    return {"as_of": rows[-1]["date"], "net": now, "long_pct": round(100 * rows[-1]["long"] / total, 1) if total else None,
            "percentile": round(pct), "reading": round(clamp(2 * pct - 100)), "change_week": nets[-1] - nets[-2],
            "streak": streak, "rising": nets[-1] > nets[-2],
            "four_weeks_ago_percentile": round(100 * sum(1 for n in nets if n <= nets[-5]) / len(nets)) if len(nets) > 5 else None,
            "weeks": [{"date": r["date"], "net": n} for r, n in zip(rows[-12:], nets[-12:])], "contract": rows[-1].get("name", "")}


# ------------------------------------------------------------------------------------------------------ FRED series

def fetch_fred(series_id: str, key: str, start: str, get=None) -> list[tuple[str, float]]:
    import fred

    return fred.series(series_id, start, key=key, get=get, timeout=60)


def rate_gap(base: list[tuple[str, float]], quote: list[tuple[str, float]]) -> dict | None:
    """The gap between two monthly rate series (base minus quote): now, its last 24 months, and its 3-month change as a
    reading (a point of widening in 3 months = +100)."""
    q = dict(quote)
    joint = [(d, b, q[d]) for d, b in base if d in q]
    if len(joint) < 6:
        return None
    gaps = [(d, round(b - c, 2)) for d, b, c in joint]
    change = gaps[-1][1] - gaps[-4][1]
    return {"as_of": gaps[-1][0], "base_rate": joint[-1][1], "quote_rate": joint[-1][2], "gap": gaps[-1][1],
            "change_3m": round(change, 2), "reading": round(clamp(100 * change)),
            "months": [{"date": d, "gap": g} for d, g in gaps[-24:]]}


def on_the_day(rows: list[tuple[date, float]], day: date) -> float | None:
    """The weekly series' value on that day, between the reports either side of it."""
    before = [x for x in rows if x[0] <= day]
    after = [x for x in rows if x[0] >= day]
    if not before or not after or (after[0][0] - before[-1][0]).days > 10:
        return None
    (a, x), (b, y) = before[-1], after[0]
    return x if a == b else x + (y - x) * (day - a).days / (b - a).days


def _same_day(day: date, year: int) -> date:
    return date(year, 2, 28) if (day.month, day.day) == (2, 29) else day.replace(year=year)


def stocks_vs_normal(obs: list[tuple[str, float]], kind: str) -> dict | None:
    """Weekly stocks against the average of the five years before on the same date, read between the weekly reports as the EIA
    does (27 Dec 2026: week 51 fell up to six days later in other years, so gas read 9.1% above normal, not 6.6%): the latest level, its weekly change,
    the percent above or below normal, this year's line and the 5-year range by week. Reading: 10% above normal = -100
    (ample supply weighs on price), 10% below = +100."""
    if len(obs) < 300:
        return None
    rows = [(datetime.fromisoformat(d).date(), v) for d, v in obs]
    last_day, last = rows[-1]
    years = range(last_day.year - 5, last_day.year)
    five = lambda day: [v for y in years if (v := on_the_day(rows, _same_day(day, y))) is not None]     # noqa: E731
    past = five(last_day)
    if len(past) < 3:
        return None
    normal = sum(past) / len(past)
    vs = 100 * (last - normal) / normal
    first = last_day - timedelta(weeks=last_day.isocalendar()[1] - 1)          # this year's own report days, week by week
    band = [{"week": w, "low": min(v), "high": max(v), "avg": sum(v) / len(v)}
            for w in range(1, 54) if (day := first + timedelta(weeks=w - 1)).isocalendar()[:2] == (last_day.isocalendar()[0], w)
            and (v := five(day))]
    this_year = [{"week": d.isocalendar()[1], "value": v} for d, v in rows if d.year == last_day.year]
    return {"as_of": last_day.isoformat(), "kind": kind, "level": last, "change_week": last - rows[-2][1],
            "vs_normal_pct": round(vs, 1), "reading": round(clamp(-10 * vs)), "band": band, "this_year": this_year}


# ------------------------------------------------------------------------------------------------------------- run

def build(key: str, today: date | None = None, log=print) -> dict:
    today = today or datetime.now(timezone.utc).date()
    out: dict = {"assets": {}}
    try:
        cot = fetch_cot(sorted({c for c, _ in COT.values()}), today - timedelta(weeks=COT_WEEKS + 4))
        log(f"Positioning: {len(cot)} of {len(set(c for c, _ in COT.values()))} contracts")
    except Exception as exc:
        cot = {}
        out.setdefault("problems", []).append(f"Positioning: CFTC could not be loaded ({type(exc).__name__})")
        log(out["problems"][-1])
    for ticker, (code, sign) in COT.items():
        p = positioning(cot.get(code) or [], sign)
        if p:
            out["assets"].setdefault(ticker, {})["positioning"] = p
        else:
            log(f"Positioning: none for {ticker} ({code})")
    rates = {}
    problems: list[str] = out.setdefault("problems", [])     # read by the daily check (admin_watch): never just a log line
    used: dict = out.setdefault("sources", {})
    for cur, sids in RATES.items():
        tried = []
        for sid in sids:
            try:
                obs = fetch_fred(sid, key, (today - timedelta(days=4 * 365)).isoformat())
            except Exception as exc:
                tried.append(f"{sid} {type(exc).__name__}")
                continue
            monthly = {}
            for d, v in obs:                               # one value a month (a daily series' last), dated the 1st
                monthly[d[:7] + "-01"] = v
            obs = sorted(monthly.items())
            if not obs or (today - date.fromisoformat(obs[-1][0])).days > RATES_STALE_DAYS:
                tried.append(f"{sid} last {obs[-1][0] if obs else 'none'}")
                continue
            rates[cur], used[f"rates:{cur}"] = obs, sid
            break
        if cur not in rates:
            problems.append(f"Rates: no current series for {cur} ({'; '.join(tried)})")
            log(problems[-1])
    log(f"Rates: {sum(1 for v in rates.values() if v)} of {len(RATES)} currencies, latest "
        f"{max((v[-1][0] for v in rates.values() if v), default='-')}")
    for ticker, (b, q) in PAIRS.items():
        g = rate_gap(rates.get(b) or [], rates.get(q) or []) if b in rates and q in rates else None
        if g:
            out["assets"].setdefault(ticker, {})["rates"] = {"base": b, "quote": q, **g}
    series = {}
    for ticker, (sid, kind) in STOCKS.items():
        if sid not in series:
            start = (today - timedelta(days=7 * 365)).isoformat()
            errors = []
            for name, get in ((f"EIA API ({EIA_TRIES} tries)", lambda: fetch_eia_api_retrying(sid, start)), ("EIA file", lambda: fetch_eia(sid, start))):
                try:
                    got = get()
                except Exception as exc:
                    errors.append(f"{name} {type(exc).__name__}")
                    continue
                if got:
                    series[sid], used[f"stocks:{sid}"] = got, name
                    break
                errors.append(f"{name} empty")
            if sid not in series:
                series[sid] = None
                problems.append(f"Stocks: {sid} could not be loaded ({'; '.join(errors)})")
                log(problems[-1])
        if not series[sid]:
            continue
        s = stocks_vs_normal(series[sid], kind)
        if s:
            out["assets"].setdefault(ticker, {})["stocks"] = s
    log(f"Stocks: {sum(1 for a in out['assets'].values() if 'stocks' in a)} assets")
    log(f"Drivers: {len(out['assets'])} assets with at least one driver")
    out["made_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")   # after fetching: when the values were seen
    return out


def load_history(download) -> dict:
    """The saved history, or a new one when the file doesn't exist yet. Any other failure (a storage error, a cut-off
    file) stops the run, so a passing fault can never replace the history with an empty one."""
    try:
        raw = download()
    except Exception as exc:
        text = str(exc).lower()
        if "not found" in text or "404" in text or "does not exist" in text:
            return {}                                      # the first run starts the history
        raise
    return json.loads(raw)


def merge_history(history: dict, data: dict) -> dict:
    """Add each new driver value to the history with the time this run first saw it, and stamp the newest values with
    that time (13 Dec 2026). A driver's value counts only from when it was first seen: the CFTC's Tuesday positions
    come out on Friday and the EIA's week on the next Wednesday, so the date a value describes is not when it was
    known. The same value seen again keeps its first time."""
    made = data.get("made_at")
    assets = history.setdefault("assets", {})
    for ticker, parts in (data.get("assets") or {}).items():
        for part, d in parts.items():
            past = assets.setdefault(ticker, {}).setdefault(part, [])
            # against the newest entry for that date, not any: a value revised from A to B and back to A is news (R12)
            last = next((e for e in reversed(past) if e.get("as_of") == d.get("as_of")), None)
            if last and last.get("reading") == d.get("reading"):
                d["first_seen_at"] = last["first_seen_at"]
            else:
                d["first_seen_at"] = made
                past.append({k: v for k, v in d.items() if k in HISTORY_FIELDS})
                del past[:-HISTORY_KEEP]
    history["made_at"] = made
    return history


def main() -> int:
    key = os.environ.get("FRED_API_KEY", "")
    data = build(key)
    if "--probe" in sys.argv:
        print("Sources used: " + json.dumps(data.get("sources", {})))
        print("Problems: " + json.dumps(data.get("problems", [])))
        for t, a in sorted(data["assets"].items()):
            p = a.get("positioning") or {}
            print(f"{t}: " + ", ".join(f"{k} {v.get('as_of')}" for k, v in a.items())
                  + (f" · {p.get('contract')} · {p.get('percentile')}th pct · net {p.get('net'):.0f} · "
                     f"12 weeks {[round(w['net']) for w in p.get('weeks', [])]}" if p else "")
                  + (f" · gap {a['rates']['gap']} ({a['rates']['base']} {a['rates']['base_rate']} − {a['rates']['quote']} {a['rates']['quote_rate']})" if a.get("rates") else "")
                  + (f" · stocks {a['stocks']['level']:.0f}, {a['stocks']['vs_normal_pct']}% vs normal" if a.get("stocks") else ""))
        return 0
    from supabase import create_client

    db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    history = load_history(lambda: db.storage.from_(BUCKET).download(HISTORY_PATH))
    history = merge_history(history, data)
    opts = {"content-type": "application/json", "upsert": "true", "cache-control": "600"}
    db.storage.from_(BUCKET).upload(HISTORY_PATH, json.dumps(history).encode(), opts)
    db.storage.from_(BUCKET).upload(PATH, json.dumps(data).encode(), opts)
    n = sum(len(v) for a in history["assets"].values() for v in a.values())
    print(f"Published {PATH}: {len(data['assets'])} assets; history {n} values")
    import currency_closes                                   # after the drivers are out, so a slow Yahoo can't hold them up

    problems = currency_closes.nightly(db, key)
    if problems:
        data["problems"] = [*(data.get("problems") or []), *problems]
        db.storage.from_(BUCKET).upload(PATH, json.dumps(data).encode(), opts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
