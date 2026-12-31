"""🔔 Price alerts (20 Dec 2026): only what happened since the last check counts; a share that opens past the level
says so; once-then-off and repeat re-arming; a big move at most once a day."""
import pandas as pd

import price_alerts as pa


def bar(day="2026-12-21", o=100.0, h=101.0, l=99.0, c=100.5, prev=100.0, atr=2.0):
    return {"day": day, "open": o, "high": h, "low": l, "close": c, "prev_close": prev, "atr": atr}


def lvl(level, direction, **kw):
    return {"kind": "level", "level": level, "direction": direction, "symbol": "XYZ", "armed": True, **kw}


def test_a_new_alert_starts_from_now_not_from_earlier_today():
    # today's high already passed 101 before the alert was set: not an alert
    upd, text = pa.evaluate(lvl(100.8, "up"), bar(h=101.5, c=100.5), shares=False)
    assert text is None and upd["bar_high"] == 101.5


def test_a_spike_between_two_checks_counts():
    a = lvl(102, "up", bar_day="2026-12-21", bar_high=101.0, bar_low=99.0)
    upd, text = pa.evaluate(a, bar(h=102.3, c=101.2), shares=False)
    assert text and "reached $102.00" in text and upd["active"] is False


def test_an_old_high_doesnt_fire_again():
    a = lvl(102, "up", bar_day="2026-12-21", bar_high=101.0, bar_low=99.0)
    assert pa.evaluate(a, bar(h=101.0), shares=False)[1] is None


def test_a_share_that_opens_past_the_level_says_opened():
    a = lvl(95, "down", bar_day="2026-12-20", bar_high=101.0, bar_low=98.0)
    _, text = pa.evaluate(a, bar(day="2026-12-21", o=93.0, h=94.0, l=92.5, c=93.5), shares=True)
    assert text.startswith("XYZ opened below $95.00")


def test_crypto_never_says_opened():
    a = lvl(95, "down", bar_day="2026-12-20", bar_high=101.0, bar_low=98.0)
    _, text = pa.evaluate(a, bar(day="2026-12-21", o=93.0, h=94.0, l=92.5, c=93.5), shares=False)
    assert "fell to $95.00" in text


def test_repeat_waits_for_half_a_range_back():
    a = lvl(102, "up", repeat=True, armed=False, bar_day="2026-12-21", bar_high=102.5, bar_low=99.0)
    upd, text = pa.evaluate(a, bar(h=102.5, c=101.5, atr=2.0), shares=False)   # only 0.5 back: still waiting
    assert text is None and "armed" not in upd
    upd, text = pa.evaluate(a, bar(h=102.5, l=100.5, c=100.9, atr=2.0), shares=False)   # 1.1 back: armed again
    assert text is None and upd["armed"] is True and upd["bar_high"] == 100.9


def test_repeat_stays_on_after_firing():
    a = lvl(102, "up", repeat=True, bar_day="2026-12-21", bar_high=101.0, bar_low=99.0)
    upd, text = pa.evaluate(a, bar(h=102.2), shares=False)
    assert text and upd["armed"] is False and "active" not in upd


def test_the_note_is_in_the_message():
    a = lvl(102, "up", note="take half off", bar_day="2026-12-21", bar_high=101.0, bar_low=99.0)
    assert pa.evaluate(a, bar(h=102.2), shares=False)[1].endswith("Your note: take half off")


def test_big_move_once_a_day():
    a = {"kind": "move", "move_pct": 5, "symbol": "XYZ", "asset_key": "Stock|XYZ"}
    _, text = pa.evaluate(a, bar(l=94.0, c=94.0, prev=100.0), shares=False)
    assert text.startswith("XYZ moved down 6.0% since the previous close")
    upd, _ = pa.evaluate(a, bar(l=94.0, c=94.0, prev=100.0), shares=False)
    _, again = pa.evaluate({**a, **upd}, bar(l=93.0, c=93.0, prev=100.0), shares=False)
    assert again is None and upd["fired_day"] == "2026-12-21"     # same candle, even hours later on a new UTC day


def test_a_big_move_that_faded_still_counts():
    a = {"kind": "move", "move_pct": 5, "symbol": "BTC", "asset_key": "Crypto|bitcoin"}
    _, text = pa.evaluate(a, bar(h=100.5, l=92.0, c=97.0, prev=100.0), shares=False)
    assert "moved down 8.0% since 00:00 UTC" in text and "-3.0%" in text


