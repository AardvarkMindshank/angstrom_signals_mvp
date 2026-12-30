"""🧭 The position funnels (provided.position_funnels, position_runner.py): the head-trader's own three examples, then each rule's edges."""
from datetime import date, datetime, timedelta, timezone

import pytest

import position_runner as pr
import provided
from service import george

NOW = datetime(2026, 12, 30, 9, tzinfo=timezone.utc)                       # a Wednesday morning


def path(points, n, rng, weekly=False, end=date(2026, 12, 29)):
    """Candles whose closes run through `points`, each with the same range; the newest finished one is `end`."""
    k, out = n - 1, []
    for i in range(n):
        x = i / k * (len(points) - 1)
        a = min(int(x), len(points) - 2)
        c = points[a] + (points[a + 1] - points[a]) * (x - a)
        first = (date(2026, 12, 21) - timedelta(days=7 * (k - i))) if weekly else end - timedelta(days=k - i)
        out.append((first, first + timedelta(days=6 if weekly else 0), c + rng / 2, c - rng / 2, c, rng))
    return out


def known(**k):
    return {a: {"available": v is not None, "value": v} for a, v in k.items()}


def base(kind, daily, weekly=(), **members):
    return {"kind": kind, "daily": daily, "weekly": list(weekly), "last": daily[-1][4], "groups": {}, "members": known(**{"stage": "under way", "shape": "none", "reason": "F", "crowd": "M", "context": "F", "score": 40, **members})}


def holding(style, entry, price, units, stop, opened, *, side="long", platform="etoro", key="Stock|X", leverage=1, rows=None, **k):
    rows = rows or [{"position_id": "1", "entry": entry, "units": units, "stop": stop, "leverage": leverage, "opened_at": opened, "value": units * price}]
    up = 1 if side == "long" else -1
    stops = sorted({r["stop"] for r in rows if r["stop"]})
    return {"id": f"c|{key}|{side}", "connection": "c", "platform": platform, "key": key, "name": "X", "symbol": "X", "side": side, "style": style, "price": price, "units": units, "entry": entry,
            "value": units * price, "pnl": up * units * (price - entry), "leverage": leverage, "rows": rows, "positions": [r["position_id"] for r in rows], "stops": stops,
            "no_stop": sum(not r["stop"] for r in rows) if platform == "etoro" else None, "opened_at": opened, "fund": False, "controls": units * price * leverage, "size": None, **k}


def go(h, b, *, money=50_000, controls=None, sold=0, now=NOW, **k):
    controls = h["controls"] if controls is None else controls
    got = pr.facts(h, h["rows"], b, money=money, controls=controls, sold=sold, now=now, **k)
    h["kind"] = b["kind"]
    out = pr.run(h, got, b, money=money, controls=controls)
    return out, pr.at_risk(h, out, money)


def equity(best=136, stop=85, price=130, **k):
    weekly = path([90, 100, best, price], 60, 6, weekly=True)
    opened = next(b for b in weekly if b[4] >= 100)[0]
    daily = path([99, 100, best, price], 400, 2)
    d = next(b for b in daily if b[0] >= opened)
    h = holding("long", d[4], price, 40, stop, opened.isoformat() + "T00:00:00+00:00")
    return h, base("equity", daily, weekly, average={"position": "above"}, **k)


def coin(price=61.5, stop=45, best=62, days=40, **k):
    daily = path([50, 50, best, price], 401, 3)
    opened = date(2026, 12, 29) - timedelta(days=270)
    h = holding("swing", 50, price, 60, stop, opened.isoformat() + "T05:00:00+00:00", key="Crypto|solana")
    return h, base("crypto", daily, **k)


def test_a_long_term_equity_whose_safety_exit_was_left_behind():
    h, b = equity()
    out, risk = go(h, b)
    assert out["act"] == "raise" and out["reasons"] == ["trail"]
    assert out["amount"]["exit"] == pytest.approx(136 - 18, abs=1.5) and out["amount"]["from"] == 85
    assert risk["now"] == 1800 and risk["after"] == pytest.approx(480, abs=60) and risk["line"] == "exits"


def test_a_coin_at_twice_its_risk_sells_a_third_and_its_exit_follows():
    h, b = coin()
    out, risk = go(h, b, planned={"1": 45})
    assert out["facts"]["profit_r"] == 2.3 and out["act"] == "part" and out["reasons"] == ["target"]
    a = out["amount"]
    assert a["units"] == 20 and a["gain"] == pytest.approx(230) and a["exit"] == pytest.approx(53, abs=.2)
    assert risk["now"] == 990 and risk["after"] == pytest.approx(340, abs=10)


