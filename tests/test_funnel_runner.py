"""The funnel job (funnel_runner.py) with a fake database and fake Set answers."""

import pandas as pd
import pytest

import funnel as fn
import funnel_runner as fr

STAGES = [{"label": "Daily", "timeframe": "1D", "set_body": {"n": 0}}, {"label": "12h", "timeframe": "12h",
          "set_body": {"n": 1}}, {"label": "Shortlist", "timeframe": "4h", "set_body": {"n": 2}},
          {"label": "Entry", "timeframe": "1h", "set_body": {"n": 3}}]
FUNNEL = {"id": "f1", "owner_id": "u1", "name": "Trend longs", "direction": "long", "stages": STAGES,
          "flicker": True, "stages_version": 1}
UNIVERSE = {"bitcoin": {"symbol": "BTC", "name": "Bitcoin"}, "solana": {"symbol": "SOL", "name": "Solana"},
            "dogecoin": {"symbol": "DOGE", "name": "Dogecoin"}}


class Store:
    def __init__(self):
        self.runs, self.saved, self.notes = {}, {}, []

    def universe(self, market="crypto"):
        return UNIVERSE if market == "crypto" else {"AAPL": {"symbol": "AAPL", "name": "Apple"}}

    def active_funnels(self):
        return [FUNNEL]

    def coins(self, fid):
        return {c: {"stages_version": v, "state": st.to_dict()} for c, (v, st) in self.saved.items()}

    def claim(self, fid, stage, cutoff, started, **kw):
        key = (fid, stage, cutoff)
        if key in self.runs:
            return None
        self.runs[key] = {}
        return key

    def finish(self, run_id, fields):
        self.runs[run_id].update(fields)

    def notify(self, rows):
        self.notes += rows

    def refresh_sentiment(self, market, items, log=print):
        self.sentiment = getattr(self, "sentiment", []) + [i[0] for i in items]
        return len(items)

    def save_coins(self, fid, version, states):
        self.saved.update({c: (version, st) for c, st in states.items()})


def _evaluate(answers):
    """answers: {stage: {coin: answer}}; checked: what each stage was asked about."""
    checked = {}

    def evaluate(doc, assets, cutoff):
        checked.setdefault(doc["n"], []).extend(a[1] for a in assets)
        return [{"id": a[1], "answer": answers[doc["n"]].get(a[1], "no"), "reason": "line"} for a in assets]
    return evaluate, checked


def test_one_pass_narrows_and_alerts_once():
    store = Store()
    store.saved["dogecoin"] = (1, fn.CoinState.new(4))          # the funnel has run before: not its first pass
    ev, checked = _evaluate({0: {"bitcoin": "yes", "solana": "yes"}, 1: {"bitcoin": "yes", "solana": "yes"},
                             2: {"bitcoin": "yes", "solana": "yes"}, 3: {"bitcoin": "yes"}})
    now = pd.Timestamp("2026-11-10 00:20", tz="UTC")              # every stage has a close at 00:00
    out = fr.run_all(store, ev, now=now)
    assert out["f1"]["stages_run"] == 4
    assert sorted(checked[0]) == ["bitcoin", "dogecoin", "solana"] and sorted(checked[1]) == ["bitcoin", "solana"]
    places = {c: fn.place(st)["status"] for c, (_, st) in store.saved.items()}
    assert places == {"bitcoin": "candidate", "solana": "flagged", "dogecoin": "pool"}
    assert len(store.notes) == 1 and "Bitcoin (BTC)" in store.notes[0]["message"]
    assert store.sentiment == ["bitcoin"]                         # news sentiment for the new Candidate only
    # The same closes again: nothing is claimed twice, nothing alerts twice.
    assert fr.run_all(store, ev, now=now)["f1"]["stages_run"] == 0 and len(store.notes) == 1
    # An hour on, only the 1-hour stage is due, for the coins holding the first three stages.
    checked.clear()
    out = fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 01:20", tz="UTC"))
    assert out["f1"]["stages_run"] == 1 and sorted(checked[3]) == ["bitcoin", "solana"]
    # Bitcoin is still latched (no new alert) and still a Candidate, so it stays on the sentiment list (refreshed
    # only when its reading is over 12 hours old); Solana, never a Candidate, never is.
    assert len(store.notes) == 1 and store.sentiment == ["bitcoin"] * 3     # one per pass; the store skips fresh ones


