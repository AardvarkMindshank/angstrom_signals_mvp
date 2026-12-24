"""Get private research price files into a job (see private_files.py at the top of the repo).

  python3 -I .github/scripts/private_files.py get <folder here> <path>...     in any of our jobs: no key, needs
                                                                              "permissions: id-token: write"
put() is used by copy_private.py only, in private-files.yml, which holds the key and installs nothing.
Same promise as read_reports.sh: each file keeps its full path; a path that isn't there is an error (exit 3); every file
is checked against its git id. The logs are public: counts and folder names only, never a link, a token or a price.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import private_files as pf  # noqa: E402

SERVICE = "https://marketnavi-data.onrender.com/jobs/research-files"
AUDIENCE = "marketnavi-research-files"


class Missing(Exception):
    pass


def ask(url, data=None, headers=None, method=None, tries=4, timeout=60):
    """The reply's bytes, tried again when the other side is busy. Errors never carry the address: links are secret."""
    for left in range(tries - 1, -1, -1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers or {}, method=method), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as exc:
            code = exc.code
            if code == 400:                     # the storage service says 400 for a file it hasn't got; the body says which
                try:
                    said = json.loads(exc.read(2000))
                    code = 404 if str(said.get("statusCode")) == "404" or said.get("error") in ("not_found", "Not found", "Bucket not found") else 400
                except Exception:
                    pass
            if code in (400, 401, 403, 404, 409, 422) or not left:
                raise (Missing("not found") if code == 404 else RuntimeError(f"refused: HTTP {code}")) from None
        except Exception as exc:
            if not left:
                raise RuntimeError(type(exc).__name__) from None
        time.sleep(3 * (tries - left))


def identity():
    url, token = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL"), os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
    if not url or not token:
        raise RuntimeError('this job has no identity: it needs "permissions: id-token: write", and pull requests never get one')
    reply = ask(f"{url}&audience={AUDIENCE}", headers={"Authorization": f"Bearer {token}"})
    return json.loads(reply)["value"]


def write(out, item):
    path = item["path"]
    if pf.folder_of(path) is None:
        raise RuntimeError("the store named a file outside its folders")
    data = ask(item["url"], timeout=180)
    if len(data) != item["size"] or pf.blob_id(data) != item["blob"]:
        raise RuntimeError(f"{path} is not the file that was saved")
    target = Path(out) / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return len(data)


def get(out, paths):
    body = json.dumps({"paths": paths}).encode()
    reply = ask(SERVICE, data=body, headers={"Authorization": f"Bearer {identity()}", "Content-Type": "application/json"},
                timeout=120)
    items = json.loads(reply)["files"]
    with ThreadPoolExecutor(8) as pool:
        size = sum(pool.map(lambda i: write(out, i), items))
    print(f"{len(items)} private files, {size / 1e6:.1f} MB, each checked: {', '.join(paths)}")


# ---- writing: private-files.yml only

def storage(path, data=None, method="GET", kind="application/octet-stream", upsert=False, **kw):
    base, key = os.environ["SUPABASE_URL"].rstrip("/"), os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    headers = {"Authorization": f"Bearer {key}", "apikey": key, "Content-Type": kind, "x-upsert": "true" if upsert else "false"}
    return ask(f"{base}/storage/v1/{path}", data=data, headers=headers, method=method, **kw)


def quoted(name):
    return f"object/{pf.BUCKET}/" + urllib.parse.quote(name)


def private_bucket():
    try:
        got = json.loads(storage(f"bucket/{pf.BUCKET}"))
    except Missing:
        storage("bucket", json.dumps({"id": pf.BUCKET, "name": pf.BUCKET, "public": False}).encode(), "POST", "application/json")
        got = json.loads(storage(f"bucket/{pf.BUCKET}"))
    if got.get("public") is not False:
        raise RuntimeError("the research store is not private")


def listed(name):
    """A list from the store; {} only when the store says it isn't there."""
    try:
        return json.loads(storage(quoted(name)))
    except Missing:
        return {}


def put(files, folder, version=""):
    """Save these files {path in the store: bytes} as the folder's set, or, with version, as an earlier set that no job
    reads. Every file is read back and compared; the list is written last. Returns {"count", "list"}."""
    if folder not in pf.FOLDERS or not files or any(pf.folder_of(p) != folder for p in files):
        raise RuntimeError(f"{folder} is not a folder of the research store, or there is nothing to save")
    private_bucket()
    new = {p: {"blob": pf.blob_id(d), "size": len(d)} for p, d in files.items()}
    one_each = {pf.object_path(p, v["blob"]): files[p] for p, v in new.items()}

    def one(name):
        try:
            same = pf.blob_id(storage(quoted(name), timeout=180)) == name.rsplit("/", 1)[1]
        except Missing:
            same = False
        if not same:
            storage(quoted(name), one_each[name], "POST", upsert=True, timeout=180)
            if pf.blob_id(storage(quoted(name), timeout=180)) != name.rsplit("/", 1)[1]:
                raise RuntimeError("a file came back different")
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one, one_each))
    keep_list(pf.list_path(folder).replace(".json", f"/{version}.json") if version else pf.list_path(folder), new)
    print(f"{folder}{' as it was at ' + version[:8] if version else ''}: {len(new)} files saved and read back the same, "
          f"{sum(v['size'] for v in new.values()) / 1e6:.1f} MB")
    return {"count": len(new), "list": pf.list_id(new)}


def keep_list(name, entries):
    storage(quoted(name), json.dumps(entries, sort_keys=True).encode(), "POST", "application/json", upsert=True)
    if listed(name) != entries:
        raise RuntimeError(f"{name} was not saved")


def main(argv):
    if len(argv) >= 3 and argv[0] == "get":
        try:
            get(argv[1], argv[2:])
        except Missing:
            print("Not in the research store: " + ", ".join(argv[2:]), file=sys.stderr)
            return 3
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as exc:
        print(f"Private files: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
