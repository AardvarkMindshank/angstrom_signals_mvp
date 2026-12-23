"""🎫 Looking after the ticket's plans (service/ticket_watch.py): cancel, stale, snooze, trailing and the long-term exit."""
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from service import ticket_watch as tw

UTC = timezone.utc


def _frame(closes, end="2027-01-15", rng=2.0):
    idx = pd.date_range(end=pd.Timestamp(end, tz="UTC"), periods=len(closes), freq="D")
    c = pd.Series(closes, index=idx, dtype=float)
    return pd.DataFrame({"open": c, "high": c + rng / 2, "low": c - rng / 2, "close": c, "atr": rng}, index=idx)


def _plan(**kw):
    p = {"id": 1, "side": "long", "style": "swing", "created_at": "2027-01-10T00:00:00+00:00", "tp1_at": None,
         "snooze_until": None, "trail": None, "links": {"orders": [1, 2, 3], "positions": []},
         "plan": {"orders": [{"price": 100.0}, {"price": 98.0}, {"price": 96.0}], "avg": 98.0, "tp1": 110.0}}
    p.update(kw)
    return p


def _snap(orders=(), positions=None):
    return {"orders": {str(o): {"price": 100} for o in orders}, "positions": positions or {}}


NOW = datetime(2027, 1, 16, 1, 0, tzinfo=UTC)       # after the 15 Jan crypto close


def test_a_stop_while_orders_wait_says_cancel_now_even_when_snoozed():
    plan = _plan(snooze_until="2027-02-01T00:00:00+00:00", links={"orders": [1, 2, 3], "positions": ["20"]})
    alerts, _ = tw.evaluate(plan, _snap([2, 3]), [{"kind": "stop", "pid": "20"}], None, "crypto", NOW, None)
    assert len(alerts) == 1 and alerts[0]["view"] == "orders" and "Cancel them now" in alerts[0]["text"]


def test_tp1_from_the_live_price_marks_the_plan_and_asks_to_cancel_once():
    plan = _plan(links={"orders": [1, 2, 3], "positions": []})
    snap = _snap([2, 3], {"20": {"order": 1, "stop": 90}})
    alerts, save = tw.evaluate(plan, snap, [], None, "crypto", NOW, {"bid": 110.5, "ask": 111})
    assert save["tp1_at"] and save["links"]["positions"] == ["20"]
    assert [a["view"] for a in alerts] == ["orders"]
    again, _ = tw.evaluate({**plan, **save}, snap, [], None, "crypto", NOW, {"bid": 111, "ask": 112})
    assert again == []                                     # one alert per plan, not every 5 minutes


def test_short_tp1_uses_the_ask():
    plan = _plan(side="short", plan={"orders": [{"price": 100}], "avg": 100, "tp1": 90})
    _, save = tw.evaluate(plan, _snap([1]), [], None, "crypto", NOW, {"bid": 89.5, "ask": 90.4})
    assert "tp1_at" not in save


def test_stale_after_five_days_and_snooze_holds_it_back():
    frame = _frame([100.0] * 30)
    plan = _plan(created_at="2027-01-09T00:00:00+00:00")
    alerts, save = tw.evaluate(plan, _snap([1, 2, 3]), [], frame, "crypto", NOW, None)
    assert len(alerts) == 1 and "5 days have passed" in alerts[0]["text"] and save["trail"]["bar"] == "2027-01-15"
    snoozed = _plan(created_at="2027-01-09T00:00:00+00:00", snooze_until=(NOW + timedelta(days=1)).isoformat())
    assert tw.evaluate(snoozed, _snap([1, 2, 3]), [], frame, "crypto", NOW, None)[0] == []


def test_stale_when_the_price_ran_more_than_a_range_past_order_1():
    frame = _frame([100.0] * 29 + [103.0])
    alerts, _ = tw.evaluate(_plan(created_at="2027-01-14T00:00:00+00:00"), _snap([1]), [], frame, "crypto", NOW, None)
    assert len(alerts) == 1 and "range past order 1" in alerts[0]["text"]


def test_the_bar_still_forming_is_not_used():
    frame = _frame([100.0] * 30, end="2027-01-16")      # 16 Jan's crypto bar closes at midnight
    assert len(tw.closed_bars(frame, "crypto", NOW)) == 29
    ny_before = datetime(2027, 1, 15, 21, 10, tzinfo=UTC)  # 16:10 New York: the share close isn't in yet
    ny_after = datetime(2027, 1, 15, 21, 25, tzinfo=UTC)
    shares = _frame([100.0] * 30, end="2027-01-15")
    assert len(tw.closed_bars(shares, "equity", ny_before)) == 29 and len(tw.closed_bars(shares, "equity", ny_after)) == 30


