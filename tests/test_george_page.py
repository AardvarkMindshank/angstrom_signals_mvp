"""🧭 George's page: holdings and money (service/george.py)."""
from datetime import datetime, timedelta, timezone

from service import george

NOW = datetime(2026, 12, 30, 9, tzinfo=timezone.utc)


def row(pid, key="Crypto|solana", conn="c1", **k):
    return {"connection_id": conn, "platform": "etoro", "position_id": pid, "asset_key": key, "symbol": key.split("|")[1], "name": key,
            "asset_class": "crypto", "direction": "long", "opened_at": "2026-12-01T00:00:00Z", "entry_price": 100, "current_price": 120,
            "units": 1, "invested_usd": 100, "value_usd": 120, "pnl_usd": 20, "leverage": 1, "copied": False, "stop_loss": 90, **k}


def test_the_parts_of_one_holding_are_added_up():
    rows = [row("1"), row("2", entry_price=60, units=3, invested_usd=180, value_usd=360, pnl_usd=180, stop_loss=None, opened_at="2026-11-01T00:00:00Z"),
            row("3", direction="short"), row("4", conn="c2"), row("5", copied=True)]
    got = george.holdings(rows, {("c1", "1"): "swing", ("c1", "2"): "swing"}, 1000)
    h = next(x for x in got if x["parts"] == 2)
    assert (h["entry"], h["units"], h["value"], h["pnl"], h["pnl_pct"]) == (70, 4, 480, 200, 71.4)
    assert h["style"] == "swing" and h["stops"] == [90] and h["no_stop"] == 1 and h["opened_at"].startswith("2026-11-01")
    assert len(got) == 3 and h["share"] == 84.0 and h["size"] == "too_big"          # every part of the asset counts to its size


def test_a_mixed_or_missing_style_is_asked_not_guessed():
    rows = [row("1"), row("2")]
    assert george.holdings(rows, {("c1", "1"): "swing", ("c1", "2"): "hold"}, 0)[0]["style"] is None
    assert george.holdings(rows, {("c1", "1"): "swing"}, 0)[0]["style"] is None


def test_an_unknown_profit_stays_unknown():
    h = george.holdings([row("1", pnl_usd=None, invested_usd=None, entry_price=None)], {}, 500)[0]
    assert h["pnl"] is None and h["pnl_pct"] is None and h["entry"] is None and h["value"] == 120


def test_the_page_says_how_old_each_platform_is(monkeypatch):
    tables = {"trade_connections": [{"id": "c1", "platform": "etoro", "status": "ok", "cash_usd": 80, "portfolio_at": (NOW - timedelta(minutes=5)).isoformat()},
                                    {"id": "c2", "platform": "etoro", "status": "failing", "cash_usd": 0, "portfolio_at": (NOW - timedelta(days=1)).isoformat()}],
              "trade_open_positions": [row("1"), row("2", conn="c2", copied=True), row("9", conn="gone")], "trade_plans": [], "trade_ticket_plans": [], "user_preferences": []}

    class Q:
        def __init__(self, t): self.t, self.r = t, None
        def __getattr__(self, _n): return lambda *a, **k: self
        def range(self, a, b):
            self.r = (a, b)
            return self
        def execute(self):
            d = tables[self.t]
            return type("R", (), {"data": d[self.r[0]:self.r[1] + 1] if self.r else d})

    db = type("D", (), {"table": lambda _s, t: Q(t)})()
    got = george.positions(db, "u", NOW)
    assert got["money"] == {"total": 320.0, "cash": 80.0, "invested": 240.0, "copied": 120.0, "copied_n": 1, "partial": False}
    assert [p["state"] for p in got["platforms"]] == ["fresh", "old"] and len(got["holdings"]) == 1


def test_the_members_own_answer_wins_while_a_position_it_was_for_is_open():
    rows, hid = [row("1"), row("2")], "c1|Crypto|solana|long"
    pick = lambda c: george.holdings(rows, {("c1", "1"): "swing", ("c1", "2"): "swing"}, 0, c)[0]["style"]     # noqa: E731
    assert pick({hid: {"s": "long", "p": ["2"]}}) == "long"
    assert pick({hid: {"s": "long", "p": ["77"]}}) == "swing"                     # an earlier holding of the same asset
    assert pick({hid: {"s": "nonsense", "p": ["1"]}}) == "swing"


def test_a_tickets_style_beats_its_suggested_purpose_and_a_trend_is_asked():
    tables = {"trade_plans": [{"connection_id": "c", "position_id": 1, "kind": "hold"}, {"connection_id": "c", "position_id": 2, "kind": "trend"}, {"connection_id": "c", "position_id": 3, "kind": "hedge"}],
              "trade_ticket_plans": [{"connection_id": "c", "style": "long", "links": {"positions": [1]}}]}

    class Q:
        def __init__(self, t): self.t = t
        def __getattr__(self, _n): return lambda *a, **k: self
        def execute(self): return type("R", (), {"data": tables[self.t]})

    assert george._styles(type("D", (), {"table": lambda _s, t: Q(t)})(), "u") == {("c", "1"): "long"}


def test_a_value_we_dont_have_is_never_nought():
    h = george.holdings([row("1"), row("2", value_usd=None, invested_usd=None)], {}, 1000)[0]
    assert h["value"] is None and h["share"] is None and h["pnl_pct"] is None


def test_leverage_counts_to_the_size():
    h = george.holdings([row("1", invested_usd=50, value_usd=50, pnl_usd=0, leverage=5)], {}, 1000)[0]
    assert h["share"] == 5.0 and h["size"] == "too_big"
