"""
The funnel: a dynamic watchlist in stages (decided 10 Nov 2026; docs/research/funnel_brief_2026-11-10.md, "Decision
after review"). This module is the bookkeeping only: what a coin's place is after each stage check. It knows nothing
about candles, storage or alerts, so every rule here is tested on its own.

A funnel is an ordered list of stages, each a saved Set (pinned to a version) on its own timeframe, and a direction
(long or short; each direction is its own funnel). The last stage is the entry check: a coin that holds every stage is
a **Candidate**; one that holds every stage but the last is **Flagged** ("on the shortlist, waiting for the entry
conditions").

Rules (numbers refer to the decision):
* (2) A stage is checked only for coins that hold the stage before; the others show "not checked", never No.
* (4) Entry is immediate on a Yes. With the flicker rule on (the default), a coin stops holding a stage only after
  NO_CLOSES_TO_LEAVE No answers in a row on that stage's timeframe; with it off, one No is enough. The last stage (the
  entry check, often a one-candle event) never has the flicker rule: one No ends it (12 Dec 2026), so a Candidate
  always means the entry conditions hold now. An Unknown between two Nos breaks the run.
* (3) When a stage stops holding, every stage after it is dropped at once (not at its own next close).
* (5) Unknown (missing data) never promotes: a stage that has never said Yes stays not held. A held stage stays held
  but is shown as ❔ Pending, and no Candidate is counted or alerted while any stage is pending. After
  PENDING_CLOSES_TO_LEAVE Unknown closes in a row the stage stops holding.
* (9) Alerts: only on newly becoming a Candidate, latched until the coin stops being a Candidate.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict

YES, NO, UNKNOWN = "yes", "no", "unknown"
NO_CLOSES_TO_LEAVE = 2
PENDING_CLOSES_TO_LEAVE = 3

POOL, STAGE, FLAGGED, CANDIDATE, PENDING = "pool", "stage", "flagged", "candidate", "pending"
ICONS = {POOL: "⚪", FLAGGED: "🚩", CANDIDATE: "✅", PENDING: "❔"}
STAGE_ICONS = ("👁", "🔷", "📋", "📋")            # stage 1, 2, 3 (... the shortlist), by position
DIRECTION_ICONS = {"long": "▲", "short": "▼"}
FLAGGED_HOVER = "On the shortlist: the {stages} agree; waiting for the {entry} entry conditions."
CANDIDATE_HOVER = "Every stage holds, including the {entry} entry conditions. A coin to look at now, not a recommendation."


@dataclass
class StageState:
    held: bool = False
    answer: str | None = None            # the last answer at a close: yes, no, unknown; None = not checked
    no_run: int = 0                      # No answers in a row
    unknown_run: int = 0                 # Unknown answers in a row
    checked_at: str | None = None        # the close it was last checked at (ISO, UTC)
    line: str | None = None              # the deciding line, in words, from the Set's decision
    held_since: str | None = None        # the close it began holding at, this time (ISO, UTC); None while not held
    since_floor: bool = False            # held_since was worked out from stored answers that start there: "at least"
    track: list = field(default_factory=list)   # [[began, ended or None], ...]: when it held, the last TRACK_DAYS


@dataclass
class CoinState:
    stages: list[StageState] = field(default_factory=list)
    latched: bool = False                # a Candidate alert went out and the coin is still a Candidate
    left_pool: bool = False              # no longer in the funnel's pool: not checked, never alerted, not a failure
    quiet: bool = False                  # its first look in this version isn't finished (prices missing, out of time): no alert until it is
    tracked: bool = True                 # each stage's track is complete (False: saved before tracks were kept)

    @classmethod
    def new(cls, n: int) -> "CoinState":
        return cls(stages=[StageState() for _ in range(n)])

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict | None, n: int) -> "CoinState":
        if not d:
            return cls.new(n)
        known = set(StageState.__dataclass_fields__)
        stages = [StageState(**{k: v for k, v in s.items() if k in known}) for s in (d.get("stages") or [])][:n]
        stages += [StageState() for _ in range(n - len(stages))]
        return cls(stages=stages, latched=bool(d.get("latched")), left_pool=bool(d.get("left_pool")),
                   quiet=bool(d.get("quiet")), tracked=bool(d.get("tracked", False)))


def reachable(state: CoinState, k: int) -> bool:
    """Is stage k checked at all? Only when every stage before it holds."""
    return all(s.held for s in state.stages[:k])


def unfinished(state: CoinState) -> bool:
    """A stage it can be checked at has never been answered."""
    return any(reachable(state, k) and s.checked_at is None for k, s in enumerate(state.stages))


def owed(state: CoinState, k: int, timeframes: list[str]) -> bool:
    """Stage k has no answer yet at a close where an earlier stage on the same chart has: the asset got through after stage k ran there."""
    at = state.stages[k].checked_at
    return reachable(state, k) and any(timeframes[j] == timeframes[k] and s.checked_at is not None and (at is None or _later(s.checked_at, at))
                                       for j, s in enumerate(state.stages[:k]))


def record(state: CoinState, k: int, answer: str, at: str, line: str | None = None, flicker: bool = True,
           holds: int | None = None) -> CoinState:
    """The answer of stage k at one of its closes. Ignored (returns the state unchanged) when the stage is not
    reachable; a coin must hold the stages before it to be checked. holds: a Set whose Yes lasts an episode (C1's
    dip, 19 Dec 2026) keeps holding until that many No closes in a row."""
    if not reachable(state, k):
        return state
    s = state.stages[k]
    if s.checked_at is not None and not _later(at, s.checked_at):
        return state                # the same (or an older) candle again: a re-run, or no new candle at this close
                                    # (12 Dec 2026): counted once, not twice
    s.answer, s.checked_at, s.line = answer, at, line
    was = s.held
    if answer == YES:
        if not s.held:                              # begins holding now (5 Dec 2026: "Candidate since …")
            s.held_since, s.since_floor = at, False
            _open(s, at)
        s.held, s.no_run, s.unknown_run = True, 0, 0
    elif answer == NO:
        s.no_run, s.unknown_run = s.no_run + 1, 0
        if s.no_run >= (holds if holds else NO_CLOSES_TO_LEAVE if flicker else 1):
            s.held = False
    else:
        s.unknown_run += 1
        s.no_run = 0                                # No, Unknown, No is not two Nos in a row (12 Dec 2026)
        if s.unknown_run >= PENDING_CLOSES_TO_LEAVE:
            s.held = False
    if not s.held:                                  # (3) the stages after it drop at once
        if was:
            _close(s, at)
        s.held_since, s.since_floor = None, False
        for later in state.stages[k + 1:]:
            if later.held:
                _close(later, at)
            later.held, later.answer, later.no_run, later.unknown_run = False, None, 0, 0
            later.held_since, later.since_floor = None, False
    return state


def _later(at: str, before: str) -> bool:
    """Is `at` a later candle time than `before`? Times are ISO texts; labels that aren't times compare as different."""
    from datetime import datetime

    try:
        return datetime.fromisoformat(at) > datetime.fromisoformat(before)
    except (TypeError, ValueError):
        return at != before


