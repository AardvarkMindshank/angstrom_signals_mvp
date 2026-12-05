"""🕰️ The new app shows moments in the member's own time (5 Dec 2026): a timestamp (…_at, a check, a close) must never go
through dayMonth / dayMonthYear / monthYear, which read a calendar date in UTC and drop the time (Friday's US close
showed as "Dec 4" in Bangkok). Use moment(), clock(), dayOf() or stamp() instead."""
import re
from pathlib import Path

CALL = re.compile(r"\b(dayMonthYear|dayMonth|monthYear)\(([^()]*)\)")
TIMESTAMP = re.compile(r"(_at\b|At\b|checked|recorded|updated|stamp|cutoff|close\b)", re.I)


def test_no_timestamp_is_shown_as_a_bare_date():
    bad = []
    for path in Path("web/src").rglob("*.js*"):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for fn_, arg in CALL.findall(line):
                if TIMESTAMP.search(arg):
                    bad.append(f"{path}:{n}: {fn_}({arg})")
    assert not bad, "\n".join(bad)