def test_rearming_starts_the_day_afresh():
    a = lvl(100, "up", repeat=True, armed=False, bar_day="2026-12-21", bar_high=102.0, bar_low=97.0)
    upd, _ = pa.evaluate(a, bar(h=102.0, l=97.0, c=98.0, atr=2.0), shares=False)
    assert upd["armed"] is True and upd["bar_high"] == 98.0
    upd2, text = pa.evaluate({**a, **upd}, bar(h=101.0, l=97.0, c=100.8), shares=False)   # crosses again the same day
    assert text and "reached $100.00" in text


def test_first_check_already_past_says_above():
    _, text = pa.evaluate(lvl(100, "up"), bar(h=101.0, c=100.6), shares=False)
    assert text.startswith("XYZ is above your level of $100.00")


def test_bar_from_frame():
    f = pd.DataFrame({"open": [10, 11, 12], "high": [11, 12, 13], "low": [9, 10, 11], "close": [10.5, 11.5, 12.5]},
                     index=pd.to_datetime(["2026-12-19", "2026-12-20", "2026-12-21"]))
    b = pa._bar(f)
    assert b["day"] == "2026-12-21" and b["prev_close"] == 11.5 and b["atr"] and b["atr"] > 0


def test_catalog_of():
    got = pa.catalog_of([{"asset_key": "Crypto|bitcoin", "symbol": "BTC"}, {"asset_key": "Stock|NVDA", "symbol": "NVDA"},
                         {"asset_key": "bad"}])
    assert got == {("Crypto", "bitcoin"): "BTC", ("Stock", "NVDA"): "NVDA"}


class _Q:
    def __init__(self, db, table):
        self.db, self.table, self.op, self.vals, self.eqs = db, table, None, None, []

    def update(self, vals):
        self.op, self.vals = "update", vals
        return self

    def insert(self, vals):
        self.op, self.vals = "insert", vals
        return self

    def eq(self, k, v):
        self.eqs.append((k, v))
        return self

    def execute(self):
        self.db.log.append((self.table, self.op, self.vals, self.eqs))
        return type("R", (), {"data": [self.vals]})()


class _DB:
    def __init__(self):
        self.log = []

    def table(self, name):
        return _Q(self, name)


def test_run_saves_state_then_notifies():
    """The worker's pass end to end (a wrong import name failed live on 20 Dec 2026)."""
    f = pd.DataFrame({"open": [100, 101], "high": [101, 103], "low": [99, 100], "close": [100.5, 102.5]},
                     index=pd.to_datetime(["2026-12-20", "2026-12-21"]))
    db = _DB()
    alert = {"id": 7, "user_id": "u1", "asset_key": "Crypto|bitcoin", "symbol": "BTC", "kind": "level", "level": 102.0,
             "direction": "up", "armed": True, "bar_day": "2026-12-21", "bar_high": 101.0, "bar_low": 100.0,
             "updated_at": "2026-12-21T01:00:00+00:00"}
    out = pa.run(db, [alert], {("Crypto", "bitcoin"): f})
    assert out == {"checked": 1, "fired": 1, "no_prices": 0}
    assert [x[:2] for x in db.log] == [("price_alerts", "update"), ("user_notifications", "insert")]
    assert ("updated_at", alert["updated_at"]) in db.log[0][3] and db.log[1][2]["alert_type"] == "price"


def test_a_price_of_zero_never_fires_an_alert():
    """31 Dec 2026: gold's newest candle came with 0 for its open, high and low."""
    import pandas as pd

    import price_alerts as p

    f = pd.DataFrame({"open": 3500.0, "high": 3550.0, "low": 3450.0, "close": 3520.0}, index=pd.date_range("2026-12-10", periods=22))
    f.iloc[-1] = [0, 0, 0, 3594]
    b = p._bar(f)
    assert (b["low"], b["high"], b["close"]) == (3594, 3594, 3594) and b["atr"] < 110
    level = {"kind": "level", "level": 3000, "direction": "down", "symbol": "XAU", "bar_day": "2026-12-30", "bar_low": 3450, "bar_high": 3550, "armed": True}
    assert p.evaluate(level, b, False)[1] is None
    assert p.evaluate({"kind": "move", "move_pct": 5, "symbol": "XAU", "asset_key": "Stock|GC=F"}, b, False)[1] is None