def test_swing_trails_only_after_tp1_and_steps_by_a_quarter_range():
    closes = list(np.linspace(100, 130, 30))
    frame = _frame(closes, rng=2.0)
    pos = {"20": {"order": 1, "stop": 90.0}, "21": {"order": 1, "stop": 90.0}}
    plan = _plan(links={"orders": [1], "positions": []}, plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": 110.0})
    assert tw.evaluate(plan, _snap([], pos), [], frame, "equity", NOW, None)[0] == []   # no TP1 yet: no trailing
    plan["tp1_at"] = "2027-01-12T00:00:00+00:00"
    alerts, save = tw.evaluate(plan, _snap([], pos), [], frame, "equity", NOW, None)
    assert len(alerts) == 1 and alerts[0]["view"] == "trail-125" and "on all 2 part(s)" in alerts[0]["text"]
    near = {k: {**v, "stop": 124.8} for k, v in pos.items()}                    # less than a quarter range closer
    plan["trail"] = None
    assert tw.evaluate(plan, _snap([], near), [], frame, "equity", NOW, None)[0] == []


def test_crypto_trail_kept_ten_percent_from_the_price_and_close_now_when_past():
    frame = _frame(list(np.linspace(100, 130, 30)), rng=0.5)
    plan = _plan(tp1_at="2027-01-12T00:00:00+00:00", plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": 110.0})
    alerts, _ = tw.evaluate(plan, _snap([], {"20": {"order": 1, "stop": 80}}), [], frame, "crypto", NOW, None)
    assert alerts[0]["view"] == "trail-117"            # 2.5 ranges would be 128.75; eToro needs 10% from 130
    # shares falling through where the exit should be: close, don't move
    down = _frame(list(np.linspace(100, 140, 25)) + [140, 120, 110, 105, 104], rng=1.0)
    plan2 = _plan(tp1_at="2027-01-11T00:00:00+00:00", plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": 110.0})
    alerts2, _ = tw.evaluate(plan2, _snap([], {"20": {"order": 1, "stop": 90}}), [], down, "equity", NOW, None)
    assert any("Close the position now" in a["text"] for a in alerts2)


def test_long_term_weekly_close_below_the_ten_month_average():
    closes = [200.0] * 300 + list(np.linspace(200, 150, 40))
    frame = _frame(closes, end="2027-01-14")         # a Thursday: shares' last full week ended Fri 8 Jan
    plan = _plan(style="long", tp1_at=None, created_at="2026-06-01T00:00:00+00:00",
                 plan={"orders": [{"price": 200}], "avg": 200.0, "tp1": None})
    alerts, save = tw.evaluate(plan, _snap([], {"20": {"order": 1, "stop": 140}}), [], frame, "equity", NOW, None)
    assert any("10-month average" in a["text"] for a in alerts) and save["trail"]["bar"] == "2027-01-08"


def test_done_when_nothing_is_left():
    plan = _plan(links={"orders": [1], "positions": ["20"]})
    _, save = tw.evaluate(plan, _snap([], {}), [], None, "crypto", NOW, None)
    assert save["status"] == "done"
    _, fresh = tw.evaluate(_plan(created_at=NOW.isoformat()), _snap([], {}), [], None, "crypto", NOW, None)
    assert "status" not in fresh                       # eToro may not show a just-sent order yet


def test_a_snooze_ending_within_two_hours_is_over():
    frame = _frame([100.0] * 30)
    plan = _plan(created_at="2027-01-09T00:00:00+00:00", snooze_until=(NOW + timedelta(minutes=50)).isoformat())
    assert len(tw.evaluate(plan, _snap([1, 2, 3]), [], frame, "crypto", NOW, None)[0]) == 1


def test_tp1_before_any_fill_says_the_trade_went_without_you():
    alerts, _ = tw.evaluate(_plan(), _snap([1, 2, 3]), [], None, "crypto", NOW, {"bid": 111, "ask": 112})
    assert "before any order filled" in alerts[0]["text"]


def test_long_term_keeps_its_first_safety_exit_until_the_trail_clears_entry():
    closes = [100.0] * 80 + [101.0] * 20                   # held near entry: no break-even nudge, no "close now"
    frame = _frame(closes, end="2027-01-14", rng=4.0)
    plan = _plan(style="long", created_at="2026-12-01T00:00:00+00:00", plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": None})
    alerts, _ = tw.evaluate(plan, _snap([], {"20": {"order": 1, "stop": 80}}), [], frame, "equity", NOW, None)
    assert alerts == []


def test_crypto_says_close_now_when_the_price_is_already_past():
    frame = _frame(list(np.linspace(100, 140, 26)) + [130, 120, 112, 108], rng=1.0)
    plan = _plan(tp1_at="2027-01-11T00:00:00+00:00", plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": 110.0})
    alerts, _ = tw.evaluate(plan, _snap([], {"20": {"order": 1, "stop": 90}}), [], frame, "crypto", NOW, None)
    assert [a["view"] for a in alerts] == [""] and "Close the position now" in alerts[0]["text"]


def test_short_long_term_exit_says_above():
    closes = [100.0] * 300 + list(np.linspace(100, 150, 40))
    frame = _frame(closes, end="2027-01-14")
    plan = _plan(side="short", style="long", created_at="2026-06-01T00:00:00+00:00",
                 plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": None})
    alerts, _ = tw.evaluate(plan, _snap([], {"20": {"order": 1, "stop": 170}}), [], frame, "equity", NOW, None)
    assert any("above the 10-month average" in a["text"] for a in alerts)


def test_earnings_warned_two_sessions_ahead_only():
    frame = _frame([100.0] * 30, end="2027-01-14")      # last close Thu 14 Jan
    plan = _plan(plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": 120.0})
    pos = _snap([], {"20": {"order": 1, "stop": 90}})
    hit = tw.evaluate(plan, pos, [], frame, "equity", NOW, None, [{"at": "2027-01-18"}])[0]   # Mon: 2 sessions on
    assert any("Earnings are due on 2027-01-18" in a["text"] for a in hit)
    assert tw.evaluate(plan, pos, [], frame, "equity", NOW, None, [{"at": "2027-01-19"}])[0] == []


def test_the_plan_log_records_fills_cancels_moves_and_reminders():
    t0 = datetime(2027, 1, 16, 1, 0, tzinfo=UTC)
    plan = _plan(links={"orders": [1, 2, 3], "positions": []})
    _, s1 = tw.evaluate(plan, _snap([1, 2, 3]), [], None, "crypto", t0, None)
    assert [e["k"] for e in s1["events"]] == ["sent"] and s1["trail"]["seen"]["orders"] == ["1", "2", "3"]
    plan2 = {**plan, **s1}
    snap = {"orders": {"3": {"price": 96}}, "positions": {"20": {"order": 1, "stop": 90, "open": 100}}}
    _, s2 = tw.evaluate(plan2, snap, [], None, "crypto", t0 + timedelta(hours=1), None)
    assert [e["k"] for e in s2["events"]] == ["sent", "fill", "cancel"]
    plan3 = {**plan2, **s2}
    snap3 = {"orders": {}, "positions": {"20": {"order": 1, "stop": 95, "open": 100}}}
    _, s3 = tw.evaluate(plan3, snap3, [], None, "crypto", t0 + timedelta(hours=2), {"bid": 111, "ask": 112})
    assert [e["k"] for e in s3["events"]][-3:] == ["cancel", "move", "tp1"] and s3["events"][-2]["to"] == 95


# 🛡️ automatic (Settings › Trading "Move my safety exit automatically", eToro demo)

def test_auto_moves_instead_of_reminding_once_per_bar():
    frame = _frame(list(np.linspace(100, 130, 30)), rng=2.0)
    pos = {"20": {"order": 1, "stop": 90.0}, "21": {"order": 1, "stop": 90.0}}
    plan = _plan(tp1_at="2027-01-12T00:00:00+00:00", links={"orders": [1], "positions": []},
                 plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": 110.0})
    alerts, save = tw.evaluate(plan, _snap([], pos), [], frame, "equity", NOW, None, auto=True)
    assert alerts == [] and save["acts"] == [{"key": "trail:2027-01-15", "do": "move", "positions": ["20", "21"],
                                              "bar": "2027-01-15", "level": 125.0, "was": 90.0}]
    plan["trail"] = save["trail"]                       # the same bar again: nothing more
    _, again = tw.evaluate(plan, _snap([], pos), [], frame, "equity", NOW, None, auto=True)
    assert "acts" not in again


def test_auto_closes_when_the_close_is_past_the_trail():
    frame = _frame(list(np.linspace(100, 140, 26)) + [130, 120, 112, 108], rng=3.0)
    plan = _plan(tp1_at="2027-01-11T00:00:00+00:00", plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": 110.0})
    alerts, save = tw.evaluate(plan, _snap([], {"20": {"order": 1, "stop": 90}}), [], frame, "crypto", NOW, None, auto=True)
    assert alerts == [] and [a["do"] for a in save["acts"]] == ["close"] and save["acts"][0]["close"] == 108


def test_auto_long_term_exit_closes():
    closes = [200.0] * 300 + list(np.linspace(200, 150, 40))
    frame = _frame(closes, end="2027-01-14")
    plan = _plan(style="long", created_at="2026-06-01T00:00:00+00:00", plan={"orders": [{"price": 200}], "avg": 200.0, "tp1": None})
    alerts, save = tw.evaluate(plan, _snap([], {"20": {"order": 1, "stop": 140}}), [], frame, "equity", NOW, None, auto=True)
    assert any(a["do"] == "close" and "10-month average" in a["why"] for a in save["acts"])
    assert not any("10-month average" in a["text"] for a in alerts)


def test_auto_pauses_when_the_member_widens_the_stop():
    frame = _frame(list(np.linspace(100, 130, 30)), rng=2.0)
    plan = _plan(tp1_at="2027-01-12T00:00:00+00:00", links={"orders": [1], "positions": ["20"]},
                 trail={"seen": {"orders": [], "stops": {"20": 100.0}}},
                 plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": 110.0})
    alerts, save = tw.evaluate(plan, _snap([], {"20": {"order": 1, "stop": 95.0}}), [], frame, "equity", NOW, None, auto=True)
    assert save["trail"]["paused"] and "stopped moving it" in alerts[0]["text"]
    assert "acts" not in save and any(a["view"] == "trail-125" for a in alerts)    # back to reminders


def test_auto_holds_back_on_a_freak_bar_or_stale_prices():
    closes = list(np.linspace(100, 130, 30))
    frame = _frame(closes, rng=2.0)
    frame.iloc[-1, frame.columns.get_loc("high")] = 160.0          # a bad print: 30 ranges tall
    plan = _plan(tp1_at="2027-01-12T00:00:00+00:00", plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": 110.0})
    _, save = tw.evaluate(plan, _snap([], {"20": {"order": 1, "stop": 90.0}}), [], frame, "equity", NOW, None, auto=True)
    assert "acts" not in save
    old = _frame(closes, end="2027-01-05", rng=2.0)                  # prices stopped ten days ago
    _, save2 = tw.evaluate(_plan(tp1_at="2027-01-02T00:00:00+00:00", created_at="2026-12-20T00:00:00+00:00",
                                 plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": 110.0}),
                           _snap([], {"20": {"order": 1, "stop": 90.0}}), [], old, "equity", NOW, None, auto=True)
    assert "acts" not in save2


def test_auto_reports_a_move_eToro_did_not_apply():
    frame = _frame(list(np.linspace(100, 130, 30)), rng=2.0)
    plan = _plan(tp1_at="2027-01-12T00:00:00+00:00", links={"orders": [1], "positions": ["20"]},
                 trail={"bar": "2027-01-15", "auto": {"level": 125.0, "bar": "2027-01-15", "at": (NOW - timedelta(minutes=20)).isoformat()}},
                 plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": 110.0})
    alerts, save = tw.evaluate(plan, _snap([], {"20": {"order": 1, "stop": 90.0}}), [], frame, "equity", NOW, None, auto=True)
    assert "still has it at 90" in alerts[0]["text"] and "auto" not in save["trail"]
    ok = _plan(**{**plan, "trail": {**plan["trail"]}})
    _, save2 = tw.evaluate(ok, _snap([], {"20": {"order": 1, "stop": 125.0}}), [], frame, "equity", NOW, None, auto=True)
    assert "auto" not in save2["trail"]


class _Lab:
    class LabError(Exception):
        pass

    def __init__(self, quote):
        self.quote, self.calls = quote, []

    def live_rate(self, uid, iid):
        return self.quote

    def move_closer(self, uid, pid, level, symbol, kind, note=""):
        self.calls.append(("move", pid, level))

    def close(self, uid, pid, o):
        self.calls.append(("close", pid, o["requestId"]))


def test_carry_out_closes_only_when_eToros_price_agrees(monkeypatch):
    import sys
    plan = _plan(instrument_id=100000)
    act = {"key": "past:2027-01-15", "do": "close", "positions": ["20"], "bar": "2027-01-15", "level": 110.0, "close": 108.0, "why": "x"}
    lab = _Lab({"bid": 112.0, "ask": 112.1})
    monkeypatch.setitem(sys.modules, "service.etoro_demo", lab)
    import service
    monkeypatch.setattr(service, "etoro_demo", lab, raising=False)
    notes, _ = tw.carry_out(None, "u", plan, [act], "crypto", "BTC", NOW)
    assert lab.calls == [] and "didn't close" in notes[0]
    lab.quote = {"bid": 109.0, "ask": 109.1}
    notes, _ = tw.carry_out(None, "u", plan, [act], "crypto", "BTC", NOW)
    rid = lab.calls[0][2]
    tw.carry_out(None, "u", plan, [act], "crypto", "BTC", NOW)
    assert lab.calls[0][0] == "close" and lab.calls[1][2] == rid and "closed the position" in notes[0]   # same request ID: never twice


def test_auto_holds_back_after_a_freak_close_earlier_in_the_trade():
    closes = list(np.linspace(100, 130, 30))
    closes[-4] = 260.0                                   # a bad print three days ago would set the trail itself
    frame = _frame(closes, rng=2.0)
    plan = _plan(tp1_at="2027-01-12T00:00:00+00:00", plan={"orders": [{"price": 100}], "avg": 100.0, "tp1": 110.0, "split": "third"})
    _, save = tw.evaluate(plan, _snap([], {"20": {"order": 1, "stop": 90.0}}), [], frame, "equity", NOW, None, auto=True)
    assert "acts" not in save


def test_long_term_auto_exit_waits_while_orders_wait():
    closes = [200.0] * 300 + list(np.linspace(200, 150, 40))
    frame = _frame(closes, end="2027-01-14")
    plan = _plan(style="long", created_at="2026-06-01T00:00:00+00:00", plan={"orders": [{"price": 200}], "avg": 200.0, "tp1": None})
    alerts, save = tw.evaluate(plan, _snap([2], {"20": {"order": 1, "stop": 140}}), [], frame, "equity", NOW, None, auto=True)
    assert "acts" not in save and any("10-month average" in a["text"] for a in alerts)


class _DB:
    def __init__(self, tables):
        self.tables, self.t = tables, None

    def table(self, name):
        self.t = name
        return self

    def select(self, *a):
        return self

    def eq(self, *a):
        return self

    def limit(self, *a):
        return self

    def execute(self):
        return type("R", (), {"data": self.tables.get(self.t, [])})()


def test_auto_allowed_needs_the_setting_an_admin_and_no_master_switch():
    ok = {"app_settings": [], "profiles": [{"role": "admin"}], "user_preferences": [{"settings": {}}]}
    assert tw.auto_allowed(_DB(ok), "u") is True
    assert tw.auto_allowed(_DB({**ok, "user_preferences": [{"settings": {"auto_trail": False}}]}), "u") is False
    assert tw.auto_allowed(_DB({**ok, "profiles": [{"role": "member"}]}), "u") is False
    assert tw.auto_allowed(_DB({**ok, "app_settings": [{"value": {"off": True}}]}), "u") is False


def test_carry_out_touches_only_the_plans_own_asset(monkeypatch):
    import sys
    import service
    lab = _Lab({"bid": 100.0, "ask": 100.1})
    monkeypatch.setitem(sys.modules, "service.etoro_demo", lab)
    monkeypatch.setattr(service, "etoro_demo", lab, raising=False)
    act = {"key": "trail:2027-01-15", "do": "move", "positions": ["20", "21"], "bar": "2027-01-15", "level": 95.0, "was": 90.0}
    snap = {"orders": {}, "positions": {"20": {"inst": 100000}, "21": {"inst": 999}}}
    tw.carry_out(None, "u", _plan(instrument_id=100000), [act], "equity", "X", NOW, snap)
    assert [c[1] for c in lab.calls] == [20]


def test_only_one_close_per_look():
    closes = [200.0] * 300 + list(np.linspace(200, 150, 40))
    frame = _frame(closes, end="2027-01-14")
    plan = _plan(style="long", created_at="2026-06-01T00:00:00+00:00", plan={"orders": [{"price": 200}], "avg": 150.0, "tp1": None})
    _, save = tw.evaluate(plan, _snap([], {"20": {"order": 1, "stop": 140}}), [], frame, "equity", NOW, None, auto=True)
    assert sum(a["do"] == "close" for a in save.get("acts", [])) <= 1
