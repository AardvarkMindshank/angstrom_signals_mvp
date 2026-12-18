"""The seven signal and engine fixes Angus approved on 17 Dec 2026 (docs: scratchpad fixes_v3, reviewed by the trader
and quant reviewers): sessions, RSI length, the day-anchored VWAP, Session levels, relative volume by time of day, the
52-week channel by calendar, "in the last N candles", and skipped members. Synthetic prices only."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

import market_fit
import signal_groups as sg
import signal_library as sl
import ta_core
from signal_groups import rules
from signal_library import engine, sessions
from signal_library.context import DataContext


def _frame(index, seed=1, base=100.0, volume=None):
    rng = np.random.default_rng(seed)
    close = base * np.exp(np.cumsum(rng.normal(0, 0.003, len(index))))
    open_ = np.r_[close[0], close[:-1]]
    high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.002, len(index)))
    low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.002, len(index)))
    vol = volume if volume is not None else rng.uniform(100, 200, len(index))
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": vol,
                         "forming": False}, index=index)


def _ctx(kind, asset, frames: dict, now):
    def loader(k, a, tf):
        f = frames.get(tf)
        return {"frame": f, "session": None, "source": "test"} if f is not None else {"error": "no data"}
    engine.clear_cache()
    return DataContext(kind, asset, candle_loader=loader, now=pd.Timestamp(now))


def _eval(ctx, sid, tf, **params):
    ref = sl.SignalRef.make(sl.REGISTRY.get(sid, 1), tf, **params)
    return sl.evaluate([ref], ctx)[ref.instance_key]


# ------------------------------------------------------------------------------------------------ F0 sessions

def test_forex_day_ends_17_new_york_with_daylight_saving_and_sunday_counts_as_monday():
    idx = pd.DatetimeIndex(["2024-07-05 20:00", "2024-07-05 21:00", "2024-07-07 21:00",
                            "2024-01-08 21:30", "2024-01-08 22:00"], tz="UTC")
    days = sessions.trading_day(idx, sessions.FOREX).dt.strftime("%Y-%m-%d").tolist()
    assert days == ["2024-07-05", "2024-07-08", "2024-07-08", "2024-01-08", "2024-01-09"]


def test_shares_count_only_the_regular_session_and_early_closes_come_from_the_calendar():
    idx = pd.DatetimeIndex(["2024-07-08 13:30", "2024-07-08 19:30", "2024-07-08 20:00"], tz="UTC")
    days = sessions.trading_day(idx, sessions.SHARES)
    assert days.iloc[0] == pd.Timestamp("2024-07-08") and pd.isna(days.iloc[2])
    assert sessions.early_close(sessions.SHARES, "2024-07-03") == pd.Timestamp("2024-07-03 17:00", tz="UTC")
    assert len(sessions.expected_days(sessions.SHARES, "2024-07-01", "2024-07-08")) == 5   # 4 July is a holiday


def test_main_opens_and_candle_boundaries():
    assert sessions.main_open_utc(sessions.FOREX, "2024-07-08") == pd.Timestamp("2024-07-08 07:00", tz="UTC")
    assert sessions.main_open_utc(sessions.FOREX, "2024-01-08") == pd.Timestamp("2024-01-08 08:00", tz="UTC")
    cotton = sessions.FUTURES["CT=F"]
    assert sessions.main_open_utc(cotton, "2024-07-08") == pd.Timestamp("2024-07-08 01:00", tz="UTC")   # evening before
    gold = sessions.FUTURES["GC=F"]                                                    # pit open 08:20 New York
    assert sessions.on_boundary(gold, 15, "2024-07-08") and not sessions.on_boundary(gold, 60, "2024-07-08")
    assert sessions.main_open_utc(gold, "2024-07-08") == pd.Timestamp("2024-07-08 12:30", tz="UTC")   # 08:30 New York
    assert "08:20" in gold.open_note and sessions.FUTURES["PA=F"].open_note is None
    assert sessions.session_for("commodity", "XYZ=F") is None


# ------------------------------------------------------------------------------------------------ F1 RSI length

def test_rsi_length_two_matches_tradingview_and_the_default_reference_is_unchanged():
    idx = pd.date_range("2024-01-01", periods=60, freq="D", tz="UTC")
    f = _frame(idx)
    ctx = _ctx("crypto", "x", {"1D": f}, idx[-1] + pd.Timedelta(days=1))
    r = _eval(ctx, "rsi.level", "1D", length=2)
    assert r.status == "ok" and r.value["standard_score"] is None
    assert r.value["rsi"] == pytest.approx(float(ta_core.rsi(f["close"], 2).iloc[-1]), abs=1e-6)
    default = sl.SignalRef.make(sl.REGISTRY.get("rsi.level", 1), "1D")
    assert default.params == () and default.instance_key == sl.SignalRef.make(
        sl.REGISTRY.get("rsi.level", 1), "1D", length=14).instance_key


# ------------------------------------------------------------------------------------------------ F5 52 weeks

def test_52_week_channel_counts_calendar_months_and_needs_a_full_year():
    idx = pd.date_range("2023-01-01", periods=700, freq="D", tz="UTC")
    f = _frame(idx)
    ctx = _ctx("crypto", "x", {"1D": f}, idx[-1] + pd.Timedelta(days=1))
    r = _eval(ctx, "breakout.channel", "1D", length="52w")
    window = f[(f.index > idx[-1] - pd.DateOffset(years=1)) & (f.index < idx[-1])]
    assert r.evidence["channel_high"] == pytest.approx(window["high"].max())
    young = _ctx("crypto", "x", {"1D": f.iloc[-200:]}, idx[-1] + pd.Timedelta(days=1))
    y = _eval(young, "breakout.channel", "1D", length="52w")     # a coin listed 200 days ago: its high since listing
    assert y.status == "ok" and y.value["since_listing"] is True
    assert y.evidence["channel_high"] == pytest.approx(f.iloc[-200:-1]["high"].max())
    assert market_fit.member_reason("breakout.channel", {"length": "52w"}, "1h", "crypto")


# ------------------------------------------------------------------------------------------------ F6 last N candles

def test_in_the_last_n_candles_means_exactly_n():
    members = {"m": {"available": True, "value": {"events": [{"confirmed_at": "x", "direction": "bullish"}]},
                     "instance": "i", "roots": {"price"}}}
    for since, n, want in ((0, 1, True), (1, 1, False), (2, 3, True), (3, 3, False)):
        ctx = rules.Context(members, None, set(), {}, lambda k, e, s=since: s)
        assert rules.evaluate({"member": "m", "events": {"within_candles": n}}, ctx)[0] is want


# ------------------------------------------------------------------------------------------------ F7 skipped

def test_skipped_items_drop_out_and_a_count_that_cannot_be_met_is_unusable():
    S = rules.SKIPPED
    assert rules.combine("all", [True, S]) is True and rules.combine("any", [S, S]) is S
    assert rules.combine("not", [S]) is S
    assert rules.count("count_at_least", 3, [(True, {"a"}, {"x"}), (S, {"b"}, {"y"}), (False, {"c"}, {"z"})]) is rules.UNUSABLE
    assert rules.count("count_at_least", 2, [(True, {"a"}, {"x"}), (S, {"b"}, {"y"}), (False, {"c"}, {"z"})]) is False
    assert rules.count("count_at_least", 1, [(True, {"a"}, {"x"}), (S, {"b"}, {"y"})]) is True


def test_a_volume_group_on_forex_is_not_used_and_a_12_hour_member_on_shares_is_skipped():
    assert market_fit.member_reason("obv.balance", {}, "1D", "forex") == "Not for Forex: needs volume"
    assert market_fit.member_reason("ta.divergence", {}, "12h", "equity") == "Equities: no 12-hour candles"
    assert market_fit.member_reason("rsi.level", {}, "1D", "forex") is None


# ------------------------------------------------------------------------------------------------ F3 session levels

def _crypto_15m(days=3, seed=2):
    idx = pd.date_range("2024-03-04", periods=96 * days, freq="15min", tz="UTC")
    return _frame(idx, seed=seed)


def test_session_levels_on_crypto_prior_day_and_opening_range():
    f = _crypto_15m(3).iloc[:-40]            # judged candle inside the third day, after its first 30 minutes
    ctx = _ctx("crypto", "x", {"15m": f}, f.index[-1] + pd.Timedelta(minutes=16))
    r = _eval(ctx, "levels.session", "15m", opening_minutes=30)
    assert r.status == "ok", r.notes
    prior = f[(f.index >= "2024-03-05") & (f.index < "2024-03-06")]
    today = f[f.index >= "2024-03-06"]
    assert r.value["prior_high"] == pytest.approx(prior["high"].max(), abs=1e-5)
    assert r.value["prior_close"] == pytest.approx(prior["close"].iloc[-1], abs=1e-5)
    assert r.value["or_high"] == pytest.approx(today["high"].iloc[:2].max(), abs=1e-5)
    assert r.value["or_break"] in ("up", "down", "none")
    assert any("convention" in n for n in r.notes)


def test_session_levels_is_unknown_when_a_trading_day_is_missing():
    f = _crypto_15m(3)
    f = f[(f.index < "2024-03-05") | (f.index >= "2024-03-06")].iloc[:-40]
    ctx = _ctx("crypto", "x", {"15m": f}, f.index[-1] + pd.Timedelta(minutes=16))
    r = _eval(ctx, "levels.session", "15m")
    assert r.status != "ok" and "missing" in r.notes[0]


def test_session_levels_refuses_4_hour_outside_crypto_and_mismatched_opening_ranges():
    assert market_fit.member_reason("levels.session", {"opening_minutes": 30}, "4h", "forex")
    assert market_fit.member_reason("levels.session", {"opening_minutes": 30}, "1h", "crypto")
    assert market_fit.member_reason("levels.session", {"opening_minutes": 60}, "1h", "crypto") is None


# ------------------------------------------------------------------------------------------------ F2 day VWAP

def test_day_anchored_vwap_starts_at_the_trading_day():
    f = _crypto_15m(2).iloc[:-30]
    ctx = _ctx("crypto", "x", {"15m": f}, f.index[-1] + pd.Timedelta(minutes=16))
    r = _eval(ctx, "level.avwap", "15m", anchor="day")
    today = f[f.index >= "2024-03-05"]
    typical = (today["high"] + today["low"] + today["close"]) / 3
    assert r.value["vwap"] == pytest.approx(float((typical * today["volume"]).sum() / today["volume"].sum()), rel=1e-6)


# ------------------------------------------------------------------------------------------------ F4 time of day

def test_relative_volume_by_time_of_day_and_so_far_today():
    idx = pd.date_range("2024-03-04", periods=96 * 16, freq="15min", tz="UTC")    # 16 weekdays-and-weekends
    vol = np.where(idx.hour == 0, 1000.0, 100.0)                                   # busy at the UTC open every day
    f = _frame(idx, volume=vol)
    judged = f.index.get_loc(pd.Timestamp("2024-03-19 00:00", tz="UTC"))           # a Tuesday's first candle
    g = f.iloc[:judged + 1]
    ctx = _ctx("crypto", "x", {"15m": g}, g.index[-1] + pd.Timedelta(minutes=16))
    assert _eval(ctx, "volume.relative", "15m", compare="time_of_day").value == pytest.approx(1.0)
    assert _eval(ctx, "volume.relative", "15m", compare="cumulative").value == pytest.approx(1.0)


def test_session_levels_on_shares_skip_the_holiday_use_the_early_close_and_the_official_close():
    stamps = []
    for day, n in (("2024-07-01", 26), ("2024-07-02", 26), ("2024-07-03", 14), ("2024-07-05", 6)):
        open_ = pd.Timestamp(f"{day} 09:30", tz="America/New_York")
        stamps += [open_ + pd.Timedelta(minutes=15 * k) for k in range(n)]
    idx = pd.DatetimeIndex(stamps).tz_convert("UTC")
    f = _frame(idx)
    daily_idx = pd.DatetimeIndex(["2024-07-01", "2024-07-02", "2024-07-03"], tz="UTC")
    daily = _frame(daily_idx, seed=5)
    daily.loc[daily_idx[-1], "close"] = 123.45                     # the official close differs from the last 15m bar
    ctx = _ctx("equity", "AAPL", {"15m": f, "1D": daily}, idx[-1] + pd.Timedelta(minutes=16))
    r = _eval(ctx, "levels.session", "15m", opening_minutes=30)
    assert r.status == "ok", r.notes
    jul3 = f[(f.index >= pd.Timestamp("2024-07-03 13:30", tz="UTC")) & (f.index < pd.Timestamp("2024-07-04", tz="UTC"))]
    assert r.evidence["prior_day_start"] == "2024-07-03T13:30:00+00:00"     # its first candle, 09:30 New York
    assert r.value["prior_high"] == pytest.approx(jul3["high"].max(), abs=1e-5)
    assert r.value["prior_close"] == pytest.approx(123.45)
    assert r.value["or_high"] == pytest.approx(f[f.index >= pd.Timestamp("2024-07-05 13:30", tz="UTC")]["high"].iloc[:2].max(), abs=1e-5)


def test_session_levels_on_forex_use_the_17_new_york_day_and_the_london_open():
    idx = pd.date_range("2024-07-08 00:00", "2024-07-10 09:00", freq="15min", tz="UTC")
    f = _frame(idx, volume=np.zeros(len(idx)))
    ctx = _ctx("equity", "EURUSD=X", {"15m": f}, idx[-1] + pd.Timedelta(minutes=16))
    r = _eval(ctx, "levels.session", "15m", opening_minutes=30)
    assert r.status == "ok", r.notes
    prior = f[(f.index >= pd.Timestamp("2024-07-08 21:00", tz="UTC")) & (f.index < pd.Timestamp("2024-07-09 21:00", tz="UTC"))]
    assert r.value["prior_high"] == pytest.approx(prior["high"].max(), abs=1e-5)
    window = f[(f.index >= pd.Timestamp("2024-07-10 07:00", tz="UTC")) & (f.index < pd.Timestamp("2024-07-10 07:30", tz="UTC"))]
    assert r.value["or_high"] == pytest.approx(window["high"].max(), abs=1e-5)


def test_crypto_4h_session_levels_are_kept_and_opening_ranges_must_fit_the_candle():
    assert market_fit.member_reason("levels.session", {"opening_minutes": 30}, "4h", "crypto") is None
    assert market_fit.member_reason("levels.session", {"opening_minutes": 15}, "30m", "equity")
    assert market_fit.member_reason("levels.session", {"opening_minutes": 60}, "30m", "equity") is None


def test_session_levels_is_unknown_when_the_prior_day_lacks_candles():
    f = _crypto_15m(3)
    f = f.drop(f.index[120:124]).iloc[:-40]           # an hour missing from the prior day (5 Mar)
    ctx = _ctx("crypto", "x", {"15m": f}, f.index[-1] + pd.Timedelta(minutes=16))
    r = _eval(ctx, "levels.session", "15m")
    assert r.status != "ok" and "incomplete (92 of 96" in r.notes[0]


def test_position_against_the_prior_day_is_unknown_once_the_day_has_ended():
    f = _crypto_15m(3)                                 # the judged candle is the day's last: today is None
    ctx = _ctx("crypto", "x", {"15m": f}, f.index[-1] + pd.Timedelta(minutes=16))
    r = _eval(ctx, "levels.session", "15m")
    assert r.status == "ok", r.notes
    assert r.value["position_prior"] is None and r.value["open"] is None


def test_the_editor_turns_choice_text_back_into_the_choice():
    import lattice_editor
    channel, session = sl.REGISTRY.get("breakout.channel", 1), sl.REGISTRY.get("levels.session", 1)
    assert lattice_editor._choice_types(channel, {"length": "55"}) == {"length": 55}
    assert lattice_editor._choice_types(channel, {"length": "52w"}) == {"length": "52w"}
    assert lattice_editor._choice_types(session, {"opening_minutes": "60"}) == {"opening_minutes": 60}


def test_forex_does_not_expect_christmas_or_new_years_day():
    days = sessions.expected_days(sessions.FOREX, "2024-12-23", "2025-01-03")
    assert pd.Timestamp("2024-12-25") not in days and pd.Timestamp("2025-01-01") not in days
    assert pd.Timestamp("2024-12-24") in days and len(days) == 8


def _daily(n=400, seed=5):
    return _frame(pd.date_range("2023-01-02", periods=n, freq="D", tz="UTC"), seed=seed)


def test_flow_on_a_currency_is_not_used_here_and_every_member_says_why():
    f = _daily()
    ctx = _ctx("equity", "EURUSD=X", {"1D": f}, f.index[-1] + pd.Timedelta(days=1, hours=1))
    r = sg.evaluate_group(sg.starter("starter:flow"), ctx)
    assert r["status"] == "not_used_here" and r["rules_revision"] == 2
    assert {m["state"] for m in r["members"]} == {"skipped"}
    assert all(m["skipped_reason"] for m in r["members"])


def test_a_12_hour_member_on_a_share_is_skipped_and_the_group_reads_on_the_rest():
    doc = json.loads(json.dumps(sg.starter("starter:flow")))
    extra = json.loads(json.dumps(doc["members"][0]))
    extra["key"], extra["ref"]["timeframe"] = "obv_12h", "12h"
    doc["members"].append(extra)
    f = _daily()
    ctx = _ctx("equity", "XYZ", {"1D": f, "12h": f}, f.index[-1] + pd.Timedelta(days=1, hours=1))
    r = sg.evaluate_group(doc, ctx)
    states = {m["key"]: m["state"] for m in r["members"]}
    assert states["obv_12h"] == "skipped" and states["obv"] != "skipped"
    assert r["status"] != "not_used_here"


def _flow_with_outcome():
    doc = json.loads(json.dumps(sg.starter("starter:flow")))
    doc["members"].append({"key": "rsi", "label": "RSI", "ref": {"id": "rsi.level", "version": 1, "timeframe": "1D",
                                                                 "params": {}}, "role": "condition"})
    doc["outcomes"] = {"version": 1, "rules": [{"id": "bull", "label": "Bull", "when": {"count_at_least": 2, "of": [
        {"member": "rsi", "field": "rsi", "gte": 0}, {"member": "obv", "field": "standard_score", "gte": -1}]}}],
        "otherwise": {"id": "quiet", "label": "Quiet"}}
    return doc


def test_an_outcome_that_cannot_be_judged_makes_the_group_not_used_and_a_set_never_reads_it_as_no():
    from signal_groups import decision
    f = _daily()
    ctx = _ctx("equity", "EURUSD=X", {"1D": f}, f.index[-1] + pd.Timedelta(days=1, hours=1))
    r = sg.evaluate_group(_flow_with_outcome(), ctx)
    assert r["status"] == "not_used_here" and r["unusable_rules"] == ["outcome:bull"]
    assert r["outcome"]["id"] == "not_used_here" and r["score"]["value"] is None
    for pred in ({"group": "g", "outcome": {"eq": "bull"}}, {"group": "g", "outcome": {"eq": "quiet"}}):
        assert decision._group_line(pred, {"g": r})[0] is rules.UNUSABLE
    shown = {**r, "status": "ok"}                      # even if a caller ignores the status
    assert decision._group_line({"group": "g", "outcome": {"eq": "quiet"}}, {"g": shown})[0] is rules.UNUSABLE


def test_the_same_group_on_a_share_reads_normally():
    f = _daily()
    ctx = _ctx("equity", "XYZ", {"1D": f}, f.index[-1] + pd.Timedelta(days=1, hours=1))
    r = sg.evaluate_group(_flow_with_outcome(), ctx)
    assert r["status"] != "not_used_here" and r["outcome"]["id"] != "not_used_here" and "unusable_rules" not in r


def test_the_set_editor_turns_choice_text_back_into_the_choice():
    import lattice_sets
    model = lattice_sets.clean_model({"standalone": [{"id": "levels.session", "timeframe": "15m",
                                                       "params": {"opening_minutes": "60"}}]}, {})
    assert model["standalone"][0]["params"] == {"opening_minutes": 60}


# ------------------------------------------------------------------------------------------------ certification

def test_forex_session_reading_just_after_the_17_00_boundary_passes_the_replay_check():
    """The forex day dated 28 June 2024 begins at 21:00 UTC on the 27th. The evidence gives each day as its first
    candle's time, so a reading at 22:00 UTC is not mistaken for one that looked ahead (certification, 18 Dec 2026)."""
    from signal_library.replay import future_timestamps

    idx = pd.date_range("2024-06-25 21:00", "2024-06-27 21:45", freq="15min", tz="UTC")
    ctx = _ctx("equity", "EURUSD=X", {"15m": _frame(idx)}, "2024-06-27 22:00")
    r = _eval(ctx, "levels.session", "15m")
    assert r.status == "ok", r.notes
    assert r.evidence["trading_day_start"] == "2024-06-27T21:00:00+00:00"
    assert r.evidence["prior_day_start"] == "2024-06-26T21:00:00+00:00"
    assert future_timestamps(r, pd.Timestamp("2024-06-27 22:00", tz="UTC")) == []