def test_a_hodl_is_never_sold_for_its_trend():
    weekly = path([40_000, 60_000, 100_000, 75_000], 80, 6500, weekly=True)
    daily = path([90_000, 100_000, 75_000], 300, 2000)
    d = max((x for x in daily), key=lambda x: x[4])
    h = holding("hold", d[4], 75_000, .1, None, d[0].isoformat() + "T00:00:00+00:00", key="Crypto|bitcoin")
    out, risk = go(h, base("crypto", daily, weekly, average={"position": "below"}))
    assert out["act"] == "hold" and "trend_gone" in out["warnings"] and risk == {"line": "held", "now": 6000, "after": None}
    assert all(q["key"] not in ("exit_passed", "trail", "no_exit") for f in out["funnels"] if f["key"] != "warn" for q in f["rows"])


def test_unknown_never_fires():
    h, b = coin()
    blank = {"kind": "crypto", "daily": [], "weekly": [], "last": None, "groups": {}, "members": {}}
    out, _ = go(h, blank)
    assert out["act"] == "hold" and out["warnings"] == [] and all(r["why"] or r["state"] != "unknown" for f in out["funnels"] if f["key"] in ("close", "raise") for r in f["rows"])
    h["price"] = None
    assert go(h, b)[0]["act"] == "hold"


def test_an_entry_that_does_not_fit_our_prices_stops_every_price_rule():
    h, b = coin()
    h["rows"][0]["entry"] = h["entry"] = 25                                  # a split since
    out, _ = go(h, b)
    assert out["act"] == "hold" and out["extra"]["off"].startswith("The price you paid")


def test_a_short_mirrors_a_long():
    daily = path([50, 50, 38, 38.5], 401, 3)
    opened = (date(2026, 12, 29) - timedelta(days=270)).isoformat() + "T05:00:00+00:00"
    h = holding("swing", 50, 38.5, 60, 55, opened, side="short", key="Crypto|solana")
    out, _ = go(h, base("crypto", daily), planned={"1": 55})
    assert out["act"] == "part" and out["facts"]["profit_r"] == 2.3 and out["amount"]["exit"] == pytest.approx(47, abs=.2)


def test_a_missing_exit_on_etoro_crypto_is_set_no_closer_than_ten_percent():
    h, b = coin(price=52, stop=None, best=52)
    out, risk = go(h, b)
    assert out["reasons"] == ["no_exit"] and out["amount"]["exit"] == pytest.approx(min(52 - 6, 46.8)) and risk["now"] == 52 * 60
    h, b = coin(price=100, best=100, stop=None)
    assert go(h, b)[0]["amount"]["exit"] == pytest.approx(90) or go(h, b)[0]["act"] == "part"


def test_exits_we_cannot_read_are_said_and_never_guessed():
    h, b = coin(price=52, stop=None, best=52)
    h.update(platform="binance", no_stop=None)
    out, risk = go(h, b)
    assert out["act"] == "hold" and "exit_unread" in out["warnings"] and risk["line"] == "unread" and out["extra"]["belongs"]


def test_a_position_past_its_safety_exit_closes_only_that_part():
    h, b = coin(price=60, best=60)
    d = h["rows"][0]
    h["rows"] = [{**d, "units": 20, "stop": 61}, {**d, "position_id": "2", "units": 40, "stop": 45}]
    h.update(positions=["1", "2"], stops=[45, 61])
    out, _ = go(h, b)
    assert out["act"] == "close" and out["reasons"] == ["exit_passed"] and out["amount"]["units"] == 20


def test_over_the_size_limit_sells_down_to_twenty_percent_and_a_broad_fund_has_no_limit():
    h, b = equity()
    out, _ = go(h, b, money=20_000)                                     # 5,200 of 20,000 is 26%
    assert out["act"] == "part" and out["reasons"] == ["too_big"] and out["amount"]["units"] * 130 == pytest.approx(5200 - 4000)
    h["fund"] = True
    assert go(h, b, money=20_000)[0]["act"] == "raise"
    assert "nearly_big" in go(*equity(), money=5200 / .21)[0]["warnings"]


def test_the_trail_closes_only_a_crossing_seen_since_george_watched(monkeypatch):
    h, b = equity(price=110)                                           # best 136 less 18 is 118: below it
    monkeypatch.setitem(provided.POSITION, "acts_from", "2026-12-30")
    out, _ = go(h, b)
    assert out["act"] == "hold" and "trail_passed" in out["warnings"]
    monkeypatch.setitem(provided.POSITION, "acts_from", "2026-01-01")
    assert go(h, b)[0]["reasons"] == ["past_trail"]


