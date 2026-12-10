"""George, the autopilot: market state, playbook, running funnels through, levels (10 Dec 2026)."""

import pandas as pd

import george


def test_market_state_from_breadth():
    assert george.market_state(0.7) == "uptrend"
    assert george.market_state(0.6) == "uptrend"
    assert george.market_state(0.4) == "downtrend"
    assert george.market_state(0.5) == "mixed"
    assert george.market_state(None) == "mixed"


def test_every_playbook_funnel_exists_in_every_market():
    import funnel_templates as ft

    for state in george.STATES:
        for kind, direction in george.PLAYBOOK[state]:
            for market in george.MARKETS:
                f = ft.provided_funnel(kind, direction, market)
                assert f["direction"] == direction and f["stages"]


class Store:
    def __init__(self, universe):
        self._u = universe

    def universe(self, market):
        return self._u.get(market, {})


def test_build_runs_the_playbook_and_keeps_only_assets_through_every_stage():
    uni = {"crypto": {f"c{i}": {"name": f"Coin {i}", "symbol": f"C{i}", "rank": i} for i in range(5)}}
    calls = []

    def evaluate(doc, assets, cutoff):
        calls.append(doc.get("name"))
        # c0..c3 in a daily uptrend (80%: uptrend); only c1 passes every other stage
        if doc.get("name", "").startswith("EMA 20 above EMA 50 (daily)") and len(calls) == 1:
            return [{"id": a[1], "answer": "yes" if a[1] != "c4" else "no"} for a in assets]
        return [{"id": a[1], "answer": "yes" if a[1] == "c1" else "no"} for a in assets]

    data = george.build(Store(uni), evaluate, now=pd.Timestamp("2026-12-10T08:30Z"), log=lambda m: None,
                        summarise=lambda m, o, c=None: {"text": "ok", "tr": {}})
    assert data["markets"]["crypto"]["state"] == "uptrend"
    assert [p["direction"] for p in data["markets"]["crypto"]["playbook"]] == ["long", "long", "short"]
    ids = {(o["id"], o["direction"]) for o in data["opportunities"] if not o["almost"]}
    assert ids == {("c1", "long"), ("c1", "short")}
    long = next(o for o in data["opportunities"] if o["direction"] == "long")
    assert long.get("also")                     # found by the dip and the trend funnels: one entry
    assert data["summary"]["text"] == "ok"


def test_levels_long_and_short():
    sup = [{"low": 95, "high": 97, "mid": 96, "touches": 4}, {"low": 80, "high": 82, "mid": 81, "touches": 5}]
    res = [{"low": 110, "high": 112, "mid": 111, "touches": 3}]
    lv = george.plan_levels("long", 100, 4, sup, res)
    assert lv["entry"] == {"low": 95, "high": 97, "from": "zone", "touches": 4}
    assert lv["wrong_if"]["price"] == 93          # half an ATR under the zone
    assert lv["target_1"]["price"] == 100         # one ATR above the middle of the entry
    assert lv["target_2"]["price"] == 110 and lv["reward_risk"] == round(4 / 3, 2)
    sh = george.plan_levels("short", 100, 4, sup, res, liq={"largest_short_level": {"price": 113}})
    assert sh["entry"]["from"] == "price"         # resistance 11 away: more than 1.5 ATR
    assert sh["wrong_if"]["price"] == 103         # half an ATR above the entry band (99-101)
    assert sh["target_1"]["price"] == 96.5        # one ATR below the average entry (100 and 101)
    assert george.plan_levels("long", 100, None, [], [])["note"]


def test_template_summary():
    text = george.template_summary({"crypto": {"state": "downtrend", "checked": 40}},
                                   [{"direction": "short"}, {"direction": "long"}])
    assert "Crypto is in a downtrend" in text and "2 possible trades: 1 long and 1 short" in text


def test_ladder_steps_across_the_entry_zone_nearest_first():
    lv = george.plan_levels("long", 100, 4, [{"low": 95, "high": 97, "mid": 96, "touches": 4}], [])
    assert [s["price"] for s in lv["ladder"]] == [97, 96, 95] and sum(s["share"] for s in lv["ladder"]) == 1.0
    sh = george.plan_levels("short", 100, 4, [], [{"low": 101, "high": 103, "mid": 102, "touches": 2}])
    assert [s["price"] for s in sh["ladder"]] == [101, 102, 103]


def test_ladder_uses_liquidation_clusters_and_max_pain():
    sup = [{"low": 95, "high": 97, "mid": 96, "touches": 4}]
    liq = {"largest_long_level": {"price": 93, "usd_estimate": 9e6}}
    lv = george.plan_levels("long", 100, 4, sup, [], liq=liq, max_pain=96)
    whys = [s["why"] for s in lv["ladder"]]
    assert lv["ladder"][2]["price"] == 93 * 1.003 and "liquidation" in whys[2]   # the cluster beats max pain
    assert lv["wrong_if"]["price"] == min(s["price"] for s in lv["ladder"]) - 2
    lv2 = george.plan_levels("long", 100, 4, sup, [], max_pain=95.8)
    assert any(s["why"] == "options max pain" for s in lv2["ladder"])


def test_exit_ladder_for_a_held_long_mirrors_a_short_entry():
    res = [{"low": 108, "high": 110, "mid": 109, "touches": 3}]
    ex = george.exit_ladder("long", 100, 4, [], res, liq={"largest_short_level": {"price": 112, "usd_estimate": 5e6}})
    assert [round(s["price"], 2) for s in ex] == [108, 110, 111.66]    # zone edges, then the short cluster
    assert abs(sum(s["share"] for s in ex) - 1) < 1e-9


def test_lean_with_or_against_the_idea():
    assert george.lean(40, 1, "long") == "with" and george.lean(40, 1, "short") == "against"
    assert george.lean(70, -1, "long") == "against"           # speculators crowded long: against a long
    assert george.lean(10, 1, "long") == "neutral" and george.lean(None, 1, "long") == "neutral"


def test_storm_warning_reaches_the_summary():
    text = george.template_summary({}, [], {"storm": {"name": "US CPI"}})
    assert "Storm warning: US CPI" in text
