from alerts import BEARISH, BULLISH, canonical_alert, latch_symbol, plan_alert_actions, stored_types


def row(score, key="Crypto|btc", symbol="BTC"):
    return {"key": key, "symbol": symbol, "score": score}


def kinds(actions):
    return [(a[0], a[3] if a[0] == "open" else a[2]) for a in actions]


def test_opens_bullish_when_score_reaches_threshold():
    actions = plan_alert_actions([row(72)], set(), 70, 30)
    assert kinds(actions) == [("open", BULLISH)]
    assert "72.0" in actions[0][4]
    assert "positive reading" in actions[0][4] and "bullish" not in actions[0][4].lower()


def test_opens_bearish_at_or_below_threshold():
    actions = plan_alert_actions([row(30)], set(), 70, 30)
    assert kinds(actions) == [("open", BEARISH)]


def test_no_alert_between_thresholds():
    assert plan_alert_actions([row(50)], set(), 70, 30) == []


def test_latched_alert_does_not_open_again():
    latched = {(latch_symbol("Crypto|btc"), BULLISH)}
    assert plan_alert_actions([row(80)], latched, 70, 30) == []


def test_small_bounce_does_not_release_latch():
    latched = {(latch_symbol("Crypto|btc"), BULLISH)}
    # 61 is below 70 but not 10 points back through the line (60)
    assert plan_alert_actions([row(66)], latched, 70, 30) == []
    assert plan_alert_actions([row(61)], latched, 70, 30) == []


def test_releases_latch_ten_points_back():
    latched = {(latch_symbol("Crypto|btc"), BULLISH)}
    actions = plan_alert_actions([row(60)], latched, 70, 30)
    assert actions == [("resolve", latch_symbol("Crypto|btc"), BULLISH)]


def test_bearish_latch_releases_ten_points_above_line():
    latched = {(latch_symbol("Crypto|btc"), BEARISH)}
    assert plan_alert_actions([row(35)], latched, 70, 30) == []
    assert plan_alert_actions([row(39)], latched, 70, 30) == []
    actions = plan_alert_actions([row(40)], latched, 70, 30)
    assert actions == [("resolve", latch_symbol("Crypto|btc"), BEARISH)]


def test_close_thresholds_clamp_rearm_point():
    # thresholds only 4 apart: the re-arm line (46) is clamped up to the bearish line (52)
    latched = {(latch_symbol("Crypto|btc"), BULLISH)}
    assert plan_alert_actions([row(53)], latched, 56, 52) == []
    actions = plan_alert_actions([row(52)], latched, 56, 52)
    assert ("resolve", latch_symbol("Crypto|btc"), BULLISH) in actions


def test_missing_or_bad_scores_are_skipped():
    rows = [row(None), row("n/a"), row(float("nan")), row(75, key="")]
    assert plan_alert_actions(rows, set(), 70, 30) == []


def test_latch_identity_ignores_case_and_spacing():
    assert latch_symbol("  Crypto|BTC ") == latch_symbol("crypto|btc")
    latched = {(latch_symbol("crypto|btc"), BULLISH)}
    assert plan_alert_actions([row(90, key="Crypto|BTC")], latched, 70, 30) == []


def test_two_assets_are_independent():
    rows = [row(80, key="Crypto|btc"), row(20, key="Crypto|eth", symbol="ETH")]
    result = kinds(plan_alert_actions(rows, set(), 70, 30))
    assert result == [("open", BULLISH), ("open", BEARISH)]


def test_alert_type_helpers():
    assert canonical_alert("BULLISH_THRESHOLD_HELD") == BULLISH
    assert canonical_alert(BEARISH) == BEARISH
    assert stored_types(BULLISH) == [BULLISH, "BULLISH_THRESHOLD_HELD"]


def test_market_rows_follow_the_markets_switched_on():
    from alerts import market_rows
    rows = market_rows({"crypto": 66.0, "stock": None}, ["crypto", "stock"])
    assert [r["key"] for r in rows] == ["market:crypto"]
    assert market_rows({"crypto": 66.0, "stock": 20.0}, ["stock"])[0]["key"] == "market:stock"
    assert market_rows({"crypto": 66.0}, []) == []


def test_market_alerts_use_their_own_lines_and_wording():
    from alerts import market_message, market_rows
    rows = market_rows({"crypto": 66.0, "stock": 50.0}, ["crypto", "stock"])
    actions = plan_alert_actions(rows, set(), 65, 35, describe=market_message)
    assert kinds(actions) == [("open", BULLISH)]
    assert actions[0][1] == "market:crypto"
    assert "Market sentiment turned positive: +32" in actions[0][4]
    # The same 10-point reset applies: 56 does not release a 65 alert, 55 does.
    latched = {("market:crypto", BULLISH)}
    assert plan_alert_actions(market_rows({"crypto": 56.0}, ["crypto"]), latched, 65, 35, describe=market_message) == []
    released = plan_alert_actions(market_rows({"crypto": 55.0}, ["crypto"]), latched, 65, 35, describe=market_message)
    assert released == [("resolve", "market:crypto", BULLISH)]