def test_certification_tries_each_extra_setting_only_where_it_can_be_used():
    """A setting a Group would skip (market_fit.member_reason) is not certified there: it rightly never reads, and
    that would decertify the whole signal on that timeframe, its ordinary settings too."""
    from signal_library import certify as cf

    def settings(ds, tf, sid):
        return [dict(r.params) for r in cf._refs_for(ds, tf, only={sid})]

    crypto = cf.synthetic_crypto(days=40, seed=11)
    compare = lambda tf: {p.get("compare", "recent") for p in settings(crypto, tf, "volume.relative")}
    anchor = lambda tf: {p.get("anchor") for p in settings(crypto, tf, "level.avwap")}
    length = lambda tf: {p.get("length") for p in settings(crypto, tf, "breakout.channel")}
    assert {"recent", "time_of_day", "cumulative"} <= compare("1h") and compare("4h") == {"recent"}
    assert "day" in anchor("4h") and "day" not in anchor("1D")
    assert "52w" in length("1D") and "52w" not in length("4h")


def test_every_setting_the_certifier_skips_is_one_the_signal_itself_refuses(monkeypatch):
    """The skip rule lives twice: market_fit.member_reason and each signal. If they drift apart, a certificate could
    quietly miss a reading the signal still makes (quant review, 18 Dec 2026). Session levels are the exception: an
    opening range that doesn't fit the candle still gives the day's levels, with a note. A timeframe skipped for a whole
market (equity 12h) is not a setting's skip: its ordinary setting is still certified there."""
    from signal_library import certify as cf
    import replay_certify

    monkeypatch.setitem(cf._INDICATORS, "fn", cf._indicators(replay_certify.INDICATORS))
    monkeypatch.setattr(cf, "_LIVE_FRAMES", {})
    datasets = [cf.synthetic_crypto(days=40), cf.synthetic_equity(days=60), cf.synthetic_forex(days=40),
                cf.synthetic_commodity(days=40)]
    checked = 0
    for ds in datasets:
        for tf, hist in ds.histories.items():
            frame = _live_frame_of(cf, ds, tf)
            if frame is None or not len(frame):
                continue
            now = frame.index[-1] + pd.Timedelta(seconds=1)
            for sid, extras in cf.EXTRA_SETTINGS.items():
                if sid == "levels.session":
                    continue
                for extra in extras:
                    if cf._setting_applies(sid, extra, tf, ds) or not cf._setting_applies(sid, {}, tf, ds):
                        continue        # usable here, or the whole timeframe is skipped for this market (equity 12h)
                    ctx = DataContext(ds.kind, ds.asset_id, now=now,
                                      candle_loader=lambda k, a, t, ds=ds: cf._live_frame(ds, t))
                    engine.clear_cache()
                    r = _eval(ctx, sid, tf, **extra)
                    assert r.status != "ok", (ds.name, tf, sid, extra)
                    checked += 1
    assert checked >= 10