def test_a_new_version_starts_silently():
    store = Store()                                              # nothing saved yet: the first pass of this version
    ev, _ = _evaluate({0: {"bitcoin": "yes"}, 1: {"bitcoin": "yes"}, 2: {"bitcoin": "yes"}, 3: {"bitcoin": "yes"}})
    out = fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 00:20", tz="UTC"), log=lambda *_: None)
    assert store.notes == [] and out["f1"]["bootstrap"] == 1
    assert fn.place(store.saved["bitcoin"][1])["status"] == "candidate" and store.saved["bitcoin"][1].latched


def test_a_coin_that_leaves_the_candidates_gets_no_more_sentiment():
    store = Store()
    ev, _ = _evaluate({0: {"bitcoin": "yes"}, 1: {"bitcoin": "yes"}, 2: {"bitcoin": "yes"}, 3: {"bitcoin": "yes"}})
    fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 00:20", tz="UTC"))
    ev2, _ = _evaluate({3: {}})                                    # the 1-hour entry says No twice
    fr.run_all(store, ev2, now=pd.Timestamp("2026-11-10 01:20", tz="UTC"))
    fr.run_all(store, ev2, now=pd.Timestamp("2026-11-10 02:20", tz="UTC"))
    before = list(store.sentiment)
    fr.run_all(store, ev2, now=pd.Timestamp("2026-11-10 03:20", tz="UTC"))
    assert store.sentiment == before


def test_a_failed_stage_keeps_places_and_is_recorded():
    store = Store()

    def broken(doc, assets, cutoff):
        raise RuntimeError("Binance down")
    out = fr.run_all(store, broken, now=pd.Timestamp("2026-11-10 00:20", tz="UTC"), log=lambda *_: None)
    assert out["f1"]["failed"] == 1 and any(r.get("status") == "failed" for r in store.runs.values())


def test_closes_and_wording():
    now = pd.Timestamp("2026-11-10 13:05", tz="UTC")              # 12h close at 12:00 is settled
    assert fr.latest_close("12h", now) == pd.Timestamp("2026-11-10 12:00", tz="UTC")
    assert fr.latest_close("1h", pd.Timestamp("2026-11-10 13:05", tz="UTC")) == pd.Timestamp("2026-11-10 12:00", tz="UTC")
    h = fr.hover(FUNNEL)
    assert h["flagged"] == ("On the shortlist: the daily, 12-hour and 4-hour agree; waiting for the 1-hour entry "
                            "conditions.")


def test_share_closes_follow_the_new_york_session():
    ny = lambda t: pd.Timestamp(t, tz="America/New_York")
    # Tuesday 10 Nov 2026, 12:00 New York: last hourly close 11:30, last 4-hour close the day before at 16:00.
    now = ny("2026-11-10 12:00").tz_convert("UTC")
    assert fr.latest_close("1h", now, "equity") == ny("2026-11-10 11:30").tz_convert("UTC")
    assert fr.latest_close("4h", now, "equity") == ny("2026-11-09 16:00").tz_convert("UTC")
    assert fr.latest_close("1D", now, "equity") == ny("2026-11-09 16:00").tz_convert("UTC")
    # The week closes on Friday 6 Nov.
    assert fr.latest_close("1W", now, "equity") == ny("2026-11-06 16:00").tz_convert("UTC")
    # Thanksgiving (26 Nov) is skipped; the next day closes early at 13:00.
    friday = ny("2026-11-27 18:00").tz_convert("UTC")
    assert fr.latest_close("1D", friday, "equity") == ny("2026-11-27 13:00").tz_convert("UTC")
    assert fr.latest_close("1D", ny("2026-11-26 18:00").tz_convert("UTC"), "equity") == ny("2026-11-25 16:00").tz_convert("UTC")
    # A week with a Friday holiday (Good Friday, 3 Apr 2026) closes on Thursday.
    assert fr.latest_close("1W", ny("2026-04-04 12:00").tz_convert("UTC"), "equity") == ny("2026-04-02 16:00").tz_convert("UTC")


