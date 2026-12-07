import portfolio_daily as pd_


def pos(**k):
    base = {"asset_key": "Crypto|bitcoin", "platform": "binance", "direction": "long", "opened_at": "2026-12-01T10:00:00Z",
            "closed_at": None, "entry_price": 100.0, "invested_usd": 500.0, "leverage": 1}
    return {**base, **k}


def test_value_of_long_short_and_leverage():
    assert pd_.value_of(pos(), 110) == 550
    assert round(pd_.value_of(pos(direction="short"), 110), 6) == 450
    assert round(pd_.value_of(pos(leverage=2), 90), 6) == 400
    assert pd_.value_of(pos(leverage=10), 80) == 0          # never below nothing
    assert pd_.value_of(pos(), None) == 500                  # no price: what was paid


def test_days_count_what_was_held_at_each_close():
    ps = [pos(), pos(asset_key="Stock|AAPL", platform="etoro", opened_at="2026-12-02T15:00:00Z",
                     closed_at="2026-12-04T15:00:00Z", entry_price=200, invested_usd=200)]
    closes = {"Crypto|bitcoin": {"2026-12-01": 100, "2026-12-02": 120, "2026-12-03": 90, "2026-12-04": 100},
              "Stock|AAPL": {"2026-12-02": 210, "2026-12-03": 220}}
    rows = {r["day"]: r for r in pd_.days_for(ps, closes, "2026-12-01", "2026-12-05")}
    assert rows["2026-12-01"]["value_usd"] == 500 and rows["2026-12-01"]["positions"] == 1
    assert rows["2026-12-02"]["value_usd"] == 600 + 210 and rows["2026-12-02"]["paid_usd"] == 700
    assert rows["2026-12-03"]["by_platform"] == {"binance": 450, "etoro": 220}
    assert rows["2026-12-04"]["positions"] == 1               # closed that day: not held at its close
    assert rows["2026-12-05"]["value_usd"] == 500             # the last close carried over (within 5 days)
    assert rows["2026-12-03"]["by_asset"]["Stock|AAPL"] == {"v": 220, "p": 200}