def _live_frame_of(cf, ds, tf):
    got = cf._live_frame(ds, tf)
    return got.get("frame") if isinstance(got, dict) else None


# ------------------------------------------------------------------------------------------------ 18 Dec: fresh breaks

def test_a_fresh_break_needs_20_candles_without_one_so_a_dip_and_back_out_is_not_new():
    from signal_library.signals_trend import fresh_recent
    valid = pd.Series([True] * 60)
    up = pd.Series([False] * 60)
    up[30] = up[56] = up[59] = True            # 59 is a re-break 3 after 56; 56 is fresh (nothing in the 20 before)
    assert fresh_recent(up, valid, 1) is False and fresh_recent(up, valid, 4) is True
    assert fresh_recent(pd.Series([False] * 60), valid, 3) is False
    late = pd.Series([False] * 50 + [True] * 10)                # the channel only existed for the last 10 candles
    assert fresh_recent(pd.Series([False] * 60), late, 3) is None


def test_a_young_coin_gets_its_high_since_listing_and_a_fresh_break_reading():
    idx = pd.date_range("2024-01-01", periods=120, freq="D", tz="UTC")
    f = _frame(idx, seed=4)
    top = f["high"].max() * 1.05                                         # a close above every earlier high
    f.iloc[-1, f.columns.get_loc("close")] = top
    f.iloc[-1, f.columns.get_loc("high")] = top
    r = _eval(_ctx("crypto", "x", {"1D": f}, idx[-1] + pd.Timedelta(days=1)), "breakout.channel", "1D", length="52w")
    assert r.value["since_listing"] is True and r.value["breakout_today"] == "up"
    assert r.value["fresh_break_up"] is True


