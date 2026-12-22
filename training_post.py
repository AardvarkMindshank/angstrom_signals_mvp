"""🎬 The training videos on MarketNavi's socials, two a week (8 Dec 2026).

video/training/posting.json holds the order, the days (Tuesday and Friday from 15 Dec 2026, 20:00 Bangkok) and a
caption per video; a video goes out only once Angus has approved its caption ("approved": true). Each slot posts the
next approved video not yet posted:

  - YouTube: the full video, public, in the Education category;
  - X and Telegram: the video with a short caption;
  - email to Angus: the captions and download link for Facebook, Instagram, Threads and TikTok, by hand.

A marker in storage (video/training-<slug>.posted) is written before anything goes out, so a video is never posted
twice. The video files come from the reports branch, where the recording pipeline stores them (16 Dec 2026; the website
copy, marketnavi.ai/videos/training/<slug>.mp4, is for people only: the email's download button).

    python training_post.py --show            # the next video and its posts, nothing sent
    python training_post.py --due             # the slug due now, or "0"
    python training_post.py [--slug g1-welcome] [--only youtube,x,telegram,email]
    python training_post.py --reset g1-welcome [--youtube VIDEOID]   # undo a failed post (delete it, clear the mark)
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

import social_post

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "video" / "training" / "posting.json"
VIDEO_URL = "https://marketnavi.ai/videos/training/{slug}.mp4"
ZONE = ZoneInfo("Asia/Bangkok")
DAYS = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
CLOSE = "Free during the beta, 30 founding seats: marketnavi.ai/beta.html"


def plan() -> dict:
    return json.loads(PLAN.read_text())


def meta(slug: str) -> dict:
    return json.loads((ROOT / "video" / "training" / f"{slug}.json").read_text())


def slots_until(p: dict, now: datetime) -> int:
    """How many posting slots (Tuesday and Friday at the hour, Bangkok) have come since the start, up to now."""
    day = datetime.fromisoformat(p["start"]).replace(tzinfo=ZONE)
    want = {DAYS[d] for d in p["days"]}
    n = 0
    while day <= now:
        if day.weekday() in want and day.replace(hour=p["hour"]) <= now:
            n += 1
        day += timedelta(days=1)
    return n


def posted(slug: str) -> bool:
    try:
        return social_post._get(f"video/training-{slug}.posted").status_code == 200
    except Exception:
        return True                      # can't tell: don't risk posting twice


def due(now: datetime | None = None) -> str:
    """The next approved, unposted video when a slot has come that hasn't been used; "" otherwise."""
    p = plan()
    now = (now or datetime.now(ZONE)).astimezone(ZONE)
    slots = slots_until(p, now)
    if not slots:
        return ""
    done = [v for v in p["videos"] if posted(v["slug"])]
    if len(done) >= slots:
        return ""
    nxt = next((v for v in p["videos"] if v not in done), None)
    return nxt["slug"] if nxt and nxt.get("approved") and nxt.get("text") else ""


def claim(slug: str) -> bool:
    return social_post.claim(f"training-{slug}")


def captions(slug: str) -> dict[str, str]:
    m = meta(slug)
    item = next(v for v in plan()["videos"] if v["slug"] == slug)
    text, title = item["text"].strip(), m["title"]
    head = f"🎬 {title}"
    lead = item.get("lead", "").strip()             # e.g. the series opener on the first post (Angus, 8 Dec 2026)
    body = f"{lead}\n\n{text}" if lead else text
    long = f"{head}\n\n{body}\n\n{CLOSE}\n\nFor information only. Not financial advice."
    import re
    keep = ""                                       # X: as many whole sentences as fit in its 280 characters
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        trial = f"{keep} {sentence}".strip()
        if len(f"{head}\n\n{trial}\n\n{CLOSE}") > 270 and keep:
            break
        keep = trial
    x = f"{item['x'].strip()}\n\n{CLOSE}" if item.get("x") else f"{head}\n\n{keep}\n\n{CLOSE}"
    youtube = (f"{body}\n\nPart of the MarketNavi training series \"{m.get('series', '')}\". All the training videos: "
               f"https://marketnavi.ai/videos/training/\n\n{CLOSE.replace('marketnavi.ai', 'https://marketnavi.ai')}\n\n"
               "For information only. Not financial advice.")
    return {"title": f"{title} | MarketNavi training"[:100], "youtube": youtube, "x": x, "long": long,
            "instagram": f"{head} ⚓ {body} Free during the beta, 30 founding seats: link in bio. For information only. "
                         "Not financial advice. #trading #crypto #stocks #MarketNavi"}


