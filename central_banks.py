"""
Scheduled central-bank rate decisions and which banks count for an asset (phase 5, C1; rules in
docs/research/phase5_rules_brief_2026-12-14.md section 4).

- The table is data/central_bank_decisions.json: each bank's SCHEDULED decision days, from its own calendar.
- Point in time: on a day before a move was public the scheduled day counts; from `known_on` the actual day does.
  A postponement with no new date yet, a span listed in `unknown_windows`, and any day after a bank's `covered_to`
  (or before its first date) read Unknown for that bank. Unscheduled meetings never count.
- Scope ("the bank of each currency the asset trades in"): a currency pair gets its two banks; a share listed abroad
  its home bank; everything else trades in dollars. The Fed is in scope for every asset (whole-market rock).
- Days are calendar days from the judged day to the decision day (0 = the decision is on the judged day). Every
  decision in the table falls on the same date in UTC as locally (all are announced in local daytime).
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

TABLE = Path(__file__).resolve().parent / "data" / "central_bank_decisions.json"

# a share's exchange suffix (Yahoo) -> the currency it trades in; anything not listed is treated as dollars
SUFFIX_CURRENCY = {
    "T": "JPY", "DE": "EUR", "F": "EUR", "PA": "EUR", "AS": "EUR", "MI": "EUR", "MC": "EUR", "BR": "EUR", "LS": "EUR",
    "HE": "EUR", "VI": "EUR", "IR": "EUR", "L": "GBP", "SW": "CHF", "TO": "CAD", "V": "CAD", "AX": "AUD", "NZ": "NZD",
    "MX": "MXN", "NS": "INR", "BO": "INR", "BK": "THB",
    # exchanges whose central bank isn't in the table (yet): Fed only, with a note naming the currency
    "HK": "HKD", "KS": "KRW", "KQ": "KRW", "SS": "CNY", "SZ": "CNY", "TW": "TWD", "SI": "SGD", "ST": "SEK",
    "OL": "NOK", "CO": "DKK", "SA": "BRL", "JO": "ZAR", "TA": "ILS",
}
# stock indices (Yahoo) -> their home currency
INDEX_CURRENCY = {"^N225": "JPY", "^GDAXI": "EUR", "^STOXX50E": "EUR", "^FCHI": "EUR", "^FTSE": "GBP", "^HSI": "HKD",
                  "^SSMI": "CHF", "^AXJO": "AUD", "^GSPTSE": "CAD", "^NSEI": "INR", "^BSESN": "INR", "^MXX": "MXN",
                  "^SET.BK": "THB", "^KS11": "KRW"}


@lru_cache(maxsize=1)
def table() -> dict:
    with open(TABLE, encoding="utf-8") as fh:
        return json.load(fh)


def bank_of(currency: str) -> str | None:
    """The bank key for a currency (USD -> Fed), or None when the table has no bank for it (CNY)."""
    for key, bank in table()["banks"].items():
        if bank["currency"] == currency:
            return key
    return None


def currencies_of(asset_id: str, kind: str = "equity") -> tuple[list[str], list[str]]:
    """(currencies the asset trades in, currencies with no bank in the table). Pairs: EURUSD=X -> EUR, USD;
    JPY=X -> USD, JPY. Shares listed abroad: by exchange suffix. Crypto, commodities, the dollar index, US shares: USD."""
    t = str(asset_id or "").upper()
    if kind == "equity" and t.endswith("=X"):
        code = t[:-2]
        pair = [code[:3], code[3:6]] if len(code) == 6 else (["USD", code] if len(code) == 3 else ["USD"])
    elif kind == "equity" and t in INDEX_CURRENCY:
        pair = [INDEX_CURRENCY[t]]
    elif kind == "equity" and "." in t and t.rsplit(".", 1)[1] in SUFFIX_CURRENCY:
        pair = [SUFFIX_CURRENCY[t.rsplit(".", 1)[1]]]
    else:
        pair = ["USD"]
    return pair, [c for c in pair if bank_of(c) is None]


def banks_for(asset_id: str, kind: str = "equity") -> list[str]:
    """The banks in scope: the Fed always, plus the bank of each currency the asset trades in (in the table)."""
    cur, _missing = currencies_of(asset_id, kind)
    out = ["Fed"]
    for c in cur:
        b = bank_of(c)
        if b and b not in out:
            out.append(b)
    return out


def _d(s: str) -> date:
    return date.fromisoformat(s)


def next_decision(bank: str, day: date, during_day: bool = False) -> dict:
    """The bank's next decision on or after `day`, as known on `day`: {"bank", "date"} or {"bank", "unknown": why}.
    during_day (18 Dec 2026, quant review): the caller counts from a moment inside `day`, not its end. The table holds
    only the day a move became public, not the hour, so a move counts from the day after (an emergency move announced
    on a Sunday evening must not show from that Sunday's midnight)."""
    seen = (lambda m: day > _d(m["known_on"])) if during_day else (lambda m: day >= _d(m["known_on"]))
    tab = table()
    info = tab["banks"][bank]
    for w in tab.get("unknown_windows", []):
        if w["bank"] == bank and _d(w["start"]) <= day <= _d(w["end"]):
            return {"bank": bank, "unknown": w.get("reason") or "next date not yet published"}
    days = []
    for s in info["dates"]:
        when = _d(s)
        move = next((m for m in tab.get("moves", []) if m["bank"] == bank and m["scheduled"] == s), None)
        if move:
            if move.get("postponed_on") and _d(move["postponed_on"]) <= day and not seen(move):
                if when >= day or _d(move["actual"]) >= day:
                    return {"bank": bank, "unknown": "postponed, new date not yet published"}
            if seen(move):
                when = _d(move["actual"])
        days.append(when)
    if not days or day < date(_d(info["dates"][0]).year, 1, 1):
        return {"bank": bank, "unknown": f"no dates held before {_d(info['dates'][0]).year}"}
    ahead = sorted(d for d in days if d >= day)
    if not ahead or day > _d(info["covered_to"]):
        return {"bank": bank, "unknown": "next date not yet published"}
    return {"bank": bank, "date": ahead[0]}


def decision_time_utc(bank: str, on: date) -> datetime:
    info = table()["banks"][bank]
    hh, mm = (int(x) for x in info["time"].split(":"))
    local = datetime(on.year, on.month, on.day, hh, mm, tzinfo=ZoneInfo(info["timezone"]))
    return local.astimezone(ZoneInfo("UTC"))


def days_to_decision(asset_id: str, day: date, kind: str = "equity", during_day: bool = False) -> dict:
    """The answer for one asset on one day: {"days": int | None, "banks": [names of the soonest], "unknown":
    [banks with no known next date], "no_bank": [currencies with no bank in the table], "parts": per-bank list}.
    days is None (Unknown) whenever any bank in scope is Unknown: its missing date could be sooner."""
    _cur, no_bank = currencies_of(asset_id, kind)
    parts = [next_decision(b, day, during_day) for b in banks_for(asset_id, kind)]
    unknown = [p["bank"] for p in parts if "unknown" in p]
    known = [p for p in parts if "date" in p]
    soonest = min((p["date"] for p in known), default=None)
    first = [p["bank"] for p in known if p["date"] == soonest]
    return {"days": None if unknown or soonest is None else (soonest - day).days,
            "banks": first, "date": soonest, "unknown": unknown, "no_bank": no_bank,
            "parts": [{"bank": p["bank"], "date": p.get("date"), "unknown": p.get("unknown")} for p in parts]}


def name(bank: str) -> str:
    return table()["banks"][bank]["name"]


def fed_dates() -> list[date]:
    """The Fed's decision days as they happened (moves applied), for the Tides calendar and charts."""
    tab = table()
    actual = {m["scheduled"]: m["actual"] for m in tab.get("moves", []) if m["bank"] == "Fed"}
    return sorted(_d(actual.get(s, s)) for s in tab["banks"]["Fed"]["dates"])