class _Recorder:
    def __init__(self, existing=()):
        self.existing, self.inserted = list(existing), []

    def table(self, name):
        db = self

        class Query:
            def __init__(self):
                self.mode = "select"
            def select(self, *a, **k):
                return self
            def insert(self, row):
                db.inserted.append(row)
                self.mode = "insert"
                return self
            def update(self, *a, **k):
                self.mode = "update"
                return self
            def __getattr__(self, name):
                return lambda *a, **k: self
            def execute(self):
                data = db.existing if self.mode == "select" else []
                return type("R", (), {"data": data})()
        return Query()


def test_evaluate_runs_market_alerts_even_with_asset_alerts_off():
    from alerts import evaluate_alerts, market_rows
    db = _Recorder()
    config = {"enabled": False, "market_alerts_enabled": True, "market_high_alert": 55, "market_low_alert": 45}
    event = {"stock": {"at": "2026-12-02T00:00:00+00:00", "was": 0, "held": -1, "value": -24.0}}
    opened = evaluate_alerts(db, "u", [row(90)], config, markets=market_rows({"stock": 30.0}, ["stock"], event))
    assert [o["asset_symbol"] for o in opened] == ["market:stock"]
    assert opened[0]["message"].startswith("Stock market sentiment turns bearish (leaves neutral): -24 (Bearish), was neutral.")
    # no change of held colour: nothing, however low the score
    assert evaluate_alerts(_Recorder(), "u", [row(90)], config, markets=market_rows({"stock": 10.0}, ["stock"])) == []


def test_market_sentiment_alerts_by_borders():
    from alerts import market_zone_event, market_actions, market_rows, reading_crossings
    # market sentiment's own colour steps (shown +40 / +6 / -6 / -40), on stored 0..100:
    # 51 (+2 neutral), 55 (+10 bullish, seen once), 56 (+12 bullish again: held), 52 (+4), 54 (+8)
    obs = [("t1", 51), ("t2", 55), ("t3", 56), ("t4", 52), ("t5", 54)]
    assert market_zone_event(obs) == {"at": "t3", "was": 0, "held": 1, "value": 12.0}
    assert market_zone_event([("t1", 51), ("t2", 55)]) is None              # one update past the border: not yet
    assert market_zone_event([("t1", 40), ("t2", 80), ("t3", 81)])["was"] == -1   # a jump is one change (a flip)
    assert market_zone_event([("t1", 60), ("t2", 72), ("t3", 71)])["held"] == 2   # +44 / +42: strongly bullish
    rows = market_rows({"crypto": 56}, ["crypto"], {"crypto": {"at": "t3", "was": 0, "held": 1, "value": 12.0}})
    assert market_actions(rows, ["up_p20"])[0][3] == "BULLISH_THRESHOLD"
    assert market_actions(rows, ["up_p50", "dn_m20"]) == []                 # not a border this account ticked
    # the old single line carries over to the nearest borders; no line at all: the defaults
    assert reading_crossings({"market_high_alert": 55}, "market") == ["up_p20", "dn_m20"]     # ±10: nearer +6
    assert reading_crossings({"market_high_alert": 65}, "market") == ["up_p50", "dn_m50"]     # ±30: nearer +40
    assert reading_crossings({}, "market") == ["up_p50", "dn_m50", "flip_up", "flip_dn"]
    assert reading_crossings({"market_crossings": ["flip_up"]}, "market") == ["flip_up"]


def test_evaluate_skips_markets_when_switched_off():
    from alerts import evaluate_alerts, market_rows
    db = _Recorder()
    config = {"enabled": True, "market_alerts_enabled": False}
    opened = evaluate_alerts(db, "u", [row(50)], config, markets=market_rows({"stock": 30.0}, ["stock"]))
    assert opened == []


def test_asset_facts_line():
    from alerts import asset_facts, facts_by_symbol, price_text
    row = {"key": "TSLA", "price": 403.3, "sentiment": 61.4, "market": "stock", "market_score": 44.0}
    assert asset_facts(row) == "Price 403.30 · Sentiment +23 · Stock market sentiment -12"
    assert asset_facts({"price": 0.88264, "market": "crypto", "market_score": None}) == "Price 0.8826"
    assert asset_facts({}) == ""
    assert price_text(67250.4) == "67,250" and price_text(None) == ""
    assert facts_by_symbol([row, {"key": "x"}]) == {"tsla": asset_facts(row)}


def test_instant_email_gets_facts(monkeypatch):
    import pytest
    pytest.importorskip("supabase")
    pytest.importorskip("pandas_ta")
    import run_alerts
    sent = {}

    class Response:
        status_code = 200
        text = ""

    def fake_post(url, json=None, headers=None, timeout=None):
        sent.update(json)
        return Response()

    monkeypatch.setenv("RESEND_API_KEY", "test")
    monkeypatch.setattr(run_alerts.requests, "post", fake_post)
    assert run_alerts.send_alert_email("a@b.c", "Tesla (TSLA)", "Score rose to 72", facts="Price 403.30")
    assert "Now: Price 403.30" in sent["html"] and "Now: Price 403.30" in sent["text"]


def test_last_price_reads_close():
    import pytest
    pytest.importorskip("supabase")
    pytest.importorskip("pandas_ta")
    import pandas as pd
    from run_alerts import last_price
    assert last_price(pd.DataFrame({"close": [1.0, 2.5, float("nan")]})) == 2.5
    assert last_price(pd.DataFrame()) is None
