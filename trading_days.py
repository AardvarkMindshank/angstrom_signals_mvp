"""📔 Trading days (1 Dec 2026), as the app's web/src/lib/days.js counts them, for the Passage Plan's waypoints and the
Journal's reviews. The Journal's numbers count only the days the member traded. A trading day: they marked it so
("traded": true), or, unless they marked it "didn't trade" (false), a day they opened or closed a trade of their own, or
charted a course. Copied trades, staking rewards and airdrops never make a trading day; holding positions doesn't.

Days are plain ISO dates ("2026-11-29") in the member's own time zone; rows are journal_days rows by day; traded is the
set of days with a trade of their own opened or closed."""
from datetime import date, timedelta


def checked_in(row: dict | None) -> bool:
    return bool(row and (row.get("checked_in_at") or row.get("mood")))


def has_course(row: dict | None) -> bool:
    return bool(row and row.get("plan"))


def trading_day(row: dict | None, traded: bool) -> bool:
    if row and row.get("traded") is True:
        return True
    if row and row.get("traded") is False:
        return False
    return bool(traded) or has_course(row)


def journaled(row: dict | None) -> bool:
    """A trading day fully journaled: a course charted, and a check-in on how it went."""
    return has_course(row) and checked_in(row)


def _back(day: str, n: int = 1) -> str:
    return (date.fromisoformat(day) - timedelta(days=n)).isoformat()


def last_trading_day(days: dict, traded: set, before: str, since: str) -> str | None:
    d = _back(before)
    while d >= since:
        if trading_day(days.get(d), d in traded):
            return d
        d = _back(d)
    return None


def streak(days: dict, traded: set, today: str, since: str) -> int:
    """Trading days in a row fully journaled, counting back from today; days off never break it. Today, while not yet
    checked in, is still open; so is the last trading day before it, as its check-in is this morning's first step."""
    n, seen, d = 0, False, today
    while d >= since:
        row = days.get(d)
        if trading_day(row, d in traded):
            if journaled(row):
                n += 1
            elif d == today and not checked_in(row):
                pass
            elif d < today and not seen and not checked_in(row):
                pass
            else:
                break
            if d < today:
                seen = True
        d = _back(d)
    return n
