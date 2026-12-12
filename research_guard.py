"""🔒 The protected hold-out (Angus, 12 Dec 2026): market data from 30 Oct 2024 on is never read, printed or "looked at
once" by any study, must-pass case or check. It stays protected for every test, except that it is already spent for the
Tide and the sea state (docs/research/brief_tides_sea_commodities_2026-12-12.md). The forward test window (R3) opens
on 1 Jan 2027; its tests are fixed before any study's first run, and it is scored once, after the agreed minimum.

Every study's data loader passes its series through cut() before anything else.
"""
from __future__ import annotations

import pandas as pd

HOLDOUT_FROM = pd.Timestamp("2024-10-30")      # first protected day
HOLDOUT_TO = pd.Timestamp("2026-12-31")        # last protected day (Angus, 12 Dec 2026)
FORWARD_FROM = pd.Timestamp("2027-01-01")      # R3: the forward window, approved 12 Dec 2026; also sealed: studies
                                               # don't read it either, only its one agreed scoring does


def cut(data):
    """The series or frame with every row from the hold-out on removed (index by date)."""
    if data is None or not len(data):
        return data
    idx = pd.DatetimeIndex(data.index)
    if idx.tz is not None:
        idx = idx.tz_convert(None)
    return data[idx < HOLDOUT_FROM]