# ------------------------------------------------------------------------------------------------ 18 Dec: asset skips

def test_relative_strength_skips_its_own_benchmark_and_earnings_skips_uncovered_shares(monkeypatch):
    import earnings_dates
    monkeypatch.setattr(earnings_dates, "covered", lambda t: t.upper() == "AAPL")
    assert market_fit.asset_reason("strength.relative", "crypto", "bitcoin")
    assert market_fit.asset_reason("strength.relative", "equity", "SPY")
    assert market_fit.asset_reason("strength.relative", "equity", "VOO")
    assert market_fit.asset_reason("strength.relative", "crypto", "ethereum") is None
    assert market_fit.asset_reason("strength.relative", "equity", "AAPL") is None
    assert market_fit.asset_reason("dates.earnings", "equity", "SPY")
    assert market_fit.asset_reason("dates.earnings", "equity", "AAPL") is None
    assert market_fit.fit_reason("dates.earnings", {}, "1D", "crypto", "crypto", "bitcoin")      # the market rule first


def test_opening_range_state_tells_a_data_gap_from_no_range():
    idx = pd.date_range("2024-07-05 13:30", "2024-07-09 15:45", freq="15min", tz="UTC")
    idx = idx[(idx.hour * 60 + idx.minute >= 13 * 60 + 30) & (idx.hour * 60 + idx.minute < 20 * 60) & (idx.dayofweek < 5)]
    f = _frame(idx)
    ctx = lambda fr: _ctx("equity", "AAPL", {"15m": fr}, fr.index[-1] + pd.Timedelta(minutes=15))   # noqa: E731
    assert _eval(ctx(f), "levels.session", "15m").value["or_state"] == "ready"
    early = f[f.index < pd.Timestamp("2024-07-09 13:45", tz="UTC")]                    # one candle into the 30 minutes
    assert _eval(ctx(early), "levels.session", "15m").value["or_state"] == "forming"
    gap = f.drop(pd.Timestamp("2024-07-09 13:45", tz="UTC"))                         # a candle missing inside the range
    assert _eval(ctx(gap), "levels.session", "15m").value["or_state"] is None


