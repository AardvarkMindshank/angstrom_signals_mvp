"""One-off (25 Dec 2026): copy the raw price files from the public reports branch, main and the research-prices-1h download
into the private research store, older versions first, and check every copy. Run by private-files.yml. Safe to run again.
Needs a blobless clone with the branch's history: git fetch --filter=blob:none origin reports"""
import hashlib
import io
import json
import os
import subprocess
import sys
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("job_files", os.path.join(os.path.dirname(os.path.abspath(__file__)), "private_files.py"))
store = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(store)
pf = store.pf
REPORTS = "refs/remotes/origin/reports"
GRIDS = "a651e8149a9ec4f76fc71ed9eddc25e46080eaa4"          # main as it last held the app's two Soundings grids
SAME_PLACE = ["data/prices", "data/prices_1h", "data/prices_equity", "data/prices_wide", "data/cycle_finder",
              "data/crash_playbook", "data/markets", "research_prices/2026-12-21_1618/1d"]
ARTIFACT = (17456975622, "1h/", "research_prices/2026-12-21_1618/1h")


def git(*args, data=None):
    return subprocess.run(["git", *args], input=data, check=True, capture_output=True).stdout


def tree(commit, path):
    """{file path: blob id} under a path at a commit."""
    rows = git("ls-tree", "-r", "-z", "--full-tree", commit, "--", path).decode().split("\0")
    return {r.split("\t", 1)[1]: r.split()[2] for r in rows if r}


def contents(blobs):
    """{blob id: bytes}, asked for in one go; each is checked against its id."""
    want = sorted(set(blobs))
    if want:
        git("-c", "fetch.negotiationAlgorithm=noop", "fetch", "-q", "--no-tags", "--no-write-fetch-head", "--filter=blob:none",
            "--stdin", "origin", data=("\n".join(want) + "\n").encode())
    out = {b: git("cat-file", "blob", b) for b in want}
    if any(pf.blob_id(d) != b for b, d in out.items()):
        raise RuntimeError("git gave back a different file")
    return out


def save(files, folder, version=""):
    """files: {path in the store: blob id}"""
    got = contents(files.values())
    return store.put({p: got[b] for p, b in files.items()}, folder, version)


def wanted():
    git("fetch", "-q", "--depth=1", "--filter=blob:none", "origin", GRIDS)
    """{folder: {path in the store: blob id}} as git holds them now, all but the hourly download."""
    out = {folder: tree(REPORTS, folder) for folder in SAME_PLACE}
    out["set_tests/tbill"] = {f"set_tests/tbill/{p.split('/')[2]}/IRX.csv.gz": b for p, b in tree(REPORTS, "set_tests/results").items() if p.endswith("/IRX.csv.gz")}
    out["universe"] = {f"universe/{p}": b for d in ("equity-universe", "crypto-universe") for p, b in tree(REPORTS, d).items()}
    out["soundings_grids"] = ({f"soundings_grids/runs/{p.split('/', 1)[1]}": b for p, b in tree(REPORTS, "soundings").items() if p.endswith("_grid.json.gz")}
                              | {f"soundings_grids/{p.rsplit('/', 1)[1]}": b for p, b in tree(GRIDS, "data").items() if p.endswith("_grid.json.gz")})
    if not all(out.values()):
        raise RuntimeError("missing on the branch: " + ", ".join(f for f, v in out.items() if not v))
    return out


def hourly():
    """The research-prices-1h download, checked against GitHub's own digest of it and the count in its manifest."""
    number, inside, folder = ARTIFACT
    api = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{number}"

    def ask(url):
        r = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
        r.add_unredirected_header("Authorization", f"Bearer {os.environ['GITHUB_TOKEN']}")      # not passed on to the file host
        with urllib.request.urlopen(r, timeout=300) as got:
            return got.read()
    data = ask(api + "/zip")
    if "sha256:" + hashlib.sha256(data).hexdigest() != json.loads(ask(api)).get("digest"):
        raise RuntimeError("the hourly download is not the file GitHub holds")
    z = zipfile.ZipFile(io.BytesIO(data))
    if z.testzip():
        raise RuntimeError("the hourly download is damaged")
    return {f"{folder}/{n[len(inside):]}": z.read(n) for n in z.namelist() if n.startswith(inside) and not n.endswith("/")}


def main():
    now, done = wanted(), {}
    for folder in SAME_PLACE:
        last = None
        for commit in git("log", "--reverse", "--format=%H", REPORTS, "--", folder).decode().split():
            then = tree(commit, folder)
            if then and then != last and then != now[folder]:
                save(then, folder, version=commit)
                last = then
    for folder, files in now.items():
        done[folder] = save(files, folder)
    done[ARTIFACT[2]] = store.put(hourly(), ARTIFACT[2])
    if set(done) != set(pf.FOLDERS):
        raise RuntimeError("not every folder was copied")
    store.keep_list(pf.COMPLETE, {"reports_commit": git("rev-parse", REPORTS).decode().strip(), "folders": done})
    print(f"Complete: {len(done)} folders, {sum(d['count'] for d in done.values())} files, each read back and compared")


def check(folder_here):
    """After "get" of every folder (which checks each file against its id): are they the very files git holds?"""
    from pathlib import Path

    here = Path(folder_here)
    for folder, files in wanted().items():
        got = {f"{folder}/{f.relative_to(here / folder).as_posix()}": pf.blob_id(f.read_bytes()) for f in (here / folder).rglob("*") if f.is_file()}
        if got != files:
            raise RuntimeError(f"{folder} differs from the public branch: {len(set(got.items()) ^ set(files.items()))} entries")
        print(f"{folder}: the same {len(files)} files as on the public branch")
    number, inside, folder = ARTIFACT
    print(f"{folder}: {sum(1 for f in (here / folder).rglob('*') if f.is_file())} files")


if __name__ == "__main__":
    try:
        check(sys.argv[2]) if sys.argv[1:2] == ["check"] else main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f"git {exc.cmd[1]} failed: {exc.stderr.decode()[-300:]}")
    except Exception as exc:
        sys.exit(f"Copy stopped: {type(exc).__name__}: {exc}")
