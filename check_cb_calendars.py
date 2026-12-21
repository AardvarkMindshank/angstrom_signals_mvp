"""
Weekly check of the central-bank table (data/central_bank_decisions.json) against each bank's own calendar page
(phase 5 C1, 16 Dec 2026; rules: docs/research/phase5_rules_brief_2026-12-14.md section 4, "Upkeep").

Two checks, per bank:
1. Every upcoming date in the table (next 12 months) still appears on the bank's page, in any usual way of writing it
   ("17 March", "March 16-17", "17 de marzo", "2027-03-17", "Wed. 3 Mar. 2027"). A date that has gone means the bank
   moved or dropped a meeting.
2. The table doesn't run out: each bank's dates must reach 60 days ahead (the RBI only its next meeting, which it
   names in each decision statement).

Any problem makes the run fail with a plain list, so the Claude fix routine sees it (Angus is never asked). A page
that can't be read (Bank of Canada and RBNZ refuse GitHub's servers; Banxico retired its old site in Dec 2026 and
its new one shows its calendar only in a browser) is listed as "not read"; more than three unread pages fail the run. The horizon check still covers an unread bank.

    python check_cb_calendars.py            # check
    python check_cb_calendars.py --offline  # horizon check only (no web)
"""

from __future__ import annotations

import html
import re
import sys
from datetime import date, timedelta

import central_banks

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
# How far ahead each bank's dates must reach. Most publish next year's calendar well ahead: flag when fewer than 60
# days are covered (6 months would cry wolf for banks that publish in the autumn). The RBI names its next meeting in
# each decision statement and publishes its April-March year around late March: only its next meeting is needed,
# flagged 3 days after its last known meeting if none was added.
HORIZON_DAYS = {"RBI": -3}
DEFAULT_HORIZON = 60
MAX_NOT_READ = 3        # BoC and RBNZ refuse GitHub's servers, Banxico's calendar needs a browser; more unread fails
UA = {"User-Agent": "Mozilla/5.0 (MarketNavi calendar check; +https://github.com/AardvarkMindshank/angstrom_signals_mvp)"}


# Banks whose table "source" page isn't where their upcoming dates are written: the check reads this page instead.
# SNB: its decisions page lists only past assessments; upcoming ones are on its event schedule (found 21 Dec 2026).
CALENDAR_PAGES: dict[str, str] = {"SNB": "https://www.snb.ch/en/services-events/digital-services/event-schedule"}
REFRESH = re.compile(r"""<meta[^>]+http-equiv=["']?refresh["']?[^>]+content=["'][^"']*url=([^"'>\s]+)""", re.I)


def fetch(url: str):
    """GET a page, also following a "page has moved" notice that redirects only in a browser (a meta refresh: the
    RBA's calendar moved this way in Dec 2026)."""
    import requests
    from urllib.parse import urljoin

    r = requests.get(url, headers=UA, timeout=40)
    for _ in range(3):
        m = REFRESH.search(r.text) if len(r.text) < 3000 else None
        if not m:
            break
        r = requests.get(urljoin(r.url, html.unescape(m.group(1))), headers=UA, timeout=40)
    return r


def calendar_page(key: str, bank: dict) -> str:
    return CALENDAR_PAGES.get(key, bank["source"])


def page_text(url: str) -> str:
    r = fetch(url)
    r.raise_for_status()
    text = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", r.text, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", text).lower()


def written_forms(d: date) -> list[str]:
    """Regexes for one decision day as a calendar page might write it. A two- or three-day meeting is written as a
    range or a list ending with the decision day ("16-17 March", "February 3, 4 and 5"), so the day must come LAST:
    a meeting moved to "17-18 March" no longer matches a stored 17th."""
    m, es = MONTHS[d.month - 1], MESES[d.month - 1]
    short = "|".join(sorted({m[:3] + r"\.?", m[:4] + r"\.?"}, key=len, reverse=True))
    month = rf"(?:{m}|{short})"
    day = str(d.day)
    wk = r"(?:\s*\([a-z.]+\))?"                                         # "21 (thu.)"
    lead = rf"(?:\d{{1,2}}{wk}\s*(?:,|\band\b|&|y|[-–/])\s*)*"           # earlier days of the meeting
    return [
        rf"\b{lead}{day}(?:st|nd|rd|th)?{wk}\.?\s+{month}(?![a-z])",     # 17 March, 16-17 Mar., 3 Mar.
        rf"\b{month}\s+{lead}{day}\b(?!\s*[-–]\s*\d)",                   # March 17, March 16-17, February 3, 4 and 5
        rf"\b{lead}{day}\s+de\s+{es}\b",                                  # 17 de marzo
        rf"\b{d:%Y-%m-%d}\b", rf"\b{d.day:02d}[./]{d.month:02d}[./]{d.year}\b", rf"\b{d.day}/{d.month}/{d.year}\b",
    ]


YEAR = re.compile(r"\b(20\d\d)\b")