def test_the_holiday_list_covers_the_coming_year():
    year = pd.Timestamp.now().year + (1 if pd.Timestamp.now().month >= 11 else 0)
    assert any(d.startswith(str(year)) for d in fr.US_HOLIDAYS), f"Add the NYSE holidays for {year}"


def test_an_equity_funnel_checks_shares():
    store = Store()
    seen = []

    def ev(doc, assets, cutoff):
        seen.extend(assets)
        return [{"id": a[1], "answer": "yes"} for a in assets]
    eq = {**FUNNEL, "id": "f2", "market": "equity"}
    store.active_funnels = lambda: [eq]
    fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 22:00", tz="UTC"))
    assert seen and all(a[0] == "equity" and a[1] == "AAPL" for a in seen)


def test_shared_answers_are_read_not_worked_out_again():
    class Shared(Store):
        def __init__(self):
            super().__init__()
            self.answers = {}

        def get_answers(self, lh, code, keys, cutoff):
            return {k: v for (h, c, k, t), v in self.answers.items() if (h, c, t) == (lh, code, cutoff.isoformat())
                    and k in keys}

        def put_answers(self, rows):
            for r in rows:
                self.answers[(r["logic_hash"], r["code_id"], r["asset_key"], r["cutoff"])] = r

    store = Shared()
    calls = []

    def ev(doc, assets, cutoff):
        calls.extend(a[1] for a in assets)
        return [{"id": a[1], "answer": "yes" if a[1] != "dogecoin" else "unknown",
                 "reason": "Not evaluated: provider down" if a[1] == "dogecoin" else "ok"} for a in assets]
    now = pd.Timestamp("2026-11-10 00:20", tz="UTC")
    stage = STAGES[0]["set_body"]
    fr.shared_evaluate(store, ev, stage, [("crypto", c, c) for c in ("bitcoin", "dogecoin")], fr.latest_close("1D", now))
    assert calls == ["bitcoin", "dogecoin"]
    rows = fr.shared_evaluate(store, ev, stage, [("crypto", c, c) for c in ("bitcoin", "dogecoin")],
                              fr.latest_close("1D", now))
    assert calls == ["bitcoin", "dogecoin", "dogecoin"]         # the failure is tried again; Bitcoin is read
    assert {r["id"]: r["answer"] for r in rows} == {"bitcoin": "yes", "dogecoin": "unknown"}
    renamed = {**stage, "name": "Another name"}
    fr.shared_evaluate(store, ev, renamed, [("crypto", "bitcoin", "b")], fr.latest_close("1D", now))
    assert calls.count("bitcoin") == 1                          # a renamed copy shares the answer


def test_leaving_the_pool_is_not_a_failure_and_returning_starts_again():
    store = Store()
    store.saved["dogecoin"] = (1, fn.CoinState.new(4))
    ev, _ = _evaluate({0: {"bitcoin": "yes", "solana": "yes"}, 1: {"bitcoin": "yes", "solana": "yes"},
                       2: {"bitcoin": "yes", "solana": "yes"}, 3: {"bitcoin": "yes", "solana": "yes"}})
    fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 00:20", tz="UTC"))
    notes = len(store.notes)
    gone = dict(UNIVERSE)
    gone.pop("solana")
    store.universe = lambda market="crypto": gone
    fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 01:20", tz="UTC"), log=lambda *_: None)
    sol = store.saved["solana"][1]
    assert sol.left_pool and fn.place(sol)["depth"] == 0 and len(store.notes) == notes
    store.universe = lambda market="crypto": UNIVERSE
    fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 02:20", tz="UTC"), log=lambda *_: None)
    assert not store.saved["solana"][1].left_pool


def test_accounts_take_turns():
    fs = [{"id": f"a{i}", "owner_id": "a", "stages": STAGES} for i in range(3)] + [{"id": "b0", "owner_id": "b",
                                                                                    "stages": STAGES}]
    assert [f["id"] for f in fr.fair_order(fs)][:2] in (["a0", "b0"], ["a1", "b0"], ["a2", "b0"])


