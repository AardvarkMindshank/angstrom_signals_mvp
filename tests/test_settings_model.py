"""Settings model (docs/design/settings_model.md): direction and chart as settings, settled before the engine runs."""

import copy
import json

import pytest

import provided as pv
import signal_groups as sg
from signal_groups import settings as st

GROUPS = pv.groups()
SETS = pv.sets()


def test_eighteen_groups_and_nineteen_sets():
    assert len(GROUPS) == 18 and len(SETS) == 19


@pytest.mark.parametrize("alias", sorted(GROUPS))
def test_every_group_validates_and_mirrors_are_an_involution(alias):
    body = GROUPS[alias][1]
    assert sg.validate_stored_group(body) == []
    assert st.check_mirrors(body) == []
    assert "mirrors" in body, "every provided Group declares its label mirrors"


@pytest.mark.parametrize("key", sorted(SETS))
def test_every_set_settles_and_validates_for_every_offered_combination(key):
    doc = SETS[key]
    assert sg.validate_stored_set(doc) == []
    _default, allowed = st.charts_of(doc)
    for chart in allowed:
        for d in st.DIRECTIONS:
            plain = st.settle_set(doc, chart, d, "equity" if key == "pv:D1" else "crypto")
            assert sg.validate_set(plain) == []
            assert not any(k in plain for k in st.SET_KEYS)


@pytest.mark.parametrize("key", [k for k, d in SETS.items() if st.direction_mode(d) == "mirror"])
def test_mirror_of_mirror_is_the_long_rule(key):
    doc = SETS[key]
    mirrors = {g["key"]: g["snapshot"].get("mirrors") for g in doc["groups"]}
    rule = doc["decision"]["rule"]
    twice = st.mirror_rule(st.mirror_rule(rule, mirrors, {}), mirrors, {})
    assert twice == rule


# The short rules written by hand in plan v2 (19 Dec 2026): the automatic ones must match exactly.
HAND_SHORT = {
    "pv:M1": {"group": "mkt", "outcome": {"in": ["downtrend", "weakening"]}},
    "pv:B1": {"group": "ltt", "outcome": {"eq": "downtrend"}},
    "pv:B2": {"group": "trend", "outcome": {"eq": "bearish"}},
    "pv:B5": {"group": "rs", "outcome": {"eq": "weaker"}},
    "pv:C1": {"group": "pb", "outcome": {"eq": "pop_down"}},
    "pv:C2": {"group": "hl", "outcome": {"in": ["listing_low", "new_52w_low", "new_55d_low"]}},
    "pv:C3": {"sequence": {"first": {"group": "vol", "outcome": {"eq": "squeeze"}},
                           "then": {"group": "hl", "outcome": {"in": ["listing_low", "new_52w_low", "new_55d_low"]}},
                           "within": 10}},
    "pv:C4": {"group": "brk", "outcome": {"eq": "turned_down"}},
    "pv:D2": {"group": "vwap", "outcome": {"eq": "lost"}},
    "pv:D3": {"group": "fl", "outcome": {"eq": "shorts_faded"}},
}


@pytest.mark.parametrize("key", sorted(HAND_SHORT))
def test_automatic_short_matches_the_plan(key):
    short = st.settle_set(SETS[key], None, "short", "crypto")
    assert short["decision"]["rule"] == HAND_SHORT[key]


def test_filter_sets_read_the_same_both_ways():
    for key in ("pv:E1", "pv:E2", "pv:E3"):
        long_, short = (st.settle_set(SETS[key], None, d) for d in st.DIRECTIONS)
        assert long_ == short


def test_settle_is_pure_and_hashes_differ_by_setting():
    doc = SETS["pv:B2"]
    before = copy.deepcopy(doc)
    a = st.settle_set(doc, "4h", "long")
    b = st.settle_set(doc, "4h", "long")
    assert doc == before and sg.content_sha256(a) == sg.content_sha256(b)
    hashes = {sg.content_sha256(st.settle_set(doc, c, d)) for c in ("1D", "4h", "1h") for d in st.DIRECTIONS}
    assert len(hashes) == 6
    assert {m["ref"]["timeframe"] for m in a["groups"][0]["snapshot"]["members"]} == {"4h"}


def test_unsettled_documents_never_run():
    assert sg.validate_set(SETS["pv:B2"])
    assert sg.validate_group(GROUPS["starter:trend"][1])


