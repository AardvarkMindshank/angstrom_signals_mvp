"""26 Dec 2026 (fixes register H4): readings rounded to 6 decimals turned the prices of coins worth a fraction of a cent
(Shiba Inu, Pepe, Bonk, BitTorrent, Wink) into one or two figures or 0: their ATR read 0, the day's VWAP stage came back
Unknown in every funnel audit, and some readings were wrong (a flat candle that was green, a moving-average cross
that never happened). Every candle signal must read the same whether a coin costs 100 dollars or a billionth of that."""

import numpy as np
import pandas as pd
import pytest

from signal_library import DataContext, REGISTRY, SignalRef, engine, evaluate
from signal_library.core import OK, keep
from tests.replay_helpers import full_indicators


def _frame(scale: float, n: int = 420, seed: int = 3, freq: str = "1D") -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    open_ = np.r_[close[0], close[:-1]]
    high = np.maximum(open_, close) * (1 + abs(rng.normal(0, 0.01, n)))
    low = np.minimum(open_, close) * (1 - abs(rng.normal(0, 0.01, n)))
    df = pd.DataFrame({"open": open_ * scale, "high": high * scale, "low": low * scale, "close": close * scale,
                       "volume": rng.uniform(1e6, 2e6, n)})
    df.index = pd.date_range(end=pd.Timestamp.now(tz="UTC").floor("D"), periods=n, freq=freq)
    return df


def _run(definition, frame, timeframe="1D", **params):
    engine.clear_cache()
    data = {"frame": frame.assign(forming=False), "session": None, "source": "t"}
    ctx = DataContext("crypto", "x", candle_loader=lambda *a: data, now=frame.index[-1] + pd.Timedelta(days=1))
    ref = SignalRef.make(definition, timeframe, **params)
    return evaluate([ref], ctx)[ref.instance_key]


def _close(a, b, rel=2e-4):
    return isinstance(a, (int, float)) and abs(a - b) <= rel * abs(b) + 1e-300


def _flat(value, path=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _flat(v, f"{path}.{k}")
    elif not isinstance(value, list):
        yield path, value


def test_keep_holds_six_significant_figures():
    assert keep(65000.123456789) == 65000.123457          # ordinary prices: 6 decimals, as before
    assert keep(0.0000123456789012) == 0.00001234567890    # Shiba Inu sized: 10 significant figures, not 0.000012
    assert keep(3.456789012345e-7) == 3.456789012e-7       # BitTorrent sized: not 0
    assert keep(0.0) == 0.0 and keep(-0.0000123456789012) == -0.00001234567890
    # fewer decimals are for scale-free values whose thresholds assume them (a stochastic's 20.01): kept as asked
    assert keep(12.3456789, 4) == 12.3457 and keep(20.004, 2) == 20.0 and keep(79.996, 2) == 80.0


@pytest.mark.parametrize("scale", [1e-7, 3e-9])
def test_every_candle_signal_reads_the_same_at_a_tiny_price(scale):
    big, tiny = full_indicators(_frame(1.0)), full_indicators(_frame(scale))
    compared, differ = 0, []
    for d in REGISTRY.latest():
        if tuple(d.requires) != ("candles",):
            continue
        try:
            a, b = _run(d, big), _run(d, tiny)
        except ValueError:                     # a signal with a setting that must be chosen: not a candle reading here
            continue
        if a.status != OK and b.status != OK:
            continue
        compared += 1
        if a.status != b.status:
            differ.append(f"{d.id}: {a.status} vs {b.status} {b.notes[:1]}")
            continue
        fa, fb = dict(_flat(a.value)), dict(_flat(b.value))
        for k, x in fa.items():
            y = fb.get(k)
            if (x is None) != (y is None) or (isinstance(x, (str, bool)) and x != y):
                differ.append(f"{d.id}{k}: {x!r} vs {y!r}")
            elif isinstance(x, (int, float)) and not isinstance(x, bool) and x and not (
                    _close(y, x * scale) or _close(y, x)):     # a price scales with the coin; a ratio does not
                differ.append(f"{d.id}{k}: {x!r} vs {y!r} (neither {x * scale!r} nor the same)")
    assert compared >= 20, compared
    assert not differ, differ


@pytest.mark.parametrize("scale", [1.0, 1e-7, 3e-9])
def test_day_vwap_on_a_coin_worth_a_fraction_of_a_cent(scale):
    """The funnel's 15-minute 'VWAP reclaimed / lost' stage reads distance_atr ('At VWAP'): it must exist."""
    frame = _frame(scale, n=200, freq="15min")
    r = _run(REGISTRY.get("level.avwap"), frame, "15m", anchor="day")
    assert r.status == OK, r.notes
    v = r.value
    assert v["vwap"] and v["vwap"] > 0 and v["distance_atr"] is not None and v["distance_pct"] is not None
    assert v["crossed_up_recent"] is not None and v["crossed_down_recent"] is not None
