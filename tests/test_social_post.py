import social_post as s


def test_captions_fit_each_platform():
    words = "Sunday, the twenty-second of November. Rough Seas Fear Tide Runs Strong.\n\nBitcoin slid."
    c = s.captions("2026-11-22", {"presenter": "The Deckhand"}, words)
    assert "Rough Seas Fear Tide Runs Strong." in c["telegram"] and "The Deckhand" in c["telegram"]
    assert "Sun 22 Nov" in c["telegram"] and "Not financial advice." in c["telegram"]
    assert len(c["x"]) <= 280 and len(c["threads"]) <= 500 and len(c["youtube_title"]) <= 100
    assert "Link in bio" in c["instagram"] and "#marketnews" in c["tiktok"] and "#fyp" not in c["tiktok"] and "#trading" not in c["tiktok"]


def test_a_platform_without_its_secrets_is_skipped(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    assert s.post_telegram("2026-11-22", {"telegram": "x"}, {"tall": "u", "tall_poster": "p"}).startswith("skipped")


def test_due_from_eight_in_bangkok_once_the_video_is_out_and_not_yet_posted(monkeypatch):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    import social_post as sp

    state = {"posted": False, "meta": {"2026-11-25": {}}}

    class R:
        def __init__(self, code, body=None):
            self.status_code, self._b = code, body

        def json(self):
            return self._b

    def fake_get(path):
        if path.endswith("videos.json"):
            return R(200, state["meta"])
        return R(200 if state["posted"] else 404)
    monkeypatch.setattr(sp, "_get", fake_get)
    bkk = ZoneInfo("Asia/Bangkok")
    assert sp.due(datetime(2026, 11, 25, 7, 59, tzinfo=bkk)) == ""            # before 08:00
    assert sp.due(datetime(2026, 11, 25, 8, 5, tzinfo=bkk)) == "2026-11-25"
    state["posted"] = True
    assert sp.due(datetime(2026, 11, 25, 9, 0, tzinfo=bkk)) == ""             # posted already
    state["posted"], state["meta"] = False, {"2026-11-24": {}}
    assert sp.due(datetime(2026, 11, 25, 9, 0, tzinfo=bkk)) == ""             # today's video not out: never yesterday's
    assert sp.due(datetime(2026, 11, 23, 9, 0, tzinfo=bkk)) == ""             # before the first day posted this way


def test_claim_is_refused_when_the_marker_exists(monkeypatch):
    import social_post as sp

    codes = iter([200, 409])
    monkeypatch.setattr(sp.requests, "post", lambda *a, **k: type("R", (), {"status_code": next(codes)})())
    assert sp.claim("2026-11-25") is True and sp.claim("2026-11-25") is False


def test_links_carry_the_video_version():
    """A re-made video keeps its name, so each link carries its version (Telegram fetched an earlier copy)."""
    links = s.urls("2026-11-23", "2026-11-23T02:58:11+00:00")
    assert links["tall"].endswith("video/2026-11-23_port.mp4?v=20261123025811")
    assert "?v=" not in s.urls("2026-11-23")["wide"]


def test_the_email_button_downloads():
    assert s.download_link("https://x/video/d_port.mp4?v=1", "a.mp4") == "https://x/video/d_port.mp4?v=1&download=a.mp4"
    assert s.download_link("https://x/video/d_port.mp4", "a.mp4") == "https://x/video/d_port.mp4?download=a.mp4"


def test_post_ids_read_from_each_platforms_result():
    import social_post as sp
    assert sp.post_ids("youtube", "posted: video WUZBd5grdJI (public), Short zoZ2b7GXUBg (public)") == ["WUZBd5grdJI", "zoZ2b7GXUBg"]
    assert sp.post_ids("x", "posted (2131193382890270961)") == ["2131193382890270961"]
    assert sp.post_ids("telegram", "posted (msg 412)") == ["412"]
    assert sp.post_ids("x", "failed (HTTP 403)") == []


def test_a_special_sends_no_separate_pack_email(monkeypatch):
    """17 Dec 2026: the special's pack is in the "published" email (breaking_news.tell_admin)."""
    called = []
    monkeypatch.setattr(s, "_get", lambda path: type("R", (), {"json": lambda self: {"title": "T", "summary": "S.",
                                                                                       "made_at": "2026-12-17T21:05:00"}})())
    monkeypatch.setattr(s, "PLATFORMS", {name: (lambda n: lambda d, c, l: called.append(n) or "posted")(name)
                                         for name in ("telegram", "email")})
    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setattr(s.sys, "argv", ["social_post.py", "--special", "3"])
    assert s.main() == 0 and called == ["telegram"]
