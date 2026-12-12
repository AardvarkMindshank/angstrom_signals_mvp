"""
The macro calendar for Tides: scheduled high-impact releases, each with its impact tier, and "Rocks ahead" (the
function is still called storm_warning) when a major one is due within 24 hours. Dates come from the official schedules (checked 12 Nov 2026):

- Federal Reserve: FOMC meetings 2026 and the tentative 2027 schedule (federalreserve.gov press release, 5 Sep 2025).
  The decision is at 14:00 New York on the second day.
- BLS: Consumer Price Index, Employment Situation (jobs) and Producer Price Index, all at 08:30 New York
  (bls.gov/schedule/news_release/cpi.htm, empsit.htm, ppi.htm).
- Added by hand: deadlines with no official schedule (a government funding deadline).

GDP, retail sales and Treasury auctions are the next to add (BEA, Census and TreasuryDirect schedules).

Tiers (rocks; pennants before 11 Dec 2026): 2 = major (Fed, CPI, jobs), 1 = notable (PPI), "flag" = extreme or unusual.
The warning is shown to members as "Rocks ahead" (Angus, 11 Dec 2026): a charted hazard on the route; "storm" is kept
for real measured stress (the sea state).
Rocks ahead means "a scheduled event is near"; it never forecasts what the event will do.
11 Dec 2026 (trader review, docs/fix_plan.md): it fired on about 11 of 16 December days (24 hours either side of any
Fed, CPI, jobs or PPI release). Now: only in the 24 hours BEFORE a major event (Fed, CPI, jobs; a hand-added flag) and
never after it has happened; PPI is listed but no longer raises a warning.
"""

from __future__ import annotations

from i18n import t

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
WINDOW_BEFORE = timedelta(hours=24)       # default storm-warning window (decision 11, 12 Nov 2026)
WINDOW_AFTER = timedelta(hours=24)

KINDS = {
    "fomc": {"name": "Fed rate decision", "short": "Fed", "tier": 2, "icon": "🏛️",
             "why": "The Federal Reserve sets short-term interest rates; the biggest single scheduled mover."},
    "cpi": {"name": "CPI inflation", "short": "CPI", "tier": 2, "icon": "🛒",
            "why": "Consumer prices: the Fed's main input; moves rates, the dollar, gold and crypto."},
    "jobs": {"name": "Jobs report", "short": "Jobs", "tier": 2, "icon": "👷",
             "why": "US employment and wages: growth and wage-pressure signal (nonfarm payrolls)."},
    "ppi": {"name": "Producer prices", "short": "PPI", "tier": 1, "icon": "🏭",
            "why": "Prices paid by producers: an early read on inflation in the pipeline."},
    "deadline": {"name": "Deadline", "short": "Deadline", "tier": "flag", "icon": "⚠️",
                 "why": "A one-off deadline with no regular schedule (added by hand)."},
    # 🗓️ Market dates (30 Nov 2026): changes to how and when markets trade, for On the horizon. Tier 0: they are
    # named in the briefings and the video, never Rocks ahead. The event's own name is its reference.
    "market": {"name": "Market change", "short": "Market", "tier": 0, "icon": "🗓️",
               "why": "A change to how or when markets trade."},
    "holiday": {"name": "US stock markets closed", "short": "Closed", "tier": 0, "icon": "🔒",
                "why": "US stock exchanges are shut for a holiday; crypto trades on, often on thinner volume."},
    "early": {"name": "US stocks close early", "short": "Early close", "tier": 0, "icon": "⏰",
              "why": "US stock exchanges close at 13:00 New York; trading is usually thin."},
}
NAMED = ("market", "holiday", "early")      # kinds whose reference is the event's name

# Each kind's official schedule, linked from the Tides timeline (a deadline has none).
OFFICIAL = {
    "fomc": ("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm", "federalreserve.gov"),
    "cpi": ("https://www.bls.gov/schedule/news_release/cpi.htm", "bls.gov"),
    "jobs": ("https://www.bls.gov/schedule/news_release/empsit.htm", "bls.gov"),
    "ppi": ("https://www.bls.gov/schedule/news_release/ppi.htm", "bls.gov"),
    "market": ("https://www.nasdaq.com/23-5-trading", "nasdaq.com"),
    "holiday": ("https://www.nyse.com/markets/hours-calendars", "nyse.com"),
    "early": ("https://www.nyse.com/markets/hours-calendars", "nyse.com"),
}

