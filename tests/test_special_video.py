"""📢 The breaking-news special (special_video.py): the facts, the script checks and the plain script."""
from datetime import datetime, timezone

import special_video as sv

B = {"title": "Example exchange pauses withdrawals", "market": "crypto", "summary": "An exchange paused withdrawals for two hours.",
     "readings": "Crypto news sentiment is +42.", "move": "Bitcoin +1.6% in the last hour, +2.1% in a day",
     "sources": [{"source": s, "title": "x", "published": "2026-11-30T03:00:00+00:00"} for s in ("Reuters", "Bloomberg", "reuters", "AP")]}


def _no(*a, **k):
    raise RuntimeError("no network in tests")


def _facts(**kw):
    rows = [(datetime(2026, 11, 30, h, tzinfo=timezone.utc).timestamp(), 100 + h) for h in range(10)]
    return {**sv.story_facts(B, get=_no), "charts": [sv.chart_for("Bitcoin", rows, datetime(2026, 11, 30, 3, tzinfo=timezone.utc))], **kw}


def test_facts_count_outlets_once_and_mark_the_news():
    f = _facts()
    assert f["outlets"] == ["Reuters", "Bloomberg", "AP"]
    c = f["charts"][0]
    assert c["news_index"] == 3 and c["change"] == round((109 / 103 - 1) * 100, 1) and c["span"].startswith("Since the news")
    assert sv.chart_for("Bitcoin", [(0, 1)] * 3, None) is None


def test_the_plain_script_has_both_voices_and_known_numbers_only():
    f = _facts(moods=[{"label": "Crypto market news sentiment", "value": 42}])
    lines = sv.template_lines(f, "cap", "cat")
    assert lines[0]["who"] == "cap" and any(x["who"] == "cat" for x in lines)
    why = sv.check_lines(lines, f, "cap", "cat")
    assert why is None or why.endswith(" words")          # it may be shorter than the AI's, never wrong


def test_checks_refuse_advice_unknown_numbers_and_the_wrong_opener():
    f = _facts()
    good = [{"who": "cap", "text": "An exchange paused withdrawals for two hours, Reuters, Bloomberg and AP reported. " * 2}] + \
           [{"who": "cat" if i % 2 else "cap", "text": "Bitcoin moved 1.6 percent in the last hour, and the readings show 42 now."} for i in range(6)]
    assert sv.check_lines(good, f, "cap", "cat") is None
    assert sv.check_lines([{**good[0], "who": "cat"}] + good[1:], f, "cap", "cat") == "the narrator doesn't start"
    bad = good[:-1] + [{"who": "cap", "text": "Bitcoin could reach 250,000 by spring."}]
    assert "numbers" in sv.check_lines(bad, f, "cap", "cat")
    advice = good[:-1] + [{"who": "cap", "text": "You should buy now."}]
    assert sv.check_lines(advice, f, "cap", "cat") is None            # published, not thrown away (8 Dec 2026)


def test_scenes_exist_and_start_with_the_headline():
    f = {**_facts(), "charts": [], "moods": [], "readings": ""}
    lines = [{"scene": "chart"}, {"scene": "chart"}, {"scene": "readings"}, {"scene": "sources"}]
    sv.fix_scenes(lines, f)
    assert [x["scene"] for x in lines] == ["headline", "sources", "sources", "sources"]


def test_the_spoken_name():
    assert sv._clean("Visit  MarketNavi now") == "Visit Market Navi now"


def test_words_on_screen_show_digits():
    assert sv.on_screen("Up four point seven percent; sentiment at minus sixteen and plus nineteen.") == \
        "Up 4.7%; sentiment at −16 and +19."


def test_a_stocks_story_leaves_out_bitcoins_move():
    assert sv.story_facts({**B, "market": "stock"}, get=_no)["move"] == ""


def test_names_on_screen_are_written_normally():
    assert sv.on_screen("Market Navi says the S and P 500 rose") == "MarketNavi says the S&P 500 rose"


class _Q:
    def __init__(self, rows):
        self.rows, self.f = rows, []

    def select(self, *_a):
        return self

    def eq(self, c, v):
        self.f.append(lambda r: r.get(c) == v)
        return self

    def gte(self, c, v):
        self.f.append(lambda r: str(r.get(c)) >= str(v))
        return self

    def order(self, *_a, **_k):
        return self

    def limit(self, *_a):
        return self

    def execute(self):
        return type("R", (), {"data": [r for r in self.rows if all(f(r) for f in self.f)]})()


class _Db:
    def __init__(self, rows):
        self.rows = rows

    def table(self, _n):
        return _Q(self.rows)


NOW = datetime(2026, 11, 30, 12, tzinfo=timezone.utc)