# ---- the video itself (16 Dec 2026). The first post (the Welcome tour, 15 Dec) failed everywhere: the job fetched the
# video from the website, whose host (HostGator) hands scripts an error page, YouTube took that as a "video" it couldn't
# process, X refused it, and Telegram, given a link, fetches at most 20 MB (the tour is 44 MB). Now the job reads the
# video from where the recording pipeline stores it (the reports branch, as video-publish does), checks it is an MP4,
# and hands the file itself to every platform. The website copy is only for people (the email's download button).
TELEGRAM_MAX_BYTES = 50 * 1000 * 1000    # Telegram's largest file a bot may send
X_MAX_SECONDS = 140          # X's longest video for our account (2 min 20 s): longer ones go out as a YouTube link
_VIDEO: dict = {}


def video_bytes(slug: str) -> bytes:
    if slug in _VIDEO:
        return _VIDEO[slug]
    import subprocess
    line = next((ln.strip() for ln in (ROOT / "video" / "publish.txt").read_text().splitlines()
                 if ln.strip().endswith("/" + slug) and not ln.strip().startswith("#")), "")
    if not line:
        raise RuntimeError(f"{slug} is not in video/publish.txt")
    # no file contents up front (the reports branch holds over 10 GB of recordings): git show then downloads only this one
    subprocess.run(["git", "fetch", "-q", "--depth=1", "--filter=blob:none", "origin", "reports"], cwd=ROOT, check=True,
                   timeout=600)
    data = subprocess.run(["git", "show", f"origin/reports:{line}/video.mp4"], cwd=ROOT, check=True,
                          capture_output=True, timeout=600).stdout
    if len(data) < 1_000_000 or data[4:8] != b"ftyp":
        raise RuntimeError(f"{slug}: what was read is not an MP4 video ({len(data)} bytes)")
    if len(data) > TELEGRAM_MAX_BYTES:
        raise RuntimeError(f"{slug}: {len(data) / 1e6:.1f} MB, over Telegram's 50 MB for a bot's upload")
    _VIDEO[slug] = data
    return data


def mp4_seconds(data: bytes) -> float:
    """The video's length from its MP4 header (the mvhd box), without any extra tool."""
    import struct
    i = data.find(b"mvhd")
    if i < 0:
        return 0.0
    version = data[i + 4]
    if version == 1:
        scale, length = struct.unpack(">IQ", data[i + 24:i + 36])
    else:
        scale, length = struct.unpack(">II", data[i + 16:i + 24])
    return length / scale if scale else 0.0


_POSTED: dict = {}


def post_youtube(slug: str, caps: dict, url: str) -> str:
    token = social_post._youtube_token()
    if not token:
        return "skipped (not connected)"
    done = social_post._youtube_upload(token, url, caps["title"], caps["youtube"],
                                       ["MarketNavi", "trading", "crypto", "stocks", "tutorial"], data=video_bytes(slug))
    _POSTED["youtube"] = done.split()[0]
    return "posted " + done


def x_link_text(caps: dict, video_id: str) -> str:
    """The X post for a video too long for X: its caption with the YouTube link, inside X's 280 characters (X counts
    any link as 23)."""
    link = f"▶️ Watch: https://youtu.be/{video_id}"
    text = caps["x"].replace(f"\n\n{CLOSE}", "")
    full = f"{text}\n\n{link}\n\n{CLOSE}"
    counted = len(full) - len(f"https://youtu.be/{video_id}") + 23 - len("marketnavi.ai/beta.html") + 23
    return full if counted <= 280 else f"{text}\n\n{link}"


def post_x(slug: str, caps: dict, url: str) -> str:
    data = video_bytes(slug)
    if 0 < mp4_seconds(data) <= X_MAX_SECONDS:        # an unknown length (0) counts as too long
        return social_post.post_x(slug, {"x": caps["x"]}, {"wide": url}, data=data)
    if not _POSTED.get("youtube"):
        return f"skipped (longer than {X_MAX_SECONDS} s for X, and no YouTube link to post instead)"
    return "link " + social_post.post_x_text(x_link_text(caps, _POSTED["youtube"]))


def post_telegram(slug: str, caps: dict, url: str) -> str:
    """The file itself (Telegram takes up to 50 MB from a bot; a link only up to 20 MB, Angus approved 16 Dec 2026)."""
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN", "").strip(), os.getenv("TELEGRAM_CHANNEL", "").strip()
    if not (token and chat):
        return "skipped (not connected)"
    r = requests.post(f"https://api.telegram.org/bot{token}/sendVideo", timeout=600, data={
        "chat_id": chat, "caption": caps["long"][:1000], "supports_streaming": "true"},
        files={"video": (f"MarketNavi-{slug}.mp4", video_bytes(slug), "video/mp4")})
    ok = r.ok and r.json().get("ok")
    return "posted" if ok else f"failed (HTTP {r.status_code}: {r.text[:160].replace(token, '***')})"


