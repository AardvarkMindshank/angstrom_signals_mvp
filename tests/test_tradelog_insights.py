"""Trade Log insights (tradelog_insights.py): each part worked out from a few hand-made trades."""
from datetime import date

import tradelog
import tradelog_insights as ti


def _t(i, net, cls="crypto", copied=False, opened="2026-01-05T10:00:00Z", closed="2026-01-20T10:00:00Z", **kw):
    return {"id": i, "connection_id": "c", "name": f"A{i % 3}", "asset_class": cls, "direction": "long",
            "opened_at": opened, "closed_at": closed, "invested_usd": 100.0, "leverage": 1, "net_result_usd": net,
            "copied": copied, "fees_usd": 0, **kw}


def test_account_compounds_daily_gain_and_finds_the_deepest_fall():
    gains = [["2026-01-%02d" % d, 0.10] for d in range(1, 11)] + [["2026-01-%02d" % d, -0.05] for d in range(11, 31)]
    bench = {"btc": [["2025-12-29", 100.0], ["2026-01-26", 150.0]]}
    a = ti.account(gains, bench, None)
    level = 1.1 ** 10 * 0.95 ** 20
    assert a["total_pct"] == round((level - 1) * 100, 1)
    assert a["deepest"]["pct"] == round((0.95 ** 20 - 1) * 100, 1) and a["deepest"]["from"] == "2026-01-10"
    assert a["bench"]["btc"]["total"] == 50.0
    assert a["months"]["2026-01"] == a["total_pct"]


def test_closed_stats_compare_and_whose():
    trips = [_t(1, 50), _t(2, -20), _t(3, 10, copied=True), _t(4, -40, copied=True)]
    doc = ti.build(trips, {}, [], [], {}, {}, "own", "all", date(2026, 11, 26))
    assert doc["closed"]["trades"] == 2 and doc["closed"]["net"] == 30.0 and doc["closed"]["win_rate"] == 50.0
    assert doc["compare"]["copied"]["net"] == -30.0
    assert doc["account"] is None and doc["open"] is None


def test_period_keeps_trades_closed_inside_it():
    trips = [_t(1, 50, closed="2026-06-01T00:00:00Z"), _t(2, -20, closed="2020-06-01T00:00:00Z")]
    doc = ti.build(trips, {}, [], [], {}, {}, "all", "1y", date(2026, 11, 26))
    assert doc["closed"]["trades"] == 1


def test_edge_ignores_a_box_holding_nearly_every_trade():
    trips = [_t(i, 10) for i in range(20)] + [_t(100 + i, -30, cls="stocks") for i in range(6)]
    e = ti.edge(trips, {})
    assert e["leak"]["label"] == "stocks" and e["edge"]["label"] == "crypto"
    longs = [_t(i, 5) for i in range(30)] + [dict(_t(50 + i, -1), direction="short") for i in range(2)]
    assert ti.edge(longs, {})["edge"] is None or ti.edge(longs, {})["edge"]["label"] != "long"


def test_market_state_takes_direction_from_trend():
    assert ti.market_state({"regime": "trending", "trend": 40}) == "up"
    assert ti.market_state({"regime": "trending", "trend": -10}) == "down"
    assert ti.market_state({"regime": "ranging", "trend": 40}) == "side"
    assert ti.market_state({}) is None


def test_exit_facts_real_stop_r_and_ending():
    first = {"openRate": 100.0, "isBuy": True, "leverage": 1}
    hit = tradelog.exit_facts(first, {"closeRate": 90.1, "stopLossRate": 90.0, "takeProfitRate": 0}, 1000.0, -99.0)
    assert hit["exit_kind"] == "stop_loss" and hit["risk_r"] == round(-99.0 / 100.0, 2)
    default = tradelog.exit_facts(first, {"closeRate": 120.0, "stopLossRate": 0, "takeProfitRate": 1000.0}, 1000.0, 200.0)
    assert default["exit_kind"] == "by_hand" and default["risk_r"] is None and default["stop_loss"] is None
    target = tradelog.exit_facts(first, {"closeRate": 130.0, "stopLossRate": 0, "takeProfitRate": 130.0}, 1000.0, 300.0)
    assert target["exit_kind"] == "take_profit"


