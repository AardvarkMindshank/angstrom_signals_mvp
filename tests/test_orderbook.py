"""📚 The order-book heatmap's recorder: bands in dollars around the price, and the walls nearest it."""
import time

from service import orderbook as ob


def _fresh():
    for s in ob.SYMBOLS:
        ob._books[s] = {"b": {}, "a": {}}
        ob._minutes[s].clear()


def test_a_book_is_summed_into_bands_and_the_nearest_walls_found():
    _fresh()
    bids = [[str(100 - i * 0.05), "300"] for i in range(1, 200)] + [["99.0", "5000"]]
    asks = [[str(100 + i * 0.05), "300"] for i in range(1, 200)] + [["101.0", "9000"]]
    ob._apply("BTCUSDT", bids, asks)
    pic = ob._bands("BTCUSDT")
    assert pic and abs(pic["mid"] - 100.0) < 0.1
    assert all(float(k) < 100.05 for k in pic["bids"]) and all(float(k) > 99.95 for k in pic["asks"])
    ob._minutes["BTCUSDT"].append(pic)
    out = ob.heat("Crypto|bitcoin")
    assert out["available"] and out["pictures"]
    walls = out["walls"]
    assert abs(walls["below"]["price"] - 99.0) < 0.06 and abs(walls["above"]["price"] - 101.0) < 0.06
    at, mid, step, bands = out["pictures"][-1]
    assert any(i < 0 for i, _ in bands) and any(i > 0 for i, _ in bands)


def test_an_order_taken_away_leaves_the_book():
    _fresh()
    ob._apply("ETHUSDT", [["10", "1"]], [["11", "1"]])
    ob._apply("ETHUSDT", [["10", "0"]], [])
    assert 10.0 not in ob._books["ETHUSDT"]["b"]


def test_only_the_two_coins_have_a_heatmap():
    assert ob.heat("Crypto|solana") == {"available": False}
    assert time.time() > 0
