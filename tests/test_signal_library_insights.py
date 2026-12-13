"""🔎 The asset-insight readings as library signals (signal_library/signals_insights.py)."""
import pandas as pd

import signal_library as sl
from signal_library import signals_insights as si
from signal_library.core import SignalRef


def _run(kind, aid, sig, rows, now="2026-12-06T12:00:00Z"):
    si.LOADER = lambda key: {"rows": rows}
    sl.engine.clear_cache()
    try:
        ctx = sl.DataContext(kind, aid, candle_loader=lambda *a: {"error": "none"}, now=now)
        ref = SignalRef.make(sl.REGISTRY.get(sig, 1), "1D")
        return list(sl.evaluate([ref], ctx).values())[0]
    finally:
        si.LOADER = si.default_loader


def test_reads_the_newest_day_and_the_weeks_change():
    rows = [{"day": "2026-11-28", "insider_buying": 10}, {"day": "2026-12-05", "insider_buying": 70}, {"day": "2026-12-07", "insider_buying": 99}]
    r = _run("equity", "AAPL", "insights.insider_buying", rows)
    assert r.status == "ok" and r.value["score"] == 70 and r.value["change_7d"] == 60 and r.value["day"] == "2026-12-05"


def test_stale_after_four_days_and_stocks_only():
    r = _run("equity", "AAPL", "insights.squeeze", [{"day": "2026-11-25", "squeeze": 40}])
    assert r.status == "stale"
    assert _run("crypto", "bitcoin", "insights.squeeze", [{"day": "2026-12-06", "squeeze": 40}]).status == "missing_data"
    assert _run("crypto", "bitcoin", "insights.crowding",
                [{"day": "2026-12-06", "crowding": -64, "updated_at": "2026-12-06T10:00:00+00:00"}]).value["score"] == 64   # 13 Dec 2026: +100 = longs crowded (the stored row runs the other way)