# (kind, date, New York time, reference, note)
EVENTS = (
    # Past Fed decisions, for the markers on the Tides timeline (Fed calendars 2024 to 2026).
    ("fomc", "2024-12-18", "14:00", "December 2024 meeting", ""),
    ("fomc", "2025-01-29", "14:00", "January 2025 meeting", ""),
    ("fomc", "2025-03-19", "14:00", "March 2025 meeting", ""),
    ("fomc", "2025-05-07", "14:00", "May 2025 meeting", ""),
    ("fomc", "2025-06-18", "14:00", "June 2025 meeting", ""),
    ("fomc", "2025-07-30", "14:00", "July 2025 meeting", ""),
    ("fomc", "2025-09-17", "14:00", "September 2025 meeting", ""),
    ("fomc", "2025-10-29", "14:00", "October 2025 meeting", ""),
    ("fomc", "2025-12-10", "14:00", "December 2025 meeting", ""),
    ("fomc", "2026-01-28", "14:00", "January meeting", ""),
    ("fomc", "2026-03-18", "14:00", "March meeting", ""),
    ("fomc", "2026-04-29", "14:00", "April meeting", ""),
    ("fomc", "2026-06-17", "14:00", "June meeting", ""),
    ("fomc", "2026-07-29", "14:00", "July meeting", ""),
    ("fomc", "2026-09-16", "14:00", "September meeting", ""),
    ("fomc", "2026-10-28", "14:00", "October meeting", ""),
    ("fomc", "2026-12-09", "14:00", "December meeting", ""),
    ("fomc", "2027-01-27", "14:00", "January meeting", "tentative"),
    ("fomc", "2027-03-17", "14:00", "March meeting", "tentative"),
    ("fomc", "2027-04-28", "14:00", "April meeting", "tentative"),
    ("fomc", "2027-06-09", "14:00", "June meeting", "tentative"),
    ("fomc", "2027-07-28", "14:00", "July meeting", "tentative"),
    ("fomc", "2027-09-15", "14:00", "September meeting", "tentative"),
    ("fomc", "2027-10-27", "14:00", "October meeting", "tentative"),
    ("fomc", "2027-12-08", "14:00", "December meeting", "tentative"),
    # Past CPI and jobs releases, for the Tides timeline (bls.gov/schedule/2025 and /2026; October 2025 was
    # cancelled in the shutdown, and later dates moved: bls.gov/bls/2025-lapse-revised-release-dates.htm).
    ("cpi", "2025-01-15", "08:30", "December 2024", ""),
    ("cpi", "2025-02-12", "08:30", "January 2025", ""),
    ("cpi", "2025-03-12", "08:30", "February 2025", ""),
    ("cpi", "2025-04-10", "08:30", "March 2025", ""),
    ("cpi", "2025-05-13", "08:30", "April 2025", ""),
    ("cpi", "2025-06-11", "08:30", "May 2025", ""),
    ("cpi", "2025-07-15", "08:30", "June 2025", ""),
    ("cpi", "2025-08-12", "08:30", "July 2025", ""),
    ("cpi", "2025-09-11", "08:30", "August 2025", ""),
    ("cpi", "2025-10-24", "08:30", "September 2025", "moved by the 2025 shutdown"),
    ("cpi", "2025-12-18", "08:30", "November 2025", "moved by the 2025 shutdown"),
    ("cpi", "2026-01-13", "08:30", "December 2025", ""),
    ("cpi", "2026-02-13", "08:30", "January 2026", "moved by the 2025 shutdown"),
    ("cpi", "2026-03-11", "08:30", "February 2026", ""),
    ("cpi", "2026-04-10", "08:30", "March 2026", ""),
    ("cpi", "2026-05-12", "08:30", "April 2026", ""),
    ("cpi", "2026-06-10", "08:30", "May 2026", ""),
    ("cpi", "2026-07-14", "08:30", "June 2026", ""),
    ("cpi", "2026-08-12", "08:30", "July 2026", ""),
    ("cpi", "2026-09-11", "08:30", "August 2026", ""),
    ("cpi", "2026-10-14", "08:30", "September 2026", ""),
    ("jobs", "2025-01-10", "08:30", "December 2024", ""),
    ("jobs", "2025-02-07", "08:30", "January 2025", ""),
    ("jobs", "2025-03-07", "08:30", "February 2025", ""),
    ("jobs", "2025-04-04", "08:30", "March 2025", ""),
    ("jobs", "2025-05-02", "08:30", "April 2025", ""),
    ("jobs", "2025-06-06", "08:30", "May 2025", ""),
    ("jobs", "2025-07-03", "08:30", "June 2025", ""),
    ("jobs", "2025-08-01", "08:30", "July 2025", ""),
    ("jobs", "2025-09-05", "08:30", "August 2025", ""),
    ("jobs", "2025-11-20", "08:30", "September 2025", "moved by the 2025 shutdown"),
    ("jobs", "2025-12-16", "08:30", "November 2025", "moved by the 2025 shutdown"),
    ("jobs", "2026-01-09", "08:30", "December 2025", ""),
    ("jobs", "2026-02-11", "08:30", "January 2026", "moved by the 2025 shutdown"),
    ("jobs", "2026-03-06", "08:30", "February 2026", ""),
    ("jobs", "2026-04-03", "08:30", "March 2026", ""),
    ("jobs", "2026-05-08", "08:30", "April 2026", ""),
    ("jobs", "2026-06-05", "08:30", "May 2026", ""),
    ("jobs", "2026-07-02", "08:30", "June 2026", ""),
    ("jobs", "2026-08-07", "08:30", "July 2026", ""),
    ("jobs", "2026-09-04", "08:30", "August 2026", ""),
    ("jobs", "2026-10-02", "08:30", "September 2026", ""),
    ("cpi", "2026-11-10", "08:30", "October 2026", ""),
    ("cpi", "2026-12-10", "08:30", "November 2026", ""),
    ("cpi", "2027-01-13", "08:30", "December 2026", ""),
    ("cpi", "2027-02-11", "08:30", "January 2027", ""),
    ("cpi", "2027-03-10", "08:30", "February 2027", ""),
    ("cpi", "2027-04-13", "08:30", "March 2027", ""),
    ("cpi", "2027-05-12", "08:30", "April 2027", ""),
    ("cpi", "2027-06-10", "08:30", "May 2027", ""),
    ("cpi", "2027-07-14", "08:30", "June 2027", ""),
    ("cpi", "2027-08-11", "08:30", "July 2027", ""),
    ("cpi", "2027-09-14", "08:30", "August 2027", ""),
    ("cpi", "2027-10-14", "08:30", "September 2027", ""),
    ("cpi", "2027-11-10", "08:30", "October 2027", ""),
    ("cpi", "2027-12-10", "08:30", "November 2027", ""),
    ("jobs", "2026-11-06", "08:30", "October 2026", ""),
    ("jobs", "2026-12-04", "08:30", "November 2026", ""),
    ("jobs", "2027-01-08", "08:30", "December 2026", ""),
    ("jobs", "2027-02-05", "08:30", "January 2027", ""),
    ("jobs", "2027-03-05", "08:30", "February 2027", ""),
    ("jobs", "2027-04-02", "08:30", "March 2027", ""),
    ("jobs", "2027-05-07", "08:30", "April 2027", ""),
    ("jobs", "2027-06-04", "08:30", "May 2027", ""),
    ("jobs", "2027-07-02", "08:30", "June 2027", ""),
    ("jobs", "2027-08-06", "08:30", "July 2027", ""),
    ("jobs", "2027-09-03", "08:30", "August 2027", ""),
    ("jobs", "2027-10-08", "08:30", "September 2027", ""),
    ("jobs", "2027-11-05", "08:30", "October 2027", ""),
    ("jobs", "2027-12-03", "08:30", "November 2027", ""),
    ("ppi", "2026-11-13", "08:30", "October 2026", ""),
    ("ppi", "2026-12-15", "08:30", "November 2026", ""),
    ("ppi", "2027-01-14", "08:30", "December 2026", ""),
    ("ppi", "2027-02-12", "08:30", "January 2027", ""),
    ("ppi", "2027-03-12", "08:30", "February 2027", ""),
    ("ppi", "2027-04-14", "08:30", "March 2027", ""),
    ("ppi", "2027-05-13", "08:30", "April 2027", ""),
    ("ppi", "2027-06-11", "08:30", "May 2027", ""),
    ("ppi", "2027-07-15", "08:30", "June 2027", ""),
    ("ppi", "2027-08-10", "08:30", "July 2027", ""),
    ("ppi", "2027-09-10", "08:30", "August 2027", ""),
    ("ppi", "2027-10-15", "08:30", "September 2027", ""),
    ("ppi", "2027-11-12", "08:30", "October 2027", ""),
    ("ppi", "2027-12-15", "08:30", "November 2027", ""),
    ("deadline", "2026-12-11", "00:00", "US government funding runs out", "added by hand"),
    # Market changes (added by hand, with the source checked)
    ("market", "2026-12-06", "21:00", "US stocks start trading 23 hours a day",
     "Nasdaq and NYSE Arca: Sunday 21:00 to Friday 20:00 New York, a one-hour break each evening; regular hours stay "
     "09:30 to 16:00 (Nasdaq, announced Aug 2026)"),
    # NYSE holidays and early closes (NYSE Group calendar, 2026-2028 announcement)
    ("early", "2026-12-24", "13:00", "US stocks close early (Christmas Eve)", ""),
    ("holiday", "2026-12-25", "09:30", "US stock markets closed (Christmas Day)", ""),
    ("holiday", "2027-01-01", "09:30", "US stock markets closed (New Year's Day)", ""),
    ("holiday", "2027-01-18", "09:30", "US stock markets closed (Martin Luther King Jr. Day)", ""),
    ("holiday", "2027-02-15", "09:30", "US stock markets closed (Washington's Birthday)", ""),
    ("holiday", "2027-03-26", "09:30", "US stock markets closed (Good Friday)", ""),
    ("holiday", "2027-05-31", "09:30", "US stock markets closed (Memorial Day)", ""),
    ("holiday", "2027-06-18", "09:30", "US stock markets closed (Juneteenth, observed)", ""),
    ("holiday", "2027-07-05", "09:30", "US stock markets closed (Independence Day, observed)", ""),
    ("holiday", "2027-09-06", "09:30", "US stock markets closed (Labor Day)", ""),
    ("holiday", "2027-11-25", "09:30", "US stock markets closed (Thanksgiving)", ""),
    ("early", "2027-11-26", "13:00", "US stocks close early (day after Thanksgiving)", ""),
    ("holiday", "2027-12-24", "09:30", "US stock markets closed (Christmas, observed)", ""),
)


