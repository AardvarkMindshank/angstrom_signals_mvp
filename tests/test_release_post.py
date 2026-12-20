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


def test_hashtags_where_the_daily_video_has_them():
    """20 Dec 2026: the daily set on Facebook, YouTube and Instagram; none on Telegram ("long") or Threads."""
    rel = {k: v for k, v in release_post.release("2026.12.1").items() if k != "social"}
    p = release_post.texts(rel)
    for k in ("facebook", "youtube", "instagram"):
        assert p[k].endswith(release_post.TAGS), k
    assert "#" not in p["long"] and "#" not in p["threads"]
    assert "Slide 1" not in p["instagram"]          # the slides are pictures now; the caption is only the caption


def test_release_pack(tmp_path, monkeypatch):
    """The pack the release email links to: the picture, the slides in order, and a Copy box per platform."""
    import json
    monkeypatch.setattr(release_post, "ROOT", tmp_path)
    (tmp_path / "releases").mkdir()
    (tmp_path / "releases" / "pic.png").write_bytes(b"png")
    slides = tmp_path / "car"
    slides.mkdir()
    for i in (1, 2, 10):
        (slides / f"MarketNavi-9.1.1-{i}.jpg").write_bytes(b"jpg")
    rel = {"version": "9.1.1", "summary": "Test", "image": "releases/pic.png", "highlights": []}
    out = release_post.pack(rel, slides)
    data = json.loads((out / "pack.json").read_text())
    assert data["picture"] == "pic.png" and (out / "pic.png").is_file()
    assert data["slides"] == ["MarketNavi-9.1.1-1.jpg", "MarketNavi-9.1.1-2.jpg", "MarketNavi-9.1.1-10.jpg"]
    assert [p[0] for p in data["posts"]] == ["Facebook", "Instagram", "Threads", "YouTube"]


def test_every_release_plans_its_carousel():
    """From 2026.12.4 on (Angus, 20 Dec 2026: done every release): a picture, the stills to take and a carousel plan
    with one entry per highlight, so the release run makes the slides and the pack by itself."""
    rel = release_post.release()
    if tuple(int(x) for x in rel["version"].split(".")) < (2026, 12, 4):
        return
    social = rel.get("social") or {}
    assert rel.get("image"), "the release's picture (releases.json image)"
    assert social.get("stills"), "the phone stills to take (social.stills)"
    assert len(social.get("carousel") or []) == len(rel.get("highlights") or []), "one carousel entry per highlight"
