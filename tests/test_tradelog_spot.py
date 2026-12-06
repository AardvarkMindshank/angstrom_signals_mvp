"""Trade Log for Coinbase and Binance: first-in-first-out pairing, holdings, signing, and Convert parsing."""
import time

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

import tradelog_spot as sp


def fill(i, side, qty, price, at, asset="BTC", fee=0.0):
    return {"id": i, "asset": asset, "side": side, "qty": qty, "price_usd": price, "fee_usd": fee, "at": at}


def test_fifo_pairs_sells_with_the_oldest_buys():
    trips, lots = sp.pair_trades("coinbase", [
        fill("b1", "buy", 1.0, 100, "2026-01-01T00:00:00+00:00"),
        fill("b2", "buy", 1.0, 200, "2026-02-01T00:00:00+00:00"),
        fill("s1", "sell", 1.5, 300, "2026-03-01T00:00:00+00:00", fee=3),
    ])
    assert len(trips) == 1
    t = trips[0]
    assert t["units"] == 1.5 and t["opened_at"].startswith("2026-01-01")
    assert t["invested_usd"] == 200.0                     # 1 × 100 + 0.5 × 200
    assert t["net_result_usd"] == 450 - 3 - 200
    assert t["position_id"] == "coinbase:s1" and t["direction"] == "long"
    assert abs(sum(x["qty"] for x in lots["BTC"]) - 0.5) < 1e-9


def test_a_sell_of_coins_bought_elsewhere_counts_only_what_was_bought_here():
    trips, lots = sp.pair_trades("binance", [
        fill("b1", "buy", 1.0, 100, "2026-01-01T00:00:00+00:00"),
        fill("s1", "sell", 3.0, 150, "2026-01-05T00:00:00+00:00"),
    ])
    assert trips[0]["units"] == 1.0 and trips[0]["net_result_usd"] == 50.0
    assert lots["BTC"] == []
    assert sp.pair_trades("binance", [fill("s", "sell", 1, 10, "2026-01-01T00:00:00+00:00")])[0] == []


class P:
    def now(self, asset):
        return {"BTC": 50000.0, "DOGE": 0.1}.get(asset)


def test_holdings_value_and_cash():
    lots = {"BTC": [{"qty": 0.1, "cost": 4000.0, "at": "2026-01-01T00:00:00+00:00"}]}
    rows, cash = sp.open_rows("coinbase", {"BTC": 0.1, "USDC": 250.5, "DOGE": 5}, lots, P())
    assert cash == 250.5
    assert [r["symbol"] for r in rows] == ["BTC"]          # 5 DOGE is under a dollar
    assert rows[0]["value_usd"] == 5000.0 and rows[0]["pnl_usd"] == 1000.0 and rows[0]["entry_price"] == 40000.0


def test_binance_signature_is_hmac_of_the_query():
    q = sp.binance_signed({"api_secret": "s3cret"}, {"symbol": "BTCUSDT"})
    assert q.startswith("symbol=BTCUSDT&timestamp=") and "&recvWindow=60000&signature=" in q
    import hashlib
    import hmac
    body, sig = q.split("&signature=")
    assert sig == hmac.new(b"s3cret", body.encode(), hashlib.sha256).hexdigest()


def test_coinbase_token_is_a_short_lived_es256_jwt():
    key = ec.generate_private_key(ec.SECP256R1())
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                            serialization.NoEncryption()).decode()
    name = "organizations/x/apiKeys/y"
    tok = sp.coinbase_token({"api_key": name, "api_secret": pem}, "GET", "/api/v3/brokerage/accounts")
    claims = jwt.decode(tok, key.public_key(), algorithms=["ES256"], options={"verify_aud": False})
    assert claims["sub"] == name and claims["iss"] == "cdp"
    assert claims["uri"] == "GET api.coinbase.com/api/v3/brokerage/accounts"
    assert claims["exp"] - claims["nbf"] == 120 and abs(claims["nbf"] - time.time()) < 5
    assert jwt.get_unverified_header(tok)["kid"] == name
    with pytest.raises(sp.SpotError):
        sp.coinbase_token({"api_key": name}, "GET", "/x")


def test_binance_symbols_to_check_uses_listed_pairs_only():
    pairs = {"SOLUSDT": ("SOL", "USDT"), "SOLBTC": ("SOL", "BTC"), "PEPEUSDT": ("PEPE", "USDT")}
    got = sp.binance_symbols_to_check({"SOL": 2, "USDT": 10}, {"PEPE"}, {"XYZ"}, pairs)
    assert got == ["SOLUSDT", "SOLBTC", "PEPEUSDT"]


