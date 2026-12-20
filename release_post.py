"""📣 A release's "What's new" post on MarketNavi's socials (8 Dec 2026), from releases/releases.json.

The release notes are written once; this turns the newest (or a named) release into posts in the pattern Angus approved
on 8 Dec 2026: a short post (X, Threads), a longer one (Telegram, Facebook) and Instagram carousel captions.
Telegram and X are posted automatically; Facebook, YouTube, Instagram and Threads come to Angus by email to post by hand
(YouTube's posts API is a closed pilot until 2027, checked 8 Dec 2026).

    python release_post.py --show [--version 2026.12.2]           # print the posts, send nothing
    python release_post.py [--version 2026.12.2] [--only telegram,x,email]
    python release_post.py --pack --version 2026.12.4 --slides <carousel folder>   # writes the website's release pack

Run by hand from the Social post workflow (input "release"), never on a schedule.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
SITE = "marketnavi.ai"
NEWS = f"{SITE}/whats-new.html"
BETA = f"{SITE}/beta.html"
SEATS = "30 founding seats"
EMOJI = {"message-circle": "💬", "bell": "🔔", "users": "🧭", "sailboat": "⛵", "briefcase": "💼", "zap": "⚡",
         "map": "🗺️", "radar": "📡", "activity": "📈", "camera": "📷", "flame": "🔥", "funnel": "🔻"}
SOCIAL_PAGES = {"social", "chat", "mentions", "crew", "journal"}   # pages with members on them ("card" is a crew character)
TAGS = "#markets #stocks #crypto #bitcoin #trading"   # the daily video's set (social_post.TAGS["base"], 20 Dec 2026)
PACK = f"https://{SITE}/release-pack.html"           # the page to copy each post and save the pictures (20 Dec 2026)


def _en(v) -> str:
    return str(v.get("en") or "") if isinstance(v, dict) else str(v or "")


def release(version: str | None = None) -> dict:
    data = json.loads((ROOT / "releases" / "releases.json").read_text())
    for r in data["releases"]:
        if not version or r["version"] == version:
            return r
    raise SystemExit(f"No release {version} in releases/releases.json")


def _short_list(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def posts(rel: dict) -> dict[str, str]:
    """The three approved shapes, filled from the release's English notes."""
    v, summary = rel["version"], _en(rel.get("summary")).rstrip(".")
    hl = rel.get("highlights") or []
    titles = [_en(h.get("title")) for h in hl]
    lead = _en(hl[0].get("text")) if hl else summary + "."
    others = [t[0].lower() + t[1:] for t in titles[1:]]
    short = (f"⚓ MarketNavi {v} is out.\n\n{lead}" + (f" Plus {_short_list(others)}." if others else "")
             + f"\n\nWhat's new: {NEWS}\nFree during the beta, {SEATS}: {BETA}")
    blocks = [f"{EMOJI.get(h.get('icon'), '✨')} {_en(h.get('title'))}: {_en(h.get('text'))}" for h in hl]
    news = [_en(x).rstrip(".") for x in (rel.get("new") or [])][:3]
    also = (f"\n\nAlso new: {_short_list([n[0].lower() + n[1:] for n in news])}." if news else "")
    long = (f"⚓ MarketNavi {v} is out. {'Four' if len(hl) == 4 else len(hl)} things worth knowing:\n\n" + "\n\n".join(blocks) + also
            + f"\n\nFull notes: {NEWS}\nMarketNavi is free during the beta, and founding testers get 50% off their first year. "
              f"{SEATS[0].upper() + SEATS[1:]}: {BETA}\n\nFor information only. Not financial advice.")
    slides = [f"Slide 1: MarketNavi {v}: what's new"] + [f"Slide {i + 2}: {t}. {_en(h.get('text'))}" for i, (t, h) in enumerate(zip(titles, hl))]
    slides.append(f"Slide {len(slides) + 1}: Free during the beta. {SEATS[0].upper() + SEATS[1:]}. Link in bio.")
    caption = (f"MarketNavi {v} is out ⚓ {summary}. Free during the beta, {SEATS}: link in bio. "
               f"For information only. Not financial advice.\n\n{TAGS}")
    return {"short": short, "long": long, "instagram": caption, "slides": "\n".join(slides)}


