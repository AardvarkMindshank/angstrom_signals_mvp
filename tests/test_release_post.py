"""Release posts (8 Dec 2026): the approved texts are used, X stays within 280, nothing internal leaks."""
import re

import release_post


def test_release_posts():
    rel = release_post.release("2026.12.2")
    p = release_post.texts(rel)
    assert p["long"].startswith("⚓ MarketNavi 2026.12.2 is out. Four things")
    assert len(re.sub(r"marketnavi\.ai/\S+", "x" * 23, p["x"])) + 2 <= 280
    assert all("follow-ups" not in v for v in p.values())


def test_made_posts_for_a_release_without_its_own():
    rel = {k: v for k, v in release_post.release("2026.12.1").items() if k != "social"}
    p = release_post.texts(rel)
    assert "2026.12.1" in p["short"] and "Not financial advice" in p["long"]