def _moment(day: str, clock: str) -> datetime:
    h, m = (int(x) for x in clock.split(":"))
    return datetime.fromisoformat(day).replace(hour=h, minute=m, tzinfo=NEW_YORK).astimezone(timezone.utc)


def events() -> list[dict]:
    out = []
    for kind, day, clock, ref, note in EVENTS:
        k = KINDS[kind]
        out.append({"kind": kind, "at": _moment(day, clock), "name": ref if kind in NAMED else k["name"],
                    "short": k["short"], "tier": k["tier"], "icon": k["icon"],
                    "why": (note + ". " + k["why"]) if kind == "market" and note else k["why"],
                    "reference": ref, "note": note,
                    "link": OFFICIAL.get(kind, ("", ""))[0], "source": OFFICIAL.get(kind, ("", ""))[1]})
    return sorted(out, key=lambda e: e["at"])


def timeline(now: datetime | None = None, days: int = 23) -> list[dict]:
    """Every event from two days back to `days` ahead, for the Tides timeline (it places them by date itself)."""
    now = now or datetime.now(timezone.utc)
    return [e for e in events() if now - timedelta(days=2) <= e["at"] <= now + timedelta(days=days)]


def upcoming(now: datetime | None = None, days: int = 21) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    return [e for e in events() if now - WINDOW_AFTER <= e["at"] <= now + timedelta(days=days)]


