"""News sentiment over time for charts (sentiment_series.py) and the Pro chart's sentiment pane."""
import pandas as pd

import sentiment_series as ss


class _Q:
    def __init__(self, rows):
        self.rows, self.keys, self.since, self.lo, self.hi = rows, None, None, 0, None

    def select(self, *_a):
        return self

    def in_(self, _col, keys):
        self.keys = keys
        return self

    def gte(self, _col, since):
        self.since = since
        return self

    def order(self, *_a):
        return self

    def range(self, lo, hi):
        self.lo, self.hi = lo, hi
        return self

    def execute(self):
        rows = [r for r in self.rows if r["subject_key"] in self.keys and (self.since is None or r["recorded_at"] >= self.since)]
        rows.sort(key=lambda r: r["recorded_at"])
        return type("R", (), {"data": rows[self.lo:self.hi + 1]})()


class _Db:
    def __init__(self, rows):
        self.rows = rows

    def table(self, _name):
        return _Q(self.rows)


def test_shown_scale_and_missing():
    assert ss.shown(50) == 0 and ss.shown(75) == 50 and ss.shown(0) == -100 and ss.shown(120) == 100
    assert ss.shown(None) is None and ss.shown("x") is None and ss.shown(float("nan")) is None


def test_history_groups_by_subject_oldest_first_and_pages():
    rows = [{"subject_key": "crypto", "score": 60, "recorded_at": f"2026-11-{d:02d}T12:00:00+00:00"} for d in range(20, 10, -1)]
    rows.append({"subject_key": "Crypto|sui", "score": 40, "recorded_at": "2026-11-15T06:00:00+00:00"})
    rows.append({"subject_key": "other", "score": 90, "recorded_at": "2026-11-15T06:00:00+00:00"})
    old_page = ss.PAGE
    ss.PAGE = 3
    try:
        got = ss.history(_Db(rows), ["crypto", "Crypto|sui"])
    finally:
        ss.PAGE = old_page
    assert len(got["crypto"]) == 10 and got["crypto"][0][0] < got["crypto"][-1][0]
    assert got["crypto"][0][1] == 20.0 and got["Crypto|sui"] == [(pd.Timestamp("2026-11-15T06:00:00Z").timestamp(), -20.0)]
    assert "other" not in got


def test_history_survives_a_missing_table():
    class Broken:
        def table(self, _n):
            raise RuntimeError("no table")
    assert ss.history(Broken(), ["crypto"]) == {"crypto": []}


def test_step_values_hold_until_the_next_update():
    pts = [(100.0, 10.0), (200.0, -30.0)]
    assert ss.step_values([50, 100, 150, 200, 250], pts) == [None, 10.0, 10.0, -30.0, -30.0]
    assert ss.step_values([1, 2], []) == [None, None]


def test_pro_chart_adds_a_sentiment_pane_only_when_there_is_history():
    import service.pro_chart as pc

    index = pd.date_range("2026-11-10", periods=5, freq="D", tz="UTC")
    frame = pd.DataFrame({"close": range(5)}, index=index)
    rows = [{"subject_key": "Crypto|sui", "score": 70, "recorded_at": "2026-11-11T12:00:00+00:00"},
            {"subject_key": "crypto", "score": 40, "recorded_at": "2026-11-09T12:00:00+00:00"}]
    data = {"panes": [{"title": "SUI", "height": 400, "fixed": None}], "series": [], "guides": []}
    pc.add_sentiment(_Db(rows), data, frame, "Crypto", "sui")
    assert len(data["panes"]) == 2 and data["panes"][1]["fixed"] == [-100, 100]
    mine = next(s for s in data["series"] if s["id"] == "sent_asset")
    wide = next(s for s in data["series"] if s["id"] == "sent_market")
    # each candle shows the score known when it closed (the next candle's open)
    assert mine["values"] == [None, 40.0, 40.0, 40.0, 40.0] and wide["values"] == [-20.0] * 5
    assert mine["pane"] == wide["pane"] == 1

    empty = {"panes": [{"title": "SUI", "height": 400, "fixed": None}], "series": [], "guides": []}
    pc.add_sentiment(_Db([]), empty, frame, "Crypto", "sui")
    assert len(empty["panes"]) == 1 and not empty["series"]