def test_a_new_or_edited_draft_gets_its_video_once():
    rows = [{"id": 3, "status": "draft", "created_at": "2026-11-30T10:00:00+00:00", "video_status": "making"},
            {"id": 2, "status": "draft", "created_at": "2026-11-30T09:00:00+00:00", "video_status": None},
            {"id": 1, "status": "draft", "created_at": "2026-11-29T09:00:00+00:00", "video_status": None}]   # too old
    assert sv.due(_Db(rows), NOW) == 2
    rows[1]["video_status"] = "ready"
    assert sv.due(_Db(rows), NOW) == 0
    rows[1]["video_status"] = "remake"
    assert sv.due(_Db(rows), NOW) == 2


def test_a_published_special_is_posted_once():
    rows = [{"id": 5, "status": "published", "video_status": "ready", "decided_at": "2026-11-30T11:00:00+00:00"},
            {"id": 4, "status": "published", "video_status": "failed", "decided_at": "2026-11-30T11:00:00+00:00"}]
    assert sv.post_due(_Db(rows), NOW, posted=lambda name: False) == 5
    assert sv.post_due(_Db(rows), NOW, posted=lambda name: name == "special-5") == 0


def test_special_captions():
    import social_post
    c = social_post.special_captions({"title": "Fed cuts rates.", "summary": "The Fed cut rates by a point. More later."})
    assert c["youtube_title"] == "Breaking news: Fed cuts rates" and "The Fed cut rates by a point." in c["telegram"]
    assert "More later" not in c["x"] and len(c["x"]) < 280


def test_money_on_screen_keeps_its_scale():
    assert sv.on_screen("shedding around 350 billion dollars in value") == "shedding around $350 billion in value"
    assert sv.on_screen("about three hundred and fifty billion dollars") == "about $350 billion"
    assert sv.on_screen("Bitcoin at 91,200 dollars") == "Bitcoin at $91,200"


def test_a_pair_is_picked_from_those_in_the_library(tmp_path, monkeypatch):
    monkeypatch.setattr(sv, "READY", {"bridge", "chartroom", "galley"})
    for p in ("bridge", "galley"):
        (tmp_path / p).mkdir()
        (tmp_path / p / "clips.json").write_text("{}")
    picks = {sv.pick_pair(tmp_path, f"s{i}") for i in range(40)}
    assert {p for p, _ in picks} == {"bridge", "galley"}
    assert all(n == "deck" for p, n in picks if p == "galley")            # the Cook never tells the story
    assert sv.pick_pair(tmp_path, "x", "galley", "cook") == ("galley", "cook")      # asked for by hand
    assert sv.pick_pair(tmp_path, "x", "chartroom")[0] in ("bridge", "galley")      # not in the library yet


def test_said_numbers_must_match_the_screen_exactly():
    import daily_video
    assert daily_video.unknown_numbers("down 1 percent", [0.8], exact=True) == ["1"]
    assert daily_video.unknown_numbers("down almost 1 percent", [0.8], exact=True) == []
    assert daily_video.unknown_numbers("down 0.8 percent", [0.8], exact=True) == []
    assert daily_video.unknown_numbers("sentiment at minus 22", [21], exact=True) == ["22"]
    assert daily_video.unknown_numbers("sentiment at about minus 22", [21], exact=True) == ["22"]


def test_one_source_for_the_readings(monkeypatch):
    import special_video as sv
    monkeypatch.setattr(sv, "moods", lambda db: [{"key": "crypto", "label": "Crypto market news sentiment", "value": -22, "words": ""}])
    monkeypatch.setattr(sv, "hourly_btc", lambda get=None: [])
    monkeypatch.setattr(sv, "hourly_spy", lambda get=None: [])
    f = sv.story_facts({"title": "T", "summary": "S", "readings": "crypto sentiment at minus 21", "market": "both",
                        "move": "Bitcoin -6.0% in a day", "sources": []}, db=object())
    assert f["readings"] == "" and f["moods"][0]["value"] == -22


def test_one_count_of_outlets_for_the_screen_and_the_words(monkeypatch):
    import special_video as sv
    monkeypatch.setattr(sv, "hourly_btc", lambda get=None: [])
    monkeypatch.setattr(sv, "hourly_spy", lambda get=None: [])
    src = [{"source": f"Outlet {i}", "title": "t", **({"outlets": 23} if i == 0 else {})} for i in range(6)]
    f = sv.story_facts({"title": "T", "summary": "S", "market": "stock", "sources": src})
    assert f["outlets_total"] == 23 and "and 20 more, 23 outlets in all" in sv.facts_text(f)


def test_major_outlets_are_named_first():
    import breaking_news as bn
    import special_video as sv
    rows = [{"source": "Go Skagit", "title": "a"}, {"source": "Reuters", "title": "b"}, {"source": "The Journal", "title": "c"},
            {"source": "CNBC", "title": "d"}, {"source": "go skagit", "title": "e"}]
    assert [x["source"] for x in bn.lead_with_majors(rows)] == ["Reuters", "CNBC", "Go Skagit", "The Journal"]
    f = sv.story_facts({"title": "T", "summary": "S", "market": "stock",
                        "sources": [{"source": "Go Skagit", "title": "a", "outlets": 23}, {"source": "Reuters", "title": "b"}]})
    assert f["outlets"][0] == "Reuters" and "lead with the major ones" in sv.facts_text(f)