def storm_warning(now: datetime | None = None, majors_only: bool = True) -> dict | None:
    """The next major event (Fed, CPI, jobs, or a hand-added flag) due within the next 24 hours, or None. Nothing
    once it has happened (11 Dec 2026: the warning used to run on for a day after the event)."""
    now = now or datetime.now(timezone.utc)
    near = [e for e in events() if e["tier"] in (2, "flag") and e["at"] - WINDOW_BEFORE <= now < e["at"]]
    return min(near, key=lambda e: (e["at"] - now).total_seconds()) if near else None


def pennants(tier) -> str:
    """The calendar's markers: one rock notable, two rocks major, a square flag extreme ("Rocks ahead", 11 Dec 2026;
    they were pennants). The app draws each 🪨 as its rock icon (web/src/components/Rock.jsx)."""
    return {1: "🪨", 2: "🪨🪨", "flag": "🟥"}.get(tier, "")


def when_words(at: datetime, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    seconds = (at - now).total_seconds()
    if seconds < 0:
        hours = -seconds / 3600
        return t("{n:.0f} hours ago", n=hours) if hours < 48 else t("{n:.0f} days ago", n=hours / 24)
    hours = seconds / 3600
    if hours < 1:
        return t("within the hour")
    if hours < 48:
        return t("in {n:.0f} hours", n=hours)
    return t("in {n:.0f} days", n=hours / 24)
