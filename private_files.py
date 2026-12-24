"""Raw price files for research, kept in a private store (25 Dec 2026, docs/design/private_files.md).

They used to sit on the public reports branch, where anyone could download them. Shared by the data service, which hands
them to our own jobs (service/research_files.py), and by the script those jobs run (.github/scripts/private_files.py).
Standard library only: the script runs before anything is installed.

Bucket "research" (private), each file at <folder>/<git blob id>/<name>, and one list per folder: lists/<folder>.json
{path: {"blob": git blob id, "size": bytes}}. The blob id is the one git gave the file on the public branch, so a copy can
be proved identical, and a changed file never overwrites the earlier one: both stay.
"""
from __future__ import annotations

import hashlib

BUCKET = "research"
FOLDERS = ("data/prices", "data/prices_1h", "data/prices_equity", "data/prices_wide", "data/cycle_finder",
           "data/crash_playbook", "data/markets", "research_prices/2026-12-21_1618/1d", "research_prices/2026-12-21_1618/1h",
           "set_tests/tbill", "universe", "soundings_grids")


def blob_id(data: bytes) -> str:
    """The name git gives this content."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def list_path(folder: str) -> str:
    return f"lists/{folder.replace('/', '__')}.json"


def folder_of(path: str) -> str | None:
    """The folder of the store a wanted path (a folder or a file in it) belongs to; None when it isn't one of ours."""
    clean = str(path).strip().rstrip("/")
    if not clean or clean.startswith("/") or ".." in clean.split("/") or "\\" in clean:
        return None
    return next((f for f in FOLDERS if clean == f or clean.startswith(f + "/")), None)


def object_path(path: str, blob: str) -> str:
    folder = folder_of(path)
    return f"{folder}/{blob}/{path[len(folder) + 1:]}"
