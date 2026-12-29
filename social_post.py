"""📣 Posts the daily video to MarketNavi's social channels (22 Nov 2026), straight after it is published
(daily-video.yml) or by hand (social-post.yml). Each platform posts only when its secrets are set, so channels are
added one at a time; a platform that fails never stops the others.

  python social_post.py [--day YYYY-MM-DD] [--only telegram,email]

Captions come from the day's video: its words (video/<day>.txt), presenter and date. TikTok is posted by hand until
TikTok approves automatic posting: the "email" platform sends a morning pack with the tall video and a caption."""
from __future__ import annotations

import json
import re
import os
import time
import sys
from datetime import datetime

import requests

import briefing

SITE = "https://marketnavi.ai"
TAGS = {"base": "#markets #stocks #crypto #bitcoin #trading", "tiktok": "#marketnews #economy #bitcoin #stocks"}   # TikTok: no #trading or #fyp (strikes, 12 Dec 2026)
DISCLAIMER = "For information only. Not financial advice."   # Angus, 12 Dec 2026 (no "research": compliance advice)


def _base() -> str:
    return (os.getenv("SUPABASE_URL") or "").strip()


def _get(path: str) -> requests.Response:
    """A fresh copy, never a cached one: the index is read seconds after the new video is uploaded (23 Nov 2026 the
    cached index still named Sunday, so Sunday's video went out on Monday)."""
    return requests.get(briefing.public_url(_base(), path), params={"fresh": str(int(time.time()))},
                        headers={"Cache-Control": "no-cache"}, timeout=30)


def fetch_video(url: str) -> bytes:
    """A video from our storage; an error page must never go out as one (architecture review, 27 Dec 2026)."""
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    if len(r.content) < 200_000:
        raise RuntimeError(f"not a video ({len(r.content)} bytes)")
    return r.content


def latest(day: str | None = None) -> tuple[str, dict, str]:
    """(day, its videos.json entry, its words) for the given day, or the newest video."""
    meta = _get("video/videos.json").json()
    day = day or max(meta)
    words = _get(f"video/{day}.txt")
    return day, meta[day], (words.text if words.status_code == 200 else "")


def urls(day: str, made_at=None) -> dict:
    """The day's files. With the video's made_at, each link carries its version, so a platform that fetches by link
    (Telegram) or a CDN never hands out an earlier copy of a re-made video (23 Nov 2026: Telegram posted the earlier
    cat video under the new Captain caption)."""
    stamp = "".join(ch for ch in str(made_at or "") if ch.isdigit())[:14]
    u = lambda n: briefing.public_url(_base(), f"video/{day}_{n}") + (f"?v={stamp}" if stamp else "")    # noqa: E731
    return {"tall": u("port.mp4"), "wide": u("land.mp4"), "tall_poster": u("port.jpg"), "wide_poster": u("land.jpg")}


def captions(day: str, entry: dict, words: str) -> dict[str, str]:
    """One caption per platform: the day's headline (the video's first line, after the date), who presents it, the
    link and the disclaimer, sized for each platform."""
    when = datetime.fromisoformat(day).strftime("%a %d %b")
    first = (words.strip().split("\n\n") or [""])[0]
    headline = first.split(". ", 1)[1].strip() if ". " in first else first.strip()
    # The video's link to its story section is for the ear, not a caption (24 Nov 2026).
    headline = re.sub(r"\s*More on that after (?:a look at the (?:tides|outlook)|the conditions)\.?", "", headline).strip()
    headline = headline.rstrip(".") + "." if headline else ""
    who = entry.get("presenter") or "the crew"
    long = (f"🧭 MarketNavi Morning Outlook · {when}\n{headline}\n\n🎙️ Presented by {who}. The tide, stocks and crypto "
            f"in about two minutes.\n\n▶️ {SITE}\n{DISCLAIMER}")
    return {
        "telegram": long,
        "facebook": long + "\n\n" + TAGS["base"],
        "instagram": long.replace(f"▶️ {SITE}", "▶️ Link in bio") + "\n\n" + TAGS["base"],
        "threads": f"🧭 {when}: {headline} Presented by {who}. {SITE}"[:480],
        "x": f"🧭 MarketNavi Morning Outlook · {when}\n{headline}\n\n{SITE} #crypto #stocks"[:270],
        "youtube_title": f"Morning Outlook {when}: {headline}"[:95],
        "youtube": long + "\n\n" + TAGS["base"],
        "tiktok": f"🧭 {when}: {headline} Presented by {who}. {DISCLAIMER}\n{TAGS['tiktok']}",
    }


