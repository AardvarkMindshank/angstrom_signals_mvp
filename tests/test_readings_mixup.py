"""Every asset is scored under one name; answers must not be shared between assets (25 Dec 2026)."""
import numpy as np
import pandas as pd


def test_two_shares_closing_at_one_price_keep_their_own_readings():
    """W22: every asset is scored under one name, and the engine keeps answers for 15 minutes."""
    import group_readings as gr
    from scoring import calculate_indicators
    from signal_library import engine

    n = 400
    idx = pd.date_range("2023-01-02", periods=n, freq="B")
    make = lambda c: calculate_indicators(pd.DataFrame({"open": c, "high": c * 1.01, "low": c * .99, "close": c, "volume": 1000.0}, index=idx))
    wave = np.sin(np.arange(n) / 7)
    up, down = np.linspace(50, 100, n) + wave, np.linspace(150, 100, n) + wave
    down[-1] = up[-1]
    trend = lambda f: gr.score(f, "Stock")["clusters"]["trend"]["percent"]
    engine.clear_cache()
    first = trend(make(up))
    second = trend(make(down))
    engine.clear_cache()
    assert second == trend(make(down)) and first > 0 > second