TRACK_DAYS = 60


def _open(s: StageState, at: str) -> None:
    s.track = _trim(list(s.track or []) + [[at, None]], at)


def _close(s: StageState, at: str) -> None:
    track = list(s.track or [])
    if track and track[-1][1] is None:
        track[-1] = [track[-1][0], at]
    s.track = _trim(track, at)


def _trim(track: list, now: str) -> list:
    """Only the last TRACK_DAYS of a stage's track (an open span is always kept)."""
    from datetime import datetime, timedelta

    try:
        cut = (datetime.fromisoformat(now) - timedelta(days=TRACK_DAYS)).isoformat()
    except ValueError:
        return track[-20:]
    return [t for t in track if t[1] is None or t[1] >= cut][-20:]


def track_from_answers(answers: list[list[tuple[str, str]]], flicker: bool = True) -> list[list]:
    """Each stage's track ([[began, ended or None]]) replayed from its stored answers, oldest first, the way record()
    builds it: a Yes starts holding, NO_CLOSES_TO_LEAVE Nos (one without the flicker rule) or PENDING_CLOSES_TO_LEAVE
    Unknowns in a row end it, and a stage holds only while the stage before it holds: it ends when that one does, and
    starts again only at its own next Yes after that one holds again. For stages saved before tracks were kept."""
    out, prev = [], None
    for i, rows in enumerate(answers):
        rows = sorted(rows)
        windows = prev if prev is not None else [[None, None]]
        spans = []
        for oa, ob in windows:
            inside = [(c, a) for c, a in rows if (oa is None or c >= oa) and (ob is None or c < ob)]
            spans += _replay(inside, flicker and i < len(answers) - 1, ob)   # the entry stage: one No ends it
        out.append(spans)
        prev = spans
    return out


