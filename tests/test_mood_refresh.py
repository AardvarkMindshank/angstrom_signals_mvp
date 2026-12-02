"""The Market sentiment is rewritten before each Outlook edition and reused by the video when fresh."""
import time

import shared_refresh as sr


def _setup(monkeypatch, ages):
    saved = []
    monkeypatch.setattr(sr, "sentiment_ready", lambda: True)
    monkeypatch.setattr(sr, "MACRO_MOODS", [{"key": "crypto", "label": "Crypto"}, {"key": "stock", "label": "Stocks"}])
    monkeypatch.setattr(sr, "load_market_moods", lambda db: {k: {"age": a} for k, a in ages.items()})
    monkeypatch.setattr(sr, "row_timestamp", lambda row, col: None if row is None or row["age"] is None else time.time() - row["age"] * 3600)
    monkeypatch.setattr(sr, "_save_mood", lambda db, spec, previous=None, force=False: saved.append(spec["key"]))
    return saved


def test_old_moods_are_rewritten(monkeypatch):
    saved = _setup(monkeypatch, {"crypto": 11.0, "stock": 0.5})
    assert sr.refresh_market_moods(object(), max_age_hours=1) == 1
    assert saved == ["crypto"]


def test_video_reuses_what_the_outlook_just_wrote(monkeypatch):
    saved = _setup(monkeypatch, {"crypto": 0.2, "stock": 0.2})
    assert sr.refresh_market_moods(object(), max_age_hours=2) == 0 and saved == []


def test_never_saved_or_forced(monkeypatch):
    saved = _setup(monkeypatch, {"crypto": None, "stock": 0.1})
    assert sr.refresh_market_moods(object()) == 2 and saved == ["crypto", "stock"]