def test_a_report_the_next_session_closes_a_swing_equity_only_when_the_date_is_firm():
    daily = [x for x in path([50, 50, 60, 60], 401, 1)]
    h = holding("swing", 50, 60, 10, 55, (date(2026, 12, 29) - timedelta(days=270)).isoformat() + "T00:00:00+00:00")
    e = {"days_to_report": 1, "estimated": False, "overdue": False}
    assert "report_due" in go(h, base("equity", daily, earnings=e), sold=5)[0]["reasons"]
    assert "report_due" not in go(h, base("equity", daily, earnings=e), sold=5, now=NOW.replace(hour=20))[0]["reasons"]            # it has opened: the jump is over
    out = go(h, base("equity", daily, earnings={**e, "estimated": True}), sold=5)[0]
    assert "report_due" not in out["reasons"] and "report_maybe" in out["warnings"]
    assert "report_due" not in go({**h, "style": "long"}, base("equity", daily, earnings=e))[0]["reasons"]


def test_after_the_first_third_the_exit_follows():
    h, b = coin(price=60, best=62)
    h["units"] = 40
    h["rows"][0]["units"] = 40
    out, _ = go(h, b, sold=20)
    assert out["facts"]["part_sold"] == "yes" and out["act"] == "raise" and out["reasons"] == ["first_third", "trail"] and out["amount"]["exit"] == pytest.approx(53, abs=.2)
    assert go(h, b, sold=None)[0]["facts"]["part_sold"] == "unknown"


def test_every_reason_is_a_rule_the_engine_accepts():
    from signal_groups import decision

    for side in ("long", "short"):
        for f in provided.position_funnels(side):
            for q in f["reasons"]:
                keys = set(pr._keys(q["rule"]))
                groups = {k: provided.groups()[a][1] for k, (a, _c) in provided.position_readings("crypto", side, "swing")["groups"].items()}
                errors, _ = decision.check({"version": decision.VERSION, "rule": q["rule"]}, groups, {k: {"role": "condition"} for k in keys}, lambda _k: {"x"})
                assert not errors, (q["key"], errors)


# ---- the reviewers' cases, 30 Dec 2026
def test_prices_not_in_dollars_are_sized_in_dollars():
    h, b = equity()
    h.update(value=1000.0, controls=1000.0)                                 # 40 units at 130 yen or pence: $1,000, not $5,200
    out, risk = go(h, b, money=4000)
    assert out["act"] == "part" and out["amount"]["share"] == pytest.approx(.2, abs=.001) and out["amount"]["usd"] == pytest.approx(200, abs=1)
    assert risk["now"] == pytest.approx(1800 / 5.2, abs=1)


def test_a_sale_never_loosens_the_safety_exit():
    h, b = coin(stop=54.5)
    out, risk = go(h, b, planned={"1": 45})
    assert out["act"] == "part" and out["amount"]["exit"] is None and risk["after"] == pytest.approx(risk["now"] * 2 / 3, abs=1)
    h, b = equity(stop=122)
    assert go(h, b, money=20_000)[0]["amount"]["exit"] is None


def test_an_oversized_hodl_gets_no_safety_exit():
    h, b = equity(stop=None)
    h["style"] = "hold"
    out, _ = go(h, b, money=20_000)
    assert out["act"] == "part" and out["amount"]["exit"] is None


def test_a_close_under_the_entry_long_ago_is_not_a_new_crossing(monkeypatch):
    monkeypatch.setitem(provided.POSITION, "acts_from", "2026-12-25")
    daily = path([50, 50, 62, 49, 49, 49], 401, 3)
    h = holding("swing", 50, 49, 40, 45, (date(2026, 12, 29) - timedelta(days=340)).isoformat() + "T05:00:00+00:00", key="Crypto|solana")
    out, _ = go(h, base("crypto", daily), sold=20)
    assert out["act"] != "close" and "trail_passed" in out["warnings"]


def test_the_excess_of_one_asset_is_sold_once():
    h, b = equity()
    mine = {"positions": {"money": {"total": 20_000}, "platforms": [], "holdings": [h, {**h, "id": "d|Stock|X|long", "connection": "d", "units": 20, "value": 2600, "controls": 2600}]}, "trips": [], "plans": [], "decisions": [], "asset": {"Stock|X": 7800}}
    sells = [george.position(mine, i, b, {"case": None, "style": "long"}, NOW)["advice"] for i in ("c|Stock|X|long", "d|Stock|X|long")]
    assert sells[0]["amount"]["usd"] == pytest.approx(3800, abs=1) and sells[1]["act"] != "part" and "too_big_elsewhere" in sells[1]["warnings"]