def _replay(rows: list, flicker: bool, cut: str | None) -> list:
    spans, start, nos, unknowns = [], None, 0, 0
    for close, answer in rows:
        if answer == YES:
            nos = unknowns = 0
            if start is None:
                start = close
        elif answer == NO:
            nos, unknowns = nos + 1, 0
            if start is not None and nos >= (NO_CLOSES_TO_LEAVE if flicker else 1):
                spans.append([start, close])
                start = None
        else:
            unknowns, nos = unknowns + 1, 0
            if start is not None and unknowns >= PENDING_CLOSES_TO_LEAVE:
                spans.append([start, close])
                start = None
    if start is not None:
        spans.append([start, cut])
    return spans


def place(state: CoinState) -> dict:
    """Where the coin is: {"status", "depth" (stages held in a row), "pending": bool, "leaving": bool}.
    status: pool (no stage held), stage (part way), flagged (all but the last), candidate (all)."""
    n = len(state.stages)
    depth = 0
    for s in state.stages:
        if not s.held:
            break
        depth += 1
    pending = any(s.held and s.answer == UNKNOWN for s in state.stages[:depth])
    leaving = any(s.held and s.answer == NO for s in state.stages[:depth])      # one No; one more and it leaves
    if depth == 0:
        status = POOL
    elif depth == n:
        status = CANDIDATE
    elif depth == n - 1:
        status = FLAGGED
    else:
        status = STAGE
    return {"status": status, "depth": depth, "pending": pending, "leaving": leaving}


def icon(state: CoinState) -> str:
    p = place(state)
    if p["pending"]:
        return ICONS[PENDING]
    if p["status"] == STAGE:
        return STAGE_ICONS[min(p["depth"], len(STAGE_ICONS)) - 1]
    return ICONS[p["status"]]


def alert_due(state: CoinState) -> bool:
    """(9) Alert once on becoming a Candidate; the latch holds until the coin stops being one. Call after each run;
    it updates the latch. A pending Candidate is not alerted (and does not release the latch)."""
    p = place(state)
    if p["status"] == CANDIDATE and not p["pending"]:
        if not state.latched:
            state.latched = True
            return True
        return False
    if p["status"] != CANDIDATE:
        state.latched = False
    return False


def counts(states: dict[str, CoinState], n_stages: int) -> dict:
    """Coins per place, for the stage picker. They always add up to the pool: every coin is counted once."""
    out = {"pool": len(states), "reached": [0] * n_stages, "flagged": 0, "candidate": 0, "pending": 0}
    for st in states.values():
        p = place(st)
        for k in range(p["depth"]):
            out["reached"][k] += 1
        if p["pending"]:
            out["pending"] += 1
        elif p["status"] == CANDIDATE:
            out["candidate"] += 1
        elif p["status"] == FLAGGED:
            out["flagged"] += 1
    return out


def since_from_answers(answers: list[tuple[str, str]], flicker: bool = True, not_before: str | None = None) -> tuple[str | None, bool]:
    """(the close a held stage began holding at, "at least"?) from its stored answers [(close ISO, answer)], oldest
    first, for stages saved before held_since was kept (5 Dec 2026). Walks back from the newest answer the way record()
    walks forward: NO_CLOSES_TO_LEAVE No answers in a row (one without the flicker rule) or PENDING_CLOSES_TO_LEAVE
    Unknowns in a row mean the stage was not holding then, so it began at the first Yes after them. Answers before
    not_before (when the stage before it began holding) don't count. The second value is True when the answers ran
    out before such a break: the oldest Yes is then only a floor ("at least since") unless not_before cut them, in
    which case the stage began when the one before it did (the caller decides)."""
    rows = [(c, a) for c, a in sorted(answers) if not_before is None or c >= not_before]
    earliest, no_run, unknown_run = None, 0, 0
    for close, answer in reversed(rows):
        if answer == YES:
            earliest, no_run, unknown_run = close, 0, 0
        elif answer == NO:
            no_run, unknown_run = no_run + 1, 0
            if no_run >= (NO_CLOSES_TO_LEAVE if flicker else 1):
                return earliest, False
        else:
            unknown_run, no_run = unknown_run + 1, 0
            if unknown_run >= PENDING_CLOSES_TO_LEAVE:
                return earliest, False
    return earliest, earliest is not None