def special_captions(info: dict) -> dict[str, str]:
    """📢 A breaking-news special's captions (special_video.py): the bulletin's title and first sentence."""
    title = str(info.get("title") or "Breaking news").strip().rstrip(".")
    first = re.split(r"(?<=[.!?])\s+", str(info.get("summary") or "").strip())[0]
    long = (f"📢 Breaking news: {title}\n{first}\n\n🎙️ The Captain and the Ship's Cat explain, with MarketNavi's "
            f"readings.\n\n▶️ {SITE}\n{DISCLAIMER}")
    return {
        "telegram": long,
        "facebook": long + "\n\n" + TAGS["base"] + " #breakingnews",
        "instagram": long.replace(f"▶️ {SITE}", "▶️ Link in bio") + "\n\n" + TAGS["base"] + " #breakingnews",
        "threads": f"📢 Breaking news: {title}. {first} {SITE}"[:480],
        "x": f"📢 Breaking news: {title}\n{first}"[:240] + f"\n\n{SITE}",
        "youtube_title": f"Breaking news: {title}"[:95],
        "youtube": long + "\n\n" + TAGS["base"] + " #breakingnews",
        "tiktok": f"📢 Breaking news: {title}. {DISCLAIMER}\n{TAGS['tiktok']} #breakingnews",
        "_heading": f"Breaking-news special: {title}",
        "_subject": f"Breaking-news special: posting pack",
    }


def shore_captions(info: dict) -> dict[str, str]:
    """🏮 Shore Leave's captions (weekly_video.py): the week's biggest move, and what the video covers."""
    day = datetime.fromisoformat(info["day"])
    when, head = day.strftime("%a %d %b"), str(info["headline"]).rstrip(".") + "."
    who = info.get("presenter") or "the crew"
    minutes = "under three minutes" if float(info.get("seconds") or 170) > 125 else "about two minutes"
    long = (f"🏮 Shore Leave · Commodities & currencies · {when}\n{head}\n\n🎙️ {who} on gold, silver, oil, gas, copper, the dollar, "
            f"euro, pound, yen and Aussie dollar, in {minutes}.\n\n▶️ {SITE}\n{DISCLAIMER}")
    tags = " #gold #oil #forex"
    return {
        "telegram": long,
        "facebook": long + "\n\n" + TAGS["base"] + tags,
        "instagram": long.replace(f"▶️ {SITE}", "▶️ Link in bio") + "\n\n" + TAGS["base"] + tags,
        "threads": f"🏮 Shore Leave, {when}: {head} Commodities and currencies with {who}. {SITE}"[:480],
        "x": f"🏮 Shore Leave · Commodities & currencies · {when}\n{head}\n\n{SITE} #gold #forex"[:270],
        "youtube_title": f"Shore Leave {when}: {head.rstrip('.')}"[:95],
        "youtube": long + "\n\n" + TAGS["base"] + tags,
        "tiktok": f"🏮 Shore Leave, {when}: {head} Commodities and currencies with {who}. {DISCLAIMER}\n{TAGS['tiktok']}{tags}",
        "_heading": f"Shore Leave is ready: {day.strftime('%A %d %B')}",
        "_subject": f"Shore Leave {day.strftime('%A %d %B')}: posting pack",
    }


# ------------------------------------------------------------------------------------------------ platforms

def post_telegram(day: str, caps: dict, links: dict) -> str:
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN", "").strip(), os.getenv("TELEGRAM_CHANNEL", "").strip()
    if not (token and chat):
        return "skipped (not connected)"
    r = requests.post(f"https://api.telegram.org/bot{token}/sendVideo", timeout=120, data={
        "chat_id": chat, "video": links["tall"], "caption": caps["telegram"][:1000], "supports_streaming": "true",
        "thumbnail": links["tall_poster"]})
    ok = r.ok and r.json().get("ok")
    if ok:
        return f"posted (msg {r.json().get('result', {}).get('message_id')})"
    return f"failed (HTTP {r.status_code}: {r.json().get('description', '')[:120] if r.headers.get('content-type','').startswith('application/json') else ''})"


def download_link(url: str, name: str) -> str:
    """The link that saves the file instead of playing it in the browser (storage's download option; 23 Nov 2026: the
    email's button only played the video)."""
    return url + ("&" if "?" in url else "?") + "download=" + name


