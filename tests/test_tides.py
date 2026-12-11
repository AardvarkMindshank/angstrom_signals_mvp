"""Tides preview: the engine's fixed rules (tides.py) and the macro calendar (macro_calendar.py)."""

import json
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

import macro_calendar as mc
import tides as td


def _walk(seed, start=100.0, n=1600, vol=0.01, drift=0.0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(end=pd.Timestamp.now().normalize(), periods=n)
    return pd.Series(start * np.exp(np.cumsum(rng.normal(drift, vol, n))), index=days)


def _raw():
    yahoo, fred = td.symbols_needed()
    raw = {s: _walk(i, vol=0.02 if "USD" in s else 0.01) for i, s in enumerate(sorted(yahoo))}
    raw["^TNX"] = _walk(50, start=4.0, vol=0.01)
    raw["^VIX"] = _walk(51, start=18.0, vol=0.03)
    for i, sid in enumerate(sorted(fred)):
        raw[f"fred:{sid}"] = _walk(60 + i, start=3.0, vol=0.01)
    months = pd.date_range(end=pd.Timestamp.now().normalize(), periods=80, freq="MS")
    raw["fred:CPIAUCSL"] = pd.Series(np.linspace(250, 320, 80), index=months)
    return raw


def test_snapshot_is_complete_and_json_ready():
    snap = td.snapshot(_raw(), btc_dominance=57.3, fear_greed=32)
    json.dumps(snap)
    assert set(snap["currents"]) == set(td.CURRENT_KEYS) and len(td.CURRENT_KEYS) == 13
    ok = [c for c in snap["currents"].values() if c["status"] == "ok"]
    assert len(ok) == 13, [c["key"] for c in snap["currents"].values() if c["status"] != "ok"]
    for c in ok:
        assert 0 <= c["score"] <= 100 and c["band"] and c["direction"] in ("rising", "falling", "flat")
        assert -1 <= c["contribution"] <= 1 and len(c["wave"]) > 100
    t = snap["tide"]
    assert t["status"] == "ok" and t["label"] in ("in", "slack", "out") and -1 <= t["score"] <= 1
    assert snap["sea"]["state"] in ("calm", "moderate", "rough", "storm")
    assert set(snap["winds"]) == {"crypto", "equity"}
    assert any("tide" in line.lower() for line in td.summary(snap))


def test_non_voting_currents_do_not_move_the_tide():
    raw = _raw()
    base = td.snapshot(raw)["tide"]["score"]
    raw["GC=F"] = raw["GC=F"] * np.linspace(1, 3, len(raw["GC=F"]))      # gold soars
    raw["CL=F"] = raw["CL=F"] * np.linspace(1, 0.3, len(raw["CL=F"]))    # oil collapses
    raw["HG=F"] = raw["HG=F"] * np.linspace(1, 3, len(raw["HG=F"]))      # keep copper/gold unchanged
    assert abs(td.snapshot(raw)["tide"]["score"] - base) < 1e-9


def test_signs_and_bands():
    up = pd.Series(np.linspace(1, 2, 1600), index=pd.bdate_range(end="2026-11-12", periods=1600))
    r = td.read_current("dollar", up)
    assert r["direction"] == "rising" and r["contribution"] < 0 and r["band"] == "very high"   # strong dollar: defensive
    r = td.read_current("credit", up)
    assert r["contribution"] > 0                                                                # credit calm: supportive
    assert td.band(10) == "very low" and td.band(50) == "normal" and td.band(99.9) == "very high"


def test_tide_label_needs_five_closes():
    labels = pd.Series(["in"] * 10 + ["out"] * 4 + ["in"] * 3 + ["out"] * 5)
    shown = td.persist(labels).tolist()
    assert shown[13] == "in" and shown[16] == "in"          # 4 closes of "out" are not enough
    assert shown[-1] == "out" and shown[-2] == "in"         # the fifth close flips it
    assert td.label_for(0.25) == "in" and td.label_for(-0.25) == "out" and td.label_for(0.1) == "slack"


def test_missing_sources_degrade_honestly():
    raw = _raw()
    del raw["fred:DGS2"], raw["^VIX"]
    snap = td.snapshot(raw)
    assert snap["currents"]["short_rates"]["status"] == "missing" and snap["currents"]["fear"]["status"] == "missing"
    assert snap["tide"]["status"] == "ok"                   # the other families still vote
    sea = snap["sea"]                     # no VIX: no shares reading, and crypto's never stands in for it
    assert sea["status"] == "missing" and sea["shares"] is None and "state" not in sea
    assert td.sea_for(sea, "crypto")["measure"] == "realised" and td.sea_for(sea, "equity") is None


def test_sea_state_fixed_levels_and_their_examples():
    """Brief v3, section 3: each band from its lower edge up to, but not including, the next."""
    s = td.shares_sea
    assert [s(v)["state"] for v in (14.9, 15, 19.99, 20, 29.9, 30)] == \
        ["calm", "moderate", "moderate", "rough", "rough", "storm"]
    assert s(26.5, 25.0)["state"] == "storm" and s(26.5, 25.0)["stepped"]   # VIX above VIX3M and at least 20 (made up)
    assert s(26.52, 26.64)["state"] == "rough"                             # 13 Mar 2023 real closes: no step
    assert s(19.0, 18.0)["state"] == "moderate"                            # under 20: no step
    assert s(48, 40)["state"] == "storm" and not s(48, 40)["stepped"]       # already storm
    for v in (37, 40, 48, 82):                                             # Feb 2018, Aug 2015, Aug 2011, Mar 2020
        assert s(v)["state"] == "storm"
    c = td.crypto_sea
    assert [c(d, None)["state"] for d in (60.9, 61, 75.9, 76, 96.9, 97)] == \
        ["calm", "moderate", "moderate", "rough", "rough", "storm"]
    assert [c(None, r)["state"] for r in (39.9, 40, 60, 90)] == ["calm", "moderate", "rough", "storm"]
    assert c(81, 120)["measure"] == "dvol" and c(81, 120)["state"] == "rough"   # DVOL wins when present
    assert c(None, None) is None and s(None) is None


def test_sea_for_each_market():
    raw = _raw()
    raw["^VIX"] = pd.Series([31.0] * 40, index=pd.bdate_range(end=pd.Timestamp.now().normalize(), periods=40))
    sea = td.snapshot(raw)["sea"]
    assert sea["state"] == "storm" and sea["of"] == "shares"
    assert td.sea_for(sea, "equity")["state"] == "storm" and td.sea_for(sea, "commodity")["state"] == "storm"
    assert td.sea_for(sea, "crypto")["measure"] in ("dvol", "realised")
    assert td.sea_for({"status": "missing"}, "crypto") is None and td.sea_for(None, "equity") is None


def test_calendar_and_storm_warning():
    ev = mc.events()
    assert ev == sorted(ev, key=lambda e: e["at"]) and {e["kind"] for e in ev} == set(mc.KINDS)
    cpi = next(e for e in ev if e["kind"] == "cpi" and e["reference"] == "November 2026")
    assert cpi["at"] == datetime(2026, 12, 10, 13, 30, tzinfo=timezone.utc)      # 08:30 New York in winter
    fed = next(e for e in ev if e["kind"] == "fomc" and e["at"].year == 2026)
    assert fed["at"].hour == 19 and fed["tier"] == 2                            # 14:00 New York
    jobs = next(e for e in ev if e["kind"] == "jobs" and e["reference"] == "November 2026")
    assert mc.storm_warning(jobs["at"] - timedelta(hours=23))["kind"] == "jobs"
    assert mc.storm_warning(jobs["at"] + timedelta(hours=23)) is None              # never after the event (11 Dec 2026)
    assert mc.storm_warning(cpi["at"] - timedelta(hours=20))["kind"] == "fomc"   # the Fed (9 Dec) is nearer
    assert mc.storm_warning(datetime(2026, 11, 20, tzinfo=timezone.utc)) is None
    ppi = next(e for e in ev if e["kind"] == "ppi" and e["reference"] == "October 2026")
    assert mc.storm_warning(ppi["at"] - timedelta(hours=2)) is None               # PPI raises no warning (11 Dec 2026)
    soon = mc.upcoming(datetime(2026, 11, 12, tzinfo=timezone.utc))
    assert [e["kind"] for e in soon][:1] == ["ppi"] and mc.pennants(2) == "🪨🪨"
    assert mc.when_words(cpi["at"], cpi["at"] - timedelta(hours=5)) == "in 5 hours"


def test_the_tide_never_reads_a_date_after_today():
    raw = _raw()
    future = pd.Timestamp.now().normalize() + pd.Timedelta(days=40)
    raw["fred:CPIAUCSL"] = pd.concat([raw["fred:CPIAUCSL"], pd.Series([330.0], index=[future])])
    snap = td.snapshot(raw)
    assert snap["tide"]["history"][-1][0] <= pd.Timestamp.now().date().isoformat()
    fam = snap["tide"]["families"]
    weights = {f: td.FAMILIES[f][1] for f in fam}
    expect = sum(fam[f] * weights[f] for f in fam) / sum(weights.values())
    assert abs(snap["tide"]["score"] - expect) < 0.02          # today's score is all four families, not one


def test_waves_timeline_has_month_ticks_fed_markers_and_ranges():
    import base64
    import re

    import tides_view as tv

    snap = json.loads(json.dumps(td.snapshot(_raw())))
    assert snap["version"] == td.VERSION and isinstance(snap["currents"]["dollar"]["wave"][0], list)
    sizes = {}
    for key in tv.RANGES:
        out = tv.waves(snap, key)
        svg = base64.b64decode(re.search(r"base64,([^']+)'", out).group(1)).decode()
        sizes[key] = svg.count(">Fed<")
        assert svg.count(">CPI<") >= 2 and svg.count(">Jobs<") >= 2
        assert re.search(r">(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)( \d\d)?<", svg)
    assert sizes["2Y"] >= sizes["1Y"] >= sizes["3M"] and sizes["1Y"] >= 6        # about 8 Fed meetings a year
    old = json.loads(json.dumps(snap))
    for c in old["currents"].values():                                              # an older snapshot's plain list
        if c.get("wave"):
            c["wave"] = [v for _d, v in c["wave"]][-260:]
    assert "<path" in base64.b64decode(re.search(r"base64,([^']+)'", tv.waves(old, "1Y")).group(1)).decode()
    assert "tides" in tv.top_part(snap) and "Navigator" in tv.top_part(snap) and "Credit" in tv.bottom_part(snap)


def test_flat_is_always_neutral():
    import tides_view as tv

    assert tv.pull_of({"direction": "flat", "contribution": -0.4})[0] == "neutral"
    assert tv.pull_of({"direction": "rising", "contribution": -0.6})[0] == "risk-defensive"
    assert tv.pull_of({"direction": "falling", "contribution": 0.6})[0] == "risk-supportive"


def test_last_close_is_the_latest_weekday_after_the_us_close():
    from datetime import datetime, timezone
    import tides

    utc = lambda *a: datetime(*a, tzinfo=timezone.utc)                  # noqa: E731
    assert tides.last_close(utc(2026, 11, 24, 21, 36)) == utc(2026, 11, 24, 21, 30)   # the video run, Tuesday
    assert tides.last_close(utc(2026, 11, 24, 18, 0)) == utc(2026, 11, 23, 21, 30)    # before Tuesday's close
    assert tides.last_close(utc(2026, 11, 29, 21, 40)) == utc(2026, 11, 27, 21, 30)   # Sunday: Friday's close


def test_refresh_since_close_rebuilds_a_snapshot_from_before_the_close(monkeypatch):
    from datetime import datetime, timezone
    import tides

    class Q:
        def __init__(self, rows): self.rows, self.inserted = rows, []
        def table(self, _): return self
        def select(self, *_): return self
        def order(self, *_, **__): return self
        def limit(self, _): return self
        def insert(self, body): self.inserted.append(body); return self
        def execute(self): return type("R", (), {"data": self.rows})()

    snap = {"tide": {"status": "ok", "label": "out", "score": -0.5}, "sea": {}, "computed_at": "x", "version": tides.VERSION}
    monkeypatch.setattr(tides, "build", lambda *a, **k: snap)
    now = datetime(2026, 11, 24, 21, 36, tzinfo=timezone.utc)
    before = Q([{"computed_at": "2026-11-24T20:10:00+00:00", "version": tides.VERSION}])
    assert tides.refresh_since_close(before, now, log=lambda *_: None) and before.inserted
    after = Q([{"computed_at": "2026-11-24T21:33:00+00:00", "version": tides.VERSION}])
    assert not tides.refresh_since_close(after, now, log=lambda *_: None) and not after.inserted


def test_phone_waves_leave_the_names_to_the_page():
    import base64
    import re

    import tides_view as tv

    snap = json.loads(json.dumps(td.snapshot(_raw())))
    lanes = tv.wave_lanes(snap)
    for key in tv.RANGES:
        svg = base64.b64decode(re.search(r"base64,([^']+)'", tv.waves(snap, key, phone=True)).group(1)).decode()
        assert f"viewBox='0 0 {tv.PHONE_WIDTH[key]} {lanes['height']}'" in svg
        assert "The Tide</text>" not in svg and "Credit" not in svg and svg.count("<path") == len(lanes["rows"])
    assert lanes["rows"][0]["name"] == "The Tide" and lanes["rows"][0]["bold"]
    assert [r["y"] for r in lanes["rows"]] == sorted(r["y"] for r in lanes["rows"])


def test_next_event_in_the_note_is_never_one_that_has_passed():
    snap = td.snapshot(_raw(), btc_dominance=57.3, fear_greed=32)
    now = datetime(2026, 12, 11, 16, 0, tzinfo=timezone.utc)
    past = {"name": "Deadline", "reference": "Deadline", "at": now - timedelta(hours=11), "tier": "flag"}
    soon = {"name": "Producer prices", "reference": "November 2026", "at": now + timedelta(days=4), "tier": 1}
    lines = td.summary(snap, [past, soon], now)
    nxt = [ln for ln in lines if ln.startswith("Next scheduled event")]
    assert nxt and "Producer prices" in nxt[0] and "ago" not in nxt[0]
    assert not [ln for ln in td.summary(snap, [past], now) if ln.startswith("Next scheduled event")]


def test_tide_rules_frozen_levels():
    """Brief v3, section 2: credit capped by the Baa spread, fear capped by the VIX level, falling yields only help
    while credit holds and SPY isn't falling. Levels frozen before any must-pass run."""
    assert td.baa_cap(2.56) is None and td.baa_cap(2.57) == -0.5 and td.baa_cap(3.04) == -1.0
    assert td.baa_cap(3.39) == -1.0 and td.baa_cap(2.42) is None          # Aug 2011 peak; the 2022 peak
    assert td.fear_cap(24.9) is None and td.fear_cap(25) == 0.0 and td.fear_cap(30) == -0.5 and td.fear_cap(80) == -0.5
    assert abs(td.fear_cap(26.5) + 0.15) < 1e-9                             # Mar 2023 peak: -0.15
    days = pd.bdate_range("2024-01-01", periods=60)
    up = pd.Series(0.6, index=days)
    inp = {"baa": pd.Series(2.8, index=days), "vix": pd.Series(27.5, index=days),
           "spy": pd.Series(100.0, index=days), "hyg_iei": pd.Series(1.0, index=days)}
    out, why = td.apply_rules({"credit": up, "fear": up, "long_rates": up, "short_rates": -up}, inp)
    assert (out["credit"] == -0.5).all() and (why["credit"] == "baa_cap").all()
    assert (out["fear"] == -0.25).all()
    assert (out["long_rates"] == 0.6).all()                                 # calm credit, flat SPY: yields may help
    assert (out["short_rates"] == -0.6).all()                               # rising yields are never softened
    spy = pd.Series(np.r_[np.full(30, 100.0), np.full(30, 97.0)], index=days)   # a 3% fall
    out, why = td.apply_rules({"long_rates": up}, dict(inp, spy=spy))
    assert out["long_rates"].iloc[45] == 0 and why["long_rates"].iloc[45] == "growth_scare"
    assert out["long_rates"].iloc[-1] == 0.6                                # 21 days on, SPY is flat again
    hyg = pd.Series(np.r_[np.full(30, 1.0), np.full(30, 0.985)], index=days)    # HYG/IEI down 1.5%
    out, _ = td.apply_rules({"long_rates": up}, dict(inp, hyg_iei=hyg))
    assert out["long_rates"].iloc[35] == 0 and out["long_rates"].iloc[5] == 0.6


def test_cyclicals_basket_equal_weight_daily():
    days = pd.bdate_range("2024-01-01", periods=3)
    raw = {s: pd.Series([100.0, 110.0, 110.0], index=days) for s in ("XLI", "XLB")}
    raw["XLY"] = pd.Series([100.0, 100.0, 100.0], index=days)
    raw.update({s: pd.Series([100.0, 100.0, 100.0], index=days) for s in ("XLP", "XLU")})
    r = td.basket_ratio(raw, ("XLI", "XLB", "XLY"), ("XLP", "XLU"))
    assert abs(r.iloc[0] - (1 + 0.2 / 3)) < 1e-9 and abs(r.iloc[1] - r.iloc[0]) < 1e-12
    assert td.SPEC["crypto_rotation"]["weight"] == 0.5 and td.SPEC["equity_rotation"]["weight"] == 0
