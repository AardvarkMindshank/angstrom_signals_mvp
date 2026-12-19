"""One shared CoinGecko /global fetch with a back-off after a 429 (weekly review F9, 19 Dec 2026). No network."""

import pytest

import market_gauges as mg


class _Resp:
    def __init__(self, code, data=None, headers=None):
        self.status_code, self._data, self.headers = code, data, headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return {"data": self._data}


def _fake(monkeypatch, answers):
    calls = []

    class _S:
        def get(self, url, **_):
            calls.append(url)
            return answers.pop(0)
    monkeypatch.setattr(mg, "_session", lambda: _S())
    monkeypatch.setattr(mg, "_global_cache", {"at": 0.0, "data": None, "wait_until": 0.0})
    return calls


def test_one_fetch_serves_both_callers(monkeypatch):
    calls = _fake(monkeypatch, [_Resp(200, {"market_cap_percentage": {"btc": 55.0}})])
    assert mg.coingecko_global()["market_cap_percentage"]["btc"] == 55.0
    assert mg.coingecko_global()["market_cap_percentage"]["btc"] == 55.0
    assert len(calls) == 1


def test_a_429_stops_calls_until_the_wait_is_over(monkeypatch):
    calls = _fake(monkeypatch, [_Resp(429, headers={"Retry-After": "120"}), _Resp(200, {"x": 1})])
    with pytest.raises(RuntimeError):
        mg.coingecko_global()
    with pytest.raises(RuntimeError, match="wait"):
        mg.coingecko_global()                               # no second call during the back-off
    assert len(calls) == 1
    mg._global_cache["wait_until"] = 0.0                    # the wait is over
    assert mg.coingecko_global() == {"x": 1}
