import math
from datetime import date

import derivatives_archive as arc
import sweep_study


def test_a_flush_and_reclaim_is_found(tmp_path):
    t0 = 1_760_000_000 - 1_760_000_000 % 86400
    hours = 24 * 12
    rows = []
    price, oi = 100.0, 1e8
    for i in range(hours):
        t = t0 + i * 3600
        liq = 2000.0
        if i == 24 * 10:                       # the flush: a deep wick, big long liquidations, open interest down
            low, close, liq, oi = price * 0.85, price * 0.97, 400000.0, oi * 0.9
        else:
            oi *= 1.002
            low, close = price * 0.995, price * (1 + 0.001 * math.sin(i))
        if i == 24 * 10 + 1:
            close = price * 1.03 * 1.03
        rows.append(["Crypto|x", t, close, max(price, close) * 1.003, low, oi, 1.0, 0.0001, liq, 1000.0, t + 3700])
        price = close
    days = sorted({arc.day_of(r[1]) for r in rows})
    for d in days:
        arc.write_day(tmp_path / "hourly", d, [r for r in rows if arc.day_of(r[1]) == d])
    data = sweep_study.load(tmp_path / "hourly")
    ev, _ = sweep_study.events("Crypto|x", data["Crypto|x"])
    flush = [e for e in ev if e["side"] == "long" and e["t"] == t0 + 24 * 10 * 3600]
    assert flush and flush[0]["confirmed"] and flush[0]["reclaimed"]
    assert sweep_study.main([str(tmp_path / "hourly"), str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "sweep_study.md").exists()
