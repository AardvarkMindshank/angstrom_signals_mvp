"""Training videos on the socials (8 Dec 2026): Tuesday and Friday from 15 Dec, approved captions only, once each."""
from datetime import datetime

import training_post as tp

Z = tp.ZONE


def test_slots_and_due(monkeypatch):
    p = tp.plan()
    assert tp.slots_until(p, datetime(2026, 12, 15, 19, 59, tzinfo=Z)) == 0
    assert tp.slots_until(p, datetime(2026, 12, 15, 20, 1, tzinfo=Z)) == 1
    assert tp.slots_until(p, datetime(2026, 12, 18, 21, 0, tzinfo=Z)) == 2
    seen = set()
    monkeypatch.setattr(tp, "posted", lambda s: s in seen)
    plan = tp.plan()
    plan["videos"][0]["approved"] = True
    monkeypatch.setattr(tp, "plan", lambda: plan)
    assert tp.due(datetime(2026, 12, 14, 21, 0, tzinfo=Z)) == ""
    assert tp.due(datetime(2026, 12, 15, 20, 10, tzinfo=Z)) == "g1-welcome"
    seen.add("g1-welcome")
    assert tp.due(datetime(2026, 12, 15, 20, 40, tzinfo=Z)) == ""          # this slot is used
    assert tp.due(datetime(2026, 12, 18, 20, 10, tzinfo=Z)) == ""          # next isn't approved yet


def test_captions_fit():
    for v in tp.plan()["videos"][:10]:
        c = tp.captions(v["slug"])
        assert len(c["x"]) <= 275 and "beta.html" in c["x"]
        assert len(c["title"]) <= 100 and "not financial advice" in c["long"]


def test_all_33_in_order_starting_with_the_tour():
    vids = [v["slug"] for v in tp.plan()["videos"]]
    assert vids[0] == "g1-welcome" and len(vids) == len(set(vids)) == 33
