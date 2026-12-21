"""Training videos on the socials (8 Dec 2026): Tuesday and Friday from 15 Dec, approved captions only, once each."""
from datetime import datetime

import training_post as tp

Z = tp.ZONE


def test_slots_and_due(monkeypatch):
    p = tp.plan()
    assert tp.slots_until(p, datetime(2026, 12, 22, 19, 59, tzinfo=Z)) == 0
    assert tp.slots_until(p, datetime(2026, 12, 22, 20, 1, tzinfo=Z)) == 1
    assert tp.slots_until(p, datetime(2026, 12, 25, 21, 0, tzinfo=Z)) == 2
    seen = set()
    monkeypatch.setattr(tp, "posted", lambda s: s in seen)
    plan = tp.plan()
    for i, v in enumerate(plan["videos"]):
        v["approved"] = i == 0                       # only the first, whatever the live file says
    monkeypatch.setattr(tp, "plan", lambda: plan)
    assert tp.due(datetime(2026, 12, 21, 21, 0, tzinfo=Z)) == ""
    assert tp.due(datetime(2026, 12, 22, 20, 10, tzinfo=Z)) == "g1-welcome"
    seen.add("g1-welcome")
    assert tp.due(datetime(2026, 12, 22, 20, 40, tzinfo=Z)) == ""          # this slot is used
    assert tp.due(datetime(2026, 12, 25, 20, 10, tzinfo=Z)) == ""          # next isn't approved yet


def test_captions_fit():
    for v in tp.plan()["videos"][:10]:
        c = tp.captions(v["slug"])
        assert len(c["x"]) <= 275 and "beta.html" in c["x"]
        assert len(c["title"]) <= 100 and "Not financial advice" in c["long"]


def test_all_33_in_order_starting_with_the_tour():
    vids = [v["slug"] for v in tp.plan()["videos"]]
    assert vids[0] == "g1-welcome" and len(vids) == len(set(vids)) == 33


def test_video_length_and_x_link_text():
    import struct
    head = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 12 + b"\x00\x00\x00\x6cmvhd" + b"\x00" * 12 + struct.pack(">II", 1000, 230210)
    assert abs(tp.mp4_seconds(head) - 230.21) < 1e-6
    t = tp.x_link_text(tp.captions("g1-welcome"), "abcdefghijk")
    assert "https://youtu.be/abcdefghijk" in t and len(t) - len("https://youtu.be/abcdefghijk") + 23 <= 280


def test_unknown_length_counts_as_too_long_and_bad_reads_stop_before_the_claim(monkeypatch):
    import struct
    v1 = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 12 + b"\x00\x00\x00\x78mvhd\x01" + b"\x00" * 19 + struct.pack(">IQ", 600, 600 * 90)
    assert abs(tp.mp4_seconds(v1) - 90) < 1e-6
    assert tp.mp4_seconds(b"\x00\x00\x00\x18ftypisom" + b"\x00" * 64) == 0.0
    claimed = []
    plan = tp.plan()
    for i, v in enumerate(plan["videos"]):
        v["approved"] = i == 0                       # only the first, whatever the live file says
    monkeypatch.setattr(tp, "plan", lambda: plan)
    monkeypatch.setattr(tp, "claim", lambda s: claimed.append(s) or True)
    monkeypatch.setattr(tp, "video_bytes", lambda s: (_ for _ in ()).throw(RuntimeError("not an MP4")))
    monkeypatch.setattr(tp.sys, "argv", ["training_post.py", "--slug", "g1-welcome"])
    assert tp.main() == 1 and claimed == []