def pack_link(day: str, caps: dict, links: dict) -> str:
    """The video pack page on the website (website/pack.html, 28 Nov 2026): saves the videos to the phone's Photos
    through the share sheet, or downloads them on a computer, and copies the caption. Downloads from the email's link
    landed in Chrome's own folder on the iPhone, where neither he nor TikTok could find them."""
    from urllib.parse import urlencode, urlparse
    ref = (urlparse(_base()).hostname or "").split(".")[0]
    ver = (re.search(r"[?&]v=(\d+)", links["tall"]) or [None, ""])[1]
    # No full web address in it: the web host refuses a page address carrying one (406). The page builds the videos'
    # addresses, and the captions say marketnavi.ai, which every app turns into a link anyway.
    bare = lambda c: re.sub(r"https?://", "", c)    # noqa: E731
    return f"{SITE.rstrip('/')}/pack.html?" + urlencode({"d": day, "p": ref, "v": ver, "tk": bare(caps["tiktok"]),
                                                          "fb": bare(caps["facebook"]), "ig": bare(caps["instagram"]),
                                                          "th": bare(caps["threads"])})


def post_email(day: str, caps: dict, links: dict) -> str:
    """The morning pack for posting by hand (TikTok for now): the tall video and its caption."""
    to = os.getenv("SOCIAL_PACK_TO", "").strip()
    if not (to and os.getenv("RESEND_API_KEY")):
        return "skipped (no address)"
    import beta_worker
    from email_brand import render_email
    special = day.startswith(("special-", "shore-"))
    when = "" if special else datetime.fromisoformat(day).strftime("%A %d %B")
    page, plain = render_email(
        caps["_heading"] if special else f"Today's video is ready: {when}",
        ["Open the pack to post it by hand (TikTok, Facebook, Instagram, Threads): it saves the tall or wide video straight to "
         "your phone's Photos, or shares it to the app, and has each app's caption ready to copy. The TikTok caption:",
         caps["tiktok"]],
        button=("Open the video pack", pack_link(day, caps, links)), tone="info",
        footnote=f"Direct downloads: tall {download_link(links['tall'], f'MarketNavi-{day}-tall.mp4')} · "
                 f"wide {download_link(links['wide'], f'MarketNavi-{day}-wide.mp4')}",
        preheader="The video, both sizes, with the TikTok, Facebook, Instagram and Threads captions.")
    subject = caps["_subject"] if special else f"Daily video {when}: posting pack"
    return "sent" if beta_worker._send_resend(to, subject, page, plain) else "failed"


def _youtube_token() -> str:
    cid, sec, ref = (os.getenv(k, "").strip() for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"))
    if not (cid and sec and ref):
        return ""
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": cid, "client_secret": sec, "refresh_token": ref, "grant_type": "refresh_token"})
    if not r.ok:
        raise RuntimeError(f"Google sign-in refused (HTTP {r.status_code}: {r.json().get('error', '')})")
    return r.json()["access_token"]


def check_youtube() -> str:
    """🔑 A read-only test of the YouTube sign-in (11 Dec 2026): gets a fresh access token, lists the permissions it
    carries and reads the channel's video count. Nothing is posted or deleted; no token is printed."""
    token = _youtube_token()
    if not token:
        return "YouTube: not connected (a client id, secret or refresh token is missing)"
    scopes = requests.get("https://oauth2.googleapis.com/tokeninfo", params={"access_token": token}, timeout=30).json().get("scope", "")
    can_delete = any(s.endswith("/auth/youtube") or s.endswith("/auth/youtube.force-ssl") for s in scopes.split())
    r = requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "statistics", "mine": "true"},
                     headers={"Authorization": f"Bearer {token}"}, timeout=30)
    videos = r.json().get("items", [{}])[0].get("statistics", {}).get("videoCount", "?") if r.ok else f"HTTP {r.status_code}"
    return (f"YouTube: signed in; permissions: {', '.join(x.rsplit('/', 1)[-1] for x in scopes.split())}; "
            f"can delete: {'yes' if can_delete else 'NO'}; channel videos: {videos}")


def _youtube_upload(token: str, video_url: str, title: str, description: str, tags: list[str],
                    data: bytes | None = None) -> str:
    """data: the video itself, when the caller already has it (the training videos, 16 Dec 2026); else fetched from
    video_url (the daily videos, from our storage)."""
    data = data if data is not None else fetch_video(video_url)
    meta = {"snippet": {"title": title, "description": description, "tags": tags, "categoryId": "27"},   # Education
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "embeddable": True}}
    start = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                          json=meta, timeout=60, headers={"Authorization": f"Bearer {token}",
                                                          "X-Upload-Content-Type": "video/mp4",
                                                          "X-Upload-Content-Length": str(len(data))})
    if not start.ok:
        raise RuntimeError(f"YouTube refused the upload (HTTP {start.status_code}: {start.text[:160]})")
    done = requests.put(start.headers["Location"], data=data, timeout=600, headers={"Content-Type": "video/mp4"})
    if not done.ok:
        raise RuntimeError(f"YouTube upload failed (HTTP {done.status_code}: {done.text[:160]})")
    body = done.json()
    return f"{body['id']} ({body.get('status', {}).get('privacyStatus', '?')})"