def test_vwap_recent_cross_looks_only_since_the_anchor():
    from signal_library.signals_levels import crossed_recent
    line = pd.Series([10.0] * 6)
    close = pd.Series([9.0, 11.0, 11.5, 9.5, 10.5, 10.6])      # up at 1, down at 3, up at 4
    assert crossed_recent(close, line, 2, up=True) is True and crossed_recent(close, line, 1, up=True) is False
    assert crossed_recent(close, line, 3, up=False) is True and crossed_recent(close, line, 2, up=False) is False
    assert crossed_recent(close[2:], line[2:], 3, up=False) is False     # anchored at 2: the down cross at 3 is against
    #                                                                       the anchor candle's own line, so it doesn't count
    assert crossed_recent(close[2:], line[2:], 3, up=True) is True       # 3 -> 4 is after it: counts
    assert crossed_recent(close[4:], line[4:], 2, up=True) is False      # the start of a period: no cross yet, a plain no


def test_gap_is_measured_in_whole_day_atr_not_the_candles():
    from signal_library.signals_levels import session_atr
    idx = pd.date_range("2024-06-03", periods=20 * 4, freq="6h", tz="UTC")
    f = pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0}, index=idx)
    days = pd.Series(idx.normalize().tz_localize(None), index=idx)
    assert session_atr(f, days, days.iloc[-1]) == pytest.approx(2.0)          # each day's range is 2
    assert session_atr(f, days, days.iloc[4 * 10]) is None                   # fewer than 15 whole days