def test_exit_facts_trailing_stop_in_profit_and_gap_fill():
    first = {"openRate": 100.0, "isBuy": True, "leverage": 1}
    trailed = tradelog.exit_facts(first, {"closeRate": 129.9, "stopLossRate": 130.0, "takeProfitRate": 0,
                                          "trailingStopLoss": True}, 1000.0, 299.0)
    assert trailed["exit_kind"] == "trailing_stop" and trailed["stop_loss"] == 130.0
    assert trailed["risk_r"] is None                 # the stop was moved into profit: no honest R from it
    gapped = tradelog.exit_facts(first, {"closeRate": 85.0, "stopLossRate": 90.0, "takeProfitRate": 0}, 1000.0, -150.0)
    assert gapped["exit_kind"] == "stop_loss" and gapped["risk_r"] == round(-150.0 / 100.0, 2)
    manual = tradelog.exit_facts(first, {"closeRate": 95.0, "stopLossRate": 90.0, "takeProfitRate": 0}, 1000.0, -50.0)
    assert manual["exit_kind"] == "by_hand"
    split = tradelog.exit_facts(first, {"closeRate": 20.0, "stopLossRate": 90.0, "takeProfitRate": 0}, 1000.0, -800.0)
    assert split["exit_kind"] == "by_hand"           # 78% past the stop: a data error, not a gap fill
    at_entry = tradelog.exit_facts(first, {"closeRate": 100.0, "stopLossRate": 100.0, "takeProfitRate": 0}, 1000.0, -1.0)
    assert at_entry["exit_kind"] == "stop_loss" and at_entry["risk_r"] is None       # break-even stop
    lev = {"openRate": 100.0, "isBuy": True, "leverage": 5}
    lv = tradelog.exit_facts(lev, {"closeRate": 95.0, "stopLossRate": 95.0, "takeProfitRate": 0}, 100.0, -25.0)
    assert lv["exit_kind"] == "stop_loss" and lv["risk_r"] == round(-25.0 / (100.0 * 5 * 0.05), 2)
    blank = tradelog.exit_facts({"openRate": 100.0, "isBuy": None, "leverage": 1},
                                {"closeRate": 120.0, "stopLossRate": 0.01, "takeProfitRate": 0}, 1000.0, 200.0)
    assert blank["exit_kind"] == "by_hand" and blank["stop_loss"] is None   # missing side read as long; eToro's default stop
    short = {"openRate": 100.0, "isBuy": False, "leverage": 1}
    s_trail = tradelog.exit_facts(short, {"closeRate": 80.1, "stopLossRate": 80.0, "takeProfitRate": 0}, 1000.0, 199.0)
    assert s_trail["exit_kind"] == "stop_loss" and s_trail["risk_r"] is None


def test_trade_moves_kept_and_after():
    candles = [["2026-01-%02d" % d, 0, 100 + d, 100, 100 + d] for d in range(1, 31)] + \
              [["2026-02-%02d" % d, 0, 140, 120, 140.0] for d in range(1, 26)]
    trip = {"opened_at": "2026-01-01T00:00:00Z", "closed_at": "2026-01-11T00:00:00Z", "direction": "long",
            "entry_price": 100.0, "exit_price": 105.5, "net_result_usd": 5.5}
    m = tradelog.trade_moves(trip, candles)
    assert m["kept_pct"] == 50.0                     # best high 111 → kept 5.5 of 11
    assert m["after20_pct"] == round((140 / 105.5 - 1) * 100, 2)   # the 20th trading day after: 1 Feb


def test_habits_need_enough_own_trades():
    assert ti.habits([_t(i, 1) for i in range(5)]) == []


def test_open_now_groups_by_asset_and_adds_cash():
    opened = [{"name": "Bitcoin", "invested_usd": 100, "value_usd": 80, "copied": False, "asset_key": "k",
               "stop_loss": 70, "current_price": 100, "direction": "long", "overnight_fees_usd": 2},
              {"name": "Bitcoin", "invested_usd": 50, "value_usd": 60, "copied": False, "asset_key": "k",
               "stop_loss": None, "current_price": 100, "direction": "long"}]
    o = ti.open_now(opened, [{"cash_usd": 10, "portfolio_at": "2026-11-26T00:00:00Z"}], {"k": {"regime": "ranging"}})
    assert o["account"] == 150.0 and o["pnl"] == -10.0 and o["rows"][0]["positions"] == 2
    assert o["rows"][0]["stop_pct"] is None and o["rows"][0]["stops_set"] == 1 and o["rows"][0]["now"] == "side"


