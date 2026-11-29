"""Posting the daily video to MarketNavi's own TikTok account (tiktok_post.py, 29 Nov 2026), with TikTok's answers faked."""
import time
from urllib.parse import parse_qs, urlparse

import pytest

import tiktok_post as tk


class R:
    def __init__(self, body=None, status=200):
        self._b, self.status_code = body if body is not None else {}, status

    def json(self):
        return self._b


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "ck")
    monkeypatch.setenv("TIKTOK_CLIENT_SECRET", "cs")


def test_the_sign_in_address_asks_only_for_the_two_scopes():
    q = parse_qs(urlparse(tk.authorize_url("s" * 32)).query)
    assert q["scope"] == ["user.info.basic,video.publish"] and q["response_type"] == ["code"] and q["state"] == ["s" * 32]
    assert q["redirect_uri"] == ["https://app.marketnavi.ai/tiktok-callback.html"] and q["client_key"] == ["ck"]


def test_no_keys_is_a_plain_message(monkeypatch):
    monkeypatch.setenv("TIKTOK_CLIENT_KEY", "")
    with pytest.raises(tk.TikTokError, match="Render"):
        tk.authorize_url("s" * 32)


def test_exchange_keeps_tokens_and_their_expiry(monkeypatch):
    sent = {}
    monkeypatch.setattr(tk.requests, "post", lambda url, **k: sent.update(url=url, **k) or R({"access_token": "a", "refresh_token": "r",
                        "open_id": "o", "scope": "user.info.basic,video.publish", "expires_in": 86400, "refresh_expires_in": 31536000}))
    got = tk.exchange("code1")
    assert sent["data"]["grant_type"] == "authorization_code" and sent["data"]["client_secret"] == "cs"
    assert got["access_token"] == "a" and got["expires_at"] > time.time() + 86000


def test_token_errors_become_plain_words(monkeypatch):
    monkeypatch.setattr(tk.requests, "post", lambda url, **k: R({"error": "invalid_grant", "error_description": "Authorization code is expired."}, 400))
    with pytest.raises(tk.TikTokError, match="expired"):
        tk.exchange("old")


def test_refresh_only_when_nearly_expired(monkeypatch):
    assert tk.refreshed({"expires_at": time.time() + 3600, "refresh_token": "r"}) is None
    monkeypatch.setattr(tk.requests, "post", lambda url, **k: R({"access_token": "new", "refresh_token": "r2", "expires_in": 86400}))
    assert tk.refreshed({"expires_at": time.time() + 60, "refresh_token": "r"})["access_token"] == "new"


def test_creator_info_keeps_only_known_audiences(monkeypatch):
    monkeypatch.setattr(tk.requests, "post", lambda url, **k: R({"data": {"creator_nickname": "MarketNavi", "privacy_level_options": ["SELF_ONLY", "WEIRD"],
                        "comment_disabled": True, "max_video_post_duration_sec": 600}, "error": {"code": "ok"}}))
    c = tk.creator_info({"access_token": "a"})
    assert c["privacy_options"] == ["SELF_ONLY"] and c["comment_disabled"] and c["max_seconds"] == 600


def test_post_needs_a_chosen_audience_and_never_private_branded():
    with pytest.raises(tk.TikTokError, match="Choose"):
        tk.post_video({"access_token": "a"}, b"x" * 10, {})
    with pytest.raises(tk.TikTokError, match="Branded"):
        tk.post_video({"access_token": "a"}, b"x" * 10, {"privacy_level": "SELF_ONLY", "brand_content": True})


def test_post_uploads_the_file_as_one_chunk(monkeypatch):
    calls = []
    def post(url, **k):
        calls.append(("post", url, k.get("json")))
        return R({"data": {"publish_id": "p1", "upload_url": "https://upload.example/x"}, "error": {"code": "ok"}})
    def put(url, **k):
        calls.append(("put", url, k["headers"]))
        return R(status=201)
    monkeypatch.setattr(tk.requests, "post", post)
    monkeypatch.setattr(tk.requests, "put", put)
    video = b"v" * 1000
    pid = tk.post_video({"access_token": "a"}, video, {"privacy_level": "SELF_ONLY", "title": "Hi", "allow_comment": True, "aigc": True})
    assert pid == "p1"
    init = calls[0][2]
    assert init["source_info"] == {"source": "FILE_UPLOAD", "video_size": 1000, "chunk_size": 1000, "total_chunk_count": 1}
    assert init["post_info"]["disable_comment"] is False and init["post_info"]["disable_duet"] is True and init["post_info"]["is_aigc"] is True
    assert calls[1][2]["Content-Range"] == "bytes 0-999/1000"


def test_api_errors_are_plain_words(monkeypatch):
    monkeypatch.setattr(tk.requests, "post", lambda url, **k: R({"error": {"code": "some_new_code", "message": "Too many posts today"}}))
    with pytest.raises(tk.TikTokError, match="Too many posts"):
        tk.status({"access_token": "a"}, "p1")


def test_unapproved_app_private_account_rule_in_plain_words(monkeypatch):
    monkeypatch.setattr(tk.requests, "post", lambda url, **k: R({"error": {"code": "unaudited_client_can_only_post_to_private_accounts",
                        "message": "Please review our integration guidelines at https://developers.tiktok.com/doc/content-sharing-guidelines/"}}))
    with pytest.raises(tk.TikTokError, match="private TikTok account"):
        tk.post_video({"access_token": "a"}, b"x" * 10, {"privacy_level": "SELF_ONLY"})


def test_known_codes_get_plain_words(monkeypatch):
    monkeypatch.setattr(tk.requests, "post", lambda url, **k: R({"error": {"code": "spam_risk_too_many_posts", "message": "x"}}))
    with pytest.raises(tk.TikTokError, match="daily posting limit"):
        tk.status({"access_token": "a"}, "p1")
