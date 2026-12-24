"""Hands our own GitHub jobs short-lived links to the private research price files (private_files.py).

The jobs hold no key. GitHub gives each run a signed identity token; this checks it was signed by GitHub, for this
repository, for a named workflow file, on main (or the one work branch below), and not for a pull request. The reply is
download links that last ten minutes, for the asked folders of the research store only: never the members' database.
Security-reviewed design of 25 Dec 2026; logs say how many files, never a link or a token.
"""
from __future__ import annotations

import json
import os
import threading

import private_files as pf

ISSUER = "https://token.actions.githubusercontent.com"
KEYS = ISSUER + "/.well-known/jwks"
AUDIENCE = "marketnavi-research-files"
REPOSITORY_ID = "1425484756"
REFS = ("refs/heads/main", "refs/heads/work/certify")
WORKFLOWS = ("set-studies", "certify", "soundings", "set-tests", "set-tests-answers", "group-calibration",
             "research-earnings-fetch", "insiders", "private-files")
EVENTS = ("workflow_dispatch", "schedule", "push")
LINK_SECONDS = 600
MOST_FILES = 1500

_keys = None
_lock = threading.Lock()


class Refused(Exception):
    """Not one of our jobs."""


def _signing_key(token: str):
    global _keys
    import jwt

    with _lock:
        if _keys is None:
            _keys = jwt.PyJWKClient(KEYS, cache_keys=True, lifespan=3600, timeout=10)
    return _keys.get_signing_key_from_jwt(token).key


def job(token: str, key=None) -> str:
    """The workflow's name, once the token is proved to be one of our own jobs'."""
    import jwt

    if not token or len(token) > 8000:
        raise Refused("no token")
    try:
        # cheap look first, so a made-up token never makes us fetch GitHub's keys
        if jwt.decode(token, options={"verify_signature": False}).get("iss") != ISSUER:
            raise Refused("issuer")
        c = jwt.decode(token, key or _signing_key(token), algorithms=["RS256"], audience=AUDIENCE, issuer=ISSUER,
                       options={"require": ["exp", "iat", "aud", "iss"]})
    except Refused:
        raise
    except Exception as exc:
        raise Refused(type(exc).__name__) from None
    if str(c.get("repository_id")) != REPOSITORY_ID:
        raise Refused("repository")
    if c.get("ref") not in REFS or c.get("event_name") not in EVENTS:
        raise Refused("branch or event")
    # owner/repo/.github/workflows/<name>.yml@<ref>, from the same branch as the run
    path, _, ref = str(c.get("job_workflow_ref") or "").partition("@")
    name = path.rsplit("/.github/workflows/", 1)[-1].removesuffix(".yml")
    if ref != c.get("ref") or name not in WORKFLOWS:
        raise Refused("workflow")
    return name


def links(db, paths: list[str]) -> list[dict]:
    """[{path, blob, size, url}] for every file at or under the paths. LookupError when a path has none."""
    store = db.storage.from_(pf.BUCKET)
    wanted: dict[str, dict] = {}
    lists: dict[str, dict] = {}
    for p in paths:
        folder = pf.folder_of(p)
        if folder is None:
            raise LookupError("not a folder of the research store")
        if folder not in lists:
            lists[folder] = json.loads(store.download(pf.list_path(folder)))
        clean = p.strip().rstrip("/")
        found = {f: v for f, v in lists[folder].items() if f == clean or f.startswith(clean + "/")}
        if not found:
            raise LookupError("no such file in the research store")
        wanted |= found
    if len(wanted) > MOST_FILES:
        raise LookupError("too many files asked for at once")
    names = {pf.object_path(f, v["blob"]): f for f, v in wanted.items()}
    out = []
    keys = list(names)
    for i in range(0, len(keys), 200):
        for got in store.create_signed_urls(keys[i:i + 200], LINK_SECONDS):
            url = got.get("signedURL") or got.get("signedUrl")
            if got.get("error") or not url:
                raise RuntimeError("a listed file is missing from the research store")
            f = names[got["path"]]
            out.append({"path": f, "blob": wanted[f]["blob"], "size": wanted[f]["size"], "url": url})
    if len(out) != len(wanted):
        raise RuntimeError("the store answered for fewer files than asked")
    return out


def database():
    from supabase import create_client

    url, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    return create_client(url, key) if url and key else None
