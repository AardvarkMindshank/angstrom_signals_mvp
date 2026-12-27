"""Commodities and Forex phase 2: the drivers worked out from public data (cf_drivers.py)."""
from datetime import date, timedelta

import cf_drivers as cd


def _weeks(nets, start=date(2024, 1, 2)):
    return [{"date": (start + timedelta(weeks=i)).isoformat(), "long": 100 + max(n, 0), "short": 100 + max(-n, 0), "name": "GOLD"}
            for i, n in enumerate(nets)]


def test_positioning_reads_net_against_three_years_and_flips_for_inverted_pairs():
    rows = _weeks(list(range(-50, 50)) + [60, 70, 80])
    p = cd.positioning(rows)
    assert p["percentile"] == 100 and p["reading"] == 100 and p["rising"] and p["streak"] >= 3
    assert len(p["weeks"]) == 12 and p["weeks"][-1]["net"] == 80
    q = cd.positioning(rows, sign=-1)
    assert q["net"] == -80 and q["reading"] < -90
    assert cd.positioning(rows[:10]) is None                  # under half a year: no card


def test_rate_gap_and_its_three_month_change():
    us = [(f"2026-{m:02d}-01", 4.0 - 0.1 * m) for m in range(1, 11)]
    jp = [(f"2026-{m:02d}-01", 0.5 + 0.02 * m) for m in range(1, 11)]
    g = cd.rate_gap(us, jp)
    assert g["gap"] == round(3.0 - 0.7, 2) and g["change_3m"] == round(-0.36, 2) and g["reading"] == -36


def test_stocks_against_the_same_week_of_the_five_years_before():
    obs, d = [], date(2019, 1, 4)
    while d <= date(2026, 12, 4):
        obs.append((d.isoformat(), 400.0 + (40 if d.year == 2026 else 0)))
        d += timedelta(weeks=1)
    s = cd.stocks_vs_normal(obs, "crude")
    assert s["vs_normal_pct"] == 10.0 and s["reading"] == -100 and s["band"] and s["this_year"]


def test_two_reports_a_week_are_still_counted_in_weeks():
    """Since 16 Dec 2026 the CFTC reports Mondays and Wednesdays."""
    rows = _weeks(list(range(60)), start=date(2025, 10, 28))                      # Tuesdays, to 15 Dec 2026
    twice = [{**rows[-1], "date": d, "long": 100 + n} for d, n in (("2026-12-16", 61), ("2026-12-21", 62), ("2026-12-23", 63))]
    kept = [r["date"] for r in cd.one_a_week(rows + twice)]
    assert kept[-3:] == ["2026-12-08", "2026-12-16", "2026-12-23"]
    p = cd.positioning(rows + twice)
    assert p["change_week"] == 2 and p["as_of"] == "2026-12-23"


def test_stocks_are_compared_on_the_same_date_not_the_same_week_number():
    """18 Dec 2026 is in week 51; in 2021 that week ended on 24 Dec, after another week's fall."""
    obs, d = [], date(2019, 1, 4)
    while d <= date(2026, 12, 18):
        obs.append((d.isoformat(), 4000.0 - 10 * d.timetuple().tm_yday))          # the same fall every year
        d += timedelta(weeks=1)
    s = cd.stocks_vs_normal(obs, "gas")
    assert abs(s["vs_normal_pct"]) <= 0.4
    assert len(s["band"]) >= 51 and s["band"][-1]["week"] == 53 or s["band"][-1]["week"] == 52
