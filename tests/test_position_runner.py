"""🧭 What is at risk on a position, and what counts as done (position_runner.py, service/george.py)."""
from datetime import date, datetime, timedelta, timezone

import pytest

import position_runner as pr
import provided
from service import george

NOW = datetime(2026, 12, 30, 9, tzinfo=timezone.utc)                       # a Wednesday morning


def holding(style, entry, price, units, stop, opened, *, side="long", platform="etoro", key="Stock|X", leverage=1, rows=None, **k):
    rows = rows or [{"position_id": "1", "entry": entry, "units": units, "stop": stop, "leverage": leverage, "opened_at": opened, "value": units * price}]
    up = 1 if side == "long" else -1
    stops = sorted({r["stop"] for r in rows if r["stop"]})
    return {"id": f"c|{key}|{side}", "connection": "c", "platform": platform, "key": key, "name": "X", "symbol": "X", "side": side, "style": style, "price": price, "units": units, "entry": entry,
            "value": units * price, "pnl": up * units * (price - entry), "leverage": leverage, "rows": rows, "positions": [r["position_id"] for r in rows], "stops": stops,
            "no_stop": sum(not r["stop"] for r in rows) if platform == "etoro" else None, "opened_at": opened, "fund": False, "controls": units * price * leverage, "size": None, **k}


def test_the_risk_of_a_position_is_what_its_safety_exit_leaves():
    h = holding("long", 100, 130, 40, 85, "2026-10-01T00:00:00+00:00")
    assert pr.at_risk(h) == {"line": "exits", "now": 1800}
    h["price"] = None                                                       # a missing price counts in full
    assert pr.at_risk(h)["now"] == 5200
    assert pr.at_risk(holding("swing", 100, 130, 40, None, None))["now"] == 5200
    assert pr.at_risk(holding("swing", 100, 130, 40, None, None, platform="other"))["line"] == "unread"
    assert pr.at_risk(holding("hold", 100, 130, 40, None, None)) == {"line": "held", "now": 4160}


def test_nothing_is_made_outside_the_architecture():
    """Angus, 2 Jan 2027: signals, Groups, Sets, funnels, then George. No Group, Set or funnel that members can't see, and no rule of George's own."""
    for name in ("case_groups", "position_funnels", "position_readings"):
        assert not hasattr(provided, name)
    for path in ("george_ideas.py", "position_runner.py", "service/george.py"):
        code = open(path, encoding="utf-8").read()
        for word in ("SignalRef", "evaluate_one", "evaluate_group", "signal_groups", "starter:", "case:", '"gte"', '"lte"', "sl.REGISTRY"):
            assert word not in code, (path, word)
    aliases = set(provided.groups())
    for key, doc in provided.sets().items():
        for g in doc.get("groups") or []:
            assert g["provenance"]["source_config"] in aliases, key
    import george_ideas as gi
    mine = {n for n, *_ in provided.FUNNELS}
    assert set(gi.READS) <= mine


def test_done_is_what_the_platform_shows():
    h = holding("long", 100, 130, 40, 85, "2026-10-01T00:00:00+00:00")
    x = {"subject": "position", "action": "raise", "created_at": "2026-12-30T08:00:00+00:00", "connection_id": "c", "asset_key": "Stock|X", "side": "long", "units_before": 40, "position_ids": ["1"], "advice": {"exit": 118}}
    assert not george.happened(x, [h], "2026-12-30T09:00:00+00:00")
    h["stops"] = [117.9]
    assert george.happened(x, [h], "2026-12-30T09:00:00+00:00") and not george.happened(x, [h], "2026-12-30T07:00:00+00:00")
    assert george.happened({**x, "action": "close"}, [], "2026-12-30T09:00:00+00:00") and not george.happened({**x, "action": "part"}, [h], "2026-12-30T09:00:00+00:00")
    assert george.happened({**x, "subject": "idea", "action": "buy", "units_before": 0}, [h], "2026-12-30T09:00:00+00:00")


def test_a_shorts_exposure_grows_as_the_price_rises():
    row = lambda price, pnl: {"direction": "short", "value_usd": 1000 + pnl, "invested_usd": 1000, "leverage": 1, "pnl_usd": pnl, "units": 10, "current_price": price, "entry_price": 100, "stop_loss": 130, "asset_key": "Stock|X", "connection_id": "c", "position_id": "1", "platform": "etoro"}      # noqa: E731
    for price, pnl, risk in ((120, -200, 100), (80, 200, 500)):
        h = george.holdings([row(price, pnl)], {("c", "1"): "swing"}, 10_000)[0]
        assert h["controls"] == price * 10 and h["dollars"] and pr.at_risk(h)["now"] == risk