def test_staking_rewards_are_not_trades():
    first = {"openTimestamp": "2026-06-08T08:54:18Z", "isBuy": True, "leverage": 1, "socialTradeId": 0}
    assert tradelog.is_reward(first, "ADA", "crypto", 2.34)
    assert not tradelog.is_reward(first, "ADA", "crypto", 400.0)                 # a real buy
    assert not tradelog.is_reward(dict(first, openTimestamp="2026-06-20T08:00:00Z"), "ADA", "crypto", 2.0)
    assert not tradelog.is_reward(first, "MANA", "crypto", 24.99)
    trips = [_t(1, 50), _t(2, -1, reward=True)]
    doc = ti.build(trips, {}, [], [], {}, {}, "own", "all", date(2026, 11, 26))
    assert doc["closed"]["trades"] == 1 and doc["rewards"]["count"] == 1


def test_size_after_a_loss_is_found():
    trips = []
    for i in range(24):                              # one trade a day, each closed before the next opens
        day = "2026-02-%02d" % (i + 1)
        lost_before = i > 0 and (i - 1) % 2 == 0
        trips.append(_t(i, -10 if i % 2 == 0 else 10, opened=day + "T09:00:00Z", closed=day + "T17:00:00Z",
                        invested_usd=300.0 if lost_before else 100.0))
    h = {x["key"]: x for x in ti.habits(trips)}
    assert h["size_after_loss"]["times"] == 3.0 and h["size_after_loss"]["kind"] == "bad"


class _Res:
    def __init__(self, data, count=None):
        self.data, self.count = data, count


class _Tbl:
    """A tiny stand-in for the database, recording what was read and written."""
    def __init__(self, db, name):
        self.db, self.name, self.where, self.head = db, name, {}, False

    def select(self, cols="*", count=None, head=False):
        self.head = head
        return self

    def eq(self, c, v):
        self.where[c] = v
        return self

    def order(self, *a, **k):
        return self

    def limit(self, *a):
        return self

    def range(self, *a):
        return self

    def upsert(self, rows, **k):
        self.db.written += rows
        return self

    def execute(self):
        self.db.reads.append(self.name)
        rows = [r for r in self.db.tables.get(self.name, []) if all(r.get(c) == v for c, v in self.where.items())]
        return _Res([] if self.head else rows, count=len(rows))


class _Db:
    def __init__(self, tables):
        self.tables, self.reads, self.written = tables, [], []

    def table(self, name):
        return _Tbl(self, name)


def test_a_sync_without_a_newly_closed_trade_reworks_only_the_open_positions():
    from datetime import datetime, timezone

    kept = {"start": None, "edge": {"rows": ["kept"]}, "closed": {"count": 3}, "open": None, "trips_mark": "3|t1"}
    db = _Db({"trade_insights": [{"user_id": "u", "scope": "all", "whose": w, "period": "all", "data": dict(kept)} for w in ("own",)],
              "trade_open_positions": [{"user_id": "u", "connection_id": "c", "asset_key": None, "name": "SOL", "invested_usd": 100,
                                        "value_usd": 110, "pnl_usd": 10, "units": 1, "opened_at": "2026-11-01T00:00:00Z", "copied": False}],
              "trade_series": []})
    n = ti.refresh_small(db, "u", [{"id": "c", "cash_usd": 5, "portfolio_at": "2026-11-29T00:00:00Z"}], None,
                         datetime(2026, 11, 29, tzinfo=timezone.utc), "3|t1")
    assert n == 1 and "trade_round_trips" not in db.reads                # the trade history isn't read
    doc = db.written[0]["data"]
    assert doc["edge"] == {"rows": ["kept"]} and doc["closed"] == {"count": 3}   # worked out from closed trades: kept
    assert doc["open"] is not None                                         # open positions: worked out again


def test_a_newly_closed_trade_means_the_whole_lot_is_worked_out():
    from datetime import datetime, timezone

    db = _Db({"trade_insights": [{"user_id": "u", "scope": "all", "whose": "own", "period": "all", "data": {"trips_mark": "3|t1"}}]})
    assert ti.refresh_small(db, "u", [{"id": "c"}], None, datetime(2026, 11, 29, tzinfo=timezone.utc), "4|t2") is None