def test_pool_rules():
    uni = {c: {"rank": r, "volume_usd": v} for c, r, v in (("btc", 1, 9e9), ("eth", 2, 5e9), ("tiny", 300, 3e5),
                                                           ("doge", 9, 8e8))}
    assert set(fr.pool_members(uni, {"top": 2})) == {"btc", "eth"}
    assert set(fr.pool_members(uni, {"min_volume": 1e6})) == {"btc", "eth", "doge"}
    assert set(fr.pool_members(uni, {"watchlist_only": True}, {"doge", "tiny"})) == {"doge", "tiny"}
    assert fr.pool_members(uni, {}) == uni


def test_the_account_switch_stops_funnel_alerts():
    store = Store()
    store.saved["dogecoin"] = (1, fn.CoinState.new(4))           # not the first pass
    store.alerts_on = lambda owner: False
    ev, _ = _evaluate({0: {"bitcoin": "yes"}, 1: {"bitcoin": "yes"}, 2: {"bitcoin": "yes"}, 3: {"bitcoin": "yes"}})
    fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 00:20", tz="UTC"))
    assert store.notes == [] and fn.place(store.saved["bitcoin"][1])["status"] == "candidate"


def test_a_new_version_checks_the_current_close_again():
    run = {"status": "ok", "started_at": "2026-11-11T00:05:00+00:00", "answers": {"yes": 3, "version": 1}}
    assert fr.earlier_version(run, 2, None) and not fr.earlier_version(run, 1, None)
    old = {"status": "ok", "started_at": "2026-11-11T00:05:00+00:00", "answers": {"yes": 3}}      # before versions
    assert fr.earlier_version(old, 2, "2026-11-11T16:00:00+00:00")
    assert not fr.earlier_version(old, 2, "2026-11-10T16:00:00+00:00")       # ran after the last save
    assert not fr.earlier_version({**run, "status": "running"}, 2, None)    # stale-claim rules handle running ones
    assert not fr.earlier_version(run, None, None)


def test_the_same_close_twice_counts_once():
    st = fn.CoinState.new(4)
    fn.record(st, 0, fn.YES, "2026-11-10T00:00:00+00:00")
    fn.record(st, 0, fn.NO, "2026-11-11T00:00:00+00:00")
    fn.record(st, 0, fn.NO, "2026-11-11T00:00:00+00:00")                     # a re-run of the same close
    assert st.stages[0].held and st.stages[0].no_run == 1
    fn.record(st, 0, fn.NO, "2026-11-12T00:00:00+00:00")
    assert not st.stages[0].held


def test_settings_can_make_a_new_funnels_first_run_alert():
    """Settings › Alerts & email (10 Dec 2026): "A new funnel or scan's first run": Alert."""
    store = Store()                                              # the first pass of this version
    store.first_run_alerts = lambda owner: True
    ev, _ = _evaluate({0: {"bitcoin": "yes"}, 1: {"bitcoin": "yes"}, 2: {"bitcoin": "yes"}, 3: {"bitcoin": "yes"}})
    out = fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 00:20", tz="UTC"), log=lambda *_: None)
    assert len(store.notes) == 1 and "bootstrap" not in out["f1"]


def test_one_no_ends_the_entry_stage_and_an_old_candle_is_not_counted_again():
    # 12 Dec 2026: the entry stage (last) has no flicker rule
    store = Store()
    store.saved["dogecoin"] = (1, fn.CoinState.new(4))
    answers = {0: {"bitcoin": "yes"}, 1: {"bitcoin": "yes"}, 2: {"bitcoin": "yes"}, 3: {"bitcoin": "yes"}}
    ev, _ = _evaluate(answers)
    fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 00:20", tz="UTC"))
    assert fn.place(store.saved["bitcoin"][1])["status"] == "candidate"
    answers[3]["bitcoin"] = "no"
    fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 01:20", tz="UTC"))
    assert fn.place(store.saved["bitcoin"][1])["status"] == "flagged"       # one No at the entry: no longer a Candidate