def test_a_coin_listed_under_90_days_ago_has_no_high_since_listing_yet():
    idx = pd.date_range("2024-01-01", periods=60, freq="D", tz="UTC")
    r = _eval(_ctx("crypto", "x", {"1D": _frame(idx)}, idx[-1] + pd.Timedelta(days=1)), "breakout.channel", "1D",
              length="52w")
    assert r.status != "ok" and "90 days" in r.notes[0]



def test_a_member_skipped_for_this_asset_shows_as_skipped_in_a_group():
    doc = {"schema": "angstrom.group/1", "name": "rs", "lineage_version": 3, "conditions": [],
           "members": [{"key": "rs", "label": "Relative strength", "role": "condition",
                        "ref": {"id": "strength.relative", "version": 1, "timeframe": "1D", "params": {}}}],
           "outcomes": {"version": 1, "rules": [{"id": "stronger", "label": "Stronger",
                                                  "when": {"member": "rs", "field": "change_6m", "gte": 0}}],
                        "otherwise": {"id": "other", "label": "Other"}}}
    idx = pd.date_range("2024-01-01", periods=300, freq="D", tz="UTC")
    r = sg.evaluate_group(doc, _ctx("equity", "SPY", {"1D": _frame(idx)}, idx[-1] + pd.Timedelta(days=1)))
    assert r["status"] == "not_used_here" and r["outcome"]["id"] == "not_used_here"