def test_greyed_choices_give_their_reason():
    with pytest.raises(st.SettleError, match="1W"):
        st.settle_set(SETS["pv:B2"], "1W", "long")
    with pytest.raises(st.SettleError, match="1h"):
        st.settle_set(SETS["pv:C4"], "1h", "long")
    with pytest.raises(st.SettleError, match="benchmark"):
        st.settle_set(SETS["pv:M1"], None, "long", "forex")
    seq = copy.deepcopy(SETS["pv:C3"])
    seq["charts"] = {"default": "1D", "allowed": ["1D", "4h"]}
    with pytest.raises(st.SettleError, match="daily"):
        st.settle_set(seq, "4h", "long")


def test_a_label_with_no_opposite_needs_its_own_short_rule():
    doc = copy.deepcopy(SETS["pv:C2"])
    doc["decision"]["rule"] = {"group": "hl", "outcome": {"eq": "near_52w_high"}}
    with pytest.raises(st.SettleError, match="no opposite"):
        st.settle_set(doc, None, "short")


def test_benchmark_follows_the_market():
    for market, subject in (("equity", "SPY"), ("crypto", "bitcoin")):
        plain = st.settle_set(SETS["pv:M1"], None, "long", market)
        assert plain["groups"][0]["subject"]["id"] == subject


def test_wavetrend_reads_the_set_direction_with_the_same_charts():
    body = GROUPS["starter:wavetrend"][1]
    up, down = st.settle_group(body, None, "long"), st.settle_group(body, None, "short")
    assert up["members"] == down["members"]
    assert [r["id"] for r in up["outcomes"]["rules"]] == [r["id"] for r in down["outcomes"]["rules"]]
    assert "bullish" in str(up["outcomes"]) and "bearish" not in str(up["outcomes"])
    assert "bearish" in str(down["outcomes"]) and "bullish" not in str(down["outcomes"])
    import funnel_templates as ft
    assert down["outcomes"] == ft.wavetrend_group("short")["snapshot"]["outcomes"]
    with pytest.raises(st.SettleError):
        st.settle_group(body)


def test_funnels_use_only_provided_sets_on_their_offered_charts():
    for name, _style, market, stages, _note in pv.FUNNELS:
        for key, chart in stages:
            st.settle_set(SETS[key], chart, "long", market)


def test_radar_runs_both_directions_and_greys_what_isnt_offered():
    import prism
    from tests.test_prism import _live, ASSETS
    rows = prism.run_now(SETS["pv:B2"], ASSETS, live_context=_live(), chart="1D", direction="both")
    assert len(rows) == 3
    for r in rows:
        assert r["answer"] in ("long", "short", "no", "unknown", "both")
        assert r["long"]["answer"] != "yes" or r["short"]["answer"] != "yes", "exact mirrors never coincide"
    long_rows = prism.run_now(SETS["pv:B2"], ASSETS, live_context=_live(), direction="long")
    assert [r["answer"] for r in long_rows] == [r["long"]["answer"] for r in rows]
    refused = prism.run_now(SETS["pv:M1"], [("equity", "EURUSD=X", "Euro")], live_context=_live(), direction="long")
    assert refused[0]["answer"] == "not_offered" and "benchmark" in refused[0]["reason"]
    one = prism.run_now(SETS["pv:E3"], ASSETS, live_context=_live(), direction="both")
    assert all(r["answer"] in ("yes", "no", "unknown") for r in one)


def test_funnel_stage_settles_for_its_chart_direction_and_market():
    import funnel_runner
    import funnel_spec
    import what_followed
    f = {"direction": "short", "market": "crypto",
         "stages": [{"timeframe": "4h", "set_body": SETS["pv:B2"], "label": "Trend"}]}
    plain = funnel_runner.stage_doc(f, f["stages"][0])
    assert plain["decision"]["rule"] == {"group": "trend", "outcome": {"eq": "bearish"}}
    long_hash = what_followed.logic_hash(funnel_runner.stage_doc({**f, "direction": "long"}, f["stages"][0]))
    assert what_followed.logic_hash(plain) != long_hash, "a short funnel never reads a long one's answers"
    bad = {"direction": "long", "market": "crypto", "stages": [
        {"timeframe": "1W", "set_body": SETS["pv:B2"], "label": "S1"},
        {"timeframe": "1D", "set_body": SETS["pv:C2"], "label": "S2"},
        {"timeframe": "1D", "set_body": SETS["pv:E3"], "label": "S3"}]}
    blocks, _ = funnel_spec.validate(bad)
    assert any("1W" in b for b in blocks)