def texts(rel: dict) -> dict[str, str]:
    """The release's own approved posts (releases.json "social"), else ones made from its notes."""
    made = posts(rel)
    own = {k: v for k, v in (rel.get("social") or {}).items() if not k.startswith("_") and v}
    out = {**made, **own}
    out.setdefault("x", out["short"])
    # Hashtags as the daily video has them (20 Dec 2026): Facebook, YouTube and Instagram; none on Telegram or Threads.
    out.setdefault("facebook", out["long"] + "\n\n" + TAGS)
    out.setdefault("youtube", out["facebook"])
    out.setdefault("threads", out["short"])
    return out


def pack(rel: dict, slides: Path | None = None) -> Path:
    """The release pack on the website (website/release-pack.html?v=VERSION, 20 Dec 2026): each post with its own Copy
    button, and the picture and carousel slides to save to the phone's Photos. Writes website/releases/VERSION/ (the
    picture, the slides and pack.json, not kept in the repo); the Social post workflow's release run uploads it."""
    import shutil
    v = rel["version"]
    out = ROOT / "website" / "releases" / v
    out.mkdir(parents=True, exist_ok=True)
    p = texts(rel)
    pic = rel.get("image")
    if pic:
        shutil.copyfile(ROOT / pic, out / Path(pic).name)
    names = []
    for f in sorted((slides or out).glob(f"MarketNavi-{v}-*.jpg"), key=lambda f: int(f.stem.rsplit("-", 1)[1])):
        if f.parent != out:
            shutil.copyfile(f, out / f.name)
        names.append(f.name)
    data = {"version": v, "date": rel.get("date", ""), "picture": Path(pic).name if pic else "", "slides": names, "posts": [
        ["Facebook", "The longer post, with the picture", p["facebook"]],
        ["Instagram", "The caption, with the carousel slides", p["instagram"]],
        ["Threads", "With the picture", p["threads"]],
        ["YouTube", "Community post, with the slides", p["youtube"]]]}
    (out / "pack.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    return out


def image(rel: dict) -> tuple[bytes, str, str] | None:
    """The release's picture (releases.json "image": a file in the repo, 20 Dec 2026), as (bytes, file name, type)."""
    path = rel.get("image")
    if not path:
        return None
    f = (ROOT / path).resolve()
    if ROOT not in f.parents or not f.is_file():
        raise SystemExit(f"Release image not found: {path}")
    return f.read_bytes(), f.name, "image/png" if f.suffix.lower() == ".png" else "image/jpeg"


def post_telegram(rel: dict, p: dict) -> str:
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN", "").strip(), os.getenv("TELEGRAM_CHANNEL", "").strip()
    if not (token and chat):
        return "skipped (not connected)"
    pic = image(rel)
    if pic:                                  # the picture, with the post as its caption when it fits (1,024 characters)
        long = p["long"]
        r = requests.post(f"https://api.telegram.org/bot{token}/sendPhoto", timeout=120,
                          data={"chat_id": chat, **({"caption": long} if len(long) <= 1024 else {})},
                          files={"photo": (pic[1], pic[0], pic[2])})
        if not (r.ok and r.json().get("ok")):
            return f"failed (HTTP {r.status_code})"
        if len(long) <= 1024:
            return "posted (with picture)"
    r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=60,
                      data={"chat_id": chat, "text": p["long"][:4000], "disable_web_page_preview": "false"})
    return "posted" if r.ok and r.json().get("ok") else f"failed (HTTP {r.status_code})"


