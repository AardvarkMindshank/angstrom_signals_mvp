"""ADS ratio changes the price source missed, the known gap they left, and price-health emails told once (9 Dec 2026)."""
from datetime import datetime, timezone

import pandas as pd

import data_fetchers as df_
import price_health as ph


def _bars(closes, start="2026-11-27"):
    idx = pd.bdate_range(start, periods=len(closes), tz="America/New_York")
    return pd.DataFrame({"open": closes, "high": closes, "low": closes, "close": closes, "volume": [2500.0] * len(closes)}, index=idx)


def test_unadjusted_history_is_restated_in_new_shares():
    raw = _bars([0.12, 0.12, 0.13, 0.13, 0.12, 2.55, 2.5, 2.4])       # 27 Nov .. 4 Dec is the 6th business day
    got = df_.adjust_share_changes("CAN", raw)
    assert abs(got["close"].iloc[0] - 3.0) < 1e-9 and got["close"].iloc[-1] == 2.4
    assert got["volume"].iloc[0] == 100.0 and got["volume"].iloc[-1] == 2500.0


def test_already_adjusted_history_is_left_alone():
    raw = _bars([3.0, 3.0, 3.2, 3.1, 3.0, 2.55, 2.5, 2.4])
    assert df_.adjust_share_changes("CAN", raw).equals(raw)
    assert df_.adjust_share_changes("AAPL", raw) is raw


def test_known_gap_is_not_reported():
    days = [d.date().isoformat() for d in pd.bdate_range("2026-11-09", "2026-12-08") if d.date().isoformat() not in ("2026-11-26", "2026-12-02", "2026-12-03")]
    row = {"asset_key": "Stock|CAN", "kind": "Stock", "days": days, "as_of": "2026-12-08",
           "prices_updated_at": "2026-12-09T02:00:00+00:00"}
    assert ph.check(row, datetime(2026, 12, 9, 3, 0, tzinfo=timezone.utc)) == []
    assert ph.check({**row, "asset_key": "Stock|XYZ"}, datetime(2026, 12, 9, 3, 0, tzinfo=timezone.utc)) == ["missing 2026-12-02, 2026-12-03"]


def test_problems_already_told_are_not_told_again():
    report = {"problems": [{"asset_key": "Stock|CAN", "issues": ["missing 2026-12-02"]},
                           {"asset_key": "Stock|NEW", "issues": ["missing 2026-12-08"]}]}
    seen = {("Stock|CAN", "missing 2026-12-02")}
    assert [p["asset_key"] for p in ph.only_new(report, seen)["problems"]] == ["Stock|NEW"]
