"""The public index of YouTube ids the website reads (social_post.record_youtube, 8 Dec 2026)."""
import json

import pytest

import social_post


class _Resp:
    def __init__(self, body=None, code=200):
        self._b, self.status_code = body, code

    def json(self):
        return self._b


def _run(monkeypatch, current, days):
    sent = {}
    monkeypatch.setattr(social_post, "_get", lambda path: _Resp(current))
    monkeypatch.setattr(social_post.requests, "post", lambda url, headers, data, timeout: sent.update(url=url, body=json.loads(data)) or _Resp(code=200))
    social_post.record_youtube(days)
    return sent


def test_adds_a_day_and_keeps_the_rest(monkeypatch):
    sent = _run(monkeypatch, {"2026-12-06": {"wide": "3QhuLMe69nw", "tall": "YX3vWJbNOco", "at": "x"}},
                {"2026-12-07": {"wide": "NXxjM5gr9Xw", "tall": "OiZTtJeEbDA", "title": "T"}})
    assert sent["url"].endswith("/briefings/video/youtube.json")
    assert set(sent["body"]) == {"2026-12-06", "2026-12-07"}
    assert sent["body"]["2026-12-07"]["wide"] == "NXxjM5gr9Xw" and sent["body"]["2026-12-07"]["at"]


def test_keeps_only_the_newest_days(monkeypatch):
    old = {f"2026-10-{d:02d}": {"wide": "a" * 11, "tall": "b" * 11} for d in range(1, 32)}
    old.update({f"2026-11-{d:02d}": {"wide": "a" * 11, "tall": "b" * 11} for d in range(1, 31)})
    sent = _run(monkeypatch, old, {"2026-12-01": {"wide": "c" * 11, "tall": "d" * 11}})
    assert len(sent["body"]) == social_post.YT_KEEP and "2026-12-01" in sent["body"] and "2026-10-01" not in sent["body"]


@pytest.mark.parametrize("days", [{"07-12-2026": {"wide": "a" * 11, "tall": "b" * 11}},
                                  {"2026-12-07": {"wide": "<script>", "tall": "b" * 11}}])
def test_refuses_anything_but_a_day_and_two_ids(monkeypatch, days):
    with pytest.raises(ValueError):
        _run(monkeypatch, {}, days)