def post_x(rel: dict, p: dict) -> str:
    import social_post
    if not all(os.getenv(k, "").strip() for k in ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET")):
        return "skipped (not connected)"
    url = "https://api.x.com/2/tweets"
    body = {"text": p["x"][:280]}
    pic = image(rel)
    if pic:                                  # the picture, uploaded first (X's media upload, as the daily videos are)
        body["media"] = {"media_ids": [x_upload(pic)]}
    t = requests.post(url, timeout=60, json=body, headers={"Authorization": social_post._x_auth("POST", url)})
    return f"posted ({t.json()['data']['id']})" if t.ok else f"failed (HTTP {t.status_code}: {t.text[:160]})"


def x_upload(pic: tuple[bytes, str, str]) -> str:
    import social_post
    data, name, kind = pic
    api = "https://api.x.com/2/media/upload"
    r = requests.post(f"{api}/initialize", timeout=60, headers={"Authorization": social_post._x_auth("POST", f"{api}/initialize")},
                      json={"media_type": kind, "total_bytes": len(data), "media_category": "tweet_image"})
    if not r.ok:
        raise RuntimeError(f"X refused the picture (HTTP {r.status_code}: {r.text[:160]})")
    mid = r.json()["data"]["id"]
    url = f"{api}/{mid}/append"
    a = requests.post(url, timeout=120, headers={"Authorization": social_post._x_auth("POST", url)},
                      data={"segment_index": "0"}, files={"media": (name, data, kind)})
    if not a.ok:
        raise RuntimeError(f"X picture upload failed (HTTP {a.status_code}: {a.text[:160]})")
    url = f"{api}/{mid}/finalize"
    f = requests.post(url, timeout=60, headers={"Authorization": social_post._x_auth("POST", url)})
    if not f.ok:
        raise RuntimeError(f"X picture upload failed at the end (HTTP {f.status_code}: {f.text[:160]})")
    return mid


def post_email(rel: dict, p: dict) -> str:
    """Facebook, Instagram, Threads and YouTube by hand: a link to the release pack (pack()), each post ready to copy."""
    try:                                     # the pack must be live before the email points at it (the web host
        r = requests.get(f"https://{SITE}/releases/{rel['version']}/pack.json", timeout=30,   # refuses bare scripts)
                         headers={"User-Agent": "Mozilla/5.0 (MarketNavi release check)", "Accept": "application/json"})
        why = "" if r.ok and r.json().get("version") == rel["version"] else f"HTTP {r.status_code}"
    except (requests.RequestException, ValueError) as exc:
        why = type(exc).__name__
    if why:
        return f"skipped (the release pack isn't on the website: {why})"
    to = os.getenv("SOCIAL_PACK_TO", "").strip()
    if not (to and os.getenv("RESEND_API_KEY")):
        return "skipped (no address)"
    import beta_worker
    from email_brand import render_email
    v = rel["version"]
    page, plain = render_email(
        f"Release {v}: posts to share",
        ["Telegram and X are posted already. Open the pack to post the rest by hand (Facebook, Instagram, Threads, "
         "YouTube): each post has its own Copy button, and the picture and carousel slides save straight to your Photos.",
         "On the iPhone: tap Save to Photos under the slides, then Save Images. Instagram finds them in Photos, in order."],
        button=("Open the release pack", f"{PACK}?v={v}"), tone="info",
        preheader=f"What's new in MarketNavi {v}: posts for Facebook, Instagram, Threads and YouTube.")
    return "sent" if beta_worker._send_resend(to, f"MarketNavi {rel['version']}: release posts", page, plain) else "failed"


PLATFORMS = {"telegram": post_telegram, "x": post_x, "email": post_email}


def main() -> int:
    a = sys.argv
    rel = release(a[a.index("--version") + 1] if "--version" in a else None)
    p = texts(rel)
    if "--stills" in a:                      # the phone stills its carousel needs (releases.json social.stills)
        shots = (rel.get("social") or {}).get("stills") or []
        private = [s for s in shots if s.split(":")[0].split("/")[0] in SOCIAL_PAGES]
        if private:                          # the pack and Instagram are public: no members' names or posts
            raise SystemExit(f"Stills show members' posts, not for a public carousel: {', '.join(private)}")
        print(",".join(shots))
        return 0
    if "--pack" in a:
        print(pack(rel, Path(a[a.index("--slides") + 1]) if "--slides" in a else None))
        return 0
    if "--show" in a:
        for k, text in p.items():
            print(f"--- {k} ({len(text)} characters)\n{text}\n")
        return 0
    only = set(a[a.index("--only") + 1].split(",")) if "--only" in a else set(PLATFORMS)
    for name, post in PLATFORMS.items():
        if name in only:
            try:
                print(f"{name}: {post(rel, p)}", flush=True)
            except Exception as exc:
                print(f"{name}: failed ({type(exc).__name__}: {str(exc)[:200]})", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