def test_episode_sets_hold_through_no_closes_in_a_funnel():
    import funnel as fn
    st_ = fn.CoinState.new(2)
    fn.record(st_, 0, fn.YES, "2024-01-01T00:00:00+00:00", holds=5)
    for d in range(2, 6):
        fn.record(st_, 0, fn.NO, f"2024-01-0{d}T00:00:00+00:00", holds=5)
    assert st_.stages[0].held
    fn.record(st_, 0, fn.NO, "2024-01-06T00:00:00+00:00", holds=5)
    assert not st_.stages[0].held
    assert SETS["pv:C1"]["holds"] == {"closes": 5}


def test_short_funnel_names_and_long_only_funnels():
    import funnel_templates as ft
    assert ft.provided_funnel("shares-52-week-high", "short")["name"] == "Shares 52-week low ▼"
    assert ft.long_only("shares-pullback") and not ft.long_only("crypto-pullback")


def test_funnel_stage_chart_list_offers_only_the_sets_charts():
    import funnel_editor as fe
    key, chart = pv.FUNNELS[0][3][0]
    f = {"direction": "long", "market": pv.FUNNELS[0][2],
         "stages": [{"timeframe": chart, "set_body": SETS[key], "label": "S1", "set_source": {}},
                    {"timeframe": chart, "set_body": SETS[key], "label": "S2", "set_source": {}}]}
    allowed = st.charts_of(SETS[key])[1]
    other = next(tf for tf in ("1W", "1D", "12h", "4h", "1h") if tf not in allowed)
    assert fe.apply_action(f, {"op": "tf", "stage": 0, "tf": other}, {}, {}, {}) and f["stages"][0]["timeframe"] == chart
    data = fe.board_data(f, {}, {}, {}, False, "0", "pro", "hide")
    assert data["stages"][0]["charts"] == allowed


def test_scheduled_scans_keep_chart_and_direction_and_latch_each_side():
    import prism_scans as ps
    assert ps.run_settings({"set_body": SETS["pv:B2"], "set_source": {}}) == (None, "both")
    assert ps.run_settings({"set_body": SETS["pv:E1"], "set_source": {}}) == (None, "long")
    assert ps.run_settings({"set_body": SETS["pv:B2"], "set_source": {"run": {"chart": "4h", "direction": "short"}}}) \
        == ("4h", "short")
    row = {"kind": "crypto", "id": "x", "asset": "X", "answer": "short",
           "long": {"answer": "no", "reason": "a"}, "short": {"answer": "yes", "reason": "b"}}
    sides = ps.answers_by_side([row], "both")
    assert sides["crypto:x"]["answer"] == "no" and sides["crypto:x|short"]["answer"] == "yes"
    assert sides["crypto:x|short"]["asset"] == "X ▼"


def test_sets_open_menu_by_job_and_about_this_set():
    import service.lattice as L
    L_plan, L_saved = L._plan, L._saved
    from tests.test_provided_open import _saved_like_the_database
    L._plan, L._saved = (lambda db, uid: (None, None, {})), (lambda db: _saved_like_the_database())
    try:
        got = L.set_sources(None, "u", "en")
    finally:
        L._plan, L._saved = L_plan, L_saved
    provided = [i for i in got["items"] if str(i["section"]).startswith("job:")]
    assert len(provided) == 19 and all(len(i["fit"]) == 4 and i["status"] for i in provided)
    assert [s[0] for s in got["sections"]][:3] == ["new", "job:market", "job:trend"]
    about = L.set_about("pv:C2")
    assert about["long"].startswith("New highs and lows is New high since listing")
    assert "New 55-day low" in about["short"] and about["short_name"] == "Fresh breakdown"
    assert L.set_about("pv:E1")["filter"] and L.set_about("pv:E1")["short"] is None


def _flip(raw):
    """The same market upside down: every price p becomes 1/p (positive), so highs become lows."""
    out = raw.copy()
    out["open"], out["close"] = 1 / raw["open"], 1 / raw["close"]
    out["high"], out["low"] = 1 / raw["low"], 1 / raw["high"]
    return out


def _labels(alias, raw, positions):
    import pandas as pd
    import group_readings as gr
    from tests.replay_helpers import full_indicators
    body = st.settle_group(GROUPS[alias][1])
    frame = full_indicators(raw)
    out = []
    for pos in positions:
        window = frame.iloc[:pos]
        ctx, _ = gr.stored_context(window, "crypto", window.index[-1] + pd.Timedelta(days=3))
        out.append((sg.evaluate_group(body, ctx).get("outcome") or {}).get("id"))
    return out