def test_a_commodity_close_without_a_new_candle_is_not_a_second_no():
    # 12 Dec 2026: commodities read the time of the candle they used; a close with no new candle repeats the old
    # time, which funnel.record ignores
    store = Store()
    f = {**FUNNEL, "id": "f2", "market": "commodity"}
    store.active_funnels = lambda: [f]
    store.saved["AAPL"] = (1, fn.CoinState.new(4))
    answers = {0: {"AAPL": "yes"}, 1: {"AAPL": "yes"}, 2: {"AAPL": "yes"}, 3: {"AAPL": "yes"}}
    ev, _ = _evaluate(answers)
    ev.newest = lambda kind, coin, tf, cutoff: cutoff
    fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 00:40", tz="UTC"))
    answers[2]["AAPL"] = "no"
    ev.newest = lambda kind, coin, tf, cutoff: pd.Timestamp("2026-11-10 04:00", tz="UTC") if tf == "4h" else cutoff
    fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 04:40", tz="UTC"))
    fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 08:40", tz="UTC"))   # no new 4-hour candle at 08:00
    st = store.saved["AAPL"][1].stages[2]
    assert st.held and st.no_run == 1


def test_crypto_does_not_read_candle_times():
    store = Store()
    store.saved["dogecoin"] = (1, fn.CoinState.new(4))
    ev, _ = _evaluate({0: {}, 1: {}, 2: {}, 3: {}})
    ev.newest = lambda *a: (_ for _ in ()).throw(AssertionError("read candle times for crypto"))
    fr.run_all(store, ev, now=pd.Timestamp("2026-11-10 00:20", tz="UTC"))


SHARES = {**FUNNEL, "id": "s1", "market": "equity", "stages": [
    {"label": "Daily", "timeframe": "1D", "set_body": {"n": 0}}, {"label": "4h", "timeframe": "4h", "set_body": {"n": 1}},
    {"label": "Entry", "timeframe": "1h", "set_body": {"n": 2}}]}


def _shares(monkeypatch):
    monkeypatch.setattr(fr, "stage_doc", lambda f, s: s["set_body"])
    store = Store()
    store.saved["AAPL"] = (1, fn.CoinState.new(3))
    ev, checked = _evaluate({n: {"AAPL": "yes"} for n in range(3)})
    return store, ev, checked


def test_later_stages_at_a_close_wait_with_the_daily_one(monkeypatch):
    """25 Dec 2026 (review): the 4-hour stage took the 16:00 close with yesterday's daily answers, so a share that passed
    when the night's prices came was not checked on 4 hours until the next day."""
    store, ev, checked = _shares(monkeypatch)
    ready = []
    ev.waits = lambda doc, cutoff: doc["n"] == 0 and not ready
    fr.run_funnel(store, SHARES, store.universe("equity"), ev, now=pd.Timestamp("2026-12-22 21:10", tz="UTC"))
    assert checked == {} and store.runs == {}
    ready.append(True)
    fr.run_funnel(store, SHARES, store.universe("equity"), ev, now=pd.Timestamp("2026-12-22 23:10", tz="UTC"))
    assert sorted(checked) == [0, 1, 2]                            # all at that evening's close


def test_a_stage_waiting_for_prices_does_not_hold_the_next_session(monkeypatch):
    store, ev, checked = _shares(monkeypatch)
    fr.run_funnel(store, SHARES, store.universe("equity"), ev, now=pd.Timestamp("2026-12-22 23:10", tz="UTC"))
    checked.clear()
    ev.waits = lambda doc, cutoff: doc["n"] == 0                   # the next night's prices never came... yet
    fr.run_funnel(store, SHARES, store.universe("equity"), ev, now=pd.Timestamp("2026-12-23 16:10", tz="UTC"))
    assert 0 not in checked and checked


