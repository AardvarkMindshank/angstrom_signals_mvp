"""Saving a market change before the database update (sql/2027-01-27_funnel_save_market.sql) warns, not 'Saved.'."""

import funnel_editor as fe
from service import funnels_page as fp


class _Q:
    def __init__(self, data):
        self.data = data

    def __getattr__(self, name):
        return lambda *a, **k: self

    def execute(self):
        return self


class _DB:
    def __init__(self, stored):
        self.stored = stored

    def rpc(self, name, args):
        return _Q(args.get("p_id"))

    def table(self, name):
        return _Q([{"market": self.stored}])


def _funnel(market):
    f = fe.template("equity", "long")
    f["id"], f["market"] = "f-1", market
    return f


def test_market_not_saved_warns(monkeypatch):
    monkeypatch.setattr(fe, "checking_now", lambda fid, msg, paused: msg)
    r = fp.save(_DB("equity"), "u", _funnel("crypto"), "en")
    assert r["status"] == "error" and "2027-01-27_funnel_save_market.sql" in r["message"]


def test_market_saved_is_fine(monkeypatch):
    monkeypatch.setattr(fe, "checking_now", lambda fid, msg, paused: msg)
    r = fp.save(_DB("crypto"), "u", _funnel("crypto"), "en")
    assert r["status"] == "ok"
