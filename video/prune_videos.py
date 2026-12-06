"""The website's videos/training/ folder, against the new app's training videos (training_videos.APP_SERIES), 6 Dec 2026:
lists every file that isn't one of the 33 new videos (or the page itself and its logos), and with --delete removes
them (Angus: "Let's delete the old videos"). The recordings stay on the reports branch, so any video can be put
back with the video-publish workflow. Login from the MARKETNAVI_FTP secrets, as for upload.py. Prints names only."""
import ftplib
import os
import ssl
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import training_videos as tv  # noqa: E402

KEEP_FILES = {"index.html", "logo.png", "logo-dark.png"}


def keep(name: str) -> bool:
    slugs = {slug for _, (_, videos) in tv.APP_SERIES.items() for slug, _, _ in videos}
    stem = name.rsplit(".", 1)[0]
    return name in KEEP_FILES or stem in slugs


def main(delete: bool) -> int:
    host, user, password = (os.environ.get(f"HOSTGATOR_FTP_{k}", "").strip() for k in ("HOST", "USER", "PASSWORD"))
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE             # shared hosting names its own server; still encrypted
    ftp = ftplib.FTP_TLS(host, timeout=60, context=context)
    ftp.login(user, password)
    ftp.prot_p()
    base = os.environ.get("VIDEO_DIR", "videos").strip()
    ftp.cwd(f"{base}/training")
    names = sorted(n for n, facts in ftp.mlsd() if n not in (".", "..") and facts.get("type") == "file")
    old = [n for n in names if not keep(n)]
    print(f"{len(names)} files in videos/training/; {len(names) - len(old)} kept; {len(old)} old:")
    for n in old:
        print(f"  {n}")
        if delete:
            ftp.delete(n)
    print(f"removed {len(old)} file(s)" if delete else "nothing removed (list only)")
    ftp.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main("--delete" in sys.argv))
