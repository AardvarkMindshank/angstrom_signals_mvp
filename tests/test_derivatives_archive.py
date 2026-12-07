import json
from datetime import date, datetime, timezone

import derivatives_archive as arc


def stamp(day: date, hour: int) -> int:
    return int(datetime(day.year, day.month, day.day, hour, tzinfo=timezone.utc).timestamp())


def record(days, oi=1_000_000.0, longs=500.0):
    t = [stamp(d, h) for d in days for h in range(24)]
    n = len(t)
    return {"status": "ok", "series": {"t": t, "price": [10.0] * n, "high": [11.0] * n, "low": [9.0] * n,
                                       "oi": [oi] * n, "ls": [1.0] * n, "funding": [0.0001] * n,
                                       "liq_long": [longs] * n, "liq_short": [100.0] * n}}


def test_finished_days_are_written_once_and_usual_follows(tmp_path):
    today = date(2026, 12, 7)
    days = [date(2026, 12, d) for d in range(1, 7)]
    records = {"Crypto|a": record(days), "Crypto|b": record(days, oi=2_000_000.0, longs=2000.0)}
    out = tmp_path / "out"
    counts = arc.save_days(records, {"2026-12-01"}, out, today=today)
    files = sorted(p.name for p in (out / "hourly").glob("*.csv.gz"))
    assert files == [f"2026-12-0{d}.csv.gz" for d in range(2, 7)]
    rows = arc.read_day(out / "hourly" / "2026-12-06.csv.gz")
    assert len(rows) == 48 and rows[0]["asset_key"] == "Crypto|a"
    usual = json.loads((out / "usual.json").read_text())
    assert counts["coins_with_usual"] == 2
    assert usual["Crypto|b"]["longs_usd_hour"] == 2000.0
    assert abs(usual["Crypto|b"]["longs_pct_oi_hour"] - 0.1) < 1e-9


def test_a_half_filled_day_waits(tmp_path):
    today = date(2026, 12, 7)
    rec = record([date(2026, 12, 6)])
    rec["series"] = {k: v[:10] for k, v in rec["series"].items()}
    counts = arc.save_days({"Crypto|a": rec}, set(), tmp_path, today=today)
    assert counts["days_written"] == 0