def test_converts_become_a_sell_and_a_buy(monkeypatch):
    class Pr:
        def usd(self, asset, at):
            return {"SOL": 100.0, "BTC": 50000.0}.get(asset, 1.0 if asset in sp.STABLE else None)

    def fake_get(session, keys, path, params):
        return {"list": [
            {"orderId": 1, "orderStatus": "SUCCESS", "fromAsset": "USDT", "fromAmount": "200", "toAsset": "SOL",
             "toAmount": "2", "createTime": 1767225600000},
            {"orderId": 2, "orderStatus": "SUCCESS", "fromAsset": "SOL", "fromAmount": "1", "toAsset": "BTC",
             "toAmount": "0.002", "createTime": 1767312000000},
        ]}
    monkeypatch.setattr(sp, "_binance_get", fake_get)
    from datetime import datetime, timezone
    got = sp.binance_converts(None, {}, Pr(), datetime(2025, 12, 20, tzinfo=timezone.utc),
                              datetime(2026, 1, 10, tzinfo=timezone.utc), time.monotonic() + 30)
    sides = sorted((f["asset"], f["side"], round(f["price_usd"], 2)) for f in got)
    assert sides == [("BTC", "buy", 50000.0), ("SOL", "buy", 100.0), ("SOL", "sell", 100.0)]


def test_last_ids_and_merge():
    fills = [{"id": "SOLUSDT-5", "at": "a"}, {"id": "SOLUSDT-9", "at": "b"}, {"id": "cv1s", "at": "c"}]
    assert sp.last_ids(fills) == {"SOLUSDT": 9}
    assert len(sp.merge({"fills": fills}, [{"id": "SOLUSDT-9", "at": "b"}, {"id": "X-1", "at": "d"}])) == 4


def test_relay_needs_the_token_and_a_read_only_address(monkeypatch):
    fastapi = pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    monkeypatch.setenv("BINANCE_RELAY_TOKEN", "tok")
    from service import app as svc
    c = TestClient(svc.app)
    body = {"path": "/api/v3/account", "query": "timestamp=1&signature=ab", "api_key": "k"}
    assert c.post("/relay/binance", json=body).status_code == 403
    assert c.post("/relay/binance", json=body, headers={"X-Relay-Token": "nope"}).status_code == 403
    bad = {**body, "path": "/api/v3/order"}
    assert c.post("/relay/binance", json=bad, headers={"X-Relay-Token": "tok"}).status_code == 400


# ---- Kraken (7 Dec 2026) ----------------------------------------------------------------------------------------

def test_kraken_sign_matches_krakens_documented_example():
    secret = "kQH5HW/8p1uGOVjbgWA7FunAmGO8lsSUXNsu3eow76sz84Q18fWxnyRzBHCd3pd5nE9qa99HAZtuZuj6F1huXg=="
    body = "nonce=1616492376594&ordertype=limit&pair=XBTUSD&price=37500&type=buy&volume=1.25"
    assert sp.kraken_sign(secret, "/0/private/AddOrder", "1616492376594", body) == \
        "4/dpxb3iT4tp/ZCVEwSnEsLxx0bqyhLpdfOpc6fn7OR8+UClSV5n9E6aSS8MPtnRfp32bAb0nmbRn6H8ndwLUQ=="


def test_kraken_asset_names():
    assert [sp.kraken_asset(x) for x in ["XXBT", "XBT.F", "ZUSD", "SOL.S", "USDT", "XXDG", "ETH2.S"]] == \
        ["BTC", "BTC", "USD", "SOL", "USDT", "DOGE", "ETH"]


class _KR:
    def __init__(self, body):
        self._b = body
        self.status_code = 200

    def json(self):
        return self._b

    def raise_for_status(self):
        pass


class _KrakenSession:
    def get(self, url, timeout=None):
        return _KR({"error": [], "result": {"XXBTZUSD": {"altname": "XBTUSD", "wsname": "XBT/USD", "base": "XXBT", "quote": "ZUSD"}}})

    def post(self, url, data=None, timeout=None, headers=None):
        assert headers["API-Key"] == "k" and headers["API-Sign"]
        if url.endswith("/TradesHistory"):
            return _KR({"error": [], "result": {"count": 1, "trades": {"T1": {"pair": "XXBTZUSD", "time": 1733400000.5,
                                                                              "type": "buy", "price": "97000", "vol": "0.01", "fee": "2.5"}}}})
        return _KR({"error": [], "result": {"XXBT": "0.01", "ZUSD": "15.5", "XBT.F": "0.002"}})


class _P:
    def usd(self, asset, when):
        return 1.0 if asset == "USD" else None


def test_kraken_fills_and_balances():
    keys = {"api_key": "k", "api_secret": "a2V5"}
    fills = sp.kraken_fills(_KrakenSession(), keys, None, _P())
    assert fills == [{"id": "T1", "asset": "BTC", "side": "buy", "qty": 0.01, "price_usd": 97000.0, "fee_usd": 2.5,
                      "at": fills[0]["at"]}]
    bal = sp.kraken_balances(_KrakenSession(), keys)
    assert round(bal["BTC"], 6) == 0.012 and bal["USD"] == 15.5


def test_kraken_permission_error_is_plain_words():
    class S(_KrakenSession):
        def post(self, url, data=None, timeout=None, headers=None):
            return _KR({"error": ["EGeneral:Permission denied"], "result": {}})
    import pytest
    with pytest.raises(sp.SpotError, match="Query Funds"):
        sp.kraken_balances(S(), {"api_key": "k", "api_secret": "a2V5"})
