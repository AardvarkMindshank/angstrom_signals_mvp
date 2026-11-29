"""🎵 Post the daily video to MarketNavi's own TikTok account from Admin › TikTok (29 Nov 2026), through TikTok's Login Kit
and Content Posting API (Direct Post), following TikTok's content sharing guidelines: the admin connects the account on
TikTok's own page, sees the creator's nickname, picks the privacy level and the comment / duet / stitch settings (none
chosen for them), sees the declarations, and presses Post. Nothing is posted without that press.

Keys: TIKTOK_CLIENT_KEY and TIKTOK_CLIENT_SECRET in Render (Environment). Never in code, chat or logs.
Tokens: kept in Supabase Vault through admin-only database functions (sql/2026-12-24_tiktok.sql): tiktok_save,
tiktok_tokens, tiktok_forget. The data service reads them with the admin's own sign-in.
Redirect address registered in the TikTok developer portal: https://app.marketnavi.ai/tiktok-callback.html

Scopes: user.info.basic (whose account is connected) and video.publish (Direct Post). Nothing else.
Logs never print tokens, codes or the account's details."""
from __future__ import annotations

import os
import time
from urllib.parse import urlencode

import requests

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
API = "https://open.tiktokapis.com/v2"
SCOPES = "user.info.basic,video.publish"
REDIRECT = os.getenv("TIKTOK_REDIRECT_URI", "https://app.marketnavi.ai/tiktok-callback.html")
PRIVACY = ("PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "SELF_ONLY")
MAX_SINGLE_CHUNK = 64 * 1024 * 1024        # TikTok: a file under 64 MB goes up as one chunk


# TikTok's own error codes that need plain words (its messages only point at its guidelines).
PLAIN = {
    "unaudited_client_can_only_post_to_private_accounts": "Until TikTok approves the app, it can only post to a private TikTok account. In the TikTok app: Profile › menu › Settings and privacy › Privacy › Private account on. Then post with \"Only me\".",
    "spam_risk_too_many_posts": "TikTok's daily posting limit for this account is reached. Try again tomorrow.",
    "spam_risk_user_banned_from_posting": "TikTok isn't letting this account post at the moment.",
    "privacy_level_option_mismatch": "That audience isn't allowed for this account right now. Choose another.",
    "access_token_invalid": "The TikTok connection has expired. Disconnect and connect again.",
    "scope_not_authorized": "The connection is missing the posting permission. Disconnect and connect again, and approve posting on TikTok's page.",
}


class TikTokError(Exception):
    """A plain-words problem to show the admin (never a token or a raw response)."""


def keys() -> tuple[str, str]:
    return os.getenv("TIKTOK_CLIENT_KEY", "").strip(), os.getenv("TIKTOK_CLIENT_SECRET", "").strip()


def configured() -> bool:
    return all(keys())


def authorize_url(state: str) -> str:
    key, _ = keys()
    if not key:
        raise TikTokError("TikTok isn't set up yet: add TIKTOK_CLIENT_KEY and TIKTOK_CLIENT_SECRET in Render.")
    return AUTH_URL + "?" + urlencode({"client_key": key, "scope": SCOPES, "response_type": "code",
                                       "redirect_uri": REDIRECT, "state": state})


def _check(r: requests.Response, what: str) -> dict:
    try:
        body = r.json()
    except Exception:
        raise TikTokError(f"TikTok didn't answer properly ({what}, HTTP {r.status_code}).")
    err = body.get("error") if isinstance(body, dict) else None
    if isinstance(err, dict) and err.get("code") in PLAIN:
        raise TikTokError(PLAIN[err["code"]])
    if isinstance(err, dict) and err.get("code") not in (None, "", "ok"):
        raise TikTokError(f"TikTok said no ({what}): {str(err.get('message') or err.get('code'))[:200]}")
    if isinstance(err, str) and err:                     # the token endpoint's own shape
        raise TikTokError(f"TikTok said no ({what}): {str(body.get('error_description') or err)[:200]}")
    if r.status_code >= 400:
        raise TikTokError(f"TikTok said no ({what}, HTTP {r.status_code}).")
    return body


def _tokens_from(body: dict) -> dict:
    now = int(time.time())
    if not body.get("access_token"):
        raise TikTokError("TikTok didn't give an access token.")
    return {"access_token": body["access_token"], "refresh_token": body.get("refresh_token", ""),
            "open_id": body.get("open_id", ""), "scope": body.get("scope", ""),
            "expires_at": now + int(body.get("expires_in") or 0), "refresh_expires_at": now + int(body.get("refresh_expires_in") or 0)}


def exchange(code: str) -> dict:
    """The one-time code from TikTok's sign-in page, for tokens."""
    key, secret = keys()
    if not (key and secret):
        raise TikTokError("TikTok isn't set up yet: add TIKTOK_CLIENT_KEY and TIKTOK_CLIENT_SECRET in Render.")
    r = requests.post(f"{API}/oauth/token/", timeout=30, headers={"Content-Type": "application/x-www-form-urlencoded"},
                      data={"client_key": key, "client_secret": secret, "code": code, "grant_type": "authorization_code",
                            "redirect_uri": REDIRECT})
    return _tokens_from(_check(r, "connecting"))


def refreshed(tokens: dict) -> dict | None:
    """Fresh tokens when the access token has under 10 minutes left (TikTok's last 24 hours, the refresh token a
    year); None when they are still good."""
    if int(tokens.get("expires_at") or 0) - time.time() > 600:
        return None
    key, secret = keys()
    if not tokens.get("refresh_token"):
        raise TikTokError("The TikTok connection has expired. Connect it again.")
    r = requests.post(f"{API}/oauth/token/", timeout=30, headers={"Content-Type": "application/x-www-form-urlencoded"},
                      data={"client_key": key, "client_secret": secret, "grant_type": "refresh_token",
                            "refresh_token": tokens["refresh_token"]})
    return _tokens_from(_check(r, "renewing the connection"))


def revoke(tokens: dict) -> None:
    key, secret = keys()
    try:
        requests.post(f"{API}/oauth/revoke/", timeout=20, headers={"Content-Type": "application/x-www-form-urlencoded"},
                      data={"client_key": key, "client_secret": secret, "token": tokens.get("access_token", "")})
    except Exception:
        pass                                             # forgotten here either way


def _auth(tokens: dict) -> dict:
    return {"Authorization": f"Bearer {tokens['access_token']}", "Content-Type": "application/json; charset=UTF-8"}


def user_info(tokens: dict) -> dict:
    r = requests.get(f"{API}/user/info/", params={"fields": "open_id,avatar_url,display_name"}, headers=_auth(tokens), timeout=20)
    u = (_check(r, "reading the account").get("data") or {}).get("user") or {}
    return {"display_name": str(u.get("display_name") or "")[:80], "avatar_url": str(u.get("avatar_url") or "")[:500]}


def creator_info(tokens: dict) -> dict:
    """What TikTok allows this creator right now: nickname, privacy options, interactions they switched off, the
    longest video. The post form is built from this, as TikTok's guidelines ask."""
    r = requests.post(f"{API}/post/publish/creator_info/query/", headers=_auth(tokens), json={}, timeout=20)
    d = _check(r, "reading what the account can post").get("data") or {}
    return {"nickname": str(d.get("creator_nickname") or "")[:80], "username": str(d.get("creator_username") or "")[:80],
            "avatar_url": str(d.get("creator_avatar_url") or "")[:500],
            "privacy_options": [p for p in (d.get("privacy_level_options") or []) if p in PRIVACY],
            "comment_disabled": bool(d.get("comment_disabled")), "duet_disabled": bool(d.get("duet_disabled")),
            "stitch_disabled": bool(d.get("stitch_disabled")), "max_seconds": int(d.get("max_video_post_duration_sec") or 0)}


def post_video(tokens: dict, video: bytes, choices: dict) -> str:
    """Direct Post of one video file (uploaded by us, as one chunk). choices: title, privacy_level (one the creator
    allows; never chosen for them), allow_comment / allow_duet / allow_stitch, brand_content / brand_organic, aigc.
    Returns TikTok's publish_id, for the status."""
    privacy = choices.get("privacy_level")
    if privacy not in PRIVACY:
        raise TikTokError("Choose who can see the video first.")
    if choices.get("brand_content") and privacy == "SELF_ONLY":
        raise TikTokError("Branded content can't be private. Choose another audience or switch branded content off.")
    size = len(video)
    if not size:
        raise TikTokError("The video file is empty.")
    if size > MAX_SINGLE_CHUNK:
        raise TikTokError("The video is larger than 64 MB.")
    post_info = {"title": str(choices.get("title") or "")[:2200], "privacy_level": privacy,
                 "disable_comment": not choices.get("allow_comment"), "disable_duet": not choices.get("allow_duet"),
                 "disable_stitch": not choices.get("allow_stitch"), "video_cover_timestamp_ms": 1000,
                 "brand_content_toggle": bool(choices.get("brand_content")), "brand_organic_toggle": bool(choices.get("brand_organic")),
                 "is_aigc": bool(choices.get("aigc"))}
    r = requests.post(f"{API}/post/publish/video/init/", headers=_auth(tokens), timeout=30, json={
        "post_info": post_info,
        "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1}})
    d = _check(r, "starting the post").get("data") or {}
    if not d.get("upload_url") or not d.get("publish_id"):
        raise TikTokError("TikTok didn't give an upload address.")
    up = requests.put(d["upload_url"], data=video, timeout=300, headers={
        "Content-Type": "video/mp4", "Content-Length": str(size), "Content-Range": f"bytes 0-{size - 1}/{size}"})
    if up.status_code not in (200, 201, 206):
        raise TikTokError(f"The video upload didn't go through (HTTP {up.status_code}).")
    return str(d["publish_id"])


def status(tokens: dict, publish_id: str) -> dict:
    r = requests.post(f"{API}/post/publish/status/fetch/", headers=_auth(tokens), json={"publish_id": publish_id}, timeout=20)
    d = _check(r, "checking the post").get("data") or {}
    return {"status": str(d.get("status") or ""), "fail_reason": str(d.get("fail_reason") or "")[:200],
            "post_ids": [str(x) for x in (d.get("publicaly_available_post_id") or [])][:3]}