def test_prices_that_cannot_be_read_and_a_bad_set_fail_only_their_stage(monkeypatch):
    store, ev, _checked = _shares(monkeypatch)
    out = fr.run_funnel(store, SHARES, store.universe("equity"), lambda *_: 1 / 0, now=pd.Timestamp("2026-12-22 23:10", tz="UTC"))
    assert out["failed"] == 1 and [r["status"] for r in store.runs.values()] == ["failed"]
    store, ev, checked = _shares(monkeypatch)                      # already on 4 hours: its later stages wait too
    fr.run_funnel(store, SHARES, store.universe("equity"), ev, now=pd.Timestamp("2026-12-21 23:10", tz="UTC"))
    before = len(store.runs)
    broken = lambda doc, *a: 1 / 0 if doc["n"] == 0 else ev(doc, *a)                         # noqa: E731
    fr.run_funnel(store, SHARES, store.universe("equity"), broken, now=pd.Timestamp("2026-12-22 23:10", tz="UTC"))
    assert len(store.runs) == before + 1
    store, ev, _checked = _shares(monkeypatch)
    ev.waits = lambda doc, cutoff: False
    monkeypatch.setattr(fr, "stage_doc", lambda f, s: 1 / 0)
    out = fr.run_funnel(store, SHARES, store.universe("equity"), ev, now=pd.Timestamp("2026-12-22 23:10", tz="UTC"))
    assert out["failed"] == 1


class Retrying(Store):
    """Claims as the database does: a failed close can be taken again."""
    def claim(self, fid, stage, cutoff, started, **kw):
        key = (fid, stage, cutoff)
        if key in self.runs and self.runs[key].get("status") != "failed":
            return None
        self.runs.setdefault(key, {})
        return key

    def tries(self, run_id, version):
        a = self.runs[run_id].get("answers") or {}
        return a.get("tries", 0) if a.get("version") == version else 0


def _with_missing(answers, down):
    ev, checked = _evaluate(answers)

    def evaluate(doc, assets, cutoff):
        return [{**r, "answer": "unknown", "reason": "Not evaluated: provider down"} if r["id"] in down.get(doc["n"], ()) else r
                for r in ev(doc, assets, cutoff)]
    return evaluate, checked


def _two(tf2="1D"):
    stages = [{**STAGES[0], "timeframe": "1D"}, {**STAGES[1], "timeframe": tf2}]
    return {**FUNNEL, "stages": stages}, stages[0]["set_body"]["n"], stages[1]["set_body"]["n"]


def _pass(store, f, ev, minutes):
    return fr.run_funnel(store, f, UNIVERSE, ev, pd.Timestamp("2026-11-10 00:20", tz="UTC") + pd.Timedelta(minutes=minutes), log=lambda *_: None)


def test_an_asset_without_prices_is_asked_again_and_then_meets_the_next_stage():
    """1 Jan 2027: the close was marked done, so the asset lost the day; and the next stage had run without it."""
    store, (f, a, b), yes = Retrying(), _two(), {"bitcoin": "yes", "solana": "yes"}
    down = {a: {"solana"}}
    ev, checked = _with_missing({a: yes, b: yes}, down)
    _pass(store, f, ev, 0)
    assert checked[b] == ["bitcoin"] and store.saved["solana"][1].stages[0].answer is None         # the others don't wait for it
    assert fr.partial(store.runs[next(iter(store.runs))]) == 1
    down.clear()
    _pass(store, f, ev, 30)
    assert all(s.held for s in store.saved["solana"][1].stages) and checked[b] == ["bitcoin", "solana"]
    assert not store.notes                                                   # its first answer, late, belongs to the silent first pass
    n = len(checked[a])
    _pass(store, f, ev, 60)
    assert len(checked[a]) == n


def test_after_three_tries_it_is_unknown():
    store, (f, a, b) = Retrying(), _two()
    ev, checked = _with_missing({a: {"bitcoin": "yes"}, b: {}}, {a: {"solana"}})
    for i in range(4):
        _pass(store, f, ev, 30 * i)
    assert checked[a].count("solana") == 3 and store.saved["solana"][1].stages[0].answer == "unknown"
    assert [r["status"] for r in store.runs.values()] == ["ok", "ok"]


def test_a_fast_stage_never_asks_again():
    """An hourly stage has a new close at every pass: asking again would leave it without an answer for ever (code review, 1 Jan 2027)."""
    store, (f, a, b) = Retrying(), _two("1h")
    ev, _ = _with_missing({a: {"bitcoin": "yes", "solana": "yes"}, b: {"bitcoin": "yes"}}, {b: {"solana"}})
    _pass(store, f, ev, 0)
    assert store.saved["solana"][1].stages[1].answer == "unknown" and all(r["status"] == "ok" for r in store.runs.values())