def post_youtube(day: str, caps: dict, links: dict) -> str:
    """The wide video as a normal upload and the tall one as a Short, both public, and their ids in the index the
    website reads (record_youtube)."""
    token = _youtube_token()
    if not token:
        return "skipped (not connected)"
    tags = ["market outlook", "crypto", "stocks", "bitcoin", "trading", "MarketNavi"]
    wide = _youtube_upload(token, links["wide"], caps["youtube_title"], caps["youtube"], tags)
    tall = _youtube_upload(token, links["tall"], (caps["youtube_title"][:88] + " #Shorts"), caps["youtube"], tags)
    if not day.startswith(("special-", "shore-")):
        try:
            record_youtube({day: {"wide": wide.split()[0], "tall": tall.split()[0], "title": caps["youtube_title"]}})
        except Exception as exc:          # the posts are out; only the website's copy of the ids is missing
            print(f"youtube: ids not recorded ({type(exc).__name__})", flush=True)
    return f"posted: video {wide}, Short {tall}"


YT_INDEX = "video/youtube.json"            # {day: {wide, tall, title, at}}: the website shows the newest (8 Dec 2026)
YT_KEEP = 60


def record_youtube(days: dict) -> None:
    """Add each day's YouTube ids (wide video and Short) to the public index the website reads, keeping the newest
    YT_KEEP days."""
    try:
        index = _get(YT_INDEX).json()
        index = index if isinstance(index, dict) else {}
    except Exception:
        index = {}
    for day, ids in days.items():
        if not (re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) and all(re.fullmatch(r"[A-Za-z0-9_-]{11}", ids.get(k) or "")
                                                             for k in ("wide", "tall"))):
            raise ValueError(f"not a day and two YouTube ids: {day}")
        index[day] = {**index.get(day, {}), **ids, "at": index.get(day, {}).get("at") or datetime.now().astimezone().isoformat()}
    index = dict(sorted(index.items())[-YT_KEEP:])
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or ""
    r = requests.post(f"{_base().rstrip('/')}/storage/v1/object/{briefing.BUCKET}/{YT_INDEX}",
                      headers={"Authorization": f"Bearer {key}", "apikey": key, "Content-Type": "application/json",
                               "Cache-Control": "max-age=60", "x-upsert": "true"},
                      data=json.dumps(index).encode(), timeout=30)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"storage refused the index (HTTP {r.status_code})")


SHORE_KEEP = 8          # the videos themselves are kept about eight weeks


def record_shore(day: str, info: dict, wide: str, tall: str) -> None:
    """🏮 A posted Shore Leave, added to the list the app and the website read for their second video tab
    (video/shore.json: {Sunday: its details}; the newest is shown, an older one on its own day in the Logbook)."""
    if not all(re.fullmatch(r"[A-Za-z0-9_-]{11}", v or "") for v in (wide, tall)):
        raise ValueError("not two YouTube ids")
    told = {"day": info["day"], "made_at": info["made_at"], "seconds": info.get("seconds"), "presenter": info.get("presenter"),
            "headline": info.get("headline"), "end": info["figures"]["end"], "youtube": {"wide": wide, "tall": tall}}
    was = _get("video/shore.json")
    if was.status_code not in (200, 400, 404):                       # unread is not empty: never write over it
        raise RuntimeError(f"the Shore Leave list was not read (HTTP {was.status_code})")
    held = was.json() if was.status_code == 200 else {}              # 400 or 404: the first one
    told = dict(sorted({**held, info["day"]: told}.items())[-SHORE_KEEP:])
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or ""
    r = requests.post(f"{_base().rstrip('/')}/storage/v1/object/{briefing.BUCKET}/video/shore.json",
                      headers={"Authorization": f"Bearer {key}", "apikey": key, "Content-Type": "application/json",
                               "Cache-Control": "max-age=60", "x-upsert": "true"}, data=json.dumps(told).encode(), timeout=30)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"storage refused the file (HTTP {r.status_code})")


