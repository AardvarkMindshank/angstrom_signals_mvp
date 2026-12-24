"""Data review step 5: saved history plus the last few days must equal a full download, or say it can't."""
import numpy as np
import pandas as pd

import price_join as pj


def bars(n=520, end="2026-12-23", freq="B", seed=1, tz=None):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    idx = pd.date_range(end=end, periods=n, freq=freq, tz=tz)
    return pd.DataFrame({"open": close * 0.99, "high": close * 1.02, "low": close * 0.97, "close": close,
                         "volume": rng.integers(1, 9, n) * 1e6}, index=idx)


def test_joined_equals_the_full_download_day_after_day():
    full = bars(600, freq="D")
    held = full.iloc[:560].copy()
    for end in range(561, 601):
        now = full.iloc[:end].copy()
        moving = now.copy(); moving.iloc[-1, 3] *= 1.004                   # today's bar as it stood mid-session
        got, why = pj.join(held, moving.iloc[-10:])
        assert why == "" and pj.differences(got, moving) == []
        held = got
    got, _ = pj.join(held, full.iloc[-10:])                                # the finished bar replaces the moving one
    assert pj.differences(got, full) == []


def test_a_split_a_dividend_and_a_correction_ask_for_a_full_download():
    full = bars()
    for change in (0.5, 0.9973):
        moved = full.copy(); moved[["open", "high", "low", "close"]] *= change
        assert pj.join(full, moved.iloc[-8:])[1] == "a finished day changed"
    fixed = full.copy(); fixed.iloc[-5, 1] *= 1.01
    assert pj.join(full, fixed.iloc[-8:])[1] == "a finished day changed"


def test_an_old_history_a_gap_and_nothing_recent_ask_for_a_full_download():
    full = bars()
    assert pj.join(full.iloc[:-12], full.iloc[-8:])[1] == "the saved history is too old to join"
    assert pj.join(None, full.iloc[-8:])[1] == "no saved history"
    assert pj.join(full, full.iloc[:0])[1] == "nothing recent"
    lost = full.iloc[-8:].drop(full.index[-4])
    assert pj.join(full, lost)[1] == "a saved day is missing from the download"


def test_a_blank_session_is_never_kept(tmp_path):
    full = bars(tz="America/New_York")
    blank = full.copy(); blank.iloc[-1, :4] = np.nan
    pj.save(tmp_path / "p.json", {"Stock|X": blank})
    back = pj.load(tmp_path / "p.json")["Stock|X"]
    assert len(back) == len(full) - 1 and not back.isna().any().any()
    got, why = pj.join(back, full.iloc[-8:])                               # the day comes back when its prices do
    assert why == "" and pj.differences(got, full) == []


def test_a_damaged_file_starts_again(tmp_path):
    (tmp_path / "p.json").write_text("{broken")
    assert pj.load(tmp_path / "p.json") == {} and pj.load(tmp_path / "none.json") == {}


def test_the_watch_reports_a_difference_and_keeps_the_full_download():
    full, said = bars(), []
    held = full.copy(); held.iloc[100, 3] *= 1.5                           # an old saved bar is wrong: outside the overlap
    keep = pj.check_pass({"Stock|X": held, "Stock|Y": full}, {"Stock|X": full, "Stock|Y": full, "Stock|Z": full}, log=said.append)
    assert "DIFFERS: Stock|X" in said[0] and "2 joined, 1 would be downloaded in full" in said[-1] and "1 differ" in said[-1]
    assert pj.differences(keep["Stock|X"], full) == []


def test_the_watch_keeps_history_between_passes_and_never_raises(tmp_path, monkeypatch):
    full, said = bars(), []
    monkeypatch.setattr(pj, "recent_from_provider", lambda key: full.iloc[-7:])
    path = tmp_path / "h.json"
    for _ in range(2):
        pj.watch({("Stock", "AAPL"): full, ("Crypto", "bitcoin"): full}, path, said.append)
    assert "0 joined, 2 would be" in said[0] and "2 joined, 0 would be" in said[1] and "0 differ" in said[1]
    monkeypatch.setattr(pj, "recent_from_provider", lambda key: 1 / 0)
    pj.watch({("Stock", "AAPL"): full}, path, said.append)
    pj.watch({("Stock", "AAPL"): "nonsense" * 5}, path, said.append)
    assert "skipped" in said[-1]