def test_a_candidate_found_on_a_later_try_is_alerted_once_the_funnel_is_running():
    store, (f, a, b), yes = Retrying(), _two(), {"bitcoin": "yes"}
    down = {}
    ans = {a: dict(yes), b: dict(yes)}
    ev, checked = _with_missing(ans, down)
    _pass(store, f, ev, 0)
    day = 24 * 60
    ans[a]["solana"] = ans[b]["solana"] = "yes"
    down[a] = {"solana"}
    _pass(store, f, ev, day)
    assert not store.notes
    down.clear()
    _pass(store, f, ev, day + 30)
    assert len(store.notes) == 1 and "SOL" in store.notes[0]["message"].upper()


def test_a_first_look_that_ends_late_stays_silent_even_when_only_its_second_stage_was_missing():
    for old in (False, True):                                                # a new funnel, and one edited since
        store, (f, a, b), yes = Retrying(), _two(), {"bitcoin": "yes", "solana": "yes"}
        down = {}
        ev, _ = _with_missing({a: yes, b: {} if old else yes}, down)
        if old:
            _pass(store, {**f, "stages_version": 7}, ev, -3 * 24 * 60)
            ev, _ = _with_missing({a: yes, b: yes}, down)
        down[b] = {"solana"}
        _pass(store, f, ev, 0)
        down.clear()
        _pass(store, f, ev, 30)
        assert all(s.held for s in store.saved["solana"][1].stages) and not store.notes, old


def test_an_asset_let_through_late_is_checked_even_if_the_job_stops_in_between():
    """What is still to be checked is read from each asset's own saved answers, so nothing is lost between passes."""
    store, (f, a, b), yes = Retrying(), _two(), {"bitcoin": "yes", "solana": "yes"}
    down = {a: {"solana"}}
    ev, checked = _with_missing({a: yes, b: yes}, down)
    now = pd.Timestamp("2026-11-10 00:20", tz="UTC")
    _pass(store, f, ev, 0)
    down.clear()
    stages = iter([False, True])
    fr.run_funnel(store, f, UNIVERSE, ev, now + pd.Timedelta(minutes=30), log=lambda *_: None, out_of_time=lambda: next(stages))   # stops after stage 1
    assert checked[b] == ["bitcoin"]

    def broken(doc, assets, cutoff):
        raise RuntimeError("down")
    fr.run_funnel(store, f, UNIVERSE, broken, now + pd.Timedelta(minutes=60), log=lambda *_: None)
    _pass(store, f, ev, 90)
    assert checked[b] == ["bitcoin", "solana"] and all(s.held for s in store.saved["solana"][1].stages)
    _pass(store, f, ev, 120)
    assert checked[b] == ["bitcoin", "solana"]


def test_a_member_who_asked_for_first_run_alerts_gets_the_late_one_too():
    store, (f, a, b), yes = Retrying(), _two(), {"bitcoin": "yes", "solana": "yes"}
    f = {**f, "alerts": {"in_app": True, "first_matches": True}}
    down = {b: {"solana"}}
    ev, _ = _with_missing({a: yes, b: yes}, down)
    _pass(store, f, ev, 0)
    assert len(store.notes) == 1
    down.clear()
    _pass(store, f, ev, 30)
    assert len(store.notes) == 2
    _pass(store, f, ev, 60)
    assert len(store.notes) == 2


def test_a_first_pass_that_breaks_off_stays_silent_when_it_is_finished():
    store, (f, a, b), yes = Retrying(), _two(), {"bitcoin": "yes", "solana": "yes"}
    ev, _ = _with_missing({a: yes, b: yes}, {})
    real = store.claim

    def claim(funnel, stage, *rest, **kw):
        if stage == 1:
            raise RuntimeError("database away")
        return real(funnel, stage, *rest, **kw)
    store.claim = claim
    with pytest.raises(RuntimeError):
        _pass(store, f, ev, 0)
    store.claim = real
    _pass(store, f, ev, 30)
    assert all(s.held for s in store.saved["solana"][1].stages) and not store.notes