def _x_auth(method: str, url: str, query: dict | None = None) -> str:
    """An OAuth 1.0a header for the MarketNavi account (JSON and file bodies are not part of the signature)."""
    import base64
    import hashlib
    import hmac
    import secrets as _s
    import time
    from urllib.parse import quote
    key, sec, tok, tsec = (os.getenv(k, "").strip() for k in ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET"))
    o = {"oauth_consumer_key": key, "oauth_nonce": _s.token_hex(16), "oauth_signature_method": "HMAC-SHA1",
         "oauth_timestamp": str(int(time.time())), "oauth_token": tok, "oauth_version": "1.0"}
    q = lambda v: quote(str(v), safe="~")   # noqa: E731
    params = "&".join(f"{q(k)}={q(v)}" for k, v in sorted({**o, **(query or {})}.items()))
    base = "&".join([method.upper(), q(url), q(params)])
    o["oauth_signature"] = base64.b64encode(hmac.new(f"{q(sec)}&{q(tsec)}".encode(), base.encode(), hashlib.sha1).digest()).decode()
    return "OAuth " + ", ".join(f'{q(k)}="{q(v)}"' for k, v in sorted(o.items()))


def post_x(day: str, caps: dict, links: dict, data: bytes | None = None) -> str:
    """The wide video with a short caption, uploaded in chunks (X's media upload), then posted. data: the video itself
    when the caller has it (training videos); else fetched from links["wide"] (the daily videos)."""
    import time
    if not all(os.getenv(k, "").strip() for k in ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET")):
        return "skipped (not connected)"
    data = data if data is not None else fetch_video(links["wide"])
    api = "https://api.x.com/2/media/upload"
    r = requests.post(f"{api}/initialize", timeout=60, headers={"Authorization": _x_auth("POST", f"{api}/initialize")},
                      json={"media_type": "video/mp4", "total_bytes": len(data), "media_category": "tweet_video"})
    if not r.ok:
        me = requests.get("https://api.x.com/2/users/me", timeout=30,
                          headers={"Authorization": _x_auth("GET", "https://api.x.com/2/users/me")})
        who = (me.json().get("data") or {}).get("username", "") if me.ok else ""
        raise RuntimeError(f"X refused the upload (HTTP {r.status_code}); the keys themselves "
                           + (f"work (signed in as @{who})" if who else f"were refused too (HTTP {me.status_code})"))
    mid = r.json()["data"]["id"]
    step = 4 * 1024 * 1024
    for i in range(0, len(data), step):
        url = f"{api}/{mid}/append"
        a = requests.post(url, timeout=120, headers={"Authorization": _x_auth("POST", url)},
                          data={"segment_index": str(i // step)}, files={"media": ("chunk.mp4", data[i:i + step], "video/mp4")})
        if not a.ok:
            raise RuntimeError(f"X upload failed (HTTP {a.status_code}: {a.text[:200]})")
    url = f"{api}/{mid}/finalize"
    f = requests.post(url, timeout=60, headers={"Authorization": _x_auth("POST", url)})
    if not f.ok:
        raise RuntimeError(f"X upload failed at the end (HTTP {f.status_code}: {f.text[:200]})")
    info = (f.json().get("data") or {}).get("processing_info")
    for _ in range(40):
        if not info or info.get("state") in ("succeeded", "failed"):
            break
        time.sleep(int(info.get("check_after_secs") or 3))
        q = {"command": "STATUS", "media_id": mid}
        st = requests.get(api, params=q, timeout=60, headers={"Authorization": _x_auth("GET", api, q)})
        info = (st.json().get("data") or {}).get("processing_info") if st.ok else None
    if info and info.get("state") == "failed":
        raise RuntimeError("X could not process the video")
    t = requests.post("https://api.x.com/2/tweets", timeout=60, json={"text": caps["x"], "media": {"media_ids": [mid]}},
                      headers={"Authorization": _x_auth("POST", "https://api.x.com/2/tweets")})
    if not t.ok:
        raise RuntimeError(f"X refused the post (HTTP {t.status_code}: {t.text[:200]})")
    return f"posted ({t.json()['data']['id']})"


def post_x_text(text: str) -> str:
    """A text post on X (a training video longer than X's 2 min 20 s goes out as its caption and YouTube link)."""
    if not all(os.getenv(k, "").strip() for k in ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET")):
        return "skipped (not connected)"
    t = requests.post("https://api.x.com/2/tweets", timeout=60, json={"text": text},
                      headers={"Authorization": _x_auth("POST", "https://api.x.com/2/tweets")})
    if not t.ok:
        raise RuntimeError(f"X refused the post (HTTP {t.status_code}: {t.text[:200]})")
    return f"posted ({t.json()['data']['id']})"


PLATFORMS = {"telegram": post_telegram, "youtube": post_youtube, "x": post_x, "email": post_email}


# ------------------------------------------------------------------------------------------------ replacing a day's posts
# Angus, 11 Dec 2026: when a day's video is re-made and posted again (an error or issue), delete that day's earlier
# posts once the new ones are up. Every post's id is kept in POSTS_INDEX so they can be found again.

POSTS_INDEX = "video/posts.json"           # {day: [{"platform", "ids", "at"}]}
POSTS_KEEP = 60


def post_ids(platform: str, result: str) -> list[str]:
    """The ids a platform's result line names: Telegram's message, YouTube's video and Short, X's post."""
    if not str(result).startswith("posted"):
        return []
    pats = {"telegram": r"msg (\d+)", "youtube": r"([A-Za-z0-9_-]{11}) \(", "x": r"\((\d+)\)"}
    return re.findall(pats[platform], result) if platform in pats else []


def _put_json(path: str, value) -> None:
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or ""
    r = requests.post(f"{_base().rstrip('/')}/storage/v1/object/{briefing.BUCKET}/{path}",
                      headers={"Authorization": f"Bearer {key}", "apikey": key, "Content-Type": "application/json",
                               "Cache-Control": "max-age=60", "x-upsert": "true"},
                      data=json.dumps(value).encode(), timeout=30)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"storage refused {path} (HTTP {r.status_code})")


def load_posts() -> dict:
    try:
        got = _get(POSTS_INDEX).json()
        return got if isinstance(got, dict) else {}
    except Exception:
        return {}


def record_posts(day: str, done: dict[str, list[str]], index: dict | None = None) -> None:
    """Replace the day's recorded posts with these (platform: ids)."""
    index = load_posts() if index is None else index
    index[day] = [{"platform": p, "ids": ids, "at": datetime.now().astimezone().isoformat()} for p, ids in done.items() if ids]
    _put_json(POSTS_INDEX, dict(sorted(index.items(), key=lambda kv: kv[0].removeprefix("shore-"))[-POSTS_KEEP:]))


def earlier_posts(day: str, extra: str = "") -> dict[str, list[str]]:
    """The day's posts before this run: the posts index, YouTube's index (kept since 8 Dec), and ids given by hand
    ("x=ID;youtube=ID,ID;telegram=ID")."""
    old: dict[str, list[str]] = {}
    for e in load_posts().get(day, []):
        old.setdefault(e.get("platform"), []).extend(e.get("ids") or [])
    try:
        yt = (_get(YT_INDEX).json() or {}).get(day) or {}
        old.setdefault("youtube", []).extend(v for v in (yt.get("wide"), yt.get("tall")) if v)
    except Exception:
        pass
    for part in filter(None, (extra or "").split(";")):
        p, _, ids = part.partition("=")
        old.setdefault(p.strip(), []).extend(i.strip() for i in ids.split(",") if i.strip())
    return {p: list(dict.fromkeys(ids)) for p, ids in old.items() if p}


def delete_post(platform: str, pid: str) -> str:
    if platform == "telegram":
        token, chat = os.getenv("TELEGRAM_BOT_TOKEN", "").strip(), os.getenv("TELEGRAM_CHANNEL", "").strip()
        r = requests.post(f"https://api.telegram.org/bot{token}/deleteMessage", timeout=30,
                          data={"chat_id": chat, "message_id": pid})
        return "deleted" if r.ok and r.json().get("ok") else f"not deleted (HTTP {r.status_code}: {r.text[:120]})"
    if platform == "youtube":
        r = requests.delete("https://www.googleapis.com/youtube/v3/videos", params={"id": pid}, timeout=30,
                            headers={"Authorization": f"Bearer {_youtube_token()}"})
        return "deleted" if r.status_code == 204 else f"not deleted (HTTP {r.status_code}: {r.text[:160]})"
    if platform == "x":
        url = f"https://api.x.com/2/tweets/{pid}"
        r = requests.delete(url, timeout=30, headers={"Authorization": _x_auth("DELETE", url)})
        return "deleted" if r.ok else f"not deleted (HTTP {r.status_code}: {r.text[:160]})"
    return "not a platform with posts"


X_VIDEO_SECONDS = 139                      # the longest video X takes from our account
POST_AT_HOUR = 8                           # 08:00 Bangkok (Angus, 23 Nov 2026): the video is made earlier, posted then
POST_ZONE = "Asia/Bangkok"
POST_FROM = "2026-11-24"                   # the first day posted this way (Monday 23 Nov was handled by hand)


def due(now: datetime | None = None) -> str:
    """Today's day (YYYY-MM-DD, Bangkok) when its video should be posted now: from 08:00, once the video is
    published, and not posted yet. "" otherwise. The 5-minute worker (alerts.yml) asks this."""
    from zoneinfo import ZoneInfo

    local = (now or datetime.now(ZoneInfo(POST_ZONE))).astimezone(ZoneInfo(POST_ZONE))
    if local.hour < POST_AT_HOUR:
        return ""
    day = local.date().isoformat()
    if day < POST_FROM:
        return ""
    try:
        meta = _get("video/videos.json").json()
    except Exception:
        return ""
    if day not in meta or _get(f"video/{day}.posted").status_code == 200:
        return ""
    stopped = _get(f"video/{day}.stopped")            # wrong figures (wrong_figures); a re-made one is free to go
    if stopped.status_code == 200 and stopped.text.strip() == str(meta[day].get("made_at")):
        return ""
    if held(day):
        return ""
    return day


SHORE_HOURS = (8, 13)        # Sundays, UTC: made from 15:00 in Bangkok, tried again until 21:00


def shore_due(now: datetime | None = None) -> str:
    """🏮 This Sunday (YYYY-MM-DD) when its Shore Leave should be made and posted now: Sundays from 15:00 in Bangkok, until it is
    posted (27 Dec 2026, Angus: "Just post automatically"). "" otherwise, also when it can't be told whether it was posted.
    The 5-minute worker (alerts.yml) asks this."""
    from datetime import timezone

    at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if at.weekday() != 6 or not SHORE_HOURS[0] <= at.hour <= SHORE_HOURS[1]:
        return ""
    day = at.date().isoformat()
    try:
        return day if _get(f"video/shore-{day}.posted").status_code in (400, 404) else ""
    except Exception:
        return ""


def held(day: str) -> bool:
    """True when the owner pressed Hold on this day's video (Admin → Bulletins → Today's video; app_settings row
    "video_hold": {"<day>": true}). Backend audit, 2 Dec 2026: he gets an email to check it before the post."""
    url, key = os.getenv("SUPABASE_URL", "").rstrip("/"), os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not (url and key):
        return False
    try:
        import requests

        r = requests.get(f"{url}/rest/v1/app_settings", params={"select": "value", "key": "eq.video_hold"},
                         headers={"apikey": key, "Authorization": f"Bearer {key}"}, timeout=15)
        rows = r.json() if r.ok else []
        return bool(((rows[0] or {}).get("value") or {}).get(day)) if rows else False
    except Exception:
        return False


def wrong_figures(day: str, check=None) -> str:
    """🛑 The last stop before the world sees it (27 Dec 2026, Angus: "when will you deliver a workflow that reliably
    delivers something correct?"): the video's own 24-hour moves held against the exchange. "" when they match (or the
    exchange can't be asked); otherwise what is wrong, and the video isn't posted."""
    try:
        if check is None:
            from datetime import timezone

            from supabase import create_client

            import admin_watch

            db = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
            line = admin_watch.video_line(db, datetime.now(timezone.utc), day=day)
        else:
            line = check(day)
    except Exception as exc:
        line = f"not read ({type(exc).__name__})"
    print(line, flush=True)
    return line if "PROBLEM" in line else ""


def stop(day: str, made_at, why: str) -> None:
    """Leave the video unposted until it is made again, and tell the owner once."""
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or ""
    requests.post(f"{_base().rstrip('/')}/storage/v1/object/{briefing.BUCKET}/video/{day}.stopped",
                  headers={"Authorization": f"Bearer {key}", "apikey": key, "Content-Type": "text/plain", "Cache-Control": "max-age=60",
                           "x-upsert": "true"}, data=str(made_at).encode(), timeout=30)
    import freshness

    freshness.tell("Today's video was not posted", [f"Its figures don't match the market. {why}", "It stays unposted until it is made again."],
                   tone="info")


def claim(day: str) -> bool:
    """Mark the day as posted before anything goes out, so two runs can never post it twice. True when this run
    claimed it; False when another already had (the storage refuses to overwrite the marker)."""
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or ""
    r = requests.post(f"{_base().rstrip('/')}/storage/v1/object/{briefing.BUCKET}/video/{day}.posted",
                      headers={"Authorization": f"Bearer {key}", "apikey": key, "Content-Type": "text/plain",
                               "x-upsert": "false"}, data=datetime.now().isoformat().encode(), timeout=30)
    return r.status_code in (200, 201)


def main() -> int:
    a = sys.argv
    if "--record-youtube" in a:              # "2026-12-07=WIDEID,TALLID;…": ids posted before the index existed
        pairs = {}
        for part in a[a.index("--record-youtube") + 1].split(";"):
            d, _, ids = part.strip().partition("=")
            w, _, t = ids.partition(",")
            pairs[d.strip()] = {"wide": w.strip(), "tall": t.strip()}
        for d in [d for d in pairs if d.startswith("shore-")]:
            ids = pairs.pop(d)
            record_shore(d, _get(f"video/{d}.json").json(), ids["wide"], ids["tall"])
            print(f"Recorded {d} for the app and the website.")
        if not pairs:
            return 0
        record_youtube(pairs)
        print(f"Recorded {len(pairs)} days.")
        return 0
    if "--check-youtube" in a:
        print(check_youtube())
        return 0
    if "--shore-due" in a:
        print(shore_due() or "0")
        return 0
    if "--due" in a:
        print(due() or "0")
        return 0
    day = a[a.index("--day") + 1] if "--day" in a else None
    only = set(a[a.index("--only") + 1].split(",")) if "--only" in a else set(PLATFORMS)
    if "--special" in a:                     # 📢 a published bulletin's special video (special_video.py)
        day = f"special-{int(a[a.index('--special') + 1])}"
    if day is None and "--special" not in a:
        day = max(_get("video/videos.json").json())
    shore = None
    if str(day or "").startswith("shore-"):  # 🏮 the weekly video (weekly_video.py): everything it needs is read first
        import weekly_video

        shore = _get(f"video/{day}.json").json()
        caps, links = shore_captions(shore), urls(day, shore.get("made_at"))
        wrong = weekly_video.recheck(shore["figures"])      # unread, missing or different: none of them may pass
        print("Figures: " + ("; ".join(wrong) or "every one the same as the market's"), flush=True)
        if wrong:
            print(f"{day}: NOT posted.")
            return 1
        for end in ("wide", "tall"):                        # before the day is claimed, so a storage fault can be tried again
            fetch_video(links[end])
    elif day and not str(day).startswith("special-") and "--anyway" not in a:
        why = wrong_figures(day)
        if why:
            stop(day, _get("video/videos.json").json().get(day, {}).get("made_at"), why)
            print(f"{day}: NOT posted.")
            return 1
    if "--claim" in a:
        if not day or not claim(day):
            print(f"{day or 'No day'}: already posted (or no day given); nothing sent.")
            return 0
    if shore:
        pass
    elif day and day.startswith("special-"):
        entry = _get(f"video/{day}.json").json()
        caps, links = special_captions(entry), urls(day, entry.get("made_at"))
    else:
        day, entry, words = latest(day)
        caps, links = captions(day, entry, words), urls(day, entry.get("made_at"))
    replace = "--replace" in a and not day.startswith("special-")
    old = earlier_posts(day, a[a.index("--old") + 1] if "--old" in a else "") if replace else {}
    done: dict[str, list[str]] = {}
    failed = []
    for name, post in PLATFORMS.items():
        if name not in only:
            continue
        if name == "email" and day.startswith("special-"):    # its pack is in the "published" email (17 Dec 2026)
            continue
        try:
            if name == "x" and shore and float(shore.get("seconds") or 0) > X_VIDEO_SECONDS:
                tube = (done.get("youtube") or [None])[0]      # too long for X: the words, with the video on YouTube
                result = post_x_text(caps["x"].replace(SITE, f"https://youtu.be/{tube}") if tube else caps["x"])
            else:
                result = post(day, caps, links)
            print(f"{name}: {result}", flush=True)
            done[name] = post_ids(name, result)
        except Exception as exc:
            print(f"{name}: failed ({type(exc).__name__}: {str(exc)[:240]})", flush=True)
            failed.append(name)
    if shore and len(done.get("youtube") or []) == 2:
        try:
            record_shore(day, shore, *done["youtube"])
            print("app and website: Shore Leave is the newest in the second video tab", flush=True)
        except Exception as exc:
            print(f"app and website: Shore Leave NOT put in ({type(exc).__name__})", flush=True)
    if not day.startswith("special-"):
        try:
            index = load_posts()
            kept = {e["platform"]: e["ids"] for e in index.get(day, []) if e.get("platform") not in done or not done[e["platform"]]}
            record_posts(day, {**({} if replace else kept), **{p: i for p, i in done.items() if i}}, index)
        except Exception as exc:
            print(f"post ids not recorded ({type(exc).__name__})", flush=True)
    for platform, ids in old.items():            # only where the new post went out
        if not done.get(platform):
            if ids:
                print(f"{platform}: earlier post kept (no new post)", flush=True)
            continue
        for pid in ids:
            if pid in done[platform]:
                continue
            try:
                print(f"{platform}: earlier post {pid} {delete_post(platform, pid)}", flush=True)
            except Exception as exc:
                print(f"{platform}: earlier post {pid} not deleted ({type(exc).__name__})", flush=True)
    return 1 if failed else 0           # a red run, so the daily check sees a post that never went out


if __name__ == "__main__":
    sys.exit(main())