@pytest.mark.parametrize("alias,exact", [("starter:highs-lows", 0.97), ("starter:breakout", 0.97)])
def test_upside_down_prices_give_the_mirror_label(alias, exact):
    """Quant review (v2.1): flipping a price series turns each label into its mirror. Order-based labels (fresh
    breaks, structure breaks) match almost always; Trend's averages are not symmetric under 1/p, so less often."""
    from signal_library import certify as cf
    raw = cf.synthetic_crypto(days=420, seed=11).histories["1D"].raw
    positions = list(range(380, 420, 2))
    up, down = _labels(alias, raw, positions), _labels(alias, _flip(raw), positions)
    mirrors = GROUPS[alias][1]["mirrors"]
    pairs = [(a, b) for a, b in zip(up, down) if a not in (None, "unknown") and mirrors.get(a) is not None]
    assert pairs, alias
    same = sum(mirrors[a] == b for a, b in pairs) / len(pairs)
    assert same >= exact, (alias, same, [(a, b) for a, b in pairs if mirrors[a] != b][:5])


def test_upside_down_trend_never_reads_the_same_way():
    """Trend's score parts are not symmetric under 1/p (near ±30 a flipped day can read Neutral), but a flipped
    market must never read the same direction: Bullish never stays Bullish."""
    from signal_library import certify as cf
    raw = cf.synthetic_crypto(days=420, seed=11).histories["1D"].raw
    positions = list(range(380, 420, 2))
    up, down = _labels("starter:trend", raw, positions), _labels("starter:trend", _flip(raw), positions)
    assert not [(a, b) for a, b in zip(up, down) if a == b and a in ("bullish", "bearish")]


def test_divergence_reads_the_same_on_a_whole_history_and_on_the_live_window():
    """ta.divergence v2 (19 Dec 2026, quant review): the oscillator is worked out on the last W candles only, so a
    run with more history before it gives exactly the same swings."""
    import pandas as pd
    import signal_library as sl
    from signal_library import certify as cf
    from tests.replay_helpers import full_indicators
    raw = cf.synthetic_crypto(days=900, seed=7).histories["1D"].raw
    out = []
    for start in (0, 300):
        frame = full_indicators(raw.iloc[start:])
        data = {"frame": frame.assign(forming=False), "session": None, "source": "test"}
        ctx = sl.DataContext("crypto", "x", candle_loader=lambda k, a, tf, d=data: d, now=frame.index[-1] + pd.Timedelta(days=1))
        for osc in ("rsi", "wavetrend", "macd_histogram"):
            ref = sl.SignalRef.make(sl.REGISTRY.get("ta.divergence"), "1D", oscillator=osc)
            sl.engine.clear_cache()
            r = sl.evaluate([ref], ctx)[ref.instance_key]
            out.append((start, osc, r.status, json.dumps(r.value, sort_keys=True, default=str)))
    by = {}
    for start, osc, status, value in out:
        by.setdefault(osc, []).append((status, value))
    for osc, (a, b) in by.items():
        assert a[0] == "ok" and a == b, osc


def test_a_confirmed_divergence_is_still_there_one_candle_later():
    """Quant review (19 Dec 2026): a divergence confirmed at one close must not vanish at the next (it may only
    expire or be invalidated), or the 500-candle window would be dropping swings."""
    import pandas as pd
    import signal_library as sl
    from signal_library import certify as cf
    from tests.replay_helpers import full_indicators
    raw = cf.synthetic_crypto(days=900, seed=7).histories["1D"].raw
    seen = 0
    for end in range(700, 880, 6):
        got = []
        for e in (end, end + 1):
            frame = full_indicators(raw.iloc[:e])
            data = {"frame": frame.assign(forming=False), "session": None, "source": "test"}
            ctx = sl.DataContext("crypto", "x", candle_loader=lambda k, a, tf, d=data: d,
                                 now=frame.index[-1] + pd.Timedelta(hours=12))
            ref = sl.SignalRef.make(sl.REGISTRY.get("ta.divergence"), "1D")
            sl.engine.clear_cache()
            got.append(sl.evaluate([ref], ctx)[ref.instance_key].value["events"])
        key = lambda ev: (ev["type"], tuple(p["time"] for p in ev["price_pivots"]))
        later = {key(ev) for ev in got[1]}
        for ev in got[0]:
            if ev["status"] == "confirmed":
                seen += 1
                assert key(ev) in later, (end, ev["type"])
    assert seen > 0