def _year_at(text: str, start: int, end: int) -> int | None:
    """The year a date written at text[start:end] belongs to: one written just after it ("3 mar. 2027"), else the
    nearest year written before it (a "2027" heading)."""
    after = YEAR.search(text[end:end + 25])
    if after:
        return int(after.group(1))
    before = YEAR.findall(text[max(0, start - 4000):start])
    return int(before[-1]) if before else None


def on_page(d: date, text: str) -> bool:
    for p in written_forms(d):
        for hit in re.finditer(p, text):
            y = _year_at(text, hit.start(), hit.end())
            if y is None or y == d.year:
                return True
    return False


def fed_on_page(d: date, text: str) -> bool:
    """The Fed's page writes a month heading, then "16-17*" on its own (no year): look for the month and the day pair
    inside that year's block."""
    i = text.find(f"{d.year} fomc meetings")
    block = text[i:i + 3000] if i >= 0 else text
    m = MONTHS[d.month - 1]
    pair = rf"\b(?:{m}|[a-z]{{3,9}}/{m[:3]}|{m[:3]}/[a-z]{{3}})\s+\d{{1,2}}\s*-\s*{d.day}\b\*?"
    return bool(re.search(pair, block)) or on_page(d, block)


def check(today: date, offline: bool = False) -> tuple[list[str], list[str]]:
    problems, not_read = [], []
    tab = central_banks.table()
    for key, bank in tab["banks"].items():
        upcoming = [date.fromisoformat(s) for s in bank["dates"]
                    if today <= date.fromisoformat(s) <= today + timedelta(days=365)]
        needed = today + timedelta(days=HORIZON_DAYS.get(key, DEFAULT_HORIZON))
        if date.fromisoformat(bank["covered_to"]) < needed:
            problems.append(f"{key}: the table ends {bank['covered_to']}; it should reach {needed}: add the bank's "
                            f"newly published dates ({bank['source']})")
        if offline:
            continue
        try:
            text = page_text(calendar_page(key, bank))
        except Exception as exc:                               # noqa: BLE001
            not_read.append(f"{key}: {type(exc).__name__}: {str(exc)[:120]}")
            continue
        seen = fed_on_page if key == "Fed" else on_page
        gone = [d.isoformat() for d in upcoming if not seen(d, text)]
        if upcoming and len(gone) == len(upcoming) and len(text) < 3000:   # an error or "unavailable" page
            not_read.append(f"{key}: the page showed none of the table's dates ({len(text)} characters)")
            continue
        if gone:
            problems.append(f"{key}: not on its calendar page any more: {', '.join(gone)} ({calendar_page(key, bank)})")
    return problems, not_read


def probe(arg: str) -> int:
    """What GitHub's servers get from one bank's calendar page (for the fix routine, which can't reach the banks):
    the HTTP status and redirects, the page size, which table dates are found, and the text around each year.
    "SNB" probes the page the check reads; "SNB=https://..." tries another page against the SNB's dates."""
    key, _, url = arg.partition("=")
    bank = central_banks.table()["banks"][key]
    url = url or calendar_page(key, bank)
    print(f"{key}: {url}")
    try:
        r = fetch(url)
    except Exception as exc:                                   # noqa: BLE001
        print(f"  request failed: {type(exc).__name__}: {str(exc)[:300]}")
        return 0
    for h in r.history:
        print(f"  redirect {h.status_code} -> {h.headers.get('location')}")
    print(f"  status {r.status_code}, final {r.url}, {len(r.text)} characters of HTML")
    if len(r.text) < 3000:
        print(f"  HTML: {r.text!r}")
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(
        r"<(script|style)[\s\S]*?</\1>", " ", r.text, flags=re.I)))).lower()
    print(f"  {len(text)} characters of text; starts: {text[:300]!r}")
    seen = fed_on_page if key == "Fed" else on_page
    for s in bank["dates"][-10:]:
        print(f"  table date {s}: {'found' if seen(date.fromisoformat(s), text) else 'NOT found'}")
    for y in sorted({s[:4] for s in bank["dates"][-10:]}):
        hits = [m.start() for m in re.finditer(y, text)][:6]
        for i in hits:
            print(f"  around {y}: {text[max(0, i - 200):i + 200]!r}")
    links = sorted(set(re.findall(r'href="([^"]*(?:calendar|schedule|dates|calendario|termine|difusi|anuncio|monetar)[^"]*)"', r.text, re.I)))
    for link in links[:40]:
        print(f"  link: {link}")
    return 0


def main() -> int:
    if "--probe" in sys.argv:
        keys = sys.argv[sys.argv.index("--probe") + 1:]
        for k in keys or list(central_banks.table()["banks"]):
            probe(k)
        return 0
    offline = "--offline" in sys.argv
    problems, not_read = check(date.today(), offline)
    for line in not_read:
        print("not read:", line)
    if len(not_read) > MAX_NOT_READ:
        problems.append(f"{len(not_read)} calendar pages could not be read (at most {MAX_NOT_READ} expected)")
    if problems:
        print(f"{len(problems)} central-bank calendar problem(s):")
        for p in problems:
            print(" -", p)
        return 1
    print(f"Central-bank table matches the banks' pages ({len(not_read)} page(s) not read).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