def test_the_skip_list_and_the_signal_agree_on_what_is_a_benchmark():
    from signal_library.signals_trend import BITCOIN_IDS, SP500_TRACKERS, benchmark_id

    class C:
        def __init__(self, a):
            self.asset_id = a
    for a in BITCOIN_IDS:
        assert benchmark_id(C(a), "crypto") is None and market_fit.asset_reason("strength.relative", "crypto", a)
    for a in SP500_TRACKERS:
        assert benchmark_id(C(a.upper()), "equity") is None
        assert market_fit.asset_reason("strength.relative", "equity", a.upper())


def test_earnings_coverage_never_switches_every_rule_off_when_the_file_is_missing(monkeypatch):
    import earnings_dates
    monkeypatch.setattr(earnings_dates, "_file_filings", lambda: {})
    assert earnings_dates.covered("SPY") is True
    monkeypatch.setattr(earnings_dates, "_file_filings", lambda: {"AAPL": []})
    assert earnings_dates.covered("AAPL") is True and earnings_dates.covered("SPY") is False


def _clock_reading(sid, kind, asset, now, version):
    """A reading that counts from today, with no prices loaded at all (a loader that fails if called)."""
    import pandas as pd
    from signal_library.context import DataContext
    from signal_library.core import REGISTRY, SignalRef
    from signal_library.engine import clear_cache, evaluate_one

    def no_prices(*a, **k):
        raise AssertionError("prices were loaded")

    clear_cache()
    events = [("cpi", "2023-06-13"), ("jobs", "2023-06-02"), ("cpi", "2023-07-12"), ("jobs", "2023-07-07")]
    ctx = DataContext(kind, asset, now=pd.Timestamp(now), candle_loader=no_prices,
                      tides_loader=lambda: {"rows": [], "events": events})
    return evaluate_one(SignalRef.make(REGISTRY.get(sid, version), "1D"), ctx)