def test_badges_count_each_side_and_never_count_tight_range_as_unknown():
    import prism_board as pb
    rows = [{"answer": a} for a in ("short", "short", "short", "short", "no", "tight_range", "long", "not_offered")]
    c = pb.count_answers(rows)
    assert (c["yes"], c["no"], c["unknown"], c["down"], c["up"], c["tight_range"]) == (5, 1, 0, 4, 1, 1)


def test_rearm_and_latches_run_per_side_and_per_chart():
    import prism_scans as ps
    assert ps.latch_key("crypto", "x") == "crypto:x"
    assert ps.latch_key("crypto", "x", "4h", short=True) == "crypto:x|4h|short"
    assert ps.asset_of_latch("crypto:x|4h|short") == ("crypto", "x")
    row = {"kind": "crypto", "id": "x", "asset": "X", "answer": "short", "reason": "",
           "long": {"answer": "no", "reason": ""}, "short": {"answer": "yes", "reason": ""}}
    assert set(ps.answers_by_side([row], "both", "4h")) == {"crypto:x|4h", "crypto:x|4h|short"}


def test_both_sides_not_offered_is_never_a_silent_no():
    import prism
    off = {"asset": "A", "answer": "not_offered", "reason": "No benchmark", "how_sure": "", "kind": "forex", "id": "a"}
    assert prism.combine(SETS["pv:M1"], off, dict(off))["answer"] == "not_offered"


def test_a_new_set_made_from_provided_groups_settles():
    import copy
    from signal_groups import validate as v
    body = pv.groups()["starter:trend"][1]
    doc = {"schema": "angstrom.set/1", "lineage_version": 3, "score": None, "market_context": [], "name": "Mine",
           "groups": [{"key": "g", "source": {"alias": "starter:trend"}, "snapshot": copy.deepcopy(body)}],
           "standalone": [], "decision": {"version": 1, "rule": {"group": "g", "outcome": {"eq": "bullish"}}}}
    assert st.has_settings(doc, "set") and v.validate_stored_set(doc) == []


def test_a_fixed_daily_member_in_a_4h_set_reads_only_its_last_closed_daily_candle():
    """The look-ahead guard the spec asks for (code review, 19 Dec 2026): a member that keeps its own chart inside a
    faster Set reads its own last closed candle, never the daily candle still forming at the 4h close."""
    import pandas as pd
    import signal_groups as sg
    from signal_library import DataContext, engine
    from signal_library import certify as cf
    from tests.replay_helpers import full_indicators

    daily = full_indicators(cf.synthetic_crypto(days=420, seed=3).histories["1D"].raw)
    four = full_indicators(cf.synthetic_crypto(days=120, seed=4).histories["1D"].raw)
    doc = {"schema": "angstrom.set/1", "lineage_version": 3, "score": None, "market_context": [], "name": "Mix",
           "groups": [], "charts": {"default": "4h", "allowed": ["4h"]}, "direction": {"mode": "mirror"},
           "standalone": [{"key": "d", "label": "daily", "role": "condition",
                           "ref": {"id": "ma.position", "version": 1, "timeframe": "1D", "params": {}}},
                          {"key": "h", "label": "4h", "role": "condition", "chart": "set",
                           "ref": {"id": "ma.position", "version": 1, "timeframe": "1D", "params": {}}}],
           "decision": {"version": 1, "rule": {"member": "d", "field": "standard_score", "gte": 0.0}}}
    plain = st.settle_set(doc, "4h", "long", "crypto")
    assert [i["ref"]["timeframe"] for i in plain["standalone"]] == ["1D", "4h"]

    def ctx(daily_frame):
        def load(_k, _a, tf):
            frame = daily_frame if tf == "1D" else four
            return {"frame": frame, "session": None, "source": "test"}
        return DataContext("crypto", "fakecoin", candle_loader=load, now=daily.index[-1] + pd.Timedelta(hours=8))

    closed = daily.assign(forming=False)
    forming = daily.copy()
    forming.iloc[-1, forming.columns.get_loc("close")] *= 3          # an extreme price in the candle still forming
    forming = forming.assign(forming=False)
    forming.iloc[-1, forming.columns.get_loc("forming")] = True
    engine.clear_cache()
    a = sg.evaluate_set(plain, ctx(closed.iloc[:-1]))
    engine.clear_cache()
    b = sg.evaluate_set(plain, ctx(forming))
    pick = lambda r: [(x["key"], x["signal"].get("value"), x["signal"].get("evidence")) for x in r["standalone"]]  # noqa: E731
    assert a["status"] == b["status"] == "ok" and pick(a)[0] == pick(b)[0]