def pack_link(slug: str, caps: dict) -> str:
    """The same video pack page as the daily video's email (website/pack.html, t=<slug>), so this email has the same
    Copy buttons and Save to Photos (22 Dec 2026, Angus: the emails must be consistent)."""
    import re
    from urllib.parse import urlencode
    bare = lambda c: re.sub(r"https?://", "", c)    # noqa: E731  (the web host refuses a full address in a link: 406)
    return f"{social_post.SITE.rstrip('/')}/pack.html?" + urlencode(
        {"t": slug, "n": meta(slug)["title"], "fb": bare(caps["long"]), "th": bare(caps["long"]),
         "ig": bare(caps["instagram"]), "tk": bare(caps["instagram"])})


def post_email(slug: str, caps: dict, url: str) -> str:
    import html
    to = os.getenv("SOCIAL_PACK_TO", "").strip()
    if not (to and os.getenv("RESEND_API_KEY")):
        return "skipped (no address)"
    import beta_worker
    from email_brand import render_email
    box = lambda t, x: f"<strong>{t}</strong><br>" + html.escape(x).replace("\n", "<br>")  # noqa: E731
    page, plain = render_email(
        f"Training video: {meta(slug)['title']}",
        ["YouTube, X and Telegram are posted already. Open the pack to post it by hand (Facebook, Instagram, Threads, "
         "TikTok): it saves the video to your phone's Photos or shares it to the app, and has each app's caption with "
         "its own Copy button.", box("Facebook and Threads", caps["long"]), box("Instagram and TikTok", caps["instagram"])],
        button=("Open the video pack", pack_link(slug, caps)), tone="info",
        footnote=f"Direct download: {social_post.download_link(url, f'MarketNavi-{slug}.mp4')}",
        preheader="Today's training video, with captions to copy for posting by hand.")
    return "sent" if beta_worker._send_resend(to, f"Training video: {meta(slug)['title']}", page, plain) else "failed"


PLATFORMS = {"youtube": post_youtube, "x": post_x, "telegram": post_telegram, "email": post_email}


def reset(slug: str, youtube_id: str = "") -> int:
    """🧹 Undo a failed post (16 Dec 2026, Angus: the Welcome tour reached YouTube as a broken file): delete its YouTube
    upload and clear its "already posted" mark, so it can go out again once approved."""
    if youtube_id:
        print(f"youtube {youtube_id}: {social_post.delete_post('youtube', youtube_id)}", flush=True)
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or ""
    r = requests.delete(f"{social_post._base().rstrip('/')}/storage/v1/object/{social_post.briefing.BUCKET}/"
                        f"video/training-{slug}.posted", headers={"Authorization": f"Bearer {key}", "apikey": key},
                        timeout=30)
    print(f"{slug}: posted mark {'cleared' if r.ok else f'not cleared (HTTP {r.status_code})'}", flush=True)
    return 0 if r.ok else 1


def main() -> int:
    a = sys.argv
    if "--reset" in a:
        return reset(a[a.index("--reset") + 1], a[a.index("--youtube") + 1] if "--youtube" in a else "")
    if "--due" in a:
        print(due() or "0")
        return 0
    slug = a[a.index("--slug") + 1] if "--slug" in a else None
    if "--show" in a:
        slug = slug or next((v["slug"] for v in plan()["videos"] if not posted(v["slug"])), "")
        for k, v in captions(slug).items():
            print(f"--- {k}\n{v}\n")
        return 0
    slug = slug or due()
    if not slug:
        print("Nothing due.")
        return 0
    item = next((v for v in plan()["videos"] if v["slug"] == slug), None)
    if not item or not item.get("approved"):
        print(f"{slug}: not approved yet; nothing sent.")
        return 0
    try:
        video_bytes(slug)              # read and check the video first: a bad read posts nothing and keeps the slot
    except Exception as exc:
        print(f"{slug}: video not read ({type(exc).__name__}: {str(exc)[:200]}); nothing sent.")
        return 1
    if not claim(slug):
        print(f"{slug}: already posted; nothing sent.")
        return 0
    url, caps = VIDEO_URL.format(slug=slug), captions(slug)
    only = set(a[a.index("--only") + 1].split(",")) if "--only" in a else set(PLATFORMS)
    for name, post in PLATFORMS.items():
        if name in only:
            try:
                print(f"{name}: {post(slug, caps, url)}", flush=True)
            except Exception as exc:
                print(f"{name}: failed ({type(exc).__name__}: {str(exc)[:240]})", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