def test_a_part_without_an_exit_gets_one_and_the_good_part_is_left_alone():
    h, b = coin(price=60, best=60)
    d = h["rows"][0]
    h["rows"] = [{**d, "units": 30, "stop": 58}, {**d, "position_id": "2", "units": 30, "stop": None}]
    h.update(positions=["1", "2"], stops=[58], no_stop=1)
    out, risk = go(h, b)
    assert out["reasons"] == ["no_exit"] and out["amount"]["bare"] == 1 and out["amount"]["from"] is None and out["amount"]["exit"] == pytest.approx(54, abs=.1)
    assert risk["now"] == 60 + 1800 and risk["after"] == pytest.approx(60 + 180, abs=3)


def test_closing_only_the_part_past_its_exit_leaves_the_others_risk():
    h, b = coin(price=60, best=60)
    d = h["rows"][0]
    h["rows"] = [{**d, "units": 20, "stop": 61}, {**d, "position_id": "2", "units": 40, "stop": 45}]
    h.update(positions=["1", "2"], stops=[45, 61])
    out, risk = go(h, b)
    assert out["amount"]["parts"] == ["1"] and risk["after"] == 600


def test_a_broad_fund_has_no_size_warning_either():
    h, b = equity()
    h["fund"] = True
    assert "nearly_big" not in go(h, b, money=5200 / .21)[0]["warnings"]


def test_a_big_move_since_the_close_is_not_another_currency():
    h, b = equity(stop=100)
    h["price"] = 112                                                         # 14% under the last close
    assert go(h, b)[0]["extra"]["off"] == ""


def test_a_missing_price_counts_in_full():
    h, _ = equity()
    h["price"] = None
    assert pr.at_risk(h, None, 50_000)["now"] == 5200


def test_going_ahead_is_waited_for_three_days_and_only_for_the_same_reasons():
    h, b = equity()
    out, _ = go(h, b)
    x = {"id": 1, "what": "acted", "action": "raise", "created_at": "2026-12-29T10:00:00+00:00", "advice": {"reasons": ["trail"]}, "position_ids": ["1"], "style": "long"}
    assert george.standing(out, [x], h, NOW)["what"] == "acted"
    assert george.standing(out, [{**x, "created_at": "2026-12-20T10:00:00+00:00"}], h, NOW) is None
    assert george.standing(out, [{**x, "advice": {"reasons": ["no_exit"]}}], h, NOW) is None


def test_an_exit_the_member_raised_on_a_quiet_position_is_waited_for():
    h, b = equity(stop=117.9)
    out, _ = go(h, b)
    assert out["act"] == "hold"
    x = {"id": 1, "what": "acted", "action": "raise", "created_at": "2026-12-29T10:00:00+00:00", "advice": {"reasons": []}, "position_ids": ["1"], "style": "long"}
    assert george.standing(out, [x], h, NOW)["what"] == "acted"


def test_a_part_with_a_tighter_exit_keeps_it():
    h, b = coin()
    d = h["rows"][0]
    for loose, n in ((45, 0), (None, 1)):
        h["rows"] = [{**d, "units": 30, "stop": loose}, {**d, "position_id": "2", "units": 30, "stop": 54.5}]
        h.update(positions=["1", "2"], stops=[x for x in (loose, 54.5) if x], no_stop=n)
        out, risk = go(h, b, planned={"1": 45, "2": 45})
        assert out["amount"]["exit"] == pytest.approx(53, abs=.2) and out["amount"]["improves"] == 1           # only the looser one moves
        assert risk["after"] == pytest.approx((8.5 + 7) * 30 * 2 / 3, abs=5)
    h["rows"] = [{**d, "units": 30, "stop": 54}, {**d, "position_id": "2", "units": 30, "stop": 54.5}]
    h.update(stops=[54, 54.5], no_stop=0)
    assert go(h, b, planned={"1": 45, "2": 45})[0]["amount"]["exit"] is None


def test_a_shorts_exposure_grows_as_the_price_rises():
    row = lambda price, pnl: {"direction": "short", "value_usd": 1000 + pnl, "invested_usd": 1000, "leverage": 1, "pnl_usd": pnl, "units": 10, "current_price": price, "entry_price": 100, "stop_loss": 130, "asset_key": "Stock|X", "connection_id": "c", "position_id": "1", "platform": "etoro"}      # noqa: E731
    for price, pnl, risk in ((120, -200, 100), (80, 200, 500)):
        h = george.holdings([row(price, pnl)], {("c", "1"): "swing"}, 10_000)[0]
        assert h["controls"] == price * 10 and h["dollars"] and pr.at_risk(h, None, 10_000)["now"] == risk


