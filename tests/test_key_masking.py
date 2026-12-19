"""Stored platform keys are hidden in GitHub Actions logs (security review, 19 Dec 2026). Fake keys only."""

import tradelog_sync as ts


class _Rpc:
    def __init__(self, data):
        self.data = data

    def execute(self):
        return self


class _Db:
    def __init__(self, data):
        self._data = data

    def rpc(self, name, params):
        assert name == "tradelog_connection_keys"
        return _Rpc(self._data)


def test_keys_are_masked_in_github_actions(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    keys = ts.connection_keys(_Db({"api_key": "FAKEKEY123", "api_secret": "-----BEGIN-----\nFAKELINE2\n-----END-----"}), "c1")
    out = capsys.readouterr().out
    assert keys["api_key"] == "FAKEKEY123"
    for v in ("FAKEKEY123", "FAKELINE2", "-----BEGIN-----", "-----END-----"):
        assert f"::add-mask::{v}\n" in out


def test_no_mask_lines_outside_github_actions(monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    ts.connection_keys(_Db({"api_key": "FAKEKEY123"}), "c1")
    assert capsys.readouterr().out == ""


# ---- read-only connections refuse keys that can trade or move money -------------------------------------------------

import pytest  # noqa: E402

import tradelog_spot as sp  # noqa: E402


@pytest.mark.parametrize("answer, refused", [
    ({"enableReading": True}, None),
    ({"enableReading": True, "enableSpotAndMarginTrading": True}, "trade or move money"),
    ({"enableReading": True, "enableWithdrawals": True}, "trade or move money"),
    ({"enableReading": True, "enableFutures": True, "permitsUniversalTransfer": True}, "trade or move money"),
    ({"enableReading": True, "enableFixApiTrade": True}, "trade or move money"),           # not on any fixed list
    ({"enableReading": True, "enableSomethingNew": True}, "trade or move money"),          # added by Binance later
    ({"enableReading": True, "enableFixReadOnly": True, "ipRestrict": True}, None),
    ({}, "didn't say"),
])
def test_binance_key_permissions(monkeypatch, answer, refused):
    monkeypatch.setattr(sp, "_binance_get", lambda s, k, path, p=None: answer if path == "/sapi/v1/account/apiRestrictions" else {})
    if refused is None:
        sp.check_read_only(None, "binance", {"api_key": "FAKE", "api_secret": "FAKE"})
    else:
        with pytest.raises(sp.SpotError, match=refused if refused == "didn't say" else f"can {refused}"):
            sp.check_read_only(None, "binance", {"api_key": "FAKE", "api_secret": "FAKE"})


@pytest.mark.parametrize("answer, ok", [({"can_view": True, "can_trade": False}, True),
                                        ({"can_view": True, "can_trade": True}, False),
                                        ({"can_trade": False, "can_transfer": True}, False), ({}, False)])
def test_coinbase_key_permissions(monkeypatch, answer, ok):
    monkeypatch.setattr(sp, "_coinbase_get", lambda s, k, path, p=None: answer)
    if ok:
        sp.check_read_only(None, "coinbase", {})
    else:
        with pytest.raises(sp.SpotError):
            sp.check_read_only(None, "coinbase", {})


def test_relay_allows_the_permission_check():
    # Read the relay's list from the source: CI doesn't install the data service's own packages (fastapi).
    import ast, pathlib
    tree = ast.parse(pathlib.Path(__file__).resolve().parents[1].joinpath("service", "app.py").read_text())
    paths = next(ast.literal_eval(n.value) for n in ast.walk(tree)
                 if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "_RELAY_PATHS" for t in n.targets))
    assert "/sapi/v1/account/apiRestrictions" in paths and "/sapi/v1/account/apiRestrictions" in sp.BINANCE_PATHS
