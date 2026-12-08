"""The website's What's new page is made from releases/releases.json: it must match (run python3 whats_new_page.py)."""
import json
from pathlib import Path

import whats_new_page

ROOT = Path(__file__).resolve().parent.parent


def test_page_matches_release_notes():
    data = json.loads((ROOT / "releases" / "releases.json").read_text())
    built = whats_new_page.page(data)
    assert (ROOT / "website" / "whats-new.html").read_text() == built, "run: python3 whats_new_page.py"
    assert "internal" not in built.lower() or "Beta follow-ups" not in built
    assert built.count("<details") == len(data["releases"]) + 1 and built.count(" open>") == 1
