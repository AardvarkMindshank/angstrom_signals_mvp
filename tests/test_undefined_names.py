"""No code may use a name it never defines or imports: Python only finds out when that line runs, on the live service (30 Dec 2026, George's ideas)."""
import os
import pathlib

import pytest

api = pytest.importorskip("pyflakes.api")
from pyflakes import messages

ROOT = pathlib.Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPLICED = {"help_guides.py", "replay_certify.py"}      # run inside the classic app's own names; a name deleted after its last use reads as undefined


class Report:
    def __init__(self):
        self.bad = []

    def flake(self, m):
        if isinstance(m, (messages.UndefinedName, messages.UndefinedLocal)):
            self.bad.append(str(m))

    def unexpectedError(self, *a):
        self.bad.append(str(a))

    syntaxError = unexpectedError


def test_every_name_is_defined():
    r = Report()
    files = [*ROOT.glob("*.py"), *(p for d in ("service", "signal_library", "ops") for p in (ROOT / d).rglob("*.py"))]
    for p in files:
        if p.name not in SPLICED:
            api.check(p.read_text(encoding="utf-8"), str(p.relative_to(ROOT)), r)
    assert len(files) > 100 and r.bad == []


def test_the_watch_reads_georges_ideas(monkeypatch):
    """The line that would have reported them unread failed for the same reason."""
    from datetime import datetime, timezone

    import admin_watch
    from service import george

    block = {"counts": {"checked": 5, "unknown": 0}, "late": False, "status": "ok", "day": "2026-12-29", "want": "2026-12-29"}
    monkeypatch.setattr(george, "ideas", lambda db, now=None: {"markets": {"equity": block, "crypto": block}})
    db = type("D", (), {"storage": type("S", (), {"get_bucket": lambda s, b: type("B", (), {"public": False})()})()})()
    got = admin_watch.idea_lines(db, datetime(2026, 12, 30, 12, tzinfo=timezone.utc))
    assert len(got) == 2 and all(": ok, close of 2026-12-29" in x for x in got)