def test_an_old_part_sale_is_not_this_holdings():
    h, _ = coin()
    sale = {"subject": "position", "what": "acted", "action": "part", "done_at": "2026-12-20T00:00:00+00:00", "asset_key": h["key"], "side": "long", "connection_id": "c", "units_before": 90, "position_ids": ["9"]}
    trip = [{"connection_id": "c", "asset_key": "other", "direction": "long", "closed_at": "2026-12-01"}]
    assert george._sold(h, trip, [sale]) == 0 and george._sold(h, trip, [{**sale, "position_ids": ["1"]}]) == 30


def test_a_decision_stands_until_it_should_be_asked_again():
    h, b = equity()
    out, _ = go(h, b)
    x = {"id": 1, "what": "dismissed", "action": "raise", "created_at": "2026-12-29T10:00:00+00:00", "advice": {"reasons": ["trail"], "facts": out["facts"], "extra": dict(out["extra"]), "warnings": []}, "position_ids": ["1"], "style": "long"}
    assert george.standing(out, [x], h, NOW)["id"] == 1
    x["advice"]["extra"]["new_exit"] = out["extra"]["new_exit"] - 7                    # a full range better since
    assert george.standing(out, [x], h, NOW) is None
    x["advice"]["reasons"] = ["no_exit"]
    assert george.standing(out, [x], h, NOW) is None                                 # a new reason
    s = {**x, "what": "snoozed", "action": None, "snooze_until": "2027-01-20T00:00:00+00:00", "advice": {"reasons": [], "warnings": [], "facts": dict(out["facts"]), "extra": dict(out["extra"])}}
    assert george.standing(out, [s], h, NOW)["what"] == "snoozed"
    s["advice"]["extra"]["price"] = 130 + 18.5                                        # it has fallen three weekly ranges since
    assert george.standing(out, [s], h, NOW) is None
    s["snooze_until"] = "2026-12-30T00:00:00+00:00"
    assert george.standing(out, [s], h, NOW) is None


def test_done_is_what_the_platform_shows():
    h, _ = equity()
    x = {"subject": "position", "action": "raise", "created_at": "2026-12-30T08:00:00+00:00", "connection_id": "c", "asset_key": "Stock|X", "side": "long", "units_before": 40, "position_ids": ["1"], "advice": {"exit": 118}}
    assert not george.happened(x, [h], "2026-12-30T09:00:00+00:00")
    h["stops"] = [117.9]
    assert george.happened(x, [h], "2026-12-30T09:00:00+00:00") and not george.happened(x, [h], "2026-12-30T07:00:00+00:00")
    assert george.happened({**x, "action": "close"}, [], "2026-12-30T09:00:00+00:00") and not george.happened({**x, "action": "part"}, [h], "2026-12-30T09:00:00+00:00")
    assert george.happened({**x, "subject": "idea", "action": "buy", "units_before": 0}, [h], "2026-12-30T09:00:00+00:00")


def test_the_four_ways_out_of_a_swing():
    """The head-trader's example, 30 Dec 2026: bought at 50, twice and four times the risk, with each of George's exit settings."""
    def say(tp, trail, sold=0, **k):
        h, b = coin(**k)
        h["way"] = {"tp": tp, "trail": trail}
        return go(h, b, planned={"1": 45}, sold=sold)[0]

    assert say(True, True) == {**say(True, True), "act": "part"} and say(True, True)["reasons"] == ["target"]
    only_tp = say(True, False)
    assert only_tp["act"] == "part" and only_tp["amount"]["exit"] == pytest.approx(50)                 # what was paid, not the trail
    kept = say(True, False, sold=30)
    assert kept["reasons"] == ["first_third"] and kept["amount"]["exit"] == pytest.approx(50)
    assert say(True, False, sold=30, price=71, best=72)["reasons"] == ["second_target"]
    assert "second_target" not in say(True, True, sold=30, price=71, best=72)["reasons"]
    only_trail = say(False, True)
    assert only_trail["act"] == "raise" and only_trail["reasons"] == ["trail"] and only_trail["amount"]["exit"] == pytest.approx(53, abs=.2)
    early = say(False, True, price=52, best=52, stop=40)
    assert early["amount"]["exit"] < 50                                                                 # from the start, so below what was paid
    none = say(False, False)
    assert none["act"] == "hold" and "target" in none["warnings"]


def test_a_long_term_trade_always_trails():
    h, b = equity()
    was = go(h, b)[0]
    h["way"] = {"tp": False, "trail": False}
    assert go(h, b)[0]["amount"] == was["amount"] and go(h, b)[0]["reasons"] == ["trail"]