def test_a_funnel_shows_its_weakest_stage_status():
    import funnel_editor as fe
    assert pv.status_of("pv:B2", "4h", "long", "equity") == "Forward only"
    assert pv.status_of("pv:B1", "1D", "short", "forex") == "Not enough data"
    assert pv.status_of("pv:C4", "1D", "short", "crypto") == "Untested"
    f = fe.template("crypto", "long", "crypto-day")
    # since the 24 Dec 2026 tests, "Tested, no edge found" ranks weakest: stage 1 (Trend up, 1D) carries it
    assert "Tested, no edge found" in fe.status_words(f) and "1:" in fe.status_words(f)
    f["stages"][0]["set_body"] = {**f["stages"][0]["set_body"], "name": "Mine"}
    assert "your own Set" in fe.status_words(f)


def test_upside_down_pullback_never_reads_the_same_way():
    """Code review (19 Dec 2026): RSI(2) and the 200-day aren't exactly symmetric under 1/p, so a flipped dip can read
    None near a threshold; but a dip in an uptrend never stays a dip, and most become bounces in a downtrend."""
    from signal_library import certify as cf
    raw = cf.synthetic_crypto(days=900, seed=11).histories["1D"].raw
    positions = list(range(300, 900, 3))
    up = _labels("starter:pullback-rsi2", raw, positions)
    down = _labels("starter:pullback-rsi2", _flip(raw), positions)
    d = [(a, b) for a, b in zip(up, down) if a in ("dip_up", "pop_down")]
    assert len(d) >= 30 and not [p for p in d if p[0] == p[1]]
    assert sum(1 for a, b in d if {a, b} == {"dip_up", "pop_down"}) / len(d) >= 0.7


def test_crypto_breakout_buys_without_the_10_month_check_and_shorts_with_it():
    """Angus, 28 Dec 2026: the market's 10-month average made buying late; shorts keep it."""
    import copy

    import funnel_editor as fe
    import funnel_templates as ft
    import prism
    keys = lambda f: [s["set_source"]["provided"] for s in f["stages"]]
    long, short = ft.provided_funnel("crypto-breakout", "long"), ft.provided_funnel("crypto-breakout", "short")
    assert keys(long) == ["pv:C2", "pv:E3"] and keys(short) == ["pv:M1", "pv:C2", "pv:E3"]
    assert ft.kind_of(long["stages"]) == ft.kind_of(short["stages"]) == "crypto-breakout"
    assert keys(ft.provided_funnel("crypto-pullback", "long"))[0] == "pv:M1", "only Crypto breakout changed"
    lib = prism.demo_sets()
    f = fe.template("crypto", "long", "crypto-breakout")
    assert fe.provenance(f, lib) == "Your copy of a provided funnel"
    assert fe.change_direction(f, "short", lib) is None and keys(f) == keys(short) and f["direction"] == "short"
    assert fe.change_direction(f, "long", lib) is None and keys(f) == keys(long)
    old = {**copy.deepcopy(fe.template("crypto", "long", "crypto-breakout")), "stages": copy.deepcopy(fe.template("crypto", "short", "crypto-breakout")["stages"])}
    assert fe.provenance(old, lib) == "Your copy of an earlier version of a provided funnel", "a copy made before offers the update"
    cut = fe.template("crypto", "short", "crypto-breakout")
    cut["stages"] = cut["stages"][1:]
    assert fe.provenance(cut, lib) == "Customised", "a short copy with the 10-month stage taken out is the member's own choice"
    added = fe.template("crypto", "long", "crypto-breakout")
    added["stages"].insert(0, copy.deepcopy(fe.template("crypto", "long", "crypto-pullback")["stages"][1]))
    fe.change_direction(added, "short", lib)
    assert fe.provenance(added, lib) == "Customised"
    named = fe.template("crypto", "long", "crypto-breakout")
    named["stages"][1]["label"] = "My entry"
    fe.change_direction(named, "short", lib)
    assert [s["label"] for s in named["stages"]][2] == "My entry", "a stage the member named keeps its name"
    assert "the Sets are the same" not in fe.ABOUT["crypto-breakout"] and "Short adds a first stage" in fe.ABOUT["crypto-breakout"]
    import signal_map
    row = next(x for x in signal_map.data()["funnels"] if x["name"] == "Crypto breakout")
    assert row["shortonly"] == ["t:M1"] and "weakest stage: 1)" not in row["status"], row["status"]