def test_rate_decision_counts_from_today_not_the_last_close():
    """18 Dec 2026 (approved): FOMC 14 Jun 2023, 14:00 New York. On the day, before the decision: 0 days."""
    days = lambda kind, asset, now: _clock_reading("dates.rate_decision", kind, asset, now, 2).value["days_to_decision"]
    assert days("equity", "SPY", "2023-06-14T13:00Z") == 0
    assert days("equity", "SPY", "2023-06-13T20:00Z") == 1
    assert days("equity", "SPY", "2023-06-14T03:00Z") == 1        # 23:00 New York on the 13th: still the 13th
    assert days("crypto", "bitcoin", "2023-06-14T01:00Z") == 0
    assert days("crypto", "bitcoin", "2023-06-13T23:00Z") == 1
    assert days("crypto", "bitcoin", "2023-06-14T00:00Z") == 0   # a crypto daily replay cutoff: the new UTC day
    # New York midnight is 05:00 UTC in winter (DST starts 02:00 local on 12 Mar 2023)
    assert days("equity", "SPY", "2023-03-12T04:30Z") - days("equity", "SPY", "2023-03-12T05:30Z") == 1


def test_a_move_counts_only_from_the_day_after_it_was_announced():
    """Quant review: the Fed's emergency move of Sunday 15 Mar 2020 (announced ~21:00 UTC) must not show from that
    Sunday's midnight. Before 16 Mar the scheduled 18 Mar meeting counts."""
    for sid, version, field in (("dates.rate_decision", 2, "days_to_decision"), ("tides.storm", 3, "days_to_fed")):
        sunday = _clock_reading(sid, "crypto", "bitcoin", "2020-03-15T00:00Z", version)
        assert sunday.value[field] == 3, (sid, sunday.value)
        monday = _clock_reading(sid, "crypto", "bitcoin", "2020-03-16T01:00Z", version)
        assert (monday.value[field] if field in monday.value else None) != 2, sid


def test_major_releases_needs_no_tides_reading_and_no_prices():
    r = _clock_reading("tides.storm", "crypto", "bitcoin", "2023-06-13T12:00Z", 3)
    assert r.value["today"] == "cpi" and r.value["released_today"]
    sat = _clock_reading("tides.storm", "crypto", "bitcoin", "2023-06-03T12:00Z", 3)   # Friday 2 Jun jobs, seen Saturday
    assert not sat.value["released_today"]


def test_whose_day_today_is():
    """18 Dec 2026 (reviews, Angus agreed): New York for US shares, the exchange's day abroad, UTC otherwise."""
    from signal_library.signals_tides import day_zone
    assert day_zone("equity", "SPY") == "America/New_York"
    assert day_zone("equity", "7203.T") == "Asia/Tokyo" and day_zone("equity", "PTT.BK") == "Asia/Bangkok"
    for kind, asset in (("crypto", "bitcoin"), ("equity", "JPY=X"), ("equity", "GC=F")):
        assert day_zone(kind, asset) == "UTC"
    # the Bank of Japan, 16 Jun 2023 at about 03:00 UTC: on its own day for the yen
    days = _clock_reading("dates.rate_decision", "equity", "JPY=X", "2023-06-16T03:30Z", 2).value["days_to_decision"]
    assert days == 0


def test_event_risk_labels():
    import prism
    rules = prism.provided_groups()["starter:event-risk"][1]["outcomes"]["rules"]
    assert [r["label"] for r in rules] == ["Event today", "Event tomorrow"]
